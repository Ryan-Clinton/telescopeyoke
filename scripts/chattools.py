#!/usr/bin/env python3
"""What an ordinary chat may ask of the telescope, beyond its state and running a night (mcp_server.py has those).

    ./ty chattools            every tool, and how far it reaches
    ./ty chattools --missing  the project's commands no chat reaches, each with its reason
    ./ty chattools --try      every tool that only reads, asked for real: how long it took and what came back
    ./ty chattools --public   write the public connector's list of tools that act, for the relay (publicview.ACTS)
    ./ty chattools --json     the lists

One table. A tool has a name, values that are checked, and one of this project's own commands: nothing a chat sends is ever a
command, an option or a path. What takes long runs as a job (./ty jobs), and the chat follows it with get_tasks and get_task.
chatlink.py offers these. The motion lock, the limits, the claim on the mount, the dry runs and the cooling ramp are in the
commands themselves, where every other way in meets them too. What the table holds came from what was asked for on thirteen
December nights at the telescope (docs/development/night-from-a-chat.md).

How far a tool reaches:
  read     looks only. Offered to every connected chat
  look     asks a device where it is. For a chat permitted at the telescope's computer (./ty chatlink permit)
  work     writes files here, keeps the person's own word, or uses the lights and the security camera. The same
  plan     changes the schedule. The same, and armed while the schedule is running
  camera   uses the telescope's camera, focuser or wheel. Permitted and armed (./ty nightorder arm; --indoors for these alone)
  move     moves the mount. Permitted, armed with the telescope outside, after a dry run where the command has one
  always   stops something. For a permitted chat, armed or not
While a night is running and not paused, camera and move are the night's own.
"""
import argparse
import base64
import io
import json
import re
import subprocess
import time
from pathlib import Path

import config
import host
import interface

LEVELS = ("read", "look", "work", "plan", "camera", "move", "always")
ANSWER_S = 75                   # the relay gives up at 90
MOST = 40_000                   # characters of an answer
PICTURE_PX, PICTURE_BYTES = 1100, 90_000
NAME, ID = r"^[A-Za-z0-9][\w .+*'()-]{0,59}$", r"^[A-Za-z0-9][\w.:+-]{0,60}$"
SESSION, CLOCK = r"^[A-Za-z0-9][\w.+-]{0,80}(/[A-Za-z0-9][\w.+-]{0,60})?$", r"^([01]\d|2[0-3]):[0-5]\d$"
# The procedures an agent works from, for a chat, which has none of them in its instructions.
PROCEDURES = ("first-night", "nightly-setup", "focus", "polar-align", "imaging-run", "discovery-night", "end-of-night", "cloudy-day",
              "morning-summary", "troubleshoot")
# name: (its job's name, its command)
SERVICES = {"rain_watch": ("rainwatch", ["rain", "--watch", "--every", "5", "--until", "in", "--wake"]),
            "camera_cooling": ("keeper", ["keeper", "start"]), "focuser": ("myfp2", ["myfp2", "serve"]),
            "mount_link": ("eqmod", ["indimount", "serve"]), "cloud_watch": ("skycam", ["skycam", "watch"]),
            "imaging_watch": ("watch-run", ["runwatch", "--follow"]), "transient_watch": ("transients", ["brokers", "--watch"]),
            "live_stream": ("stream", ["stream", "watch", "--tonight"])}
NOT_PRETEND = {"rain_watch", "camera_cooling", "focuser", "mount_link", "cloud_watch", "live_stream"}      # services
WATCHES = {"rain_watch", "cloud_watch", "imaging_watch", "transient_watch"}     # they look and warn, and use nothing: never held for arming
DURING = {"tell_imaging_run", "start_service"}      # of use to a night that is running


def text(what, pattern=NAME):
    return {"type": "string", "description": what, "pattern": pattern}


def words(what, most=200):
    return {"type": "string", "description": what, "minLength": 1, "maxLength": most, "pattern": r"^[^-]"}


def number(what, low, high, whole=False):
    return {"type": "integer" if whole else "number", "description": what, "minimum": low, "maximum": high}


def one_of(what, *these):
    return {"type": "string", "description": what, "enum": list(these)}


def yes(what):
    return {"type": "boolean", "description": what}


def options(a, **flags):
    """--flag value for each value given; a bare --flag for a True."""
    out = []
    for key, flag in flags.items():
        if a.get(key) is True:
            out.append(flag)
        elif a.get(key) not in (None, False, ""):
            out += [flag, f"{a[key]:g}" if isinstance(a[key], float) else str(a[key])]
    return out


def refuse(said, code="INVALID_REQUEST"):
    raise interface.Refusal(code, said)


def target(a):
    """The catalogue's own name for a target, which is what the commands are given."""
    import mount
    return mount.find_target(a["target"])["id"]


def star(a):
    import nightorder
    return nightorder.watched_star(a["star"])


def guided(a):
    """Guided where the rig has a guider, unless told not to: a chat that did not ask for it lost 4 of 5 frames (1 January 2027)."""
    import readiness
    return a["guide"] if a.get("guide") is not None else not config.DEMO and readiness.check_guider()["state"] == "ok"


def shoot(a):
    a = {**a, "guide": guided(a)}
    through = ["--through-cloud"] if a.get("through_cloud") and a.get("minutes") and not a.get("good_frames") else []
    much = ["--minutes", f"{a['minutes']:g}"] if a.get("minutes") else ["--frames", str(a.get("frames") or 60)]
    return ["shoot", target(a), *much, *through, *options(a, good_frames="--accepted", filter="--filter", exposure="--exposure", gain="--gain", guide="--guide",
                                                dither="--dither", recentre_every="--recentre")]


def polar(a):
    turns = [a.get("azimuth_turns") or 0, a.get("altitude_turns") or 0]
    return ["polaralign", "--step", "20", *(["--turned", *(f"{t:g}" for t in turns)] if any(turns) else [])]


def true_home(a):
    """Through EQMod, mount.py truehome refuses: home is set by True home in our own KStars, which measures, goes there, sets and checks it."""
    if config.hardware().get("mount", {}).get("link") == "indi" and not config.DEMO:
        return ["ekosmount", "home"]
    return ["mount", "truehome"]


def change_schedule(a):
    do, step, value, why = a["change"], a.get("step"), a.get("value"), [a["why"]] if a.get("why") else []
    if do in ("skip", "move") and not step:
        refuse(f"{do} needs step: its number or name in get_schedule.")
    if do in ("move", "extend", "shorten", "goal") and value is None:
        refuse(f"{do} needs value.")
    return ["schedule"] + {"coming_in": ["coming-in", a.get("time") or "all-night", *why], "next": ["next"], "defer": ["defer", *why],
                           "skip": ["skip", step], "move": ["move", step, f"{value or 0:g}"]}.get(do, [do, f"{value or 0:g}", *why])


# Tools that are not a command: a file read, a picture, a setting, a job.

def procedure(a):
    path = config.ROOT / ".claude" / "skills" / a["name"] / "SKILL.md"
    return {"name": a["name"], "procedure": path.read_text(encoding="utf-8"),
            "read_it_so": "Written for an agent at the telescope's computer. Follow its order and its reasons. Where it names a command "
                          "(./ty ...), use the tool here that does the same; where there is none, the person runs it there. The owner's "
                          "rig in it is one telescope: get_setup_progress and get_settings say what this one is."}


LIVE = ("queued", "running", "waiting", "stalled")


def state(j):
    """How a task stands. One ended because it was asked to has not failed."""
    return "stopped" if j["phase"] == "failed" and j.get("stop_asked") else j["phase"]


def tasks(a):
    import jobs
    rows = [j for j in jobs.look_all() if j["phase"] in LIVE or time.time() - (j.get("ended") or 0) < 12 * 3600]
    return {"tasks": [{"task": j["id"], "name": j["name"], "state": state(j), "last_line": jobs._last_line(j["log"])}
                      for j in sorted(rows, key=lambda j: j.get("started") or 0, reverse=True)[:40]]}


def the_task(a):
    import jobs
    found = jobs.find(a["task"])
    for _ in range(8):              # one just started has its folder a moment before its record
        if found or not jobs.folder(a["task"]).is_dir():
            break
        time.sleep(0.25)
        found = jobs.find(a["task"])
    return found or refuse("There is no such task: get_tasks lists them.")


def task(a):
    import jobs
    j = jobs.look(the_task(a))
    log = Path(j["log"])
    lines = log.read_text(encoding="utf-8", errors="replace").splitlines() if log.exists() else []
    return {"task": j["id"], "name": j["name"], "state": state(j), "exit_code": j.get("exit_code"), "lines": lines[-int(a.get("lines") or 40):]}


def stop_task(a):
    import jobs
    found = the_task(a)
    name = jobs.look(found)["name"]
    if name == "keeper":
        return begin("keeper-stop", ["keeper", "stop"])         # warmed slowly, never cut off
    if not name.startswith("chat-") and name not in {job for job, _ in SERVICES.values()}:
        refuse("Only a task a chat started, or a service, is stopped from here. A night is ended with stop_night.")
    if name == SERVICES["mount_link"][0]:
        import nightorder
        kept = nightorder.left()
        if (kept and not kept.get("closed")) or schedule_running() or nightorder.using():       # the motors go on without it, out of reach
            refuse("The mount may be tracking, and without its link nothing here could stop it. End the night or stop_mount first, then ask again in "
                   "ten minutes.")
    try:
        return {"said": jobs.stop(found)}
    except SystemExit as problem:
        refuse(str(problem))


def picture(a):
    """The newest frame, the stack so far or a finished picture, made small enough for a chat."""
    web = config.DATA / "web"
    if a["which"] == "finished":
        if not a.get("target"):
            refuse("finished needs target.")
        import records
        import stacking
        name = stacking.folder_name(target(a))
        made = [p.with_suffix(".jpg") for p in web.glob(f"{name}-*.json") if (records.read(p, empty=None) or {}).get("made_by") == "picture.py"]
        made = [p for p in made if p.exists()]
        if made:
            return dict(shown(max(made, key=lambda p: p.stat().st_mtime)), what="the finished picture, by Siril")
        path = next((p for p in (web / f"{name}-final.jpg", web / f"{name}.jpg") if p.exists()), web / f"{name}.jpg")
        return dict(shown(path), what="only the run's own preview: no finished picture has been made (finish_picture)")
    if a["which"] == "combined":
        import stacking
        if not a.get("target"):
            refuse("combined needs target.")
        made = list(web.glob(f"{stacking.folder_name(target(a))}-mosaic-*.jpg"))
        if not made:
            refuse("No combined picture of that target yet: combine_nights makes it.")
        return dict(shown(max(made, key=lambda p: p.stat().st_mtime)), what="every night's stacks joined by Siril")
    if a["which"] == "guide_camera":
        return shown(config.DATA / "frames" / "guide" / "latest.jpg")
    path = web / {"newest_frame": "latest.jpg", "stack": "stack.jpg", "cloud_map": "clouds.jpg", "landmark": "landmark.jpg", "look_around": "landmark-search.jpg",
                  "guiding": "guide-graph.png"}[a["which"]]
    return shown(path)


def finish(a):
    """picture.py: on the computer that has Siril, where the settings name one. Never from the demo, whose frames would be
    put among the real ones there."""
    host = None if config.DEMO else config.hardware().get("pictures", {}).get("host")
    return ["picture", target(a), *options(a, palette="--palette", gain="--gain", background="--sky", restack="--restack"),
            *(["--on", host] if host else [])]


def equipment(a):
    """doctor.py's checks, whether or not all is ready: what is missing is the answer, not a failure to answer."""
    done = subprocess.run(host.runnable([str(config.ROOT / "ty"), "doctor", "--offline", "--skip-handset", "--json"]), cwd=config.ROOT, capture_output=True,
                          text=True, timeout=ANSWER_S, stdin=subprocess.DEVNULL)
    try:
        return json.loads(done.stdout)["data"]
    except (ValueError, KeyError):
        refuse(f"The equipment could not be checked: {done.stderr.strip()[-300:]}", "INTERNAL_ERROR")


def shown(path):
    from PIL import Image
    if not path.exists():
        refuse("There is no such picture yet.")
    image = Image.open(path).convert("RGB")
    image.thumbnail((PICTURE_PX, PICTURE_PX))
    for quality in (85, 70, 55, 40, 25):
        kept = io.BytesIO()
        image.save(kept, "JPEG", quality=quality)
        if kept.tell() < PICTURE_BYTES:
            break
    return {"_image": base64.b64encode(kept.getvalue()).decode(), "file": path.name,
            "taken": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(path.stat().st_mtime))}


def security_picture(a):
    """A picture from the security camera now: seccam.py takes it and says where it is."""
    said = answered(["seccam", "look"]).get("said", "")
    found = next((p for p in (Path(w.strip(".,()")) for w in said.split()) if p.suffix == ".jpg"), None)
    if not found:
        refuse(said[-500:] or "The security camera gave no picture.")
    return dict(shown(config.ROOT / found), said=said[:500])


def settings(a):
    here = config.hardware() if config.DEMO or not config.FILE.exists() else config.load()
    own = config._read(config.FILE) if config.FILE.exists() and not config.DEMO else {}
    rows = [*config.SETTINGS, *((f"{kind}.{name}", *row) for kind, keys in config.PROFILE_SETTINGS.items() for name in own.get(kind) or {} for row in keys)]
    return {"another_camera": ANOTHER_CAMERA,
            "settings": [{"section": s, "key": k, "label": label, "value": config.section_of(here, s).get(k), "kind": kind, "help": note,
                          "limits": limits, "from_a_chat": settable(s, k),
                          **({"from_a_chat_only": only} if (only := only_so(s, k)) else {})} for s, k, label, kind, note, limits in rows]}


ANOTHER_CAMERA = ("The [camera] table is the 183c's. Any other camera gets a table of its own with change_setting, under a short name you choose, as "
                  "section cameras.NAME: model, mono, cooled, pixel_size_um, width, height. Its light path is section trains.NAME-path: camera (that NAME), "
                  "corrector (0.9 for a 0.9x coma corrector or reducer), filterwheel. Last, imaging.camera = NAME. None of it opens the camera.")


# What a chat may set. The rest are set at the telescope's computer: the site and its clock, which the Sun and height limits are worked
# out from; how the mount is reached and how fast it turns; how far the focuser may run; the names of programs, drivers and devices, which
# are run; and what is filmed or shown to the public.
SETTABLE = {"imaging": None, "plan": None, "scope": None, "horizon": None, "filterwheel": None, "cameras.183m": None,
            "camera": {"driver", "offset", "readout_speed", "setup", "bit_depth", "pixel_size_um", "width", "height"},
            "mount": {"feet_apart_cm", "tripod_cm_per_degree", "latitude_degrees_per_mark", "nudge_check"}}


# Those among them that are a protection: from a chat only ever made stricter. The other way is at the telescope's computer.
STRICTER = {("horizon", "min_altitude"): "raised", ("horizon", "margin"): "raised", ("horizon", "use_survey"): "turned on",
            ("mount", "nudge_check"): "turned on"}


def same_make():
    import software
    return software.same_make()


def only_so(section, key):
    """How far a chat may take a setting that protects or runs something: "raised", "turned on", or a driver installed here for the same
    make of camera. A camera called cooled is warmed slowly as it closes, so that is never turned off."""
    if (section, key) == ("camera", "driver"):
        return "one of these: " + ", ".join(same_make())
    return "turned on" if section.startswith("cameras.") and key == "cooled" else STRICTER.get((section, key))


def settable(section, key):
    if (section, key) == ("camera", "driver"):
        return bool(same_make())
    if section.partition(".")[0] in config.PROFILE_SETTINGS and config.setting(section, key):
        return True
    if key in ("backend", "address", "device"):      # where the kit is reached: at the telescope's computer
        return False
    return section in SETTABLE and (SETTABLE[section] is None or key in SETTABLE[section])


def change_setting(a):
    if not settable(a["section"], a["key"]):
        refuse(f"{a['section']}.{a['key']} is not set from a chat: it is set at the telescope's computer, in Settings or config.toml.")
    value = config.checked(a["section"], a["key"], a.get("value"))
    only = only_so(a["section"], a["key"])
    if (a["section"], a["key"]) == ("camera", "driver"):
        if value not in same_make():
            refuse(f"From a chat camera.driver is only {only}.")
    elif only:
        now = config.section_of(config.hardware() if config.DEMO or not config.FILE.exists() else config.load(), a["section"]).get(a["key"])
        if value is None or (value is not True if only == "turned on" else value < (now or 0)):
            refuse(f"{a['section']}.{a['key']} protects the telescope: from a chat it is only {only}. It is {now} now. The other way is at the "
                   "telescope's computer, in Settings or config.toml.")
    if config.DEMO:
        return {"changed": False, "would_be": value, "note": "The pretend telescope keeps the example's settings: checked, not written."}
    try:
        config.save({(a["section"], a["key"]): value})
    except ValueError as problem:
        refuse(f"{problem} {ANOTHER_CAMERA}" if (a["section"], a["key"]) == ("imaging", "camera") else str(problem))
    return {"changed": True, "section": a["section"], "key": a["key"], "value": value, "note": "The old file is kept as config.toml.bak."}


def calibration_index(a):
    path = config.DATA / "calibration" / "INDEX.md"
    return {"masters": path.read_text(encoding="utf-8")[:MOST] if path.exists() else "None made yet."}


def start_service(a):
    if config.DEMO and a["service"] in NOT_PRETEND:
        refuse("There is no pretend one of those: set_up_night does what the pretend telescope needs.", "DEMO_UNSUPPORTED")
    job, command = SERVICES[a["service"]]
    return begin(job, command, kind="service")


STAR = text("the star, as in its programme or a catalogue, e.g. KIC 8462852")
RUN = text("an imaging run, as get_night_results names it, e.g. M31 or M31/20261231-015238", SESSION)
MINUTES = number("how long", 1, 1440)
TURNS = "turns of the bolts made since the last measurement, signed as it asked"

# name: (level, what it does, its values, those required, its command's words or a function here, how it is run)
# How: "answer" waits for it, "task" starts it as a job, "here" is a function above; "dry" tries it with --dry-run first.
TOOLS = {
    # How to do a thing, and what is being done
    "get_procedure": ("read", "How a job is done with this telescope, step by step and why. Read the one for the job before doing it: first-night "
                      "sets up a new telescope, nightly-setup is a whole evening, troubleshoot is for faults.",
                      {"name": one_of("which", *PROCEDURES)}, ["name"], procedure, "here"),
    "get_tasks": ("read", "What is running at the telescope now and what ended in the last 12 hours, each with its last line.", {}, [], tasks, "here"),
    "get_task": ("read", "How one task is getting on or ended: its state and last lines. A long tool answers with its task; look again here.",
                 {"task": text("its ID or name", ID), "lines": number("how many", 1, 200, True)}, ["task"], task, "here"),
    "stop_task": ("always", "Stop a task a chat started, or a service. The camera's cooling is ended by a slow warm-up. Never a focus run part way.",
                  {"task": text("its ID or name", ID)}, ["task"], stop_task, "here"),
    "get_picture": ("read", "A picture from the telescope, to look at: the newest frame, the stack so far, a finished target, every night of one combined, the cloud map, a landmark, the guiding graph or the guide camera's newest frame.",
                    {"which": one_of("which", "newest_frame", "stack", "finished", "combined", "cloud_map", "landmark", "look_around", "guiding", "guide_camera"), "target": text("for finished and combined")},
                    ["which"], picture, "here"),
    "get_readiness": ("read", "Whether the telescope can be left to itself, check by check: kit out, rain watch, camera cold, schedule, focus, polar axis, home.",
                      {}, [], ["readiness"], "answer"),
    # Setting a telescope up
    "get_setup_progress": ("read", "How far this telescope's first setup has got: what was detected, measured, set, or said by the person, the equipment KStars already has, and what is next. "
                           "Start here with someone new.", {}, [], ["onboard", "--json"], "answer"),
    "get_nina": ("read", "What N.I.N.A. on this computer is doing, where the person uses it: its equipment, its sequence and its last picture. It reads only.", {}, [], ["nina", "--json"], "answer"),
    "find_equipment": ("read", "The mount, camera and other devices plugged in now, and what each is known to be. The pretend telescope's own parts are not on USB: check_equipment has them.", {}, [], ["newhardware", "--json"], "answer"),
    "check_equipment": ("read", "Whether each part answers and what is wrong with it: camera, mount lead, solver, star database.", {}, [],
                        equipment, "here"),
    "check_software": ("read", "The programs TelescopeYoke uses and which are missing. The person installs them at the computer: ./install.sh.",
                       {}, [], ["software", "--json"], "answer"),
    "check_services": ("read", "Weather, satellite, phone and other outside services: which are set up. The person types keys at the computer: ./ty services connect.",
                       {}, [], ["services", "--json"], "answer"),
    "record_answers": ("work", "Keep what the person says they want and have. Their own words only.",
                       {"goal": one_of("what the telescope is for", "pictures", "planets", "science", "automate", "learn"),
                        "experience": one_of("theirs", "new", "experienced", "ekos"), "equipment": words("what they have, as they say it")}, [],
                       lambda a: ["onboard", *options(a, goal="--goal", experience="--experience", equipment="--equipment")], "answer"),
    "confirm_setup_step": ("work", "Keep the person's word for a setup step: the telescope and camera are theirs, a test frame seen, the first moves watched "
                           "and right, first light. Only when they have said so, never on your own judgement.",
                           {"step": one_of("which", "telescope", "camera", "frame", "moves", "first-light", "motor-focuser", "manual-focuser", "other-focuser")}, ["step"],
                           lambda a: ["onboard", "--confirm", a["step"]], "answer"),
    "get_settings": ("read", "This telescope's settings: site, mount, optics, camera, filters, focuser, imaging, each with its limits.", {}, [], settings, "here"),
    "change_setting": ("plan", "Change one setting, within its limits. Say the old and new value to the person first.",
                       {"section": text("as in get_settings", ID), "key": text("as in get_settings", ID),
                        "value": {"anyOf": [{"type": "string", "maxLength": 200}, {"type": "number"}, {"type": "boolean"}, {"type": "null"}],
                                  "description": "null leaves it to its default"}},
                       ["section", "key"], change_setting, "here"),
    "record_where_telescope_is": ("work", "Record the telescope as outside, bagged (outside under its cover) or indoors, the moment the person says so, and only then. "
                                  "Rain is warned of while it is outside.", {"where": one_of("where", "outside", "bagged", "indoors")}, ["where"],
                                  lambda a: ["kitwatch", {"outside": "--out", "bagged": "--bagged", "indoors": "--in"}[a["where"]]], "answer"),
    "start_service": ("camera", "Start one of the evening's services, which then stay up: rain_watch wakes the person, camera_cooling is slow and stays cold, "
                      "cloud_watch is the security camera's, imaging_watch says when frames go bad, transient_watch new bright transients. live_stream is public: "
                      "only when the person asks for the stream tonight. set_up_night starts what it needs itself.",
                      {"service": one_of("which", *SERVICES)}, ["service"], start_service, "here"),
    # The evening's setup and the mount
    "set_up_night": ("move", "The evening's setup, from outside to ready for the first target: link, clock, cooling, focus, polar measurement, true home. "
                     "Does only what is missing. Half an hour or more. start_night does it by itself.", {}, [], ["nightsetup"], "dry task"),
    "get_mount_position": ("look", "Where the mount points and whether it is still.", {}, [], ["mount", "status"], "answer"),
    "set_mount_clock": ("camera", "Give the mount the time and place: first of all each evening. Moves nothing.", {}, [], ["mount", "settime"], "answer"),
    "record_home": ("camera", "Record that the tube is at its home position now (counterweight down, tube at the pole). Only on the person's word. Moves nothing.",
                    {}, [], ["mount", "sethome"], "answer"),
    "go_to": ("move", "Point the telescope at a target and track it. centre plate-solves and puts it in the middle. With nothing more asked of it, it is sent "
              "home after two hours, or after track_hours, and sooner at a limit.",
              {"target": text("a catalogue object, planet or bright star"), "centre": yes("solve and centre it"),
               "track_hours": number("how long to stay on it with nothing more asked, where the person wants longer or less than two", 0.25, 12)}, ["target"],
              lambda a: ["mount", "goto", target(a), *options(a, centre="--solve")], "dry task"),
    "point_at": ("move", "Point at a compass bearing and height, and hold there.", {"bearing": number("degrees", 0, 360), "height": number("degrees up", 20, 89)},
                 ["bearing", "height"], lambda a: ["mount", "point", f"{a['bearing']:g}", f"{a['height']:g}"], "dry task"),
    "nudge_axis": ("move", "Turn one axis a few degrees, for the person to see or hear it.",
                   {"axis": one_of("which", "ra", "dec"), "degrees": number("how far", 1, 10)}, ["axis", "degrees"],
                   lambda a: ["mount", "jog", a["axis"], f"{a['degrees']:g}"], "dry task"),
    "go_home": ("move", "Send the telescope to its home position.", {}, [], ["mount", "home"], "dry task"),
    "stop_mount": ("always", "Stop the mount now, tracking included.", {}, [], ["mount", "stop"], "answer"),
    "measure_polar_alignment": ("move", "Measure the polar axis by three plate solves: which bolt the person turns, which way and how far. Run it again with what they "
                                "turned. Within 10 arcminutes on each axis is good. Focus first, and start from a clear part of the sky.",
                                {"azimuth_turns": number(TURNS, -30, 30), "altitude_turns": number(TURNS, -30, 30)}, [], polar, "dry task"),
    "help_turn_bolts": ("move", "The numbers said aloud at the telescope as the person turns the polar bolts, until stop_task. Only where Ekos's bolt guide is installed.",
                        {}, [], ["ekosmount", "bolts"], "task"),
    "confirm_pointing": ("camera", "Whether the mount's count of where it points is right, by one picture and the stars in it. Moves nothing. The first thing to "
                         "do when a move is refused because where the telescope points is in doubt: if the stars agree, the doubt is over. It has to be pointing at open sky.",
                         {}, [], ["mount", "confirm"], "task"),
    "find_true_home": ("move", "Work out where home really is from eight plate solves. After polar alignment.", {}, [], ["mount", "findhome"], "dry task"),
    "go_to_true_home": ("move", "Go to the home find_true_home measured and record it. When it was out by more than 0.3 degrees.", {}, [], true_home, "dry task"),
    "measure_pointing": ("move", "How far out the aim is at eight places, four each side of the meridian.", {}, [], ["mount", "pointing"], "dry task"),
    "get_skyline": ("read", "The measured skyline: how high the sky opens at each bearing.", {}, [], ["horizon", "--show", "--json"], "answer"),
    "survey_skyline": ("move", "Measure the skyline by looking at every bearing. Up to an hour, moving all round.", {"by_day": yes("by daylight")}, [],
                       lambda a: ["horizon", "--trace", *options(a, by_day="--daylight")], "dry task"),
    "list_landmarks": ("read", "The fixed things (a chimney, a lamp) the telescope can find again by day or under cloud.", {}, [], ["landmark", "list"], "answer"),
    "remember_landmark": ("camera", "Keep what the telescope looks at now as a landmark. Moves nothing.", {"name": text("a short name, e.g. chimney", ID)}, ["name"],
                          lambda a: ["landmark", "remember", a["name"]], "task"),
    "turn_to_landmark": ("move", "Turn to a landmark and show where it sits now: get_picture landmark.", {"name": text("as in list_landmarks", ID)}, ["name"],
                         lambda a: ["landmark", "check", a["name"]], "dry task"),
    "look_around": ("move", "A grid of pictures round where the telescope points, such as 3 by 3, to find a landmark or lamp. See it with get_picture look_around.",
                    {"across": number("looks", 2, 9, True), "down": number("looks", 2, 9, True)}, [],
                    lambda a: ["landmark", "scan", "--cols", str(a.get("across", 3)), "--rows", str(a.get("down", 3))], "dry task"),
    "measure_dec_slack": ("move", "The slack in the Dec drive, measured on a fixed light or scene in view, with no stars: before and after a change to the gears.",
                          {"rounds": number("out and back", 1, 10, True)}, [], lambda a: ["landmark", "lash", *options(a, rounds="--rounds")], "dry task"),
    # Focus
    "check_focus": ("camera", "How sharp the stars are against the usual best: three frames. Always before any focusing. Few stars, or a count that changes, is cloud.",
                    {}, [], ["focus", "--check"], "task"),
    "autofocus": ("camera", "Focus with the motor focuser, by Ekos. Only when check_focus says it is soft with plenty of steady stars. Minutes; never stopped part way.",
                  {}, [], ["focus", "--auto"], "task"),
    "help_hand_focus": ("camera", "For a focuser turned by hand: a reading every few seconds while the person turns the knob, spoken at the computer and in get_task. "
                        "Only with them at the knob and stars in view.", {"minutes": number("how long", 1, 30)}, [],
                        lambda a: ["focus", "--hand", "--minutes", f"{a.get('minutes', 5):g}"], "task"),
    "move_focuser": ("camera", "Turn the motor focuser by some half-steps, as the person asks.", {"half_steps": number("minus for the other way", -1600, 1600, True)},
                     ["half_steps"], lambda a: ["focuser", "move", str(a["half_steps"])], "task"),
    "check_collimation": ("camera", "How well the mirrors are lined up, from the ring a bright star makes out of focus: go_to one, move_focuser about 2600 out, check, then autofocus.", {}, [], ["collimation"], "task"),
    # Imaging, cooling, filters, guiding
    "take_picture": ("camera", "One frame where the telescope points now, to look at with get_picture.", {"exposure": number("seconds", 0.001, 60)}, [],
                     lambda a: ["snap", "--exposure", f"{a.get('exposure', 2):g}"], "task"),
    "take_guide_picture": ("camera", "One frame from the guide camera, to see that it works or what it sees: then get_picture guide_camera. Not while it is guiding. Leave the exposure at 0.5 s "
                           "unless the picture is black or white: at a second or more this camera may send nothing.",
                           {"exposure": number("seconds", 0.001, 4)}, [], lambda a: ["guidecam", "snap", "--exposure", f"{a.get('exposure', 0.5):g}"], "task"),
    "watch_for_stars": ("camera", "A frame a minute until stars show: for waiting on a gap in the cloud. Its task ends when they do.", {"until": text("HH:MM", CLOCK)}, [],
                        lambda a: ["skywatch", *options(a, until="--until")], "task"),
    "image_target": ("move", "Image one target now, and nothing after it: goes to it, centres it, stacks as it goes. For more than one thing, or to park "
                     "afterwards, prepare_night and start_night, which go on when this chat is closed.",
                     {"target": text("a catalogue object"), "minutes": MINUTES, "frames": number("in place of minutes", 1, 5000, True),
                      "good_frames": number("go on until this many are kept; minutes is then the most", 1, 5000, True),
                      "through_cloud": yes("with minutes: wait for a gap when cloud comes, in place of ending"),
                      "filter": text("only with a filter wheel, e.g. L or Ha"), "exposure": number("seconds a frame", 0.001, 600),
                      "gain": number("the camera's own units", 0, 10000, True), "guide": yes("autoguide: done where there is a guider unless this is false"),
                      "dither": number("a small shift every so many frames", 1, 100, True), "recentre_every": number("frames", 1, 1000, True)},
                     ["target"], shoot, "dry task"),
    "run_nina_sequence": ("move", "Where N.I.N.A. runs this telescope: start the sequence the person has open in N.I.N.A., exactly as they made it, and stay with it "
                          "to its end. Their own targets, filters, focusing and waits are kept. For targets chosen here, prepare_night and start_night "
                          "put each into a copy of their saved sequence. stop_mount stops it.", {}, [], ["ninanight", "run", "--as-it-is"], "dry task"),
    "tell_imaging_run": ("camera", "Tell the imaging run going now to finish after this frame, or to centre its target again.", {"order": one_of("which", "stop", "recentre")},
                         ["order"], lambda a: ["run", a["order"]], "answer"),
    "get_camera_cooling": ("look", "The camera's temperature, its target, and whether it is ready.", {}, [], ["keeper", "status"], "answer"),
    "warm_camera": ("always", "Warm the camera slowly and close it. The night's end does this itself.", {}, [], ["keeper", "stop"], "task"),
    "get_filter": ("look", "Which filter is in the light path.", {}, [], ["sxwheel", "status"], "answer"),
    "change_filter": ("camera", "Turn the filter wheel.", {"filter": text("its name")}, ["filter"], lambda a: ["sxwheel", "move", a["filter"]], "task"),
    "guide_here": ("move", "Autoguide where the telescope points, with no imaging, to see how well it goes: a figure each minute.", {"minutes": number("how long", 1, 60)}, [],
                   lambda a: ["phd2", "guide", "--minutes", f"{a.get('minutes', 5):g}"], "task"),
    "set_guiding_strength": ("camera", "How hard the guider corrects one axis. PHD2 must be running: ask while guide_here or a guided run is on.", {"axis": one_of("which", "ra", "dec"), "strength": number("1 is all of the error", 0.2, 1)},
                             ["axis", "strength"], lambda a: ["phd2", "strength", a["axis"], f"{a['strength']:g}"], "answer"),
    "image_moon_or_planet": ("move", "The Moon or a planet: hundreds of short frames, the sharpest kept and stacked. It goes to the Moon itself; go_to a planet first.",
                             {"target": one_of("which", "Moon", "Jupiter", "Saturn", "Mars", "Venus")}, ["target"],
                             lambda a: ["moon"] if a["target"] == "Moon" else ["planet", a["target"]], "dry task"),
    # The person, the house and the security camera
    "message_phone": ("work", "Send the person a message on their phone, when they asked to be told.", {"message": words("the message", 500)}, ["message"],
                      lambda a: ["notify", a["message"]], "answer"),
    "flash_lights": ("work", "Flash one room's lights to call the person in, when they asked for it. Never a child's room.", {"room": text("as in their Hue app")}, ["room"],
                     lambda a: ["alert", "flash", a["room"]], "answer"),
    "look_with_security_camera": ("work", "A picture from the security camera now: the sky, or the telescope.", {}, [], security_picture, "here"),
    "point_security_camera": ("work", "Turn the security camera to one of its saved framings, such as the scope.", {"where": text("the framing's name")}, ["where"],
                              lambda a: ["seccam", "point", a["where"]], "answer"),
    "set_security_camera_lights": ("work", "The security camera's spotlight: on while the person works, off or locked off while imaging.",
                                   {"lights": one_of("which", "on", "off", "night", "lock", "unlock")}, ["lights"], lambda a: ["seccam", "lights", a["lights"]], "answer"),
    "record_security_camera": ("work", "Film with the security camera, with sound.", {"name": text("the film's name", ID), "minutes": number("how long", 1, 240)}, ["name"],
                               lambda a: ["seccam", "record", a["name"], *options(a, minutes="--minutes")], "task"),
    "get_disk_space": ("read", "Room left for pictures, here and on the storage disk.", {}, [], ["storage"], "answer"),
    "free_disk_space": ("work", "Move finished raw frames and videos to the storage disk. Deletes nothing. Ask the person first.", {}, [], ["storage", "--tidy"], "task"),
    # Planning and the schedule
    "get_outlook": ("read", "What to do with tonight, in the order to say it: the clear spell, targets and why, what is left out.", {}, [], ["outlook"], "answer"),
    "get_schedule": ("read", "Tonight's steps with their times and how each went.", {}, [], ["schedule"], "answer"),
    "change_schedule": ("plan", "Fine changes to tonight's schedule: skip or move a step, end the running one (next), put it off (defer), give it more or fewer minutes, "
                        "set its good frames (goal), or record when the person brings the telescope in (coming_in). To swap targets, change_night.",
                        {"change": one_of("what", "skip", "move", "next", "defer", "extend", "shorten", "goal", "coming_in"), "step": text("for skip and move"),
                         "value": number("position, minutes or frames", 1, 5000), "time": text("for coming_in, HH:MM; all night without it", CLOCK), "why": words("why")},
                        ["change"], change_schedule, "answer"),
    "get_field_goals": ("read", "What each programme and planned target is for, how much it has, and when that is enough.", {}, [], ["goals"], "answer"),
    # Sky and faults
    "get_cloud_report": ("work", "The full look at the cloud: satellite, airports, where it is clear and when it may clear. A minute or two; get_sky_now is quicker.",
                         {}, [], ["clouds", "--approach"], "task"),
    "get_rain": ("work", "The rain radar: what is falling here and what is coming. A warning, never a reason of its own to stop.", {}, [], ["rain", "--json"], "answer"),
    "get_cloud_history": ("work", "How the cloud here has changed over the last hours.", {}, [], ["clouds", "--history"], "answer"),
    "find_fault": ("work", "Look for what is wrong: every device, the jobs and the records measured together, with leads. Moves nothing.",
                   {"what": words("what the person sees")}, [], lambda a: ["diagnose", "look", "--no-frames", *([a["what"]] if a.get("what") else [])], "task"),
    # Calibration and processing
    "get_calibration_frames": ("read", "The master darks, bias and flats there are. Look before taking more.", {}, [], calibration_index, "here"),
    "take_calibration_frames": ("camera", "Darks and bias need the cap on, flats an even light: ask the person first. Darks at the pictures' own exposure and gain.",
                                {"kind": one_of("which", "dark", "bias", "flat"), "frames": number("how many", 1, 200, True), "exposure": number("seconds", 0.001, 600),
                                 "gain": number("the camera's own units", 0, 10000, True), "filter": text("for flats, with a wheel")}, ["kind"],
                                lambda a: ["calibrate", a["kind"], *options(a, frames="--frames", exposure="--exposure", gain="--gain", filter="--filters")], "task"),
    "stack_run": ("work", "Stack an imaging run again from its raw frames. Every run is stacked by itself: only for a reason.", {"run": RUN}, ["run"],
                  lambda a: ["restack", a["run"]], "task"),
    "combine_nights": ("work", "Every night's stacks of one target or mosaic made into one deep picture, by Siril; then get_picture combined.", {"target": text("a target or mosaic")}, ["target"],
                       lambda a: ["stitch", a["target"]], "task"),
    "finish_picture": ("work", "The finished picture of a target, by Siril's own workflow, from its stacks or, where it has none, its frames with matching "
                       "darks and flats. It says what is missing. Many minutes; then get_picture finished.",
                       {"target": text("a catalogue object"), "palette": one_of("only to choose it", "SHO", "HOO", "SHH", "LRGB", "RGB", "OSC", "Ha", "L"),
                        "gain": number("only the frames at this gain", 0, 10000, True),
                        "background": one_of("the sky's model: 1 to 4, a plane or curve, for a nebula that fills the frame", "rbf", "1", "2", "3", "4"),
                        "restack": yes("from the raw frames though stacks exist: only for new frames or a faulty stack")}, ["target"], finish, "task"),
    "get_light_collected": ("read", "How much light a target has, session by session: frames taken, kept and stacked, their minutes, filter, gain and why any "
                            "was left out.", {"target": text("a target imaged here")}, ["target"], lambda a: ["inventory", target(a).replace(" ", "")], "answer"),
    "get_instrument": ("read", "What this equipment's measurements are good for tonight: scale, each filter's darks, flats and focus, and which science is ready.",
                       {}, [], ["instrument", "--json"], "answer"),
    "review_guiding": ("read", "How well a night's guiding went, run by run, from PHD2's own log. As it runs: get_guiding.", {"night": text("the evening's date, YYYY-MM-DD; the newest without it", r"^\d{4}-\d\d-\d\d$")}, [],
                       lambda a: ["guidelog", "--json", *(["--date", a["night"].replace("-", "")] if a.get("night") else [])], "answer"),
    "draw_guiding": ("work", "The guiding graph of the latest run, or its calibration, to look at with get_picture guiding.",
                     {"calibration": yes("the last calibration in place of a run")}, [], lambda a: ["guidegraph", "--no-send", *options(a, calibration="--calibration")],
                     "answer"),
    "check_skyline": ("read", "Whether what a night's frames showed agrees with the measured skyline.", {"night": text("YYYY-MM-DD", r"^\d{4}-\d\d-\d\d$")}, ["night"],
                      lambda a: ["skylinecheck", a["night"], "--json"], "answer"),
    # Results and science
    "get_night_results": ("read", "What a night's observing got, run by run, and what went wrong. Tell the person every WENT WRONG line, and whether it came right.", {"night": text("YYYY-MM-DD; the last without it", r"^\d{4}-\d\d-\d\d$")}, [],
                          lambda a: ["outcome", "--night", *([a["night"]] if a.get("night") else [])], "answer"),
    "get_observing_record": ("work", "This observatory in figures: nights, hours, frames kept. A minute or more.", {}, [], ["stats"], "task"),
    "get_discovery_work": ("read", "Tonight's discovery work: patrols, candidates and Tabby's star.", {}, [], ["discovery", "--json"], "answer"),
    "get_observing_requests": ("work", "What other observers and projects have asked to have watched.", {}, [], ["askedfor", "--json"], "answer"),
    "get_candidates": ("read", "Open candidates: new points of light, night by night.", {"field": text("one field; all without it", ID)}, [],
                       lambda a: ["candidates", *([a["field"]] if a.get("field") else [])], "answer"),
    "dismiss_candidate": ("work", "Set a candidate aside, with the reason. The person decides.",
                          {"field": text("its field", ID), "candidate": text("its ID", ID),
                           "reason": one_of("why", "noise", "hot pixel", "edge", "bad subtraction", "satellite", "cosmic ray", "bright-star halo", "cloud or tree",
                                            "real star", "asteroid", "variable star")}, ["field", "candidate", "reason"],
                          lambda a: ["candidates", a["field"], "--dismiss", a["candidate"], "--reason", a["reason"]], "answer"),
    "report_candidate": ("work", "Everything a report of a candidate needs, and what is still wanting. Sends nothing.", {"candidate": text("its ID", ID)}, ["candidate"],
                         lambda a: ["report", a["candidate"]], "task"),
    "find_transients": ("work", "New novae, supernovae and outbursts bright enough for this telescope and up tonight.", {"days": number("found in the last", 1, 30, True)}, [],
                        lambda a: ["brokers", *options(a, days="--days")], "task"),
    "find_transits": ("work", "Exoplanet transits that are whole and in the dark here tonight.", {}, [], ["transits", "tonight"], "task"),
    "measure_transit": ("work", "An exoplanet's transit measured from a run of its star.", {"run": RUN, "planet": text("as find_transits names it, e.g. HAT-P-32 b")}, ["run", "planet"],
                        lambda a: ["transits", "measure", a["run"], "--planet", a["planet"]], "task"),
    "patrol_field": ("move", "A discovery patrol now: a programme's field imaged and searched against its reference.",
                     {"programme": text("e.g. m31-novae, or any target's name, e.g. M81", ID), "minutes": number("how long", 1, 240)}, ["programme"],
                     lambda a: ["patrol", a["programme"], *options(a, minutes="--minutes")], "dry task"),
    "make_reference": ("work", "Keep a run's stack as what later patrols of its field are searched against: a deep, clean night with nothing new in it.",
                       {"run": RUN}, ["run"], lambda a: ["reference", a["run"].split("/")[0], "--make", "--from", a["run"]], "task"),
    "watch_star": ("move", "Follow a watched star's brightness now, such as Tabby's star. Any other star: image its field, then measure_star.", {"star": STAR, "minutes": MINUTES}, ["star"],
                   lambda a: ["starwatch", star(a), *options(a, minutes="--minutes")], "dry task"),
    "measure_star": ("work", "One star measured in every frame of a run against comparison stars: by name, or by its RA and Dec in degrees, e.g. 149.03,+69.03. "
                     "Without a star, the one the run was pointed at.", {"run": RUN, "star": text("its name, or RA,Dec in degrees", r"^[A-Za-z0-9][\w .,+*'()-]{0,59}$")}, ["run"],
                     lambda a: ["photometry", a["run"], *options(a, star="--star")], "task"),
    "find_variables": ("work", "Stars that changed during a target's runs.", {"target": text("a target imaged here")}, ["target"], lambda a: ["variables", a["target"]], "task"),
    "search_run": ("work", "Check a run's possible new objects against known asteroids, variables and reports.", {"run": RUN}, ["run"], lambda a: ["vet", a["run"]], "task"),
    "search_star_archive": ("work", "Dips in a star's Kepler or TESS light curve, from the public archive.", {"star": STAR}, ["star"], lambda a: ["archive", "dips", a["star"]], "task"),
    "get_new_papers": ("work", "New papers bearing on this observatory's programmes.", {"days": number("of the last", 1, 60)}, [],
                       lambda a: ["literature", *options(a, days="--days")], "task"),
}

# The commands no chat reaches, each with its reason. A new command is in a tool, or here: tests/test_chattools.py.
WHY_NOT = {
    "At the computer by design: who may ask, keys, installing and publishing are the person's own": "chatlink relay publicview release offer youtube notify eumetsat_login",
    "Offered by mcp_server.py, as reading and as running a night": "agent tonight nightplan nightorder emergencypark livestate situation mcp_server chattools",
    "Another way to see or press the same things: a window, a page or a server": "app console serve liveview steer live alpaca watch focusdial tour tabbypage companion bigwindows",
    "Run by the commands and services that are offered, never asked for alone": (
        "activity records existing runwatch nightafter ekos difference depth realbogus forced compare solve refocus usbpower stitch cameras "
        "desktopqueue remote backup realsnapshot presence jobs voice camerainfo skycam mosaic polaris lucky gearcam compendium precision corners "
        "process ladder dispatch objective obligations usbguard rain"),
    "Software development and its tests, which the owner left out": (
        "agentlog bench boltsim bughunt build_catalogue darktest ekoscapture ekoscold ekoshome ekospolar ekosscheduler ekosshoot ekossim eqmodcrash "
        "hometest indicam kstarsdev kstarswindow leadtest lighttest movesound nightreplay plant policy pulsetest replay sessiontest simulator testmode "
        "fadestudy mountprobe products metoffice upstream "
        "camera_probe camera_test history skylineexport"),
    "Needs the person at the screen: a picture to mark, or a camera's first settings": "panorama skysweep camera_setup",
    "Long research that writes the project's own reports": "investigate streak keplerwindows",
}


# What a chat's app is told of a tool beyond its level, by its worst case (destructiveHint; docs/development/directory-rules.md, "Why each
# hint"). Every tool that moves the telescope is, and these: they end or cancel work, or replace something kept, or send or show what cannot be
# taken back (start_service can go live on YouTube). That it could be done again or put back is no reason to leave one out.
OVERWRITES = {
    "stop_mount", "warm_camera", "tell_imaging_run", "stop_task", "change_schedule",
    "record_home", "set_mount_clock", "record_where_telescope_is", "record_answers", "change_setting", "set_guiding_strength", "remember_landmark",
    "autofocus", "move_focuser", "dismiss_candidate", "make_reference", "take_calibration_frames", "stack_run", "combine_nights", "finish_picture",
    "draw_guiding", "measure_transit", "measure_star", "find_variables", "search_run", "report_candidate", "free_disk_space",
    "message_phone", "start_service"}
ONLINE = {"get_outlook", "get_cloud_report", "get_cloud_history", "get_rain", "get_observing_requests", "find_transients", "find_transits",
          "measure_transit", "measure_star", "find_variables", "watch_star", "patrol_field", "report_candidate", "search_run", "search_star_archive",
          "get_new_papers", "message_phone", "start_service", "set_up_night"}


def listing(permitted):
    """The tools for one connection, as MCP lists them."""
    return [{"name": name, "description": what,
             "inputSchema": {"type": "object", "properties": values, "required": needed, "additionalProperties": False},
             **interface.hints(name, level in ("read", "look"), level == "move" or name in OVERWRITES, level in ("read", "look", "always"), name in ONLINE)}
            for name, (level, what, values, needed, _, _) in TOOLS.items() if permitted or level == "read"]


def checked(name, given):
    """The values a tool was given, or a refusal saying which is wrong."""
    import jsonschema
    given = {k: v for k, v in (given if isinstance(given, dict) else {}).items() if v is not None or k == "value"}
    _, _, values, needed, _, _ = TOOLS[name]
    shape = {"type": "object", "properties": values, "required": needed, "additionalProperties": False}
    wrong = next(iter(jsonschema.Draft202012Validator(shape).iter_errors(given)), None)
    if wrong:
        refuse(f"{'.'.join(map(str, wrong.path)) or 'the values'}: {wrong.message[:200]}")
    if any(isinstance(v, str) and any(ord(c) < 32 for c in v) for v in given.values()):
        refuse("A value has characters that cannot be used.")
    return given


def argv(name, given):
    """The words of the project's command behind a tool."""
    command = TOOLS[name][4]
    return [str(w) for w in (command(given) if callable(command) else command)]


def schedule_running():
    import schedule
    return schedule.runner() is not None


def imaging():
    """Whether an imaging run is going now, from its own activity line."""
    import activity
    return any(str(e.get("name", "")).startswith("shoot-") or e.get("session") for e in activity.now())


def allowed(name, given=None):
    """Refused unless this tool may be used now."""
    import nightorder
    level = "work" if name == "start_service" and (given or {}).get("service") in WATCHES else TOOLS[name][0]
    if config.DEMO and name in NOT_PRETEND:
        refuse("There is no pretend one of those: it is only on a real telescope.", "DEMO_UNSUPPORTED")
    if level in ("camera", "move") or (level == "plan" and schedule_running()):
        why = nightorder.unarmed(moving=level != "camera", single=name in nightorder.TRIAL)
        if why:
            refuse(f"Not started: {why}. Someone at the telescope's computer arms it: ./ty nightorder arm.", "NOT_ARMED")
    if level == "move" and not config.DEMO:
        import moved
        doubt = moved.doubt()       # what a person beside it may still do, somebody elsewhere may not
        if doubt:
            refuse(f"Not moved from a chat: where the telescope points is in doubt {doubt}. confirm_pointing settles it "
                   "by the stars, where it stands. If they say the count is wrong, or it sees no stars, somebody records home with the tube there, at the "
                   "telescope's computer: ./ty mount sethome.", "MOUNT_NOT_MOVING")
    if name == "record_where_telescope_is" and given["where"] == "indoors" and nightorder.left() and not nightorder.left().get("closed"):
        import schedule
        if nightorder.beginning() or (schedule.mount_state() or {}).get("state") != "stopped":
            refuse("Not recorded: the telescope was last pointed by a chat and the mount does not say it is still, so it is being watched over. "
                   "stop_mount or go_home first; or somebody records it indoors at the telescope's computer.", "MOUNT_NOT_MOVING")
    if name == "record_where_telescope_is" and given["where"] == "outside" and nightorder.standing():
        nightorder.tell("A chat has recorded the telescope as outside, and by your standing arming a permitted chat may now move it. If it is not outside: "
                        "./ty kitwatch --in.")
    if name == "tell_imaging_run" and not imaging():
        refuse("No imaging run is going, so there is nothing to tell. get_current_session says how the last one ended.", "NO_SESSION")
    if name == "record_home":
        at_its_home(nightorder)
    night = nightorder.state()["running"] if level in ("camera", "move") and name not in DURING else None
    if night and not night["paused"] and not night.get("stopped"):
        refuse("A night is running and has the mount and the camera: pause it, change it or stop it first.", "NIGHT_RUNNING")
    if level in ("camera", "move") and name not in DURING and not night and schedule_running():
        import schedule
        if not schedule.lent():
            refuse("A schedule made at the telescope's computer is running and has the mount and the camera: stop_night ends it.", "NIGHT_RUNNING")


def at_its_home(nightorder):
    """Home is what every limit is counted from. From a chat it is recorded only where the telescope may be moved, with the mount still, and not
    where the mount itself says the tube is somewhere else. A mount whose place is in doubt cannot say, and a wrong home moves every limit at
    once: there it is recorded at the telescope's own computer, by somebody who can see the tube."""
    import moved
    import schedule
    why = nightorder.unarmed()
    if why:
        refuse(f"Not recorded: {why}. Someone at the telescope's computer arms it: ./ty nightorder arm.", "NOT_ARMED")
    doubt = moved.doubt()
    if doubt:
        refuse(f"Not recorded from a chat: where the telescope points is in doubt {doubt}. Somebody who can see the tube at home records it at "
               "the telescope's computer: ./ty mount sethome.", "MOUNT_NOT_MOVING")
    at = schedule.mount_state()
    if not at:
        refuse("Not recorded: the mount did not say where it is. Either it is not answering or it has no home yet, which is recorded at the telescope's "
               "computer the first time.", "MOUNT_NOT_MOVING")
    if at["state"] != "stopped":
        refuse("Not recorded: the mount has to be still first. stop_mount stops it.", "MOUNT_NOT_MOVING")
    if not at["at_home"]:
        refuse("Not recorded: by its own count the mount is not at home. go_home sends it there. If the tube is at home and the count is wrong, it is "
               "recorded at the telescope's computer.", "MOUNT_NOT_MOVING")


# Work on pictures, a gigabyte each: one at a time, the next waiting its turn. 31 December 2026: one was enough to have the reviewer's
# telescope ended by its server for want of memory, and a chat may ask for several together.
HEAVY = {f"chat-{tool}" for tool in ("stack-run", "find-variables", "search-run", "combine-nights", "finish-picture", "measure-transit", "make-reference")}


def in_front(name):
    """The heavy work a new piece of it waits for: the last one asked for that has not ended."""
    import jobs
    going = [j for j in jobs.look_all() if j["name"] in HEAVY and j["phase"] in LIVE] if name in HEAVY else []
    return max(going, key=lambda j: j.get("queued") or 0)["id"] if going else None


def begin(name, command, kind="finite"):
    """Start a job; asked for again while it runs, the one running is the answer."""
    import jobs
    import nightorder
    import records
    with records.locked(nightorder.FOLDER / "tasks.json"):
        there = jobs.find(name)
        if there and jobs.look(there)["phase"] in LIVE:
            asked = [str(word) for word in command]
            try:
                its = json.loads((jobs.folder(there) / "argv.json").read_text())["argv"][1:]
            except (OSError, ValueError, KeyError):         # not written yet
                its = asked
            if its != asked:
                refuse(f"{there} is running, asked for something else ({' '.join(its)}). This was not started: ask again when that has ended.", "TASK_RUNNING")
            return {"task": there, "already": True, "note": "it was running already; get_task says how it goes"}
        first = in_front(name)
        nightorder.away(name, *command, kind=kind, after=first)
        for _ in range(60):             # through systemd it is recorded a moment later
            now = jobs.find(name)
            if now and now != there:
                return {"task": now, "already": False, "note": f"waiting for {first} to end first: one piece of work on pictures at a time" if first
                        else "started; get_task says how it goes"}
            time.sleep(0.25)
    refuse("It was asked for and has not appeared: look at get_tasks.", "INTERNAL_ERROR")


def answered(command, wait=ANSWER_S, asking=False):
    """A command run and waited for: its own JSON where it gives some, else what it said."""
    try:
        done = subprocess.run(host.runnable([str(config.ROOT / "ty"), *command]), cwd=config.ROOT, capture_output=True, text=True, timeout=wait,
                              stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        refuse(f"It did not answer in {wait} s.", "INTERNAL_ERROR")
    said = done.stdout.strip()
    try:
        found = json.loads(said)
    except ValueError:
        if done.returncode and not (asking and said):       # asked whether it is ready, "no" is an answer
            refuse(f"{said}\n{done.stderr.strip()}".strip()[-1500:] or f"It ended with {done.returncode}.")
        return {"said": said[:MOST] or done.stderr.strip()[-MOST:]}
    if isinstance(found, dict) and "ok" in found and "data" in found:
        if not found["ok"]:
            wrong = (found.get("errors") or [{}])[0]
            refuse(str(wrong.get("message") or said)[:1500], wrong.get("code") if wrong.get("code") in interface.ERRORS else "INVALID_REQUEST")
        found = found["data"]
    return found if isinstance(found, dict) else {"found": found}


def work(name, given):
    given = checked(name, given)
    allowed(name, given)
    if name == "record_home" and config.DEMO:
        return {"recorded": False, "note": "The pretend mount keeps its own home, as one with a handset does: checked that it is still and at home, not written."}
    command, how = TOOLS[name][4], TOOLS[name][5]
    try:
        if how == "here":
            return command(given)
        its = argv(name, given)
    except ValueError as problem:
        refuse(str(problem))
    if "dry" in how and its[0] != "ekosmount":      # it has no dry run: it checks every place against the limits before its first move
        answered([*its, "--dry-run"])
    if "task" not in how:
        return answered(its, asking=TOOLS[name][0] in ("read", "look"))
    if TOOLS[name][0] == "move":
        import nightorder
        nightorder.watched(begin, going_home=name == "go_home", hours=given.get("track_hours"))
    return begin(f"chat-{name.replace('_', '-')}", its)


def call(name, given, by):
    """One tool for a chat, as MCP answers it. A picture goes as a picture."""
    result = interface.run(name, lambda: work(name, given))
    data = result["data"] if isinstance(result.get("data"), dict) else {}
    image = data.pop("_image", None)
    content = [{"type": "text", "text": json.dumps(result, default=interface.jsonable)}]
    if image:
        content.append({"type": "image", "data": image, "mimeType": "image/jpeg"})
    if result["ok"] and TOOLS[name][0] in ("move", "always"):
        import nightorder
        nightorder.tell(f"{by} asked the telescope to {name.replace('_', ' ')}.")
    return {"content": content, "isError": not result["ok"]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--missing", action="store_true", help="the commands no chat reaches, and why")
    ap.add_argument("--try", dest="tried", action="store_true", help="ask every tool that only reads")
    ap.add_argument("--public", action="store_true", help="write the public connector's list for the relay")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    def one(name):
        began, given = time.time(), {"get_procedure": {"name": "focus"}, "get_task": {"task": "schedule"}, "get_picture": {"which": "stack"},
                                     "get_light_collected": {"target": "M31"}, "check_skyline": {"night": "2026-12-26"},
                                     "review_guiding": {"night": "2026-12-26"}}.get(name, {})
        got = interface.run(name, lambda: work(name, given))
        said = got["errors"][0]["message"] if got["errors"] else json.dumps(got["data"], default=interface.jsonable)
        return {"tool": name, "ok": got["ok"], "seconds": round(time.time() - began, 1), "characters": len(said), "said": said[:110]}

    def table():
        if args.public:
            import publicview
            return publicview.write_listing()
        if args.tried:
            from concurrent.futures import ThreadPoolExecutor
            with ThreadPoolExecutor(4) as four:
                rows = list(four.map(one, [n for n, t in TOOLS.items() if t[0] == "read"]))
            for r in rows if not args.json else []:
                print(f"{'ok ' if r['ok'] else 'NOT'} {r['seconds']:5} s {r['characters']:6} {r['tool']:24} {r['said']}")
            return {"tried": rows}
        rows = [{"tool": n, "reaches": t[0], "does": t[1], "run": t[5]} for n, t in TOOLS.items()]
        if not args.json and args.missing:
            for why, which in WHY_NOT.items():
                print(f"{why}:\n  {which}\n")
        elif not args.json:
            for r in rows:
                print(f"{r['reaches']:7} {r['tool']:28} {re.split(r'(?<=[.:]) ', r['does'])[0]}")
        return {"tools": rows, "missing": WHY_NOT}
    interface.main("chattools", table, args.json)


if __name__ == "__main__":
    main()
