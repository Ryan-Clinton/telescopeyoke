#!/usr/bin/env python3
"""A control console in the browser, for the person beside the telescope.

    ./ty console            open the console (http://127.0.0.1:8081)
    ./ty console --demo     try it with a simulated mount and a made-up run

Every button runs one of the project's own commands, as a person would type
it, so every limit and the MOTION_LOCKED file apply as they always do. A move
is first planned with --dry-run and shown; the mount moves only when the
person confirms that plan. Stop is always allowed.

It listens on this computer only and needs a key made each time it starts.
serve.py remains the read-only page for the rest of the house. The design is
in docs/gui.md.
"""
import os
import sys

if "--demo" in sys.argv[1:]:
    os.environ["TY_DEMO"] = "1"      # before anything is imported: the demo keeps its own files

import argparse
import json
import math
import secrets
import subprocess
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import config
import host
import interface
import jobs

ROOT = config.ROOT
PAGE = ROOT / "console"
WEB = config.DATA / "web"
PYTHON = sys.executable

PLAN_LIFE = 120     # seconds a plan may be confirmed for
# Seconds a job asked to end is given before it is killed. On Windows the
# request is only noticed between calls, so it must outlast a frame arriving.
FINISH_WAIT = 30
KEEP_LINES = 400    # progress lines kept per job

# The page's own files, and the pictures it may show. Nothing else is served.
FILES = {"/": ("index.html", "text/html; charset=utf-8"),
         "/console.css": ("console.css", "text/css; charset=utf-8"),
         "/console.js": ("console.js", "text/javascript; charset=utf-8"),
         "/icons.svg": ("icons.svg", "image/svg+xml")}
PICTURES = ("latest.jpg", "stack.jpg", "scope.jpg", "clouds.jpg", "landmark.jpg", "polaris.jpg")

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; "
                               "script-src 'self'; connect-src 'self'; frame-ancestors 'none'; "
                               "base-uri 'none'; form-action 'self'",
    "X-Frame-Options": "DENY",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class Refused(Exception):
    """A request the console will not act on. Becomes an error envelope."""

    def __init__(self, message, status=409, code="INVALID_REQUEST"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


# --- what the console can be asked to do -------------------------------------
#
# Each action builds its command from checked values and nothing else. `uses`
# says what it holds while it runs: "mount" (which Stop ends at once),
# "camera", or None for an order to a run already going. `moves` means it
# goes through a plan that a person confirms.

def target_name(params):
    import mount
    name = str(params.get("target", "")).strip()
    if not name or len(name) > 60:
        raise Refused("Choose a target.")
    try:
        return mount.find_target(name)["id"]
    except interface.Refusal as refusal:
        raise Refused(refusal.message, code=refusal.code_name)


def usual_gain():
    """The rig's own picture gain ([imaging] gain), as shoot.py and calibrate.py use."""
    return int(config.hardware().get("imaging", {}).get("gain") or 1500)


def number(params, key, low, high, default=None, whole=False):
    value = params.get(key, default)
    try:
        value = int(value) if whole else float(value)
    except (TypeError, ValueError):
        raise Refused(f"{key} must be a number.")
    if not low <= value <= high:
        raise Refused(f"{key} must be between {low:g} and {high:g}.")
    return value


def choice(params, key, allowed, default):
    value = params.get(key, default)
    if value not in allowed:
        raise Refused(f"{key} must be one of: {', '.join(map(str, allowed))}.")
    return value


def goto(params):
    return ["mount.py", "goto", target_name(params)] + (["--solve"] if params.get("solve") else [])


def run(params):
    exposure = choice(params, "exposure", ("auto", "1", "2", "3", "4"), "2")
    cmd = ["shoot.py", target_name(params), "--frames", str(number(params, "frames", 1, 5000, 60, True)),
           "--exposure", exposure, "--gain", str(number(params, "gain", 100, 5000, usual_gain(), True))]
    if not params.get("recentre", True):
        return cmd + ["--no-recentre"]   # shoot.py then never touches the mount, assist included
    return cmd + (["--assist"] if params.get("assist") else [])


def programmes():
    """The patrol programmes there are: the files in programmes/."""
    return tuple(sorted(p.stem for p in (ROOT / "programmes").glob("*.toml")))


def patrolling(params):
    cmd = ["patrol.py", choice(params, "programme", programmes(), "m31-novae")]
    if params.get("minutes") not in (None, ""):
        cmd += ["--minutes", f"{number(params, 'minutes', 1, 240):g}"]
    return cmd


def focusing(params):
    sound = choice(params, "sound", ("sound", "silent"), "sound")
    return ["focus.py"] + {"sound": [], "silent": ["--quiet"]}[sound]


def survey(params):
    cmd = ["horizon.py"]
    if params.get("trace"):
        cmd.append("--trace")
    if params.get("daylight"):
        cmd.append("--daylight")
    if params.get("fresh"):
        cmd.append("--fresh")
    return cmd


def picture_file(params):
    """A picture on this computer, by its path. It is only ever read."""
    path = params.get("file")
    if not isinstance(path, str) or not path.strip() or len(path) > 400 or path.strip().startswith("-") \
            or any(ord(c) < 32 for c in path):
        raise Refused("Give the panorama's file: its full path on this computer.")
    return path.strip().strip('"')


def which_picture(params):
    return ["--picture", str(number(params, "picture", 1, 3, 1, True))]


def panorama_mark(params):
    cmd = ["panorama.py", "mark", f"{number(params, 'x', 0, 1):g}", f"{number(params, 'y', 0, 1):g}"]
    if params.get("telescope"):
        cmd.append("--telescope")
    elif params.get("landmark"):
        cmd += ["--landmark", landmark_name({"name": params["landmark"]})]
    else:
        cmd += [f"{number(params, 'bearing', 0, 360):g}", f"{number(params, 'height', -10, 89):g}"]
    return cmd + which_picture(params)


def panorama_move(params):
    points = params.get("points")
    if not isinstance(points, list) or not 1 <= len(points) <= 150:
        raise Refused("No points of the skyline were sent.")
    pairs = []
    for point in points:
        if not isinstance(point, list) or len(point) != 2:
            raise Refused("A point of the skyline is how far across and how far down.")
        pairs.append(",".join(f"{number({'v': v}, 'v', 0, 1):.4f}" for v in point))
    return ["panorama.py", "move"] + pairs + which_picture(params)


def landmark_name(params):
    import landmark
    try:
        return landmark.name_ok(str(params.get("name", "")))
    except interface.Refusal as refusal:
        raise Refused(refusal.message)


def pointing(params):
    return ["mount.py", "point", f"{number(params, 'bearing', 0, 360):g}", f"{number(params, 'height', 2, 89):g}"]


def polar_measure(params):
    """A polar measurement, with the turns made on each pair of bolts since
    the last one if the person says what they were, to be learned from."""
    import polaralign
    turned = []
    for axis in ("azimuth", "altitude"):
        # The person says which bolt of the pair went in and how far; the
        # sign polaralign.py wants (the first of the pair is plus) is made here.
        said = params.get(axis) or {}
        if not isinstance(said, dict):
            raise Refused(f"{axis} is which bolt was turned in, and how far.")
        first, second = polaralign.PAIRS[axis]
        bolt = choice(said, "bolt", ("neither", first, second), "neither")
        turns = number(said, "turns", 0, 30, 0)
        turned.append(0 if bolt == "neither" else turns if bolt == first else -turns)
    return ["polaralign.py"] + (["--turned", f"{turned[0]:g}", f"{turned[1]:g}"] if any(turned) else [])


def calibration(params):
    kind = choice(params, "kind", ("dark", "bias", "flat"), "dark")
    return ["calibrate.py", kind, "--frames", str(number(params, "frames", 1, 200, 20, True)),
            "--exposure", f"{number(params, 'exposure', 0.001, 60, 2.0):g}",
            "--gain", str(number(params, "gain", 100, 5000, usual_gain(), True))]


def restacking(params):
    name = target_name(params)
    return ["restack.py", name] + (["--all"] if params.get("all") else [])


ACTIONS = {
    "goto":       {"label": "Go to {target}", "command": goto, "uses": "mount", "moves": True},
    "home":       {"label": "Home", "command": lambda p: ["mount.py", "home"], "uses": "mount", "moves": True},
    "zenith":     {"label": "Zenith", "command": lambda p: ["mount.py", "zenith"], "uses": "mount", "moves": True},
    "compensate": {"label": "Compensate for drift", "command": lambda p: ["mount.py", "compensate"],
                   "uses": "mount", "moves": True,
                   "says": "This slews the mount twice, plate-solving each time, and then changes "
                           "the Dec motor's creep."},
    "drift":      {"label": "Measure drift", "command": lambda p: ["mount.py", "drift"],
                   "uses": "mount", "moves": True,
                   "says": "The tube does not slew, but the Dec motor's creep will be changed."},
    "sync":       {"label": "Sync from plate solve", "command": lambda p: ["mount.py", "sync"],
                   "uses": "mount", "moves": False},
    "position":   {"label": "Read position", "command": lambda p: ["mount.py", "status"],
                   "uses": "mount", "moves": False, "demo": True},
    "run":        {"label": "Image {target}", "command": run, "uses": "mount", "moves": True},
    "patrol":     {"label": "Discovery patrol", "command": patrolling, "uses": "mount", "moves": True,
                   "says": "It points at each field in turn, images it, and looks for anything new "
                           "against the field's reference. A MOTION_LOCKED file stops it before anything moves."},
    "focus":      {"label": "Focusing", "command": focusing, "uses": "camera", "moves": False},
    "horizon":    {"label": "Horizon survey", "command": survey, "uses": "mount", "moves": True,
                   "says": "This moves the mount all over the sky, over the pole and back, for "
                           "about a minute per look. Keep clear of it while it runs."},
    "compendium": {"label": "Download Gary Imm's Compendium", "uses": None, "moves": False,
                   "command": lambda p: ["compendium.py", "fetch"]},
    "horizon-forget": {"label": "Forget the measured skyline", "uses": None, "moves": False,
                       "command": lambda p: ["horizon.py", "--forget"]},
    # The skyline from a phone panorama (panorama.py). None of it moves the
    # mount; a mark taken from the telescope reads where it points.
    "panorama-use":    {"label": "Find the skyline in a panorama", "uses": None, "moves": False,
                        "command": lambda p: ["panorama.py", "use", picture_file(p)]},
    "panorama-also":   {"label": "Add a panorama from another height", "uses": None, "moves": False,
                        "command": lambda p: ["panorama.py", "also", picture_file(p)]},
    "panorama-mark":   {"label": "Mark the panorama", "uses": None, "moves": False, "command": panorama_mark},
    "panorama-unmark": {"label": "Remove a mark", "uses": None, "moves": False,
                        "command": lambda p: ["panorama.py", "unmark", str(number(p, "mark", 1, 20, whole=True))]
                        + which_picture(p)},
    "panorama-move":   {"label": "Correct the skyline", "uses": None, "moves": False, "command": panorama_move},
    "panorama-save":   {"label": "Keep the panorama's skyline", "uses": None, "moves": False,
                        "command": lambda p: ["panorama.py", "save"]},
    "panorama-clear":  {"label": "Clear the panoramas", "uses": None, "moves": False,
                        "command": lambda p: ["panorama.py", "clear"]},
    # Fetches nothing from the network and needs no camera to start: it is
    # what says why there is no camera yet.
    "camera-setup": {"label": "Set up the camera", "uses": "camera", "moves": False,
                     "command": lambda p: ["camera_setup.py", "--open"]},
    "point":      {"label": "Point at a bearing", "command": pointing, "uses": "mount", "moves": True},
    "landmark-remember": {"label": "Remember landmark", "uses": "mount", "moves": False,
                          "command": lambda p: ["landmark.py", "remember", landmark_name(p)]},
    "landmark-check":    {"label": "Check landmark", "uses": "mount", "moves": True,
                          "command": lambda p: ["landmark.py", "check", landmark_name(p), "--watch", "40"],
                          "says": "The mount turns to where it was when the landmark was remembered, holds "
                                  "there, and photographs it every few seconds for two minutes while you "
                                  "turn the azimuth bolts. Press Finish when it is on the cross."},
    "polar":      {"label": "Polar alignment", "command": lambda p: polar_measure(p), "uses": "mount", "moves": True,
                   "says": "This photographs the sky where the telescope is, slews 25° away from the "
                           "meridian twice, photographing each time, and returns. Start from a target "
                           "well away from the pole."},
    # Polar alignment before dark, from Polaris alone (polaris.py).
    "polaris-check": {"label": "Is it worth trying by day", "uses": "camera", "moves": False,
                      "command": lambda p: ["polaris.py", "check"]},
    "polaris-find":  {"label": "Find Polaris by day", "uses": "mount", "moves": True,
                      "command": lambda p: ["polaris.py", "find", "--record"] + (["--anyway"] if p.get("anyway") else []),
                      "says": "From the home position the RA axis turns 88° to one side and across to the "
                              "other, and back again if the star is further out: the counterweight bar "
                              "swings level both ways. The tube tips a few degrees either side of the pole. "
                              "It stops at the first look that shows Polaris. It will not start on a focus "
                              "nobody has checked today."},
    "polaris-align": {"label": "Measure from Polaris", "uses": "mount", "moves": True,
                      "command": lambda p: ["polaris.py", "align", "--watch", "60"],
                      "says": "With Polaris in view, the tube tips a tenth of a degree and the RA axis turns "
                              "to five readings up to 12° apart, then goes back. It then photographs Polaris "
                              "every few seconds for about four minutes and says how far there is to go "
                              "while you turn the bolts. Press Finish when it says close enough."},
    # The rig measuring itself (ty characterise says which have been made).
    "polar-repeat": {"label": "Polar alignment, five times over", "uses": "mount", "moves": True,
                     "command": lambda p: ["polaralign.py", "--repeat", "5", "--step", f"{number(p, 'step', 5, 25, 12):g}"],
                     "says": "Five polar measurements one after another, to see how well they agree: each "
                             "slews 12° away from the meridian twice and returns. Leave the bolts alone until "
                             "it has finished. About ten minutes."},
    "find-home": {"label": "Find the true home position", "uses": "mount", "moves": True,
                  "command": lambda p: ["mount.py", "findhome"],
                  "says": "After polar alignment. The mount goes to eight places, four each side of the "
                          "meridian, and plate-solves at each, to work out where home really is. The tube "
                          "swings over the pole once. Nothing is changed by it."},
    "true-home": {"label": "Go to the true home position", "uses": "mount", "moves": True,
                  "command": lambda p: ["mount.py", "truehome"],
                  "says": "The mount goes to the home position just measured and holds there. Mark both "
                          "joints, then switch the handset off and on with the mount on its marks."},
    "pointing-survey": {"label": "Pointing survey", "uses": "mount", "moves": True,
                        "command": lambda p: ["mount.py", "pointing"],
                        "says": "The mount goes to eight places, four each side of the meridian, and plate-solves "
                                "at each. The tube swings over the pole once. Watch it the first time."},
    "camera-timing": {"label": "Camera timing", "uses": "camera", "moves": False,
                      "command": lambda p: ["camera_test.py", "--timing"]},
    "camera-trail":  {"label": "Real exposure from star trails", "uses": "mount", "moves": True,
                      "command": lambda p: ["camera_test.py", "--trail"],
                      "says": "The mount stops following the sky for one ten-second frame, so the stars "
                              "trail, and starts following again. Point at a field with bright stars, away "
                              "from the pole, first."},
    "camera-capabilities": {"label": "What the camera is", "uses": "camera", "moves": False,
                            "command": lambda p: ["camera_test.py", "--capabilities"]},
    "camera-throughput":   {"label": "Throughput test", "uses": "camera", "moves": False,
                            "command": lambda p: ["camera_test.py", "--throughput"]},
    "camera-gain-sweep":   {"label": "Gain sweep", "uses": "camera", "moves": False,
                            "command": lambda p: ["camera_test.py", "--gain-sweep"]},
    "calibrate":  {"label": "Calibration frames", "command": calibration, "uses": "camera", "moves": False},
    "restack":    {"label": "Restack {target}", "command": restacking, "uses": "camera", "moves": False},
    # Orders to an imaging run that is already going: they hold nothing.
    "run-finish":     {"label": "Finish run", "command": lambda p: ["ty", "run", "stop"], "uses": None},
    "run-recentre":   {"label": "Re-centre", "command": lambda p: ["ty", "run", "recentre"], "uses": None},
    "run-assist-on":  {"label": "Drift assist on", "command": lambda p: ["ty", "run", "assist-on"], "uses": None},
    "run-assist-off": {"label": "Drift assist off", "command": lambda p: ["ty", "run", "assist-off"], "uses": None},
}
# The demo has a pretend mount, camera and sky, so nearly everything runs in
# it. These do not: they test or set up real equipment.
NOT_IN_DEMO = ("camera-setup", "camera-capabilities", "camera-throughput", "camera-gain-sweep",
               # The pretend sky does not turn and the pretend camera keeps perfect time.
               "camera-timing", "camera-trail", "pointing-survey", "find-home", "true-home",
               "calibrate", "sync", "drift", "compensate",
               # Each demo command starts a fresh pretend mount at home, so there
               # is no "where it was pointing" for a landmark to be remembered at.
               "landmark-remember", "landmark-check",
               # The pretend sky is a night sky: there is no daylight Polaris in it.
               "polaris-check", "polaris-find", "polaris-align")
# Setting up and testing the equipment belongs to the application's own
# window. The companion page in a browser is for observing, and is refused these.
WORKSTATION = ("camera-setup", "camera-capabilities", "camera-throughput", "camera-gain-sweep",
               "calibrate", "horizon", "horizon-forget", "panorama-use", "panorama-also", "panorama-mark",
               "panorama-unmark", "panorama-move", "panorama-save", "panorama-clear",
               "polar", "point", "landmark-remember", "landmark-check", "restack",
               "polaris-check", "polaris-find", "polaris-align",
               "drift", "compensate", "sync", "open-settings",
               "polar-repeat", "pointing-survey", "camera-timing", "camera-trail",
               "find-home", "true-home", "compendium")
# Orders that have a run move the mount or change its motors.
MOVING_ORDERS = ("run-recentre", "run-assist-on", "run-assist-off")


def moves(action, params):
    """Whether this needs a plan a person confirms. An imaging run started
    without re-centring never touches the mount, so it does not."""
    if action == "run":
        return bool(params.get("recentre", True))
    return bool(ACTIONS[action].get("moves"))


def uses(action, params):
    """What it holds while it runs: "mount" (which Stop ends at once),
    "camera", or None."""
    if action == "run" and not params.get("recentre", True):
        return "camera"
    if action == "panorama-mark" and params.get("telescope"):
        return "mount"      # it asks the mount where it points, so nothing else may have it
    return ACTIONS[action]["uses"]


def command(action, params, demo=False, dry_run=False):
    """The full command line for an action, as a list. Never a string."""
    if action not in ACTIONS:
        raise Refused(f"No such action: {action}", status=404)
    if demo and action in NOT_IN_DEMO:
        raise Refused("That tests or sets up real equipment; there is no demo of it.", code="DEMO_UNSUPPORTED")
    cmd = [PYTHON, str(config.SRC / (script := ACTIONS[action]["command"](params))[0])] + script[1:]
    if dry_run:
        cmd.append("--dry-run")
    return cmd + ["--json"]


def label(action, params):
    return ACTIONS[action]["label"].format(target=str(params.get("target", "")).strip())


# --- jobs ----------------------------------------------------------------------

def start(cmd, **more):
    return subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace", **more)


def surroundings(demo):
    """The environment a command is started in. In the demo it says so, and
    says where the demo keeps its files, so the command uses the pretend
    mount and camera and never touches a real night's files."""
    if not demo:
        return None
    return {**os.environ, "TY_DEMO": "1", "TY_DATA": str(config.DATA)}


def envelope_from(text):
    """The envelope a script printed, or None if it printed something else."""
    try:
        found = json.loads(text)
        return found if isinstance(found, dict) and "ok" in found else None
    except ValueError:
        return None


class Jobs:
    """At most one job holds the mount or the camera. This is the rule, not a
    first version of something cleverer."""

    def __init__(self, demo=False, start=start, mode="app"):
        self.demo, self.start, self.mode = demo, start, mode
        self.lock = threading.Lock()
        self.current = None       # the job running now
        self.history = []         # finished ones, newest last
        self.plans = {}           # id -> {"action", "params", "made", "plan", "used"}
        self.stopping = False     # Stop is under way: nothing may open the mount
        # Counts presses of Stop. A request to start the mount that was already
        # on its way when Stop was pressed carries the old count and is dead
        # for good: it must not start once Stop has finished.
        self.stops = 0
        self.run_scope = None     # what the run started here was allowed: {"mount": bool}
        self.position = None      # the last answer from "Read position", with its time

    # -- reading

    def describe(self, job):
        if job is None:
            return None
        return {k: job[k] for k in ("id", "action", "label", "uses", "state", "outcome", "started",
                                    "ended", "lines", "result", "error")}

    def snapshot(self):
        with self.lock:
            return {"running": self.describe(self.current),
                    "recent": [self.describe(j) for j in self.history[-10:]],
                    "stopping": self.stopping, "position": self.position, "run_scope": self.run_scope}

    # -- planning and starting

    def dry_run(self, action, params):
        """The plan for a move, or a Refused carrying the script's refusal."""
        done = subprocess.run(command(action, params, self.demo, dry_run=True), cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=120, env=surroundings(self.demo), **host.QUIET)
        answer = envelope_from(done.stdout)
        if answer is None:
            raise Refused("The plan could not be made: " + (done.stderr.strip()[-300:] or "no answer"),
                          status=500, code="INTERNAL_ERROR")
        if not answer["ok"]:
            raise PlanRefused(answer["errors"][0])
        plan = dict(answer["data"], warnings=answer["data"].get("warnings") or answer["warnings"])
        if ACTIONS[action].get("says"):
            plan["says"] = ACTIONS[action]["says"]
        return plan

    def plan(self, action, params):
        if action not in ACTIONS:
            raise Refused(f"No such action: {action}", status=404)
        self.allowed_here(action)
        if not moves(action, params):
            raise Refused(f"{action} is not planned; it does not move the mount.")
        found = self.dry_run(action, params)
        with self.lock:
            now = time.time()
            self.plans = {k: v for k, v in self.plans.items() if now - v["made"] < PLAN_LIFE}
            plan_id = uuid.uuid4().hex
            self.plans[plan_id] = {"action": action, "params": params, "made": now, "plan": found,
                                   "used": False}
        return {"id": plan_id, "action": action, "label": label(action, params), "plan": found,
                "expires_in_s": PLAN_LIFE}

    def confirm(self, plan_id):
        """Start a planned move, if the plan still holds. The plan is made
        again first: it described the world two minutes ago at most, and the
        sky and the mount move on."""
        with self.lock:
            held = self.plans.get(plan_id)
            if held is None or held["used"] or time.time() - held["made"] >= PLAN_LIFE:
                raise Refused("That plan is no longer valid. Make it again.", status=410)
            held["used"] = True
            stops = self.stops
        again = self.dry_run(held["action"], held["params"])
        if changed(held["plan"], again):
            fresh = self.plan(held["action"], held["params"])
            return dict(fresh, changed=True, message="The situation has changed. Look at the new plan.")
        return self.begin(held["action"], held["params"], stops)

    def allowed_here(self, action):
        if self.mode == "companion" and action in WORKSTATION:
            raise Refused("That is done in the TelescopeYoke application, not in the companion page.", 403)

    def act(self, action, params):
        if action not in ACTIONS:
            raise Refused(f"No such action: {action}", status=404)
        self.allowed_here(action)
        if moves(action, params):
            raise Refused(f"{label(action, params)} moves the mount: it needs a confirmed plan.")
        if action in MOVING_ORDERS:
            # shoot.py ignores these in a run started without re-centring, and
            # the console cannot know what a run started elsewhere was allowed.
            with self.lock:
                scope = self.run_scope
            if scope is None:
                raise Refused("No imaging run started from this console is going. Give the order "
                              "where the run was started.")
            if not scope["mount"]:
                raise Refused("This run was started without re-centring, so it may not move the "
                              "mount. Finish it and start one with re-centring.")
        with self.lock:
            stops = self.stops
        return self.begin(action, params, stops)

    def begin(self, action, params, stops=None):
        """Start an action. `stops` is the count of Stop presses when the
        request was made; if Stop has been pressed since, it is refused."""
        using = uses(action, params)
        cmd = command(action, params, self.demo)
        with self.lock:
            touches_mount = using == "mount" or action in MOVING_ORDERS
            if touches_mount and (self.stopping or (stops is not None and stops != self.stops)):
                raise Refused("Stop was pressed. This request is cancelled; plan it again if it is "
                              "still wanted." if not self.stopping else
                              "Stop is under way. Nothing may use the mount until it has answered.")
            if using and self.current:
                raise Refused(f"Busy: {self.current['label']} is running.")
            job = {"id": uuid.uuid4().hex, "action": action, "label": label(action, params),
                   "uses": using, "state": "running", "outcome": None, "started": time.time(),
                   "ended": None, "lines": [], "result": None, "error": None, "stopped": False}
            # A job in ./ty jobs too, started here as before so Stop kills the
            # very process holding the mount (jobs.Recorded).
            job["record"] = jobs.Recorded(f"console-{action}", cmd, why=job["label"])
            job["child"] = self.start(cmd, env=job["record"].env(surroundings(self.demo)), **host.OWN_GROUP)
            job["record"].started(job["child"].pid)
            if using:
                self.current = job
            if action == "run":
                self.run_scope = {"mount": using == "mount"}
        threading.Thread(target=self._watch, args=(job,), daemon=True).start()
        return {"job": self.describe(job)}

    def _watch(self, job):
        child = job["child"]

        def progress():
            for line in child.stderr:
                if line.strip():
                    job["lines"].append({"time": time.time(), "text": line.rstrip()})
                    del job["lines"][:-KEEP_LINES]
                    job["record"].line(line)

        reader = threading.Thread(target=progress, daemon=True)
        reader.start()
        printed = child.stdout.read()
        child.wait()
        reader.join(timeout=2)
        job["record"].ended(child.returncode)
        answer = envelope_from(printed)
        with self.lock:
            job["ended"] = time.time()
            if job["stopped"]:
                job["outcome"], job["error"] = "stopped", {"message": "Ended by Stop."}
            elif job.get("finishing") and (answer is None or answer["ok"]):
                job["outcome"], job["result"] = "finished", (answer or {}).get("data")
            elif answer and answer["ok"]:
                job["outcome"], job["result"] = "finished", answer["data"]
            else:
                job["outcome"] = "failed"
                job["error"] = (answer["errors"][0] if answer and answer["errors"] else
                                {"message": (job["lines"][-1]["text"] if job["lines"] else
                                             f"It ended with code {child.returncode} and no answer.")})
            job["state"] = "ended"
            if job["action"] == "position" and job["result"]:
                self.position = dict(job["result"], read=job["ended"])
            if self.current is job:
                self.current = None
            if job["action"] == "run":
                self.run_scope = None
            self.history.append(job)
            del self.history[:-20]

    # -- ending

    def finish(self):
        """Ask the running job to end as Ctrl+C would, so that it closes the
        camera properly; kill it only if it does not go. This is not Stop."""
        with self.lock:
            job = self.current
            if job is None:
                raise Refused("Nothing is running.")
            job["finishing"] = True
        child = job["child"]
        try:
            host.ask_to_end(child)
        except OSError:
            pass   # it has just gone by itself

        def make_sure():
            try:
                child.wait(timeout=FINISH_WAIT)
            except subprocess.TimeoutExpired:
                child.kill()
        threading.Thread(target=make_sure, daemon=True).start()
        return {"finishing": job["label"]}

    def stop(self):
        """Stop the mount, now. In this order: nothing may open the mount from
        here on; whatever holds its serial port is killed, since on Windows a
        port can be held by one process only; then the handset is told to
        stop. Returns how long that took."""
        pressed = time.monotonic()
        with self.lock:
            self.stopping = True
            self.stops += 1      # every mount start already on its way is now dead
            job = self.current if self.current and self.current["uses"] == "mount" else None
            if job:
                job["stopped"] = True
        try:
            if job:
                job["child"].kill()
                job["child"].wait(timeout=10)   # until the system says it has gone
            cmd = [PYTHON, str(config.SRC / "mount.py"), "stop", "--json"]
            done = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=30, env=surroundings(self.demo), **host.QUIET)
            answer = envelope_from(done.stdout)
        finally:
            with self.lock:
                self.stopping = False
        took = round(time.monotonic() - pressed, 2)
        ok = bool(answer and answer["ok"])
        return {"stopped": ok, "seconds": took, "ended_job": job["label"] if job else None,
                "error": None if ok else (answer["errors"][0] if answer and answer["errors"] else
                                          {"message": done.stderr.strip()[-300:] or "no answer"})}


    def close(self):
        """The console is closing: end whatever is running, and always tell
        the mount to stop, whether or not anything here was using it."""
        with self.lock:
            job = self.current
        if job and job["uses"] != "mount":
            try:
                host.ask_to_end(job["child"])
                job["child"].wait(timeout=FINISH_WAIT)
            except (OSError, subprocess.TimeoutExpired):
                job["child"].kill()
        return self.stop()


class PlanRefused(Exception):
    """The script refused the plan: the limits working, not a fault."""

    def __init__(self, error):
        super().__init__(error.get("message", ""))
        self.error = error


def changed(before, after):
    """Whether a plan made again differs in what matters from the one the
    person saw."""
    for key in ("would_move", "safe", "pier_side", "target"):
        if before.get(key) != after.get(key):
            return True
    if sorted(before.get("warnings") or []) != sorted(after.get("warnings") or []):
        return True
    a, b = before.get("goto") or before, after.get("goto") or after
    if a.get("pier_side") != b.get("pier_side"):
        return True
    for key, most in (("altitude_deg", 1.0), ("hour_angle_hours", 1 / 15)):
        if key in a and key in b and abs(a[key] - b[key]) > most:
            return True
    return False


# --- what the page reads ---------------------------------------------------------

class Reader:
    """The read-only answers, each kept for a little while so that a page
    asking every two seconds does not run the doctor every two seconds."""

    def __init__(self, demo=False, mode="app"):
        self.demo, self.mode, self.kept, self.lock = demo, mode, {}, threading.Lock()

    def get(self, name, work, seconds):
        with self.lock:
            held = self.kept.get(name)
            if held and time.time() - held[0] < seconds:
                return held[1]
        result = interface.run(name, work)
        with self.lock:
            self.kept[name] = (time.time(), result)
        return result

    def forget(self, name):
        with self.lock:
            self.kept.pop(name, None)

    def state(self):
        import agent
        import config
        site = (config.load() if config.FILE.exists() else config.example())["site"]["name"]
        sky = {}
        if self.demo:
            import simulator
            sky = {"sky": simulator.sky()}
        import activity
        import schedule
        return dict(agent.status(), demo=self.demo, site=site, capabilities=agent.capabilities(),
                    activity=activity.now(), schedule=schedule.view(),
                    available=[a for a in ACTIONS if (self.mode == "app" or a not in WORKSTATION)
                               and not (self.demo and a in NOT_IN_DEMO)],
                    **sky, **self.about())

    def about(self):
        """What this is and how it is set up, for the page's frame."""
        import agent
        import config
        import doctor
        hardware = config.hardware()
        return {"mode": self.mode, "version": agent.VERSION, "configured": config.FILE.exists(), "rig": config.RIG,
                "settings_file": str(config.FILE), "camera_backend": hardware["camera"]["backend"],
                "mount_link": doctor.mount_link(), "system": sys.platform}

    def session(self):
        import agent
        try:
            return agent.session(include_series=True)
        except interface.Refusal:
            return {"none": True}      # no imaging run yet: not a fault

    def catalogue(self):
        import mount
        import sky
        stars = [{"id": name, "alt_id": "", "name": "star", "kind": "star"} for name in mount.STARS]
        return {"targets": stars + [{k: t[k] for k in ("id", "alt_id", "name", "kind")}
                                    for t in sky.load_targets()]}

    def report(self):
        """The night as the status page shows it: the cards, the conditions,
        the timeline's hours, the ranked targets and the weather table."""
        import config
        import page
        import tonight
        cfg = config.example() if self.demo or not config.FILE.exists() else config.load()
        rep = tonight.build(cfg, demo=self.demo)
        w = rep["weather"]
        return {
            "cards": [dict(zip(("title", "big", "small", "tone"), one)) for one in page.card_data(rep)],
            "conditions": page.conditions(rep),
            "night": {k: rep[k] for k in ("sunset", "sunrise", "dark_start", "dark_end", "dark_level", "now")},
            "moon": rep["moon"],
            "hours": [{"time": h["time"], "cloud": h["cloud"], "level": page.level(h["cloud"], 25, 60)}
                      for h in w["hours"]] if w else [],
            "weather_head": tonight.WEATHER_HEAD,
            "weather_rows": page.weather_rows(w) if w else [],
            "target_head": tonight.TARGET_HEAD,
            "targets": [{"id": t["id"], "name": t["name"], "kind": t["kind"], "score": round(t["score"]),
                         "best": t["best"], "best_alt": round(t["best_alt"]), "direction": t["direction"],
                         "start": t["start"], "end": t["end"], "tags": t["tags"], "now": t["now"],
                         "rating": t.get("rating"), "note": t.get("note", ""), "palette": t.get("palette"),
                         "row": tonight.target_row(i, t)}
                        for i, t in enumerate(rep["targets"][:40], 1)],
        }

    def system(self):
        """The state of the kit as the status page's rows."""
        import serve
        return {"rows": serve.system_status()}

    def finished(self):
        """File names of the finished pictures in web/. None in the demo: its
        run is made up, and the real ones are not part of it."""
        import serve
        return [p["file"] for p in serve.pictures()]

    def gallery(self):
        import serve
        return {"pictures": serve.pictures()}

    def landmarks(self):
        import landmark
        return {"landmarks": landmark.listed(), "degrees_per_pixel": landmark.scale()}

    def polar(self):
        """The last polar alignment measurement, if there is one."""
        import mount
        import polaralign
        nothing = {"measured": None, "first": polaralign.guidance(0.0, 0.0)["first"]}
        if not mount.DRIFT_FILE.exists():
            return nothing
        saved = json.loads(mount.DRIFT_FILE.read_text(encoding="utf-8"))
        found = saved.get("polar")
        if not found:
            return nothing
        import config
        import polaralign
        settings = config.load() if config.FILE.exists() and not self.demo else config.example()
        return {"measured": saved.get("saved"), "azimuth_deg": round(found["azimuth"], 2),
                "altitude_deg": round(found["altitude"], 2),
                # What to do with your hands about it: which bolt, about how far.
                "guidance": polaralign.for_mount(found["azimuth"], found["altitude"], settings)}

    def framing(self, name):
        """How a target fits the camera: the field of view from the sensor
        and focal length in the settings, and the target's size from the
        catalogue where it gives one."""
        import config
        import mount
        cfg = config.hardware()
        camera, focal = cfg["camera"], config.focal_length(cfg)     # the camera in use through its train
        degrees = lambda pixels: math.degrees(pixels * camera["pixel_size_um"] / 1000 / focal)
        target = mount.find_target(name)
        return {"field_deg": [round(degrees(camera["width"]), 3), round(degrees(camera["height"]), 3)],
                "scale_arcsec_px": round(206.265 * camera["pixel_size_um"] / focal, 2),
                "size_arcmin": target.get("size"), "minor_arcmin": target.get("minor")}

    def settings(self):
        """Every setting the application can change, with its value now."""
        import config
        if self.mode != "app":
            raise interface.Refusal("INVALID_REQUEST", "Settings are changed in the TelescopeYoke application.")
        written = config._read(config.EXAMPLE if self.demo or not config.FILE.exists() else config.FILE)
        in_use = config._merged(written)
        # A setting that may be left blank shows what the file says, blank
        # included; the rest show the value in use, default or not. A list
        # (["youtube", "twitch"] for the stream) shows as its choice, joined by +.
        def shown(value):
            return "+".join(map(str, value)) if isinstance(value, list) else value
        # [camera] is the 183c's table whichever camera is in use now; a
        # profile's own table is its [cameras.NAME].
        in_use = dict(in_use, camera=in_use["cameras"][config.LEGACY_CAMERA])
        import compendium
        return {"file": str(config.FILE), "exists": config.FILE.exists(), "demo": self.demo,
                "compendium": compendium.status(),
                "fields": [dict({"section": name, "key": key, "label": label, "kind": kind, "help": text,
                                 "value": shown(config.section_of(written if limits.get("optional") else in_use,
                                                                  name).get(key))},
                                **limits)
                           for name, key, label, kind, text, limits in config.SETTINGS]}

    def onboard(self):
        """How far the first setup has got and what was found here, for the
        Welcome screen; doctor.py's checks are the state's already."""
        import onboard
        if self.mode != "app":
            raise interface.Refusal("INVALID_REQUEST", "Setting up is done in the TelescopeYoke application.")
        return dict(onboard.report(check=False), goals=onboard.GOALS, experiences=onboard.EXPERIENCE)

    def services(self):
        """The outside services and how each stands, for the Welcome screen. No key is ever in it."""
        import services
        if self.mode != "app":
            raise interface.Refusal("INVALID_REQUEST", "Setting up is done in the TelescopeYoke application.")
        return services.report()

    def discovery(self):
        """The patrol programmes, the newest patrol's answer, and the
        candidates still open, for the Discovery screen."""
        import candidates
        import patrol
        out = {"programmes": [], "latest": None, "open": []}
        for name in programmes():
            p = patrol.programme(name)
            out["programmes"].append({"name": name, "target": p.get("mosaic") or p.get("target"),
                                      "panels": bool(p.get("mosaic")), "minutes": p.get("minutes")})
        answers = sorted((config.DATA / "frames").glob("*/*/patrol.json"), key=lambda f: f.stat().st_mtime)
        if answers:
            found = json.loads(answers[-1].read_text(encoding="utf-8"))
            out["latest"] = {"session": found.get("session"), "object": found.get("object"),
                             "summary": found.get("summary", []), "pictures": found.get("pictures", []),
                             "age_s": round(time.time() - answers[-1].stat().st_mtime)}
        for book in sorted((config.DATA / "candidates").glob("*.json")):
            for k in json.loads(book.read_text(encoding="utf-8")).get("candidates", []):
                if k.get("open"):
                    out["open"].append({"id": k["id"], "ra": k["ra"], "dec": k["dec"],
                                        "seen_on": candidates.nights_seen(k), "of": candidates.nights_looked(k)})
        return out

    def knowledge(self):
        """agent.characterise(), with whether each item's action is planned
        and confirmed first (`plan`) or simply started."""
        import agent
        found = agent.characterise()
        for item in found["items"]:
            item["plan"] = bool(item["action"] and moves(item["action"], {}))
        return found

    def focus(self):
        """The newest reading on many stars, and `live`: the newest frame's
        reading whatever it was (a ring, one star, nothing at all), with its
        level and its timing. Either is None if there has been none."""
        import focus
        out = {}
        for key, path in (("reading", focus.FOCUS_FILE), ("live", focus.LIVE_FILE)):
            try:
                found = json.loads(path.read_text(encoding="utf-8"))
                out[key] = dict(found, age_s=round(time.time() - found["saved"]))
            except (OSError, ValueError, KeyError):
                out[key] = None
        return out

    def horizon(self):
        import config
        import horizon
        import panorama
        cfg = config.load() if config.FILE.exists() and not self.demo else config.example()
        low, margin = cfg["horizon"]["min_altitude"], cfg["horizon"]["margin"]
        # A demo keeps its own files (demo/) and may show them; a demo page
        # over the real ones shows the example's empty horizon instead.
        ours = config.DEMO or not self.demo
        kept = horizon.measured() if ours else {}
        return {"min_altitude": low, "margin": margin, "blocked": cfg["horizon"].get("blocked", []),
                "skyline": kept.get("skyline"), "source": kept.get("source"), "surveyed": kept.get("saved"),
                "usable": horizon.usable(kept["skyline"], low, margin) if kept else None,
                "warnings": kept.get("warnings", []), "in_use": cfg["horizon"]["use_survey"],
                "panorama": panorama.describe(panorama.state() if ours else {"pictures": []})}

    def chat(self):
        """How an ordinary Claude or ChatGPT chat is linked to this telescope, for the Welcome screen. The key is never in it."""
        import chatlink
        if self.mode != "app":
            raise interface.Refusal("INVALID_REQUEST", "Setting up is done in the TelescopeYoke application.")
        return chatlink.described()

    def read(self, name, query):
        import agent
        import doctor
        demo = self.demo
        if name.startswith("target/"):
            wanted = unquote(name[len("target/"):])
            return interface.run("target", lambda: dict(agent.target(wanted, demo), framing=self.framing(wanted)))
        routes = {
            "state": (self.state, 2),
            "night": (lambda: agent.night(demo), 300),
            "targets": (lambda: agent.targets(40, None, False, demo), 300),
            "observing": (lambda: agent.observing(demo), 5),
            "session": (self.session, 2),
            "doctor": (lambda: doctor.report(skip_handset=True), 15),
            "catalogue": (self.catalogue, 3600),
            "focus": (self.focus, 1),
            "horizon": (self.horizon, 1),
            "report": (self.report, 300),
            "polar": (self.polar, 2),
            "landmarks": (self.landmarks, 2),
            "settings": (self.settings, 0),
            "onboard": (self.onboard, 0),
            "services": (self.services, 0),
            "chat": (self.chat, 0),
            "system": (self.system, 10),
            "gallery": (self.gallery, 10),
            "rigs": (agent.rigs, 5),
            "characterise": (self.knowledge, 15),
            "discovery": (self.discovery, 10),
        }
        if name not in routes:
            return None
        work, seconds = routes[name]
        return self.get(name, work, seconds)


# --- the server ------------------------------------------------------------------

class Handler(BaseHTTPRequestHandler):
    """Serves the page to this computer only. GET reads; POST acts, and needs
    the key. See docs/gui.md, "The rule this changes"."""

    key = jobs = reader = None
    port = 8081
    server_version = "telescopeyoke-console"

    def log_message(self, *args):
        pass

    # -- answering

    def send(self, status, body, kind="application/json"):
        self.send_response(status)
        for name, value in HEADERS.items():
            self.send_header(name, value)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def answer(self, result, status=None):
        body = json.dumps(result, default=interface.jsonable).encode()
        self.send(status or (200 if result["ok"] else 409), body)

    def refuse(self, command, refused):
        error = {"code": refused.code, "message": refused.message, "retryable": False,
                 "advice": interface.ERRORS.get(refused.code, (False, ""))[1]}
        self.answer(interface.envelope(command, errors=[error]), refused.status)

    # -- who is asking

    def ours(self):
        """The Host header must be this console's own. A page elsewhere whose
        name has been pointed at 127.0.0.1 (DNS rebinding) sends its own."""
        return self.headers.get("Host", "") in (f"127.0.0.1:{self.port}", f"localhost:{self.port}")

    def keyed(self):
        given = self.headers.get("X-Console-Key", "").encode("utf-8", "replace")
        return secrets.compare_digest(given, self.key.encode())

    def same_origin(self):
        origin = self.headers.get("Origin")
        return origin is None or origin in (f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}")

    # -- reading

    def do_GET(self):
        path = urlparse(self.path).path
        if not self.ours():
            return self.refuse("console", Refused("Not this console's address.", 400))
        if path in FILES:
            name, kind = FILES[path]
            return self.send(200, (PAGE / name).read_bytes(), kind)
        if path.startswith("/landmarks/"):
            # The picture kept with a remembered landmark, by its name only.
            import landmark
            wanted = path[len("/landmarks/"):]
            if wanted in [f"{note['name']}.jpg" for note in landmark.listed()]:
                return self.send(200, (landmark.FOLDER / wanted).read_bytes(), "image/jpeg")
            return self.send(404, b"", "text/plain")
        if path.startswith("/horizon/"):
            # The panoramas the skyline is taken from, by their own names only.
            import panorama
            wanted = path[len("/horizon/"):]
            if wanted in [p["file"] for p in panorama.state()["pictures"]] and (panorama.FOLDER / wanted).exists():
                return self.send(200, (panorama.FOLDER / wanted).read_bytes(), "image/jpeg")
            return self.send(404, b"", "text/plain")
        if path.startswith("/pictures/"):
            name = path[len("/pictures/"):]
            if name == "scope.jpg" and not host.webcam_on("show_picture"):
                return self.send(404, b"", "text/plain")          # the webcam's picture is switched off
            if (name in PICTURES or name in self.reader.finished()) and (WEB / name).exists():
                return self.send(200, (WEB / name).read_bytes(), "image/jpeg")
            return self.send(404, b"", "text/plain")
        if path.startswith("/api/"):
            if not self.keyed():
                return self.refuse("console", Refused("The console's key is missing or wrong.", 403))
            name = path[len("/api/"):].strip("/")
            if name == "job":
                return self.answer(interface.envelope("job", self.jobs.snapshot()))
            if name == "hardware":
                # The handset is asked what it is only while no job has the mount.
                import doctor
                busy = self.jobs.current is not None
                return self.answer(interface.run("hardware", lambda: {"text": doctor.hardware_report(skip_handset=busy)}))
            result = self.reader.read(name, {})
            if result is not None:
                return self.answer(result, 200 if result["ok"] else 409)
        self.refuse("console", Refused(f"No such page: {path}", 404))

    def demo_sky(self, params):
        """Tell the demo's pretend sky and camera what to do: cloud, the
        focuser turned, the camera's lead pulled out, drift. Nothing real."""
        import simulator
        if not self.jobs.demo:
            raise Refused("That is only for the demo.", 403)
        changes = {}
        for key in ("cloud", "unplugged", "drift"):
            if key in params:
                if not isinstance(params[key], bool):
                    raise Refused(f"{key} must be on or off.")
                changes[key] = params[key]
        if "turn" in params:
            if params["turn"] not in (-1, 1):
                raise Refused("The focuser turns one step in or out.")
            changes["focus"] = simulator.sky()["focus"] + params["turn"]
        return {"sky": simulator.set_sky(**changes)}

    def save_settings(self, params):
        """Change settings in config.toml from the application's Settings
        screen. Every value is checked first; nothing is written if any is
        wrong."""
        import config
        self.jobs.allowed_here("open-settings")
        if self.jobs.demo:
            raise Refused("The demo uses the example settings; there is nothing to save.", code="DEMO_UNSUPPORTED")
        given = params.get("values")
        if not isinstance(given, dict) or not given:
            raise Refused("No settings were sent.")
        written = config._read(config.FILE) if config.FILE.exists() else {}
        in_use = config._merged(written)
        changes, wrong = {}, []
        for name, value in given.items():
            section, _, key = str(name).rpartition(".")      # a camera's own table has a dot in its name: cameras.183m
            try:
                value = config.checked(section, key, value)
            except ValueError as problem:
                wrong.append(str(problem))
                continue
            # Only what differs from the value in use is written, so saving
            # does not fill the file with defaults.
            before = config.section_of(written if value is None else in_use, section).get(key)
            if before != value:
                changes[(section, key)] = value
        if wrong:
            raise Refused(" ".join(wrong))
        try:
            if changes or not config.FILE.exists():
                config.save(changes)
        except (ValueError, OSError) as problem:
            raise Refused(f"The settings were not saved: {problem}", 500, "INTERNAL_ERROR")
        with self.reader.lock:
            self.reader.kept.clear()      # everything read from now on uses the new settings
        return {"saved": len(changes), "file": str(config.FILE)}

    def save_onboard(self, params):
        """Keep what the person pressed on the Welcome screen: that the
        equipment shown is theirs, and what they want. What has to be seen
        at the telescope (a frame, the first moves) is not confirmed here."""
        import onboard
        self.jobs.allowed_here("open-settings")
        if self.jobs.demo:
            raise Refused("The demo uses the example settings; there is nothing to keep.", code="DEMO_UNSUPPORTED")
        step, goal, experience = (params.get(k) for k in ("confirm", "goal", "experience"))
        if step is not None and step not in ("telescope", "camera", "motor-focuser", "manual-focuser", "other-focuser"):
            raise Refused("That is not confirmed from this screen.")
        if not (step or goal or experience):
            raise Refused("Nothing was sent.")
        try:
            onboard.tell(goal, experience)
            if step:
                # The values they were shown, or it is not their word for these.
                if step in ("telescope", "camera") and params.get("shown") != getattr(onboard, step)():
                    raise Refused("The settings have changed since this screen was drawn: look again.")
                onboard.confirm(step)
        except interface.Refusal as refusal:
            raise Refused(str(refusal))
        return self.reader.onboard()

    def save_services(self, params):
        """Try one service, open its page or its sign-in, or try and keep the
        key the person typed on the Welcome screen. Only the application's
        window may, and what was typed is never sent back."""
        import services
        self.jobs.allowed_here("open-settings")
        if self.jobs.demo:
            raise Refused("The demo asks no outside service.", code="DEMO_UNSUPPORTED")
        name, does = params.get("service"), params.get("do")
        try:
            service = services.named(str(name))
            if does == "page":
                webbrowser.open(service["page"])
                return dict(self.reader.services(), did=None)
            if does == "sign-in" and service["account"] == "sign-in":
                did = services.sign_in(params.get("code"))
            elif does == "test":
                did = services.test(name)
            elif does == "connect" and isinstance(params.get("values"), dict):
                did = services.connect(name, params["values"])
            else:
                raise Refused("That cannot be done from this screen.")
        except interface.Refusal as refusal:
            raise Refused(str(refusal))
        except (ValueError, KeyError, OSError) as problem:      # its kind only: its words could hold what was typed
            raise Refused(f"That failed on this computer ({type(problem).__name__}); nothing typed was kept.", 500, "INTERNAL_ERROR")
        return dict(self.reader.services(), did={k: did.get(k) for k in ("id", "ok", "detail")})

    def save_chat(self, params):
        """What a person does at the telescope's own computer before a chat can reach it, pressed instead of typed: join, a code, permit that
        one chat, arm. Only the application's window may; no chat reaches this server."""
        import chatlink
        import nightorder
        self.jobs.allowed_here("open-settings")
        if self.jobs.demo:
            raise Refused("The demo is not linked to a chat from here: docs/chat.md, \"Work the pretend telescope\".", code="DEMO_UNSUPPORTED")
        does, link = params.get("do"), params.get("chat")
        said, extra = None, {}
        if not chatlink.supported():
            raise Refused("Linking a chat works on Linux and Windows only.")
        try:
            if does == "join" and params.get("url"):
                said = f"Linked, as {chatlink.turn_on(str(params['url']).strip(), str(params.get('key') or ''))['rig']}."
            elif does == "join":
                said = f"Linked, as {chatlink.join(chatlink.PUBLIC_RELAY, None)['rig']}."
            elif does == "code":
                extra = {"code": chatlink.new_code(chatlink.joined())}
            elif does in ("permit", "forbid"):
                if link not in [c["id"] for c in chatlink.described()["chats"]]:
                    raise Refused("That chat is not connected now: look again.")
                chatlink.permit(link, does == "permit")
            elif does == "arm":
                nightorder.arm()
            elif does == "standing":
                nightorder.arm(standing=True)
            elif does == "camera":
                nightorder.arm(indoors=True)
            elif does == "trial":
                nightorder.arm(trial=True)
            elif does == "disarm":
                nightorder.disarm()
            else:
                raise Refused("That cannot be done from this screen.")
            return dict(chatlink.described(), said=said, **extra)
        except interface.Refusal as refusal:
            raise Refused(str(refusal))
        except (ValueError, KeyError, OSError) as problem:      # its kind only: its words could hold the key
            raise Refused(f"That failed on this computer ({type(problem).__name__}).", 500, "INTERNAL_ERROR")

    def open_settings(self):
        """Open config.toml in the system's own editor, making it from the
        example first if there is none. Only the application's window may."""
        import config
        import shutil as files
        self.jobs.allowed_here("open-settings")
        if self.jobs.demo:
            raise Refused("The demo uses the example settings; there is nothing to edit.", code="DEMO_UNSUPPORTED")
        made = not config.FILE.exists()
        if made:
            files.copy(config.EXAMPLE, config.FILE)
        host.open_file(config.FILE)
        return {"opened": str(config.FILE), "created": made}

    # -- acting

    def do_POST(self):
        path = urlparse(self.path).path
        name = path[len("/api/"):].strip("/") if path.startswith("/api/") else ""
        # Take what was sent before answering, even to refuse: on Windows a
        # refusal sent with the request still unread arrives as a broken connection.
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        sent = self.rfile.read(min(max(length, 0), 65536))
        if not self.ours():
            return self.refuse(name, Refused("Not this console's address.", 400))
        if not self.same_origin():
            return self.refuse(name, Refused("Requests from other pages are refused.", 403))
        if not self.keyed():
            return self.refuse(name, Refused("The console's key is missing or wrong.", 403))
        try:
            params = json.loads(sent or b"{}") if length <= 4096 else None
            if not isinstance(params, dict):
                raise ValueError
        except ValueError:
            return self.refuse(name, Refused("The request was not understood.", 400))
        jobs = self.jobs
        try:
            if name == "demo":
                data = self.demo_sky(params)
            elif name == "open/settings":
                data = self.open_settings()
            elif name == "settings":
                data = self.save_settings(params)
            elif name == "onboard":
                data = self.save_onboard(params)
            elif name == "services":
                data = self.save_services(params)
            elif name == "chat":
                data = self.save_chat(params)
            elif name == "stop":
                data = jobs.stop()
            elif name == "finish":
                data = jobs.finish()
            elif name.startswith("plan/"):
                data = jobs.plan(name[len("plan/"):], params)
            elif name.startswith("confirm/"):
                data = jobs.confirm(name[len("confirm/"):])
            elif name.startswith("action/"):
                data = jobs.act(name[len("action/"):], params)
            else:
                raise Refused(f"No such action: {path}", 404)
        except PlanRefused as refused:
            # The limits working, not a fault: 200, with the script's own refusal.
            return self.answer(interface.envelope(name, {"refused": refused.error}), 200)
        except Refused as refused:
            return self.refuse(name, refused)
        except subprocess.TimeoutExpired:
            return self.refuse(name, Refused("It did not answer in time.", 504, "INTERNAL_ERROR"))
        self.answer(interface.envelope(name, data))


def serve(port=8081, demo=False, key=None, start_job=start, mode="companion"):
    """The console's server, bound to this computer only, and its key.
    `mode` is "app" for the application's own window, which offers
    everything, or "companion" for the page in a browser, which offers
    observing and nothing that sets the equipment up."""
    key = key or secrets.token_urlsafe(24)
    handler = type("ConsoleHandler", (Handler,), {
        "key": key, "port": port, "jobs": Jobs(demo, start_job, mode), "reader": Reader(demo, mode)})
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    handler.port = server.server_address[1]   # the real one, when port 0 asked for any
    return server, key


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8081)
    ap.add_argument("--demo", action="store_true",
                    help="a simulated mount, camera and sky; needs no telescope")
    ap.add_argument("--no-browser", action="store_true", help="print the address and do not open it")
    args = ap.parse_args()
    args.demo = args.demo or config.DEMO

    server, key = serve(args.port, args.demo)
    address = f"http://127.0.0.1:{server.server_address[1]}/?key={key}"
    print(f"Console at {address}\nThis computer only. Ctrl+C to close; that also stops the mount.",
          flush=True)
    if not args.no_browser:
        webbrowser.open(address)
    jobs = server.RequestHandlerClass.jobs
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        # Closing the console ends its job and always tells the mount to stop.
        print("Closing: stopping the mount.", flush=True)
        answer = jobs.close()
        if not answer["stopped"]:
            print(f"The mount did not answer the stop: {answer['error'].get('message', '')}", flush=True)


if __name__ == "__main__":
    main()
