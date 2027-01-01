#!/usr/bin/env python3
"""Focusing aid you can use without looking at a screen.

    ./ty focus                 on stars: a click and a tone for every frame measured
    ./ty focus --quiet         no sound; the readings are printed and shown
    ./ty focus --tones         the click and rising tone for each reading, in place of
                               the spoken number, which is the default
    ./ty focus --field         first slew to a rich star field (the Double
                               Cluster first; a bright star when none is up)
                               (this MOVES the telescope)
    ./ty focus --field --dry-run   say which field; nothing moves
    ./ty focus --scene         on rooftops or trees, in daylight
    ./ty focus --check         how sharp the stars are now, against the usual best; nothing turns
    ./ty focus --auto          with a motor focuser: it focuses by itself from wherever it
                               is (turns the focuser; the mount stays still)
    ./ty focus --hand          the spoken aid on a rig with a motor focuser, for a hand on
                               the knob; without one, plain ./ty focus is the aid

Turn the focuser and listen. Each frame, once it has been measured, gives a
click and then a tone: the click says "that turn has been seen", and the
tone is higher the better the focus. Two clicks and no tone is a reading
too uncertain to judge; a low buzz is no star at all. Words are kept for
changes: "Level two", "Level three. Fine focus", "Minimum passed. Reverse
slightly", "Best focus", "Focus good. Hold", "Stars lost".

It works in three levels and moves between them by itself:

    1 coarse   quick binned frames, each judged alone; a star far out of
               focus is measured as the one big ring it makes
    2 stars    quick binned frames, many stars at once, two readings averaged
    3 fine     the full sensor, many stars at once, steadied over three
               readings, changes judged against the air's own shimmering

The size it measures is the half-flux radius (HFR): the radius holding half
of a star's light, in pixels of the full-size picture, whatever the camera
was binned by. Smaller is sharper; about 2 is good focus on a 150P with the
183C. "Focus good" is said only on level 3, after the readings have gone
through their lowest and come back to stay on it.

Runs for 15 minutes (Ctrl+C to stop sooner); the web page shows the picture.
"""
import argparse
import contextlib
import json
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
import wave

import activity
import config
import records

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

import host
import filepaths
import interface
import snap
import stacking
from camera import PORT, WHITE, Camera, luminance
from indi import IndiError


def let_go(cam):
    """A cooled camera this command opened itself warmed slowly before it
    closes (shoot.warm, bounded and never raising); one lent by a session in
    this process stays cold for its owner, and the keeper's (camera.Kept)
    warms only at the night's end."""
    import camera as camera_module
    if isinstance(cam, camera_module.Lent):
        return
    import shoot
    shoot.warm(cam)


@contextlib.contextmanager
def focusing_camera(port, gain):
    """Camera(port, gain), let go with its warm-up (let_go)."""
    with Camera(port, gain) as cam:
        try:
            yield cam
        finally:
            let_go(cam)

ROOT = config.ROOT
PREVIEW = config.DATA / "web" / "latest.jpg"
# The newest reading taken on many stars, kept so the status tools can say
# how good focus was.
FOCUS_FILE = config.camera_folder() / "cache" / "focus.json"       # each camera its own
# The newest frame's reading whatever it was (a ring, one star, nothing),
# for the Focus screen; every frame of the last run, with its timing; and
# one line for each run that reached "Focus good".
LIVE_FILE = config.DATA / "cache" / "focus_live.json"
FRAMES_FILE = config.DATA / "cache" / "focus_frames.jsonl"
RUNS_FILE = config.camera_folder() / "cache" / "focus_runs.jsonl"
STARTED = None     # when this focus command started (main), so a run's record says how long it took


def took():
    """{"seconds": ...} since this focus command started, or {} when it was
    not started as one."""
    return {"seconds": round(time.time() - STARTED, 1)} if STARTED else {}
# Every motor focus: when, the filter, the focuser's thermistor, where the
# drawtube ended (focuser.position(), from its kept zero) and how sharp, so
# focus can be set against the temperature through a night and across nights
# (19 November 2026: focus crept outward about 6 half-steps a minute).
FOCUS_LOG = filepaths.focus_log()
SOUNDS = config.DATA / "cache" / "sounds"
CROP = 300          # half-width in pixels of the box shown around the star
MIN_EXPOSURE, MAX_EXPOSURE = 0.001, 2.0

LEVELS = {1: "coarse", 2: "stars", 3: "fine"}
SMOOTH = {1: 1, 2: 2, 3: 3}             # readings each level steadies over
PERCENT = {1: 10.0, 2: 6.0, 3: 4.0}     # the smallest change each level calls a change
ENOUGH = 10         # stars in the middle of a full-size frame that make the rest not worth measuring
SURE = 3            # readings in a row that settle a change of level
HOLD = 5            # readings that must stay on the best before "Focus good"
# Half-flux radius at good focus, in arcseconds: HFR 2 on the 150P with the
# 183C. A starting figure only. Once runs have ended on "Focus good", what
# they reached is used instead (usual_best()).
USUAL_BEST = 2.6


def arcsec_per_pixel():
    """Arcseconds of sky across one pixel of the full-size brightness
    picture, the pixel every HFR here is given in: two of the sensor's."""
    equipment = config.hardware()
    return config.scale(equipment, 2)      # the camera in use through its train


def last_focused():
    """When focus was last set or measured good, from either way of doing
    it: the hand aid's reading (FOCUS_FILE) or a motor run or check
    (RUNS_FILE). None if never."""
    times = []
    if FOCUS_FILE.exists():
        try:
            times.append(float(json.loads(FOCUS_FILE.read_text(encoding="utf-8")).get("saved", 0)))
        except (ValueError, OSError):
            pass
    for run in records.lines(RUNS_FILE):
        try:
            times.append(float(run["saved"]))
        except (ValueError, KeyError):
            pass
    return max(times) if times else None


def usual_best():
    """The HFR, in arcseconds, that good focus reads on our own check: the
    middle one of the last five checks made straight after Ekos focused; with
    none, of the last five hand runs that reached "Focus good"; else the
    starting figure. Never Ekos's own figures, which it measures another way:
    the same stars read 1.5" to it and 2.7" to the check, so every good focus
    was called soft (26 December 2026)."""
    after, by_hand = [], []
    for run in records.lines(RUNS_FILE):
        try:
            if run.get("after_focus"):
                after.append(float(run["checked_arcsec"]))
            elif run.get("engine") != "ekos":
                by_hand.append(float(run["best_arcsec"]))
        except (ValueError, KeyError, TypeError):
            pass
    reached = after or by_hand
    # Coarse pixels: no star reads under about one of them, however sharp (the pretend camera's 7" ones, 1 January 2027).
    return float(np.median(reached[-5:])) if reached else max(USUAL_BEST, 1.2 * arcsec_per_pixel())


def measure(lum):
    """(x, y, diameter in pixels) of the brightest star, or None. Works for a
    sharp star and for the wide, faint ring of a badly defocused one."""
    # Average 4x4 blocks and smooth, so a faint ring adds up to a clear blob.
    rows, cols = lum.shape[0] // 4 * 4, lum.shape[1] // 4 * 4
    small = lum[:rows, :cols].reshape(rows // 4, 4, cols // 4, 4).mean(axis=(1, 3))
    small = ndimage.median_filter(small, 3)
    small = small - ndimage.uniform_filter(small, 100)  # take out the sky gradient
    smooth = ndimage.gaussian_filter(small, 4)
    noise = 1.4826 * float(np.median(np.abs(smooth - np.median(smooth))))
    peak = float(smooth.max())
    if peak < 6 * max(noise, 1e-6):
        return None
    y, x = np.unravel_index(np.argmax(smooth), smooth.shape)
    # Size from the light around that spot only, so noise elsewhere in the
    # frame cannot join in: twice the average distance of the light from its
    # centre. For a ring that is its diameter; it shrinks steadily to focus.
    reach = 70
    for _ in range(2):  # second pass re-centres on the ring's middle
        y0, x0 = max(int(y) - reach, 0), max(int(x) - reach, 0)
        box = np.clip(smooth[y0:y0 + 2 * reach, x0:x0 + 2 * reach] - 0.3 * peak, 0, None)
        by, bx = ndimage.center_of_mass(box)
        y, x = y0 + by, x0 + bx
    yy, xx = np.indices(box.shape)
    diameter = 4.0 * 2 * float((box * np.hypot(yy - by, xx - bx)).sum() / box.sum())
    cy, cx = 4 * y + 2, 4 * x + 2
    if diameter <= 40:
        # Nearly in focus: measure finely on the full-size pixels instead,
        # as the diameter holding half the star's light.
        y0, x0 = int(max(cy - 24, 0)), int(max(cx - 24, 0))
        box = lum[y0:y0 + 48, x0:x0 + 48] - np.median(lum[y0:y0 + 48, x0:x0 + 48])
        box = np.clip(box, 0, None)
        if box.sum() > 0:
            by, bx = ndimage.center_of_mass(box)
            yy, xx = np.indices(box.shape)
            diameter = 2 * float((box * np.hypot(yy - by, xx - bx)).sum() / box.sum())
    return cx, cy, float(diameter)


def half_flux_radius(lum, x, y, reach):
    """Radius in pixels holding half of one star's light, or None if the star
    is too close to the edge."""
    x0, y0 = int(round(x)), int(round(y))
    if not (reach <= x0 < lum.shape[1] - reach and reach <= y0 < lum.shape[0] - reach):
        return None
    box = lum[y0 - reach:y0 + reach + 1, x0 - reach:x0 + reach + 1].astype(np.float32)
    yy, xx = np.indices(box.shape)
    distance = np.hypot(yy - (y - y0 + reach), xx - (x - x0 + reach))
    # The sky's level is taken from the rim of the box.
    box = box - np.median(box[distance > reach - 2])
    inside = distance <= reach - 2
    order = np.argsort(distance[inside])
    light = np.cumsum(np.clip(box[inside][order], 0, None))
    if light[-1] <= 0:
        return None
    return float(distance[inside][order][np.searchsorted(light, light[-1] / 2)])


# How far a star's light must stand above the grain of the sky to count. With
# the focuser far out there are no stars to find, only specks of grain, and
# they have radii too: on 6 October 2026 forty of them read 2.2 while every
# star was a ring a hundred pixels across. Those specks stood out by 2 at
# most; the faintest stars that measured truly stood out by 8.
STANDS_OUT = 8.0


ALONE = 5               # stars with no other near them, from which only those are measured


def measure_stars(lum, most=40):
    """(median half-flux radius, number of stars used) over the field's best
    stars, leaving out burnt-out ones; (None, 0) with fewer than two.

    Only stars within a third of the second brightest count. Out of focus
    the faint ones are rings sunk in the sky's grain, and their radii are
    the grain's: on 6 October 2026 forty of them read 3.2 and wandered while
    the two real stars in the field went from 7 to 11. A hot pixel, which
    has no radius at all, is left out too.

    A star with another's light inside its circle reads wide, so stars on
    their own are used where there are enough (1 January 2027: in the Double
    Cluster six bright stars beside burnt-out ones read 5.5 in perfect focus,
    and less as the focuser was turned away)."""
    stars = stacking.find_stars(lum, limit=120)
    sky = float(np.median(lum))
    grain = 1.4826 * float(np.median(np.abs(lum[::4, ::4] - sky))) or 1.0
    found = []
    for x, y, flux, fwhm, _ in stars:
        if lum[int(y), int(x)] >= 0.9 * 4 * WHITE:   # burnt out: its shape lies
            continue
        reach = int(np.clip(3 * fwhm, 8, 40))
        # A star's light against the grain of the sky it was measured in.
        if flux < STANDS_OUT * grain * np.sqrt(np.pi) * reach:
            continue
        radius = half_flux_radius(lum, x, y, reach=reach)
        if radius and radius >= 0.3:
            beside = any(0 < np.hypot(x2 - x, y2 - y) < 2 * reach and other > flux / 10 for x2, y2, other, *_ in stars)
            found.append((flux, radius, beside))
    alone = [(flux, radius) for flux, radius, beside in found if not beside]
    found = alone if len(alone) >= ALONE else [(flux, radius) for flux, radius, _ in found]
    if len(found) < 2:
        return None, len(found)
    least = sorted(flux for flux, _ in found)[-2] / 3
    radii = [radius for flux, radius in found if flux >= least][:most]
    return float(np.median(radii)), len(radii)


def middle(lum):
    """The middle of the frame, half its width and height: a quarter of the
    work to measure, and on the full sensor still plenty of stars."""
    h, w = lum.shape
    return lum[h // 4:h - h // 4, w // 4:w - w // 4]


class FocusTracker:
    """Turns a stream of focus readings into what the person at the focuser
    should hear. It holds the level (1 coarse, 2 stars, 3 fine), steadies
    the readings as that level asks, and calls a change a change only if it
    beats both a percentage and the readings' own scatter.

    Sizes are in pixels of the full-size picture. `usual` is the HFR good
    focus comes to on this telescope; level 3 begins at twice it."""

    def __init__(self, usual=2.0):
        self.usual, self.fine = usual, 2 * usual
        self.bests = {}                    # the best steadied reading of each level
        self.unsure = 0                    # readings in a row that could not be judged
        self._enter(1)

    def _enter(self, level, single=False):
        self.level = level
        self.single = single               # level 3 on one star: the field has no more
        self.raw, self.now, self.steady = [], None, None   # steady: the value at the last change
        self.falling = 0                   # improvements in a row
        self.passed = False                # gone through the minimum and out the far side
        self.bracketed = False             # ...at some time on this level, so the best is a real minimum
        self.good = False                  # "Focus good" has been said and still holds
        self.top = None                    # the size the lowest tone stands for
        self.multi = self.near = self.far = 0

    @property
    def best(self):
        return self.bests.get(self.level)

    @property
    def state(self):
        if self.unsure >= SURE:
            return "lost"
        return "good" if self.good else "passed" if self.passed else "seeking"

    def scatter(self):
        """How much single readings jitter with nothing being changed. Taken
        from how far each reading sits from the line between its neighbours,
        so a steady rise or fall while the focuser is turned does not count.
        A focuser turned a little at a time bends that line at every turn,
        so when the usual step from one reading to the next says far less,
        it is believed instead: a turn made now and then does not add to it."""
        if len(self.raw) < 5:
            return 0.0
        recent = np.array(self.raw[-11:])
        bends = float(np.median(np.abs(recent[:-2] - 2 * recent[1:-1] + recent[2:]))) / np.sqrt(6)
        steps = float(np.median(np.abs(np.diff(recent)))) / np.sqrt(2)
        return 1.4826 * (steps if steps < bends / 2 else bends)

    def meter(self):
        """How far along this level the focus is, 0 to 1: what the tone's
        pitch and the screen's bar show. Each level has its own span, fixed
        when the level begins, so the same size always gives the same pitch
        and the ear has the whole range to work with at every stage."""
        if self.now is None:
            return None
        floor = min({1: self.top / 6, 2: self.fine, 3: 0.4 * self.fine}[self.level], 0.6 * self.top)
        return float(np.clip(np.log(self.top / self.now) / np.log(self.top / floor), 0, 1))

    def _threshold(self, around):
        return max(PERCENT[self.level] / 100 * around, 3 * self.scatter())

    def feed(self, value, stars=0):
        """Take a frame's reading: `value` is the size measured (None for
        nothing measurable), `stars` how many it was taken over (0: the one
        brightest star, or its ring). Returns what to do about it:
        {"sound": "tone", "double" or "buzz"; "meter": 0 to 1 for a tone's
        pitch; "say": words, or None; "trend": "settling", "improving",
        "worse", "steady", "uncertain" or "lost"}."""
        out = {"sound": "tone", "meter": None, "say": None, "trend": "steady"}
        wants_stars = self.level == 2 or (self.level == 3 and not self.single)
        if value is None or (wants_stars and not stars):
            # Nothing to judge. Three in a row and the search starts again.
            self.unsure += 1
            out.update(sound="buzz" if value is None else "double",
                       trend="lost" if value is None else "uncertain")
            if self.unsure == SURE:
                out["say"] = "Star lost." if self.level == 1 else "Stars lost. Level one."
                if self.level > 1:
                    self._enter(1)
            return out
        self.unsure = 0
        self.raw.append(value)
        now = self.now = float(np.median(self.raw[-SMOOTH[self.level]:]))
        if self.top is None:
            # Room above the first reading, for a turn made the wrong way.
            self.top = 1.5 * self.fine if self.level == 3 else 1.5 * now
        if len(self.raw) <= SMOOTH[self.level]:
            # Settle on a starting value before judging any change.
            self.steady = now
            self.bests[self.level] = min(now, self.best or now)
            out["trend"] = "settling"
        else:
            threshold = self._threshold(self.steady)
            if now < self.steady - threshold:
                self.steady, self.falling = now, self.falling + 1
                out["trend"] = "improving"
                if self.passed and now <= self.best + threshold:
                    self.passed = False
                    out["say"] = "Best focus."
                self.bests[self.level] = min(now, self.best)
            elif now > self.steady + threshold:
                came_down = self.falling >= 2
                self.steady, self.falling = now, 0
                out["trend"] = "worse"
                if self.good:
                    self.good = False
                    out["say"] = "Worse. Go back."
                if came_down and not self.passed and now > self.best + threshold:
                    self.passed = self.bracketed = True
                    out["say"] = "Minimum passed. Reverse slightly."
            if (self.level == 3 and self.bracketed and not self.good and len(self.raw) >= HOLD
                    and max(self.raw[-HOLD:]) <= self.best + self._threshold(self.best)):
                # Through the minimum, back, and the readings have stayed on it.
                self.good, self.passed, self.falling = True, False, 0
                out["say"] = "Focus good. Hold."
        out["meter"] = self.meter()
        return self._move(stars, out)

    def _move(self, stars, out):
        """Change level when three readings in a row call for it."""
        self.multi = self.multi + 1 if stars else 0
        self.near = self.near + 1 if self.now <= self.fine else 0
        self.far = self.far + 1 if self.now > 1.5 * self.fine else 0
        if self.level < 3 and self.near >= SURE:
            self._enter(3, single=self.multi < SURE)
            out["say"] = "Level three. Fine focus."
        elif self.level == 1 and self.multi >= SURE:
            self._enter(2)
            out["say"] = "Level two."
        elif self.level == 3 and self.far >= SURE:
            self._enter(1 if self.single else 2)
            out["say"] = f"Level {'one' if self.level == 1 else 'two'}."
        return out


# --- sounds ---------------------------------------------------------------------
#
# One short sound for each frame measured, at the same loudness whatever it
# says: loudness that changed with the reading would be heard as a change of
# pitch. The pitch runs from LOW to HIGH in equal musical steps, because the
# ear hears pitch by ratio: a semitone is the same step at 300 Hz as at 1200.

RATE = 22050                       # samples a second
LOW, HIGH, STEPS = 250.0, 1600.0, 32     # hertz; 32 semitones between them


def pitch(fraction):
    """The tone, in hertz, for a meter reading from 0 (poor) to 1 (good)."""
    return LOW * (HIGH / LOW) ** (round(STEPS * float(np.clip(fraction, 0, 1))) / STEPS)


def _click():
    t = np.arange(int(0.006 * RATE)) / RATE
    return np.sin(2 * np.pi * 2500 * t) * np.exp(-t / 0.0012)


def _note(hertz, seconds, square=False):
    t = np.arange(int(seconds * RATE)) / RATE
    wave_ = np.sin(2 * np.pi * hertz * t)
    if square:
        wave_ = np.clip(3 * wave_, -1, 1)
    ramp = np.minimum(1, np.minimum(t, seconds - t) / 0.008)    # no thump at either end
    return wave_ * ramp


def waveform(kind, hertz=None):
    """The samples, -1 to 1, of one of the aid's sounds: "tone" (a click,
    then the pitch), "double" (two clicks) or "buzz"."""
    quiet = lambda seconds: np.zeros(int(seconds * RATE))
    if kind == "tone":
        parts = [_click(), quiet(0.03), _note(hertz, 0.16)]
    elif kind == "double":
        parts = [_click(), quiet(0.09), _click()]
    else:
        parts = [_note(110, 0.25, square=True)]
    return np.concatenate([quiet(0.01)] + parts)


def sound(kind, fraction=None):
    """Play one of the aid's sounds without waiting for it. Each is written
    once as a small WAV file and played from there after that."""
    hertz = pitch(fraction) if kind == "tone" else None
    path = SOUNDS / (f"tone-{hertz:.0f}.wav" if hertz else f"{kind}.wav")
    if not path.exists():
        SOUNDS.mkdir(parents=True, exist_ok=True)
        samples = (0.5 * 32767 * waveform(kind, hertz)).astype("<i2")
        partial = path.with_suffix(".part")
        with wave.open(str(partial), "wb") as out:
            out.setnchannels(1)
            out.setsampwidth(2)
            out.setframerate(RATE)
            out.writeframes(samples.tobytes())
        partial.replace(path)
    return host.play(path)


def sharpness(lum):
    """Edge strength relative to brightness; peaks at best focus."""
    gx, gy = np.diff(lum, axis=1), np.diff(lum, axis=0)
    return 1e4 * float((gx ** 2).mean() + (gy ** 2).mean()) / max(float(lum.mean()) ** 2, 1.0)


def say(words):
    """Speak through the laptop's speaker without holding up the next frame."""
    host.speak(words)


def annotate(image, text, colour=(255, 220, 90)):
    """Write `text` across the top of the picture, the letters made smaller
    until the whole line fits: a reading cut off at the edge is no use."""
    draw = ImageDraw.Draw(image)
    text = " ".join(text.split())
    size = 30
    font = ImageFont.load_default(size=size)
    while size > 12 and draw.textlength(text, font=font) > image.width - 20:
        size -= 2
        font = ImageFont.load_default(size=size)
    draw.rectangle([0, 0, image.width, 60], fill=(0, 0, 0))
    draw.text((10, 30 - size // 2 - 3), text, fill=colour, font=font)
    return image


def keep(path, data):
    """Write a small JSON file whole, so nothing reads half of one."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial, text = path.with_suffix(".part"), json.dumps(data)
    partial.write_text(text, encoding="utf-8")
    try:
        partial.replace(path)
    except OSError:
        # Windows, while something has the old one open to read.
        path.write_text(text, encoding="utf-8")
        partial.unlink(missing_ok=True)


def ahead(cam, exposure):
    """Start an exposure on a thread of its own and return where its result
    will be put: (mosaic, binning, when it began, when it landed), or the
    exception that stopped it. The camera is then exposing the next frame
    while this one is measured, sounded and drawn."""
    result = queue.Queue(1)

    def take():
        try:
            began = time.perf_counter()
            mosaic, _ = cam.frame(exposure)
            result.put((mosaic, getattr(cam, "binning", 1), began, time.perf_counter()))
        except BaseException as problem:    # a refusal or SystemExit too: main() must hear of it
            result.put(problem)
    threading.Thread(target=take, daemon=True).start()
    return result


def collect(result):
    """Wait for what ahead() puts there. In short waits, so Ctrl+C is not held up."""
    while True:
        try:
            return result.get(timeout=0.2)
        except queue.Empty:
            pass


# Bright stars with many fainter ones round them, in or beside the Milky Way
# and spread round the sky so that one is always well up: the meter is steady
# on thirty stars and jumps about on four. On 6 October 2026 it was used on
# the field of M31, which has few, and read anything from 5 to 15 with the
# focuser still; beside Vega and Deneb it had held to a tenth or two.
FIELDS = ("Deneb", "Vega", "Altair", "Mirfak", "Capella", "Betelgeuse", "Procyon")
HIGH_ENOUGH = 40.0   # degrees up: lower down the air blurs the stars itself
ROOM = 5.0           # degrees to keep above anything known to be in the way


def field(site, skyline, west=None, placed=None):
    """The best placed field to focus on, as (name, plan), or (None, why):
    one of polaralign's rich star fields (the Double Cluster leads them)
    when any is well up and clear, else one of the bright stars in FIELDS
    (the person, 19 November 2026: the cluster first, bright stars when it
    fails). The rich fields in their own order, the bright stars highest
    first; within each, one on the side of the meridian
    the tube is already on (`west`) is taken first if it is high enough, so
    that the tube need not swing over the pole and back. `skyline` is
    config's [horizon]; `placed` can stand in for mount.plan_goto."""
    import horizon
    import mount
    import polaralign
    placed = placed or mount.plan_goto
    choices = []
    for name in polaralign.RICH_FIELDS + list(FIELDS):
        rich = name in polaralign.RICH_FIELDS
        try:
            plan = placed(name, site)
        except interface.Refusal as refusal:
            if refusal.code_name == "MOTION_LOCKED":
                raise
            continue
        altitude = plan["altitude_deg"]
        hour_angle, dec = plan["hour_angle_hours"] * 15, plan["dec_deg"]
        if altitude < HIGH_ENOUGH or altitude < horizon.in_the_way(skyline, bearing(hour_angle, dec, site)) + ROOM:
            continue
        same_side = west is not None and (plan["pier_side"] == "west") == west
        # Rich fields in polaralign's order (the Double Cluster first), bright
        # stars by height.
        order = -polaralign.RICH_FIELDS.index(name) if rich else altitude
        choices.append((rich, same_side, order, name, plan))
    if not choices:
        return None, "None of the star fields it focuses on is well up and clear just now."
    _, _, _, name, plan = max(choices)
    return name, plan


def say_where(file=sys.stdout):
    """Say where to focus before anything is measured: field()'s choice, a
    rich star field with the Double Cluster first, a bright star only when
    none is well up. 19 November 2026: a focus run began on Vega's sparse
    field, and the person asked why it was not on the Double Cluster.
    Reads only: nothing moves; any failure just leaves the line out."""
    try:
        cfg = config.load()
        name, plan = field(cfg["site"], cfg.get("horizon", {}))
    except Exception:            # noqa: BLE001 - advice only, never a reason not to focus
        return
    if not name:
        print(f"Focus on a rich star field such as the Double Cluster (NGC 869): {plan}", file=file, flush=True)
        return
    print(f"Best field for focusing now, wherever the telescope points: {name}, {plan['altitude_deg']:.0f}° up: a rich star field first (the Double Cluster "
          f"leads), a bright star only when none is well up. Point there first: ./ty mount goto \"{name}\" "
          "--solve", file=file, flush=True)


def bearing(hour_angle, dec, site):
    """Compass bearing in degrees of a place in the sky, from the garden."""
    import polaralign
    return polaralign.to_altaz(polaralign.vector(hour_angle, dec), site["latitude"])[1] % 360


def go_to_field(dry_run=False):
    """Slew to the star field() chooses. Returns its name."""
    import mount
    cfg = config.load()
    site = cfg["site"]
    scope = None if dry_run else mount.Mount()
    west = scope.west() if scope else None
    name, plan = field(site, cfg.get("horizon", {}), west)
    if not name:
        raise interface.Refusal("INVALID_REQUEST", plan)
    note = f"{name}, {plan['altitude_deg']:.0f}° up ({plan['side_note']})"
    if dry_run:
        print(f"Would move the mount: to {note}, to focus on.")
        return name
    print(f"Going to {note} to focus on.", flush=True)
    scope.goto_target(name, site)
    time.sleep(min(mount.SETTLE, 5))
    return name


# What is left of our own motor focusing since Ekos took it over (18 December
# 2026): --check's frames, and the slack filters.py takes up when it applies a
# kept filter offset. Positions here are the old half-steps (4096 to a turn).
MOTOR_EXPOSURE, MOTOR_GAIN = 1.0, 1500
STEP = 64               # half-steps a sweep step, kept for the focuser file's old records
BACKLASH = 32           # half-steps of slack to overshoot where none is kept: the
                        # NEMA 17's measured 4 on the bench (16 November 2026) eight times over, for the
                        # drawtube's load; the 256 before was the 28BYJ-48's
SETTLE_S = 1.0          # seconds after a move before a frame, for the tube to stop shaking
MOTOR_TRAVEL = 8192     # the furthest a run goes from where it started, either way (two turns)
FOCUSER_FILE = config.DATA / "cache" / "focuser.json"
SLOW_FRAME_S = 15       # a frame not come this long after its exposure is said to be late, then every 30 s


class OutOfReach(Exception):
    """A focus run would go further than MOTOR_TRAVEL, or the focuser's
    travel setting, from where it started."""




# What a focus run is doing, as one small file for the live stream
# (onair.focus_stream_state): its stage, every reading with where the
# focuser was, the fit, and how it ended. Before 22 October 2026 a motor run
# left only lines of log, and the stream could show nothing of a focus run.
# The brightest star's square, at the start and now, is kept beside it.
STREAM_FILE = filepaths.FOCUS_STREAM
STAR_START = STREAM_FILE.with_name("focus_star_start.png")
STAR_NOW = STREAM_FILE.with_name("focus_star_now.png")
STAGES = {"check": ["measure"],
          "focus": ["measure", "sweep", "fit", "verify"],
          "sweep": ["measure", "sweep", "fit"],
          "auto": ["finding stars", "coming to focus", "curve", "to the best", "done"],
          "find": ["searching"]}


def star_square(lum, least=12, most=60):
    """The brightest star (or its doughnut) in a square around it, stretched
    to 8 bits, or None when there is no star."""
    found = measure(lum)
    if found is None:
        return None
    x, y, diameter = found
    half = int(np.clip(0.8 * diameter, least, most))
    x0, y0 = max(int(x) - half, 0), max(int(y) - half, 0)
    box = np.asarray(lum[y0:y0 + 2 * half, x0:x0 + 2 * half], dtype=np.float32)
    if box.size == 0:
        return None
    lo, hi = np.percentile(box, (5, 99.8))
    scaled = np.clip((box - lo) / max(float(hi - lo), 1e-6), 0, 1)
    return Image.fromarray((255 * np.sqrt(scaled)).astype(np.uint8))


class Broadcast:
    """A focus run's STREAM_FILE, kept up to date as it goes. Never raises:
    a stream file not written is not worth a focus run failing over. With
    `path` None nothing is written (a run whose caller keeps no file)."""

    def __init__(self, kind, usual, path="stream", picture=None, clock=time.time):
        self.path = STREAM_FILE if path == "stream" else path       # looked up now, not when defined
        self.picture, self.clock = picture, clock
        now = clock()
        self.state = {"kind": kind, "camera": config.camera_name(), "steps": STAGES.get(kind, []), "stage": STAGES.get(kind, [None])[0],
                      "usual_hfr": round(usual, 2) if usual else None, "start_hfr": None, "hfr": None,
                      "best_hfr": None, "best_at": None, "at": 0, "position": None, "positions": None,
                      "readings": [], "fit": None, "outcome": None, "words": None, "pid": os.getpid(),
                      "started": now, "updated": now, "ended": None}
        self.started_star = False
        self.write()

    def write(self):
        if self.path is None:
            return
        try:
            import records
            self.state["updated"] = self.clock()
            self.path.parent.mkdir(parents=True, exist_ok=True)
            records.write(self.path, self.state, indent=None)
        except Exception:
            pass

    def stage(self, name, position=None, positions=None):
        self.state.update(stage=name, position=position, positions=positions)
        self.write()

    def reading(self, at, hfr, doing=None, ring=None):
        """One measurement: where the focuser was (half-steps from the
        start) and the HFR there (None for none), or the doughnuts' size."""
        s = self.state
        s["at"] = at
        s["readings"] = (s["readings"] + [{"at": at, "hfr": hfr, "doing": doing, "ring": ring and round(ring)}])[-80:]
        if hfr is not None:
            s["hfr"] = hfr
            if s["start_hfr"] is None:
                s["start_hfr"] = hfr
            if s["best_hfr"] is None or hfr < s["best_hfr"]:
                s["best_hfr"], s["best_at"] = hfr, at
        self.star()
        self.write()

    def star(self):
        """The brightest star now, and at the start, as small pictures."""
        if self.path is None or self.picture is None:
            return
        import warnings
        try:
            lum = self.picture()
            with warnings.catch_warnings():
                warnings.simplefilter("ignore", RuntimeWarning)      # a blank frame has no star to find
                square = star_square(lum) if lum is not None else None
            if square is None:
                return
            for path in ([STAR_NOW] if self.started_star else [STAR_START, STAR_NOW]):
                partial = path.with_suffix(".part.png")
                square.save(partial)
                partial.replace(path)
            self.started_star = True
        except Exception:
            pass

    def fitted(self, fit):
        if fit:
            self.state["fit"] = {k: (round(v, 2) if isinstance(v, float) else v) for k, v in fit.items()
                                 if k in ("ok", "focus", "hfr", "r2", "reason")}
        self.write()

    def done(self, outcome, words, **extra):
        """How the run ended: "complete", "unmeasured" (complete, but no stars
        where it ended), "left_alone" or "passed" (good as
        it was), "soft" (a check that found it worth focusing), "rejected"
        (no curve fitted), "returned" (the fitted focus was no better), "found"
        or "not_found" (the search for stars), or "failed"."""
        self.state.update(outcome=outcome, words=words, ended=self.clock(), **extra)
        self.write()


def progress(line):
    """One line of a focus run, the time at its front, out at once: a log
    being watched, or read for a progress report, shows it the moment it
    happens, not when the run ends. On 21 October 2026 a run's log stayed
    empty for four minutes while the camera hung, then ended in a traceback."""
    print(f"{time.strftime('%H:%M:%S')} {line}", flush=True)


class Watched:
    """The camera, each frame watched: one still not come SLOW_FRAME_S after
    its exposure is said to be late while it is waited for, and `since` says
    when the frame being waited for was asked for, for when it never comes."""

    def __init__(self, cam, seconds):
        self.cam, self.seconds, self.since = cam, seconds, None

    def waited(self):
        return time.monotonic() - self.since if self.since is not None else 0.0

    def frame(self):
        self.since, done = time.monotonic(), threading.Event()

        def watch():
            wait = self.seconds + SLOW_FRAME_S
            while not done.wait(wait):
                progress(f"no picture from the camera after {self.waited():.0f} s (a frame is "
                         f"{self.seconds:g} s): still waiting")
                wait = 30
        threading.Thread(target=watch, daemon=True).start()
        try:
            got = self.cam.frame(self.seconds)
        finally:
            done.set()
        self.since = None
        return got


def hung(problem, frames, moved=None):
    """A camera that stopped answering, as one plain line that ends the run
    (a refusal, so no traceback): how long it was waited for, how to restart
    it, and, with `moved`, where the focuser was left."""
    if frames is not None and frames.since is not None:
        what = f"the camera sent no picture for {frames.waited():.0f} s: it has hung"
    else:
        what = f"the camera did not answer ({problem})"
    where = ("" if moved is None else " The focuser has not moved." if not moved else
             f" The focuser is where it was: {moved:+d} half-steps from the start.")
    return interface.Refusal("CAMERA_NOT_CONNECTED", f"{time.strftime('%H:%M:%S')} {what}; "
                             f"./ty camera_setup restarts it.{where}")


def focuser_settings():
    """The focuser's measured step and backlash (half-steps), or the
    defaults where they have not been measured."""
    kept = {}
    try:
        kept = json.loads(FOCUSER_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    return {"step": int(kept.get("step") or STEP), "backlash": int(kept.get("backlash") or BACKLASH),
            "step_measured": bool(kept.get("step")), "backlash_measured": bool(kept.get("backlash"))}


def last_star_focus(path=None):
    """The newest FOCUS_LOG line whose end was measured (ended_hfr), or None.
    A run whose last look found no stars is logged for the record but is no
    reference: an earlier best is not focus now (17 December 2026)."""
    try:
        lines = (path or FOCUS_LOG).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for raw in reversed(lines):
        try:
            line = json.loads(raw)
        except ValueError:
            continue
        if "ended_hfr" not in line or line["ended_hfr"] is not None:   # older lines had no field
            return line
    return None


GOOD_ENOUGH = 1.2    # within this of the usual best, focus is left as it is: readings of one focus differ by up to
                     # 17% (Ekos's five runs to 26 December 2026), and a run refocuses at the same 20% (refocus.WIDER)
# Past this many times the usual best, or no star measured at all, focus is
# not there whatever reported it: Ekos's "focused" at 16:55 on 21 December
# 2026 (HFR 1.45 on noise) was doughnuts 25 times the usual to our check.
# Seeing alone has made it 2.8 times (22:42 that night) with focus right.
FAR_OUT = 3.0


def verdict(hfr, usual, doughnut=None):
    """What a reading says about focus, against the usual best."""
    if hfr is None and doughnut:
        return f"doughnuts {doughnut} px across: stars in view, well out of focus"
    if hfr is None:
        return "no stars measured: cause not known yet (focus far out, pointing, cloud)"
    if hfr <= GOOD_ENOUGH * usual:
        return f"good: HFR {hfr:.2f}, against {usual:.2f} usually"
    return f"soft: HFR {hfr:.2f}, against {usual:.2f} usually ({hfr / usual:.1f} times): worth focusing"


def seen_good(hfr, scale, after_focus=False):
    """Note that focus was measured good just now, without being changed,
    so the patrol's readiness counts it. `after_focus`: it was made straight
    after a focus Ekos verified, so it is what usual_best() goes by; any
    other check does not move that."""
    try:
        RUNS_FILE.parent.mkdir(parents=True, exist_ok=True)
        with RUNS_FILE.open("a", encoding="utf-8") as log:
            log.write(json.dumps({"saved": time.time(), "checked_hfr": round(hfr, 2),
                                  "checked_arcsec": round(hfr * scale, 2),
                                  **({"after_focus": True} if after_focus else {}), **took()}) + "\n")
    except OSError:     # a note lost is not worth a check failing over
        pass


SOFT_FILE = config.camera_folder() / "cache" / "focus_soft.json"
CHECK_FILE = config.camera_folder() / "cache" / "focus_check.json"      # the last check's HFR: how wide Ekos sweeps
CHECK_FRESH_S = 600


def seen_soft(hfr, doughnut):
    """Note that a check found focus soft or no stars measured, so that
    readiness stops counting an earlier focus as good (21 December 2026: a
    focus recorded at 16:55 read "ok" all evening over doughnut stars)."""
    try:
        records.write(SOFT_FILE, {"saved": time.time(), "hfr": hfr and round(hfr, 2), "doughnut_px": doughnut})
    except OSError:
        pass


def show(lum, line):
    """The frame a focus reading was measured on as web/latest.jpg, the
    status page's NOW picture, and the reading as the caption above it: a
    line of text written across a 900-pixel picture is cut off or too small
    to read on the page."""
    from camera import stretch
    try:
        image = Image.fromarray(stretch(lum)).convert("RGB")
        image = image.resize((900, round(900 * image.height / image.width)))
        PREVIEW.parent.mkdir(parents=True, exist_ok=True)
        image.save(PREVIEW, quality=85)
        snap.label("focus", f"{time.strftime('%H:%M:%S')} {' '.join(line.split())}", PREVIEW.parent)
    except OSError:     # a picture not shown is not worth a focus run failing over
        pass


@activity.during("Checking focus")
def run_check(args):
    """./ty focus --check: three frames of the stars in view, their size
    against the usual best. Nothing turns."""
    scale = arcsec_per_pixel()
    usual = usual_best() / scale
    frames = None
    seen = {}
    live = Broadcast("check", usual, picture=lambda: seen.get("lum"))
    progress("opening the pretend camera" if config.DEMO else f"opening the camera (INDI port {args.port})")
    try:
        with focusing_camera(args.port, MOTOR_GAIN) as cam:
            frames = Watched(cam, MOTOR_EXPOSURE)
            progress(f"camera open; checking focus: 3 frames of {MOTOR_EXPOSURE:g} s after one thrown away")
            frames.frame()                          # the first frame after opening can be stale
            values, rings = [], []
            for n in range(3):
                live.stage("measure", n + 1, 3)
                lum = seen["lum"] = luminance(frames.frame()[0])
                value = measure_stars(lum)[0]
                live.reading(0, value and round(value, 2), "check")
                line = f"focus check {n + 1}/3: HFR {'none' if value is None else f'{value:.2f}'}"
                progress(line)
                show(lum, line)
                if value:
                    values.append(value)
                else:
                    # Doughnuts too wide for an HFR are still stars in a clear sky
                    # (1 November 2026: a watch for clear sky that read only HFRs
                    # missed a clear spell, the drawtube set a quarter turn out).
                    found = measure(lum)
                    if found:
                        rings.append(found[2])
    except IndiError as problem:
        live.done("failed", "The camera stopped sending pictures, so the focus check could not finish.")
        raise hung(problem, frames) from None
    except BaseException:
        live.done("failed", "The focus check stopped before it finished.")
        raise
    hfr = float(np.median(values)) if values else None
    with contextlib.suppress(OSError):
        records.write(CHECK_FILE, {"saved": time.time(), "hfr": hfr and round(hfr, 2)})
    doughnut = round(float(np.median(rings))) if hfr is None and rings else None
    good = hfr is not None and hfr <= GOOD_ENOUGH * usual
    progress(f"Focus now: {verdict(hfr, usual, doughnut)}.")
    if hfr is None:
        live.done("failed", "No stars measured: cause not known yet (focus far out, pointing, cloud).")
    else:
        live.done("passed" if good else "soft", None, end_hfr=round(hfr, 2))
    if good:
        seen_good(hfr, scale)
    elif hfr is None or hfr > FAR_OUT * usual:
        seen_soft(hfr, doughnut)
    else:       # not far out after all: an earlier check that said so (trailed stars, cloud) no longer stands
        SOFT_FILE.unlink(missing_ok=True)
    return {"hfr": hfr and round(hfr, 2), "hfr_arcsec": hfr and round(hfr * scale, 2),
            "usual_hfr": round(usual, 2), "good": good, "doughnut_px": doughnut}


class Settled:
    """The motor, waiting SETTLE_S after each move before anything is
    measured, so a frame is not of a tube still shaking. With `travel`, a
    move that would end further than that from where the run started is
    refused before the motor turns."""

    def __init__(self, motor, wait=time.sleep, travel=None):
        self.motor, self.wait, self.moved, self.travel = motor, wait, 0, travel

    def move(self, n):
        if self.travel is not None and abs(self.moved + n) > self.travel:
            raise OutOfReach(self.moved + n)
        try:
            self.motor.move(n)
        except KeyboardInterrupt:
            # focuser.Focuser.move lets a move ordered finish before it stops,
            # and says whether the Nano confirmed it: if not, or with a
            # focuser that does not say (an Alpaca one halts part way), where
            # the drawtube is from the start is not known (None), and no move
            # back is made from a guess.
            self.moved = self.moved + n if getattr(self.motor, "confirmed", False) and self.moved is not None else None
            raise
        except Exception:
            self.moved = None   # the order may have gone part way: not known
            raise
        self.moved += n         # where it is from the start, for a run cut short
        self.wait(SETTLE_S)

    def home(self, backlash):
        """Back to where the run started, the last move inward: the slack
        overshot outward first when it lies out from here, within the travel."""
        over = min(backlash, self.travel) if self.travel is not None else backlash
        if self.moved < 0 and over:
            self.move(-self.moved + over)
        if self.moved:
            self.move(-self.moved)


def stop_on_term(request_stop=None):
    """Handle a job stop until the returned function restores the handler."""
    if threading.current_thread() is not threading.main_thread():
        return lambda: None

    def interrupt(signum, frame):
        if request_stop is not None:
            request_stop()
            return
        raise KeyboardInterrupt
    before = signal.signal(signal.SIGTERM, interrupt)
    return lambda: signal.signal(signal.SIGTERM, before)


MODE_WORDS = {"focus": "to the sharpest", "auto": "focusing either way", "find": "finding focus",
              "practise": "moving between filters",
              "sweep": "one focus sweep", "step": "measuring the motor's step",
              "backlash": "measuring the backlash"}


def keep_filter_focus(result):
    """What an Ekos run leaves the drawtube focused for, where filters.change
    starts its next offset from: the filter the wheel confirms, after a
    verified focus. Unknown when the run moved the focuser and neither
    verified focus nor put it back, or when the wheel confirms no filter. A
    run that never began, or went back to its start, changes nothing here; one
    that broke part way (no "state") was marked unknown by ekos.focus."""
    import filters
    if "state" not in result or not filters.wheel_in_train():
        return None
    if not result.get("verified"):
        if not result.get("returned"):
            filters.set_unknown("a focus Ekos did not verify")
        return None
    import sxwheel
    here = sxwheel.confirmed(say=progress)
    if here:
        filters.set_focused(here[1])
        return here[1]
    filters.set_unknown("a focus in a filter the wheel did not confirm")
    return None


def sweep_step(args):
    """Counts between Ekos's sweep positions: --step, else the tight sweep where
    the stars are already near focus (ekos.step_for), by a check of the last 10
    minutes or one made now (about 10 s)."""
    import ekos
    if getattr(args, "step", None):
        return args.step
    last = records.read(CHECK_FILE, {}) or {}
    if not args.dry_run and time.time() - (last.get("saved") or 0) > CHECK_FRESH_S:
        last = run_check(args)
    return ekos.step_for(last.get("hfr"))


def pretend_sweep(args, why):
    """The demo's autofocus where Ekos's simulators cannot run: the pretend motor stepped through the pretend stars' best focus, each place
    measured as the focus check measures it, and left at the bottom of the curve. Only ever the demo's: a real telescope is focused by Ekos."""
    import focuser
    import pretendkit
    progress(f"No Ekos for the pretend telescope: {why}. Its own motor is stepped through best focus instead: about a minute")
    motor, at, seen = focuser.Focuser.open(), 0, {}
    step = round(pretendkit.HALF_STEPS * 1.5)

    def go(place):
        nonlocal at
        if place != at:
            motor.move(place - at)
            at = place

    def size(place):
        """How wide the stars are there, in pixels: a doughnut's width where they are too far out for an HFR."""
        if place not in seen:
            go(place)
            found = run_check(args)
            seen[place] = found["hfr"] or found["doughnut_px"]
            if seen[place] is None:
                go(0)
                raise interface.Refusal("FOCUS_UNKNOWN", "No stars were measured (cloud, or the telescope is not on any): the focuser is back where it was.")
        return seen[place]
    size(0)
    way = step if size(step) < size(0) else -step
    best = max(way, 0)
    while len(seen) < 14 and size(best + way) < size(best):
        best += way
    near = [best - way, best, best + way]
    a, b, _ = np.polyfit(near, [size(place) for place in near], 2)
    go(round(max(best - step, min(best + step, -b / (2 * a)))) if a > 0 else best)
    last = run_check(args)
    if last["hfr"] is None or last["hfr"] > min(seen.values()) * 1.15:
        raise interface.Refusal("FOCUS_UNKNOWN", f"The sweep did not end at its sharpest: HFR {last['hfr']} there, {min(seen.values())} at the best place measured.")
    return {"verified": True, "hfr": last["hfr"], "good": last["good"], "moved": at, "places": len(seen), "note": f"The pretend telescope's own sweep, not Ekos's: {why}"}


def pretend_ekos(args):
    """--auto in the demo: Ekos itself focuses INDI's pretend camera and focuser, in a network of its own (ekospolar.sealed), and
    the pretend telescope's focuser is then put at best focus. Ekos's figures are of INDI's simulated stars, not the demo's."""
    import ekospolar
    import simulator
    if args.dry_run:
        return {"would": "have Ekos focus on INDI's own simulators, then put the pretend focuser at best focus"}
    if not (shutil.which("flatpak") and shutil.which("unshare")):
        return pretend_sweep(args, "KStars is not on this computer")
    progress("Ekos focuses on its own simulated camera and focuser: about 2 minutes")
    # Its KStars is the simulators' own, kept with the others under cache/: the demo's folder has none.
    ekos_run = subprocess.Popen([sys.executable, str(config.SRC / "ekossim.py"), "autofocus"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={key: value for key, value in os.environ.items() if key != "TY_DEMO"})
    result, unmade = {}, False
    for line in ekos_run.stdout:
        unmade = unmade or "has no profile yet" in line
        if line.startswith("RESULT "):
            result = json.loads(line[7:])
        elif not ekospolar.desktop_noise(line):
            progress(line.rstrip())
    if ekos_run.wait() == 97:           # ekospolar.UNSEALED
        return pretend_sweep(args, "this computer does not let Ekos's simulators have a sandbox of their own")
    if unmade:
        return pretend_sweep(args, "Ekos's simulators have not been set up here")
    if ekos_run.returncode or not result.get("verified"):
        raise interface.Refusal("FOCUS_UNKNOWN", "Ekos did not verify a focus on its simulators: the pretend focus is left as it was.")
    simulator.set_sky(focus=0)
    return dict(result, note="Ekos's own run on INDI's simulated camera and focuser; the pretend telescope is now at best focus")


def run_ekos(args):
    """--auto: Ekos focuses (ekos.with_camera: the camera handed over
    cold, and back). Our own focusing engines were retired on 18 December 2026, once
    Ekos had focused this telescope on M45 (docs/development/focuser-myfp2.md).
    Verified focus, or FOCUS_UNKNOWN: a run that only finished is not focus."""
    import ekos
    if config.DEMO:     # the handover stops the real keeper and drives the real focuser
        return pretend_ekos(args)
    ekos.SETTINGS["focusTicks"] = step = sweep_step(args)
    progress(f"sweep: {step} counts a step, {ekos.SETTINGS['focusOutSteps']} steps out")
    if args.dry_run:
        return {"would": "hand the camera to INDI cold, focus with Ekos from where the focuser is, hand it back",
                "settings": ekos.SETTINGS}
    import camera
    result = (ekos.in_place if camera.BACKEND == "ekos" else ekos.with_camera)(say=progress)
    in_filter = keep_filter_focus(result)
    if not result.get("verified"):
        raise interface.Refusal("FOCUS_UNKNOWN", "Ekos did not verify focus: " + (
            result.get("why") or f"state {result.get('state')}, final HFR "
            f"{'not measured' if result.get('hfr') is None else result['hfr']}") + "; no frames at an unverified focus.")
    if result.get("camera_back") is False:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"Ekos focused at {result['end']} (HFR {result['hfr']:.2f}), "
                                "but the camera keeper did not take the camera back: ./ty keeper start")
    # A run Ekos calls verified is measured once more with our own check, on
    # the keeper's camera: on 21 December 2026 Ekos "focused" at 16:55 on
    # noise (HFR 1.45-1.49 at every place over 1,000 counts) and nothing
    # looked at a frame for five hours. A check that sees no star, or stars
    # FAR_OUT times the usual, notes it soft (readiness then says so).
    check = run_check(args)
    if check["hfr"] is None or check["hfr"] > FAR_OUT * check["usual_hfr"]:
        seen = (f"doughnuts {check['doughnut_px']} px" if check.get("doughnut_px") else
                "no stars" if check["hfr"] is None else f"HFR {check['hfr']}")
        raise interface.Refusal("FOCUS_UNKNOWN", f"Ekos reported focus at {result['end']} (HFR {result['hfr']:.2f}), "
                                f"but the check frame after it measured {seen} against {check['usual_hfr']} "
                                "usually: not focus. Look at the frame (web/latest.jpg) before running Ekos again.")
    seen_good(check["hfr"], arcsec_per_pixel(), after_focus=True)
    return {"kept": True, "engine": "ekos", "position": result["end"], "start_position": result.get("start"),
            "ended_hfr": round(result["hfr"], 2), "filter": in_filter}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--minutes", type=float, default=15)
    ap.add_argument("--scene", action="store_true",
                    help="focus on a daytime view instead of a star")
    ap.add_argument("--exposure", type=float, default=0.05, help="starting exposure, seconds")
    ap.add_argument("--gain", type=int, default=300)
    ap.add_argument("--quiet", action="store_true", help="no sound from the laptop")
    ap.add_argument("--numbers", action="store_true", default=True,
                    help="say each reading as a number (the default)")
    ap.add_argument("--tones", dest="numbers", action="store_false",
                    help="the click and rising tone for each reading, in place of the spoken number")
    ap.add_argument("--field", action="store_true",
                    help="first slew to a bright star in a rich part of the sky: MOVES the telescope")
    ap.add_argument("--dry-run", action="store_true",
                    help="with --field: say which star it would go to; with --auto: the settings Ekos "
                    "would be given. No camera, no mount, nothing turns")
    ap.add_argument("--hand", action="store_true",
                    help="the spoken aid for a hand on the knob, on a rig whose motor focuser would otherwise be "
                         "asked for (--auto)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--frames", type=int, help="stop after this many frames")
    ap.add_argument("--json", action="store_true", help="the last reading as JSON at the end")
    ap.add_argument("--check", action="store_true",
                    help="how sharp the stars are now against the usual best; takes three frames; turns the focuser only to bring it back from a light's focus to about star focus (back_to_stars)")
    ap.add_argument("--auto", action="store_true",
                    help="focus with Ekos (ekos.py): the camera handed to INDI cold and back, Ekos's own "
                         "curve from where the focuser is; refused (FOCUS_UNKNOWN) unless Ekos verifies focus")
    ap.add_argument("--step", type=int, help="with --auto: counts between sweep positions (default: 60 with the stars "
                    "under HFR 3, else 100)")
    ap.add_argument("--in-run", action="store_true",
                    help="with --auto: an imaging run's own focus part way through (refocus.py), already on "
                         "its target, so the check that the tube points at the sky is left out")
    args = ap.parse_args()
    global STARTED
    STARTED = time.time()
    # Written to a file, stdout is held back in blocks: line by line, a log
    # being tailed shows each line as it is printed.
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):     # not a real stream (a test's)
        pass
    if not args.scene:
        say_where(file=sys.stderr if args.json else sys.stdout)
    if not (args.scene or args.field or args.dry_run or args.in_run):
        # Focus needs stars: never at home or into the house (mount.not_on_sky).
        # --field goes to a star first; --in-run is a run's, already on its target.
        import mount
        why = mount.not_on_sky()
        if why:
            raise interface.Refusal("NOT_POINTED_AT_SKY", f"Not focusing: {why}")
    if (args.auto or args.check) and not (args.scene or args.dry_run):
        back_to_stars()
    if args.auto:
        return interface.main("focus.motor", lambda: run_ekos(args), args.json)
    if args.check:
        return interface.main("focus.check", lambda: run_check(args), args.json)
    return interface.main("focus", lambda: (hand_aid_refusal(args), run(args))[1], args.json)


# Star focus is this many half-steps in from a nearby light's focus (the
# alarm's LED): 8192 on 6 December 2026, about 8262 on 12 December (LED
# -19997, stars -11735), 8242 on 14 December (LED -25300, stars -17058). The
# counter itself drifts by thousands between
# days, so the way back is this offset from where the focuser was left, never
# the counter's old star position.
LANDMARK_TO_STARS = 8192
def light_focus_file():     # where to_light_focus last moved it out to
    return config.DATA / "cache" / "light-focus.json"



def landmark_focus_left():
    """The landmark whose focus the focuser is still at, that focus set after
    the last star focus (FOCUS_LOG, every run, measured or not: the question
    is whether the drawtube has been taken to the sky since, not whether its
    focus is trusted); else None. Two records say so: the focus
    kept with the landmark, and the newest landmark.py sharpen run, which
    does not update the first (14 December 2026: the LED's kept focus was five
    days and 5,300 half-steps old, so nothing was moved and the check saw no
    stars). Once the drawtube has gone in, neither matches where it is, so a
    restarted setup never moves it a second time."""
    import focuser
    here = (focuser.position() or {}).get("position")
    if here is None:
        return None
    last_star = 0.0
    try:
        for line in FOCUS_LOG.read_text(encoding="utf-8").splitlines():
            last_star = max(last_star, json.loads(line).get("time") or 0)
    except (OSError, ValueError):
        pass
    for kept in sorted((config.DATA / "landmarks").glob("*.json")):
        try:
            focus = json.loads(kept.read_text(encoding="utf-8")).get("focus") or {}
        except (OSError, ValueError, AttributeError):
            continue
        if (focus.get("position") is not None and (focus.get("kept") or 0) > last_star
                and abs(here - focus["position"]) <= 1000):
            return {"landmark": kept.stem, "position": here, "kept_at": focus["position"]}
    for path in sorted((config.DATA / "cache" / "dec-lash").glob("*-sharpen.json"), reverse=True):
        try:
            run = json.loads(path.read_text(encoding="utf-8"))
            at, when = run["best"], run["when"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        if at is not None and when > last_star and abs(here - at) <= 1000:
            return {"landmark": "last sharpened scene or light", "position": here, "kept_at": at}
        break           # only the newest: an older one says nothing of where it is now
    try:                # to_light_focus's own move out, until the next star focus or sharpen
        moved = json.loads(light_focus_file().read_text(encoding="utf-8"))
        if moved["when"] > last_star and abs(here - moved["position"]) <= 1000:
            return {"landmark": "light (moved out from star focus)", "position": here, "kept_at": moved["position"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def back_to_stars():
    """The change from a light on the ground to the sky, in code: a focuser
    still at a landmark's focus set since the last star focus goes in by the
    measured offset before any star is measured (12 December 2026: the check
    after the LED nights saw no stars at all)."""
    left = landmark_focus_left()
    if not left:
        return
    import focuser
    progress(f"the focuser is still at the focus of the {left['landmark']} ({left['position']}), set after the "
             f"last star focus: moving {LANDMARK_TO_STARS:+} half-steps to about star focus first")
    motor = focuser.Focuser.open()
    try:
        motor.move(LANDMARK_TO_STARS)
    finally:
        motor.close()


STAR_FOCUS_SPREAD = 1500   # half-steps from the last star focus still near it (it drifts ~200 a night)


EKOS_SPREAD = 1000     # the controller's counts from Ekos's star focus still near it (its curve: 100 a step)


def ekos_ready(star):
    """ready_for_stars once Ekos sets star focus, in the controller's own
    counts: refused when the newest Ekos run did not verify focus, when the
    focuser cannot be read, or when it is away from Ekos's focus."""
    import ekos
    try:
        last = json.loads((ekos.here() / "last-focus.json").read_text())
    except (OSError, ValueError):
        last = {}
    if last.get("began_at", 0) > star["time"] and not last.get("verified"):
        raise interface.Refusal("FOCUS_UNKNOWN", "No sky frames: the last Ekos focus did not verify focus. "
                                "./ty focus --auto first.")
    try:
        here = ekos.indi_count()
    except (OSError, subprocess.SubprocessError):
        here = None
    if here is None:
        raise interface.Refusal("FOCUS_UNKNOWN", "No sky frames: the focuser cannot be read on INDI, so where it "
                                "is against star focus is not known. Start its server: "
                                "./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    if at_light_by_count(star, here):
        import myfp2
        # A long move with nothing said looked like a hang and was killed 30 s
        # short on 21 December 2026, which left focus 1,776 counts out.
        progress(f"the focuser is still at a light's focus ({here}), set after the last star focus: moving "
                 f"{LANDMARK_TO_STARS:+} half-steps to about star focus first, about "
                 f"{myfp2.move_seconds(LANDMARK_TO_STARS):.0f} s: let it finish")
        motor = myfp2.IndiFocuser.open()
        try:
            motor.move(LANDMARK_TO_STARS)
            here = motor.count()
        finally:
            motor.close()
    if abs(here - star["indi_position"]) > EKOS_SPREAD:
        raise interface.Refusal("FOCUS_UNKNOWN", f"No sky frames: the focuser ({here}) is "
                                f"{abs(here - star['indi_position'])} counts from Ekos's star focus "
                                f"({star['indi_position']}). ./ty focus --auto first.")


def ready_for_stars():
    """back_to_stars, then a check that the focuser is near the last star
    focus, for the commands that take sky frames without focusing first
    (shoot, snap, polaralign, goto --solve). Far from it, and at no
    landmark's focus, the way to stars is not known: refused, naming
    ./ty focus --auto, which finds star focus from anywhere (17 December
    2026). A rig with no motor focuser or no star focus logged yet is left
    alone."""
    last = last_star_focus() or {}
    if last.get("engine") == "ekos":
        return ekos_ready(last)
    back_to_stars()
    try:
        import focuser
        here = (focuser.position() or {}).get("position")
        star = last.get("position")
    except ImportError:
        return
    if here is None or star is None or abs(here - star) <= STAR_FOCUS_SPREAD:
        return
    raise interface.Refusal("FOCUS_UNKNOWN", f"No sky frames: the focuser ({here}) is {abs(here - star)} half-steps "
                            f"from the last star focus ({star}) and at no landmark's focus. './ty focus --auto' "
                            "finds star focus from anywhere; run it first.")


def to_light_focus():
    """The change from the sky to a light on the ground, in code, the mirror
    of back_to_stars: every landmark command that takes a picture calls it
    first (17 December 2026: the LED was searched for with the drawtube still
    at star focus, -16932, and nothing in the search moved it). Already at a
    landmark's focus: nothing. At the last star focus (within 1000): out by
    the measured offset. Anywhere else, or unknown: refused, since a move from
    an unknown place could land anywhere."""
    last = last_star_focus() or {}
    if last.get("engine") == "ekos":
        return light_focus_by_count(last)
    if landmark_focus_left():
        return {"moved": 0, "why": "already at a landmark's focus"}
    import focuser
    here = (focuser.position() or {}).get("position")
    star = (last_star_focus() or {}).get("position")
    if here is None and star is None:
        # No motor focuser has ever been used on this rig: nothing to move, and
        # the person focuses on the light by hand (22 December 2026: every
        # landmark measurement was refused on a rig without one, the demo too).
        progress("no focus run is on record here, so the focuser is left where it is: if the picture is soft, focus on the light first")
        return {"moved": 0, "why": "no motor focuser known: focused by hand"}
    if here is None or star is None or abs(here - star) > 1000:
        raise interface.Refusal("FOCUS_UNKNOWN", f"Not looking for a light: the focuser ({here}) is at neither a "
                                f"landmark's focus nor the last star focus ({star}), so the way to the light's "
                                "focus is not known. Run './ty landmark sharpen' from near it, or focus on stars first.")
    progress(f"the focuser is at star focus ({here}): moving {-LANDMARK_TO_STARS:+} half-steps out to about "
             "a nearby light's focus first")
    motor = focuser.Focuser.open()
    try:
        motor.move(-LANDMARK_TO_STARS)
    finally:
        motor.close()
    after = (focuser.position() or {}).get("position")
    if after != here - LANDMARK_TO_STARS:
        raise interface.Refusal("FOCUS_UNKNOWN", f"The focuser was told {-LANDMARK_TO_STARS:+} from {here} but "
                                f"reads {after}: stopped before any picture.")
    records.write(light_focus_file(), {"position": after, "when": time.time()})
    return {"moved": -LANDMARK_TO_STARS, "from": here, "to": after}


def at_light_by_count(star, here):
    """to_light_focus's move out in the controller's counts, kept since the
    last star focus and still where the focuser is; else None."""
    try:
        moved = json.loads(light_focus_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    at = moved.get("indi_position")
    if at is not None and moved.get("when", 0) > star["time"] and abs(here - at) <= EKOS_SPREAD:
        return moved
    return None


def light_focus_by_count(star):
    """to_light_focus on the myFocuserPro2 (star focus set by Ekos, in its own
    counts): out by the same measured offset, LANDMARK_TO_STARS half-steps,
    which IndiFocuser turns into counts (21 December 2026: the half-step
    version refused, since 17 December no half-step position being kept)."""
    import ekos
    import myfp2
    here = ekos.indi_count()
    if here is None:
        raise interface.Refusal("FOCUS_UNKNOWN", "Not looking for a light: the focuser cannot be read on INDI. "
                                "Start its server: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    if at_light_by_count(star, here):
        return {"moved": 0, "why": "already at a light's focus"}
    if abs(here - star["indi_position"]) > EKOS_SPREAD:
        raise interface.Refusal("FOCUS_UNKNOWN", f"Not looking for a light: the focuser ({here}) is at neither "
                                f"a light's focus nor Ekos's star focus ({star['indi_position']}), so the way to "
                                "the light's focus is not known. ./ty focus --auto first.")
    progress(f"the focuser is at star focus ({here}): moving {-LANDMARK_TO_STARS:+} half-steps out to about "
             f"a nearby light's focus first, about {myfp2.move_seconds(LANDMARK_TO_STARS):.0f} s: let it finish")
    motor = myfp2.IndiFocuser.open()
    try:
        motor.move(-LANDMARK_TO_STARS)
        after = motor.count()
    finally:
        motor.close()
    records.write(light_focus_file(), {"indi_position": after, "when": time.time()})
    return {"moved": -LANDMARK_TO_STARS, "from": here, "to": after}


def hand_aid_refusal(args):
    """Plain ./ty focus is the spoken aid for a hand on the knob. On a rig
    the person has said has a motor focuser, nobody may be at the knob, and
    the motor does it: refuse and name the command (7 December 2026: plain
    ./ty focus was started for an unattended polar check, its readout read
    aloud to an empty garden, while ./ty focus --auto was what was meant)."""
    if args.hand or args.scene or args.dry_run:
        return
    import onboard
    if onboard.kit().get("motor_focuser"):
        raise interface.Refusal("INVALID_REQUEST",
                                "This rig has the motor focuser: ./ty focus --check to measure, ./ty focus --auto "
                                "to focus. Plain ./ty focus is the spoken aid for a hand on the knob: --hand.")


@activity.during("Focusing", "by the live view")
def run(args):
    """The focusing loop. Returns the last reading."""
    if not args.quiet and not host.has_sound()[0] == host.OK:
        print("No program to play sounds with (pw-play, paplay, aplay or ffplay), so there is no "
              "click or tone: only the changes of state are spoken.", flush=True)
    if getattr(args, "field", False):
        name = go_to_field(getattr(args, "dry_run", False))
        if args.dry_run:
            return {"would_move": True, "field": name}
    cam = Camera(args.port, args.gain)
    stop_requested = False

    def request_stop():
        nonlocal stop_requested
        stop_requested = True

    stopped = stop_on_term(request_stop)
    pending, original_profile = None, None
    try:
        reading, live = {}, {}
        scale = arcsec_per_pixel()
        tracker = FocusTracker(usual_best() / scale)
        if not args.scene:
            binning = cam.binning
            if binning not in (1, 2):
                raise interface.Refusal("INVALID_REQUEST", f"The spoken aid cannot restore {binning}×{binning} binning.")
            original_profile = "focus_fast" if binning == 2 else "imaging"
            cam.use("focus_fast")

        exposure, best = args.exposure, None
        frame, previous, seen = 0, None, []
        heard, rising, timings = None, False, []
        FRAMES_FILE.parent.mkdir(parents=True, exist_ok=True)
        FRAMES_FILE.write_text("", encoding="utf-8")
        end = time.monotonic() + args.minutes * 60
        if not stop_requested:
            pending = ahead(cam, exposure)
        while pending is not None and not stop_requested:
            got, pending = collect(pending), None
            if isinstance(got, BaseException):
                raise got
            mosaic, binning, began, landed = got
            shot = exposure
            lum = luminance(mosaic)
            # Brightness on a 0-255 scale, whatever the sensor's bit depth.
            level = 255 / (4 * WHITE)
            # Brightest 4x4 block, so a single hot pixel does not count.
            rows, cols = lum.shape[0] // 4 * 4, lum.shape[1] // 4 * 4
            blocks = lum[:rows, :cols].reshape(rows // 4, 4, cols // 4, 4).mean(axis=(1, 3))
            top = float(blocks.max()) * level
            # Stretch between the darkest and brightest parts of the frame.
            low, high = np.percentile(lum[::4, ::4], (1, 99.7))
            shown = np.clip((lum - low) / max(high - low, 1e-6), 0, 1) * 255
            frame += 1
            crop = CROP // binning
            words, noise, fraction = None, None, None
            if args.scene:
                value = sharpness(lum)
                best = value if best is None else max(best, value)
                seen.append(value)
                picture = shown
                text = f"sharpness {value:.1f}   best {best:.1f}"
                if lum.mean() * level < 30 and exposure >= MAX_EXPOSURE:
                    text = "too dark to see anything"
                # Judge exposure on the whole view, not its brightest point.
                top = float(np.percentile(lum, 99)) * level * 1.6
                if previous is not None:
                    change = (value - previous) / max(abs(previous), 1e-6)
                    trend = "better" if change > 0.04 else "worse" if change < -0.04 else "same"
                    text += f"  {trend.upper() if trend != 'same' else trend}"
                previous = value
                # The pitch runs from the dullest view seen to the sharpest.
                dullest = max(min(seen), 1e-9)
                spread = np.log(max(best / dullest, 1.0))
                fraction = float(np.log(max(value, dullest) / dullest) / spread) if spread > 0.05 else 0.5
                noise = "tone"
            else:
                # A full-size frame is measured on its middle alone, unless
                # that holds too few stars to trust.
                value, count = measure_stars(middle(lum)) if binning == 1 else (None, 0)
                if count < ENOUGH:
                    value, count = measure_stars(lum)
                # One star, or the ring of one far out of focus: where there
                # are not three stars to measure, and on a field that never
                # had them.
                ring = measure(lum) if not value or tracker.single else None
                picture = shown
                if value and not tracker.single:
                    value *= binning
                    text = f"HFR {value:.1f} ({value * scale:.1f}\")   {count} stars"
                    # Show the middle of the frame, where stars are big
                    # enough to see on a phone.
                    h, w = shown.shape[0] // 2, shown.shape[1] // 2
                    picture = shown[h - crop:h + crop, w - crop:w + crop]
                    # Many stars are wanted, so let the few brightest burn
                    # out: set the exposure by about the 30th brightest spot.
                    top = float(np.partition(blocks.ravel(), -30)[-30]) * level * 2
                elif ring:
                    # Its radius stands in for the HFR until stars appear.
                    x, y, diameter = ring
                    value, count = binning * diameter / 2, 0
                    x0, y0 = int(max(x - crop, 0)), int(max(y - crop, 0))
                    picture = shown[y0:y0 + 2 * crop, x0:x0 + 2 * crop]
                    text = (f"one star, radius {value:.1f}" if tracker.single else
                            f"ring radius {value:.0f}   (far from focus)")
                else:
                    value, count = None, 0
                    text = "no star in view"
                was = tracker.level
                told = tracker.feed(value, count)
                words, noise, fraction = told["say"], told["sound"], told["meter"]
                text = f"L{was} {LEVELS[was]}   {text}"
                if value and tracker.best:
                    text += f"   best {tracker.best:.1f}"
                text += f"   {told['trend']}" + (f"   {words}" if words else "")
                live = {"level": tracker.level, "level_name": LEVELS[tracker.level], "kind": "stars" if count else "ring" if value else "none",
                        "hfr": value and round(value, 2), "hfr_arcsec": value and round(value * scale, 2),
                        "stars": count, "best_hfr": tracker.best and round(tracker.best, 2),
                        "scatter": round(tracker.scatter(), 2), "trend": told["trend"], "state": tracker.state,
                        "meter": fraction and round(fraction, 3), "advice": words or live.get("advice"),
                        "binning": binning, "exposure_s": shot, "frame": frame, "saved": time.time()}
            # The next frame's exposure: keep the star bright but not burnt out.
            if top >= 250:
                exposure = max(MIN_EXPOSURE, exposure / 2)
            elif top < 40 and exposure < MAX_EXPOSURE:
                exposure = min(MAX_EXPOSURE, exposure * 2)
                if not rising and not words:
                    words = "Exposure increasing."
            rising = exposure > shot
            # The camera starts on the next frame before this one is heard.
            more = not stop_requested and time.monotonic() < end and not (args.frames and frame >= args.frames)
            if more:
                if not args.scene:
                    cam.use("focus_fine" if tracker.level == 3 else "focus_fast")
                if not stop_requested:
                    pending = ahead(cam, exposure)
            numbers = getattr(args, "numbers", False) and not args.scene
            spoken = live.get("hfr") if numbers else None
            if not args.quiet and spoken:
                # The reading itself, for someone who would sooner hear it.
                say(f"{spoken:.1f}")
            elif not args.quiet and numbers:
                # Numbers only, and "no stars": no coaching words, no tones
                # (8 November 2026: "i just want numbers"; "no stars is fine
                # i can look up and see if its cloud").
                say("no stars")
            elif not args.quiet:
                sound(noise, fraction)
                if words:
                    say(words)
            now = time.perf_counter()
            timing = {"capture_s": round(landed - began, 3), "process_s": round(now - landed, 3),
                      "feedback_s": round(now - began, 3), "cycle_s": heard and round(now - heard, 3)}
            heard = now
            timings.append(timing)
            if not args.scene:
                live["timing"] = timing
                keep(LIVE_FILE, live)
                with FRAMES_FILE.open("a", encoding="utf-8") as log:
                    log.write(json.dumps(live) + "\n")
                if live["kind"] == "stars":
                    reading = {"hfr": live["hfr"], "stars": count, "best_hfr": live["best_hfr"],
                               "hfr_arcsec": live["hfr_arcsec"], "level": live["level"], "state": live["state"],
                               "advice": live["advice"] or told["trend"], "exposure_s": shot,
                               "feedback_s": timing["feedback_s"], "saved": live["saved"]}
                    keep(FOCUS_FILE, reading)
            image = Image.fromarray(picture.astype(np.uint8)).convert("RGB")
            image = image.resize((900, round(900 * image.height / image.width)))
            text = f"#{frame} {time.strftime('%H:%M:%S')}  {text}"
            PREVIEW.parent.mkdir(exist_ok=True)    # the first thing run on a new machine may be this
            annotate(image, text).save(PREVIEW, quality=85)
            snap.label("focus view", f"{shot:g} s", PREVIEW.parent)
            print(f"{text}   (exposure {shot:g}s, peak {top:.0f}; frame in {timing['capture_s']:.2f} s, "
                  f"heard {timing['feedback_s']:.2f} s after it began)", flush=True)
            if not more:
                break
    except KeyboardInterrupt:
        pass
    finally:
        if pending is not None:
            # Let the exposure under way finish before the camera is closed:
            # long enough for the camera's own retries and reopen (altair.py,
            # three tries), and said if even that is not enough.
            try:
                pending.get(timeout=3 * (exposure + 30))
            except queue.Empty:
                # Never closed under a frame still being taken or recovered
                # (a lost frame's probe can take minutes): waited out.
                print("camera: the last focus frame has not finished; waiting for it before the camera closes",
                      file=sys.stderr, flush=True)
                pending.get()
        try:
            if original_profile:
                restored = cam.use(original_profile)
                if restored != binning:
                    print(f"camera: could not restore {binning}×{binning} binning (now {restored}×{restored})",
                          file=sys.stderr, flush=True)
        except Exception as problem:  # a fault should be visible even when the aid was stopped
            print(f"camera: could not restore its original binning: {problem}", file=sys.stderr, flush=True)
        finally:
            try:
                let_go(cam)
            finally:
                try:
                    cam.close()
                finally:
                    stopped()
    # The middle figure of each timing over the run.
    timing = {}
    for key in ("capture_s", "process_s", "feedback_s", "cycle_s"):
        found = [t[key] for t in timings if t[key] is not None]
        timing[key] = round(float(np.median(found)), 3) if found else None
    if not reading:
        if stop_requested:
            return {"frames": frame, "timing": timing}
        if args.scene:
            # A note that the focus was looked at by day: ./ty polaris will
            # not search on a focus nobody has checked.
            if best is not None:
                keep(FOCUS_FILE.with_name("focus_scene.json"),
                     {"sharpness": round(float(best), 2), "frames": frame, "saved": time.time()})
            return {"sharpness": best, "frames": frame, "timing": timing}
        raise interface.Refusal("NO_STARS", "No stars were measured.")
    if tracker.good:
        # What this run reached, for the next one to set its levels by.
        with RUNS_FILE.open("a", encoding="utf-8") as log:
            log.write(json.dumps({"saved": time.time(), "frames": frame, "best_hfr": round(tracker.best, 2),
                                  "best_arcsec": round(tracker.best * scale, 2), "timing": timing, **took()}) + "\n")
    return dict(reading, frames=frame, timing=timing)


if __name__ == "__main__":
    main()
