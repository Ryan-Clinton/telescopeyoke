#!/usr/bin/env python3
"""Ask about this telescope from an ordinary Claude or ChatGPT chat.

    ./ty chatlink on URL       join a relay (it asks for this rig's key) and stay connected, from boot
    ./ty chatlink code         a one-time code: what connects a chat to this telescope
    ./ty chatlink status       whether it is on, and which chats are connected
    ./ty chatlink log          what has been asked from outside, newest last
    ./ty chatlink revoke       end every chat's connection at once (or one: revoke ID)
    ./ty chatlink permit ID    that chat may also run a night and use the telescope (chattools.py; the pretend telescope only, for now)
    ./ty chatlink forbid ID    it only reads again
    ./ty chatlink off          stop, and stay off

Off until someone turns it on. This computer dials out to the relay
(relay.py) and asks for questions; nothing listens here, and no port is
opened. Each question is answered by mcp_server.handle(), the same code a
program on this computer reaches.

It only reads, but for a chat permitted here to run a night (nightorder.py), and that is decided here and not by the chat:
READS names every tool that may be used from outside, so one added to the
MCP server later is refused until it is named; chattools.py says of each of its own how far it reaches; and in this process
Mount.may_move refuses, whatever calls it: a move is always a command of its own, with its own checks.

Nothing the telescope does waits for it. It is a process of its own, last
in line for the processor: with the internet gone it tries again, and the
night goes on.
"""
import argparse
import contextlib
import getpass
import hashlib
import json
import os
import secrets
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import config
import interface
import records

READS = {"get_agent_context", "get_capabilities", "get_status", "get_night_plan", "list_targets", "get_target",
         "get_current_session", "get_observing_state", "get_sky_now", "get_guiding", "simulate_goto"}
PERMITTED = config.DATA / "cache" / "chatlink-permitted.json"
METHODS = {"initialize", "tools/list", "tools/call", "resources/list", "resources/read"}
KEPT = Path.home() / ".config" / "telescopeyoke" / f"chatlink{'-' + config.RIG if config.RIG else ''}.json"
LOG = config.DATA / "cache" / "chatlink.jsonl"
LOG_MOST = 2_000_000                # bytes: then the older half goes
SERVICE = f"ty-chatlink{'-' + config.RIG if config.RIG else ''}.service"
LETTERS = "ABCDEFGHJKMNPQRSTVWXYZ23456789"      # none that look alike
AGAIN_S = (2, 5, 15, 60)
LINES = 3                           # questions answered at once: a chat asks several together
# These share the night's report, half a minute to make: one at a time, so it is made once. The rest pass them.
SLOW = {"get_agent_context", "get_night_plan", "list_targets", "get_target", "get_observing_state", "get_capabilities"}
RUN = secrets.token_hex(8)          # this process, to the relay: what an earlier one was given is asked again
_report, _log = threading.Lock(), threading.Lock()
TOO_BIG = 145_000                   # characters: Claude takes about 150,000
LONG = {"content": [{"type": "text", "text": "The answer is too long for a chat. Ask for less (a smaller limit, or no frames)."}], "isError": True}

HANDS = ("You help a person run their telescope. Call get_agent_context first, then get_procedure for the job in hand and follow it. "
         "What they ask for you do at once with the tools here; a question is answered, not taken as a request. Tools that use the camera "
         "or the mount need the telescope armed at its own computer. More than one thing to do tonight is a plan (prepare_night, then "
         "start_night): it goes on, and parks, when this chat is closed or asleep, which you watching it would not. A long job answers with a task: tell the person it has started, and "
         "read it with get_task when they ask or before the next step that needs it. Record only what the person has said. If they say "
         "park it, call park_now before anything else.")
REMOTE = (" You are reached from a chat over the internet, with no shell: commands named in an answer (./ty ...) are for "
          "the person to type on the telescope's computer, never for you to offer to run. Every live reading has a state: "
          "say when one is stale or unavailable, give its age, and never tell a stale reading or a forecast as the sky now. "
          "Times ending in Z are UTC. If the telescope's computer is not connected, say so and nothing more about its state.")


def settings():
    return records.read(KEPT, None)


def joined():
    kept = settings()
    if not kept:
        raise interface.Refusal("INVALID_REQUEST", "This telescope has not joined a relay: ./ty chatlink on URL")
    return kept


def ask(kept, what, body=None, timeout=20):
    """One request to the relay with this rig's key: its answer, or None when there is nothing."""
    request = urllib.request.Request(f"{kept['url']}/rig/{what}", json.dumps(body or {}).encode(), method="POST", headers={
        "Authorization": f"Bearer {kept['key']}", "Content-Type": "application/json", "User-Agent": "telescopeyoke-chatlink"})
    with urllib.request.urlopen(request, timeout=timeout) as got:
        raw = got.read()
    return json.loads(raw) if raw else None


def told(kept, what, body=None):
    """ask() for a person's command: a failure in words."""
    try:
        return ask(kept, what, body)
    except urllib.error.HTTPError as problem:
        why = "it does not know this rig's key" if problem.code == 401 else f"it answered {problem.code}"
        raise interface.Refusal("REMOTE_FAILED", f"The relay at {kept['url']} refused: {why}.") from None
    except OSError as problem:
        raise interface.Refusal("REMOTE_FAILED", f"The relay at {kept['url']} could not be reached ({problem}).") from None


def note(row):
    """What was asked from outside, kept on this computer. Failing to keep it never loses the answer."""
    try:
        with _log:
            LOG.parent.mkdir(parents=True, exist_ok=True)
            if LOG.exists() and LOG.stat().st_size > LOG_MOST:
                lines = LOG.read_text(encoding="utf-8").splitlines(keepends=True)
                LOG.write_text("".join(lines[len(lines) // 2:]), encoding="utf-8")
            with LOG.open("a", encoding="utf-8") as log:
                log.write(json.dumps(row) + "\n")
    except OSError as problem:
        print(f"chatlink: the request was not logged ({problem})", file=sys.stderr, flush=True)


def hands_off():
    """In this process nothing may move the mount, whatever a tool comes to call."""
    import mount

    def refuse(self):
        raise interface.Refusal("MOTION_LOCKED", "Nothing asked from outside may move the mount.")
    mount.Mount.may_move = refuse


def runs_a_night(link):
    """Whether this connection may start, change, stop or park a night. None on the real telescope until a night started at its
    own computer has run whole with no agent (docs/development/night-from-a-chat.md): one line to change then."""
    return config.DEMO and bool(link) and link in (records.read(PERMITTED, empty=None) or [])


def permit(link, on):
    if on and not config.DEMO:
        raise interface.Refusal("INVALID_REQUEST", "Not on the real telescope yet: a night with no agent has to have run whole first.")
    with records.locked(PERMITTED):
        kept = [k for k in records.read(PERMITTED, empty=None) or [] if k != link] + ([link] if on else [])
        records.write(PERMITTED, kept)
    return {"permitted": kept}


def answer(message, client="?", link=None):
    """The answer to one MCP message from outside, by mcp_server.handle()."""
    import chattools
    import mcp_server
    began = time.time()
    message = message if isinstance(message, dict) else {}
    method, params = message.get("method"), message.get("params")
    params = params if isinstance(params, dict) else {}
    tool = params.get("name") if method == "tools/call" else params.get("uri")
    night = runs_a_night(link)
    if night and method == "tools/call" and isinstance(tool, str) and tool in mcp_server.NIGHT_TOOLS:
        got = {"jsonrpc": "2.0", "id": message.get("id"), "result": mcp_server.call_night_tool(tool, params.get("arguments"), str(client)[:60])}
    elif method == "tools/call" and isinstance(tool, str) and tool in chattools.TOOLS and (night or chattools.TOOLS[tool][0] == "read"):
        got = {"jsonrpc": "2.0", "id": message.get("id"), "result": chattools.call(tool, params.get("arguments"), str(client)[:60])}
        if len(got["result"]["content"][0]["text"]) > TOO_BIG:
            got["result"] = LONG
    elif method not in METHODS or (method == "tools/call" and not (isinstance(tool, str) and tool in READS)):
        got = {"jsonrpc": "2.0", "id": message.get("id"),
               "error": {"code": -32601, "message": "Not offered from outside: only what reads the telescope is."}}
    else:
        with _report if tool in SLOW or method == "resources/read" else contextlib.nullcontext():
            got = mcp_server.handle(dict(message, id=message.get("id", 0)))
        result = got.get("result", {})
        if method == "initialize":
            result["instructions"] = (HANDS if night else result.get("instructions", "")) + REMOTE
        elif method == "tools/list":
            # No outputSchema: it promises structuredContent, which is left out below.
            result["tools"] = [{k: v for k, v in t.items() if k != "outputSchema"} for t in result["tools"] if t["name"] in READS]
            result["tools"] += chattools.listing(night) + (mcp_server.night_tool_list() if night else [])
        elif method == "tools/call" and "structuredContent" in result:
            del result["structuredContent"]         # the same again as the text: twice the size, for nothing a chat reads
            if len(result["content"][0]["text"]) > TOO_BIG:
                result = got["result"] = LONG
    failed = "error" in got or got.get("result", {}).get("isError", False)
    note({"t": round(began, 1), "client": str(client)[:120], "method": str(method)[:40], "what": str(tool)[:80] if tool else None,
          "arguments": json.dumps(params.get("arguments"))[:300] if params.get("arguments") else None,
          "ok": not failed, "seconds": round(time.time() - began, 1)})
    return got


def serve(kept, say=print, sleep=time.sleep, once=False):
    """Ask the relay for questions and answer them, for ever."""
    failed, up = 0, False
    while True:
        try:
            work = ask(kept, "next", {"run": RUN}, timeout=60)
            if not up:
                say(f"connected to {kept['url']}", flush=True)
            failed, up = 0, True
            if work:
                got = answer(work.get("message"), work.get("client"), work.get("link"))
                try:
                    ask(kept, "answer", {"id": work["id"], "answer": json.loads(json.dumps(got, default=interface.jsonable))})
                except urllib.error.HTTPError as problem:
                    if problem.code != 410:             # 410: whoever asked has stopped waiting
                        raise
        except urllib.error.HTTPError as problem:
            if problem.code == 401:
                say("the relay does not know this rig's key: ./ty chatlink on URL to join again", flush=True)
                failed = len(AGAIN_S)                   # slowly, never in a tight loop
            failed, up = failed + 1, False
            say(f"the relay answered {problem.code}", flush=True)
        except (OSError, ValueError) as problem:
            if up or not failed:
                say(f"lost the relay ({problem}); trying again", flush=True)
            failed, up = failed + 1, False
        if once:
            return
        if failed:
            sleep(AGAIN_S[min(failed, len(AGAIN_S)) - 1])


def stay():
    """The service: LINES of serve() together. One that ends in a fault ends them all, and systemd starts them again."""
    import mcp_server  # noqa: F401  (once, before the lines share it)
    kept = joined()
    hands_off()

    def line(say):
        try:
            serve(kept, say)
        except BaseException:
            traceback.print_exc()
            os._exit(1)
    for n in range(1, LINES):
        threading.Thread(target=line, args=(lambda *_, **__: None,), daemon=True).start()
    line(print)


def unit():
    env = "".join(f"Environment={k}={os.environ[k]}\n" for k in ("TY_DATA", "TY_RIG") if os.environ.get(k))
    src = config.SRC
    return (f"[Unit]\nDescription=telescopeyoke: answers an AI chat's questions about the telescope, reading only\n"
            f"After=network-online.target\n\n[Service]\nWorkingDirectory={config.ROOT}\n{env}"
            f"ExecStart={sys.executable} -u {src / 'chatlink.py'} serve\n"
            # Last in line, and capped: a question from outside never costs the night a frame.
            f"Nice=15\nCPUWeight=20\nIOSchedulingClass=idle\nMemoryMax=2G\nNoNewPrivileges=yes\n"
            f"Restart=always\nRestartSec=10\n\n[Install]\nWantedBy=default.target\n")


def systemctl(*words):
    return subprocess.run(["systemctl", "--user", *words], capture_output=True, text=True)


def turn_on(url, key):
    url = url.rstrip("/").removesuffix("/mcp")
    if not url.startswith("https://"):
        raise interface.Refusal("INVALID_REQUEST", "The relay's address starts with https://: the key is sent to it.")
    kept = {"url": url, "key": key.strip()}
    name = told(kept, "links")["name"]              # before anything is kept: the key is good
    KEPT.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(KEPT.with_suffix(".new"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(kept, f)
    os.replace(KEPT.with_suffix(".new"), KEPT)
    place = Path.home() / ".config" / "systemd" / "user" / SERVICE
    place.parent.mkdir(parents=True, exist_ok=True)
    place.write_text(unit(), encoding="utf-8")
    systemctl("daemon-reload")
    systemctl("enable", SERVICE)
    done = systemctl("restart", SERVICE)
    if done.returncode:
        raise interface.Refusal("REMOTE_FAILED", f"The service did not start: {done.stderr.strip()}")
    return {"rig": name, "url": url + "/mcp"}


def new_code(kept):
    """A one-time code. The relay is given only its digest: it cannot be read there."""
    code = "".join(secrets.choice(LETTERS) for _ in range(12))
    got = told(kept, "code", {"code": hashlib.sha256(code.encode()).hexdigest()})
    return {"code": "-".join(code[i:i + 4] for i in (0, 4, 8)), "minutes": got["minutes"], "url": got["url"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("do", choices=("on", "off", "code", "status", "log", "revoke", "permit", "forbid", "serve"))
    ap.add_argument("what", nargs="?", help="on: the relay's address; revoke: one connection's ID")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if args.do == "serve":
        return stay()

    def work():
        say = (lambda *_: None) if args.json else print
        if args.do == "on":
            if not args.what:
                raise interface.Refusal("INVALID_REQUEST", "Say which relay: ./ty chatlink on https://...")
            key = getpass.getpass("This rig's key (it is not shown): ") if sys.stdin.isatty() else sys.stdin.readline()
            got = turn_on(args.what, key)
            say(f"On, as {got['rig']}. In your chat, add a custom connector at {got['url']}, then ./ty chatlink code")
        elif args.do == "off":
            systemctl("disable", "--now", SERVICE)
            got = {"on": systemctl("is-active", SERVICE).stdout.strip() == "active"}
            say("STILL RUNNING: systemctl --user status " + SERVICE if got["on"] else
                "Off: no chat can reach this telescope. (./ty chatlink revoke also ends their connections.)")
        elif args.do == "code":
            got = new_code(joined())
            say(f"{got['code']}\nGood once, for {got['minutes']} minutes. Type it only on the page your own chat opened.")
        elif args.do == "revoke":
            got = told(joined(), "revoke", {"link": args.what} if args.what else {})
            say(f"Ended {got['ended']} connection(s).")
        elif args.do in ("permit", "forbid"):
            if not args.what:
                raise interface.Refusal("INVALID_REQUEST", "Which chat? Its ID is in ./ty chatlink status.")
            got = permit(args.what, args.do == "permit")
            say(f"{args.what} {'may run a night, once one is armed' if args.do == 'permit' else 'only reads'}.")
        elif args.do == "status":
            kept = settings()
            got = {"joined": bool(kept), "running": systemctl("is-active", SERVICE).stdout.strip() == "active"}
            if kept:
                got |= told(kept, "links")
            say("Not joined to a relay." if not kept else
                f"{'On' if got['running'] else 'Off'}, as {got['name']}, at {got['url']}. {len(got['links'])} chat(s) connected.")
            for one in got.get("links", []):
                used = time.strftime("%d %b %H:%M", time.localtime(one["used"])) if one["used"] else "never"
                say(f"  {one['id']}  {one['client']} at {one['host']}, last used {used}")
        else:
            got = {"asked": records.lines(LOG, 30) if LOG.exists() else []}
            for r in got["asked"]:
                say(f"{time.strftime('%d %b %H:%M:%S', time.localtime(r['t']))}  {r['client']}: {r['method']} {r['what'] or ''} "
                    f"{r['arguments'] or ''} {'' if r['ok'] else 'REFUSED OR FAILED '}({r['seconds']:g} s)")
        return got

    interface.main(f"chatlink {args.do}", work, args.json)


if __name__ == "__main__":
    main()
