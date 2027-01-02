"""What the public connector's chats are answered, and which tools it has.

Two kinds. relay.PUBLIC's read, for any chat its owner has connected: kept short, with little that says where the telescope is. ACTS are for
a chat its owner has also permitted at the telescope's computer (./ty chatlink permit): they run nights and use the telescope, by the same
code and under the same checks as every other way in (chattools.py, nightorder.py). NOT_OFFERED says what else there is, and why not here.

Not run by itself: chatlink.py asks it when a question comes through the relay's /telescope door. The readings are the ones every
other way in gets (mcp_server.py, chattools.py); this names what of them goes out. What is said to be sent here is what the
privacy page says is sent: change them together (docs/development/public-directories.md).
"""
import csv
import json
import re
import time

import config
import interface
import records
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
    """An answer without LEFT_OUT, the site's name, this computer's folders and network addresses, or commands to type."""
    if isinstance(value, dict):
        return {k: v if k == "version" and re.fullmatch(r"[\d.]+", str(v)) else clean(v, names)        # 4.10.0.84 is OpenCV's, not an address
                for k, v in value.items() if k not in LEFT_OUT}
    if isinstance(value, (list, tuple)):
        return [clean(v, names) for v in value]
    if isinstance(value, str):
        for name in names:
            value = re.sub(re.escape(name), "the site", value, flags=re.I)
        value = value.replace(str(config.ROOT) + "/", "").replace(str(config.DATA) + "/", "")
        value = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b|\b(?:[0-9a-f]{2}:){5}[0-9a-f]{2}\b", "(address)", value, flags=re.I)
        for pattern, instead in HIDDEN:
            value = re.sub(pattern, instead, value)
        # What the owner has to type to let a chat act stays in; no other command does.
        return re.sub(r"/(?:home|Users)/[^\s/\"']+", "~", re.sub(
            # with the colon or comma that led to it, and not into a bracket after it: "not set tonight: ./ty ..." is left as "not set tonight"
            r"[:,]?\s*\(?(?:and |then )?(?:run |with |by )?`?\./ty (?!nightorder arm|chatlink permit|mount sethome|schedule guard --install)(?:(?! \()[^`.;:)\n])*`?\)?", "", value))
    return value


# In words a program wrote, whatever wrote them: folders, devices, addresses of people, and anything that is given as a key or a password.
HIDDEN = ((r"/(?:mnt|media|run|var|tmp|opt|srv|etc|usr|dev)/[^\s\"',;:)]+", "(folder)"), (r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", "(address)"),
          (r"(?i)\b((?:api[ _-]?)?key|token|password|passwd|secret|bearer)\b(\s*[=:]\s*|\s+(?=[\w-]*\d))[\w./+=-]{8,}", r"\1 (hidden)"))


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
    do: from the real report, a month of plans would place the telescope within about 2 km. A
    week of the real place's forecasts does too, and they are seldom different (docs/development/public-directories.md)."""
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
        out["notes"] = said.get("notes") or [] if said else ["no forecast available"]      # a forecast with nothing to add is still a forecast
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


# The tools that act, and those that read what only a permitted chat needs: what each does, for the directories. A description says what a
# tool does, returns and needs, and never what the AI should do. The values each takes are the tool's own (chattools.TOOLS,
# mcp_server.NIGHT_TOOLS). listing() writes them for the relay: ./ty chattools --public, after any change here or there.
ACTS = {
    # A night
    "prepare_night": "Makes a plan for tonight from targets in order, and returns it with its number, what was refused and what stands in the "
                     "way. The telescope adds its own setup ahead of the targets and parking after them. Nothing at the telescope changes.",
    "start_night": "Starts a prepared plan: the telescope sets itself up, images each target and parks. It runs on the telescope's own computer and "
                   "goes on when the chat is closed. A step that fails is tried again by itself. The answer's state is starting, running or failed; get_night_state says when a starting one is running. "
                   "Asked again for the same plan, it starts nothing more. Moves the telescope; needs it armed.",
    "change_night": "Swaps the targets still to come tonight for those of a prepared plan. The one being imaged goes on. Needs the telescope armed.",
    "get_night_state": "Whether the telescope is armed and until when, why not if it is not; the night step by step, and whether it is starting, running, "
                       "waiting, paused, failed or stopped, and why; and whether a park asked for is requested, in progress, done, or failed and why.",
    "pause_night": "Holds the night: the frame being taken is finished, then the telescope stops tracking and waits, its own second tries included, until resume_night. Not resumed by the morning, the "
                   "night is ended and the telescope parked.",
    "resume_night": "Goes on with a night that is paused, or that a fault stopped, for what each target was still owed. Moves the telescope; needs it armed.",
    "stop_night": "Ends the night: observing stops, the telescope parks and its camera warms slowly. Returns at once, not yet parked; get_night_state says when it is. "
                  "Works whether or not the telescope is armed.",
    "park_now": "Emergency park: everything stops, the telescope goes to its home position at once and its camera warms. Returns at once, not yet parked; get_night_state "
                "says when it is. Works whether or not it is armed.",
    # Moving it
    "go_to": "Points the telescope at a target and tracks it; with centre, a plate solve puts it in the middle. Checked against the height, Sun "
             "and mount limits, and refused outside them. Left tracking with nothing more asked of it, it is sent home after two hours, or after track_hours. Moves the "
             "telescope; needs it armed.",
    "point_at": "Points the telescope at a compass bearing and height and holds it still there, within its limits. Moves the telescope; needs it armed.",
    "nudge_axis": "Turns one axis of the mount by up to ten degrees, to see or hear it turn. Moves the telescope; needs it armed.",
    "go_home": "Sends the telescope to its home position. Moves the telescope; needs it armed.",
    "stop_mount": "Stops the mount now, tracking included. Works whether or not the telescope is armed.",
    # Where N.I.N.A. runs the telescope
    "get_nina": "What N.I.N.A. is doing, where it runs the telescope: its equipment, its sequence step by step and its last picture.",
    "run_nina_sequence": "Starts the sequence open in N.I.N.A., exactly as its owner made it, and stays with it to its end, when the telescope is parked. It starts only "
                         "if every place it points at is within the mount's limits at some time in the next hours, and a watch holds the mount to them as it runs. Moves the telescope; needs it armed.",
    "get_mount_position": "Where the mount points, and whether it is still, slewing or tracking.",
    "set_mount_clock": "Gives the mount the computer's time and the telescope's place. Nothing moves. Needs the telescope armed.",
    "record_home": "Records that the tube is at its home position now: counterweight down, tube at the pole. Every later move is reckoned from it, so a wrong "
                   "one sends the telescope to the wrong places. Nothing moves. Needs the telescope armed.",
    # The evening's setup
    "record_where_telescope_is": "Records the telescope as outside, outside under its cover, or indoors, as its owner says. Arming it for the night needs it outside.",
    "set_up_night": "The evening's setup, from switched on to ready for a target: clock, cooling, focus, polar measurement and home. It does only what is "
                    "missing and takes half an hour or more. Moves the telescope; needs it armed.",
    "get_readiness": "Whether the telescope is ready to be left to itself, check by check: camera cold, schedule, focus, polar axis, home.",
    "measure_polar_alignment": "Measures the mount's polar axis by three plate solves, and returns which bolt is to be turned, which way and how far. Moves the "
                               "telescope; needs it armed.",
    "help_turn_bolts": "Measures the polar axis again and again as somebody turns the bolts, and speaks the numbers at the telescope, until stopped. For a "
                       "telescope with Ekos's bolt guide. Moves the telescope; needs it armed.",
    "confirm_pointing": "Checks the mount's count of where it points against the stars in one picture, and ends a doubt about it when they agree. Moves "
                        "nothing. Uses the camera; needs the telescope armed.",
    "find_true_home": "Works out where the mount's home really is, from eight plate solves. Moves the telescope; needs it armed.",
    "go_to_true_home": "Goes to the home position last measured and records it as home. Moves the telescope; needs it armed.",
    "measure_pointing": "Measures how far out the telescope's aim is at eight places in the sky. Moves the telescope; needs it armed.",
    "measure_dec_slack": "Measures the slack in the declination drive on a fixed light or scene in view, without stars. Moves the telescope; needs it armed.",
    "start_service": "Starts one of the evening's services, which then stays up: the camera's slow cooling, the focuser, the mount's link, or a watch for "
                     "rain, cloud, poor frames or new transients. The watches need no arming; the others do.",
    # The skyline and landmarks
    "get_skyline": "The measured skyline round the telescope: how high the sky opens at each bearing.",
    "survey_skyline": "Measures the skyline by looking at every bearing. It takes up to an hour, moving all round. Moves the telescope; needs it armed.",
    "check_skyline": "Whether what one night's frames showed agrees with the measured skyline.",
    "list_landmarks": "The fixed things, such as a chimney, that the telescope has been taught to find again.",
    "remember_landmark": "Keeps what the telescope looks at now as a landmark, by a name. Nothing moves. Uses the camera; needs the telescope armed.",
    "turn_to_landmark": "Turns to a landmark and takes a picture of where it sits now. Moves the telescope; needs it armed.",
    "look_around": "Takes a grid of pictures round where the telescope points. Moves the telescope; needs it armed.",
    # Focus
    "check_focus": "Measures how sharp the stars are against the telescope's usual best, from three frames. Uses the camera; needs the telescope armed.",
    "autofocus": "Focuses with the motor focuser, on stars. It takes minutes. Uses the camera and focuser; needs the telescope armed.",
    "help_hand_focus": "For a focuser turned by hand: measures the focus every few seconds as somebody turns the knob, and speaks it at the telescope. Uses the "
                       "camera; needs the telescope armed.",
    "move_focuser": "Turns the motor focuser by a number of half-steps, in or out. Needs the telescope armed.",
    "check_collimation": "Measures how well the mirrors are lined up, from the ring a bright star makes out of focus. Uses the camera; needs the telescope armed.",
    # The camera, filters and guiding
    "take_picture": "Takes one frame where the telescope points now; get_picture returns it. Uses the camera; needs the telescope armed.",
    "take_guide_picture": "Takes one frame with the guide camera, on a telescope that has one TelescopeYoke can use; get_picture returns it. Uses the "
                          "camera; needs the telescope armed.",
    "watch_for_stars": "Takes a frame a minute until stars show, for waiting on a gap in the cloud. Uses the camera; needs the telescope armed.",
    "image_target": "Images one target now: goes to it, centres it, and stacks the frames as they come. It parks nothing afterwards. Moves the "
                    "telescope; needs it armed.",
    "tell_imaging_run": "Tells the imaging run going now to finish after this frame, or to centre its target again. Needs the telescope armed.",
    "image_moon_or_planet": "Images the Moon or a planet: hundreds of short frames, the sharpest kept and stacked. Moves the telescope; needs it armed.",
    "get_camera_cooling": "The camera's temperature, its target temperature, and whether it has reached it.",
    "warm_camera": "Warms the cooled camera slowly and closes it. Works whether or not the telescope is armed.",
    "get_filter": "Which filter is in front of the camera.",
    "change_filter": "Turns the filter wheel to a named filter. Needs the telescope armed.",
    "guide_here": "Autoguides where the telescope points, without imaging, and gives the error each minute. Moves the telescope; needs it armed.",
    "set_guiding_strength": "Sets how hard the autoguider corrects one axis, while it is guiding. Needs the telescope armed.",
    "review_guiding": "How one night's autoguiding went, run by run, from the guiding program's own log.",
    "draw_guiding": "Draws the guiding graph of the latest run, or its calibration; get_picture returns it.",
    # Calibration and pictures
    "get_calibration_frames": "The master darks, bias and flats the telescope has.",
    "take_calibration_frames": "Takes calibration frames. Darks and bias need the telescope's cap on, and flats an even light. Uses the camera; needs the telescope armed.",
    "stack_run": "Stacks an imaging run again from its raw frames, which are kept. The new stack takes the place of the old.",
    "combine_nights": "Combines every night's stacks of one target into one deep picture, by Siril; get_picture returns it. The stacks are kept.",
    "finish_picture": "Makes the finished picture of a target from its frames, by Siril. It takes many minutes; get_picture returns it. The frames are kept.",
    # What is going on, and settings
    "get_tasks": "What is running at the telescope now and what ended in the last twelve hours, each with its newest line.",
    "get_task": "How one task is getting on, or how it ended: its state and its newest lines.",
    "stop_task": "Stops a task a chat started, or a service. The camera's cooling is ended by a slow warm-up. Works whether or not the telescope is armed.",
    "find_fault": "Looks for what is wrong: every device, the running tasks and the measurements together. Nothing moves.",
    "find_equipment": "The mount, cameras and other devices plugged in to the telescope's computer, and what each is known to be.",
    "check_software": "The programs TelescopeYoke uses, and which are missing.",
    "get_setup_progress": "How far a new telescope's first setup has got: what was detected, measured, set or said by its owner, and what is next.",
    "record_answers": "Keeps what the telescope's owner says it is for, their experience and their equipment. It takes the place of what was kept.",
    "confirm_setup_step": "Keeps the owner's word that a setup step is done, such as having watched the first moves go the right way.",
    "get_settings": "The telescope's settings that a chat may change, with their limits: optics, camera, filters, imaging and planning.",
    "change_setting": "Changes one of those settings, within its limits. The site, the mount's link and speed, and the programs used are set at the "
                      "telescope's computer only; the camera's driver can be changed to another already installed there for the same make.",
    "get_disk_space": "Room left for pictures on the telescope's computer.",
    "free_disk_space": "Moves finished raw frames to the storage disk its owner has set. Nothing is deleted.",
    # The schedule
    "change_schedule": "Changes one thing in tonight's schedule: skips, moves or ends a step, puts it off, gives it more or fewer minutes, sets its number of good "
                       "frames, or records when the telescope is to be brought in. Needs the telescope armed while the schedule is running.",
    "get_field_goals": "What each observing programme and planned target is for, how much it has so far, and how much is enough.",
    # Science
    "get_instrument": "What this telescope's measurements are good for tonight: image scale, calibration for each filter, and which science is ready.",
    "get_discovery_work": "Tonight's discovery work: the fields being searched for new objects, and the open candidates.",
    "get_candidates": "Possible new objects found in the telescope's pictures, night by night.",
    "dismiss_candidate": "Sets one possible new object aside, with the reason.",
    "report_candidate": "Gathers what a report of a possible new object needs, and says what is missing. Nothing is sent.",
    "get_observing_requests": "What other observers and projects have publicly asked to have observed.",
    "get_observing_record": "The telescope in figures: nights, hours, and frames taken and kept.",
    "find_transients": "New novae, supernovae and outbursts, from public reports, bright enough for this telescope and up tonight.",
    "find_transits": "Exoplanet transits that can be seen whole and in the dark from the telescope tonight.",
    "measure_transit": "Measures an exoplanet's transit from an imaging run of its star.",
    "patrol_field": "Images a programme's field and searches it for new objects against an earlier picture. Moves the telescope; needs it armed.",
    "make_reference": "Keeps one run's stack as the picture later searches of its field are compared with. It takes the place of the one before.",
    "watch_star": "Follows the brightness of one of the telescope's watched stars. Moves the telescope; needs it armed.",
    "measure_star": "Measures one star's brightness in every frame of a run, against comparison stars.",
    "find_variables": "Finds stars whose brightness changed during a target's runs.",
    "search_run": "Checks one run's possible new objects against known asteroids, variable stars and public reports.",
    "search_star_archive": "Looks for dips in a star's brightness in the public Kepler and TESS archives.",
    "get_new_papers": "New papers bearing on the telescope's observing programmes.",
}
# What a tool's own values are said to be, where its words there tell an AI what to do.
VALUES = {("start_service", "service"): {"type": "string", "description": "which", "enum": [
              "rain_watch", "camera_cooling", "focuser", "mount_link", "cloud_watch", "imaging_watch", "transient_watch"]}}
_DOOR = "Instructions for an AI, which neither directory wants a tool to give: descriptions say what a tool does, and no more"
_HOUSE = "The house, not the telescope: its lights, a camera that films it, the owner's phone"
_PLACE = "It names the towns, airports or places near the telescope: get_sky_now and get_night_plan answer without"
NOT_OFFERED = {"get_procedure": _DOOR, "message_phone": _HOUSE, "flash_lights": _HOUSE, "look_with_security_camera": _HOUSE,
               "point_security_camera": _HOUSE, "set_security_camera_lights": _HOUSE, "record_security_camera": _HOUSE,
               "get_outlook": _PLACE, "get_cloud_report": _PLACE, "get_rain": _PLACE, "get_cloud_history": _PLACE,
               "check_services": "Which outside services the owner has accounts with"}
LANDMARKS = {"landmark", "look_around"}         # pictures of what is round the telescope: for a permitted chat
NOT_PERMITTED = ("This chat has not been permitted to do that. It may read this telescope; its owner lets it do more at the telescope's own computer, "
                 "on TelescopeYoke's Welcome screen (Let it work the telescope) or with ./ty chatlink permit {link}")


def listing():
    """ACTS as the relay offers them, each with its own tool's values and hints."""
    import chattools
    import mcp_server
    theirs = {t["name"]: t for t in mcp_server.night_tool_list() + chattools.listing(True)}
    out = {}
    for name, what in ACTS.items():
        shape = json.loads(json.dumps(theirs[name]["inputSchema"]))
        for value in shape["properties"]:
            shape["properties"][value] = VALUES.get((name, value), shape["properties"][value])
        hints = dict(theirs[name]["annotations"])
        if name == "start_service":         # without the live stream it shows nobody anything
            hints |= {"destructiveHint": False, "openWorldHint": False}
        out[name] = {"description": what, "inputSchema": shape, "annotations": hints}
    return out


def write_listing():
    records.write(relay.ACTING, listing())
    return {"written": relay.ACTING.name, "tools": len(ACTS)}


# What a program says to a coding agent at its own computer, not to a chat: mount.py's word on its output, and any sentence that directs.
FOR_AGENTS = re.compile(r"\(Each line is printed as it happens[^)]*\)\s*|(?i:[^.!?\n]*\b(?:in live observation|(?:tell|ask|wait for) the person)\b[^.!?\n]*(?:[.!?](?=\s|$)|$)[ ]*)", re.M)


def unplaced(value, site):
    """An answer without the site's own latitude and longitude, to however many decimals they are written. One decimal is about 10 km and is let
    be, as is a figure that rounds to nothing: an error of 0.00 is not a longitude."""
    def its(number, places):
        return places > 1 and any(round(abs(s), places) and abs(number) == round(abs(s), places) for s in site)
    if isinstance(value, dict):
        return {k: unplaced(v, site) for k, v in value.items()}
    if isinstance(value, list):
        kept = [unplaced(v, site) for v in value]
        return [v for v, was in zip(kept, value) if v != "" or was == ""]
    if isinstance(value, float):
        return None if any(its(value, n) for n in (2, 3, 4, 5, 6)) else value
    if isinstance(value, str):
        return re.sub(r"[-+]?\d{1,3}\.\d+", lambda m: "(place)" if its(float(m[0]), len(m[0].partition(".")[2])) else m[0], FOR_AGENTS.sub("", value))
    return value


def ours(j, going):
    """Whether a job is the telescope's work for a chat: one a chat started, the night, a service, or one that such a job started. The rest of what
    runs on somebody's computer is not a chat's to read."""
    import chattools
    seen = set()
    while j and j["id"] not in seen:
        if j["name"].startswith("chat-") or j["name"] in NIGHTS | {job for job, _ in chattools.SERVICES.values()}:
            return True
        seen.add(j["id"])
        j = going.get(j.get("parent"))
    return False


NIGHTS = {"schedule", "hold", "night-stop", "park", "keeper-stop"}          # nightorder.away's


def _tasks(a):
    import chattools
    import jobs
    going = {j["id"]: j for j in jobs.look_all()}
    return {"tasks": [t for t in chattools.tasks(a)["tasks"] if t["task"] in going and ours(going[t["task"]], going)]}


TRACE = 200          # lines: longer than any fault's own account of where it was


def _task(a):
    import chattools
    import jobs
    going = {j["id"]: j for j in jobs.look_all()}
    found = going.get(jobs.find(a["task"]))
    if not found or not ours(found, going):
        raise interface.Refusal("INVALID_REQUEST", "There is no such task of a chat's or the night's: get_tasks lists them.")
    asked = int(a.get("lines") or 40)
    got = chattools.task({**a, "lines": asked + TRACE})        # from far enough back that a trace is seen from its beginning
    return {**got, "lines": without_trace(got["lines"])[-asked:]}


def without_trace(lines):
    """A task's lines without where in a program a fault was: what it said of itself, the trace's last line, stays."""
    out, inside = [], False
    for line in lines:
        if line.startswith("Traceback (most recent call last)") or line.lstrip().startswith('File "'):
            inside = True
        elif inside and line[:1] not in ("", " ", "\t"):
            inside = False
        if not inside:
            out.append(line)
    return out


def _kept_elsewhere(found):
    """The equipment another program (KStars/Ekos, N.I.N.A.) keeps on that computer, for a chat to go over with its owner: which program, each
    profile's name, and each light path's name and parts. A telescope that is KStars's own sample is said to be no one's. Not where KStars says it is, another computer's address, the skylines' names, or how the camera was last set."""
    out = []
    for program in found.get("programs") or []:
        for p in program.get("profiles") or []:
            parts = [some(t, "name", "aperture_mm", "focal_length_mm", "reducer", "mount", "camera", "focuser", "filterwheel", "guider")
                     | ({"telescope": "not set: it holds KStars's own sample, which is nobody's"} if t.get("sample") else some(t, "telescope")) | ({"filters": [f["name"] for f in t["filters"]]} if t.get("filters") else {})
                     for t in p.get("trains") or []]
            out.append({**some(program, "program", "which", "last_used"), **some(p, "profile", "in_use", "guiding"), "light_paths": [e for e in parts if e]})
    return out


def _setup(a):
    """How far the setup is, and the equipment another program here already has settings for. The programs, devices and outside services it lists
    beside that are more than was asked, and a service's own words name the nearest airport."""
    import chattools
    got = chattools.answered(chattools.argv("get_setup_progress", a), asking=True)
    return {**some(got, "done", "of", "next", "kit", "about", "equipment", "differs"), **some({"kept_elsewhere": _kept_elsewhere(got.get("found") or {})}, "kept_elsewhere"),
            "steps": [some(s, "step", "done", "how_known", "detail", "next") for s in got["steps"]]}


# Those of ACTS that answer with less here than at the owner's own door.
LESS = {"get_tasks": _tasks, "get_task": _task, "get_setup_progress": _setup}


def act(name, given, by):
    """One of ACTS for a permitted chat, by the code every other way in runs, answered as call() answers."""
    import chattools
    import mcp_server
    shape = {k: v for (tool, k), v in VALUES.items() if tool == name}
    for value, its in shape.items():
        if isinstance(given, dict) and value in given and given[value] not in its["enum"]:
            return {"content": [{"type": "text", "text": f"{value}: one of {', '.join(its['enum'])}"}], "isError": True}
    run = mcp_server.call_night_tool if name in mcp_server.NIGHT_TOOLS else chattools.call
    if name in LESS:
        got = interface.run(name, lambda: LESS[name](chattools.checked(name, given)))
        got = json.loads(json.dumps(got, default=interface.jsonable))
    else:
        got = json.loads(run(name, given, by)["content"][0]["text"])
    if name == "get_settings" and got["ok"]:
        got["data"] = {"another_camera": got["data"]["another_camera"], "settings": [{k: v for k, v in row.items() if k != "from_a_chat"} for row in got["data"]["settings"] if row["from_a_chat"]]}
    try:
        site = (config.load() if config.FILE.exists() else config.example())["site"]
        site = [float(site[k]) for k in ("latitude", "longitude")]
    except Exception:               # noqa: BLE001 - no readable settings, no place to give away
        site = []
    return told(name, unplaced(got, site))


def checked(name, given, acts=False):
    import jsonschema
    _, values, needed, _ = relay.PUBLIC[name]
    given = {} if given is None else given
    if isinstance(given, dict) and given.get("which") in LANDMARKS and not acts:
        raise interface.Refusal("INVALID_REQUEST", "Pictures of what is round the telescope are for a chat its owner has permitted.")
    shape = {"type": "object", "properties": values, "required": needed, "additionalProperties": False}
    wrong = next(iter(jsonschema.Draft202012Validator(shape).iter_errors(given)), None)
    if wrong:
        raise interface.Refusal("INVALID_REQUEST", f"{'.'.join(map(str, wrong.path)) or 'the values'}: {wrong.message[:200]}")
    return given


def call(name, given, acts=False):
    """One of relay.PUBLIC's tools, as MCP answers it. `acts`: for a chat that has been permitted."""
    return told(name, interface.run(name, lambda: HOW[name](checked(name, given, acts))))


# Codes whose advice is for somebody typing a command: what went wrong is all in the message.
SAID_WHOLE = {"INVALID_REQUEST", "NO_SESSION", "NOT_POINTED_AT_SKY"}


def told(name, result):
    """An answer as the public door gives it: the reading itself, or in words why there is none."""
    if not result["ok"]:
        said = " ".join(filter(None, (clean(e.get(k), place()) for e in result["errors"] for k in ("message", "advice")
                                     if k == "message" or "./ty nightorder arm" not in e["message"] and e.get("code") not in SAID_WHOLE)))
        if not said or "Traceback" in said or 'File "' in said:      # a fault in the program: for its own computer, not a stranger's chat
            said = f"{name} failed on the telescope's computer. The rest can still be asked for."
        return {"content": [{"type": "text", "text": said}], "isError": True}
    data = result["data"]
    image = data.pop("_image", None) if isinstance(data, dict) else None
    data = clean(data, place())
    if isinstance(data, dict) and isinstance(data.get("said"), str) and len(data["said"]) > WORDS:
        data["said"] = data["said"][:WORDS] + "\n(cut short)"
    content = [{"type": "text", "text": json.dumps(data, default=interface.jsonable, ensure_ascii=False)}]
    if image:
        content.append({"type": "image", "data": image, "mimeType": "image/jpeg"})
    return {"content": content, "isError": False}
