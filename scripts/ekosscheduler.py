#!/usr/bin/env python3
"""A night's imaging run by Ekos's own Scheduler (docs/roadmap.md, "Ekos Scheduler"): what to observe and what counts as
a good frame are ours; slewing, focus, centring, guiding, the order and the exposures are Ekos's.

  ./ty ekosscheduler write [FOLDER]   the imaging steps of our schedule as Ekos's own files (a .esl list and a .esq
                                      sequence a target), and the steps that stay ours
  ./ty ekosscheduler stop FOLDER      that night stopped for good: no session starts it again until `clear FOLDER`
  ./ty ekosscheduler sim [--part P]   a night on KStars's, INDI's and PHD2's simulators, in a network of their own:
                                      science, cloud, faults

How it holds together: everything is in the night's folder, so nothing is counted twice. Ekos counts the frames there;
we judge each one and raise the number its sequence asks for by those turned down. A target Ekos calls complete that is
still short of good ones is given back at once. A change of plan is the list written again, the Scheduler stopped, the list
loaded, the Scheduler started: Ekos takes up each target where its folder says it was. A restart is the same.

It never parks, closes INDI, watches the weather or touches the cooler: those stay as they are here.
Not used by a night yet: no command of this file starts anything on the real telescope; `stop` would stop its Ekos.
"""
import argparse
import json
import os
import re
import shutil
import signal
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
                f"<PositionAngle>-1</PositionAngle><Sequence>{escape(str(sequence_file(folder, job)))}</Sequence>"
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

    def __init__(self, folder, jobs=None, judge=None, profile="Simulators", horizon=True, sky=lambda: None, stall=STALL_S, say=print):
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
                # Under the filter asked for: Ekos counts its files by their names, so that is where one more is wanted.
                known[path.name] = [key(asked, read[0]["EXPTIME"]), good]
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
        self.passes += 1
        if self.due() and self.passes > PASSES:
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


# --- the simulators ----------------------------------------------------------

PARTS = ("science", "cloud", "faults", "reconnect")
INSTANCE = 5                            # PHD2's, one a part; the Capture trials (ekoscapture.py) have 2 and 3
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


def sim(part, say=print):
    """One part of a pretend night: [what went wrong]."""
    import mount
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
    parser.add_argument("command", choices=["write", "stop", "clear", "sim"])
    parser.add_argument("folder", nargs="?", type=Path, help="write: where (default cache/ekosscheduler/DATE-TIME); stop, clear: the night's")
    parser.add_argument("--part", choices=PARTS, default="science", help="sim: which part; they can run side by side")
    args = parser.parse_args()
    if args.command == "write":
        write((args.folder or config.DATA / "cache/ekosscheduler" / f"{datetime.now():%Y%m%d-%H%M%S}").resolve())
        return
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
