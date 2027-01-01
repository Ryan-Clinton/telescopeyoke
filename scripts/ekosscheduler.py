#!/usr/bin/env python3
"""A night's imaging run by Ekos's own Scheduler (docs/roadmap.md, "Ekos Scheduler"): what to observe and what counts as
a good frame are ours; slewing, focus, centring, guiding, the order and the exposures are Ekos's.

  ./ty ekosscheduler write [FOLDER]   the imaging steps of our schedule as Ekos's own files (a .esl list and a .esq
                                      sequence a target), and the steps that stay ours
  ./ty ekosscheduler stop FOLDER      that night stopped for good: no session starts it again until `clear FOLDER`
  ./ty ekosscheduler night FOLDER     that night on the real telescope, until its targets are done or dawn (--dry-run: what it
                                      would do). EQMod and the focuser's INDI service running, the camera with its keeper or
                                      held by `indicam.py night`. `write` makes the folder; or with --target: one target
  ./ty ekosscheduler sim [--part P]   a night on KStars's, INDI's and PHD2's simulators, in a network of their own:
                                      science, cloud, faults; kit: `night` itself, on a pretend EQMod;
                                      slack: that, with the real mount's slack in its gears and EQMod taking it up

How it holds together: everything is in the night's folder, so nothing is counted twice. Ekos counts the frames there;
we judge each one and raise the number its sequence asks for by those turned down. A target Ekos calls complete that is
still short of good ones is given back at once. A change of plan is the list written again, the Scheduler stopped, the list
loaded, the Scheduler started: Ekos takes up each target where its folder says it was. A restart is the same.

It never parks, closes INDI, watches the weather or touches the cooler: those stay as they are here.
`night` has a KStars of its own (cache/ekosscheduler/kstars), with the mount, the wheel and PHD2 in its profile; the one the focus
and the pictures use is left as it is. It holds the mount as every command that moves it does, and watches the limits itself
beside the mount's own. When it ends the mount stands still where it is: `./ty schedule end`, or the next step, takes it from there.
"""
import argparse
import contextlib
import json
import math
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

import config
import ekos
import ekoscapture
import records

IDLE, RUNNING, ABORTED = 0, 2, 5        # Ekos::SchedulerState (kstars/ekos/ekos.h, 3.8.6)
BUSY, COMPLETE = 3, 7                   # Ekos::SchedulerJobStatus: the target being worked on; done, as Ekos counts
MIN_ALTITUDE = 20                       # the mount's own floor here (mount.py)
NO_ANGLE = -181                         # the framing as it comes. At -1, which was none until 3.8, a newer KStars waits for the camera to be turned by hand
RETRY_S = 60                            # Ekos tries a target again this long after it gave one up (cloud, a lost star)
PASSES = 6                              # lists started in a row without one good frame more, before we stop asking
STALL_S = 600                           # a target worked on this long, and its exposure, without a frame: given again

# The Scheduler's settings where Ekos's own are not what this observatory does. In [Scheduler] of kstarsrc.
SETTINGS = {
    "SchedulerWeather": "false",        # it parks on an alert: rain and cloud only warn here (the owner, 26 December 2026)
    "PreemptiveShutdown": "false",      # parks and closes everything when the next target is hours away
    "StopEkosAfterShutdown": "false",   # closes INDI at the end of the list, with the camera cold
    "LeadTime": "1440",                 # minutes: with the next target later than this, it parks until then
    "SchedulerStartupEnabled": "false", "SchedulerShutdownEnabled": "false",    # lists of its own that unpark and park
    "RememberJobProgress": "true",      # goes by the frames in the folder: what makes going on possible
    "GreedyScheduling": "true",         # a lower target fills the time a higher one cannot use
    "ResetGuideCalibration": "false",   # PHD2 keeps its calibration
}


def settings():
    return "\n[Scheduler]\n" + "".join(f"{k}={v}\n" for k, v in SETTINGS.items())


# --- Ekos's files -----------------------------------------------------------

def plain(name):
    return re.sub(r"[^\w.+-]+", "_", name).strip("_")


def sequence_file(folder, job):
    return Path(folder) / f"{plain(job['name'])}.esq"


def schedule_list(jobs, folder, profile, now=None, horizon=True):
    """An Ekos schedule file's text, the most wanted target first. A job: {"name", "ra", "dec" (J2000 degrees), "frames"
    (ekoscapture.sequence's, "count" the good ones wanted), "start", "until" (unix seconds), "focus", "guide", "refocus", "steps"
    (Ekos's own names, in place of those; none: only the frames, and no mount is needed)}.

    A start that has passed becomes "as soon as possible": Ekos drops for good a job that is over 500 s late
    (SchedulerJob::getNextPossibleStartTime), which every list loaded again later in the night would be."""
    now = now or time.time()

    def one(job):
        start = job.get("start")
        begin = (f"<Condition value='{datetime.fromtimestamp(start):%Y-%m-%dT%H:%M:%S}'>At</Condition>"
                 if start and start > now else "<Condition>ASAP</Condition>")
        steps = job["steps"] if "steps" in job else ["Track", *(["Focus"] if job.get("focus", True) else []), "Align", *(["Guide"] if job.get("guide", True) else [])]
        return (f"<Job><JobType lead='true'/><Name>{escape(job['name'])}</Name><Group></Group>"
                f"<Coordinates><J2000RA>{job['ra'] / 15:.7f}</J2000RA><J2000DE>{job['dec']:.7f}</J2000DE></Coordinates>"
                f"<PositionAngle>{NO_ANGLE}</PositionAngle><Sequence>{escape(str(sequence_file(folder, job)))}</Sequence>"
                f"<StartupCondition>{begin}</StartupCondition>"
                f"<Constraints><Constraint value='{job.get('min_altitude', MIN_ALTITUDE):g}'>MinimumAltitude</Constraint>"
                f"{'<Constraint>EnforceArtificialHorizon</Constraint>' if horizon else ''}</Constraints>"
                "<CompletionCondition><Condition>Sequence</Condition></CompletionCondition>"
                "<Steps>" + "".join(f"<Step>{s}</Step>" for s in steps) + "</Steps></Job>")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<SchedulerList version='2.2'>"
            f"<Profile>{escape(profile)}</Profile>" + "".join(map(one, jobs)) +
            # 1: a target given up goes back in the list and is tried again after the delay (seconds).
            f"<ErrorHandlingStrategy value='1'><delay>{RETRY_S}</delay><RescheduleErrors/></ErrorHandlingStrategy>"
            "<StartupProcedure enabled='false'></StartupProcedure><ShutdownProcedure enabled='false'></ShutdownProcedure>"
            "</SchedulerList>\n")


def put(path, text):
    """Whole or not at all: Ekos reads a sequence again whenever its time changes."""
    new = path.with_name(path.name + ".new")
    new.write_text(text, encoding="utf-8")
    new.replace(path)


def key(band, exposure):
    return f"{band or ''} {float(exposure):g}"


# --- our schedule's steps as Ekos's jobs ------------------------------------

def from_step(step, find, now=None):
    """(job, None) for one of schedule.py's imaging steps, or (None, why it stays ours)."""
    from schedule import not_before
    now = now or time.time()
    command = list(step.get("command") or [])
    if len(command) < 2 or Path(command[0]).name != "shoot.py" or command[1].startswith(("-", "{")):
        return None, "not an imaging step"

    def said(flag):
        return command[command.index(flag) + 1] if flag in command else None
    bands, exposure, minutes = said("--blocks"), said("--exposure"), said("--minutes") or step.get("minutes")
    if exposure in (None, "auto"):
        return None, "its exposure is chosen at the telescope"
    if not (bands or said("--filter")):
        return None, "no filter named"
    if bands and "@" in bands:
        return None, "its blocks go between targets"
    target = find(command[1])
    exposure, good, frames = float(exposure), said("--accepted"), []
    for part in bands.split(",") if bands else [f"{said('--filter')}:{minutes}"]:
        band, _, for_minutes = part.partition(":")
        frames.append({"filter": band, "exposure": exposure, "gain": int(said("--gain") or 0) or None,
                       "count": int(good) if good and not bands else max(1, round(float(for_minutes) * 60 / exposure)),
                       "dither": int(said("--dither") or -1)})
    return {"name": step.get("id") or step["label"], "ra": target["ra"], "dec": target["dec"], "frames": frames,
            "start": not_before(step["not_before"], now) if step.get("not_before") else None,
            "until": not_before(step["until"], now) if step.get("until") else None,
            "guide": "--guide" in command, "focus": "--no-refocus" not in command}, None


def from_schedule(plan, find, now=None):
    """(jobs, [(label, why it stays ours)]) of the steps still queued."""
    jobs, ours = [], []
    for step in plan.get("steps", []):
        if step.get("status") == "queued":
            job, why = from_step(step, find, now)
            if job:
                jobs.append(job)
            else:
                ours.append((step["label"], why))
    return jobs, ours


# --- the Scheduler, over D-Bus ----------------------------------------------

def call(method, *args):
    return ekos.ask("Scheduler", method, *args)


def prop(name):
    return ekos.get("Scheduler", name)


def status():
    return prop("status")


def jobs_now():
    return json.loads(prop("jsonJobs") or "[]")


def stop(timeout=60):
    """The Scheduler and what it had going, Capture with it, stopped for good."""
    call("stop")
    ekoscapture.until(lambda: status() in (IDLE, ABORTED), timeout, "the Scheduler to stop")
    if ekoscapture.status() not in ekoscapture.STOPPED:
        ekoscapture.stop()


# What Ekos says as its Scheduler ends by itself: the list done or nothing left to run, or devices it could not connect.
OWN_END = ("No jobs left in the scheduler queue", "Shutdown complete", "Check INDI control panel")


def ended_itself():
    """Whether Ekos says the Scheduler's last run ended by itself. A stop by a person, in KStars or by any other
    program, says nothing of the kind."""
    for line in prop("logText"):            # the newest first
        if any(words in line for words in OWN_END):
            return True
        if "Scheduler started." in line:
            return False
    return False


def mark(folder):
    """The file that says this night is stopped, with why. It outlives the session, and only `clear` takes it away."""
    return Path(folder) / "stopped"



class Night:
    """A night's targets in `folder`, given to Ekos and followed. `judge(name)` gives a target's judge: called with a
    finished file (path, header, pixels), it says whether the frame is good. `sky()` is "cloud", "clear" or None (not
    known): under cloud the Scheduler is stopped, tracking and unparked, until it is not. Without `jobs` the night is
    taken up from its folder."""

    def __init__(self, folder, jobs=None, judge=None, profile="Simulators", horizon=True, sky=lambda: None, stall=STALL_S, say=print,
                 all_night=False):
        self.all_night, self.asked = all_night, 0.0     # never given up: cloud can last for hours
        self.folder, self.profile, self.horizon, self.sky, self.say = Path(folder), profile, horizon, sky, say
        self.folder.mkdir(parents=True, exist_ok=True)
        self.file = self.folder / "night.json"
        kept = json.loads(self.file.read_text(encoding="utf-8")) if self.file.exists() else {}
        self.jobs = jobs if jobs is not None else kept["jobs"]
        self.judged = kept.get("judged", {})            # {target: {file name: [filter and exposure, good]}}
        self.judge, self.judges = judge, {}
        self.held, self.passes, self.stall, self.stalls, self.moved = False, 0, stall, 0, time.monotonic()
        self.keep()

    def keep(self):
        names = [plain(j["name"]) for j in self.jobs]
        if len(set(names)) < len(names):
            raise ValueError("two targets of the same name")
        records.write(self.file, {"jobs": self.jobs, "judged": self.judged})

    def frames(self, job):
        return self.folder / plain(job["name"])

    def tally(self, job):
        """{filter and exposure: [good, turned down]}."""
        out = {key(f.get("filter"), f["exposure"]): [0, 0] for f in job["frames"]}
        for what, good in self.judged.get(job["name"], {}).values():
            if what in out:
                out[what][0 if good else 1] += 1
        return out

    def owed(self, job):
        got = self.tally(job)
        left = {(k := key(f.get("filter"), f["exposure"])): f["count"] - got[k][0] for f in job["frames"]}
        return {k: n for k, n in left.items() if n > 0}

    def due(self, now=None):
        """The targets that still want frames and whose time is not over."""
        now = now or time.time()
        return [j for j in self.jobs if self.owed(j) and not (j.get("until") and j["until"] <= now)]

    def write_sequence(self, job):
        got = self.tally(job)
        self.frames(job).mkdir(exist_ok=True)
        asked = [dict(f, count=f["count"] + got[key(f.get("filter"), f["exposure"])][1]) for f in job["frames"]]
        put(sequence_file(self.folder, job), ekoscapture.sequence(asked, self.frames(job), job.get("refocus", 0)))

    def stopped(self):
        """Why the night is stopped, or None. Asked before everything that would start or go on."""
        try:
            return mark(self.folder).read_text(encoding="utf-8").strip() or "stopped"
        except FileNotFoundError:
            return None

    def halt(self, why):
        """Stopped for good: nothing here starts Ekos again, in this session or another, until `clear`."""
        put(mark(self.folder), why + "\n")
        stop()
        self.say(f"  stopped: {why}")
        return False

    def clear(self):
        """The stop taken back, on purpose."""
        mark(self.folder).unlink(missing_ok=True)


    def submit(self):
        """The night as it now stands, given to Ekos: stopped, loaded, started. Whether there was anything to give."""
        with ekos.alone():
            return self._submit()

    def _submit(self):
        if self.stopped():
            return False
        if status() not in (IDLE, ABORTED):
            stop()
        self.look()
        due = self.due()
        if not due:
            return False
        for job in due:
            self.write_sequence(job)
        put(self.folder / "night.esl", schedule_list(due, self.folder, self.profile, horizon=self.horizon))
        if call("loadScheduler", self.folder / "night.esl") is not True:
            raise RuntimeError(f"Ekos would not load the list: {prop('logText')[:3]}")
        # A stop may come while the list is prepared. Ekos ignores one while it is idle, so it is asked about again on both
        # sides of the start: whichever comes first, the start or the stop, the night ends stopped.
        if self.stopped():
            return False
        self.moved = time.monotonic()
        call("start")
        ekoscapture.until(lambda: status() not in (IDLE, ABORTED), 30, "the Scheduler to start")
        if why := self.stopped():
            return self.halt(why)
        self.say("  given to Ekos: " + "; ".join(f"{j['name']}, {', '.join(f'{n} x {k}' for k, n in self.owed(j).items())}"
                                                 for j in due))
        return True

    def put_first(self, job):
        """A target that outranks the rest, now: what is running is broken off and goes on after it."""
        self.say(f"  {job['name']} goes first")
        self.jobs = [job] + [j for j in self.jobs if j["name"] != job["name"]]
        self.keep()
        return self.submit()

    def look(self):
        """Judges what is new. Ekos is asked for one more for each frame turned down, by its sequence's own number."""
        new = 0
        for job in self.jobs:
            known, short = self.judged.setdefault(job["name"], {}), False
            for path in ekoscapture.frames(self.frames(job)):
                if path.name in known or not (read := ekoscapture.whole(path)):
                    continue
                if job["name"] not in self.judges:
                    self.judges[job["name"]] = self.judge(job["name"])
                good = bool(self.judges[job["name"]](path, *read))
                band = read[0].get("FILTER")
                asked = ekoscapture.asked_through(path, {f.get("filter") for f in job["frames"]}) or band
                if asked != band:
                    self.say(f"  {path.name} was asked for in {asked} and taken in {band}: turned down")
                    good = False
                took = float(read[0]["EXPTIME"])
                wanted = float(named[1]) if (named := re.search(r"_([\d.]+)_secs_", path.name)) else took
                if abs(wanted - took) > 0.01 * wanted:
                    self.say(f"  {path.name} was asked for at {wanted:g} s and its header says {took:g} s: turned down")
                    good = False
                # As it was asked for: Ekos counts its files by their names, so that is where one more is wanted.
                known[path.name] = [key(asked, wanted), good]
                new, self.moved = new + 1, time.monotonic()
                self.passes = 0 if good else self.passes
                short = short or not good
            if short:
                self.write_sequence(job)
        if new:
            self.keep()
        return new

    def step(self):
        """One look and what follows from it; whether the night has more to do."""
        if why := self.stopped():
            return self.halt(why)
        self.look()
        cloud = self.sky() == "cloud"
        if cloud and not self.held:
            stop()
            self.say("  cloud: the Scheduler is stopped, the mount left tracking")
        elif self.held and not cloud:
            self.say("  no cloud now: going on")
            self.held = False
            return self.submit()
        self.held = cloud
        if cloud:
            return True
        if status() not in (IDLE, ABORTED):
            over = {j["name"] for j in self.jobs if j.get("until") and j["until"] <= time.time()}
            states = {j["name"]: j["state"] for j in jobs_now()}
            if any(states.get(name) == BUSY for name in over):
                self.say("  the target's time is over")
                return self.submit()
            # A camera lost and back leaves Ekos on the target with no frame coming (3.8.6, on the simulators).
            at_work = [j for j in self.jobs if states.get(j["name"]) == BUSY]
            if not at_work:
                self.moved = time.monotonic()           # waiting for a target's time
            elif time.monotonic() - self.moved > self.stall + max(f["exposure"] for f in at_work[0]["frames"]):
                self.stalls += 1
                self.say(f"  no frame of {at_work[0]['name']} for {self.stall:g} s: given to Ekos again")
                return self.again()

            # Ekos's count was met, ours is not: the target goes on before the lower ones. Once only without a good
            # frame since (`passes`), or a target under cloud of its own would keep the others from their turn.
            if not self.passes and any(states.get(j["name"]) == COMPLETE for j in self.due()):
                self.passes = 1
                self.say("  frames were turned down: that target goes on")
                return self.submit()
            return True
        if not self.held and self.due() and not ended_itself():
            return self.halt("the Scheduler was stopped in Ekos")
        return self.again()

    def again(self):
        """Asked once more for what is owed, but not for ever: PASSES times without one good frame ends it."""
        if self.all_night and self.passes >= PASSES and time.monotonic() - self.asked < RETRY_S:
            return True
        self.passes, self.asked = self.passes + 1, time.monotonic()
        if self.due() and self.passes > PASSES and not self.all_night:
            stop()
            self.say(f"  {PASSES} lists in a row brought no good frame: not asking again")
            return False
        return self.submit()

    def run(self, meanwhile=lambda night: None, every=0.5, timeout=None):
        """Until every target has its good frames or its time is over. {target: {filter and exposure: good}}.
        Ekos is this command's alone throughout; `stop` is another's and takes no hold, so it always gets through."""
        with ekos.alone():
            return self._run(meanwhile, every, timeout)

    def _run(self, meanwhile, every, timeout):
        end = time.monotonic() + timeout if timeout else None
        more = self.submit()
        while more:
            time.sleep(every)
            meanwhile(self)
            more = self.step()
            if end and time.monotonic() > end:
                stop()
                raise TimeoutError(f"the night was not over in {timeout} s: {prop('logText')[:5]}")
        return {j["name"]: {k: n[0] for k, n in self.tally(j).items()} for j in self.jobs}


# --- the real telescope --------------------------------------------------------

STEP_S = 600                            # how finely a target's time above the limits is looked at
CROSSED = 0.5                           # degrees past the meridian at which a target begun before it is slewed to again
WATCH_S = 2


def above(hour_angle, dec, latitude):
    """The altitude of a place, all in degrees."""
    h, d, lat = (math.radians(x) for x in (hour_angle, dec, latitude))
    return math.degrees(math.asin(math.sin(lat) * math.sin(d) + math.cos(lat) * math.cos(d) * math.cos(h)))


def dark(site, now=None):
    """(start, end) of the dark there is now, or of the next: the Sun lower than an imaging run goes on to (shoot.DAWN_SUN)."""
    import mount
    import numpy as np
    import shoot
    from astropy.coordinates import AltAz, get_sun
    from astropy.time import Time
    now = now or time.time()
    at = now + np.arange(0, 2 * 86400, 300)
    times = Time(at, format="unix")
    high = get_sun(times).transform_to(AltAz(obstime=times, location=mount.location(site))).alt.deg > shoot.DAWN_SUN
    if high.all():
        return float(at[-1]), float(at[-1])     # a summer's night
    first = int(np.argmin(high))
    return float(at[first]), float(at[first + int(np.argmax(high[first:]))]) if high[first:].any() else float(at[-1])


def within(job, site, end, now=None, skyline=True):
    """(the job with its start and end inside what the mount and the skyline allow, None), or (None, why it cannot be taken)."""
    import mount
    import shoot
    from astropy.time import Time
    begin, last = max(now or time.time(), job.get("start") or 0), min(end, job.get("until") or end)
    first = until = why = None
    at = begin
    while at < last:
        hour_angle, dec, altitude = mount.where(job, site, Time(at, format="unix"))
        bad = (f"{altitude:.0f}° up" if altitude < max(MIN_ALTITUDE, job.get("min_altitude", 0)) else
               f"{hour_angle / 15:+.1f} h from the meridian" if abs(hour_angle) / 15 > mount.max_hour_angle() - shoot.LIMIT_MARGIN else
               skyline and mount.behind(hour_angle, dec, altitude, site))
        if bad:
            why = bad
            if first is not None:
                break
        elif first is None:
            first = at
        if not bad:
            until = min(at + STEP_S, last)
        at += STEP_S
    if first is None:
        return None, str(why or "its time is over")
    return dict(job, start=first if first > begin else job.get("start"), until=until), None


class Watch:
    """The limits kept beside Ekos, which knows nothing of ours: where the mount really points, asked of its driver. Called by the
    night's loop; raises when the night has to end, and whoever holds the mount stops it."""

    def __init__(self, scope, site, floor=MIN_ALTITUDE):
        self.scope, self.site, self.floor, self.at, self.bad, self.east = scope, site, floor, 0.0, 0, {}

    def __call__(self, night):
        import ekosmount
        import mount
        from interface import Refusal
        self.scope.still_allowed()          # the motion lock
        ekosmount.keep_reading(self.scope)
        if time.monotonic() - self.at < WATCH_S:
            return
        self.at = time.monotonic()
        if self.scope.slewing():
            self.bad = 0
            return
        ra, dec = self.scope.radec()
        hour_angle = mount.wrap(mount.true_sidereal(self.site) - ra)
        height = above(hour_angle, dec, self.site["latitude"])
        out = height < self.floor - 0.5 or abs(hour_angle) / 15 > mount.max_hour_angle() and abs(dec) < 85     # home is at the pole
        self.bad = self.bad + 1 if out else 0
        if self.bad > 1:                    # twice, so one garbled answer ends nothing
            raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT" if height < self.floor - 0.5 else "TARGET_BEYOND_HOUR_ANGLE_LIMIT",
                          f"The mount is at {height:.0f}° up, {hour_angle / 15:+.1f} h: past its limits. Stopped.")
        self.meridian(night, hour_angle)

    def meridian(self, night, hour_angle):
        """A target begun before the meridian is slewed to again past it, which puts the tube on its other side: Ekos's own
        way of doing that is left off, and would know nothing of the limits."""
        if status() != RUNNING:
            return
        busy = next((j["name"] for j in jobs_now() if j["state"] == BUSY), None)
        if not busy or ekoscapture.status() != ekoscapture.CAPTURING:
            return
        if hour_angle < 0:
            self.east[busy] = True
        elif hour_angle > CROSSED and self.east.pop(busy, None):
            night.say(f"  {busy} has crossed the meridian: given again, for the tube's other side")
            night.submit()


def equip(home, camera, focuser, wheel, bands, phd2_at, dither):
    """The night's own KStars given what ekosmount.py's has not: the focuser, the wheel, PHD2 with Auto star, our focus settings
    and filters, and the Scheduler's settings (KStars closed)."""
    import ekosmount
    import ekospolar
    import filters
    import phd2
    inside = home / ".var/app" / ekospolar.APP
    host, _, port = phd2_at.rpartition(":")
    with contextlib.closing(sqlite3.connect(inside / "data/kstars/userdb.sqlite")) as db, db:
        (profile,) = db.execute("select id from profile where name=?", (ekosmount.PROFILE,)).fetchone()
        db.execute("update profile set guidertype=1, guiderhost=?, guiderport=? where id=?", (host or "127.0.0.1", int(port), profile))
        for device, role in ((focuser, "Focuser"), (wheel, "Filter")):
            if device != camera:            # INDI's pretend camera has a wheel in it
                db.execute("insert into driver (label, role, profile) values (?, ?, ?)", (device, role, profile))
        db.execute("update opticaltrains set focuser=?, filterwheel=?, guider=? where profile=?", (focuser, wheel, camera, profile))
        (train,) = db.execute("select id from opticaltrains where profile=?", (profile,)).fetchone()
        kept = db.execute("select settings from opticaltrainsettings where opticaltrain=(select id from opticaltrains where profile="
                          "(select id from profile where name=?))", (ekos.PROFILE,)).fetchone()
        focus = dict((json.loads(kept[0]) if kept else {}).get("1", {}), **ekos.SETTINGS, focusFilter=bands[0])
        db.execute("insert into opticaltrainsettings (opticaltrain, settings) values (?, ?)", (train, json.dumps({"1": focus}).encode()))
        if wheel != camera:
            db.execute("delete from filter where Vendor=?", (wheel,))
            for band in bands:
                steps, why = filters.offset_of(band)
                counts = 0 if why else round(steps * config.hardware()["focuser"].get("indi_scale", 1))
                db.execute("insert into filter (Vendor, Model, Type, Color, Offset, UseAutoFocus) values (?, '', '', ?, ?, ?)",
                           (wheel, band, counts, int(bool(why))))       # none measured: Ekos focuses in that filter itself
    with open(inside / "config/kstarsrc", "a", encoding="utf-8") as kept:
        kept.write(settings() + f"\n[Guide]\nGuideAutoStar=true\nDitherEnabled=true\nDitherPixels={dither:g}\n"
                   f"DitherThreshold={phd2.SETTLE['pixels']:g}\nDitherTimeout={phd2.SETTLE['timeout']}\n"
                   "\n[Mount]\nExecuteMeridianFlip=false\n")


def limits_in_the_driver(scope):
    """Refused unless the mount's driver holds the limits itself: Ekos's slews pass by mount.py's checks."""
    import indimount
    import mount
    from interface import Refusal
    client, device = scope.s.c, indimount.DEVICE
    client.pump(1)
    hours, sun = (client.get(device, "TELESCOPE_LIMITS", x) for x in ("HOUR_ANGLE", "SUN_DISTANCE"))
    floor = client.get(device, "HORIZONLIMITSLIMITGOTO", "HORIZONLIMITSLIMITGOTOENABLE")
    if hours is None or not 0 < float(hours) <= mount.max_hour_angle() + 0.01 or float(sun) < mount.SUN_DISTANCE - 0.01 or floor != "On":
        raise Refusal("HANDSET_NOT_SUPPORTED", "The mount's driver does not hold our limits itself, and Ekos sends its own slews: "
                      "C11 of docs/development/ekos-sky-test.md first, then that build in [mount] eqmod_driver.")


def sky_now(site, night):
    """The security camera's word on the part of the sky being worked on, "cloud" or "clear"; None where it has none."""
    import skycam
    said = skycam.newest()
    if not said:
        return None
    word = said["state"]
    if said["method"] == "map" and (jobs := night.due()):
        names = {j["name"] for j in jobs_now() if j["state"] == BUSY}
        job = next((j for j in jobs if j["name"] in names), jobs[0])
        word = skycam.over(job["ra"], job["dec"], site)
    return word if word in ("cloud", "clear") else None


def run_on(session, scope, site, folder, judge, say, sky=lambda night: None, watch=None, meanwhile=lambda night: None, **more):
    """The night in `folder` by the Scheduler of an open KStars. The mount stands still afterwards, however it ends."""
    import ekosmount
    watch = watch or Watch(scope, site)
    night = Night(folder, None, judge, profile=ekosmount.PROFILE, say=say, all_night=True, **more)
    night.sky = lambda: sky(night)

    def both(night):
        watch(night)
        if session.kstars.poll() is not None:
            raise RuntimeError("KStars was closed")
        meanwhile(night)
    try:
        with scope.stopped_if_it_fails():
            try:
                return night.run(both, every=1)
            except BaseException:
                with contextlib.suppress(Exception):
                    call("stop")            # first: a Scheduler left going would slew again after the stop below
                raise
    finally:
        with contextlib.suppress(Exception):
            if status() not in (IDLE, ABORTED):
                stop()
        scope.tracking(False)
        say("the mount stands still where it is")


def one_target(args, find):
    """A job from the command line."""
    found = find(args.target)
    return {"name": plain(args.target), "ra": found["ra"], "dec": found["dec"], "guide": args.guide, "start": None, "until": None,
            "focus": not args.no_refocus,
            "frames": [{"filter": band, "count": int(count), "exposure": args.exposure, "gain": args.gain, "dither": args.dither}
                       for band, _, count in (part.partition(":") for part in args.frames.split(","))]}


def night_on_kit(args, say=print):
    """`night`: the real mount, camera, wheel, focuser and PHD2."""
    import ekosmount
    import filters
    import indi
    import indicam
    import mount
    import myfp2
    import phd2
    import shoot
    from interface import Refusal
    if config.DEMO:
        raise Refusal("DEMO_UNSUPPORTED", "Ekos drives the real mount and camera: `sim --part kit` is its pretend run.")
    site, camera = config.load()["site"], config.hardware()["camera"]
    folder, kept = args.folder.resolve(), args.folder / "night.json"
    if args.target:
        if kept.exists():
            raise Refusal("INVALID_REQUEST", f"{folder} has a night already: without --target it goes on with that.")
        jobs = [one_target(args, mount.find_target)]
    else:
        jobs = json.loads(kept.read_text(encoding="utf-8"))["jobs"]
    if mark(folder).exists():
        raise Refusal("INVALID_REQUEST", f"That night was stopped: ./ty ekosscheduler clear {folder}")
    (begin, end), taken = dark(site), []
    say(f"dark from {datetime.fromtimestamp(begin):%H:%M} to {datetime.fromtimestamp(end):%H:%M}")
    bands = [b.strip() for b in config.hardware()["filterwheel"]["filters"].split(",")]
    for job in jobs:
        fits, why = within(job, site, end, begin)
        if unknown := {f["filter"] for f in job["frames"]} - set(bands):
            fits, why = None, f"no filter {', '.join(map(str, unknown))} in the wheel"
        if not fits:
            say(f"  left out: {job['name']} ({why})")
            continue
        for frame in fits["frames"]:
            frame.update(gain=frame.get("gain") or (config.hardware().get("imaging") or {}).get("gain", 1500),
                         offset=camera.get("offset"), speed=camera.get("readout_speed"))
        taken.append(fits)
        say(f"  {fits['name']}: " + ", ".join(f"{f['count']} x {f['exposure']:g} s {f['filter']}" for f in fits["frames"])
            + f", {datetime.fromtimestamp(fits.get('start') or time.time()):%H:%M} to {datetime.fromtimestamp(fits['until']):%H:%M}"
            + (", guided" if fits.get("guide", True) else ""))
    if not taken:
        raise Refusal("INVALID_REQUEST", "No target can be taken tonight: nothing was started.")
    if begin - time.time() > 1800 and not args.dry_run:
        raise Refusal("INVALID_REQUEST", "It is not dark for more than half an hour yet: nothing was started.")
    if mount.motion_locked():
        raise Refusal("MOTION_LOCKED", f"Motion is locked: {mount.motion_locked()}")
    if mount.eqmod_serving() != ekosmount.MOUNT_PORT:
        raise Refusal("MOUNT_NOT_CONNECTED", "EQMod is not up: ./ty bg indimount --kind service -- ./ty indimount serve")
    if ekos.indi_count() is None:
        raise Refusal("MOUNT_NOT_CONNECTED", "The focuser's INDI service is not up: ./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")
    scope = mount.Mount()
    limits_in_the_driver(scope)
    if args.dry_run:
        say("DRY RUN: the mount's driver holds our limits; nothing was started or moved.")
        return 0
    scope.may_move()                        # holds the mount for this command, or refuses
    mount.stop_on_termination()
    folder.mkdir(parents=True, exist_ok=True)
    before = json.loads(kept.read_text(encoding="utf-8")) if kept.exists() else {}
    records.write(kept, {"jobs": taken, "judged": before.get("judged", {})})
    home, fifo, wheel, got = config.DATA / "cache/ekosscheduler/kstars", myfp2.here() / "indi.fifo", "SX Wheel", []
    # Its devices, focus settings and trains are the rig's as they are now, never an older night's.
    (home / ".var/app" / ekos.APP / "data/kstars/userdb.sqlite").unlink(missing_ok=True)
    guided = any(j.get("guide", True) for j in taken)
    judges = {}

    def judge(name):
        word = judges.setdefault(name, ekoscapture.Judge())

        def one(path, header, pixels):
            good = word(path, header, pixels)
            say(f"  {name}: {path.name} {'good' if good else 'turned down, ' + word.said[-1][3]}")
            return good
        return one

    def work(say=say):
        guider = phd2.Supervisor(say=say) if guided else None
        with open(fifo, "w") as pipe:
            pipe.write(f"start {args.wheel_driver}\n")
        session = None
        try:
            client = indi.Indi(port=indicam.PORT)
            client.wait_for(wheel, "CONNECTION", 20)
            client.connect(wheel)
            places = client.wait_for(wheel, "FILTER_NAME", 20)["items"]
            client.set(wheel, "FILTER_NAME", **{f"FILTER_SLOT_NAME_{n}": bands[n - 1] if n <= len(bands) else str(n)
                                                for n in range(1, len(places) + 1)})
            client.close()
            if guider:
                guider.creep_off()
                guider._connect()           # this rig's own profile, camera and mount, or it refuses
            scale = (guider.scale if guider else None) or 9.55
            session = ekosmount.Session(site, home, fifo, False, say, centring=True, also=lambda home: equip(
                home, indicam.listed(), ekos.FOCUSER, wheel, bands, phd2.address(), shoot.GUIDED_DITHER / scale))
            session.live.tell("align_set_all_settings", alignAccuracyThreshold=ekosmount.CENTRED, alignBinning="2x2", alignGain=1500,
                              alignExposure=2, alignUseCurrentFilter=False, alignFilter=bands[0])
            time.sleep(1)
            got.append(run_on(session, scope, site, folder, judge, say, sky=lambda night: sky_now(site, night)))
        finally:
            try:
                if session:
                    session.close()
            finally:
                with contextlib.suppress(Exception):
                    filters.set_unknown("Ekos's Scheduler had the wheel and the focuser")
                with open(fifo, "w") as pipe:
                    pipe.write(f"stop {args.wheel_driver}\n")
                if guider:
                    guider.stop()
        return {}
    result = ekos.with_camera(say, work, "Imaging with Ekos's Scheduler", at_night=True)
    if result.get("why"):
        say(result["why"])
    if result["camera_back"] is False:
        say("THE CAMERA DID NOT GO BACK TO ITS KEEPER: see ./ty doctor")
    for name, good in (got[0] if got else {}).items():
        say(f"{name}: " + ", ".join(f"{n} good {what} s" for what, n in good.items()))
    return 0 if got and result.get("night_back") is not False else 1


# --- the simulators ----------------------------------------------------------

PARTS = ("science", "cloud", "faults", "reconnect", "kit", "slack")
INSTANCE = 5                            # PHD2's, one a part; the Capture trials (ekoscapture.py) have 2 and 3
SLACK = 0.35                            # degrees in the real mount's RA gears (31 December 2026)
CROSSING = 110                          # frames of `kit`'s first target: about eight minutes of them, so that it is still on it past the meridian
L, R = ekoscapture.WHEEL_L, ekoscapture.WHEEL_R


def sim_home(part):
    return config.DATA / "cache" / f"ekosscheduler-sim-{part}"


class Pretend:
    """KStars on its simulators with PHD2's beside it; KStars can be lost and started again."""

    def __init__(self, part, say):
        import phd2
        self.home, self.say, self.made = sim_home(part), say, None
        self.guider, _ = phd2._hidden_phd2(INSTANCE + PARTS.index(part), phd2.SIM_PROFILE, f"phd2-scheduler-{part}")
        try:
            self.open()
        except BaseException:
            self.close()
            raise

    def open(self):
        import ekospolar
        own = None
        if os.environ.get("KSTARS_APP"):        # a KStars that kstarsdev.py built, to try a change meant for KStars
            import ekosmount
            own = ekosmount.kstars(self.home, sim=True)
            own.insert(own.index("build") + 1, "--env=GSCDAT=/app/share/GSC")       # the pretend camera's stars
        self.made = ekospolar.Simulated(self.say, home=self.home, command=own)
        self.mount, self.sky = ekospolar.MOUNT, self.made.indi
        # Stars as bright and as wide as our own star finder is used to (ekoscapture.night).
        self.sky.set(ekoscapture.CAMERA, "SIM_FOCUSING", SIM_SEEING=18)
        self.sky.set(ekoscapture.CAMERA, "SIMULATOR_SETTINGS", SIM_SATURATION=6)
        self.clear = self.sky.get(ekoscapture.CAMERA, "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG")
        ekos.ask("Guide", "setGuiderType", 1)

    def cloud(self, over):
        self.say(f"            the pretend cloud is {'over' if over else 'gone'}")
        self.sky.set(ekoscapture.CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=4 if over else self.clear)

    def is_on_at(self, device, name, element):
        self.sky.pump(0.3)
        return self.sky.get(device, name, element) == "On"

    def is_on(self, name, element):
        return self.is_on_at(self.mount, name, element)

    def connected(self):
        return self.is_on_at(ekoscapture.CAMERA, "CONNECTION", "CONNECT")

    def parked(self):
        return self.is_on("TELESCOPE_PARK", "PARK")

    def tracking(self):
        return self.is_on("TELESCOPE_TRACK_STATE", "TRACK_ON")

    def lose(self):
        """KStars and every driver under it, gone at once. Killing Flatpak's own process leaves KStars itself running."""
        def under(pid):
            for child in subprocess.run(["ps", "-o", "pid=", "--ppid", str(pid)], capture_output=True, text=True).stdout.split():
                yield from under(child)
                yield int(child)
        gone = list(under(self.made.kstars.pid))
        for pid in [*gone, self.made.kstars.pid]:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass                    # went with the one before it
        self.made.kstars.wait(15)
        ekoscapture.until(lambda: not any(Path(f"/proc/{pid}").exists() for pid in gone), 15, "KStars to be gone")
        self.made.live.server.shutdown()
        self.made.live.server.server_close()

    def close(self):
        import phd2
        if self.made:
            self.made.close()
        phd2._end(self.guider)

    def said(self):
        return (self.home / "kstars.log").read_text(errors="replace")


class Lost(Exception):
    """The pretend night broken off on purpose."""


def _science(rig, night_of, target, order, check):
    """Two targets, one in two filters; a nova that outranks them, part way through the first; frames spoiled by cloud."""
    first, second, nova = target("first", 15, 50, {L: 7, R: 4}), target("second", 30, 40, {L: 4}), target("nova", 25, 60, {L: 3})
    did = {}

    def meanwhile(night):
        good = night.tally(first)[key(L, 4)][0]
        if "nova" not in did and good >= 3:
            did["nova"] = good
            night.put_first(nova)
        elif "over" not in did and "nova" in did and good > did["nova"]:
            did["over"] = True
            rig.cloud(True)
        elif "gone" not in did and "over" in did and sum(not good for _, good in order) >= 3:
            did["gone"] = True
            rig.cloud(False)

    night = night_of([first, second])
    got = night.run(meanwhile, timeout=2400)
    check("Ekos never left waiting", not night.stalls, f"{night.stalls} times")
    names, down = [name for name, _ in order], sum(not good for _, good in order)
    check("every target has its good frames", all(got[n].get(k, 0) >= want for n, k, want in (
        ("nova", key(L, 4), 3), ("first", key(L, 4), 7), ("first", key(R, 4), 4), ("second", key(L, 4), 4))), got)
    check("none taken that was not asked for", sum(sum(n.values()) for n in got.values()) == 18, got)
    at = names.index("nova") if "nova" in names else 0
    check("the nova broke into the first target, which went on after it, before the second",
          0 < at and set(names[:at]) == {"first"} and names[at:].index("first") < names[at:].index("second"), names)
    check("frames under cloud turned down and taken again", down >= 3, f"{down} turned down")
    said = rig.said()
    for what, words in (("solved and centred by Ekos", "alignment is complete"), ("focused by Ekos", "focusing train"),
                        ("PHD2 guiding for Ekos", "guiding is in progress"), ("dithered through PHD2", "Dithering succeeded")):
        check(what, words in said, f"{said.count(words)} times")
    guided, lost = guide_frames(config.DATA / "cache/phd2-scheduler-science/PHD2")
    check("PHD2 kept its star", guided and lost <= guided // 20, f"lost in {lost} of {guided} guide frames")
    check("at the end: not parked, Ekos still up", not rig.parked() and status() == IDLE)


def guide_frames(folder):
    """How many frames PHD2's newest guide log there has, and in how many the star was lost. Ekos says guiding is in progress as it
    begins, and takes pictures on after the star has gone."""
    rows = [line for line in max(folder.glob("PHD2_GuideLog*")).read_text(errors="replace").splitlines() if line[:1].isdigit()]
    return len(rows), sum('"DROP"' in row for row in rows)


def _cloud(rig, night_of, target, order, check):
    """A target for later is waited for without parking (Ekos starts nothing else in the 10 minutes before a timed one);
    then the sky's word stops the Scheduler and starts it again."""
    first, later = target("first", 15, 50, {L: 6}, guide=False), target("later", 30, 40, {L: 2}, guide=False)
    later["start"] = time.time() + 330              # over the 5 minutes after which Ekos, as it comes, parks to wait
    did, waited = {}, []

    def meanwhile(night):
        if "over" not in did and night.tally(first)[key(L, 4)][0] >= 2:
            did["over"] = time.monotonic()
            rig.cloud(True)
        elif "over" in did and "gone" not in did and time.monotonic() - did["over"] > 45:
            did["then"] = (status() == IDLE, ekoscapture.status() in ekoscapture.STOPPED, not rig.parked(), rig.tracking())
            rig.cloud(False)
            did["gone"] = True
        if time.time() < later["start"]:
            waited.append(rig.parked())

    night = night_of([first, later], sky=lambda: "cloud" if "over" in did and "gone" not in did else "clear")
    got = night.run(meanwhile, timeout=1800)
    check("under cloud: Scheduler and Capture stopped, not parked, tracking", did.get("then") == (True,) * 4, did.get("then"))
    check("both targets have their frames", got == {"first": {key(L, 4): 6}, "later": {key(L, 4): 2}}, got)
    check("the later target waited for without parking", waited and not any(waited), f"{len(waited)} looks, {sum(waited)} parked")
    late = min(p.stat().st_mtime for p in ekoscapture.frames(night.frames(later))) - later["start"]
    check("the later target begun at its time, not before", 0 <= late < 300, f"first frame {late:.0f} s after it")


def _faults(rig, night_of, target, order, check):
    """The camera gone, and nobody connecting it again; KStars killed and the night taken up from its folder; the Scheduler
    stopped as a person would in KStars, while our loop goes on; then parked."""
    first, second = target("first", 15, 50, {L: 8}, guide=False), target("second", 30, 40, {L: 3}, guide=False)
    did = {}

    def good(night, job):
        return night.tally(job)[key(L, 4)][0]

    def meanwhile(night):
        if "camera" not in did and good(night, first) >= 2:
            did["camera"] = time.monotonic()
            rig.say("            the camera is disconnected")
            rig.sky.set(ekoscapture.CAMERA, "CONNECTION", DISCONNECT="On")
        elif "camera" in did and "alone" not in did and time.monotonic() - did["camera"] > 120:
            did["alone"] = rig.connected()      # two minutes for Ekos to do it unasked
            rig.say(f"            two minutes on, the camera is {'connected' if did['alone'] else 'still disconnected'}")
        elif "alone" in did and good(night, first) >= 4:
            did["killed"] = good(night, first)
            rig.say("            KStars is killed")
            rig.lose()
            raise Lost

    try:
        night_of([first, second]).run(meanwhile, timeout=1200)
    except Lost:
        pass
    check("the camera lost, and connected by nobody else: Ekos connected it when given the list again, and the target went on",
          "killed" in did, f"by itself in two minutes: {did.get('alone')}")
    if "killed" not in did:
        return
    rig.open()
    night = night_of(None)              # as a new session would: only the folder
    check("the night is known from its folder", good(night, first) >= did["killed"], good(night, first))

    def stop_in_kstars(night):
        if "stopped" not in did and good(night, second) >= 1:
            did["stopped"] = True
            rig.say("            the Scheduler is stopped in KStars; our loop is left to go on")
            call("stop")

    night.run(stop_in_kstars, timeout=1200)
    check("no good frame lost or taken twice over the restart", good(night, first) == 8, good(night, first))
    had = len(ekoscapture.frames(night.frames(second)))
    check("stopped in KStars: our loop ended and did not start it again", did.get("stopped") and status() == IDLE and night.owed(second),
          f"{had} of 3 frames, {night.stopped()}")
    again = night_of(None)              # another session, that asks for the night to go on
    again.run(timeout=60)
    again.put_first(second)
    time.sleep(15)
    check("a new session and a change of plan leave it stopped",
          status() == IDLE and len(ekoscapture.frames(night.frames(second))) == had, again.stopped())
    again.clear()
    again.run(timeout=600)
    check("the stop taken back: it went on to its count", good(again, second) == 3, good(again, second))
    ekos.ask("Mount", "park")
    rig.sky.wait(rig.parked, 180, "the park")
    check("then parked, on our word", rig.parked())


def _reconnect(rig, night_of, target, order, check):
    """What KStars does by itself about a lost device, our own watch for a stall left out: the camera gone, then the focuser, then
    the camera again with the Scheduler stopped. The installed KStars (3.8.6) fails the first; with KSTARS_APP, the one built there."""
    camera, focuser = ekoscapture.CAMERA, "Focuser Simulator"
    first, second = target("first", 15, 50, {L: 7}, guide=False), target("second", 30, 40, {L: 4}, guide=False)
    gone, back = {}, {}

    def cut(device):
        gone[device] = time.monotonic()
        rig.say(f"            {device} is disconnected")
        rig.sky.set(device, "CONNECTION", DISCONNECT="On")

    def meanwhile(night):
        good = night.tally(first)[key(L, 4)][0]
        if camera not in gone and good >= 2:
            cut(camera)
        elif camera in back and focuser not in gone and good >= 4:
            cut(focuser)
        for device in gone.keys() - back.keys():
            if time.monotonic() - gone[device] > 2 and rig.is_on_at(device, "CONNECTION", "CONNECT"):
                back[device] = time.monotonic() - gone[device]
                rig.say(f"            {device} is connected again, {back[device]:.0f} s after")
        if any(device not in back and time.monotonic() - at > 120 for device, at in gone.items()):
            raise Lost
        if night.tally(second)[key(L, 4)][0] >= 1:
            raise Lost                      # on to the last trial, by hand

    night = night_of([first, second], stall=3600)
    try:
        night.run(meanwhile, timeout=900)
    except Lost:
        pass
    for device in (camera, focuser):
        check(f"{device} connected again by KStars itself", device in back,
              f"{back[device]:.0f} s" if device in back else "not in 120 s" if device in gone else "not come to")
    if len(back) < 2:
        return
    got = len(ekoscapture.frames(night.frames(first)))
    check("the first target went on to its count, none lost or repeated", got == 7 and not night.stalls, f"{got} of 7 frames")
    check("the camera stayed connected while the focuser was away", rig.connected())
    cut(camera)
    call("stop")
    time.sleep(45)
    check("stopped at that moment: nothing is connected or started", status() == IDLE and not rig.connected())


def kit(part, say=print):
    """`night`'s own way of working, on a pretend EQMod (ekosmount.py's), INDI's pretend camera and focuser, and PHD2 on both: its
    KStars and profile, the limits watched, the meridian, PHD2 and the mount left standing. [what went wrong]. Not here: the
    camera's handing over (ekosmount's --held), the real wheel, and the driver's own limits (the pretend one has none)."""
    import ekosmount
    import ekospolar
    import ekosshoot
    import mount
    import phd2
    from interface import Refusal
    wrong, began = [], time.monotonic()

    def check(what, ok, detail=""):
        if not ok:
            wrong.append(what)
        say(f"{(time.monotonic() - began) / 60:5.1f} min  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail != '' else ''}")
    home, focuser, camera = sim_home(part), "Focuser Simulator", ekoscapture.CAMERA
    site = ekospolar.sky_at(config.example()["site"], 30)
    sidereal = mount.true_sidereal(site)
    mount.stop_on_termination()
    pretend = ekosmount.Pretend(home, site, say, slack=SLACK if part == "slack" else 0)
    guider = session = None
    try:
        pretend.set(0.1, -0.1, 0.02, -0.02)
        with open(pretend.fifo, "w") as pipe:
            pipe.write("start indi_simulator_focus\n")
        scope = pretend.scope
        port = phd2.PORT + INSTANCE + PARTS.index(part) - 1
        # As this rig's PHD2, EQMod and its camera by one server: here the camera's, which EQMod is joined to.
        guider = (INSTANCE + PARTS.index(part), dict(ekosshoot.guide_profile(), **{
            "/profile/1/indi/INDIport": (3, ekosmount.PORT), "/profile/1/scope/LastMenuChoice": (1, f"INDI Mount [{ekosmount.EQMOD}]"),
            "/profile/1/indi/INDImount": (1, ekosmount.EQMOD)}), f"phd2-scheduler-{part}")
        # Calibrated afresh: PHD2 keeps its calibration, and a wrong one from an earlier run drove the next off its star.
        shutil.rmtree(config.DATA / f"cache/phd2-scheduler-{part}", ignore_errors=True)
        guider, _ = phd2._hidden_phd2(*guider)
        # Six minutes of the sky's turning before the meridian (PHD2 takes up to five to calibrate), and one well past it.
        jobs = [{"name": name, "ra": (sidereal - west) % 360, "dec": dec, "guide": True,
                 "frames": [{"filter": L, "exposure": 1, "count": n, "dither": 3}]}         # as long as PHD2's: they share a camera here
                for name, west, dec, n in (("crossing", -1.5, 50, CROSSING), ("second", 25, 45, 4))]
        end = time.time() + 3 * 3600
        low = dict(jobs[0], name="low", ra=(sidereal + 150) % 360, dec=5)
        fits = [within(j, site, end, skyline=False) for j in (*jobs, low)]
        check("targets inside the limits are taken, one below them is not", all(f[0] for f in fits[:2]) and not fits[2][0], fits[2][1])
        folder = home / "night"
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        records.write(folder / "night.json", {"jobs": [f[0] for f in fits[:2]], "judged": {}})
        order, sides = [], []

        def judging(name):
            word = ekoscapture.Judge()

            def judge(path, header, pixels):
                good = word(path, header, pixels)
                order.append((name, good))
                pretend.indi.pump(0.5)          # the frame's own header has none: the camera's server is not the mount's
                side = "west" if pretend.indi.get(ekosmount.EQMOD, "TELESCOPE_PIER_SIDE", "PIER_WEST") == "On" else "east"
                sides.append((name, side))
                say(f"            {name}: {path.name} {'good' if good else 'turned down, ' + word.said[-1][3]}, tube {side}")
                return good
            return judge
        session = ekosmount.Session(site, home, pretend.fifo, True, say, centring=True, also=lambda home: equip(
            home, camera, focuser, camera, [L], f"127.0.0.1:{port}", 2))
        # Wide: a star of under a pixel on the guide chip is a hot pixel to PHD2.
        pretend.stars(18, swings=True)
        session.live.tell("align_set_all_settings", alignAccuracyThreshold=ekosmount.CENTRED, alignExposure=2)
        session.live.tell("focus_set_all_settings", focusExposure=1, focusGain=100, focusTicks=1500, focusMaxTravel=60000,
                          focusMaxSingleStep=20000, focusBacklash=0)
        time.sleep(1)
        got = run_on(session, scope, site, folder, judging, say, horizon=False, stall=300)
        check("every target has its good frames", got == {"crossing": {key(L, 1): CROSSING}, "second": {key(L, 1): 4}}, got)
        check("the crossing target was taken on both sides of the meridian", len({side for name, side in sides if name == "crossing"}) == 2,
              dict.fromkeys(sides))
        said = (home / "kstars.log").read_text(errors="replace")
        for what, words in (("solved and centred by Ekos", "alignment is complete"), ("focused by Ekos", "focusing train"),
                            ("PHD2 guiding for Ekos", "guiding is in progress"), ("dithered through PHD2", "Dithering succeeded")):
            check(what, words in said, f"{said.count(words)} times")
        guided, lost = guide_frames(config.DATA / f"cache/phd2-scheduler-{part}/PHD2")
        check("PHD2 kept its star", guided and lost <= guided // 10, f"lost in {lost} of {guided} guide frames")

        def still():
            pretend.indi.pump(1)
            return not scope.slewing() and pretend.indi.get(ekosmount.EQMOD, "TELESCOPE_TRACK_STATE", "TRACK_ON") != "On"
        check("at the end: the Scheduler idle, the mount standing still", status() in (IDLE, ABORTED) and still())
        # The same night wanting more, its floor put above the target: the watch has to end it.
        kept = json.loads((folder / "night.json").read_text())
        kept["jobs"] = [dict(kept["jobs"][1], name="third", until=None)]
        records.write(folder / "night.json", kept)
        try:
            run_on(session, scope, site, folder, judging, say, horizon=False, watch=Watch(scope, site, floor=89))
            ended = "it went on"
        except Refusal as why:
            ended = why.message
        time.sleep(20)
        check("past a limit: the night ended, the mount stopped, Ekos not starting again",
              "past its limits" in ended and status() in (IDLE, ABORTED) and still(), ended)
        asked = time.monotonic()
        session.close()
        session = None
        check("Ekos closed well inside the minute the night's end gives a step", time.monotonic() - asked < 30, f"{time.monotonic() - asked:.0f} s")
    finally:
        try:
            if session:
                session.close()
        finally:
            pretend.close()
            if guider:
                phd2._end(guider)
    return wrong


def sim(part, say=print):
    """One part of a pretend night: [what went wrong]."""
    import mount
    if part in ("kit", "slack"):
        return kit(part, say)
    wrong, order, began = [], [], time.monotonic()      # order: (target, good) of each frame as it came

    def check(what, ok, detail=""):
        if not ok:
            wrong.append(what)
        say(f"{(time.monotonic() - began) / 60:5.1f} min  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail != '' else ''}")

    sidereal = mount.true_sidereal(config.example()["site"])

    def target(name, west, dec, frames, guide=True):
        """`west` of the meridian, degrees."""
        return {"name": name, "ra": (sidereal - west) % 360, "dec": dec, "guide": guide,
                "frames": [{"filter": band, "exposure": 4, "count": n, "dither": 3 if guide else -1} for band, n in frames.items()]}

    def judging(name):
        word = ekoscapture.Judge()

        def judge(path, header, pixels):
            good = word(path, header, pixels)
            order.append((name, good))
            say(f"            {name}: {path.name} {'good' if good else 'turned down, ' + word.said[-1][3]}")
            return good
        return judge

    folder = sim_home(part) / "night"
    shutil.rmtree(folder, ignore_errors=True)
    rig = Pretend(part, say)
    try:
        {"science": _science, "cloud": _cloud, "faults": _faults, "reconnect": _reconnect}[part](
            rig, lambda jobs, **more: Night(folder, jobs, judging, horizon=False, say=say, **{"stall": 150, **more}), target, order, check)
    finally:
        rig.close()
    return wrong


def write(folder, say=print):
    """Our schedule's imaging steps as Ekos's files in `folder`; nothing is given to Ekos."""
    import mount
    import schedule
    jobs, ours = from_schedule(schedule.load(), mount.find_target)
    night = Night(folder, jobs, profile=ekos.PROFILE)
    for job in night.jobs:
        night.write_sequence(job)
        say(f"  Ekos: {job['name']}, " + ", ".join(f"{f['count']} x {f['exposure']:g} s {f['filter']}" for f in job["frames"]))
    put(night.folder / "night.esl", schedule_list(night.jobs, folder, ekos.PROFILE))
    for label, why in ours:
        say(f"  ours: {label} ({why})")
    say(f"{night.folder / 'night.esl'}: {len(jobs)} targets")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["write", "night", "stop", "clear", "sim"])
    parser.add_argument("folder", nargs="?", type=Path, help="write: where (default cache/ekosscheduler/DATE-TIME); night, stop, clear: the night's")
    parser.add_argument("--dry-run", action="store_true", help="night: what it would take and when, and whether it could start; nothing moves")
    parser.add_argument("--target", help="night: this one in a new folder, in place of `write`'s list; with --frames and --exposure")
    parser.add_argument("--frames", default="L:10", help="night --target: good frames by filter, L:10,Ha:5 (default L:10)")
    parser.add_argument("--exposure", type=float, default=60, help="night --target: seconds (default 60)")
    parser.add_argument("--gain", type=int, help="night --target: the camera's (default as shoot.py)")
    parser.add_argument("--guide", action="store_true", help="night --target: guided by PHD2")
    parser.add_argument("--dither", type=int, default=-1, help="night --target: frames between dithers")
    parser.add_argument("--no-refocus", action="store_true", help="night --target: the focus left as it is")
    parser.add_argument("--wheel-driver", default="indi_sx_wheel", help="night: the filter wheel's INDI driver")
    parser.add_argument("--part", choices=PARTS, default="science", help="sim: which part; they can run side by side")
    args = parser.parse_args()
    if args.command == "write":
        write((args.folder or config.DATA / "cache/ekosscheduler" / f"{datetime.now():%Y%m%d-%H%M%S}").resolve())
        return
    if args.command == "night":
        from interface import Refusal
        if not args.folder or not args.target and not (args.folder / "night.json").exists():
            parser.error("which night? The folder `write` made, or a new one with --target")
        try:
            sys.exit(night_on_kit(args, lambda line: print(line, flush=True)))
        except Refusal as why:
            sys.exit(f"{why.code_name}: {why.message}")
    if args.command in ("stop", "clear"):
        if not args.folder or not (args.folder / "night.json").exists():
            parser.error("which night? Its folder, the one with night.json")
        if args.command == "clear":
            mark(args.folder).unlink(missing_ok=True)
            print("the stop is taken back; nothing is started by this")
            return
        put(mark(args.folder), "asked for by command\n")
        try:
            stop()                      # at once, and also when no session is following the night
        except ekos.Absent:
            pass                        # no KStars open: nothing of Ekos's is going
        except (RuntimeError, subprocess.TimeoutExpired) as why:
            sys.exit(f"the night is marked stopped, but Ekos did not answer: {why}")
        print("stopped; it stays so until: ./ty ekosscheduler clear FOLDER")
        return
    if os.environ.get("TY_POLAR_SEALED") != "1":
        import ekospolar
        home = sim_home(args.part)
        ekoscapture.prepare_night(config.example()["site"], home, INSTANCE + PARTS.index(args.part))
        with open(home / f".var/app/{ekospolar.APP}/config/kstarsrc", "a", encoding="utf-8") as kept:
            kept.write(settings())
        if args.part in ("kit", "slack"):
            import kstarsdev
            os.environ["KSTARS_DEV"] = str(kstarsdev.HOME)      # its home folder is another inside
        sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home))
    from interface import Refusal
    try:
        wrong = sim(args.part)
    except (Refusal, RuntimeError, TimeoutError, subprocess.TimeoutExpired, OSError) as why:
        sys.exit(f"FAILED: {getattr(why, 'message', why)}")
    print("PASSED" if not wrong else f"NOT PASSED: {'; '.join(wrong)}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
