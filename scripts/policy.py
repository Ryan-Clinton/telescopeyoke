#!/usr/bin/env python3
"""What each command may do, in one place: read only, write files here,
use the hardware, or reach the outside world.

    ./ty policy ./ty mount goto M27            hardware
    ./ty policy ./ty mount goto M27 --dry-run  read_only
    ./ty policy --json ./ty patrol --sweep

Every command a person or an agent can run is classed once, here, and
everything that needs to know asks this: the safety hooks an agent works
behind, the skills' pre-approved commands, and the commands page. A
script with no class counts as hardware, so nothing new is let through by
being new.

- read_only: looks, plans, dry-runs; changes nothing anywhere.
- local_write: writes files on this computer (stacks, records, caches,
  settings), or another computer of the person's own (restack.py --on).
  Nothing turns and no frame is taken.
- hardware: moves the mount or the focuser, takes frames with the camera,
  or talks to the handset or the motor board in a way that changes them.
- external: reaches someone or something outside: a message to the
  person's phone, lights and a speaker in the house, a published release.

A command is its script's class unless its words say otherwise. --help
makes any command read_only. Each script names its own safe words
(--dry-run, --plan) and what they leave it as: they are that script's
promise, and must be its real options; never assumed of a script that
has not made it. Of the other words that change a class, the
worst present decides, whatever their order. Anything not known is
hardware: an unknown command is treated as the worst it could be.
Nothing here moves the mount or uses the camera.
"""
import argparse
import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

CLASSES = ("read_only", "local_write", "hardware", "external")
HELP = ("--help", "-h")
DRY = {"--dry-run": "read_only"}

# script: (its class, {a word in the command: the class it gives instead},
#          {a safe word: the class it leaves the command, whatever else is said}).
# A word is a subcommand or a flag.
COMMANDS = {
    "agent.py": ("read_only", {}, {}),
    "agentlog.py": ("read_only", {}, {}),
    "alert.py": ("external", {"--test": "external"}, DRY),
    "presence.py": ("external", {}, DRY),
    "archive.py": ("local_write", {}, {}),           # fetches Kepler light curves from MAST into cache/
    "app.py": ("hardware", {}, {}),                 # the application drives the rig on request
    # it fetches the alerts first, plan or not
    "brokers.py": ("local_write", {"--follow": "hardware"},
                   {"--plan": "local_write", "--dry-run": "local_write"}),
    "askedfor.py": ("read_only", {}, {}),
    "build_catalogue.py": ("local_write", {}, {}),
    "compendium.py": ("local_write", {"status": "read_only"}, {}),   # fetches Gary Imm's workbook into cache/
    "calibrate.py": ("hardware", {"index": "local_write"}, {}),   # index reads the masters' headers only
    "camera_setup.py": ("local_write", {"--check": "read_only"}, {}),
    "cameras.py": ("read_only", {"--go": "local_write"}, {}),   # the profiles; move-183c --go moves the 183C's files
    "camera_probe.py": ("read_only", {}, {}),     # run alone: only the black or white window camera_test.py --timed-light shines
    "camera_test.py": ("hardware", {}, DRY),
    "candidates.py": ("read_only", {"--dismiss": "local_write", "--reopen": "local_write"}, {}),
    "clouds.py": ("read_only", {}, {}),
    "collimation.py": ("hardware", {"--file": "local_write", "--history": "read_only"}, {}),   # the camera only
    "corners.py": ("hardware", {"--file": "read_only"}, {}),   # the camera only; with --file nothing
    "compare.py": ("local_write", {}, {}),
    "console.py": ("hardware", {}, {}),             # its server runs the other scripts on request
    "steer.py": ("hardware", {}, {}),               # steering by hand: it holds and moves the mount
    "darktest.py": ("hardware", {}, {"--plan": "read_only"}),   # the camera and its cooler; keeps no frames
    "indicam.py": ("hardware", {}, DRY),   # the cooled camera through INDI; moves nothing
    "desktopqueue.py": ("local_write", {"status": "read_only", "report": "read_only"}, {}),   # runs only the jobs added to it, on the desktop
    "depth.py": ("local_write", {}, {}),
    # The jobs' records and the report; bg is classed by the command it starts (classify).
    "jobs.py": ("read_only", {"--ack": "local_write", "--busy-until": "local_write", "--stop": "hardware",
                             "--start-owed": "hardware", "--drop-owed": "local_write"}, {}),
    "difference.py": ("local_write", {}, {}),
    "doctor.py": ("read_only", {}, {}),
    "focus.py": ("hardware", {}, DRY),
    "focuser.py": ("hardware", {}, {}),
    "myfp2.py": ("hardware", {"build": "local_write"}, {}),
    "ekos.py": ("hardware", {}, {}),     # Ekos autofocus through INDI: turns the focuser, takes frames   # myFocuserPro2 on the focuser's Nano; build only compiles
    "forced.py": ("local_write", {}, {}),
    "history.py": ("read_only", {}, {}),          # what observing costs, from the sessions' records
    "stats.py": ("read_only", {}, {}),
    "situation.py": ("read_only", {}, {}),
    "bench.py": ("local_write", {"list": "read_only", "results": "read_only"}, {}),   # a Claude session on the demo only (TY_DEMO, its own TY_DATA)         # the observatory in one view, for reviews            # the observatory's record in figures
    "nightplan.py": ("local_write", {}, {"--date": "read_only"}),   # the evening's facts and briefing; moves nothing
    "nightafter.py": ("read_only", {"stack": "local_write"}, {}),   # what follows a night, queued by its end; moves nothing
    "nightreplay.py": ("read_only", {}, {}),      # a kept night replayed under a policy; moves nothing
    "outcome.py": ("read_only", {}, {}),          # what each session got, from its records
    "horizon.py": ("hardware", {"--show": "read_only", "--forget": "local_write", "--from-kstars": "local_write", "--use-aside": "local_write"}, DRY),
    "landmark.py": ("hardware", {"list": "read_only", "map": "local_write"}, DRY),
    "voice.py": ("external", {}, {}),            # speaks through the laptop
    "hometest.py": ("hardware", {}, {"--check": "read_only"}),   # a few degrees from home and back; --sim: the pretend one
    "pulsetest.py": ("hardware", {}, {"--check": "read_only"}),  # stopped during a guide pulse, at home; --sim: the pretend one
    "leadtest.py": ("hardware", {}, {"--check": "read_only"}),   # a few degrees from home and back; --sim: a fake mount
    "sessiontest.py": ("hardware", {}, {}),   # a sync made and cleared, or the driver disconnected and connected; moves nothing
    "seccam.py": ("hardware", {"status": "read_only", "look": "local_write"}, {}),   # the security camera: films, lights, framings; never the mount
    "gearcam.py": ("hardware", {"modes": "read_only"}, {}),   # the phone or the Reolink (its pan, tilt, lights); never the mount
    "literature.py": ("local_write", {}, {}),   # keeps arXiv's answers in cache/
    "liveview.py": ("hardware", {}, {}),
    "live.py": ("local_write", {}, {}),           # settings a run going reads; moves nothing itself
    "mcp_server.py": ("read_only", {}, {}),
    "livestate.py": ("read_only", {}, {}),      # the sky's and the guiding's readings, with their ages
    "chatlink.py": ("external", {"status": "read_only", "log": "read_only", "off": "local_write", "forbid": "local_write"}, {}),   # on, code, permit: let a chat read this telescope
    "chattools.py": ("read_only", {"--public": "local_write"}, {}),       # lists what a chat may ask; it is asked through chatlink.py
    "publicview.py": ("read_only", {}, {}),      # the public connector's answers; asked through chatlink.py
    "relay.py": ("external", {}, {}),           # runs on a web server, never beside the telescope
    "mosaic.py": ("local_write", {}, {}),
    "mount.py": ("hardware", {"status": "read_only", "link": "local_write"}, DRY),
    "notify.py": ("external", {}, {}),
    "panorama.py": ("local_write", {"show": "read_only"}, DRY),
    "skylineexport.py": ("local_write", {}, {}),   # the skyline as files for other programs; reads it only
    "skysweep.py": ("hardware", {"stitch": "local_write", "skyline": "local_write", "use": "local_write",
                                 "selftest": "local_write"}, DRY),   # probe and run steer the security camera
    "emergencypark.py": ("hardware", {}, {}),     # the run stopped, the camera told to warm, the tube sent home
    "patrol.py": ("hardware", {"--analyse": "local_write", "--sweep": "local_write"},
                  {"--plan": "read_only", "--dry-run": "read_only"}),
    "planet.py": ("hardware", {"--restack": "local_write"}, DRY),
    "lucky.py": ("hardware", {"stack": "local_write", "picture": "local_write", "mineral": "local_write"}, {}),     # capture uses the camera; stack and picture only read files
    "moon.py": ("hardware", {}, DRY),                          # moves the mount and uses the camera
    "investigate.py": ("local_write", {}, {}),     # asks the catalogues; keeps its record in cache/ and its report in docs/research/
    "existing.py": ("read_only", {}, {}),       # other programs' own files: opens no device, changes nothing
    # A night through N.I.N.A.: start and park move the mount, plan writes a copy of a sequence and asks N.I.N.A. nothing.
    "ninanight.py": ("hardware", {"plan": "local_write"}, DRY),
    "nina.py": ("read_only", {}, {}),           # asks N.I.N.A.'s plugin only what reads (nina.READS)
    "onboard.py": ("read_only", {"--confirm": "local_write", "--goal": "local_write",
                                 "--experience": "local_write", "--equipment": "local_write"}, {}),   # the person's word, kept
    "services.py": ("read_only", {"test": "local_write", "connect": "local_write"}, {}),   # test telegram sends one message to the person's own bot; connect is typed by them
    "software.py": ("read_only", {}, {}),       # what is installed; install.sh does the installing
    "lighttest.py":("read_only", {}, {}),       # what a house light did to the sky, from a run's records
    "alpaca.py": ("read_only", {}, {}),
    "phd2.py": ("read_only", {"gpcam": "hardware", "guide": "hardware", "strength": "hardware", "sim": "local_write"}, {}),   # gpcam uses the guide camera; guide moves the mount by PHD2's pulses; sim its own PHD2
    "indimount.py": ("local_write", {"serve": "hardware", "limits": "hardware", "inbuilt": "hardware"}, DRY),   # serve: EQMod on the real mount; limits, inbuilt: move it; sim: EQMod's simulator
    "ekoscapture.py": ("local_write", {"bench": "hardware"}, {}),   # bench: the 183M through Ekos; sim: simulators
    "ekosshoot.py": ("local_write", {}, {}),     # shoot.py on Ekos's frames, every device pretend, in a network of its own
    "ekoscold.py": ("local_write", {"bench": "hardware", "starts": "hardware", "wheel": "hardware", "hand": "hardware", "firstturn": "hardware", "switch": "hardware"}, DRY),   # bench: the 183M cooled, the wheel turned; sim: simulators
    "ekosscheduler.py": ("local_write", {"stop": "hardware", "night": "hardware"}, DRY),   # stop: ends an exposure; night: Ekos moves the real mount; sim: simulators; write, clear: files only
    "simulator.py": ("local_write", {}, {}),     # sky: the demo's pretend sky (refused outside the demo)
    "ekospolar.py": ("local_write", {}, {}),     # Ekos's polar alignment on simulators, in a network of its own
    "ekossim.py": ("local_write", {}, {}),       # whether a pretend run can touch anything real, and ekos.py on simulators
    "bigwindows.py": ("read_only", {}, {}),     # no command: fills the screen with Ekos's windows
    "ekoshome.py": ("read_only", {}, {}),       # no command: True home, run by ekosmount.py
    "kstarswindow.py": ("read_only", {}, {}),   # no command: presses the buttons of a pretend run's KStars
    "kstarsdev.py": ("local_write", {}, {}),     # builds our own copy of KStars in ~/kstars-dev; no device
    "ekosmount.py": ("hardware", {"--sim": "local_write"}, {}),   # Ekos's slew and centring, our own KStars's bolt guide and True home on the real mount (--sim: none)
    "bughunt.py": ("local_write", {}, {}),       # the bug hunt's sealed lab (no device, no network in it) and its ledger
    "upstream.py": ("local_write", {"projects": "read_only"}, {}),       # reads other projects' rules and requests; keeps copies in cache/
    "offer.py": ("local_write", {"send": "external", "list": "read_only", "show": "read_only", "check": "read_only", "others": "local_write"}, {}),   # what goes to other people's projects
    "boltsim.py": ("local_write", {}, {}),       # our own KStars's bolt guide on simulators, in ekospolar.py's sealed network
    "companion.py": ("read_only", {"watch": "local_write"}, {}),   # reads another program's frames; touches no device
    "newhardware.py": ("read_only", {"--probe": "hardware", "--known": "local_write", "--watch": "local_write"}, {}),
    "kitwatch.py": ("local_write", {"--status": "read_only"}, {}),
    "realsnapshot.py": ("local_write", {"check": "read_only"}, {}),
    "readiness.py": ("read_only", {}, {}),
    "goals.py": ("read_only", {}, {}),           # what each field is for and when it has enough
    "precision.py": ("local_write", {}, {}),     # a night's frames measured every way; keeps its answer in the session
    "plant.py": ("local_write", {}, {}),
    "eqmodcrash.py": ("read_only", {}, {}),      # a pretend board, sealed
    "nightorder.py": ("hardware", {"status": "read_only", "disarm": "local_write", "prepare": "local_write"}, {}),   # start: a whole night
    "nightsetup.py": ("hardware", {}, DRY),     # the evening's setup, step by step: moves, focuses, starts the services
    "polaralign.py": ("hardware", {}, DRY),
    "polaris.py": ("hardware", {}, DRY),
    "policy.py": ("read_only", {}, {}),
    "process.py": ("local_write", {}, {}),
    "picture.py": ("local_write", {}, {"--plan": "read_only"}),     # Siril on kept stacks and frames; --on, on the person's own desktop
    "guidelog.py": ("read_only", {}, {}),
    "guidegraph.py": ("external", {}, {"--no-send": "local_write"}),        # sent to the phone unless told not to be
    "instrument.py": ("read_only", {}, {}),
    "inventory.py": ("read_only", {"--out": "local_write"}, {}),
    "skylinecheck.py": ("read_only", {}, {}),
    "realbogus.py": ("local_write", {"show": "read_only", "score": "read_only"}, {}),
    "reference.py": ("read_only", {"--make": "local_write"}, {}),
    "release.py": ("local_write", {"--publish": "external"}, {}),
    "remote.py": ("local_write", {}, {}),
    "replay.py": ("local_write", {}, {}),
    "report.py": ("local_write", {}, {}),
    "restack.py": ("local_write", {}, {}),
    "focusdial.py": ("local_write", {}, {}),                   # draws a printable dial for the focus knob
    "guidecam.py": ("hardware", {"install": "local_write"}, {}),  # the guide camera, on its legacy library
    "backup.py": ("local_write", {"status": "read_only"}, DRY),     # copies the data to the backup disk; deletes nothing here
    "storage.py": ("read_only", {"--tidy": "local_write", "--processed": "local_write"}, DRY),    # moves finished raw files to the storage disk
    "runwatch.py": ("read_only", {}, {}),
    "diagnose.py": ("hardware", {"trip": "local_write", "found": "local_write", "trips": "read_only"},
                    {"--no-frames": "read_only"}),   # a frame from a free camera; moves nothing
    # run starts the queued steps, moves included, each when its time comes:
    # hardware, asked for like a patrol; the rest only change the plan.
    # watch sends video to a public service while a run images; frame and the
    # default view send nothing.
    "stream.py": ("read_only", {"watch": "external", "frame": "local_write", "preview": "local_write", "key": "local_write", "conversation": "local_write", "waiting": "local_write", "overwrite": "local_write", "edit": "local_write", "film": "local_write", "twitch-login": "external"}, {"--to": "local_write"}),
    "youtube.py": ("external", {"status": "external", "open": "external", "upload": "external", "details": "external", "privacy": "external"}, {}),
    "schedule.py": ("read_only", {"run": "hardware", "add": "local_write", "wait": "local_write",
                                  "clear": "local_write", "end": "hardware", "guard": "hardware",
                                  # live controls: they change the night's record and leave
                                  # orders for the run, never move anything themselves
                                  "extend": "local_write", "shorten": "local_write", "goal": "local_write",
                                  "defer": "local_write", "next": "local_write", "move": "local_write",
                                  "skip": "local_write", "fill": "local_write", "coming-in": "local_write", "come-in-check": "local_write", "replan": "local_write",
                                  "backstop": "hardware"}, {}),
    "serve.py": ("local_write", {}, {}),            # the status page: read-only to its visitors
    "shoot.py": ("hardware", {}, DRY),
    "testmode.py": ("local_write", {"status": "read_only"}, {}),   # keeps the stream off air during tests
    "movesound.py": ("local_write", {"status": "read_only", "report": "read_only", "analyse": "read_only"}, {}),   # records mount moves while on
    "skywatch.py": ("hardware", {}, {}),
    "skycam.py": ("hardware", {"at": "read_only"}, {"--show": "read_only"}),   # turns the security camera and takes its pictures; never the mount
    "snap.py": ("hardware", {}, {}),
    "solve.py": ("local_write", {}, {}),
    "starwatch.py": ("hardware", {"--measure": "local_write", "--history": "read_only", "--transit-reach": "read_only",
                                  "--hours": "read_only", "--plant": "read_only", "--export": "local_write",
                                  "--aperture": "local_write"},
                     {"--plan": "read_only", "--dry-run": "read_only"}),
    "streak.py": ("local_write", {}, {}),           # keeps CelesTrak's orbits in cache/
    "stitch.py": ("local_write", {}, {}),           # the mosaic of every night; --on stacks on the person's own desktop
    "sxwheel.py": ("hardware", {"status": "read_only"}, {}),   # the filter wheel: status only asks
    "tonight.py": ("read_only", {}, {}),
    "tour.py": ("local_write", {}, {}),
    "transits.py": ("local_write", {}, {}),
    "photometry.py": ("local_write", {}, {}),
    "variables.py": ("local_write", {}, {}),
    "vet.py": ("local_write", {}, {}),
    "watch.py": ("hardware", {}, {}),
}

# ty's own subcommands; the ones it passes straight to a script are classed
# as that script.
TY = {"run": "hardware"}
# ty's own views, which only read; anything else ty might be given is the
# worst it could be. Two of them write with a word more: `spot NAME` moves
# the rig to another spot (its settings, its skyline), `research --html`
# writes a page and `--pull` brings records from the desktop.
TY_READS = {"capabilities", "status", "context", "doctor", "night", "targets", "target", "session",
            "observing", "rigs", "characterise", "candidates", "discovery", "spot", "research", "outlook"}
TY_VALUED = {"--limit", "--kind", "--frames"}
TY_PASSES = {"emergency-park": "emergencypark.py", "mount": "mount.py", "tonight": "tonight.py", "shoot": "shoot.py", "focus": "focus.py",
             "solve": "solve.py", "restack": "restack.py", "console": "console.py", "watch-run": "runwatch.py",
             "agent-report": "agentlog.py", "streak": "streak.py",
             "lucky": "lucky.py", "moon": "moon.py", "collimation": "collimation.py", "onboard": "onboard.py", "existing": "existing.py", "nina": "nina.py",
             "jobs": "jobs.py", "bg": "jobs.py", "stats": "stats.py", "situation": "situation.py",
             "diagnose": "diagnose.py", "plan": "nightplan.py"}


def ty_script(rest):
    """The script `ty WORD ...` runs, or None for ty's own words: the table
    above first, then any script of the project by its name (ty mount,
    ty polaralign, ty sxwheel). `ty candidates` alone is ty's view, with a
    field named it is candidates.py; `ty doctor` is doctor.py."""
    if not rest:
        return None
    word = rest[0]
    if word in TY_PASSES:
        return TY_PASSES[word]
    if word == "candidates" and not any(w for w in rest[1:] if not w.startswith("-")):
        return None
    if word in TY or (word in TY_READS and word not in ("doctor", "candidates")):
        return None
    if word.replace("_", "").isalnum() and (_SRC / f"{word}.py").is_file():
        return f"{word}.py"
    return None


_SRC = Path(__file__).resolve().parent


def canonical(command):
    """A stored or scheduled command in the one form the scheduler and jobs
    check by script name: ./ty NAME ..., ./NAME.py ... (before the scripts
    moved into scripts/, 22 December 2026) and ./scripts/NAME.py ... all
    become ["./scripts/NAME.py", ...]. Only where ty runs that same script
    with the same words: `ty bg`, `ty plan`, ty's own views and anything
    else are left as they are."""
    if not command:
        return command
    command = [str(w) for w in command]
    first = command[0].replace("\\", "/")
    if first in ("./ty", "ty") or first.endswith("/ty"):
        word = command[1] if len(command) > 1 else ""
        if ty_script(command[1:]) == f"{word}.py":
            return [f"./scripts/{word}.py", *command[2:]]
        return command
    if first.endswith(".py") and first.removeprefix("./").count("/") == 0:
        name = first.removeprefix("./")
        if (_SRC / name).is_file():
            return [f"./scripts/{name}", *command[1:]]
    return command


def script_of(word):
    """The script a command's first word names, or None: ./ty mount,
    mount.py, python3 mount.py and a full path are all mount.py."""
    name = word.replace("\\", "/").rsplit("/", 1)[-1]
    if name in ("ty", "ty.cmd"):
        return "ty"
    return name if name.endswith(".py") else None


PYTHON = {"-m", "-W", "-X"}

# What starts another command, with the options of each that take a value
# (sudo -u facepipe -g dialout python3 mount.py: the command is mount.py).
LAUNCHERS = {
    **dict.fromkeys(("python", "python3", "python.exe", "python3.exe", "py", "py.exe"), PYTHON),
    "sudo": {"-u", "-g", "-U", "-C", "-D", "-h", "-p", "-r", "-t", "-T", "-R"}, "doas": {"-u", "-C"},
    "runuser": {"-u", "-g", "-G"}, "systemd-inhibit": {"--what", "--who", "--why", "--mode"},
    "systemd-run": {"-p", "--unit", "--property", "--uid", "--gid"}, "nice": {"-n"}, "ionice": {"-c", "-n", "-p"},
    "timeout": {"-s", "-k", "--signal", "--kill-after"}, "chrt": set(), "taskset": set(), "stdbuf": set(),
    "nohup": set(), "setsid": set(), "env": {"-u", "-C", "-S"}, "exec": {"-a"}, "time": set(),
    "command": set(), "builtin": set(), "flock": {"-w", "-E", "-c"}, "xvfb-run": {"-a", "-s", "-n"},
}

SHELLS = {"bash", "sh", "zsh", "dash", "powershell", "powershell.exe", "pwsh", "pwsh.exe", "cmd", "cmd.exe",
          "xargs", "eval", "source", "."}


def unwrapped(words):
    """The command without what launches it: python3 -u, sudo -u facepipe
    -g dialout, systemd-inhibit --what=sleep, timeout 900 and the like."""
    words = list(words)
    while words and Path(words[0].replace("\\", "/")).name.lower() in LAUNCHERS:
        takes_value = LAUNCHERS[Path(words[0].replace("\\", "/")).name.lower()]
        words = words[1:]
        while words and (words[0].startswith("-") or words[0].replace(".", "").isdigit() or "=" in words[0]
                         or (words[0] and words[0][0].isdigit())):    # timeout 15m, taskset 0x3, chrt 10
            option = words.pop(0)
            if option == "-m" and takes_value is PYTHON and words:
                words[0] = words[0] + ".py"    # python3 -m mount goto M27 runs mount.py
            elif option in takes_value and words:
                words.pop(0)
    return words


def script_run(argv):
    """The script a command runs, however it is called: ./ty shoot M31,
    python3 /path/shoot.py, ./ty shoot M31 and ./ty --rig x shoot are all
    shoot.py. None when it runs no script of ours (or ty's own words)."""
    words = unwrapped([str(w) for w in argv])
    if not words:
        return None
    script, rest = script_of(words[0]), words[1:]
    if script != "ty":
        return script
    while len(rest) > 1 and rest[0] in ("--rig", "--camera"):
        rest = rest[2:]
    return ty_script(rest)


def classify(argv):
    """The class of one command, as its words: ["./scripts/mount.py", "goto", "M27"]."""
    words = unwrapped(argv)
    if not words:
        return "hardware"
    script, rest = script_of(words[0]), words[1:]
    if script == "ty":
        while len(rest) > 1 and rest[0] in ("--rig", "--camera"):
            rest = rest[2:]           # which telescope or camera: the command after it decides
        if ty_script(rest):
            script, rest = ty_script(rest), (rest if rest[0] == "bg" else rest[1:])
        else:
            # ty's own words: its options (some taking a value) may come
            # before or after them, as argparse allows.
            given, words_left = [], list(rest)
            while words_left:
                w = words_left.pop(0)
                if w in TY_VALUED:
                    words_left[:1] = []
                elif not w.startswith("-"):
                    given.append(w)
            if not given:
                return "read_only"
            if given[:2] == ["run", "status"]:
                return "read_only"      # what the orders came to; it gives none
            if given[0] in TY:
                return TY[given[0]]
            if given[0] not in TY_READS:
                return "hardware"
            if given[0] == "spot" and len(given) > 1:
                return "local_write"
            if given[0] == "research" and "--pull" in rest:
                return "external"
            if given[0] == "research" and "--html" in rest:
                return "local_write"
            return "read_only"
    if script == "jobs.py" and rest and rest[0] in ("bg", "_supervise"):
        # A job is what it starts: ty bg NAME --after X -- ./ty mount goto M27 is hardware.
        return classify(rest[rest.index("--") + 1:]) if "--" in rest else "hardware"
    if script not in COMMANDS:
        return "hardware"
    keys = [w.split("=", 1)[0] for w in rest]
    if any(k in HELP for k in keys):
        return "read_only"
    default, instead, safe = COMMANDS[script]
    said = [safe[k] for k in keys if k in safe]
    if said:
        return max(said, key=CLASSES.index)
    changed = [instead[k] for k in keys if k in instead]
    return max(changed, key=CLASSES.index) if changed else default


def parts_of(command):
    """A shell line as its commands, each a list of words, split at ;, &&,
    || and | and at line breaks. Raises ValueError if it cannot be read."""
    command = command.replace("\\", "/")   # a Windows path: C:\telescopeyoke\mount.py
    command = command.replace("\n", " ;\n")   # each line is a command of its own
    lexer = shlex.shlex(command, posix=True, punctuation_chars=";&|")
    lexer.whitespace_split = True
    parts, part = [], []
    for w in lexer:
        if w and set(w) <= set(";&|"):
            parts.append(part)
            part = []
        else:
            part.append(w)
    parts.append(part)
    return [p for p in parts if p]


def classify_text(command):
    """The worst class among the project commands in a shell line, split at
    ;, &&, || and |; None if it runs none of them. A line that cannot be
    read is hardware."""
    try:
        parts = parts_of(command)
    except ValueError:
        return "hardware"
    found = [classify(p) for p in parts if unwrapped(p) and script_of(unwrapped(p)[0])]
    # Launched by something whose options are not all known here, and one
    # of ours named further on: the worst it could be.
    for p in parts:
        bare = unwrapped(p)
        if p and bare != p and bare and not script_of(bare[0]) and any(script_of(w) in COMMANDS or
                                                                         script_of(w) == "ty" for w in bare):
            found.append("hardware")
    # A command run inside another (bash -c "...", $(...), xargs, eval)
    # cannot be read word by word here: if one of ours might be in it, it
    # is taken to be the worst it could be.
    hidden = any(Path(p[0]).name.lower() in SHELLS for p in parts if p) or any(m in command for m in ("$(", "`", "<("))
    if hidden and any(name in command for name in [*COMMANDS, "ty "]):
        found.append("hardware")
    return max(found, key=CLASSES.index) if found else None


# What reaches another project ------------------------------------------------
# guard.py refuses these and offer.py runs them, once its checks pass.

GH_READS = {"list", "view", "status", "diff", "checks", "checkout", "download", "clone", "fork", "watch", "develop", "set-default", "sync"}
GH_WRITES = {"pr", "issue", "release", "repo", "label", "workflow", "run", "secret", "variable"}
GH_API_VALUED = {"-X", "--method", "-f", "--raw-field", "-F", "--field", "-H", "--header", "-q", "--jq", "--input", "-t",
                 "--template", "--cache", "--hostname", "-p", "--preview"}
REPO_URL = re.compile(r"(?:https?://(?:[^/@\s]+@)?|ssh://(?:[^/@\s]+@)?|[\w.-]+@)([\w.-]+)(?::\d+)?[:/]+([\w.-]+)/([\w.-]+?)(?:\.git)?(?:[/?#].*)?$")
COMPOSER = re.compile(r"(?<![\w.-])(?:www\.)?(github\.com|invent\.kde\.org)/([\w.-]+)/([\w.-]+)/(?:-/)?(?:merge_requests/new|merge_requests/\d+/edit|"
                      r"issues/new|issues/\d+/edit|pull/new|security/advisories/new|compare/[^\s\"']*(?:expand=1|quick_pull=1))")


def _git(cwd, *args):
    try:
        done = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _abroad_url(url, cwd, mine):
    """OWNER/REPO if that address is another project's, or the owner's public fork of one; else None."""
    m = REPO_URL.match(url)
    if not m:
        return None if url.startswith(("/", ".", "~", "file:")) else url      # a folder here, or not understood
    host, who, name = m.groups()
    if host != "github.com" or who.lower() not in mine:
        return f"{who}/{name}"
    for line in _git(cwd, "remote", "-v").splitlines():
        other = REPO_URL.match(line.split()[1])
        if other and other[3].lower() == name.lower() and other[2].lower() not in mine:
            return f"{who}/{name}"          # a fork: what is pushed there shows in an open request
    return None


def abroad_words(words, cwd, mine):
    """[(what, OWNER/REPO)] that one command, as its words, would change at another project."""
    mine = [m.lower() for m in mine]
    words = list(words)
    while words and (re.fullmatch(r"\w+=[^$]*", words[0]) or words[0] in ("(", "{", "!", "if", "then", "do", "else", "while", "until")):
        words.pop(0)
    if words and "$(" in words[0]:
        words[0] = words[0].split("$(", 1)[1]
    words = [w.lstrip("(") if i == 0 else w for i, w in enumerate(unwrapped(words))]
    if not words:
        return []
    name, rest = Path(words[0]).name, words[1:]
    if name == "git":
        while rest and rest[0].startswith("-"):
            o = rest.pop(0)
            if o == "-C" and rest:
                cwd = Path(cwd) / Path(rest.pop(0)).expanduser()
            elif o in ("-c", "--git-dir", "--work-tree") and rest:
                rest.pop(0)
        if rest[:1] != ["push"] or "--dry-run" in rest or "-n" in rest:
            return []
        where, skip = None, False
        for w in rest[1:]:
            if skip:
                skip = False
            elif w in ("-o", "--push-option", "--receive-pack", "--exec"):
                skip = True
            elif w.startswith("--repo="):
                where = where or w.split("=", 1)[1]
            elif not w.startswith("-"):
                where = where or w
        branch = _git(cwd, "branch", "--show-current")
        where = where or _git(cwd, "config", f"branch.{branch}.pushRemote") or _git(cwd, "config", "remote.pushDefault") or \
            _git(cwd, "config", f"branch.{branch}.remote") or "origin"
        url = _git(cwd, "remote", "get-url", "--push", where) or (where if re.search("[:/$]", where) else "")
        to = _abroad_url(url, cwd, mine) if url else None
        return [("git push", to)] if to else []
    if name == "gh" and rest[:1] == ["api"]:
        method, fields, path, i = None, False, "", 1
        while i < len(rest):
            w, _, value = rest[i].partition("=") if rest[i].startswith("--") else (rest[i], "", "")
            if w in GH_API_VALUED and not value:
                i += 1
                value = rest[i] if i < len(rest) else ""
            if w in ("-X", "--method"):
                method = value.upper()
            elif w.startswith("-X"):
                method = w[2:].upper()
            fields = fields or w in ("-f", "-F", "--field", "--raw-field", "--input")
            if not w.startswith("-"):
                path = path or rest[i]
            i += 1
        if (method or ("POST" if fields else "GET")) == "GET":
            return []
        if "graphql" in path:
            return [("gh api", "?")] if any("mutation" in w for w in rest) or "--input" in rest else []
        m = re.search(r"repos/([^/]+)/([^/?]+)", path)
        return [("gh api", f"{m[1]}/{m[2]}")] if m and m[1].lower() not in mine else []
    if name == "gh" and rest[:1] and rest[0] in GH_WRITES:
        given = [w for w in rest if not w.startswith("-")]
        if len(given) < 2 or given[1] in GH_READS or "--help" in rest:
            return []
        what, to = f"gh {given[0]} {given[1]}", None
        for i, w in enumerate(rest):
            if w in ("-R", "--repo") and i + 1 < len(rest):
                to = rest[i + 1]
            elif w.startswith("--repo=") or (w.startswith("-R") and len(w) > 2):
                to = w.split("=", 1)[1] if "=" in w else w[2:]
            elif REPO_URL.match(w) and not to and i == rest.index(given[1]) + 1:
                to = "/".join(REPO_URL.match(w).groups()[1:])
        if to:
            to = "/".join(to.removesuffix(".git").split("/")[-2:])
            return [(what, to)] if to.split("/")[0].lower() not in mine else []
        found = [_abroad_url(line.split()[1], cwd, mine) for line in _git(cwd, "remote", "-v").splitlines()]
        found = sorted((f for f in found if f), key=lambda f: f.split("/")[0].lower() in mine)     # the project before our fork of it
        return [(what, found[0])] if found else []
    if name in ("curl", "wget"):
        line = " ".join(words)
        m = re.search(r"api\.github\.com/repos/([^/\s]+)/([^/\s?]+)|(invent\.kde\.org)/api/", line)
        writes = re.search(r"(^|\s)(-X\s*(POST|PUT|PATCH|DELETE)|--request[ =](POST|PUT|PATCH|DELETE)|-d|--data\S*|--json|-F|--form\S*|-T|--post-\S+)(\s|=|$)", line)
        if m and writes and (m[1] or "").lower() not in mine:
            return [(name, m[3] or f"{m[1]}/{m[2]}")]
    return []


def abroad(command, cwd, mine):
    """The same for a whole shell line, a cd and bash -c "..." followed. What a script file or Python does is not seen."""
    command = re.sub(r"<<-?\s*(['\"]?)(\w+)\1([^\n]*)\n.*?\n\s*\2\s*(\n|$)", r"<< HEREDOC\3\n", command, flags=re.S)
    try:
        pieces = parts_of(command)
    except ValueError:
        return [("a line that cannot be read", "?")] if re.search(r"\bgh\s+(pr|issue|api|release)\b|\bgit\b[^\n;&|]*\bpush\b", command) else []
    found = []
    for words in pieces:
        bare = unwrapped(words)
        if bare[:1] == ["cd"] and len(bare) > 1:
            cwd = Path(cwd) / Path(bare[1]).expanduser()
            continue
        found += abroad_words(words, cwd, mine)
        if bare and Path(bare[0]).name in SHELLS and "-c" in bare[:-1]:
            found += abroad(bare[bare.index("-c") + 1], cwd, mine)
        elif bare and Path(bare[0]).name == "eval":
            found += abroad(" ".join(bare[1:]), cwd, mine)
        for w in words:
            if " " in w and "$(" in w:
                found += abroad(w.split("$(", 1)[1].rsplit(")", 1)[0], cwd, mine)
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", nargs=argparse.REMAINDER, help="the command, as it would be typed")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    if not args.command:
        ap.error("give a command")
    kind = classify(args.command)
    print(json.dumps({"command": args.command, "class": kind}) if args.json else kind)


if __name__ == "__main__":
    sys.exit(main())
