#!/usr/bin/env python3
"""A read-only MCP server: lets a language model look at the telescope.

    ./ty mcp_server            speaks the Model Context Protocol on stdin/stdout

For Claude Code:   claude mcp add telescopeyoke -- /path/to/telescopeyoke/ty mcp_server
Other MCP hosts take the same command in their own configuration.

It offers the night plan, targets, the hardware's state, the current imaging
run, and a check of whether a GoTo would be allowed. It cannot move the mount,
take a picture or change anything: every tool here only reads. Moving the
telescope stays with a person at the command line.

The protocol is small enough to speak directly (newline-delimited JSON-RPC),
so this needs no extra library.
"""
import config
import json
import sys

import agent
import interface
import nightorder

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEMO = {"demo": {"type": "boolean", "description": "Use made-up weather at the example site."}}

# name: (description, argument properties, required arguments, function, fetches from the internet)
TOOLS = {
    "get_agent_context": (
        "Start here. A short plain-text briefing: tonight's verdict, what hardware is "
        "connected, the current imaging run, and the rules about moving the mount.",
        DEMO, [], lambda a: {"text": agent.context(a.get("demo", False))}, True),
    "get_capabilities": (
        "What can be done right now (planner, mount, camera, plate solver, imaging), what is "
        "missing and why, and the motion limits.",
        {}, [], lambda a: agent.capabilities(), False),
    "get_status": (
        "The state of the mount, camera, imaging run and plate solver, each as a fixed word "
        "such as 'idle' or 'capturing'.",
        {}, [], lambda a: agent.status(), False),
    "get_night_plan": (
        "Tonight in brief: GO / MARGINAL / NO-GO, the clear window, darkness, the Moon, and "
        "the three best targets now.",
        DEMO, [], lambda a: _night(a.get("demo", False)), True),
    "list_targets": (
        "The best targets tonight, best first, with when and where each is best and why it "
        "ranks as it does.",
        {"limit": {"type": "integer", "minimum": 1, "maximum": 50, "default": 10},
         "kind": {"type": "string", "description": "e.g. galaxy, planet, globular, nebula"},
         "now_only": {"type": "boolean", "description": "Only targets observable right now."},
         **DEMO}, [],
        lambda a: agent.targets(a.get("limit", 10), a.get("kind"), a.get("now_only", False),
                                a.get("demo", False)), True),
    "get_target": (
        "One catalogue object or bright star: where it is in the sky now, and whether a GoTo "
        "to it would be allowed.",
        {"name": {"type": "string", "description": "e.g. M27, NGC 7000, Ring Nebula, Vega"}, **DEMO},
        ["name"], lambda a: agent.target(a["name"], a.get("demo", False)), False),
    "get_current_session": (
        "The newest imaging run: frames taken, accepted and rejected, the newest frame's "
        "star quality, and why frames were dropped. Ask for frames only when investigating.",
        {"include_frames": {"type": "boolean", "default": False},
         "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 50}}, [],
        lambda a: agent.session(a.get("include_frames", False), a.get("limit", 50)), False),
    "get_observing_state": (
        "One snapshot of what bears on the picture: sky (the forecast for now; get_sky_now is what is seen), focus, tracking and the imaging run, "
        "with notes naming the likely cause when quality is falling (cloud, focus, tracking).",
        DEMO, [], lambda a: agent.observing(a.get("demo", False)), True),
    "get_sky_now": (
        "Is it clouded out, clear or raining at the telescope right now, and is the telescope outside. Observed, not "
        "forecast: satellite, nearby airports, rain radar, the security camera and the telescope's own camera, each "
        "marked live, stale or unavailable with its age.",
        {}, [], lambda a: _live("sky"), True),
    "get_guiding": (
        "How the guiding is (PHD2): what it is doing now, and its newest session's error in arcseconds ten minutes at a "
        "time with lost stars, so a change during the night can be found. Marked live, stale or unavailable.",
        {}, [], lambda a: _live("guiding"), False),
    "simulate_goto": (
        "Check a GoTo without moving anything: is the target high enough and within the "
        "mount's limits, which side of the mount, and any warnings. This never moves the "
        "telescope; a person must run the real command.",
        {"target": {"type": "string"}}, ["target"],
        lambda a: _simulate(a["target"]), False),
}

RESOURCES = {
    "telescope://status": ("Hardware and imaging state", lambda: agent.status()),
    "telescope://capabilities": ("What can be done right now", lambda: agent.capabilities()),
    "telescope://night": ("Tonight in brief", lambda: _night()),
    "telescope://session/current": ("The newest imaging run", lambda: agent.session()),
    "telescope://observing": ("Sky, focus, tracking and imaging in one snapshot",
                              lambda: agent.observing()),
}


def _range(key, words=None, whole=True, of=nightorder.PICTURE):
    """The night controller's own limits: a chat may ask for what the telescope's computer may."""
    low, high = of[key]
    return {"type": "integer" if whole else "number", "minimum": low, "maximum": high, **({"description": words} if words else {})}


_PLAN = {"plan": {"type": "string", "description": "the number prepare_night gave"}}

# What runs a night (nightorder.py). Apart from TOOLS, which only read: chatlink.py offers these, and only to a chat permitted
# at the telescope's computer. (description, properties, required, function given the arguments and who asks, ends something)
NIGHT_TOOLS = {
    "prepare_night": (
        "Make a plan for tonight from targets in order; changes nothing at the telescope. Answers with the plan, its number, what was "
        "refused and what stands in the way. The setup before it and parking after it are added by the telescope. Show it to the person.",
        {"targets": {"type": "array", "minItems": 1, "maxItems": nightorder.TARGETS, "items": {"type": "object", "properties": {
            "target": {"type": "string", "description": "a catalogue name, e.g. M33"},
            "minutes": _range("minutes", whole=False, of={"minutes": nightorder.MINUTES}),
            "filter": {"type": "string", "description": "only where the telescope has a filter wheel, e.g. L or Ha"},
            "gain": _range("gain", "only to change it from the telescope's own"),
            "exposure": _range("exposure", "seconds a frame, only to change it; for darks, that of the pictures they are for", whole=False),
            "good_frames": _range("good_frames", "for a picture: go on until this many are kept; minutes is then the most"),
            "frames": _range("frames", "for darks: how many (20 without it)", of=nightorder.DARKS),
            "through_cloud": {"type": "boolean", "description": "wait for a gap when cloud comes, for as long as its minutes last; without it "
                              "cloud ends this target and the night goes on to the next"},
            "kind": {"type": "string", "enum": ["image", "patrol", "star_watch", "darks"], "description": "image (the usual); patrol: target is a "
                     "discovery programme, e.g. m31-novae; star_watch: target is a star to follow, about 15 minutes for a look that counts in its record, fewer for a quick one; darks: the camera's, cap on"}},
            "required": ["target", "minutes"]}}}, ["targets"], lambda a, by: _order().prepare(a), False),
    "start_night": (
        "Start a prepared plan: the telescope sets itself up, images each target and parks. running.state in the answer says starting, running or "
        "failed: a night is under way only once it says running, so while it says starting look again with get_night_state. Only on a night armed at the telescope's "
        "computer. Asked again for the same plan it starts nothing more. It goes on by itself when this chat is closed. If the person has "
        "said when they will bring the telescope in, record it then with change_schedule, coming_in.",
        _PLAN, ["plan"], lambda a, by: _order().start(a["plan"], by), True),
    "change_night": (
        "Swap the targets still to come tonight for a prepared plan's. What is being imaged now goes on.",
        _PLAN, ["plan"], lambda a, by: _order().change(a["plan"], by), True),
    "get_night_state": (
        "Whether a night may be started from a chat now, and why not; the night step by step, its state (starting, running, waiting, paused, failed, "
        "stopped) and why it is not going on; the last night, completed or ended; and a park or night's end asked for: requested, in progress, "
        "parked, or not parked and why.",
        {}, [], lambda a, by: _order().state(), False),
    "pause_night": (
        "Hold the night: the frame going is finished, then the telescope stops and waits; the picture is stacked meanwhile. It is ended and parked if nobody resumes "
        "it by the morning.", {}, [], lambda a, by: _order().pause(by), True),
    "resume_night": (
        "Go on with a night that is paused, or that stopped because of a fault once the fault is put right, with what each target was still owed.", {}, [], lambda a, by: _order().resume(by), True),
    "stop_night": (
        "End the night now: observing stops, the telescope parks and its camera warms. Always allowed. It answers before the "
        "telescope is parked: say so, and look with get_night_state until parking says parked or not parked.",
        {}, [], lambda a, by: _order().stop(by), True),
    "park_now": (
        "Emergency park: everything stops and the telescope goes home at once. Always allowed; use it the moment the person asks. It "
        "answers before the telescope is parked: say so, and look with get_night_state until parking says parked or not parked.",
        {}, [], lambda a, by: _order().park(by), True),
}


def _order():
    return nightorder


def night_tool_list():
    return [{"name": name, "description": description,
             "inputSchema": {"type": "object", "properties": properties, "required": required, "additionalProperties": False},
             **interface.hints(name, name == "get_night_state", ends, again=True,
                               online=name in ("start_night", "resume_night"))      # their setup starts the rain watch, which asks a public radar
             }
            for name, (description, properties, required, _, ends) in NIGHT_TOOLS.items()]


def call_night_tool(name, arguments, by):
    given = arguments if isinstance(arguments, dict) else {}
    result = interface.run(name, lambda: NIGHT_TOOLS[name][3]({k: given.get(k) for k in NIGHT_TOOLS[name][1]}, by))
    return {"content": [{"type": "text", "text": json.dumps(result, default=interface.jsonable)}], "isError": not result["ok"]}


def _night(demo=False):
    """agent.night() without the papers' own text: that was 73,000 of its 131,000 characters, over what
    Claude Code takes from a tool and close to claude.ai's limit. How many are unread is in `research`."""
    return {k: v for k, v in agent.night(demo).items() if k != "papers"}


def _live(what):
    import livestate
    return getattr(livestate, what)()


def _simulate(name):
    import config
    import mount
    site = (config.load() if config.FILE.exists() else config.example())["site"]
    plan = mount.plan_goto(name, site)
    plan.pop("side_note", None)
    return plan


# Which file in schemas/ describes each tool's data.
OUTPUT = {"get_agent_context": "context", "get_capabilities": "capabilities", "get_status": "status",
          "get_night_plan": "night", "list_targets": "targets", "get_target": "target",
          "get_current_session": "image-session", "get_observing_state": "observing",
          "simulate_goto": "goto-plan", "get_sky_now": "sky-now", "get_guiding": "guiding"}
SCHEMAS = config.ROOT / "schemas"


def output_schema(tool):
    """The envelope with this tool's data spelt out. A refusal carries empty data."""
    read = lambda name: json.loads((SCHEMAS / f"{name}.schema.json").read_text(encoding="utf-8"))
    whole, data = read("envelope"), read(OUTPUT[tool])
    for key in ("$schema", "$id"):
        whole.pop(key, None)
        data.pop(key, None)
    whole["properties"]["data"] = {"anyOf": [data, {"type": "object", "maxProperties": 0}]}
    return whole


def tool_list():
    return [{"name": name, "description": description,
             "inputSchema": {"type": "object", "properties": properties, "required": required},
             "outputSchema": output_schema(name),
             **interface.hints(name, True, again=True, online=online)}
            for name, (description, properties, required, _, online) in TOOLS.items()]


def call_tool(name, arguments):
    if name not in TOOLS:
        raise KeyError(name)
    if not isinstance(arguments, (dict, type(None))):
        raise TypeError("arguments must be an object")
    result = interface.run(name, lambda: TOOLS[name][3](arguments or {}))
    text = json.dumps(result, default=interface.jsonable)
    return {"content": [{"type": "text", "text": text}],
            "structuredContent": json.loads(text), "isError": not result["ok"]}


def handle(message):
    """Answer one JSON-RPC message; None for notifications."""
    if not isinstance(message, dict) or not isinstance(message.get("params", {}), (dict, type(None))):
        return {"jsonrpc": "2.0", "id": message.get("id") if isinstance(message, dict) else None,
                "error": {"code": -32600, "message": "Invalid request"}}
    method, params, ident = message.get("method"), message.get("params") or {}, message.get("id")
    if ident is None:
        return None   # a notification, such as notifications/initialized

    def reply(result):
        return {"jsonrpc": "2.0", "id": ident, "result": result}

    def fail(code, text):
        return {"jsonrpc": "2.0", "id": ident, "error": {"code": code, "message": text}}

    if method == "initialize":
        asked = params.get("protocolVersion")
        return reply({
            "protocolVersion": asked if asked in PROTOCOLS else PROTOCOLS[0],
            "capabilities": {"tools": {}, "resources": {}},
            "serverInfo": {"name": "telescopeyoke", "version": agent.VERSION},
            "instructions": "Read-only view of a telescope. Call get_agent_context first. "
                            "Nothing here moves the mount; use simulate_goto to check a move, "
                            "then ask the person to run it.",
        })
    if method == "ping":
        return reply({})
    if method == "tools/list":
        return reply({"tools": tool_list()})
    if method == "tools/call":
        try:
            return reply(call_tool(params.get("name"), params.get("arguments")))
        except KeyError:
            return fail(-32602, f"Unknown tool: {params.get('name')}")
        except TypeError as problem:
            return fail(-32602, str(problem))
    if method == "resources/list":
        return reply({"resources": [{"uri": uri, "name": name, "mimeType": "application/json"}
                                    for uri, (name, _) in RESOURCES.items()]})
    if method == "resources/read":
        uri = params.get("uri")
        if uri not in RESOURCES:
            return fail(-32002, f"Unknown resource: {uri}")
        result = interface.run(uri, RESOURCES[uri][1])
        return reply({"contents": [{"uri": uri, "mimeType": "application/json",
                                    "text": json.dumps(result, default=interface.jsonable)}]})
    return fail(-32601, f"Method not found: {method}")


def main():
    """Reading only, until somebody here permits it (./ty chatlink permit local): then what a permitted chat has, by the same code, the arming
    and the limits with it. For an assistant on this computer that has no shell of its own."""
    import chatlink
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            answer = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
        else:
            told = not isinstance(message, dict) or message.get("id") is None
            if told or not chatlink.runs_a_night("local"):
                answer = handle(message)
            else:
                chatlink.hands_off()        # nothing in this process may move the mount: a tool starts a command, which asks the limits
                answer = chatlink.answer(message, "this computer", "local")
        if answer is not None:
            sys.stdout.write(json.dumps(answer) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()
