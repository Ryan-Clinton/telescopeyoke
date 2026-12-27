#!/usr/bin/env python3
"""Emergency park: the scope sent home and the camera warming, now, whatever is running.

    ./ty emergency-park

The owner, 27 December 2026, left standing in the rain at a scope that was
not moving: "when I say park it you park it there and then, regardless of any
schedule, and start warming the camera immediately. I want this in code."
That night the move was refused while the imaging run held the mount, then
waited behind a warm-up that returns only when it has finished.

At the same moment: the camera told to warm (asked, never waited for), the
schedule and whatever holds the mount stopped (by force after a few seconds),
and PHD2's guiding stopped. Then the mount goes home through mount.py, whose
motion lock and limits stand. A move that cannot be made is said at once, here
and on the phone, so nobody stands waiting for it.

Not the night's end (`./ty schedule end`): what is queued stays queued, for
`./ty schedule run` when it clears.
"""
import argparse
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime

import config
import host

STOP_S = 4          # a run is given this long to close by itself, then is made to
HOME_S = 200        # longer than any drive home (EQMod's own wait is 150 s)
BAG_IT = "Bag it as it stands, with the mount switched off."


def warm(say):
    """The keeper told to warm the camera; its own process does it and tells the phone when it is done."""
    import keeper
    try:
        if not keeper.running():
            say("camera: not being kept cold, nothing to warm")
            return
        keeper.ask(("stop", True))
        say("camera: warming started")
    except Exception as problem:            # noqa: BLE001 - never holds up the move
        say(f"camera: the warm-up could NOT be started ({problem}): ./ty keeper stop --now \"parking\"")


def make_stop(pid, wait_s=STOP_S, sleep=time.sleep):
    """A process stopped: asked, told, then ended. True once it is gone."""
    for sig, seconds in ((signal.SIGINT, wait_s), (signal.SIGTERM, 2), (getattr(signal, "SIGKILL", signal.SIGTERM), 2)):
        try:
            os.kill(int(pid), sig)
        except OSError:
            pass
        end = time.monotonic() + seconds
        while host.alive(pid) and time.monotonic() < end:
            sleep(0.2)
        if not host.alive(pid):
            return True
    return False


def clear_the_mount(say):
    """The schedule, its step and whoever holds the mount, stopped. The process still there, or None."""
    import mount
    import schedule
    try:
        left = schedule.stop_observing(say=lambda words: None, wait_s=STOP_S) or []
    except Exception as problem:            # noqa: BLE001 - whoever holds the mount is stopped below all the same
        say(f"the schedule: {problem}")
        left = []
    left = [pid for pid in left if not make_stop(pid, 0)]
    held = mount.owner()
    if held and held["pid"] != os.getpid() and not make_stop(held["pid"]):
        left.append(held["pid"])
    try:
        schedule.close_steps(time.time(), left, queued=False, why="stopped to park")
    except Exception as problem:            # noqa: BLE001
        say(f"the schedule's step could not be closed: {problem}")
    say(f"still running: process {left[0]}" if left else "nothing else is using the mount")
    return left[0] if left else None


def no_way_to_the_mount():
    """Why the mount cannot be reached at all, or None: its lead gone from USB."""
    if config.DEMO or host.WINDOWS or config.load()["mount"].get("link", "handset") not in ("indi", "eqdir", "handset"):
        return None
    return None if host.serial_ports() else "the mount's USB lead is not connected to the laptop"


def drive_home():
    """mount.py home, its own words shown as they come: 0 when it got there."""
    proc = subprocess.Popen([sys.executable, str(config.SRC / "mount.py"), "home"])
    try:
        return proc.wait(timeout=HOME_S)
    except subprocess.TimeoutExpired:
        make_stop(proc.pid)
        subprocess.run([sys.executable, str(config.SRC / "mount.py"), "stop"], timeout=60, check=False)
        return 1


def park(say=print, send=None, home=drive_home, unreachable=no_way_to_the_mount):
    """True once the mount is home."""
    import notify
    import schedule
    send = send or notify.send

    def mark(words):
        say(f"{datetime.now():%H:%M:%S} emergency park: {words}")

    def failed(why):
        words = f"The scope is NOT parked: {why}. {BAG_IT}"
        mark(words)
        send(words, say=say)
        return False

    got = {}
    parts = [threading.Thread(target=warm, args=(mark,), daemon=True),
             threading.Thread(target=lambda: got.update(left=clear_the_mount(mark)), daemon=True),
             threading.Thread(target=lambda: got.update(guiding=schedule.stop_guiding(say=mark, wait_s=STOP_S)),
                              daemon=True)]
    for part in parts:
        part.start()
    why = unreachable()
    if why:
        failed(why)
        for part in parts:                  # the run is still stopped and the camera still told
            part.join(timeout=20)
        return False
    parts[1].join(timeout=20)
    parts[2].join(timeout=12)
    if "left" not in got or got["left"]:
        return failed("what was using the mount would not stop")
    guiding = str(got.get("guiding"))
    if guiding.startswith(schedule.STILL_GUIDING) and schedule.EQMOD not in guiding:
        return failed("PHD2 is still guiding and would push the mount on its way")
    mark("going home now")
    if home() != 0:
        mark("the move home failed: once more")
        if home() != 0:
            return failed("the mount would not go home")
    mark("parked at home")
    send("The scope is parked at home.", say=say)
    parts[0].join(timeout=5)
    return True


def main():
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    return 0 if park() else 1


if __name__ == "__main__":
    sys.exit(main())
