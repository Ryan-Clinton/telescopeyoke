#!/usr/bin/env python3
"""Ekos Capture as the only program that exposes (docs/roadmap.md, "The camera"):
a sequence of ours loaded and run over KStars's D-Bus, stopped so that it stays
stopped, gone on with, and its files read. Nothing here asks a camera for a frame.

  ./ekoscapture.py sim      on KStars's and INDI's simulators, in a network of
                            their own (ekospolar.py's): no camera
  ./ekoscapture.py bench    on the 183M, indoors with the cap on, the INDI
                            service running (./myfp2.py serve --camera): four
                            short frames, warm, the cooler left off

Not used by a night's imaging yet.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

import config
import ekos

PATH = "/KStars/Ekos/Capture"
FACE = "org.kde.kstars.Ekos.Capture"
# Ekos::CaptureState (kstars/ekos/ekos.h, 3.8.6).
IDLE, CAPTURING, SUSPENDED, ABORTED, COMPLETE = 0, 2, 5, 6, 19
STOPPED = (IDLE, ABORTED, COMPLETE)


def sequence(jobs, folder):
    """An Ekos sequence file's text. A job: {"exposure", "count", "type" (Light), "filter",
    "gain", "offset"}. The frames go straight into `folder`, numbered by Ekos.

    It never holds a temperature: Ekos would set the cooler itself, past the slow
    cooling and the -5 °C floor (indicam.py)."""
    def one(job):
        controls = {"CCD_CONTROLS": {"Gain": job.get("gain")}, "CCD_OFFSET": {"OFFSET": job.get("offset")}}
        properties = "".join(f"<PropertyVector name={quoteattr(name)}>"
                             + "".join(f"<OneElement name={quoteattr(k)}>{v:g}</OneElement>" for k, v in items.items())
                             + "</PropertyVector>"
                             for name, items in controls.items() if None not in items.values())
        wheel = f"<Filter>{escape(job['filter'])}</Filter>" if job.get("filter") else ""
        return (f"<Job><Exposure>{job['exposure']:g}</Exposure><Encoding>FITS</Encoding>"
                f"<Binning><X>1</X><Y>1</Y></Binning><Frame><X>0</X><Y>0</Y><W>0</W><H>0</H></Frame>{wheel}"
                f"<Type>{escape(job.get('type', 'Light'))}</Type><Count>{job['count']}</Count><Delay>0</Delay>"
                f"<GuideDitherPerJob>-1</GuideDitherPerJob><FITSDirectory>{escape(str(folder))}</FITSDirectory>"
                "<PlaceholderFormat>/%T_%e_%D</PlaceholderFormat><PlaceholderSuffix>3</PlaceholderSuffix>"
                f"<UploadMode>0</UploadMode><Properties>{properties}</Properties>"
                "<Calibration><PreAction><Type>0</Type></PreAction><FlatDuration dark='false'><Type>Manual</Type>"
                "</FlatDuration></Calibration></Job>")
    return ("<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<SequenceQueue version='2.6'>"
            "<GuideDeviation enabled='false'>2</GuideDeviation><HFRCheck enabled='false'></HFRCheck>"
            "<RefocusOnTemperatureDelta enabled='false'>1</RefocusOnTemperatureDelta>"
            "<RefocusEveryN enabled='false'>60</RefocusEveryN><RefocusOnMeridianFlip enabled='false'/>"
            + "".join(map(one, jobs)) + "</SequenceQueue>\n")


def call(method, *args):
    return ekos.call(PATH, f"{FACE}.{method}", *args)


def status():
    said = ekos.call(PATH, "org.freedesktop.DBus.Properties.Get", FACE, "status")
    return int("".join(c for c in said if c.isdigit()))


def log_text():
    return ekos.call(PATH, "org.freedesktop.DBus.Properties.Get", FACE, "logText")


def until(test, timeout, what, every=0.3):
    end = time.monotonic() + timeout
    while not (value := test()):
        if time.monotonic() > end:
            raise TimeoutError(f"{what}: not in {timeout:g} s (Ekos's state {status()})")
        time.sleep(every)
    return value


def load(path):
    call("clearSequenceQueue")
    if "true" not in call("loadSequenceQueue", str(path), *(ekos.TRAIN or ("",)), "true", ""):
        raise RuntimeError(f"Ekos would not load {path}: {log_text()[:300]}")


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
    step("the sequence loaded", "1" in call("getJobCount"), f"{count} x {seconds:g} s")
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


def bench(args):
    """The 183M warm, its cooler off before and after."""
    import indicam
    import interface
    import keeper
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./keeper.py stop --session-goes-on first")
    client, cam = indicam.open_camera()
    try:
        if not indicam.watched():
            raise interface.Refusal("CAMERA_NOT_CONNECTED", "the INDI service is not watching the cooler "
                                    "(./ty bg myfp2 --kind service -- ./myfp2.py serve --camera)")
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
    parser.add_argument("command", choices=["sim", "bench"])
    parser.add_argument("--exposure", type=float, default=10)
    parser.add_argument("--gain", type=int, default=800)
    parser.add_argument("--offset", type=int, default=50)
    args = parser.parse_args()
    if args.command == "sim" and os.environ.get("TY_POLAR_SEALED") != "1":
        import ekospolar
        ekospolar.prepare(config.example()["site"])
        sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve()))
    from interface import Refusal
    try:
        wrong = sim() if args.command == "sim" else bench(args)
    except (Refusal, RuntimeError, TimeoutError, subprocess.TimeoutExpired) as why:
        sys.exit(f"FAILED: {getattr(why, 'message', why)}")
    print("PASSED" if not wrong else f"NOT PASSED: {'; '.join(wrong)}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
