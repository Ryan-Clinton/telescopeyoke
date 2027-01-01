#!/usr/bin/env python3
"""Ekos Capture as the only program that exposes (docs/roadmap.md, "The camera"):
a sequence of ours loaded and run over KStars's D-Bus, stopped so that it stays
stopped, gone on with, and its files read. Nothing here asks a camera for a frame.

  ./ty ekoscapture sim      on KStars's and INDI's simulators, in a network of
                            their own (ekospolar.py's): no camera
  ./ty ekoscapture night    a pretend night on the same simulators and PHD2's: every
                            picture asked of Ekos, none of a camera
  ./ty ekoscapture bench    on the 183M, indoors with the cap on, the INDI
                            service running (./ty myfp2 serve --camera): four
                            short frames, warm, the cooler left off

`EkosCamera` gives Ekos's files to whatever opens the camera (`backend = "ekos"` under
[camera]). Not used by a night's imaging yet.
"""
import argparse
import contextlib
import os
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import config
import ekos
import records

# Ekos::CaptureState (kstars/ekos/ekos.h, 3.8.6).
IDLE, CAPTURING, SUSPENDED, ABORTED, COMPLETE = 0, 2, 5, 6, 19
STOPPED = (IDLE, ABORTED, COMPLETE)
CAMERA, WHEEL_L, WHEEL_R = "CCD Simulator", "Luminance", "Red"


def sequence(jobs, folder, refocus=0):
    """An Ekos sequence file's text. A job: {"exposure", "count", "type" (Light), "filter",
    "gain", "offset", "speed" (readout), "dither" (frames between dithers)}. The frames go straight into `folder`,
    numbered on from those already there; `count` is how many to take now, whatever is there.
    `refocus`: Ekos focuses again after this many minutes.

    It never holds a temperature: Ekos would set the cooler itself, past the slow
    cooling and the -5 °C floor (indicam.py)."""
    def one(job):
        # Sent by Ekos before the job's frames, so a camera that was lost and came back with its driver's own is set again.
        controls = {"CCD_CONTROLS": {"Gain": job.get("gain"), "Speed": job.get("speed")}, "CCD_OFFSET": {"OFFSET": job.get("offset")}}
        controls = {name: {k: v for k, v in items.items() if v is not None} for name, items in controls.items()}
        properties = "".join(f"<PropertyVector name={quoteattr(name)}>"
                             + "".join(f"<OneElement name={quoteattr(k)}>{v:g}</OneElement>" for k, v in items.items())
                             + "</PropertyVector>"
                             for name, items in controls.items() if items)
        wheel = f"<Filter>{escape(job['filter'])}</Filter>" if job.get("filter") else ""
        return (f"<Job><Exposure>{job['exposure']:g}</Exposure><Encoding>FITS</Encoding>"
                f"<Binning><X>1</X><Y>1</Y></Binning><Frame><X>0</X><Y>0</Y><W>0</W><H>0</H></Frame>{wheel}"
                f"<Type>{escape(job.get('type', 'Light'))}</Type><Count>{job['count']}</Count><Delay>0</Delay>"
                f"<GuideDitherPerJob>{job.get('dither', -1)}</GuideDitherPerJob><FITSDirectory>{escape(str(folder))}</FITSDirectory>"
                f"<PlaceholderFormat>/%T_{'%F_' if wheel else ''}%e_%D</PlaceholderFormat><PlaceholderSuffix>3</PlaceholderSuffix>"
                f"<UploadMode>0</UploadMode><Properties>{properties}</Properties>"
                "<Calibration><PreAction><Type>0</Type></PreAction><FlatDuration dark='false'><Type>Manual</Type>"
                "</FlatDuration></Calibration></Job>")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<SequenceQueue version='2.6'>"
            "<GuideDeviation enabled='false'>2</GuideDeviation><HFRCheck enabled='false'></HFRCheck>"
            "<RefocusOnTemperatureDelta enabled='false'>1</RefocusOnTemperatureDelta>"
            f"<RefocusEveryN enabled='{'true' if refocus else 'false'}'>{refocus or 60}</RefocusEveryN><RefocusOnMeridianFlip enabled='false'/>"
            + "".join(map(one, jobs)) + "</SequenceQueue>\n")


def call(method, *args):
    return ekos.ask("Capture", method, *args)


def status():
    return ekos.get("Capture", "status")


def log_text():
    """What Capture has said, the newest line first."""
    return "\n".join(ekos.get("Capture", "logText"))


def gave_up(said):
    """Whether Ekos ended the sequence itself after failed exposures, from what Capture `said`, newest first: it calls that
    "aborted" as it does a person's stop. After the last failure it says at most that it has stopped; a failure it tries
    again is followed by more. Its words are English; in another language this is a person's stop."""
    return any("Capture failed" in line or "Too many" in line for line in said.splitlines()[:2])


def until(test, timeout, what, every=0.3):
    end = time.monotonic() + timeout
    while not (value := test()):
        if time.monotonic() > end:
            raise TimeoutError(f"{what}: not in {timeout:g} s (Ekos's state {status()})")
        time.sleep(every)
    return value


def load(path):
    call("clearSequenceQueue")
    if call("loadSequenceQueue", str(path), *(ekos.TRAIN or ("",)), "true", "") is not True:
        raise RuntimeError(f"Ekos would not load {path}: {log_text()[:300]}")


def ended():
    """The whole sequence over. Between two of its jobs Ekos says for a moment that it is idle, so the jobs
    left are asked for too (29 December 2026: the flats after a set of bias were not waited for)."""
    now = status()
    return now == ABORTED or now in STOPPED and not call("getPendingJobCount")


def start():
    call("start", *(ekos.TRAIN or ("",)))


def stop(timeout=20):
    """Stopped so that it stays stopped: aborted, never suspended (a suspended
    sequence goes on by itself)."""
    call("abort", *(ekos.TRAIN or ("",)))
    until(lambda: status() in STOPPED, timeout, "the sequence to stop")


def frames(folder):
    return sorted(Path(folder).rglob("*.fits"), key=lambda p: p.stat().st_mtime)


def trial(folder, job, say=print, watch=lambda: None):
    """The sequence run, stopped part way, left, gone on with; then its files. [what went wrong]."""
    with ekos.alone():
        return _trial(folder, job, say, watch)


def _trial(folder, job, say, watch):
    from astropy.io import fits
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    wrong = []

    def step(what, ok, detail=""):
        if not ok:
            wrong.append(what)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail else ''}")

    seconds, count = job["exposure"], job["count"]
    asked = folder.parent / f"{folder.name}.esq"
    asked.write_text(sequence([job], folder))
    load(asked)
    step("the sequence loaded", call("getJobCount") == 1, f"{count} x {seconds:g} s")
    start()
    until(lambda: len(frames(folder)) >= 2, 2 * seconds + 90, "two frames")
    until(lambda: status() == CAPTURING, 30, "the third exposure")
    watch()
    time.sleep(seconds / 3)
    asked_at = time.monotonic()
    stop()
    step("stopped in mid exposure", True, f"{time.monotonic() - asked_at:.1f} s")
    had = len(frames(folder))
    time.sleep(2 * seconds + 5)
    step("it stays stopped, and the broken frame is not kept", len(frames(folder)) == had == 2 and status() in STOPPED,
         f"{len(frames(folder))} frames after {2 * seconds + 5:g} s more")
    watch()
    start()
    until(lambda: len(frames(folder)) >= count or status() == COMPLETE, count * (seconds + 15) + 60, "the rest")
    until(lambda: status() in STOPPED, 30, "the end")
    time.sleep(1)
    got = frames(folder)
    step("gone on with, it takes only what was left", len(got) == count, f"{len(got)} of {count} frames")
    read, last = [], None
    for path in got:
        with fits.open(path) as f:          # whole: a file cut short fails here
            head, level = f[0].header, float(f[0].data.mean())
        read.append((head.get("EXPTIME"), head.get("GAIN"), head.get("IMAGETYP"), head.get("DATE-OBS"), round(level, 1)))
        if abs(head.get("EXPTIME", 0) - seconds) > 0.01 or not head.get("DATE-OBS") or head["DATE-OBS"] == last:
            wrong.append(f"{path.name}'s header: {read[-1]}")
        last = head.get("DATE-OBS")
    step("each file opens, with its exposure and start", not any("header" in w for w in wrong))
    for row in read:
        say(f"       {row}")
    watch()
    return wrong


def sim():
    import ekospolar
    made = ekospolar.Simulated()
    try:
        return trial(ekospolar.HOME / "capture", {"exposure": 3, "count": 4, "type": "Light"})
    finally:
        made.close()


# --- a pretend night: what the night's imaging needs of Ekos, on simulators ---

PARTS = ("frames", "moves", "calibration")
ALONE = ("stops", "dropout", "shoot", "steady")     # by themselves only: they are about going wrong, not a night


def night_home(part=None):
    """A part has a home of its own, so that the parts can run side by side."""
    return config.DATA / "cache" / f"ekosnight-sim{'-' + part if part else ''}"



GUIDING, FOCUSED, IN_PROGRESS = 12, 1, 5     # Ekos::GuideState, Ekos::FocusState
STALLS = 2                              # times running a camera that sends nothing is asked again
ROUNDS = 4                              # times more frames are asked for before a target is given up


def whole(path):
    """(header, pixels) of a file Ekos has finished writing, or None: it makes the file empty first."""
    from astropy.io import fits
    try:
        with fits.open(path, memmap=False) as f:
            return f[0].header.copy(), f[0].data.copy()
    except (OSError, ValueError, TypeError, IndexError):
        return None


def asked_through(path, bands):
    """The filter Ekos asked for, which is in the name it gives the file (None: no filter there). The header has the one the wheel's
    driver said. They differ when the wheel moved by itself: its driver started again, or its power lost (30 December 2026)."""
    return next((band for band in sorted(filter(None, bands), key=len, reverse=True) if f"_{band}_" in path.name), None)


class Judge:
    """Our own word on each finished file, by the rule an imaging run uses (stacking.judge)."""

    def __init__(self):
        self.accepted, self.said = {}, []

    def __call__(self, path, header, pixels):
        import stacking
        band = header.get("FILTER")
        kept = self.accepted.setdefault(band, [])
        found = stacking.quick_quality(pixels, stacking.Calibration(header["EXPTIME"], int(header.get("GAIN", 0)), header))
        good, why = stacking.judge(found, kept[-30:])
        if good:
            kept.append(found)
        self.said.append((path.name, band, good, why, found["stars"], found["fwhm"]))
        return good


@contextlib.contextmanager
def focus_heard(folder):
    """A file of what Ekos's Focus says meanwhile: it has no log to be asked for, only a signal for each line."""
    heard = folder.parent / f"{folder.name}.focus"
    with open(heard, "w", encoding="utf-8") as out:
        ear = ekos.heard("Focus", out)
        try:
            yield heard
        finally:
            ear.terminate()
            ear.wait()


def ends_said(heard):
    """(times Capture said a focus ended it, lines heard from Focus, times Focus said it was told to stop)."""
    lines = [line for line in heard.read_text(errors="replace").splitlines() if ".newLog " in line]
    return log_text().count("Autofocus failed"), len(lines), sum("Autofocus aborted" in line for line in lines)


def ended_by_focus(before, now):
    """Whether Ekos's own refocus failed and ended the sequence, or a person did. Ekos calls both "aborted", but
    Capture says when it was a focus, and Focus says "Autofocus aborted" only when told to stop (by its own button,
    or Capture's while it focused), never when it failed. The words are Ekos's English; anything else, Focus
    not heard at all included, is a person's stop."""
    return now[0] > before[0] and now[1] > before[1] and now[2] == before[2]


def take(wanted, folder, judge, seen=lambda path, good: None, refocus=0, go_on=lambda: False, stopped=lambda: False,
         say=print, quiet=240):
    """Frames asked of Ekos until `wanted` ({"filter", "exposure", "accepted", ...}) are accepted: each finished
    file judged, and as many more asked for as were turned down. ({filter: accepted}, why it ended).

    A stop comes before anything that would go on: `stopped` (ours) is asked before every start and all
    through, and a sequence stopped in Ekos stays stopped. `go_on` is asked only when Ekos's own refocus
    failed (no stars, under cloud: 29 December 2026). A camera that sends nothing for `quiet` seconds is
    asked again, STALLS times: one gone and back can leave Ekos waiting for a frame that never comes."""
    folder.mkdir(parents=True, exist_ok=True)
    with ekos.alone(), focus_heard(folder) as heard:
        return _take(wanted, folder, judge, seen, refocus, go_on, stopped, say, quiet, heard)


def _take(wanted, folder, judge, seen, refocus, go_on, stopped, say, quiet, heard):
    quiet += max(job["exposure"] for job in wanted)
    judged, good = set(), {job["filter"]: 0 for job in wanted}
    stalls = 0

    def look():
        for path in frames(folder):
            if path not in judged and (read := whole(path)):
                judged.add(path)
                kept, band = judge(path, *read), read[0]["FILTER"]
                if (asked := asked_through(path, good) or band) != band:
                    say(f"  {path.name} was asked for in {asked} and taken in {band}: turned down")
                    kept, band = False, asked
                good[band] += kept
                seen(path, kept)

    for n in range(ROUNDS):
        look()
        short = [dict(job, count=job["accepted"] - good[job["filter"]])
                 for job in wanted if good[job["filter"]] < job["accepted"]]
        if not short:
            return good, "done"
        if stopped():
            return good, "stopped"
        say(f"  asked of Ekos{', more' if n else ''}: " + ", ".join(
            f"{job['count']} x {job['exposure']:g} s {job['filter']}" for job in short))
        asked = folder.parent / f"{folder.name}.esq"
        asked.write_text(sequence(short, folder, refocus))
        load(asked)
        before = ends_said(heard)
        start()
        last, had, stalled = time.monotonic(), len(judged), False
        try:
            until(lambda: status() not in STOPPED, 30, "the sequence to begin")
        except TimeoutError:            # the camera still away: asked again, as one that sends nothing is
            stalls, stalled = stalls + 1, True
            if stalls > STALLS:
                raise
            say("  Ekos did not begin: asked again")
            continue
        while not ended():
            if stopped():
                stop()
                break
            look()
            if len(judged) > had:
                last, had, stalls = time.monotonic(), len(judged), 0
            if time.monotonic() - last > quiet and not ended():
                stalls, stalled = stalls + 1, True
                stop()
                if stalls > STALLS:
                    raise TimeoutError(f"no frame from Ekos in {quiet:g} s, {stalls} times: {log_text()[:400]}")
                say(f"  no frame in {quiet:g} s: stopped, and asked again")
                break
            time.sleep(0.3)
        time.sleep(1)
        look()
        if stopped():
            return good, "stopped"
        if status() == ABORTED and not stalled:
            if not ended_by_focus(before, ends_said(heard)):
                say("  stopped in Ekos: it stays stopped")
                return good, "stopped"
            say("  Ekos's focus failed, which ended the sequence")
            if not go_on():
                return good, "focus failed"
    look()
    return good, "done" if all(good[job["filter"]] >= job["accepted"] for job in wanted) else "too many turned down"


def steady(folder, seconds, count, gain=None, offset=None, meanwhile=lambda: None, late=90, light="Light", speed=None):
    """`count` frames asked of Ekos at once, each given as it is finished: (path, header, pixels, when it came).
    `meanwhile` is called all through, and what it raises stops the sequence. Ends early at a stop in Ekos;
    TimeoutError when none comes `late` seconds past its exposure. It never touches the cooler."""
    with ekos.alone():
        yield from _steady(folder, seconds, count, gain, offset, meanwhile, late, light, speed)


def _steady(folder, seconds, count, gain, offset, meanwhile, late, light, speed):
    folder.mkdir(parents=True, exist_ok=True)
    asked = folder.parent / f"{folder.name}.esq"
    asked.write_text(sequence([{"exposure": seconds, "count": count, "gain": gain, "offset": offset, "speed": speed, "type": light}], folder))
    load(asked)
    start()
    given, last = set(), time.monotonic()
    try:
        until(lambda: status() not in STOPPED, 30, "the sequence to begin")
        while len(given) < count:
            meanwhile()
            over = ended()              # asked before the look, so that a frame that came with the end is seen
            new = [(path, read) for path in frames(folder) if path not in given and (read := whole(path))]
            for path, (header, pixels) in new:
                given.add(path)
                last = time.monotonic()
                yield path, header, pixels, time.time()
            if over and not new:
                return
            if time.monotonic() - last > seconds + late:
                raise TimeoutError(f"no frame from Ekos in {seconds + late:g} s: {log_text()[:300]}")
            time.sleep(0.3)
    finally:
        if status() not in STOPPED:
            stop()


class StoppedInEkos(Exception):
    """A person stopped the sequence in Ekos: the run ends, and nothing starts it again."""


OPENING_S = 600                         # as long as a move waits for the night's Ekos to open


def wait_for_night(say=print, sleep=time.sleep, most=OPENING_S):
    """While the night's hold is still cooling the camera, Ekos is not open yet: waited for, where a move was given up a minute before it
    was there (1 January 2027). Before Ekos is taken, as the hold needs it to open it."""
    import indicam
    from interface import Refusal
    waited = 0
    while (night := indicam.night_now() or {}).get("state") == "cooling":
        at = f"the camera is at {night['sensor_c']:.0f} °C of {night['target_c']:g}" if night.get("sensor_c") is not None else "the camera is being cooled"
        if waited >= most:
            raise Refusal("CAMERA_NOT_CONNECTED", f"Ekos opens once the camera is cold and steady, and {at}: try again in about 10 minutes.")
        if waited % 60 == 0:
            say(f"  Ekos opens once the camera is cold and steady: {at}. Waiting for it, {most // 60} min at most")
        sleep(10)
        waited += 10


class EkosCamera:
    """camera.py's frames, taken by Ekos (`backend = "ekos"`). A frame is Ekos's finished file, read and then
    deleted, as the caller keeps its own. One is asked for at a time, so nothing exposes between two calls and
    the mount may be moved; a run asks for one straight after another (`ahead`), and calls `pause` before
    anything moves. Its errors are the INDI camera's, so a run opens it again as it does a jammed one.
    Ekos is this command's alone from before it is asked whether it is idle until close()."""
    SLOW = 60                           # seconds past the exposure without a frame before that is an error

    def __init__(self, gain=300, folder=None):
        from interface import Refusal
        self.gain, self.binning, self.refuses_binning = gain, 1, True
        self.many, self.asked, self.left = 1, None, 0
        self.folder = Path(folder or os.environ.get("TY_EKOS_FRAMES") or config.DATA / "cache" / "ekos-frames" / str(os.getpid()))
        wait_for_night()
        self.alone = ekos.only_one()
        self.ours = config.DATA / "cache" / "ekos-asked.json"        # the command whose sequence Ekos has
        try:
            self._open(Refusal)
        except BaseException:
            self.alone.release()
            raise

    def _open(self, Refusal):
        try:
            self.name = ekos.get("Capture", "camera")
            busy = status() not in STOPPED
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as problem:
            raise Refusal("CAMERA_NOT_CONNECTED", f"Ekos does not answer: {str(problem)[:200]}") from None
        if not self.name:
            raise Refusal("CAMERA_NOT_CONNECTED", "Ekos has no camera.")
        if busy and self._left_behind():
            print("  Ekos was still taking frames for a command that has died: stopped", flush=True)
            stop()
        elif busy:
            raise Refusal("CAMERA_BUSY", "Ekos is taking a sequence already.")
        shutil.rmtree(self.folder, ignore_errors=True)
        self.folder.mkdir(parents=True)

    def _left_behind(self):
        """Whether what Ekos is taking was asked for by a command of ours that ended without stopping it (killed, or a
        crash): up to 500 frames nobody would read. Anything else is a person's, or another program's, and is left."""
        kept = records.read(self.ours, empty=None) or {}
        return bool(kept) and kept.get("boot") == ekos.boot() and ekos.started(kept["pid"]) != kept["began"]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def close(self):
        try:
            self.pause()
            self.ours.unlink(missing_ok=True)
            shutil.rmtree(self.folder, ignore_errors=True)
        finally:
            self.alone.release()

    def use(self, profile):
        return self.binning

    def ahead(self, count):
        """How many frames the caller means to take, so that Ekos need not wait to be asked for each."""
        self.many = max(1, count)

    def pause(self):
        """Nothing exposing from here until the next frame() asks."""
        if self.asked is not None:
            self.asked = None
            if status() not in STOPPED:
                stop()
        for path in frames(self.folder):    # finished meanwhile: from before the move that is coming
            path.unlink()

    def frame(self, seconds):
        from camerainfo import identify
        from indi import IndiError
        try:
            if self.asked != (seconds, self.gain):
                self.pause()
                self._ask(seconds)
            data, header = self._next(seconds)
        except (RuntimeError, TimeoutError, OSError, ValueError, subprocess.SubprocessError) as problem:
            self.asked = None
            try:
                stop()                  # what Ekos would still send is not this frame
            except (RuntimeError, TimeoutError, OSError, ValueError, subprocess.SubprocessError):
                pass
            raise IndiError(str(problem)) from None
        identify(header, model=self.name)
        return data, header

    def _ask(self, seconds):
        from camerainfo import SETTINGS         # calibrate.py changes these for darks at older frames' settings
        camera = SETTINGS["camera"]
        job = {"exposure": seconds, "count": self.many, "gain": self.gain, "offset": camera.get("offset"), "speed": camera.get("readout_speed")}
        asked = self.folder.with_suffix(".esq")
        asked.write_text(sequence([job], self.folder))
        load(asked)
        asked.unlink()
        records.write(self.ours, {"pid": os.getpid(), "began": ekos.started(os.getpid()), "boot": ekos.boot()})
        start()
        until(lambda: status() not in STOPPED or frames(self.folder), 30, "the exposure to begin")
        self.asked, self.left = (seconds, self.gain), self.many

    def _next(self, seconds):
        end = time.monotonic() + seconds + self.SLOW
        while True:
            over = ended()              # asked before the look, so that a frame that came with the end is seen
            for path in frames(self.folder):
                if read := whole(path):
                    path.unlink()
                    self.left -= 1
                    if not self.left:
                        self.asked = None
                    return read[1], read[0]
            if over and status() == ABORTED:
                self.asked = None
                if gave_up(log_text()):
                    raise RuntimeError("the camera failed its exposures, and Ekos gave up")
                raise StoppedInEkos("stopped in Ekos")
            if time.monotonic() > end:
                raise TimeoutError(f"no frame from Ekos in {seconds + self.SLOW:g} s: {log_text()[:300]}")
            time.sleep(0.1)


def night(part=None, say=print):
    """A night's imaging, or one part of it, with Ekos the only program that asks for a picture: [what went wrong]."""
    import ekosmount
    import ekospolar
    import phd2
    from ekos import ask, get
    home, parts = night_home(part), (part,) if part else PARTS
    wrong, began = [], time.monotonic()

    def step(what, ok, detail=""):
        if not ok:
            wrong.append(what)
        say(f"{(time.monotonic() - began) / 60:5.1f} min  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail else ''}")

    made = guider = None
    try:
        if part not in ("calibration", *ALONE):     # an instance each: its display is everybody's
            guider, _ = phd2._hidden_phd2(phd2.SIM_INSTANCE + (part == "moves"), phd2.SIM_PROFILE, f"phd2-night-{part or 'all'}")
        made = ekospolar.Simulated(say, home=home)
        sky = made.indi                 # the pretend sky and mount; never a picture
        # Stars as bright and as wide as our own star finder is used to: at its defaults it saw two in a frame.
        sky.set(CAMERA, "SIM_FOCUSING", SIM_SEEING=18)
        sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_SATURATION=6)
        clear = sky.get(CAMERA, "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG")
        shutil.rmtree(home / "night", ignore_errors=True)
        judge = Judge()

        def focus():
            if ask("Focus", "start", "Primary") is not True:
                raise RuntimeError("Ekos would not start its focus")
            time.sleep(2)
            return until(lambda: (now := ask("Focus", "status", "Primary")) in (1, 2, 3)
                         and now, 300, "Ekos's focus", 1)

        def guide_state():
            return get("Guide", "status")

        def there(name, ra_hours, dec):
            """Ekos's slew and its own centring."""
            if ask("Mount", "slew", ra_hours, dec) is not True:
                raise RuntimeError("Ekos would not slew")
            time.sleep(2)
            sky.wait(lambda: sky.props[(ekospolar.MOUNT, "EQUATORIAL_EOD_COORD")]["state"] == "Ok", 180, "the slew")
            ask("Align", "setSolverAction", 2)      # solved and nothing done: the pretend mount goes where it is sent
            if ask("Align", "captureAndSolve") is not True:
                raise RuntimeError("Ekos would not take the picture to solve")
            ended = until(lambda: (now := get("Align", "status")) in (1, 2, 3) and now, 180, "the plate solve", 1)
            step(f"{name}: slewed to and solved by Ekos", ended == ekosmount.COMPLETE)

        def guide():
            ask("Guide", "guide")
            until(lambda: guide_state() == GUIDING, 400, "guiding", 1)

        import mount
        sidereal = mount.true_sidereal(config.example()["site"]) / 15

        def begin():
            there("first target", sidereal - 1, 50)
            step("focused by Ekos", focus() == FOCUSED)
            ask("Guide", "setGuiderType", 1)
            ask("Guide", "connectGuider")
            time.sleep(3)
            guide()
            step("guiding: PHD2, asked by Ekos", guide_state() == GUIDING)

        turned_down, covered = [], []

        def cloud(path, good):
            """Over from the fourth frame, until three have been turned down."""
            if not covered and len(judge.said) == 4:
                covered.append(len(judge.said))
                sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=4)
                say("            the pretend cloud is over")
            elif covered and not good:
                turned_down.append(path.name)
                if len(turned_down) == 3:
                    sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=clear)
                    say("            the pretend cloud is gone")

        if guider:
            begin()
        if "frames" in parts:
            already = (home / "kstars.log").read_text(errors="replace")
            wanted = {WHEEL_L: 8, WHEEL_R: 5}
            got, why = take([{"filter": band, "exposure": 4, "accepted": n, "dither": 2} for band, n in wanted.items()],
                            home / "night" / "first", judge, cloud, refocus=1, go_on=lambda: True, say=say)
            step("two filters, each with the frames asked for accepted", got == wanted, got)
            step("frames under cloud turned down and taken again", len(turned_down) >= 3, f"{len(turned_down)} turned down")
            said = (home / "kstars.log").read_text(errors="replace")[len(already):]
            for what, words in (("dithered through PHD2 between frames", "PHD2: Dithering started"),
                                ("focused again by itself, in the sequence", 'Reason:  "Time"')):
                step(what, said.count(words) >= 1, f"{said.count(words)} times")
        if "moves" in parts:            # stopped in mid exposure, the mount moved on, and only then more
            second = home / "night" / "second"
            second.mkdir(parents=True)
            asked = second.parent / "second.esq"
            asked.write_text(sequence([{"filter": WHEEL_L, "exposure": 8, "count": 4}], second))
            load(asked)
            start()
            until(lambda: status() == CAPTURING, 60, "the exposure")
            time.sleep(3)
            stop()
            time.sleep(12)
            step("stopped in mid exposure and stayed stopped", not frames(second) and status() in STOPPED)
            ask("Guide", "abort")
            there("second target", sidereal - 2, 40)
            guide()
            got, why = take([{"filter": WHEEL_L, "exposure": 4, "accepted": 4, "dither": 2}], second, Judge(), say=say)
            step("the second target has its frames", got == {WHEEL_L: 4}, got)
            ask("Guide", "abort")
        if "calibration" in parts:
            got = calibration(home / "night" / "darks", [
                {"type": "Dark", "exposure": 4, "count": 3}, {"type": "Bias", "exposure": 0.1, "count": 3},
                {"type": "Flat", "exposure": 1, "count": 3, "filter": WHEEL_L}])
            step("darks, bias and flats, with no window asking about a shutter", got == {"Dark": 3, "Bias": 3, "Flat": 3}, got)
        if part in ALONE:
            there("a target", sidereal - 1, 50)
            step("focused by Ekos", focus() == FOCUSED)
            {"stops": stops, "dropout": dropout, "shoot": shoot, "steady": held}[part](home / "night", sky, clear, step, say)
        elif part != "frames":
            ask("Mount", "park")
            sky.wait(lambda: sky.get(ekospolar.MOUNT, "TELESCOPE_PARK", "PARK") == "On"
                     and sky.props[(ekospolar.MOUNT, "TELESCOPE_PARK")]["state"] == "Ok", 180, "the park")
            step("parked by Ekos", True)
        for row in judge.said:
            say(f"            {row}")
    finally:
        if made:
            # The sequence first: asked to quit while one ran, KStars stayed, and outlived the run (29 December 2026).
            with contextlib.suppress(ekos.EkosError):
                call("abort", "Primary")
            made.close()
        if guider:
            phd2._end(guider)
    return wrong


def stops(folder, sky, clear, step, say):
    """Every way of stopping, against a caller that always wants to go on."""
    import threading
    job = [{"filter": WHEEL_L, "exposure": 4, "accepted": 40}]

    def when(test, act):
        """`act` by itself once `test`, as a person at Ekos's window would."""
        def wait():
            until(test, 240, "the moment to stop", 0.2)
            time.sleep(1)
            act()
        threading.Thread(target=wait, daemon=True).start()

    def stays(what, name, refocus=0, **more):
        got, why = take(job, folder / name, Judge(), refocus=refocus, go_on=lambda: True, say=say, **more)
        had = len(frames(folder / name))
        time.sleep(12)
        step(what, why == "stopped" and status() in STOPPED and len(frames(folder / name)) == had, f"{had} frames, then {why}")

    def focusing():
        return status() not in STOPPED and ekos.ask("Focus", "status", "Primary") == IN_PROGRESS

    when(lambda: status() == CAPTURING and len(frames(folder / "button")) >= 2, lambda: call("toggleSequence"))
    stays("Ekos's own Stop, in mid exposure: it stays stopped", "button")
    when(focusing, lambda: call("toggleSequence"))
    stays("Ekos's own Stop, during a refocus: it stays stopped", "refocus", refocus=1)
    when(focusing, lambda: ekos.ask("Focus", "abort", "Primary"))
    stays("the Focus page's Stop, during a refocus: it stays stopped", "focus", refocus=1)
    stays("our own stop: it stays stopped", "ours", stopped=lambda: len(frames(folder / "ours")) >= 2)

    asked = []

    def lifts():
        asked.append(1)
        sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=clear)
        return True

    def cloud(path, good):
        if not asked:
            sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=4)
    got, why = take([dict(job[0], accepted=6)], folder / "cloud", lambda *a: bool(asked), cloud, refocus=1, go_on=lifts, say=say)
    step("a refocus that fails under cloud: asked whether to go on, and it does", len(asked) == 1 and why == "done", f"{got}, {why}")


def dropout(folder, sky, clear, step, say):
    """The camera gone in mid exposure: for half a minute, and for longer than we wait before asking again."""
    import threading
    for seconds in (30, 95):
        gone, lines = [], []

        def away():
            sky.set(CAMERA, "CONNECTION", DISCONNECT="On")
            say("            the camera has gone")
            time.sleep(seconds)
            sky.set(CAMERA, "CONNECTION", CONNECT="On")
            say("            the camera is back")

        def drop(path, good):
            if not gone:                # beside the watch, which goes on looking
                gone.append(threading.Thread(target=away, daemon=True))
                gone[0].start()

        def told(line):
            lines.append(line)
            say(line)
        got, why = take([{"filter": WHEEL_L, "exposure": 8, "accepted": 5}], folder / f"away-{seconds}", lambda *a: True, drop,
                        say=told, quiet=50)
        gone[0].join()
        again = sum("asked again" in line for line in lines)
        step(f"a camera gone for {seconds} s and back: all its frames in the end", why == "done" and (again or seconds == 30),
             f"{got}, asked again {again} times")


def shoot(folder, sky, clear, step, say):
    """`ty shoot` itself, its frames Ekos's: to its count, then stopped at Ekos's window, then the camera gone."""
    import json
    log = folder.parent / "shoot.log"

    def run(name, count, meanwhile=lambda: None):
        """One run in the demo's own data, never this rig's: (its frames' log, what it said, its exit)."""
        kept = config.ROOT / "demo" / "frames" / name
        shutil.rmtree(kept, ignore_errors=True)
        with open(log, "w", encoding="utf-8") as out:
            going = subprocess.Popen([sys.executable, str(config.SRC / "shoot.py"), name, "--exposure", "4", "--gain", "300",
                                      "--frames", str(count), "--no-recentre", "--no-restack", "--no-refocus", "--no-live"],
                                     stdout=out, stderr=subprocess.STDOUT, env=dict(os.environ, TY_DEMO="1", TY_DEMO_CAMERA="ekos",
                                                                                        TY_EKOS_FRAMES=str(folder / "ekos")))
            try:
                until(lambda: going.poll() is not None or log.read_text(errors="replace").count("ACCEPT") >= 2, 240,
                      "shoot.py's first frames")
                meanwhile()
                going.wait(300)
            finally:
                if going.poll() is None:
                    going.terminate()
        rows, text = sorted(kept.glob("*/frames.json")), log.read_text(errors="replace")
        say("\n".join("            | " + line for line in text.splitlines()[-14:]))
        return json.loads(rows[-1].read_text()) if rows else [], text, going.returncode

    rows, text, code = run("EKOS-COUNT", 8)
    good = sum(row["accepted"] for row in rows)
    step("shoot.py takes its eight frames through Ekos", code == 0 and len(rows) == 8 and good >= 7, f"{good} accepted, exit {code}")

    rows, text, code = run("EKOS-STOP", 60, lambda: call("toggleSequence"))
    step("stopped at Ekos's window, shoot.py ends and starts nothing", 2 <= len(rows) < 12 and "stopped in Ekos" in text
         and "opening it again" not in text and status() in STOPPED, f"{len(rows)} taken, exit {code}")

    # Ekos mends the short one by itself; the other outlasts our wait for a frame.
    for seconds, opened in ((30, False), (EkosCamera.SLOW + 15, True)):
        def gone():
            sky.set(CAMERA, "CONNECTION", DISCONNECT="On")
            time.sleep(seconds)
            sky.set(CAMERA, "CONNECTION", CONNECT="On")
        rows, text, code = run("EKOS-DROP", 7, gone)
        again = text.count("opening it again")
        step(f"the camera gone for {seconds} s: shoot.py finishes" + (", opening it again" if opened else ""),
             code == 0 and len(rows) == 7 and (again > 0 or not opened), f"{len(rows)} taken, opened again {again} times, exit {code}")


def held(folder, sky, clear, step, say):
    """The long cold hold of `indicam.py bench --ekos`, short and with no cooler: its frames, and its two early ends."""
    import indicam
    rows = list(indicam.ekos_rows(folder / "hold", 3, 12))
    step("twelve frames asked for at once, each with its figures", len(rows) == 12 and not any("error" in row for row in rows)
         and all(abs(row["header"]["EXPTIME"] - 3) < 0.01 for row in rows), rows[-1].get("error") or f"levels {[row['level'] for row in rows]}")
    began = [indicam.gaps(row["header"], 3, None, None, asked=row["asked"]) for row in rows]
    step("each began when the one before had come", not any("DATE-OBS" in gap for gaps in began for gap in gaps), rows[1]["header"].get("DATE-OBS"))

    came = []

    def trips():
        if len(came) >= 2:              # not the files: each is deleted as it is read
            raise RuntimeError("the guard's word")
    try:
        for row in indicam.ekos_rows(folder / "guard", 3, 12, meanwhile=trips):
            came.append(row)
        why = "nothing was raised"
    except RuntimeError as problem:
        why = str(problem)
    step("what the guard raises ends it, and Ekos is stopped", why == "the guard's word" and len(came) == 2 and status() in STOPPED,
         f"{why}, after {len(came)} frames")


def calibration(folder, jobs):
    """{type: files} of frames nothing is judged in."""
    folder.mkdir(parents=True, exist_ok=True)
    asked = folder.parent / f"{folder.name}.esq"
    asked.write_text(sequence(jobs, folder))
    load(asked)
    start()
    until(lambda: status() not in STOPPED, 30, "the sequence to begin")
    until(ended, sum(j["count"] * (j["exposure"] + 15) for j in jobs) + 60, "the calibration frames")
    time.sleep(1)
    kinds = [whole(path)[0]["IMAGETYP"].split()[0].title() for path in frames(folder)]
    return {kind: kinds.count(kind) for kind in dict.fromkeys(kinds)}


def prepare_night(site, home, instance):
    """KStars's own home for the night, the star indexes shared with the other pretend runs."""
    import ekospolar
    inside = f".var/app/{ekospolar.APP}"
    stars = home / inside / "data/kstars/astrometry"
    stars.mkdir(parents=True, exist_ok=True)
    for n in ekospolar.INDEXES:
        kept, path = (at / inside / f"data/kstars/astrometry/index-{n}.fits" for at in (ekospolar.HOME, home))
        if kept.exists() and not path.exists():
            os.link(kept, path)
    # The simulators keep their settings: one night's cloud, never lifted, was over the whole of the next (29 December 2026).
    shutil.rmtree(home / ".indi", ignore_errors=True)
    ekospolar.prepare(site, home)
    # PHD2 is named in the profile: Ekos takes its guider from there at each start, over what kstarsrc says. With "internal"
    # there it pauses PHD2 for every download, and a dither sent to a paused PHD2 never settles (29 December 2026).
    base, own = (at / inside / "data/kstars/userdb.sqlite" for at in (ekospolar.HOME, home))
    if not own.exists():
        if not base.exists():
            sys.exit("the pretend KStars has no profile yet: ./ty ekoscapture sim makes it, then this again")
        shutil.copyfile(base, own)
    with contextlib.closing(sqlite3.connect(own)) as db, db:
        if not db.execute("update profile set guidertype=1, guiderhost='localhost', guiderport=? where name='Simulators'",
                          (4399 + instance,)).rowcount:
            sys.exit(f"no Simulators profile in {own}")
    with open(home / inside / "config/kstarsrc", "a", encoding="utf-8") as settings:
        # Without Auto star, a profile's first use sends PHD2 to the middle of the picture as it begins to guide, and it loses its
        # star; the Scheduler's own asking for it is not taken with PHD2 (29 December 2026: 187 of 207 guide frames).
        settings.write(f"\n[Guide]\nGuideAutoStar=true\nDitherEnabled=true\nDitherPixels=2\nDitherThreshold=2\nDitherTimeout=120\n"
                       # Without it Ekos asks in a window nobody can see whether the camera has a shutter, before a dark.
                       f"\n[DarkLibrary]\nshutterlessCCDs={CAMERA}\n")


def bench(args):
    """The 183M warm, its cooler off before and after."""
    with ekos.alone():          # before the camera is touched, not only once KStars is opened
        return _bench(args)


def _bench(args):
    import indicam
    import interface
    import keeper
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./ty keeper stop --session-goes-on first")
    client, cam = indicam.open_camera()
    try:
        if not indicam.watched():
            raise interface.Refusal("CAMERA_NOT_CONNECTED", "the INDI service is not watching the cooler "
                                    "(./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera)")
        if client.get(cam, "CCD_COOLER", "COOLER_ON") == "On":
            client.set(cam, "CCD_COOLER", COOLER_OFF="On")
        indicam.controls(client, cam, args.gain, args.offset)
        seen = []

        def watch():
            client.pump(1)
            seen.append((client.get(cam, "CCD_COOLER", "COOLER_ON"), indicam.temperature(client, cam)))

        watch()
        folder = config.DATA / "cache" / "ekoscapture" / time.strftime("%Y%m%d-%H%M%S")
        ekos.start()
        try:
            # Light, though the cap is on: for a Dark, Ekos first asks in a window nobody can see
            # whether the camera has a shutter, and waits there (20 December 2026).
            wrong = trial(folder, {"exposure": args.exposure, "count": 4, "type": "Light", "gain": args.gain,
                                   "offset": args.offset}, watch=watch)
        finally:
            ekos.stop()
        watch()
        print(f"  cooler and sensor through it: {seen}")
        if any(on == "On" for on, _ in seen):
            wrong.append("the cooler came on")
        return wrong
    finally:
        client.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["sim", "night", "bench"])
    parser.add_argument("--exposure", type=float, default=10)
    parser.add_argument("--gain", type=int, default=800)
    parser.add_argument("--offset", type=int, default=50)
    parser.add_argument("--part", choices=PARTS + ALONE, help="night: this part alone; the parts can run side by side")
    args = parser.parse_args()
    if args.command != "bench" and os.environ.get("TY_POLAR_SEALED") != "1":
        import ekospolar
        import phd2
        site, home = config.example()["site"], ekospolar.HOME
        if args.command == "night":
            home = night_home(args.part)
            prepare_night(site, home, phd2.SIM_INSTANCE + (args.part == "moves"))
        else:
            ekospolar.prepare(site)
        sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home))
    from interface import Refusal
    try:
        wrong = sim() if args.command == "sim" else night(args.part) if args.command == "night" else bench(args)
    except (Refusal, RuntimeError, TimeoutError, subprocess.TimeoutExpired, OSError) as why:
        sys.exit(f"FAILED: {getattr(why, 'message', why)}")
    print("PASSED" if not wrong else f"NOT PASSED: {'; '.join(wrong)}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
