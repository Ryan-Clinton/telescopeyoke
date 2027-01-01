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

The owner saying it is raining, with the kit recorded outside, starts it by
itself (28 December 2026: "the word rain should trigger an emergency response
if the kit is outside"), when that is their whole message, one to three words
(the same night a pasted review with the word in it parked a mount about to
be used): on_their_word(), which .claude/hooks/sky.py calls
before the agent has read the message. A radar or a forecast never does:
those only warn.

Not the night's end (`./ty schedule end`): the schedule's steps stay queued, for
`./ty schedule run` when it clears. Jobs queued to move the mount (`./ty bg`)
are taken off, as they would start by themselves.
"""
import argparse
import os
import re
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
CAMERA_BACK_S = 120     # Ekos stopped part way gives the camera back to the keeper, which would cool it again
CALL_WORDS = 3          # standing in it they type one to three words, so rain inside anything longer is never the call (the owner, 28 December 2026)
AGAIN_S = 300           # said twice in this long is one emergency

RAIN = re.compile(r"\b(?:rain|rains|raining)\b", re.I)
# Talk about rain, not a call: a question, rain that is not here or is over, a time to come, the alert and the radar.
TALK = re.compile(
    r"\?|\brain[,.]?py\b|^\W*(?:why|what|where|when|how|does|do|did|is|are|any|can you|check|look (?:up|at|for))\b|\brain is an? \w+"
    r"|\b(?:no|not|isn'?t|without|don'?t|if|unless|until|when|before|after|risk of|an eye|word|gap in) (?:\w+[ ']+){0,4}rain"
    r"|\brain\w* (?:has |is |will |have |to )*(?:stop|pass|clear|gone|over\b|off\b|eas|end|finish|alert|alarm|watch|warning|radar"
    r"|forecast|due|risk|chance|check|rule|code|thing|response|from \d|at \d|later|tomorrow|tonight|today)"
    r"|\b(?:stopped|yesterday|last night|tomorrow|forecast|radar) (?:\w+ ){0,2}rain|\b(?:in|of|about) (?:the )?rain\b", re.I)
NOT_TYPED = ("<", "[", "Another Claude session", "This session is being continued", "chatgpt >>")


def called(message):
    """Whether the owner's words say it is raining. Another session's message, a paste and a notice are not theirs."""
    words = re.sub(r"<system-reminder>.*?</system-reminder>", " ", message or "", flags=re.S).strip()
    if len(words.split()) > CALL_WORDS:
        return False
    words = re.sub(r"[\"“][^\"”\n]*[\"”]", " ", words)        # what they quote is not what they say (28 December 2026: the rule itself, quoted)
    if words.startswith(NOT_TYPED):
        return False
    return any(RAIN.search(part) and not TALK.search(part) for part in re.findall(r"[^.!?\n]+[.!?]*", words))


def warm_minutes():
    """About how long the warm-up takes, from the sensor now to what it read before it was cooled. None when not known."""
    import altair
    import keeper
    import records
    status = keeper.ask(("status",), quiet=True)
    sensor = status.get("sensor_c") if isinstance(status, dict) else None
    ambient = (records.read(config.DATA / altair.AMBIENT_FILE, {}) or {}).get("ambient")
    if sensor is None or ambient is None:
        return None
    steps = max(0, ambient - sensor) / altair.WARM_STEP_C
    return min(int(steps * altair.WARM_EVERY_S / 60), int(altair.WARM_MOST_S / 60)) + 1


def on_their_word(message, now=None, start=subprocess.Popen, unreachable=None):
    """The owner says rain and the kit is outside: the park and the warm-up started, and left running. Returns what the
    agent is to be told, or None when it was not that."""
    import keeper
    import kitwatch
    now = now or time.time()
    if not called(message) or kitwatch.status().get("state") != "out":
        return None
    reply = "Reply in ONE line. No question, no choice, no permission for their own kit, nothing about the weather or the work it stopped."
    log = config.DATA / "cache" / "emergency-park.log"
    if log.exists() and now - log.stat().st_mtime < AGAIN_S:
        return f"THE OWNER SAYS RAIN. The emergency park is already under way or just done: read {log} and say how it stands. {reply}"
    import indicam
    cold = keeper.running() or bool(indicam.night_now())
    if (unreachable or no_way_to_the_mount)() and not cold:
        return ("THE OWNER SAYS RAIN. Nothing was started: the mount's lead is already out of the laptop and no keeper holds the "
                f"camera. Say so. {reply}")
    minutes = warm_minutes() if cold else None
    with open(log, "w", encoding="utf-8") as sink:
        start([sys.executable, "-u", str(config.SRC / "emergencypark.py")], cwd=config.ROOT, start_new_session=True,
              stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT)
    camera = ("the camera is warming, safe to unplug " + (f"in about {minutes} min" if minutes else "when the phone says so")
              if cold else "another program has the camera: the log says when its warm-up starts")
    return (f"THE OWNER SAYS RAIN, with the kit outside: the emergency park HAS BEEN STARTED ({camera}). Do not start it again. "
            f"Read {log} now and say: parked, or NOT parked and why; the camera warming; when it is safe to unplug. {reply}")


def warm(say):
    """The keeper told to warm the camera; its own process does it and tells the phone when it is done. False: no keeper has it."""
    import keeper
    import ninanight
    try:
        if ninanight.own():
            warming = ninanight.warm()
            say("camera: N.I.N.A. is warming it" if warming else "camera: N.I.N.A. is not cooling one, nothing to warm")
            return warming or None      # None: no keeper to wait for either
        if not keeper.running():
            import indicam
            if indicam.end_night():
                say("camera: Ekos is being closed and the warming starts")
                return True
            say("camera: no keeper has it, nothing to warm yet")
            return False
        keeper.ask(("stop", True))
        say("camera: warming started")
        return True
    except Exception as problem:            # noqa: BLE001 - never holds up the move
        say(f"camera: the warm-up could NOT be started ({problem}): ./ty keeper stop --now \"parking\"")
        return None


def warm_when_back(say, wait_s, sleep=time.sleep):
    """Another program had the camera when this began (Ekos), so no keeper could be told: told as soon as one has it."""
    import keeper
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        if keeper.running():
            return warm(say)
        sleep(3)
    say("camera: no keeper has taken it back, so NO warm-up was started")
    return False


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


MOVES = {"mount.py", "shoot.py", "patrol.py", "polaralign.py", "polaris.py", "landmark.py", "horizon.py", "moon.py", "planet.py",
         "ekosmount.py", "ekosscheduler.py", "hometest.py", "leadtest.py", "sessiontest.py", "phd2.py", "focus.py", "schedule.py", "starwatch.py",
         "nightsetup.py", "ninanight.py"}


def drop_queued_moves(say):
    """The jobs queued to move the mount taken off the queue: one waiting for the run just stopped starts by itself the
    moment it ends (28 December 2026: `mount home` did, during the park), and none may move a tube somebody is bagging."""
    import shlex
    import jobs
    import policy
    dropped = []
    try:
        for j in jobs.look_all():
            if j["phase"] != "queued":
                continue
            words = shlex.split(j.get("command") or "")
            if policy.script_run(words) in MOVES and policy.classify(words) == "hardware":
                jobs.stop(j["id"], force=True)
                dropped.append(j["name"])
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - never holds up the move
        say(f"the queued jobs could not all be stopped: {problem}")
    if dropped:
        say("taken off the queue: " + ", ".join(dropped))
    return dropped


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


def park(say=print, send=None, home=drive_home, unreachable=no_way_to_the_mount, back_s=CAMERA_BACK_S):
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
    parts = [threading.Thread(target=lambda: got.update(camera=warm(mark)), daemon=True),
             threading.Thread(target=lambda: got.update(left=clear_the_mount(mark)), daemon=True),
             threading.Thread(target=lambda: got.update(guiding=schedule.stop_guiding(say=mark, wait_s=STOP_S)),
                              daemon=True),
             threading.Thread(target=drop_queued_moves, args=(mark,), daemon=True)]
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
    if got.get("camera") is False and not config.DEMO:      # the demo has no keeper to wait for
        warm_when_back(mark, back_s)
    return True


def main():
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args()
    return 0 if park() else 1


if __name__ == "__main__":
    sys.exit(main())
