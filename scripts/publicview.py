"""What the public connector's chats are answered: relay.PUBLIC's tools, kept short, with nothing that says where the telescope is.

Not run by itself: chatlink.py asks it when a question comes through the relay's /read door. The readings are the ones every
other way in gets (mcp_server.py, chattools.py); this chooses what of them goes out. What is said to be sent here is what the
privacy page says is sent: change them together (docs/development/public-directories.md).
"""
import json
import re

import config
import interface
import relay

# Fields that are for an agent at the computer, or say where the telescope or its files are.
LEFT_OUT = {"command", "live_state_command", "folder", "site", "spot", "latitude", "longitude", "elevation", "airports", "log", "path"}
NEAREST = 3
WORDS = 6000                    # characters of an answer that is plain text


def place():
    """The site's name as its owner wrote it, and the part before a bracket: often a town."""
    try:
        name = str((config.load() if config.FILE.exists() else config.example())["site"].get("name") or "").strip()
    except Exception:           # no readable settings, no name to give away
        return []
    return sorted({n for n in (name, name.partition("(")[0].strip()) if len(n) > 2}, key=len, reverse=True)


def clean(value, names=()):
    """An answer without LEFT_OUT, the site's name, this computer's folders, or commands to type."""
    if isinstance(value, dict):
        return {k: clean(v, names) for k, v in value.items() if k not in LEFT_OUT}
    if isinstance(value, (list, tuple)):
        return [clean(v, names) for v in value]
    if isinstance(value, str):
        for name in names:
            value = re.sub(re.escape(name), "the site", value, flags=re.I)
        value = value.replace(str(config.ROOT) + "/", "").replace(str(config.DATA) + "/", "")
        return re.sub(r"/(?:home|Users)/[^\s/\"']+", "~", re.sub(r"\s*\(?(?:run |with |by )?`?\./ty [^`.;:)\n]*`?\)?", "", value))
    return value


def some(row, *keys):
    return {k: row[k] for k in keys if row.get(k) not in (None, "", [])}


def _target(row):
    return some(row, "id", "name", "kind", "what", "observable_now", "best_time", "best_altitude_deg", "direction", "window", "tags")


def _sky(a):
    import livestate
    got = livestate.sky()
    got.pop("security_camera", None)        # the house's, not the telescope's
    near = sorted(got.pop("airports", None) or [], key=lambda p: p.get("km") or 1e9)[:NEAREST]
    # Without its name, and its distance only roughly: three of them exactly would say where the telescope is.
    got["nearby_airports"] = [dict(some(p, "state", "observed_at", "age_s", "says", "why"), distance="within 25 km" if p["km"] <= 25 else
                                   "within 75 km" if p["km"] <= 75 else "over 75 km") for p in near if p.get("km") is not None]
    for part in got.values():
        if isinstance(part, dict):
            part.pop("detail", None)
    got["note"] = "Observed, not forecast."
    return got


def _night(a):
    import agent
    got, much = agent.night(), a.get("detail")
    out = some(got, "date", "verdict", "clear_window", "clear_hours", "mean_cloud_percent", "darkness", "moon", "skyline_measured")
    out["best_tonight"] = [_target(t) for t in got["best_tonight"][:12 if much else 5]]
    if much:
        out |= some(got, "notes", "sunset", "sunrise", "sky_brightness_mag_arcsec2")
    return out


def _targets(a):
    import agent
    got = agent.targets(a.get("limit", 10), a.get("kind"), a.get("now_only", False))
    return {"count": got["count"], "targets": [_target(t) for t in got["targets"]]}


def _goto(a):
    """Too low to point at is an answer to the question, not a failure."""
    import mcp_server
    try:
        return {"allowed": True, "plan": mcp_server._simulate(a["target"])}
    except interface.Refusal as no:
        if no.code == "TARGET_UNKNOWN":
            raise
        return {"allowed": False, "why": str(no)}


def _equipment(a):
    """What is ready, and what is wrong: not the list of all that is right."""
    import agent
    got = _plain("check_equipment")(a)
    wrong = {part: [c["message"] for c in rows if c["status"] != "ok"] for part, rows in got["components"].items()}
    return {"ready": got["ready"], "states": {k: v.get("state") for k, v in agent.status().items() if isinstance(v, dict)},
            "wrong": {part: said for part, said in wrong.items() if said}}


def _plain(name):
    """One of the ordinary tools, as it is."""
    def run(a):
        import chattools
        import mcp_server
        return mcp_server.TOOLS[name][3](a) if name in mcp_server.TOOLS else chattools.work(name, a)
    return run


HOW = {"get_sky_now": _sky, "get_night_plan": _night, "list_targets": _targets, "simulate_goto": _goto, "check_equipment": _equipment}


def checked(name, given):
    import jsonschema
    _, values, needed, _ = relay.PUBLIC[name]
    given = {} if given is None else given
    shape = {"type": "object", "properties": values, "required": needed, "additionalProperties": False}
    wrong = next(iter(jsonschema.Draft202012Validator(shape).iter_errors(given)), None)
    if wrong:
        raise interface.Refusal("INVALID_REQUEST", f"{'.'.join(map(str, wrong.path)) or 'the values'}: {wrong.message[:200]}")
    return given


def call(name, given):
    """One of relay.PUBLIC's tools, as MCP answers it: the reading itself, or in words why there is none."""
    result = interface.run(name, lambda: (HOW.get(name) or _plain(name))(checked(name, given)))
    if not result["ok"]:
        said = " ".join(filter(None, (clean(e.get(k), place()) for e in result["errors"] for k in ("message", "advice"))))
        if not said or "Traceback" in said or 'File "' in said:      # a fault in the program: for its own computer, not a stranger's chat
            said = f"{name} failed on the telescope's computer. The rest can still be asked for."
        return {"content": [{"type": "text", "text": said}], "isError": True}
    data = result["data"]
    image = data.pop("_image", None)
    data = clean(data, place())
    if isinstance(data.get("said"), str) and len(data["said"]) > WORDS:
        data["said"] = data["said"][:WORDS] + "\n(cut short)"
    content = [{"type": "text", "text": json.dumps(data, default=interface.jsonable, ensure_ascii=False)}]
    if image:
        content.append({"type": "image", "data": image, "mimeType": "image/jpeg"})
    return {"content": content, "isError": False}
