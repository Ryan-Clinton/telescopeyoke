#!/usr/bin/env python3
"""The evening's setup, from the kit outside to ready for the first target, with nobody and no agent running it.

    ./ty nightsetup              do what is still to do since the kit went out, and say when it is ready
    ./ty nightsetup --dry-run    what is still to do; nothing is started or moved

It does the first thing readiness.py finds missing, looks again, and goes on until nothing is: the services, the clock,
focus, the polar axis, home, the camera cold. So it takes up where it was after any stop, and what is done stands.
The commands are the ones in docs/agents/setup-routine.md; what an agent used to decide between them is here:

- A step that fails is tried again only when something has changed. The telescope looks for stars first: none, and it waits
  for them and the failure is put down to cloud; stars all along, and it has one more try, then it stops and says why.
- One soft focus reading is not soft focus: cloud does the same (26 December 2026). Two readings a minute apart must agree.
- "Out of focus" in a plate solve's words means focus, never cloud (21 December 2026: 38 minutes lost to that).
- The polar axis too far out needs hands: the phone is told, and Ekos says the numbers aloud for the bolts.
- Started again, it does not take the records' word that nothing moved while it was away: focus is checked once more, and a
  plate solve must land where the mount aims. If it does not, the tripod or tube was knocked, and polar and home are measured anew.
- The mount switched off and on has a new home: readiness.py counts none measured before it.
- The mount's server is told "at home" on the person's word that the kit is out, and never once the tube may have moved.

One runs at a time. It waits for nothing past --until; a command begun by then is let finish.
It holds the mount until it ends, so nothing else moves it between two steps and an emergency park stops this first.
Rain is never a reason to stop. What it did is kept in cache/nightsetup.json.
"""
import argparse
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta

import config
import interface
import records

KEPT = config.DATA / "cache" / "nightsetup.json"
DARK = -8               # the Sun's altitude: brighter, and dust shadows on the sky pass for stars
LOOK_MIN = 30           # how long one watch for stars lasts before the field is chosen again
EVERY_S = 15            # between its looks
SOON_S = 240            # stars seen this soon were there all along: what failed was not cloud
STEP_S = 25 * 60        # no step takes this long
COLD_S = 60 * 60        # nor cooling this
BOLTS_MIN = 15          # how long Ekos reads the bolts out for
SERVICE_S = 120
END_S = 3               # a child stopped is given this long: with the 2 s after it, inside what the emergency park gives this
USUAL_END = "05:00"
DEMO_H = 8             # a pretend night asked for in daylight
LONGEST_H = 16          # a night: a --until further off than this has passed already
KNOCKED = 0.5           # degrees a plate solve may miss the aim by, polar and home measured, before something has moved
SAME_SOFT = 0.15        # two soft readings this close are focus, not cloud


class Stuck(Exception):
    """What this cannot put right itself, in words for the phone."""


class Clouded(Stuck):
    """No stars by the time it was given: nothing is wrong, and nobody is fetched."""


def stage():
    import readiness
    return readiness.stage(cooled=False)        # the cooling goes on beside the rest: waited for last


def settings():
    return config.example() if config.DEMO else config.load()


def dark_until(when):
    """When the Sun next comes up to where the stars go, to ten minutes; `when` itself where it is that high already."""
    import sky
    from astropy.time import Time
    site = settings()["site"]
    ahead = [when + 600 * n for n in range(LONGEST_H * 6 + 1)]
    light = [t for t in ahead if sky.sun_now(site, Time(t, format="unix"))[0] >= DARK]
    return float(light[0]) if light else when


class Setup:
    def __init__(self, until=None, say=print, sleep=time.sleep, clock=time.time, tell=None, stage=stage):
        self.say, self.sleep, self.clock, self.tell, self.stage = say, sleep, clock, tell, stage
        self.began = clock()
        now = datetime.fromtimestamp(self.began)
        hour, minute = map(int, (until or USUAL_END).split(":"))
        end = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        self.end = (end + timedelta(days=end <= now)).timestamp()
        if self.end - self.began > LONGEST_H * 3600 and until is None:
            # Asked for late in a long night. The pretend sky is dark at any hour, and a directory's reviewer may come by day.
            self.end = self.began + DEMO_H * 3600 if config.DEMO else dark_until(self.began)
        if not self.began < self.end <= self.began + LONGEST_H * 3600:
            raise interface.Refusal("INVALID_REQUEST", f"{until or USUAL_END} has passed: --until a later time, for a setup that is wanted now.")
        self.child, self.field, self.log = None, None, []
        self.faults, self.focused = {}, 0
        self.motor = None
        self.blurred = False        # the last watch saw stars, out of focus
        self.cut_off = (records.read(KEPT, empty=None) or {}).get("state") == "setting up"      # the last one never ended
        self.fresh = False          # stars seen just now, and nothing done since that needs another look

    # Running things

    def ty(self, *words):
        """One project command, its lines said as they come: (its exit code, its words)."""
        self.say(f"$ ./ty {' '.join(words)}")
        began, lines = self.clock(), []
        self.child = subprocess.Popen([sys.executable, str(config.ROOT / "ty"), *words], stdin=subprocess.DEVNULL, text=True,
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace",
                                      env=dict(os.environ, PYTHONUNBUFFERED="1"))
        longer = BOLTS_MIN if "--minutes" in words else LOOK_MIN if "skywatch" in words else 0
        stopper = threading.Timer(STEP_S + longer * 60, self.stop_child)
        stopper.daemon = True
        stopper.start()
        try:
            for line in self.child.stdout:
                lines.append(line.rstrip())
                self.say(f"  {line.rstrip()}")
            code = self.child.wait()
        finally:
            stopper.cancel()
            self.stop_child()
        self.log.append({"command": " ".join(words), "at": began, "seconds": round(self.clock() - began, 1), "exit": code})
        self.keep("setting up")
        return code, "\n".join(lines)

    def stop_child(self):
        child = self.child
        if child is None or child.poll() is not None:
            return
        for sig, seconds in ((signal.SIGINT, END_S), (signal.SIGTERM, 1), (getattr(signal, "SIGKILL", signal.SIGTERM), 1)):
            try:
                child.send_signal(sig)
                child.wait(seconds)
                return
            except (OSError, ValueError, subprocess.TimeoutExpired):
                continue

    def keep(self, state, why=None):
        records.write(KEPT, {"at": self.clock(), "state": state, "why": why, "field": self.field, "commands": self.log})

    # The services, before anything that uses them

    def services(self):
        import keeper
        import mount
        import onboard
        import schedule
        schedule.rain_guard(say=self.say)
        if config.DEMO:
            return
        if config.hardware().get("mount", {}).get("link") == "indi" and mount.eqmod_serving() is None:
            self.mount_server()
        if keeper.supported() and not keeper.running():
            self.start("keeper", "keeper", "start")
        self.motor = onboard.kit()["motor_focuser"]
        if self.motor:
            import ekos
            if ekos.indi_count() is None:
                self.start("myfp2", "myfp2", "serve")
                if not self.wait_for(lambda: ekos.indi_count() is not None, SERVICE_S):
                    raise Stuck("the focuser does not answer: ./ty jobs myfp2 has its words")

    def start(self, name, *words):
        import jobs
        self.say(f"starting {name}")
        held = os.environ.pop("TY_MOUNT_OWNER", None)       # it outlives this program: no share in its hold of the mount
        try:
            return jobs.launch(name, [str(config.ROOT / "ty"), *words], kind="service", cwd=config.ROOT,
                               why="the evening's setup")
        finally:
            if held:
                os.environ["TY_MOUNT_OWNER"] = held

    def wait_for(self, true, seconds):
        end = self.clock() + seconds
        while not true():
            if self.clock() > end:
                return False
            self.sleep(2)
        return True

    def mount_server(self):
        import jobs
        import mount
        words = ("indimount", "serve")
        while True:
            job = self.start("eqmod", *words)
            self.wait_for(lambda: mount.eqmod_serving() is not None or (jobs.look(job) or {}).get("phase") == "exited", SERVICE_S)
            if mount.eqmod_serving() is not None:
                return
            said = (jobs.folder(job) / "log.txt").read_text(encoding="utf-8", errors="replace")[-1500:]
            if "--at-home" not in said or "--at-home" in words:
                raise Stuck(f"the mount's server did not start: {last(said)}")
            if self.touched():
                raise Stuck("the mount's server has lost where home is, and the tube may have moved since the kit went out: put "
                            "the tube at home by hand, switch the mount off and on, and start the setup again")
            words += ("--at-home",)     # "outside and plugged in" is their word that it is

    def link(self):
        return "handset" if config.DEMO else config.hardware().get("mount", {}).get("link", "handset")

    def touched(self):
        """Whether the mount has been used since the kit went out: the clock is set before any move."""
        import readiness
        when, _ = readiness._record("handset_clock.json", "saved")
        return bool(when and when >= readiness.deployed(self.clock()))

    # The sky

    def stars(self):
        """Point at a rich field and wait there for stars. True when they were there from the first look."""
        first = True
        while self.clock() < self.end:
            if not self.dark():
                self.say("waiting for the sky to be dark")
                self.rest(300)
                first = False
                continue
            if not self.point():
                first = False
                continue
            began = self.clock()
            minutes = min(LOOK_MIN, max(2, (self.end - began) / 60))
            until = datetime.fromtimestamp(began + minutes * 60 + 60).strftime("%H:%M")
            code, said = self.ty("skywatch", "--until", until, "--every", str(EVERY_S))
            if code == 0:
                self.blurred, self.fresh = "OUT OF FOCUS" in said, True
                return first and self.clock() - began < SOON_S
            if "No clear sky before" not in said:
                self.failed("the watch for stars", said)
            first = False
        raise Clouded("no stars before the time it was given: the setup is not finished")

    def rest(self, seconds):
        self.sleep(max(1, min(seconds, self.end - self.clock())))

    def dark(self):
        import sky
        return config.DEMO or sky.sun_now(settings()["site"], None)[0] < DARK

    def point(self):
        """Go to the field the polar check can start from. False when it is not there yet."""
        found = self.where()
        if not found:
            self.say("no rich field is high enough and clear of the skyline now; looking again in ten minutes")
            self.rest(600)
            return False
        self.field = found
        for words in (("mount", "goto", found, "--dry-run"), ("mount", "goto", found)):
            code, said = self.ty(*words)
            if code:
                self.failed(f"going to {found}", said)
                return False
        return True

    def where(self):
        import polaralign
        found = polaralign.where(settings()["site"], settings().get("horizon"))
        return found[0]["field"] if found else None

    def failed(self, what, said):
        """A failure that cloud does not explain: one more try, then stop."""
        if "motion is locked" in said.lower() or "MOTION_LOCKED" in said:
            raise Stuck(f"motion is locked: {last(said)}")
        self.faults[what] = self.faults.get(what, 0) + 1
        if self.faults[what] > 1:
            raise Stuck(f"{what} failed twice: {last(said)}")
        self.say(f"{what} failed: {last(said)}; one more try")
        self.sleep(20)
        self.services()             # one of them may be what went

    # The steps

    def clock_step(self):
        code, said = self.ty("mount", "settime")
        if code:
            self.failed("setting the clock", said)

    def reading(self):
        """One focus check: (HFR or None, good, doughnuts)."""
        code, said = self.ty("focus", "--check", "--json")
        got = envelope(said).get("data") or {}
        if code and "hfr" not in got:
            self.failed("the focus check", said)
        return got.get("hfr"), bool(got.get("good")), got.get("doughnut_px")

    def focus_step(self):
        there = self.stars()
        hfr, good, rings = self.reading()
        if good:
            return
        self.sleep(60)
        again, good, rings_again = self.reading()
        if good:
            return
        if (hfr and again and abs(hfr - again) <= SAME_SOFT * max(hfr, again)) or (rings and rings_again) or self.blurred:
            self.refocus()
            return
        self.say("the two readings do not agree: cloud, not focus")
        if there and not hfr and not again:
            self.failed("measuring focus", f"stars were seen at {self.field}, and none could be measured")

    def refocus(self):
        if not (self.motor or config.DEMO and self.motor is None):      # the pretend telescope's own motor always answers (pretendkit.py)
            raise Stuck(f"the stars at {self.field} are out of focus and no motor focuser is recorded for this rig: ./ty focus")
        self.focused += 1
        if self.focused > 3:
            raise Stuck("the stars are still out of focus after three focus runs")
        code, said = self.ty("focus", "--auto")
        self.fresh = not code
        if code and self.stars():
            self.failed("focusing", said)

    def measure(self, what, *words):
        """A measurement made of plate solves. True when it ended well."""
        if not self.fresh:
            self.stars()
        code, said = self.ty(*words)
        self.fresh = not code
        if not code:
            return True
        if "out of focus" in said.lower():
            self.say("the stars are out of focus: focus first")
            self.refocus()
        elif self.stars():
            self.failed(what, said)
        else:
            self.say(f"cloud was in the way of {what}; clear again")
        return False

    def polar_step(self):
        import readiness
        command = readiness._polar_command().split()[1:]
        now = self.check("polar")
        measured, _ = readiness._record("polar.json", "measured")
        if " over " not in now or (measured or 0) < self.began:     # an old one: the bolts may have been turned since
            if self.measure("the polar measurement", *command):
                now = self.check("polar")
                if now and " over " not in now:
                    self.failed("the polar measurement", now)
            return
        out = re.search(r"azimuth \d+', altitude \d+'", now)
        said = f"The polar axis is out: {out[0] if out else now}"
        if command[0] != "ekosmount" or self.faults.get("bolts"):
            raise Stuck(f"{said}. The bolts need turning; then start the setup again")
        self.faults["bolts"] = 1
        self.phone(f"{said}. The laptop reads the numbers out for {BOLTS_MIN} minutes: turn the bolts until both are near 0.")
        self.stars()
        self.ty("ekosmount", "bolts", "--minutes", str(BOLTS_MIN))
        self.fresh = False

    def home_step(self):
        import readiness
        measured, _ = readiness.last_home_fit()
        clock_set, _ = readiness._record("handset_clock.json", "saved")
        if not self.check("home").startswith("out by") or (measured or 0) < (clock_set or 0):
            if self.measure("measuring home", "mount", "findhome") and "not measured" in self.check("home"):
                self.failed("measuring home", "the places it measured did not agree well enough to act on")
            return
        if self.faults.get("home put right"):
            raise Stuck(f"home is still {self.check('home').split(':')[0]} after it was put right")
        indi = self.link() == "indi"
        if self.measure("putting home right", *(("ekosmount", "home") if indi else ("mount", "truehome"))):
            self.faults["home put right"] = 1
            if self.link() == "handset":        # it believes its old home until it is switched off and on there
                raise Stuck("the mount is at its true home: switch the handset off and on there, press ENTER through to its "
                            "main menu, then start the setup again")
            if indi:                    # Ekos sets it; findhome is what says it is right
                self.measure("measuring home", "mount", "findhome")

    def verify(self):
        """What an earlier start left done, checked against the sky: this was away, and the records cannot say what was
        touched meanwhile. Before the clock is set again, which forgets the pointing this goes by."""
        import readiness
        left = self.left()
        if "outside" in left or "clock" in left or "polar" in left:
            return                      # polar comes before home, so both are still to be measured
        if "home" in left:
            if not left["home"].startswith("out by"):       # that one is true home, then the handset's restart: as it should be
                readiness.disturb(["polar", "home"], "this setup was started again", self.clock())
            return
        self.say("polar and home were measured before this start: checking that nothing has moved")
        if "focus" not in left:
            self.focus_step()
        while True:
            if not self.fresh:
                self.stars()
            code, said = self.ty("mount", "goto", self.field, "--solve")
            self.fresh = False
            miss = re.search(r"off by ([+-][\d.]+)' in hour angle, ([+-][\d.]+)' in Dec", said)
            if miss:
                break
            if self.stars():
                self.failed("the check that nothing has moved", said)
        out = max(abs(float(miss[1])) * self.shrink(), abs(float(miss[2]))) / 60
        if out > KNOCKED:
            self.say(f"the mount points {out:.1f}° from where it aims: it has been moved since it was measured")
            readiness.disturb(["polar", "home"], "the mount was found moved", self.clock())
        else:
            self.say(f"nothing has moved ({out * 60:.0f}' from the aim)")

    def shrink(self):
        """Hour angle to degrees on the sky, at the field's declination."""
        import math

        import mount
        return math.cos(math.radians(mount.find_target(self.field)["dec"]))

    def left(self):
        return {c["check"]: c["detail"] for c in self.stage()["left"]}

    def check(self, name):
        return self.left().get(name, "")

    def phone(self, words):
        self.say(words)
        if self.tell:
            self.tell(words)

    def cold(self):
        import keeper
        import readiness
        if not keeper.supported():
            return

        def ready():
            if not keeper.running():
                raise Stuck("the camera's keeper has stopped: ./ty keeper status")
            return readiness.check_camera()["state"] == "ok"
        self.say("waiting for the camera to be cold")
        if not self.wait_for(ready, max(0, min(COLD_S, self.end - self.clock()))):
            raise Stuck(f"the camera is not cold: {readiness.check_camera()['detail']}")

    def run(self):
        import mount
        steps = {"clock": self.clock_step, "focus": self.focus_step, "polar": self.polar_step, "home": self.home_step}
        self.services()             # before the hold of the mount: its server will not start under one
        mount.claim("the evening's setup")
        if self.cut_off:                # a power cut or a kill leaves a slew going
            code, said = self.ty("mount", "stop")
            if code:
                raise Stuck(f"the last setup was cut off and the mount could not be told to stop: {last(said)}")
        self.verify()
        if self.link() == "handset" or not self.touched():      # it may have been off since any clock set before
            self.clock_step()
        while True:
            left = self.left()
            if "outside" in left:
                raise Stuck("the telescope is not recorded outside")
            step = next((s for s in steps if s in left), None)
            if step is None:
                break
            if self.clock() > self.end:
                raise Stuck(f"out of time, with {', '.join(left)} still to do")
            self.say(f"next: {step} ({left[step]})")
            steps[step]()
        self.cold()


def envelope(said):
    """The JSON a command ended with, whatever it printed before."""
    for at in (m.start() for m in re.finditer(r"^\{", said, re.M)):
        try:
            return json.JSONDecoder().raw_decode(said[at:])[0]
        except ValueError:
            continue
    return {}


def last(said):
    lines = [w for w in said.splitlines() if w.strip()]
    return lines[-1].strip()[:300] if lines else "it said nothing"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="say what is still to do; start and move nothing")
    ap.add_argument("--until", metavar="HH:MM", help=f"stop waiting for stars at this time ({USUAL_END}; after that, when it gets light)")
    args = ap.parse_args(argv)
    now = stage()
    if args.dry_run or now["stage"] == "indoors":
        for c in now["left"]:
            print(f"to do  {c['check']}: {c['detail']}")
        if not now["left"]:
            print("nothing: ready for the first target")
        return 0 if args.dry_run else 1
    import mount
    import notify
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED", f"Motion is locked: {mount.motion_locked()}")

    def ended(*_):
        for sig in (signal.SIGINT, signal.SIGTERM):     # once: what it is running is being stopped
            signal.signal(sig, signal.SIG_IGN)
        raise KeyboardInterrupt
    signal.signal(signal.SIGINT, ended)
    signal.signal(signal.SIGTERM, ended)
    if not records.hold(KEPT.with_name("nightsetup.running")):          # before anything is started, written or said to the phone: the first one goes on
        print("The setup is already running: this start did nothing. ./ty jobs says how far it is.")
        return 1
    setup = Setup(args.until, say=lambda words: print(words, flush=True), tell=notify.send)
    try:
        setup.run()
    except (Stuck, SystemExit) as why:          # SystemExit: a Refusal from what it calls itself
        setup.keep("stopped", str(why))
        if isinstance(why, Stuck):          # for the schedule's runner, which then knows not to try again
            interface.note_refusal(interface.Refusal("NO_SKY" if isinstance(why, Clouded) else "SETUP_STOPPED", str(why)))
        if os.environ.get("TY_SCHEDULED") and not isinstance(why, Clouded):
            print(f"Setup stopped: {why}.")         # the runner tells the person, once
        else:
            setup.phone(f"Setup stopped: {why}.")
        return 1
    except KeyboardInterrupt:
        setup.keep("stopped", "stopped from outside")
        print("setup stopped")
        return 130
    setup.keep("ready")
    setup.phone("Setup is done: focus, polar axis and home are measured. Ready for the first target.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
