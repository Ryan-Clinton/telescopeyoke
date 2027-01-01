#!/usr/bin/env python3
"""Watch for stars: photograph the sky through the telescope every minute and
stop as soon as stars show, or at a set time.

    ./ty skywatch --until 22:00
    ./ty skywatch --until 02:00 --guide-check --flash "Living room"

With --guide-check a clearing counts only when the guide camera finds its
star too (9 November 2026: thin cloud gave the main camera 10-28 stars
while the guide camera saw none). With --flash ROOM, a clearing pulses
that Hue room's lights only (alert.py flash).

With the Reolink security camera on and calibrated, it maps the cloud in its
own view while the watch runs (skycam.py) and goes back to its "telescope"
framing after.

Each frame goes to the web page. Exits with a message saying whether the sky
cleared, so whatever started it knows when to carry on.
"""
import argparse
import signal
import sys
import time
from pathlib import Path
from datetime import datetime, timedelta

import numpy as np

import activity
from camera import Camera, luminance
from snap import publish, save
from tylib.rawimage import star_places

ENOUGH_STARS = 8  # in two frames running; a plate solve needs about this many
# Said with every clearing, for whoever (or whatever agent) started the watch
# (4 November 2026: a gap came and the polar check waited for "go").
GO_NOW = ("Gaps in the cloud can be small. In live observation (anything past setting "
          "the handset) start the next step now: do not wait for the person to say go.")


PATIENCE_H = 3       # how long a watch with no end given goes on
OPENING_S = 10       # between frames for the few minutes after the security camera sees it start to clear
BLURRED_ENOUGH = 3   # out-of-focus stars, in two frames running: the sky is clear


def count_stars(lum):
    """Number of star-like spots standing clear of the sky background."""
    return len(star_places(lum))


def blurred_stars(lum, bin_by=16):
    """Out-of-focus stars (doughnuts): broad bright patches standing clear
    of the sky once the frame is shrunk and smoothed. 17 December 2026: the
    scope far out of focus, 15 Pleiades doughnuts 350 px across counted as
    0 stars, so the clear sky read as cloud."""
    from scipy import ndimage
    h, w = lum.shape
    small = lum[:h // bin_by * bin_by, :w // bin_by * bin_by].astype(float)
    small = small.reshape(h // bin_by, bin_by, w // bin_by, bin_by).mean(axis=(1, 3))
    small = ndimage.gaussian_filter(small - ndimage.median_filter(small, size=61), 4)
    spread = np.median(np.abs(small - np.median(small))) * 1.4826 or 1.0
    peaks = (small == ndimage.maximum_filter(small, size=15)) & (small > np.median(small) + 5 * spread)
    # Not at the edges: a sky brightening to one side leaves a row of false ones there (28 December 2026: the lights flashed for cloud).
    return int(peaks[4:-4, 4:-4].sum())


class SkyCamera:
    """The Reolink mapping the cloud while the watch runs (the owner, 20
    December 2026): skycam.py's own watch beside this one, which says its
    looks here and puts the camera back on "telescope" when it is stopped.
    Not started where the camera has not been calibrated, and it ends by
    itself, saying why, when another skycam.py or the stream has the camera.
    It decides nothing here: the telescope's own stars do."""

    def __init__(self, say=print):
        self.say, self.child = say, None

    def __enter__(self):
        import subprocess
        import skycam
        if skycam.calibration() is not None:
            self.child = subprocess.Popen([sys.executable, str(Path(__file__).with_name("skycam.py")), "watch"])
        return self

    def __exit__(self, *_):
        import subprocess
        if self.child is None:
            return
        self.child.terminate()
        try:
            self.child.wait(timeout=40)       # it turns the camera back first
        except subprocess.TimeoutExpired:
            self.child.kill()
            self.say("security camera: its watch did not end by itself, and may still be on the sky "
                     "(./ty gearcam preset list, then goto)", flush=True)


def _stopped(number, frame):
    raise SystemExit(143)


def main():
    # Stopped from outside (./ty jobs --stop): end by the way that puts the
    # filter and the security camera back.
    signal.signal(signal.SIGTERM, _stopped)
    # Each line out as it is printed, so a log being tailed (a run left in
    # the background) shows progress, not nothing until the end
    # (18 November 2026: a guiding calibration's log stayed empty for 5 min).
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--until", default=time.strftime("%H:%M", time.localtime(time.time() + PATIENCE_H * 3600)),
                    help=f"give up at this time (HH:MM); without it, {PATIENCE_H} hours from now")
    ap.add_argument("--every", type=float, default=60, help="seconds between frames")
    ap.add_argument("--exposure", type=float, default=2.0)
    ap.add_argument("--guide-check", action="store_true",
                    help="count a clearing only when the guide camera finds a star too")
    ap.add_argument("--flash", metavar="ROOM", help="on a clearing, pulse this Hue room's lights")
    args = ap.parse_args()
    # Exit 1 when the deadline passes with no stars, so `skywatch && alert`
    # summons nobody for cloud (9 November 2026: it flashed at once).
    clear = watch(args.until, args.every, args.exposure, args.guide_check)
    if clear and args.flash:
        import alert
        alert.flash(args.flash)
    sys.exit(0 if clear else 1)


def guide_sees_star(seconds=2.0, gain=400):
    """Whether the guide camera finds a guide star now (guider.find_star),
    and why not. While PHD2 runs with its equipment connected the camera is
    PHD2's: a star counts only when PHD2 has just measured one."""
    import guider
    import phd2
    held, seen, why = phd2.star_now()
    if held:
        return bool(seen), why
    from guidecam import GUIDE_SIZE, GUIDE_SPEED, GuideCamera
    with GuideCamera(role="skywatch", size=GUIDE_SIZE, speed=GUIDE_SPEED) as cam:
        for _ in range(2):
            star, why = guider.find_star(cam.frame(seconds, gain))
            if star is not None:
                return True, f"SNR {star.snr:.0f}"
    return False, why


def _wheel(*args):
    import subprocess
    return subprocess.run([sys.executable, str(Path(__file__).with_name("sxwheel.py")), *args],
                          capture_output=True, text=True)


FILTER_SURE = [True]   # False while the wheel would not turn to L: a low count may be the filter


def clear_filter(say=print):
    """With the filter wheel in the light path, L in front of the camera, and
    the filter that was there (to put back when the gap is found), or None.
    The stars are counted in the filter that passes the most light. 12
    November 2026: a run left Ha in, and from 21:45 to 03:42 the watch
    counted 0 to 4 stars through it; turned to L, the same sky gave 86. A
    wheel that will not turn is said and the watch goes on (its counts are
    then low)."""
    import filters
    import sxwheel
    if not filters.wheel_in_train():
        return None
    was = sxwheel.confirmed(say=lambda *_: None)
    turned = _wheel("move", "L")
    FILTER_SURE[0] = turned.returncode == 0
    say("filter: L in the light path" + (f" ({was[1]} put back when the sky clears)" if was and was[1] != "L"
                                          else "") if turned.returncode == 0 else
        f"filter: the wheel did not turn to L ({turned.stdout.strip()} {turned.stderr.strip()}): "
        "star counts through another filter read low", flush=True)
    return was if was and was[1] != "L" and turned.returncode == 0 else None


def restore_filter(was, say=print):
    """The observing filter back in once the gap is found, so the run or
    test that follows starts in its own filter."""
    if not was:
        return
    turned = _wheel("move", str(was[0]))
    say(f"filter: {was[1]} back in the light path" if turned.returncode == 0 else
        f"filter: the wheel did not turn back to {was[1]} ({turned.stdout.strip()} {turned.stderr.strip()})",
        flush=True)


@activity.during("Watching for stars", "a {exposure:g} s frame every {every:g} s until {until}")
def watch(until, every, exposure, guide_check=False):
    """Frames until stars show or `until` comes, with "Watching for stars"
    on the status page meanwhile."""
    hour, minute = (int(x) for x in until.split(":"))
    end = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    if end <= datetime.now() - timedelta(hours=12):
        end += timedelta(days=1)   # 02:00 asked at 20:55 is tonight's, not this morning's
    elif end <= datetime.now():
        # Just gone (a retry at 02:00:30 of a watch until 02:00): the
        # deadline is over, never tomorrow's 02:00.
        print(f"The deadline {until} has passed: not watching.", flush=True)
        return False
    import mount
    why = mount.not_on_sky()
    if why:
        # A house or tree is not cloud (21 December 2026: 20 minutes of frames
        # of the house, read as a sky without stars).
        print(f"Not watching: {why}", flush=True)
        return False
    was = clear_filter()
    try:
        with SkyCamera():
            return _watch(end, every, exposure, guide_check)
    finally:
        # The observing filter back in however the watch ends (stars, the
        # deadline, an error): restore_filter says if the wheel will not.
        restore_filter(was)


def _watch(end, every, exposure, guide_check):
    streak, looked, stars = 0, None, None    # looked: when the cloud data was last printed
    with Camera() as cam:
        while datetime.now() < end:
            started = time.monotonic()
            mosaic, header = cam.frame(exposure)
            lum = luminance(mosaic)
            stars = count_stars(lum)
            blurred = blurred_stars(lum) if stars < ENOUGH_STARS else 0
            publish(mosaic, kind="sky check", detail=f"{exposure:g} s")
            print(f"{datetime.now():%H:%M:%S}  {stars} stars, sky level "
                  f"{np.median(mosaic):.0f}" + (f"; {blurred} blurred stars: OUT OF FOCUS, the sky clear"
                                                if blurred >= BLURRED_ENOUGH else ""), flush=True)
            if blurred >= BLURRED_ENOUGH:
                stars = max(stars, ENOUGH_STARS)    # a clear sky, whatever the focus
            import clouds
            clouds.note_seen("camera", "clear", clouds.clear_from_stars(stars, FILTER_SURE[0]),   # for --scores
                             f"{stars} stars", stars=stars, exposure_s=exposure, filter_sure=FILTER_SURE[0])
            streak = streak + 1 if stars >= ENOUGH_STARS else 0
            if stars < ENOUGH_STARS and (looked is None or time.monotonic() - looked > 1800):
                cloud_data(stars)
                looked = time.monotonic()
            if streak >= 2 and guide_check:
                seen, why = guide_sees_star()
                print(f"{datetime.now():%H:%M:%S}  guide camera: "
                      + ("star found, " + why if seen else f"no star ({why}): thin cloud, or the guide "
                         "camera's focus or exposure; watching on"), flush=True)
                if not seen:
                    cloud_data(stars, guide="no star")
                    streak = 0
            if streak >= 2:
                print(f"STARS VISIBLE: frame saved as {save(mosaic, header)}", flush=True)
                print(GO_NOW, flush=True)       # the filter goes back in as watch() returns
                return True
            _pause(started, every)
    print("No clear sky before the deadline.", flush=True)
    cloud_data(stars)
    return False


def _pause(started, every, sleep=time.sleep, clock=time.monotonic):
    """Until the next frame is due: sooner while the security camera sees the sky opening. It only hurries the look;
    the telescope's own stars still decide."""
    while (left := every - (clock() - started)) > 0:
        try:
            import skycam
            if clock() - started >= OPENING_S and skycam.opening():
                return
        except Exception:      # noqa: BLE001 - extra evidence only
            pass
        sleep(min(left, 5))


def cloud_data(stars=None, guide=None):
    """The satellite and the airports, printed when the camera sees no stars
    (at the first such frame, every half hour after, and at the deadline):
    10 November 2026, the cloud data is the first thing to look at."""
    try:
        import clouds
        context = {"skywatch_stars": stars, **({"guide": guide} if guide else {})}
        print(f"{datetime.now():%H:%M:%S}  {clouds.evidence_words(clouds.evidence(context=context))}", flush=True)
    except Exception as problem:     # noqa: BLE001 - the watch goes on without it
        print(f"{datetime.now():%H:%M:%S}  no cloud data: {problem}", flush=True)


if __name__ == "__main__":
    main()
