"""The machine-readable side of telescopeyoke: one envelope for every JSON
answer, error codes that mean the same thing everywhere, and the fixed sets
of states things can be in.

People read the commands' ordinary output. Programs and language models ask
for --json and get this instead; its shape is described in schemas/ and only
changes with SCHEMA_VERSION.
"""
import contextlib
import json
import os
import sys
import time
import traceback
from datetime import datetime, timezone

import host  # noqa: F401  (makes --json output UTF-8 on every system)

SCHEMA_VERSION = "1.0"

# Every way a command can refuse or fail, with whether trying again unchanged
# could work, and what to try instead.
ERRORS = {
    "MOTION_LOCKED": (False, "A MOTION_LOCKED file blocks all movement; a person must remove it."),
    "HANDSET_NOT_ANSWERING": (True, "Check the handset is on, past its start-up screens, and the lead is in."),
    "HANDSET_NOT_SET_UP": (False, "Press ENTER through the handset's start-up screens, entering today's date."),
    "NOT_ARMED": (False, "Someone at the telescope's computer arms it for tonight: ./ty nightorder arm."),
    "NIGHT_RUNNING": (False, "Read the night's state; change or stop that night, not start another."),
    "NIGHT_NOT_STARTED": (True, "Nothing is being observed: do what the message says, then start the plan or resume the night."),
    "SETUP_STOPPED": (False, "Do what the message says by hand, then ./ty nightsetup again: it goes on from there."),
    "HANDSET_NOT_SUPPORTED": (False, "This handset's firmware is not yet supported: see docs/mounts.md and report it."),
    "MOUNT_NOT_CONNECTED": (False, "Plug in the handset's serial lead."),
    "TARGET_UNKNOWN": (False, "Use a catalogue name such as M27, NGC 7000 or Vega."),
    "TARGET_BELOW_ALTITUDE_LIMIT": (False, "Wait for it to rise, or pick a higher target."),
    "NOT_POINTED_AT_SKY": (False, "Point the tube at open sky first (./ty polaralign --clearest, ./ty mount goto), "
                           "or --camera-test for a frame that is not looking for stars."),
    "FOCUS_UNKNOWN": (False, "The focuser is not where the change between star focus and a light's focus starts: "
                      "focus on stars (./ty focus --auto) or sharpen on the light (./ty landmark sharpen) first."),
    "TARGET_BEHIND_SKYLINE": (False, "Pick a target in open sky, or --behind if the skyline is wrong there."),
    "GOTO_NOT_ARRIVED": (True, "The mount stopped away from where it was sent: check it by eye or plate solve."),
    "TARGET_BEYOND_HOUR_ANGLE_LIMIT": (False, "Pick a target nearer the meridian."),
    "TARGET_NEAR_SUN": (False, "Never point near the Sun."),
    "ALTITUDE_OUT_OF_RANGE": (False, "Altitude must be between 2 and 89 degrees."),
    "SLEW_TIMED_OUT": (True, "The mount was stopped; check it is free to move."),
    "GOTO_REFUSED": (True, "The handset would not accept the GoTo."),
    "MOUNT_NOT_MOVING": (False, "The mount says it moved and the camera says it did not. Watch one small "
                                "move; if the tube does not turn, switch the mount off and on."),
    "MOUNT_UNREACHABLE": (True, "No link reached the mount to stop it: switch the mount off if it is still moving, "
                                "then check the lead."),
    "GUIDER_NOT_STOPPED": (True, "The mount was stopped, but PHD2 did not confirm it stopped guiding: stop it in "
                                 "PHD2 (the stop button), or close PHD2, before anything else moves."),
    "MOUNT_IN_USE": (True, "Another command is moving the mount (the message names it): let it finish, "
                           "or stop it, then try again. ./ty mount stop always works."),
    "FOCUSER_NOT_MOVING": (False, "The focuser's motor turns and the stars do not change. Watch "
                                  "./ty focuser test: if the knob stays still, the coupler is slipping."),
    "FILTER_NOT_CONFIRMED": (True, "The filter wheel did not confirm the filter asked for: ./ty sxwheel status, "
                                   "check its lead through the camera's hub, then run the step again."),
    "REFOCUS_NEEDED": (False, "After a filter change the focus is not known to be right: focus with that filter "
                              "in the light path (./ty focus --auto), or measure its offset from L."),
    "CALIBRATION_REFUSED": (False, "The calibration frames asked for cannot be made as asked; the message says "
                                   "why. Change the request, the cap or the camera's settings."),
    "CALIBRATION_MISSING": (False, "A camera with matched darks (the 183M) has no matching dark, flat, "
                                   "flat-dark or bad-pixel map for these frames: make it with ./ty calibrate."),
    "PLATE_SOLVE_FAILED": (True, "Usual causes: cloud, focus, too few stars. Take a frame and look."),
    "CAMERA_BUSY": (True, "Another command has the camera: let it finish, or stop it, then try again."),
    "CAMERA_NOT_CONNECTED": (False, "Plug in the camera. Through INDI, start its driver; on Windows, "
                                    "see what doctor.py says about the camera."),
    "NO_STARS": (True, "No stars in the frame: focus far out, pointing or cloud. Look at "
                       "the newest frame, then try again."),
    "NO_SKY": (True, "The camera saw no open sky, or too little light for flats: the cap, thick cloud, the hour or the exposure. "
                     "Look at the newest frame, then try again."),
    "NO_USABLE_FRAMES": (True, "Every frame was rejected, or none could be stacked, or no flat was kept; the message and the "
                                "session log say why."),
    "FRAMES_APART": (False, "The filters' stacks frame different parts of the sky, so the target may be cut off: "
                            "take the colour again with a re-centre at each filter, or ask for it anyway."),
    "TOOL_FAILED": (False, "A free tool the picture is made with was asked for and did not run: no picture made."),
    "TOOL_MISSING": (False, "A free tool the picture is made with (GraXpert, Seti Astro Suite Pro) is not installed on this "
                            "computer: make it where they are, or ask for a --preview."),
    "NO_SESSION": (False, "No imaging run has been recorded yet."),
    "SITE_NOT_SET": (False, "Set your own latitude and longitude in config.toml: the mount's limits and the "
                            "handset's time and place are worked out for the site."),
    "NOT_READY": (False, "Fix the checks marked FAIL in data, in order, then run the check again."),
    "NO_CONFIG": (False, "Copy config.example.toml to config.toml and set the location."),
    "DEMO_UNSUPPORTED": (False, "This needs the real camera; there is no demo of it."),
    "REMOTE_FAILED": (True, "The other computer could not be reached or the work failed there; "
                             "check it is on and that ssh to it works."),
    "INVALID_REQUEST": (False, "Check the command's arguments."),
    "TASK_RUNNING": (True, "That task is still going on another request: when it has ended, ask again."),
    "INTERNAL_ERROR": (False, "Unexpected failure; see the message."),
}

# Refusals that cloud cannot cause: a step that ends on one of these is a
# fault to be told, whatever the satellite shows (schedule.py's runner).
NOT_CLOUD = {"SETUP_STOPPED", "MOTION_LOCKED", "HANDSET_NOT_ANSWERING", "HANDSET_NOT_SET_UP", "HANDSET_NOT_SUPPORTED",
             "MOUNT_NOT_CONNECTED", "SLEW_TIMED_OUT", "GOTO_REFUSED", "MOUNT_NOT_MOVING", "MOUNT_IN_USE", "MOUNT_UNREACHABLE", "FOCUSER_NOT_MOVING",
             "FILTER_NOT_CONFIRMED", "CALIBRATION_MISSING", "CAMERA_BUSY", "CAMERA_NOT_CONNECTED", "SITE_NOT_SET",
             "NO_CONFIG"}
# Refusals about one target, with the telescope well: the night goes on.
TARGET_ONLY = {"TARGET_UNKNOWN", "TARGET_BELOW_ALTITUDE_LIMIT", "TARGET_BEHIND_SKYLINE", "TARGET_BEYOND_HOUR_ANGLE_LIMIT",
               "TARGET_NEAR_SUN", "CALIBRATION_MISSING"}
# Refusals no other step would get past: the runner stops at the first.
NO_STEP_CAN = {"MOTION_LOCKED", "SITE_NOT_SET", "NO_CONFIG"}
# Set by the runner for each step it starts: where a refusal's code is kept,
# so it knows why a step failed and not only that it did.
REFUSAL_FILE = "TY_REFUSAL_FILE"


def note_refusal(refusal):
    """Keep a refusal's code and message where the runner asked (REFUSAL_FILE),
    the latest over any before. Never raises: a note lost is the runner's
    loss, never the command's."""
    where = os.environ.get(REFUSAL_FILE)
    if not where:
        return
    try:
        with open(where, "w", encoding="utf-8") as f:
            json.dump({"code": refusal.code_name, "message": refusal.message, "pid": os.getpid(),
                       "at": time.time()}, f)
    except OSError:
        pass


MOUNT_STATES = ("offline", "connected", "slewing", "tracking", "stopped", "unknown")
CAMERA_STATES = ("offline", "idle", "capturing")
IMAGING_STATES = ("idle", "capturing", "processing", "finished")


class Refusal(SystemExit):
    """A command declining to act, with a stable code. It is a SystemExit, so
    on the command line it prints its message and exits non-zero as before."""

    def __init__(self, code, message):
        assert code in ERRORS, code
        super().__init__(message)
        self.code_name, self.message = code, message

    def as_error(self):
        return error(self.code_name, self.message)


def error(code, message):
    retryable, advice = ERRORS[code]
    return {"code": code, "message": message, "retryable": retryable, "advice": advice}


def envelope(command, data=None, warnings=(), errors=()):
    """The one shape every JSON answer has."""
    return {
        "schema_version": SCHEMA_VERSION,
        "ok": not errors,
        "command": command,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "data": data if data is not None else {},
        "warnings": list(warnings),
        "errors": list(errors),
    }


def jsonable(value):
    """Datetimes and numpy numbers as plain JSON values."""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return str(value)


def emit(result):
    """Print an envelope on stdout and return the exit code that goes with it."""
    json.dump(result, sys.stdout, indent=1, default=jsonable)
    print()
    return 0 if result["ok"] else 1


def run(command, work):
    """Call work() and wrap what it returns, or how it refused, in an envelope.
    work() returns data, or (data, warnings)."""
    try:
        result = work()
    except Refusal as refusal:
        note_refusal(refusal)
        return envelope(command, errors=[refusal.as_error()])
    except SystemExit as stop:   # an older-style refusal with no code yet
        return envelope(command, errors=[error("INTERNAL_ERROR", str(stop))])
    except Exception as problem:   # the envelope must always come back
        # ...and where it went wrong must not be lost with it: the whole
        # traceback goes to stderr, never to stdout, which holds only JSON.
        traceback.print_exc(file=sys.stderr)
        return envelope(command, errors=[error("INTERNAL_ERROR", f"{type(problem).__name__}: {problem}")])
    data, warnings = result if isinstance(result, tuple) else (result, ())
    return envelope(command, data, warnings)


def hints(name, reads, overwrites=False, again=False, online=False):
    """An MCP tool's title and annotations. Both directories want a title and every hint said outright, and the hints true:
    `overwrites` is something kept that is replaced, or sent and not to be taken back; `online` reaches the public internet."""
    title = name.replace("_", " ").capitalize().replace("nina", "N.I.N.A.")
    return {"title": title, "annotations": {"title": title, "readOnlyHint": reads, "destructiveHint": overwrites,
                                            "idempotentHint": again, "openWorldHint": online}}


def main(command, work, as_json=False):
    """Run a script's work. Normally it prints as it always has. With as_json,
    whatever it prints goes to stderr and one envelope goes to stdout, so a
    program reading stdout gets JSON and nothing else."""
    if not as_json:
        try:
            return work()
        except Refusal as refusal:
            note_refusal(refusal)
            raise
        except Exception as error:
            # A camera that stopped answering (its lead out, its driver gone)
            # is kept as CAMERA_NOT_CONNECTED for the schedule's runner, which
            # otherwise asks the satellite and on a cloudy night called it
            # cloud, fetching nobody (22 December 2026, the pretend night).
            if type(error).__name__ == "IndiError" and "camera" in str(error).lower():
                note_refusal(Refusal("CAMERA_NOT_CONNECTED", str(error)))
            raise
    with contextlib.redirect_stdout(sys.stderr):
        result = run(command, work)
    raise SystemExit(emit(result))
