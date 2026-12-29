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


def sequence(jobs, folder, refocus=0):
    """An Ekos sequence file's text. A job: {"exposure", "count", "type" (Light), "filter",
    "gain", "offset", "dither" (frames between dithers)}. The frames go straight into `folder`,
    numbered on from those already there; `count` is how many to take now, whatever is there.
    `refocus`: Ekos focuses again after this many minutes.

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


def ended():
    """The whole sequence over. Between two of its jobs Ekos says for a moment that it is idle, so the jobs
    left are asked for too (29 December 2026: the flats after a set of bias were not waited for)."""
    now = status()
    return now == ABORTED or now in STOPPED and not any(c in "123456789" for c in call("getPendingJobCount"))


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


# --- a pretend night: what the night's imaging needs of Ekos, on simulators ---

PARTS = ("frames", "moves", "calibration")


def night_home(part=None):
    """A part has a home of its own, so that the parts can run side by side."""
    return config.DATA / "cache" / f"ekosnight-sim{'-' + part if part else ''}"


CAMERA, WHEEL_L, WHEEL_R = "CCD Simulator", "Luminance", "Red"
GUIDING, FOCUSED = 12, 1                # Ekos::GuideState, Ekos::FocusState
ROUNDS = 4                              # times more frames are asked for before a target is given up


def whole(path):
    """(header, pixels) of a file Ekos has finished writing, or None: it makes the file empty first."""
    from astropy.io import fits
    try:
        with fits.open(path, memmap=False) as f:
            return f[0].header.copy(), f[0].data.copy()
    except (OSError, ValueError, TypeError, IndexError):
        return None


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


def take(wanted, folder, judge, seen=lambda path, good: None, refocus=0, go_on=lambda: False, say=print, quiet=240):
    """Frames asked of Ekos until `wanted` ({"filter", "exposure", "accepted", ...}) are accepted: each
    finished file judged, and as many more asked for as were turned down. {filter: accepted}.

    A sequence that was aborted stays so unless `go_on` says otherwise: a person's stop and Ekos's own
    (a refocus that found no stars, under cloud, ends it: 29 December 2026) look the same from here."""
    folder.mkdir(parents=True, exist_ok=True)
    quiet += max(job["exposure"] for job in wanted)
    judged, good = set(), {job["filter"]: 0 for job in wanted}

    def look():
        for path in frames(folder):
            if path not in judged and (read := whole(path)):
                judged.add(path)
                kept, band = judge(path, *read), read[0]["FILTER"]
                good[band] += kept
                seen(path, kept)

    for n in range(ROUNDS):
        look()
        short = [dict(job, count=job["accepted"] - good[job["filter"]])
                 for job in wanted if good[job["filter"]] < job["accepted"]]
        if not short:
            break
        say(f"  asked of Ekos{', more' if n else ''}: " + ", ".join(
            f"{job['count']} x {job['exposure']:g} s {job['filter']}" for job in short))
        asked = folder.parent / f"{folder.name}.esq"
        asked.write_text(sequence(short, folder, refocus))
        load(asked)
        start()
        until(lambda: status() not in STOPPED, 30, "the sequence to begin")
        last, had = time.monotonic(), len(judged)
        while not ended():
            look()
            if len(judged) > had:
                last, had = time.monotonic(), len(judged)
            if time.monotonic() - last > quiet:
                stop()
                raise TimeoutError(f"no frame from Ekos in {quiet} s: {log_text()[:400]}")
            time.sleep(0.3)
        time.sleep(1)
        look()
        if status() == ABORTED:
            say("  the sequence was aborted")
            if not go_on():
                break
    return good


def night(part=None, say=print):
    """A night's imaging, or one part of it, with Ekos the only program that asks for a picture: [what went wrong]."""
    import ekosmount
    import ekospolar
    import phd2
    from ekosmount import ask, prop
    home, parts = night_home(part), (part,) if part else PARTS
    wrong, began = [], time.monotonic()

    def step(what, ok, detail=""):
        if not ok:
            wrong.append(what)
        say(f"{(time.monotonic() - began) / 60:5.1f} min  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail else ''}")

    def number(text):
        return ekosmount.align_state(text)

    made = guider = None
    try:
        if part != "calibration":       # an instance each: its display is everybody's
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
            ekos_focus = "/KStars/Ekos/Focus", "org.kde.kstars.Ekos.Focus"
            if "true" not in ekos.call(ekos_focus[0], f"{ekos_focus[1]}.start", "Primary"):
                raise RuntimeError("Ekos would not start its focus")
            time.sleep(2)
            return until(lambda: (now := number(ekos.call(ekos_focus[0], f"{ekos_focus[1]}.status", "Primary"))) in (1, 2, 3)
                         and now, 300, "Ekos's focus", 1)

        def guide_state():
            return number(prop("Guide", "status"))

        def there(name, ra_hours, dec):
            """Ekos's slew and its own centring."""
            if ask("Mount", "slew", ra_hours, dec) != "(true,)":
                raise RuntimeError("Ekos would not slew")
            time.sleep(2)
            sky.wait(lambda: sky.props[(ekospolar.MOUNT, "EQUATORIAL_EOD_COORD")]["state"] == "Ok", 180, "the slew")
            ask("Align", "setSolverAction", 2)      # solved and nothing done: the pretend mount goes where it is sent
            if ask("Align", "captureAndSolve") != "(true,)":
                raise RuntimeError("Ekos would not take the picture to solve")
            ended = until(lambda: (now := number(prop("Align", "status"))) in (1, 2, 3) and now, 180, "the plate solve", 1)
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
            got = take([{"filter": band, "exposure": 4, "accepted": n, "dither": 2} for band, n in wanted.items()],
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
            got = take([{"filter": WHEEL_L, "exposure": 4, "accepted": 4, "dither": 2}], second, Judge(), say=say)
            step("the second target has its frames", got == {WHEEL_L: 4}, got)
            ask("Guide", "abort")
        if "calibration" in parts:
            got = calibration(home / "night" / "darks", [
                {"type": "Dark", "exposure": 4, "count": 3}, {"type": "Bias", "exposure": 0.1, "count": 3},
                {"type": "Flat", "exposure": 1, "count": 3, "filter": WHEEL_L}])
            step("darks, bias and flats, with no window asking about a shutter", got == {"Dark": 3, "Bias": 3, "Flat": 3}, got)
        if part != "frames":
            ask("Mount", "park")
            sky.wait(lambda: sky.get(ekospolar.MOUNT, "TELESCOPE_PARK", "PARK") == "On"
                     and sky.props[(ekospolar.MOUNT, "TELESCOPE_PARK")]["state"] == "Ok", 180, "the park")
            step("parked by Ekos", True)
        for row in judge.said:
            say(f"            {row}")
    finally:
        if made:
            # Ekos first: asked to quit while a sequence ran, KStars stayed, and outlived the run (29 December 2026).
            ekospolar.call("/KStars/Ekos/Capture", f"{FACE}.abort", "Primary")
            ekospolar.call("/KStars/Ekos", "org.kde.kstars.Ekos.stop")
            time.sleep(3)
            made.close()
        if guider:
            phd2._end(guider)
    return wrong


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
    with open(home / inside / "config/kstarsrc", "a", encoding="utf-8") as settings:
        settings.write(f"\n[Guide]\nPHD2Port={4399 + instance}\nDitherEnabled=true\nDitherPixels=2\nDitherThreshold=2\nDitherTimeout=120\n"
                       # Without it Ekos asks in a window nobody can see whether the camera has a shutter, before a dark.
                       f"\n[DarkLibrary]\nshutterlessCCDs={CAMERA}\n")


def bench(args):
    """The 183M warm, its cooler off before and after."""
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
    parser.add_argument("--part", choices=PARTS, help="night: this part alone; the parts can run side by side")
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
