"""What the public connector's chats are answered: relay.PUBLIC's tools, kept short, with little that says where the telescope is.

Not run by itself: chatlink.py asks it when a question comes through the relay's /read door. The readings are the ones every
other way in gets (mcp_server.py, chattools.py); this names what of them goes out. What is said to be sent here is what the
privacy page says is sent: change them together (docs/development/public-directories.md).
"""
import csv
import json
import re
import time

import config
import interface
import relay

# A second net under the fields named one by one below: for an agent at the computer, or where the telescope or its files are.
LEFT_OUT = {"command", "live_state_command", "folder", "file", "site", "spot", "latitude", "longitude", "elevation", "airports", "log", "path"}
GRID = 0.5                      # degrees: positions are worked out for a corner of a net this wide, not for the site
NEAREST = 3
WORDS = 6000                    # characters of an answer that is plain text
_made = {}
READING = ("state", "observed_at", "age_s", "says", "why")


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


def coarse():
    """The site moved to the nearest half degree of latitude and longitude. However many positions are asked for, and however
    finely, they lead to that place and not to the telescope; and the sky's positions there differ by about a third of a degree at most."""
    site = (config.load() if config.FILE.exists() else config.example())["site"]
    return {**site, "name": "", "latitude": round(site["latitude"] / GRID) * GRID, "longitude": round(site["longitude"] / GRID) * GRID,
            "elevation_m": 0}


def _could(name):
    """Whether the telescope could point there, from the coarse place. No move is checked by this: a real one is, at the real site.
    Too low to point at is an answer to the question, not a failure."""
    import mount
    try:
        plan = mount.plan_goto(name, coarse())
    except interface.Refusal as no:
        if no.code == "TARGET_UNKNOWN":
            raise
        return {"allowed": False, "why": re.split(r"[;,.]?\s*not slewing", str(no), flags=re.I)[0].rstrip(" .") + "."}
    return {"allowed": True, "altitude_deg": round(plan["altitude_deg"]), **some(plan, "pier_side", "warnings")}


def _one(a):
    import mount
    found = mount.find_target(a["name"])
    hour_angle, dec, altitude = mount.where(found, coarse())
    return {**some(found, "id", "name", "kind"), "altitude_deg": round(float(altitude)), "dec_deg": round(float(dec), 1),
            "hours_past_highest": round(float(hour_angle) / 15, 1), "goto": _could(a["name"])}


def _plan():
    """Tonight's report for the coarse place, its weather too, kept five minutes. Times of rising and setting give a site away as heights
    do: from the real report, a month of plans would place the telescope within about 2 km (docs/development/public-directories.md)."""
    import agent
    import tonight
    if time.time() - _made.get("t", 0) > 300:
        cfg = config.load() if config.FILE.exists() else config.example()
        rep = tonight.build({**cfg, "site": coarse()}, demo=not config.FILE.exists())
        clear = agent.clear_spell(rep["weather"])
        _made.update(t=time.time(), rep=rep, clear=clear, skyline=bool(cfg.get("horizon", {}).get("skyline")))
    return _made


def _target(row):
    return {**some(row, "id", "name", "kind", "what", "observable_now", "best_time", "direction", "window", "tags"),
            "best_altitude_deg": round(row["best_altitude_deg"])}


def _sky(a):
    """No airport's name, height of cloud or minute of report, and how far only roughly: together they say which three airports they are."""
    import livestate
    got = livestate.sky()
    airports = got.get("airports") or []
    near = sorted((p for p in airports if p.get("km") is not None), key=lambda p: p["km"])[:NEAREST]
    told = [dict(some(p, "state"), age_min=5 * round(p.get("age_s", 0) / 300), says=re.sub(r" at \d+ ft", "", p["says"]),
                 distance="within 25 km" if p["km"] <= 25 else "within 75 km" if p["km"] <= 75 else "over 75 km") for p in near]
    # The security camera's look is left out: it is the house's, not the telescope's.
    return {"telescope_is": some(got.get("telescope_is") or {}, "where", "state"), "satellite": some(got.get("satellite") or {}, *READING),
            "nearby_airports": told or [some(p, "state", "why") for p in airports[:1]], "radar": some(got.get("radar") or {}, *READING, "rain_here"),
            "telescope_camera": some(got.get("telescope_camera") or {}, *READING, "sky"), "note": "Observed, not forecast."}


def _night(a):
    import agent
    made, much = _plan(), a.get("detail")
    rep, said = made["rep"], made["rep"]["weather"] or {}
    dark = {"level": rep["dark_level"], "start": rep["dark_start"], "end": rep["dark_end"], "hours": rep["dark_hours"]}
    out = {"date": rep["date"], **some({"verdict": said.get("verdict"), "clear_window": made["clear"], "clear_hours": said.get("clear_hours"),
                                        "mean_cloud_percent": said.get("mean_cloud")}, "verdict", "clear_window", "clear_hours", "mean_cloud_percent"),
           "darkness": dark, "moon": rep["moon"], "skyline_measured": made["skyline"],
           "best_tonight": [_target(t) for t in agent.big_targets(rep, limit=12 if much else 5)]}
    if much or not said:
        out["notes"] = said.get("notes") or ["no forecast available"]
    return {**out, "sunset": rep["sunset"], "sunrise": rep["sunrise"]} if much else out


def _targets(a):
    import agent
    got = agent.targets(a.get("limit", 10), a.get("kind"), a.get("now_only", False), rep=_plan()["rep"])
    return {"count": got["count"], "targets": [_target(t) for t in got["targets"]]}


def _equipment(a):
    """What is ready, and what is wrong: not the list of all that is right."""
    import agent
    import chattools
    got = chattools.work("check_equipment", a)
    wrong = {part: [c["message"] for c in rows if c["status"] != "ok"] for part, rows in got["components"].items()}
    return {"ready": got["ready"], "states": {k: v.get("state") for k, v in agent.status().items() if isinstance(v, dict)},
            "wrong": {part: said for part, said in wrong.items() if said}}


def _status(a):
    import agent
    got = agent.status()
    named = {"mount": ("state", "motion_locked", "last_plate_solve_age_s"), "camera": ("state", "newest_frame_age_s"),
             "imaging": ("state", "target", "captured", "accepted"), "solver": ("state",)}
    return {part: some(got.get(part) or {}, *keys) for part, keys in named.items()}


def _session(a):
    import mcp_server
    return some(mcp_server.TOOLS["get_current_session"][3](a), "state", "name", "object_kind", "planned", "exposure", "captured", "accepted", "rejected",
                "waiting", "reasons", "finished", "last", "latest", "integration", "acceptance_rate", "median_fwhm", "age")


def _guiding(a):
    import livestate
    got = livestate.guiding()
    return {"now": some(got["now"], *READING, "phd2_state", "equipment_connected"), "last_session": some(got["last_session"], *READING, "unit", "sessions"),
            "note": got["note"]}


def _light(a):
    """Only the table's columns that say how much light, one line a session."""
    import chattools
    said = chattools.work("get_light_collected", a)["said"]
    rows = list(csv.DictReader(said.splitlines()))
    wanted = [c for c in ("session", "filter", "exposure_s", "gain", "captured", "captured_min", "session_kept") if rows and c in rows[0]]
    if "session" not in wanted:
        return {"said": said}               # there is none, in words
    return {"sessions": [",".join(wanted)] + [",".join(r[c] or "" for c in wanted) for r in rows]}


def _picture(a):
    import chattools
    return some(chattools.work("get_picture", a), "taken", "_image")


def _said(name):
    """A tool that answers in lines of text: the text and nothing else."""
    def run(a):
        import chattools
        return some(chattools.work(name, a), "said")
    return run


# One for each of relay.PUBLIC, naming what it sends: a field added to a reading is not sent until it is named here.
HOW = {"get_status": _status, "get_sky_now": _sky, "get_night_plan": _night, "list_targets": _targets, "get_target": _one,
       "simulate_goto": lambda a: _could(a["target"]), "get_current_session": _session, "get_guiding": _guiding, "get_schedule": _said("get_schedule"),
       "get_night_results": _said("get_night_results"), "get_light_collected": _light, "get_picture": _picture, "check_equipment": _equipment}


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
    result = interface.run(name, lambda: HOW[name](checked(name, given)))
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
