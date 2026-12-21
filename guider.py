"""Autoguiding through the guide camera's ST4 lead (docs/autoguiding.md):
finding and following a guide star, calibrating which way each ST4
direction moves it, and the loop that keeps it on its lock position.

    ./guidecam.py star        find a star and follow it, no pulses
    ./guidecam.py calibrate   pulse each way and learn what each does
    ./guidecam.py guide       guide: calibration reused or made, then the loop

Built so far: the star, the calibration, the closed loop, and (stage 4)
one guider owning the camera, the heartbeat on its own timer, numbered
orders confirmed once done, and the watch on a hung loop. Not yet:
shoot.py --guide and dithering.

The guide scope is the 50 mm Orion Mini (162 mm) with the GPCAM's 3.75 um
pixels read 2 x 2 binned: 9.55" a pixel (4.77" at full size, where the
camera drops frames). The guide rate is the handset's, measured on
6 November 2026 at about 7.1"/s; a calibration replaces it with its own.
"""
import fcntl
import json
import math
import os
import signal
import threading
import time
import uuid
from collections import deque, namedtuple
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import ndimage

import config
import filepaths
import records
from tylib import guidemath
import interface

# The guide scope's focal length is the rig's ([guider] focal_mm); the
# pixel size is the GPCAM's, the one guide camera guidecam.py drives.
FOCAL_MM = float(config.hardware().get("guider", {}).get("focal_mm", 162.0))
PIXEL_UM = 3.75
BIN = 2                  # the camera is read 2 x 2 binned (guidecam.GUIDE_SIZE): full size drops frames
SCALE = 206.265 * PIXEL_UM * BIN / FOCAL_MM     # arcseconds a guide pixel: 9.55 binned at 162 mm (4.77 at full size)

# The limits below in guide pixels are for 2 x 2 binning: each is half its
# full-size value, so it is the same on the sky.
GUIDE_RATE = 7.1                          # "/s, measured 6 Nov 2026; a calibration's own replaces it

# Finding the star
SATURATED = 230      # a peak this high or more may be clipped: not chosen
EDGE = 15            # px from the frame's edge (640 x 480)
NEIGHBOUR = 8        # px: no brighter star nearer than this
SNR_FIND = 10        # to be chosen
SNR_LOST = 6         # below this while guiding, the star counts as lost
HFD_LEAST = 0.4      # px: narrower is a hot pixel, not a star (binned, a star is only a pixel or two across)
BOX = 6              # half-width of the box a star is measured in
AMBIGUOUS = 1.0      # px: two stars this close in distance from where the star should be: neither taken
OFF_PEAK = 2.0       # px: a position measured further than this from its own peak is a brighter star's light, not its own
WINDOW = 10          # half-width of the search window round where the star should be
RELOCK_RADIUS = 5    # px from the lock a lost star is looked for within
RELOCK_JUMP = 2.0    # px from where it was last seen a star taken back must be (about 19"; a neighbour is further)
JUMP = 4             # px in one frame: a satellite, a bird or a cosmic ray
LOST_FRAMES = 3      # frames running without the star: lost
RETRY_S = 10         # seconds between looks for a star when there is none

# Calibration
CAL_DISTANCE = 13    # px each leg aims to move the star: about 2' (25 px at full size)
CAL_STEPS = 12       # steps the leg is planned in
CAL_MOST_STEPS = 15
CAL_LEAST_STEPS = 8  # fewer than this to cover the distance: steps too long
CAL_LONGEST_MS = 3000
CAL_SLACK_STEPS = 60  # most steps north before the Dec slack counts as taken up (10 Nov 2026: over 15 s east of the
                      # pier; 19 November 2026, after the service: a creep for 13 steps, a jump as the gears caught,
                      # then the full rate, and on other runs longer than 27 steps)
ENGAGED_STEPS = 3      # steps in a row at SLACK_RATE_SHARE or more before the Dec slack counts as taken up
SLACK_RATE_SHARE = 0.5  # the slack is taken up only once a step moves the star this share of the rate due
CAL_REVERSAL_STEPS = 6  # steps of each extra Dec reversal that measures the slack again
CAL_STILL_FRAMES = 8  # frames with no pulses that measure the drift before calibrating
VERIFY_STEPS = 3     # steps each way of the check on a reused calibration
VERIFY_ANGLE = 30    # degrees a reused direction may be off
VERIFY_SIZE = 0.35   # share a reused strength may be off
RETURN_PX = 1.0      # px from where it started a check's way back must end
SLACK_MOVED = 0.8    # px: the star has started to move (the Dec slack taken up); three times it, a leg that moved at all

# The loop (PHD2's defaults as a start)
RA_AGGRESSION = 0.7
RA_HYSTERESIS = 0.1
RA_MIN_MOVE = 0.15   # guide px
DEC_AGGRESSION = 1.0
DEC_MIN_MOVE = 0.20  # guide px
DEC_SWITCH_FRAMES = 3
DEC_FAST = 3         # an error this many times the minimum move switches Dec at once
SLACK_START = 0.5    # share of the measured slack taken up on a Dec reversal, to start
LONGEST_PULSE = 2.5  # seconds per axis per frame
# A sticking Dec axis (10 November 2026, 22:16: one-way south pulses for half
# a minute moved nothing, then it let go 20-30" at once): with a cap, Dec
# pulses stop once this many seconds have gone out the same way with the
# error not shrinking, and wait for the star to move; the lurch is roughly
# what was stored up. Off unless asked (guidecam.py guide --dec-stuck S).
DEC_MOVED = 0.8      # the error down to this share of where the pushing began: the axis moved
DEC_ESCAPE = 2.0     # the error grown to this many times it: pushing again, the cap a fresh start
RMS_FRAMES = 30

# Limits: each is a fault
ERROR_FAULT_PX = 15
DEC_DRIFT_PX = 40           # RA-only guiding: how far Dec may drift from the lock (about 6') before it is a fault
ERROR_FAULT_FRAMES = 5
CORRECTION_FAULT = 600.0   # arcseconds of signed correction on an axis since the lock was set
RUNAWAY_FRAMES = 10        # frames running at the longest pulse the same way

# Owning the camera, the heartbeat and orders
HEARTBEAT_S = 1.0          # the state file's heartbeat, on its own timer
STALE_S = 5.0              # a heartbeat older than this: the guider is not to be trusted
ORDERS = ("pause", "resume", "relock", "dither", "stop")
CYCLE_EXTRA_S = 2.0   # the most a guide cycle is taken to add to its exposure: readout and a pulse
ORDER_TIMEOUT = {"pause": 10, "resume": 30, "relock": 60, "dither": 60, "stop": 15}
ORDER_STALE_S = 120        # an order not taken within this long is answered as failed
RELOCK_PATIENCE = 50.0     # seconds a relock looks for a star
DITHER_MOST_PX = 5.0       # guide px (about 48"): the furthest a dither may put the lock from where relock set it
DITHER_SETTLED_PX = 0.5    # guide px: a dither is done once the star is this close to its new lock...
DITHER_SETTLED_FRAMES = 2  # ...for this many guide frames running
DITHER_SETTLE_MAX = 50.0   # seconds a dither may take to settle (its order times out at 60)

STATE_FILE = filepaths.GUIDE
PID_FILE = config.DATA / "cache" / "guide.pid"          # who holds the guide camera (information only)
CAMERA_LOCK = config.DATA / "cache" / "guide.lock"      # the kernel lock that decides it
ORDER_DIR = config.DATA / "cache" / "guide-orders"      # one file per order, and one per result
CAL_FILE = config.DATA / "cache" / "guide-cal.json"
LOG_FOLDER = config.DATA / "frames" / "guide"

# Each ST4 direction, as the shared maths names it.
AXIS_SIGN = {"west": ("RA", 1), "east": ("RA", -1), "north": ("Dec", 1), "south": ("Dec", -1)}
OPPOSITE = {"west": "east", "east": "west", "north": "south", "south": "north"}

Star = namedtuple("Star", "x y peak snr hfd")


class Fault(interface.Refusal):
    def __init__(self, message):
        super().__init__("INVALID_REQUEST", message)


def light_path():
    """What a calibration was made with: it is used again only on the same."""
    import camerainfo
    return {"camera": camerainfo.GUIDE_CAMERA, "focal_mm": round(FOCAL_MM), "binning": BIN}


def motion_check():
    """Refuses while the motion lock is set: checked before every pulse."""
    import mount
    if mount.LOCK_FILE.exists():
        raise interface.Refusal("MOTION_LOCKED", "Motion is locked: "
                                + mount.LOCK_FILE.read_text(encoding="utf-8").strip())


# ---------------------------------------------------------------- the star

def measure(frame, x, y, box=BOX):
    """The star near (x, y): its centroid, peak, signal to noise and HFD
    (here twice the flux-weighted mean radius, within about 7 % of the true
    half-flux diameter for a round star),
    from a box round it with the median of the box's border taken off as
    background. Only pixels 3 noise above the background count, so the
    noise does not pull the centroid. None if there is nothing there or the
    box would cross the frame's edge."""
    h, w = frame.shape
    cx, cy = int(round(x)), int(round(y))
    x0, x1, y0, y1 = cx - box, cx + box + 1, cy - box, cy + box + 1
    if x0 < 0 or y0 < 0 or x1 > w or y1 > h:
        return None
    cut = frame[y0:y1, x0:x1].astype(float)
    border = np.concatenate([cut[0], cut[-1], cut[1:-1, 0], cut[1:-1, -1]])
    bg = float(np.median(border))
    noise = max(float(np.median(np.abs(border - bg))) * 1.4826, 0.5)
    signal = cut - bg
    signal[signal < 3 * noise] = 0
    flux = float(signal.sum())
    if flux <= 0:
        return None
    yy, xx = np.mgrid[0:cut.shape[0], 0:cut.shape[1]]
    mx, my = float((signal * xx).sum() / flux), float((signal * yy).sum() / flux)
    pixels = int((signal > 0).sum())
    snr = flux / (noise * math.sqrt(pixels))
    hfd = 2 * float((signal * np.hypot(xx - mx, yy - my)).sum() / flux)
    return Star(mx + x0, my + y0, float(cut.max()), snr, hfd)


def _peaks(frame, threshold, within=None):
    """Local maxima of the lightly smoothed frame above `threshold`,
    brightest first, as (x, y, raw peak nearby)."""
    smooth = ndimage.uniform_filter(frame.astype(float), 3)
    local = ndimage.maximum_filter(smooth, size=5)
    ys, xs = np.nonzero((smooth == local) & (smooth > threshold))
    if within is not None:
        (ox, oy), r = within
        keep = (np.abs(xs - ox) <= r) & (np.abs(ys - oy) <= r)
        xs, ys = xs[keep], ys[keep]
    order = np.argsort(-smooth[ys, xs])[:200]
    h, w = frame.shape
    out = []
    for k in order:
        x, y = int(xs[k]), int(ys[k])
        raw = int(frame[max(y - 1, 0):min(y + 2, h), max(x - 1, 0):min(x + 2, w)].max())
        out.append((x, y, raw))
    return out


def background(frame):
    med = float(np.median(frame))
    return med, max(float(np.median(np.abs(frame - med))) * 1.4826, 0.5)


def find_star(frame):
    """The guide star: the brightest that is not saturated, at least EDGE
    from the frame's edge, with no brighter star within NEIGHBOUR, shaped
    like a star (not a hot pixel) and with SNR above SNR_FIND. Returns
    (Star or None, why none)."""
    med, noise = background(frame)
    peaks = _peaks(frame, med + 5 * noise)
    if not peaks:
        return None, "no star above the background"
    h, w = frame.shape
    why = "no star passes"
    for i, (x, y, raw) in enumerate(peaks):
        if raw >= SATURATED:
            why = "only saturated stars"
            continue
        if x < EDGE or y < EDGE or x >= w - EDGE or y >= h - EDGE:
            continue
        if any(math.hypot(x - bx, y - by) < NEIGHBOUR for bx, by, _ in peaks[:i]):
            continue
        star = measure(frame, x, y)
        if star is None or star.hfd < HFD_LEAST:
            continue
        if star.snr < SNR_FIND:
            why = f"the best star's SNR is {star.snr:.1f}, under {SNR_FIND}"
            break       # dimmer ones will be worse
        return star, ""
    return None, why


def follow(frame, where, window=WINDOW, least_snr=SNR_LOST):
    """The star looked for only within `window` of where it should be.
    Returns (Star or None, why not)."""
    med, noise = background(frame)
    peaks = _peaks(frame, med + 3 * noise, within=(where, window))
    if not peaks:
        return None, "no star in the window"
    stars, pulled = [], []
    for x, y, _ in peaks[:20]:
        star = measure(frame, x, y)
        if star is not None and star.hfd >= HFD_LEAST and star.snr >= least_snr:
            # A faint neighbour's box takes in the guide star's light, so it measures beside
            # the guide star and looked like a second one (20 December 2026: two calibrations lost).
            (pulled if math.hypot(star.x - x, star.y - y) > OFF_PEAK else stars).append(
                (math.hypot(star.x - where[0], star.y - where[1]), star))
    stars = stars or pulled
    if not stars:
        return None, f"no star in the window passes (SNR {least_snr}, not a hot pixel, inside the frame)"
    stars.sort(key=lambda pair: pair[0])
    # The nearest to where it should be, not the brightest; two about as near is no answer.
    if len(stars) > 1 and stars[1][0] - stars[0][0] < AMBIGUOUS \
            and math.hypot(stars[1][1].x - stars[0][1].x, stars[1][1].y - stars[0][1].y) > 2 * AMBIGUOUS:
        return None, (f"two stars about as near ({stars[0][0]:.1f} and {stars[1][0]:.1f} px): "
                      "not guessing which")
    return stars[0][1], ""


def first_star(cam, seconds, gain=None, say=print, patience=300.0, sleep=time.sleep, tick=None):
    """A star to guide on, looking every RETRY_S seconds for up to `patience`
    seconds (cloud passes). `tick` is called at each look, so a watcher
    knows the search is alive."""
    began = time.monotonic()
    while True:
        if tick:
            tick()
        frame, _ = cam.timed_frame(seconds, gain)
        star, why = find_star(frame)
        if star:
            return star
        if time.monotonic() - began > patience:
            raise Fault(f"No guide star in {patience:.0f} s: {why}.")
        say(f"  no guide star ({why}; frame level {frame.mean():.1f}, highest {frame.max()}); "
            f"looking again in {RETRY_S} s")
        sleep(RETRY_S)


def watch(cam, seconds, count, gain=None, say=print, scale=SCALE, window=WINDOW):
    """Stage 1: find a star and follow it through `count` frames with no
    pulses, saying where it is each frame and, at the end, how much it
    wandered. Returns the per-frame rows."""
    star = first_star(cam, seconds, gain, say)
    say(f"star at {star.x:.2f}, {star.y:.2f}: peak {star.peak:.0f}, SNR {star.snr:.1f}, HFD {star.hfd:.2f} px")
    rows, where = [], (star.x, star.y)
    for n in range(count):
        frame, times = cam.timed_frame(seconds, gain)
        found, why = follow(frame, where, window=window)
        if not found:
            say(f"{n + 1:3}: lost ({why})")
            continue
        step = math.hypot(found.x - where[0], found.y - where[1])
        where = (found.x, found.y)
        rows.append((times["mid"], found.x, found.y))
        say(f"{n + 1:3}: {found.x:8.2f} {found.y:8.2f}  SNR {found.snr:5.1f}  HFD {found.hfd:4.2f}  "
            f"moved {step:4.2f} px")
    if len(rows) >= 3:
        xy = np.array([r[1:] for r in rows])
        jitter = float(np.sqrt(np.mean(np.sum((xy - xy.mean(axis=0)) ** 2, axis=1))))
        drift = guidemath.drift_rate(rows, last=len(rows))
        say(f"wander: {jitter:.2f} px RMS ({jitter * scale:.1f}\"); drift {drift[0]:+.3f}, {drift[1]:+.3f} px/s "
            f"({drift[0] * scale:+.2f}, {drift[1] * scale:+.2f} \"/s)")
    return rows


# ------------------------------------------------------------ calibration

def step_seconds(dec, rate=GUIDE_RATE):
    """Calibration step lengths (RA, Dec) in seconds: CAL_DISTANCE pixels in
    CAL_STEPS steps at the guide rate, rounded up to 50 ms. RA's are longer
    by 1/cos(Dec), as the sky turns less far for the same pulse there; both
    capped at CAL_LONGEST_MS."""
    def ms(value):
        return min(math.ceil(value * 1000 / 50) * 50, CAL_LONGEST_MS) / 1000
    base = CAL_DISTANCE * SCALE / rate / CAL_STEPS
    return ms(base / max(math.cos(math.radians(dec)), 0.05)), ms(base)


def _rate(points, step):
    """The column (px/s) a leg's positions give: a straight line through x
    and y against the seconds of pulse sent."""
    t = np.arange(len(points)) * step
    xy = np.array(points, float)
    return np.array([np.polyfit(t, xy[:, k], 1)[0] for k in (0, 1)])


class Calibrator:
    """Moves the star through ST4 in steps and measures each, keeping the
    star in its window throughout."""

    def __init__(self, cam, seconds, gain=None, say=print, tick=None, looks=None):
        self.cam, self.seconds, self.gain, self.say = cam, seconds, gain, say
        self.tick = tick
        self.looks = [] if looks is None else looks     # every look, for the calibration's graph
        self.doing = "start"
        self.where = None
        self.last = None            # the newest position look() gave, drift taken off
        self.drift = np.zeros(2)    # px/s the star moves with no pulses (still_drift())
        self.since = None           # the time the drift is counted from

    def look(self):
        """Where the star is, with the drift since still_drift() taken off:
        what the pulses alone have done. The window follows the star itself."""
        if self.tick:
            self.tick()
        frame, times = self.cam.timed_frame(self.seconds, self.gain)
        star, why = follow(frame, self.where)
        if star is None:
            raise Fault(f"The star was lost during calibration: {why}.")
        self.where = (star.x, star.y)
        if self.since is None:
            self.last = self.where
        else:
            gone = self.drift * (times["mid"] - self.since)
            self.last = (star.x - float(gone[0]), star.y - float(gone[1]))
        self.looks.append({"t": round(time.time(), 2), "leg": self.doing,
                           "x": round(float(self.last[0]), 2), "y": round(float(self.last[1]), 2)})
        return self.last

    def still_drift(self, frames=CAL_STILL_FRAMES):
        """The star's drift with no pulses, measured over `frames` frames and
        taken off every position after. 10 November 2026: on the east side
        three calibrations came out 72-79 degrees between the axes, west at
        1.29 px/s against east 0.52 on Alpheratz: the star drifting during
        the legs, not the mount."""
        track = []
        for _ in range(frames):
            if self.tick:
                self.tick()
            frame, times = self.cam.timed_frame(self.seconds, self.gain)
            star, why = follow(frame, self.where)
            if star is None:
                raise Fault(f"The star was lost during calibration: {why}.")
            self.where = (star.x, star.y)
            track.append((times["mid"], star.x, star.y))
        self.drift = guidemath.drift_rate(track, last=len(track))
        if float(np.hypot(*self.drift)) * SCALE > DRIFT_MOST:
            # Not a drift this mount makes (A04: 706"/min under cloud, 20
            # December 2026, 21:11): a cloud-dimmed centroid, not tracking.
            # Not taken off the legs, and not used to choose Dec's way.
            self.say(f"  drift {float(np.hypot(*self.drift)) * SCALE * 60:.0f}\"/min is not a drift this mount "
                     f"makes (over {DRIFT_MOST * 60:.0f}\"/min): taken as none")
            self.drift = np.zeros(2)
        self.since = track[-1][0]
        self.last = self.where
        return self.drift

    def step(self, direction, seconds):
        if self.tick:
            self.tick()                     # orders (a stop) are taken here, before the pulse
        motion_check()
        self.doing = direction
        self.cam.pulse(direction, seconds)
        return self.look()

    def leg(self, direction, seconds, distance=CAL_DISTANCE, most=CAL_MOST_STEPS):
        """Steps one way until the star has moved `distance` px or `most`
        steps have gone. Returns the positions, the start included."""
        points = [self.look()]
        for _ in range(most):
            points.append(self.step(direction, seconds))
            if math.hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1]) >= distance:
                break
        return points

    def back(self, direction, seconds, steps):
        points = [self.last if self.last is not None else self.where]
        for _ in range(steps):
            points.append(self.step(direction, seconds))
        return points


def _moved(points):
    return math.hypot(points[-1][0] - points[0][0], points[-1][1] - points[0][1])


def _enough(leg, points, steps):
    """A leg that did not move the star far enough is a failed calibration,
    never a calibration to guide with."""
    moved = _moved(points)
    if moved < SLACK_MOVED * 3:
        raise Fault(f"{steps} {leg} steps moved the star only {moved:.1f} px: the ST4 {leg} line is not "
                    "moving the mount. Calibration failed; nothing kept.")
    if leg in ("west", "north") and moved < CAL_DISTANCE * 0.6:
        raise Fault(f"{steps} {leg} steps moved the star only {moved:.1f} px of {CAL_DISTANCE}: too little "
                    "to measure. Calibration failed; nothing kept.")


def _slack_of(points, step, strength, unit):
    """Seconds of a leg's pulses lost to slack, from how far it got along
    `unit` against what `strength` (px/s) would have moved it."""
    went = float(np.dot(np.subtract(points[-1], points[0]), unit))
    return max((len(points) - 1) * step - max(went, 0.0) / strength, 0.0)


CAL_STEPS_FILE = filepaths.GUIDE_CAL_STEPS


def calibrate(cam, seconds, dec, west, gain=None, say=print, rate=GUIDE_RATE, tick=None, one_way=None, ra=None):
    """Stage 2 (_calibrate), with every look's star position kept in
    CAL_STEPS_FILE, a failed calibration's too, for its graph
    (guidegraph.py --calibration). 19 November 2026: a calibration failed on
    the Dec axis and nothing was kept to show the mount's servicer."""
    looks, outcome = [], "failed"
    try:
        import activity
        # On the status page, so a gap in the frames has its reason
        # (5 December 2026: 10 minutes with no frames and nothing said).
        with activity.doing("Calibrating the guider",
                            f"measuring how guide pulses move the star at Dec {dec:+.0f}; imaging starts "
                            "when it is done, usually 5-10 minutes"):
            cal = _calibrate(cam, seconds, dec, west, gain, say, rate, tick, looks, one_way, ra)
        outcome = "kept" if cal.get("dec_guided", True) else f"kept for RA only: {cal.get('dec_fault')}"
        return cal
    except Fault as problem:
        outcome = str(problem)
        raise
    finally:
        ra_step, dec_step = step_seconds(dec, rate)
        try:
            records.write(CAL_STEPS_FILE, {
                "made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "dec": dec, "west": west,
                "scale": SCALE, "rate": rate, "step_ms": {"ra": round(ra_step * 1000), "dec": round(dec_step * 1000)},
                "outcome": outcome, "looks": looks})
        except OSError:
            pass


DEC_TEST_STEPS = 80     # north steps, then south, of the Dec test: 2 minutes of pulses each way at 1.5 s
ENGAGE_SHARE = 0.8      # a step moving the star this share of the rate due or more counts as moving
ENGAGE_RUN = 5          # that many such steps in a row: the axis is engaged that way
ENGAGE_MOST = 80        # steps one way without engaging: the test stops
ENGAGE_IDLE_S = 120     # the rest before the same-way control
ENGAGE_CONTROL = 10     # steps of the same-way control after the rest
ENGAGE_FARTHEST = 900   # arcsec from the start: past this the test stops


class _NativeDec:
    """The guide camera with its Dec pulses sent as the mount's own slow
    move (the handset's variable rate, mount.Mount.pulse) in place of the
    ST4 lead: the same rate and length, by the other control path."""

    def __init__(self, cam, scope, rate, west):
        self.cam, self.scope, self.rate, self.west = cam, scope, rate, west

    def __getattr__(self, name):
        return getattr(self.cam, name)

    def pulse(self, direction, seconds):
        import mount
        if direction not in ("north", "south"):
            return self.cam.pulse(direction, seconds)
        # A positive rate raises the Dec axis readout: north east of the
        # pier, south once the tube is over the pole (the readout past 90°).
        north = -self.rate if self.west else self.rate
        self.scope.pulse(mount.DEC, north if direction == "north" else -north, seconds, creep=0.0)


PULSE_PATHS = ("st4", "mount")
PATH = "st4"        # how this run's pulses go (guidecam.py sets it): a calibration holds for one path only


def north_motor(west):
    """The Dec motor's way (+1 plus) for a north pulse on this side, or None
    when not known. The ST4 wire's was measured; on the mount's own link
    north is the sky's, as MountPulses sends it."""
    if PATH == "mount":
        return -1 if west else 1
    return ST4_NORTH_MOTOR.get("west" if west else "east")


def pulse_path(asked=None):
    """How guide pulses reach the mount: "st4" (the guide camera's ST4 lead,
    the default) or "mount" (the mount's own link, both axes). --pulses
    beats [guider] pulses."""
    guider_cfg = config.hardware().get("guider", {})
    path = asked or guider_cfg.get("pulses", "st4")
    if path not in PULSE_PATHS:
        raise Fault(f"[guider] pulses = {path!r}: it is one of {', '.join(PULSE_PATHS)}")
    if path == "st4" and guider_cfg.get("st4_lead") is False:
        # This rig has no ST4 lead (16 December 2026: a test was run down one
        # that had been taken off, and measured nothing).
        raise Fault("[guider] st4_lead = false: this rig has no ST4 lead; guide pulses go by the mount's link "
                    "(--pulses mount)")
    return path


class MountPulses(_NativeDec):
    """Both axes' guide pulses sent by the mount's own link (mount.Mount.pulse)
    in place of the ST4 lead: the ST4 lead can be left out. RA is the guide
    rate added to tracking (direct.py adds a slow move to tracking, as the
    handset does), so west and east are sidereal plus and minus the rate,
    as on ST4. On trial from 3 December 2026 (owner-jobs): the delay of the
    link is inside each pulse, so a slow link makes pulses long; each pulse
    ends with its axis put back (tracking on for RA, the Dec creep off), and
    if that cannot be sent the stop is tried again before the fault stands.
    The Dec creep of shoot --assist is set to 0 by each Dec pulse."""

    def __init__(self, cam, scope, rate, west):
        super().__init__(cam, scope, rate, west)
        # A new link's handset (direct.py) starts believing tracking is off;
        # the mount is tracking (guidecam.pointing checked), so say so, or an
        # RA pulse would turn at the guide rate alone.
        scope.tracking(True)
        scope.let_go()      # the lead is held for each pulse only, so imaging can re-centre between them

    def pulse(self, direction, seconds):
        import mount
        if direction in ("north", "south"):
            axis = mount.DEC
            north = -self.rate if self.west else self.rate
            rate = north if direction == "north" else -north
        else:
            axis = mount.RA
            rate = self.rate if direction == "west" else -self.rate
        try:
            self.scope.pulse(axis, rate, seconds, creep=0.0)
        except BaseException:
            # The axis must not be left turning at the guide rate.
            try:
                self.scope.pulse(axis, 0.0, 0.0, creep=0.0)
            except BaseException:
                pass
            raise
        finally:
            self.scope.let_go()

    def stop_pulse(self):
        import mount
        for axis in (mount.RA, mount.DEC):
            try:
                self.scope.pulse(axis, 0.0, 0.0, creep=0.0)
            except BaseException:
                pass
        self.scope.let_go()
        stop = getattr(self.cam, "stop_pulse", None)
        if stop:
            stop()


def dec_engage_test(cam, seconds, dec, west, gain=None, cycles=1, rate=GUIDE_RATE, say=print, tick=None,
                    sleep=time.sleep, native=False):
    """The controlled Dec test (docs/nights/2026-11-19/dec-slack.md): the
    creep set to 0, then north in calibration's steps until the star moves
    at ENGAGE_SHARE of the rate for ENGAGE_RUN steps in a row; a rest of
    ENGAGE_IDLE_S and ENGAGE_CONTROL more steps the same way (once engaged,
    a rest should cost nothing: if it does, it is sticking); then south the
    same, and north again, `cycles` times. Each reversal's count of steps
    before it engaged is its slack. Stops on ENGAGE_MOST steps without
    engaging, the star lost, or the star ENGAGE_FARTHEST from its start.
    The track goes to CAL_STEPS_FILE. Returns the results."""
    import mount
    motion_check()
    scope = mount.Mount(watch=False)
    set_to = scope.dec_creep(0)
    say(f"Dec creep set to {set_to:g}\"/s (off) for the test")
    if native:
        cam = _NativeDec(cam, scope, rate, west)
        say("Dec moved by the mount's own slow move (the handset's variable rate), not the ST4 lead")
    _, dec_step = step_seconds(dec, rate)
    due = dec_step * rate / SCALE           # px a step should move the star
    # Only movement across the RA direction counts, and only the way the
    # leg is going: RA's direction is measured by every calibration, kept
    # or RA-only; Dec's sign is learned from the first leg that engages.
    kept = load_calibration()
    ra = np.array(kept["columns"]["west"], dtype=float) if kept and "columns" in kept else None
    across = None if ra is None else np.array([-ra[1], ra[0]]) / max(float(np.hypot(*ra)), 1e-9)
    if across is None:
        say("  no calibration to say which way RA is: any movement counts (not told apart from RA)")
    sign = {}                               # direction -> +1/-1 along `across`, once seen engaged
    star = first_star(cam, seconds, gain, say, tick=tick)
    looks = []
    c = Calibrator(cam, seconds, gain, say, tick, looks=looks)
    c.where = (star.x, star.y)
    c.still_drift()
    start = c.look()
    results, outcome = [], "stopped"

    def counted(step_vec, direction, leg_vec):
        """This step's movement in px along Dec the way the leg goes, or its
        size when RA's direction is not known."""
        if across is None:
            return float(np.hypot(*step_vec))
        along = float(np.dot(step_vec, across))
        want = sign.get(direction)
        if want is None:
            other = sign.get(OPPOSITE[direction])
            want = -other if other else (1.0 if float(np.dot(leg_vec, across)) >= 0 else -1.0)
        return along * want

    def axis():
        try:
            return round(scope.axes()[1] * 3600, 1)     # the board's Dec count, arcsec: not the shaft
        except Exception:
            return None

    def engage(direction, label):
        before, run, k = c.last, 0, 0
        leg_start = c.last
        while k < ENGAGE_MOST:
            k += 1
            here = c.step(direction, dec_step)
            looks[-1]["dec_axis"] = axis()
            moved = counted(np.subtract(here, before), direction, np.subtract(here, leg_start))
            before = here
            run = run + 1 if moved >= ENGAGE_SHARE * due else 0
            if math.hypot(here[0] - start[0], here[1] - start[1]) * SCALE > ENGAGE_FARTHEST:
                raise Fault(f"the star is more than {ENGAGE_FARTHEST}\" from where the test began")
            if run == ENGAGE_RUN:
                if across is not None and direction not in sign:
                    sign[direction] = 1.0 if float(np.dot(np.subtract(here, leg_start), across)) >= 0 else -1.0
                slack = k - ENGAGE_RUN
                say(f"  {label} {direction}: engaged after {slack} steps ({slack * dec_step:.0f} s) of no or "
                    f"little movement, then {ENGAGE_RUN} steps at {ENGAGE_SHARE:.0%} of the rate or more")
                results.append({"what": label, "direction": direction, "slack_steps": slack})
                return
        say(f"  {label} {direction}: NOT engaged in {ENGAGE_MOST} steps")
        results.append({"what": label, "direction": direction, "slack_steps": None})
        raise Fault(f"{direction} never engaged in {ENGAGE_MOST} steps")

    def control(direction):
        say(f"  resting {ENGAGE_IDLE_S} s")
        waited = 0
        while waited < ENGAGE_IDLE_S:
            if tick:
                tick()
            sleep(5)
            waited += 5
        before, first, shares = c.look(), None, []
        leg_start = before
        for k in range(1, ENGAGE_CONTROL + 1):
            here = c.step(direction, dec_step)
            looks[-1]["dec_axis"] = axis()
            share = counted(np.subtract(here, before), direction, np.subtract(here, leg_start)) / due
            before = here
            shares.append(round(share, 2))
            if first is None and share >= ENGAGE_SHARE:
                first = k
        say(f"  after the rest, {direction}: first full step was step {first}; each step's share of the rate: "
            + " ".join(f"{v:.1f}" for v in shares))
        results.append({"what": "after rest", "direction": direction, "first_full_step": first, "shares": shares})

    say(f"Dec engage test at Dec {dec:+.1f}: steps of {dec_step:.2f} s ({due * SCALE:.1f}\" due each), "
        f"{cycles} cycle(s)")
    try:
        engage("north", "first")
        control("north")
        for _ in range(cycles):
            engage("south", "reversal")
            control("south")
            engage("north", "reversal")
            control("north")
        outcome = "Dec engage test: " + "; ".join(
            f"{r['what']} {r['direction']} " + (f"{r['slack_steps']} steps" if "slack_steps" in r
                                                else f"first full step {r['first_full_step']}") for r in results)
    except Fault as problem:
        outcome = f"Dec engage test stopped: {problem}"
    finally:
        try:
            records.write(CAL_STEPS_FILE, {
                "kind": "Dec engage test", "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "dec": dec, "west": west, "scale": SCALE, "rate": rate,
                "step_ms": {"ra": 0, "dec": round(dec_step * 1000)}, "outcome": outcome,
                "results": results, "looks": looks})
        except OSError:
            pass
    say(outcome)
    return results


def dec_test(cam, seconds, dec, west, gain=None, steps=DEC_TEST_STEPS, rate=GUIDE_RATE, say=print, tick=None):
    """Whether the Dec slack ever ends: north in calibration's steps, `steps`
    of them, the star measured after each, then south the same, nothing
    judged and nothing kept as a calibration. The track goes to
    CAL_STEPS_FILE as a calibration's does (guidegraph.py --calibration
    draws it): flat then a steady climb is slack, and how long it stays
    flat is how big; jumps and stalls are sticking; flat throughout is a
    drive that does not drive (19 November 2026: calibration's 15 steps
    after the slack moved the star 0.3 px, the Dec motor turning at the
    guide rate). Returns the track."""
    motion_check()
    _, dec_step = step_seconds(dec, rate)
    star = first_star(cam, seconds, gain, say, tick=tick)
    looks = []
    c = Calibrator(cam, seconds, gain, say, tick, looks=looks)
    c.where = (star.x, star.y)
    c.still_drift()
    say(f"Dec test at Dec {dec:+.1f}: {steps} north steps of {dec_step:.2f} s, then {steps} south, the star "
        "measured after each")
    outcome = "stopped"
    try:
        start = c.look()
        for direction in ("north", "south"):
            leg_start = c.last
            for k in range(1, steps + 1):
                here = c.step(direction, dec_step)
                if k % 10 == 0:
                    moved = math.hypot(here[0] - leg_start[0], here[1] - leg_start[1]) * SCALE
                    due = k * dec_step * rate
                    say(f"  {direction} {k} steps ({k * dec_step:.0f} s): star moved {moved:.0f}\" of {due:.0f}\" due")
        end = c.last
        outcome = (f"Dec test, {steps} steps each way: the star ended "
                   f"{math.hypot(end[0] - start[0], end[1] - start[1]) * SCALE:.0f}\" from its start")
    finally:
        try:
            records.write(CAL_STEPS_FILE, {
                "kind": "Dec test", "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "dec": dec, "west": west, "scale": SCALE, "rate": rate,
                "step_ms": {"ra": 0, "dec": round(dec_step * 1000)}, "outcome": outcome, "looks": looks})
        except OSError:
            pass
    say(outcome)
    return looks


RATE_FAR = 2.0     # a measured guide rate over twice, or under half, the one sent is refused (A09).
                   # Kept calibrations: 6.8-13.2"/s at 7.1 sent; 32-41"/s on 16-17 December (the
                   # mount's own link, RA only) was not the guide rate at all.


def rate_plausible(label, measured, rate):
    """Refuse a calibration whose measured rate is far from the guide rate
    sent (A09): the star mistaken, cloud, or the pulses not as sent; not a
    rate to guide on, however it is noted."""
    if rate and not rate / RATE_FAR <= measured <= rate * RATE_FAR:
        raise Fault(f"{label} moved the star at {measured:.1f}\"/s for a guide rate of {rate:.1f}\"/s, more than "
                    f"{RATE_FAR:g} times off: not a rate to guide on. Calibration failed; the last good one is kept.")


def ra_only(columns, steps, ra_step, dec_step, dec, west, rate, why, say=print, keep=True):
    """A calibration that guides RA alone: RA's measured columns, and for Dec
    a direction at right angles to RA at the nominal rate, only so the star's
    error can be split into its RA part. "dec_guided" false: the controller
    sends Dec no pulses (Controller.pulses), and verify() checks RA alone."""
    west_col = np.asarray(columns["west"], float)
    unit = west_col / max(float(np.hypot(*west_col)), 1e-9)
    north = np.array([-unit[1], unit[0]]) * rate / SCALE
    columns = dict(columns, north=north, south=-north)
    ra_rate = float(np.hypot(*west_col)) * SCALE / max(math.cos(math.radians(dec)), 0.05)
    rate_plausible("RA", ra_rate, rate)
    cal = {
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **light_path(), "pulses": PATH, "scale": SCALE, "dec": dec, "west": west,
        "columns": {k: [float(v[0]), float(v[1])] for k, v in columns.items()},
        "steps": steps, "step_ms": {"ra": round(ra_step * 1000), "dec": round(dec_step * 1000)},
        "angle_deg": round(math.degrees(math.atan2(west_col[1], west_col[0])), 1), "axes_apart_deg": None,
        "ra_rate": round(ra_rate, 2), "dec_rate": None, "backlash_s": 0.0, "backlash_spread_s": 0.0,
        "dec_after_flip": None, "dec_guided": False, "dec_fault": why,
        "notes": [f"Dec does not follow guide pulses ({why}): RA guided alone, Dec sent no pulses"],
        "usable": True, "first_night_pass": False,
    }
    say(f"  Dec did not follow: {why}")
    say(f"  RA alone (guide rate {ra_rate:.1f}\"/s): RA will be guided, Dec sent no pulses and left to drift")
    if keep:        # the north-only path keeps it only once its own checks pass (CAL-10)
        keep_calibration(cal)
    return cal


CHECK_CLOUD_TRIES = 3     # a check whose star vanished (cloud) is tried again this many times
CHECK_CLOUD_WAIT_S = 60   # seconds between, before a calibration from scratch
def check_through_cloud(check, tick, say, sleep=time.sleep):
    """verify() run as `check`, tried again after CHECK_CLOUD_WAIT_S when its
    star vanished outright (nothing in the window: cloud), up to
    CHECK_CLOUD_TRIES times, before a calibration from scratch (A02; 20
    December 2026, 19:44: a check lost to cloud cost a full calibration).
    A star lost any other way fails the check at once, as before; a motion,
    link or hardware fault is raised."""
    for attempt in range(CHECK_CLOUD_TRIES + 1):
        try:
            return check()
        except Fault as lost:
            if "star was lost" not in str(lost):
                raise
            # A star lost in the check is not a panel lost: the calibration
            # finds a star of its own (16 December 2026: M31-P8).
            failed = (False, f"the check failed ({lost}); a new star and calibration")
            if "no star in the window" not in str(lost) or attempt == CHECK_CLOUD_TRIES:
                return failed
            say(f"  the check's star is gone (cloud?): waiting {CHECK_CLOUD_WAIT_S} s to check again "
                f"({attempt + 1} of {CHECK_CLOUD_TRIES})")
            for _ in range(CHECK_CLOUD_WAIT_S):
                tick()
                sleep(1)
    return failed


RA_CHECK_STEPS = 3      # west steps, then back east, that check RA kept across the pier


def ra_across_pier(cal, dec, west):
    """RA's columns from `cal` for this side of the pier, when the one reason
    not to reuse it is that Dec answered one way on the other side: RA is
    turned round by reuse() and checked by a few steps (A01, 20 December 2026:
    four full calibrations of 5-6 min forced by the pier side alone, RA
    measured again each time). None otherwise."""
    if not cal or cal.get("dec_guided", True) or west is None or west == cal.get("west"):
        return None
    if dec_limited_stale(cal, west) != PIER_STALE:
        return None
    cols, _ = reuse(cal, dec, west)
    if cols is None:
        return None
    return {"west": cols["west"], "east": cols["east"], "steps": (cal.get("steps") or {}).get("west")}


def _ra_kept(c, ra, ra_step, say):
    """The kept RA columns, if a few west steps move the star within
    VERIFY_ANGLE of the kept west column (and as many east bring it back),
    or None: then RA is measured as usual."""
    start = c.look()
    here = start
    for _ in range(RA_CHECK_STEPS):
        here = c.step("west", ra_step)
    moved = np.subtract(here, start)
    c.back("east", ra_step, RA_CHECK_STEPS)
    want = np.asarray(ra["west"], float) * ra_step * RA_CHECK_STEPS
    size, due = float(np.hypot(*moved)), float(np.hypot(*want))
    if size < 0.5 * due or due <= 0:
        say(f"  RA kept from the other side? {RA_CHECK_STEPS} west steps moved {size:.1f} px of {due:.1f}: measured again")
        return None
    angle = math.degrees(math.acos(np.clip(np.dot(moved, want) / (size * due), -1, 1)))
    if angle > VERIFY_ANGLE:
        say(f"  RA kept from the other side? west moved {angle:.0f} degrees off the kept way: measured again")
        return None
    say(f"  RA kept from the other side of the pier, turned round: {RA_CHECK_STEPS} west steps "
        f"{size:.1f} px of {due:.1f}, {angle:.0f} degrees off")
    return ra


def _calibrate(cam, seconds, dec, west, gain, say, rate, tick, looks, one_way=None, ra=None):
    """West and back east, then north and back south (the Dec
    slack taken up first), then two short Dec reversals to measure the
    slack again. Returns the calibration (also kept in CAL_FILE). With `ra`
    (ra_across_pier) RA is checked by a few steps and kept, not measured."""
    motion_check()
    ra_step, dec_step = step_seconds(dec, rate)
    say(f"calibrating at Dec {dec:+.1f}, {'west' if west else 'east'} of the pier: steps of "
        f"{ra_step * 1000:.0f} ms in RA, {dec_step * 1000:.0f} ms in Dec")
    star = first_star(cam, seconds, gain, say, tick=tick)
    c = Calibrator(cam, seconds, gain, say, tick, looks=looks)
    c.where = (star.x, star.y)
    columns, steps, notes = {}, {}, []
    drift = c.still_drift()
    say(f"  drift with no pulses: {drift[0]:+.3f}, {drift[1]:+.3f} px/s ({np.hypot(*drift) * SCALE * 60:.0f}\"/min), "
        "taken off every leg")

    kept = _ra_kept(c, ra, ra_step, say) if ra else None
    if kept:
        columns["west"] = np.asarray(kept["west"], float)
        columns["east"] = np.asarray(kept["east"], float)
        steps["west"] = kept.get("steps") or RA_CHECK_STEPS
        notes.append("RA kept from the other side of the pier, turned round and checked; Dec measured")
    else:
        west_points = c.leg("west", ra_step)
        steps["west"] = len(west_points) - 1
        _enough("west", west_points, steps["west"])
        columns["west"] = _rate(west_points, ra_step)
        say(f"  west: {steps['west']} steps, {np.hypot(*columns['west']):.2f} px/s")
        east_points = c.back("east", ra_step, steps["west"])
        _enough("east", east_points, steps["west"])
        columns["east"] = _rate(east_points, ra_step)
        say(f"  east: {steps['west']} steps back, {np.hypot(*columns['east']):.2f} px/s")

    # The Dec slack: north until the star starts to move.
    try:
        start = c.look()
        # Taken up once the star has moved and a step moves it at near the
        # rate due: not on the creep before the gears catch (19 November 2026,
        # 13 steps of creep, then a jump, then the full rate).
        due_px = rate * dec_step / SCALE
        last = start
        moved = 0.0
        crossing = cross(c, "north", "calibrating", rate=rate, dec=dec, west=west)      # long steps first, kept; then judged as before
        running, first_way, previous = 0, 0.0, start
        west_col = np.asarray(columns["west"], float)
        across_ra = np.array([-west_col[1], west_col[0]]) / max(float(np.hypot(*west_col)), 1e-9)
        for n in range(CAL_SLACK_STEPS if crossing else 0):
            pulse = SLACK_PULSE if moved < SLACK_MOVED else dec_step
            here = c.step("north", pulse)
            moved = math.hypot(here[0] - start[0], here[1] - start[1])
            step_px = math.hypot(here[0] - last[0], here[1] - last[1]) * dec_step / pulse
            last = here
            # Engaged only after ENGAGED_STEPS steps in a row at near the rate
            # due, not one: a single step of seeing or drift passed this on
            # 14 December 2026, and the rate was then measured inside the slack
            # (1.3-1.6"/s of 7 over the mount's link).
            # And across RA, the same way each time: a step along RA, or back
            # the other way, is not Dec engaging (wrong-way and sideways moves
            # are on record: docs/dec-investigation.md).
            across = float(np.dot(np.subtract(here, previous), across_ra)) * dec_step / pulse
            same_way = running == 0 or across * first_way > 0
            good = (moved >= SLACK_MOVED and step_px >= SLACK_RATE_SHARE * due_px
                    and abs(across) >= SLACK_RATE_SHARE * due_px and same_way)
            if good and running == 0:
                first_way = across
            running = running + 1 if good else 0
            previous = here
            if running >= ENGAGED_STEPS:
                break
        else:
            raise Fault(f"{CAL_SLACK_STEPS} north steps of {dec_step:.2f} s did not move the star: "
                        "Dec slack longer than that, north not moving the star across RA, or the north pulses not reaching the mount.")
        say(f"  Dec slack taken up after {n + 1} north steps")
        north_points = c.leg("north", dec_step)
        steps["north"] = len(north_points) - 1
        _enough("north", north_points, steps["north"])
    except Fault as problem:
        # RA measured well and Dec did not follow: keep RA and guide it alone,
        # Dec sent no pulses at all, never pulses from a rate that is noise
        # (19 November 2026: the person, "it is what it is"; the Dec motor
        # turned at the guide rate and the tube did not follow).
        # North failed: south is tried on its own before Dec is given up
        # (G05). Its direction is what this leg measures; RA's is known.
        # Not when north only was asked for (--dec-one-way north): that is kept.
        south_cal = None if one_way == "north" else south_alone(
            c, columns, steps, ra_step, dec_step, dec, west, rate, str(problem), say)
        if south_cal is not None:
            return south_cal
        return ra_only(columns, steps, ra_step, dec_step, dec, west, rate, str(problem), say)
    columns["north"] = _rate(north_points, dec_step)
    north_strength = float(np.hypot(*columns["north"]))
    say(f"  north: {steps['north']} steps, {north_strength:.2f} px/s")

    unit = columns["north"] / north_strength
    # Only a test from this side of the pier: across it the motor's turn is
    # the other way on the sky (CAL-08, CAL-14). Unknown side: none.
    lash = mount_lash("west" if west else "east") if isinstance(west, bool) else None
    if one_way == "north" and lash is None:
        # Asked for north only (--dec-one-way north): south is never sent,
        # with or without a kept test (CAL-15).
        lash = {"lost_arcsec": None, "when": "this run", "side": None, "asked": True}
    if lash is not None:
        # Measured on the star by mount.py dectest, or asked for: a reversal
        # is not sent into; north is guided one way only.
        say("  north only, as asked: south not tried" if lash.get("asked") else
            f"  Dec reversal lost {lash['lost_arcsec']:.0f}\" in the dectest of {lash['when']}: south not tried")
        south_points, runs, moved_any = [], [], 0
    else:
        south_points = c.back("south", dec_step, steps["north"])
        slacks = [_slack_of(south_points, dec_step, north_strength, -unit)]
        # The south column from the steps after the slack, as the motor turns as fast either way.
        moving = [i for i in range(1, len(south_points))
                  if np.dot(np.subtract(south_points[i], south_points[i - 1]), -unit) > 0.5 * north_strength * dec_step]
        # Three steps running that moved it: a drive that answers once and stalls
        # again is not taken for a south that works.
        runs = [i for i in moving if i + 1 in moving and i + 2 in moving]
        moved_any = len(moving)
        moving = [i for i in moving if runs and i >= runs[0]]
    if not runs:
        # South did not move the star: a Dec that answers one way only (19-20
        # November 2026, the failing way flipping with the balance) is not
        # given a south made up from north and guided both ways. RA alone, as
        # when north fails.
        cal = ra_only(columns, steps, ra_step, dec_step, dec, west, rate,
                      "north only, as asked" if lash and lash.get("asked") else
                      f"the dectest of {lash['when']} lost {lash['lost_arcsec']:.0f}\" on reversal: Dec "
                      "guided north only" if lash else
                      f"{len(south_points) - 1} south steps moved the star in {moved_any}, never three "
                      "running: Dec answered north only", say, keep=False)
        cal["notes"].extend(notes)
        # North was measured, so north can be guided one way only, against a
        # drift that carries the star south (Gary, 20 November 2026: guide
        # Dec one way, against the drift, so the motor never turns back into
        # the slack). guide() uses it by itself (2 December 2026); against a
        # drift north it simply sends nothing. South is north turned round, only to
        # split the star's error into its two parts.
        north = [float(v) for v in columns["north"]]
        # The same test of the two axes as a full calibration (CAL-07): north
        # at right angles to west, or the measurement is not kept.
        apart = math.degrees(math.acos(np.clip(
            np.dot(columns["west"], columns["north"]) / (np.hypot(*columns["west"]) * north_strength), -1, 1)))
        # One-way north is pulsed only to push the star back, split on the
        # measured columns, so a skew between them costs a little cross-talk,
        # not a wrong correction: it is trusted out to ONE_WAY_APART. On this
        # mount RA's west leg is weak (0.27 px/s against east's 1.0) and the
        # axes measure 110-114 degrees apart every night; the 20:10
        # calibration at 114 guided M31 with 24 of 25 frames kept, and the
        # 10-degree rule then left M33's Dec unguided (5 December 2026).
        if abs(apart - 90) > APART_MOST:
            # Not a calibration at all: north moved the star nearly along RA
            # (16 December 2026: 1 degree apart, guided anyway, a runaway in
            # 10 frames). Wanting Dec guided is not accepting a wrong one.
            why = (f"RA and Dec moved the star {apart:.0f} degrees apart, more than {APART_MOST} from square: "
                   "north did not move the star across RA; Dec NOT guided, RA only")
            say(f"  REFUSED: {why}")
            cal["dec_fault"] = why
            cal["axes_apart_deg"] = round(apart, 1)
            cal["notes"].append(why)
            keep_calibration(cal)
            return cal
        if abs(apart - 90) > ONE_WAY_APART:
            # Skewed but across RA: the columns are used as measured, not
            # assumed square, so north still pulls the star back (5 December
            # 2026: 114 degrees guided M31, 24 of 25 frames kept).
            say(f"  RA and Dec moved the star {apart:.0f} degrees apart, more than {ONE_WAY_APART} from square: "
                "north guided as measured even so; watch the Dec error")
            cal["notes"].append(f"axes {apart:.0f} degrees apart, guided as measured")
        cal["axes_apart_deg"] = round(apart, 1)
        if south_points:
            # South was tried and left the drive in its slack: north is taken
            # up again before guiding, so the first corrections are not lost
            # in it (CAL-03).
            # Engaged only when steps running move the star at near the
            # measured north rate, as the first slack was judged (CAL-11).
            due_px = north_strength * dec_step
            last, running = c.look(), 0
            for n in range(CAL_SLACK_STEPS):
                here = c.step("north", dec_step)
                along = float(np.dot(np.subtract(here, last), unit))
                last = here
                running = running + 1 if along >= SLACK_RATE_SHARE * due_px else 0
                if running >= 3:
                    break
            else:
                raise Fault(f"{CAL_SLACK_STEPS} north steps after the south ones did not take the Dec slack up "
                            "again: calibration failed; the last good one is kept.")
            say(f"  north taken up again after the south steps ({n + 1} steps)")
        # The drive as measured, apart from what guiding compensates (CAL-04):
        # one-way guiding sends no reversal, so backlash_s stays 0.
        cal["dec_mechanical"] = lash or {"lost_arcsec": None, "why": "south never followed in calibration"}
        # Whether north can hold this drift at all (CAL-06): a north pulse
        # moves the star along "north"; the star's own Dec drift that way
        # needs south corrections, which this mount cannot give.
        cal.update(dec_viability(columns["west"], columns["north"], c.drift, "north", say))
        way = "north"
        # Only when north cannot hold it: a drift too small to tell from
        # zero stays north, so noise never picks the way.
        if cal.get("dec_needs") == "south" and drift_sure(cal) and one_way != "north":
            # The drift here needs south corrections: the slack is crossed
            # once, to the south side, and Dec is guided south only
            # (6 December 2026: M31 sat 10" off on the side north cannot
            # push, its calibration saying south was needed).
            south = engage(c, "south", dec_step, -unit, north_strength, 2 * CAL_SLACK_STEPS, west=west)
            if south is not None:
                way = "south"
                columns["south"] = south
                strength = float(np.hypot(*south))
                north = [-float(south[0]), -float(south[1])]
                cal.update(dec_viability(columns["west"], north, c.drift, "south", say))
                north_strength = strength
                say(f"  south taken up and measured ({strength:.2f} px/s): Dec guided south only, against the drift")
            # Back after a failed turn: how far through the slack it got is
            # unknown, so nothing is sent blind (G30).
            elif engage(c, "north", dec_step, unit, north_strength, 2 * CAL_SLACK_STEPS, west=west,
                        reversal=False) is None:
                raise Fault("south could not be taken up, nor north again after it: calibration failed; "
                            "the last good one is kept.")
            else:
                say("  south did not take up; north taken up again and guided north only")
        cal["columns"]["north"] = north
        cal["columns"]["south"] = [-north[0], -north[1]]
        cal["dec_rate"] = round(north_strength * SCALE, 2)
        cal["dec_works"] = way
        cal["notes"].append(f"{way} measured: Dec guided {way} only")
        say(f"  {way} measured ({cal['dec_rate']:.1f}\"/s): Dec guided {way} only")
        keep_calibration(cal)
        return cal
    columns["south"] = _rate(south_points[moving[0] - 1:], dec_step)
    for direction, sign in (("north", 1), ("south", -1)):
        points = c.back(direction, dec_step, CAL_REVERSAL_STEPS)
        slacks.append(_slack_of(points, dec_step, north_strength, sign * unit))
    backlash = float(np.mean(slacks))
    spread = float(np.std(slacks))
    capped = any(s >= CAL_REVERSAL_STEPS * dec_step * 0.95 for s in slacks[1:])
    say(f"  Dec slack: {', '.join(f'{s:.2f}' for s in slacks)} s; {backlash:.2f} +/- {spread:.2f} s"
        + (" (at least: a reversal moved nothing)" if capped else ""))
    if capped:
        notes.append("Dec slack may be longer than the reversal steps measured")

    angle = math.degrees(math.atan2(columns["west"][1], columns["west"][0]))
    between = math.degrees(math.acos(np.clip(
        np.dot(columns["west"], columns["north"]) / (np.hypot(*columns["west"]) * north_strength), -1, 1)))
    ra_rate = float(np.hypot(*columns["west"])) * SCALE / max(math.cos(math.radians(dec)), 0.05)
    dec_rate = north_strength * SCALE
    if abs(between - 90) > 10:
        raise Fault(f"RA and Dec moved the star {between:.0f} degrees apart, not 90 +/- 10: the measurement "
                    "is not to be trusted (wind, a slipping clutch, or the star mistaken). Calibration failed; "
                    "nothing kept.")
    # Usable from here. Whether it also meets the first night's pass
    # (docs/autoguiding.md, proof step 1) is said apart: a usable calibration
    # is not a passed commissioning.
    for label, measured in (("RA", ra_rate), ("Dec", dec_rate)):
        rate_plausible(label, measured, rate)
        if abs(measured / rate - 1) > 0.2:
            notes.append(f"{label} guide rate {measured:.1f}\"/s, not within 20 % of {rate:.1f}")
    for leg in ("west", "north"):
        if steps[leg] < CAL_LEAST_STEPS:
            notes.append(f"{leg} took {steps[leg]} steps, under {CAL_LEAST_STEPS}: steps too long")

    cal = {
        "made": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        **light_path(), "pulses": PATH, "scale": SCALE, "dec": dec, "west": west,
        "columns": {k: [float(v[0]), float(v[1])] for k, v in columns.items()},
        "steps": steps, "step_ms": {"ra": round(ra_step * 1000), "dec": round(dec_step * 1000)},
        "angle_deg": round(angle, 1), "axes_apart_deg": round(between, 1),
        "ra_rate": round(ra_rate, 2), "dec_rate": round(dec_rate, 2),
        "backlash_s": round(backlash, 2), "backlash_spread_s": round(spread, 2),
        "dec_after_flip": None, "notes": notes,
        "usable": True, "first_night_pass": not notes,
    }
    say(f"  camera angle {angle:.1f} deg, axes {between:.1f} deg apart, guide rate RA {ra_rate:.1f}\"/s, "
        f"Dec {dec_rate:.1f}\"/s")
    for note in notes:
        say(f"  short of the first night's pass: {note}")
    say("  usable for guiding; " + ("meets the first night's calibration pass" if not notes
                                     else "does NOT meet the first night's calibration pass"))
    keep_calibration(cal)
    return cal


def keep_calibration(cal, path=None):
    import records
    # Whole or not at all: a write cut short must not lose the last good calibration.
    records.write(path or CAL_FILE, cal)


def load_calibration(path=None):
    path = path or CAL_FILE
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


PIER_STALE = "Dec answered one way only on the other side of the pier: measured again on this side"


def dec_limited_stale(cal, west, now=None):
    """Why a calibration that found Dec answering one way or not at all must
    be measured again, or None. guide() picks its Dec mode from the
    calibration, so that must be this side of the pier and this night: across
    the pier which way "north" moves the star is not known until measured
    (a wrong guess would push Dec the wrong way), and a mount worked on since
    (the Dec drive, the thrust bearing) shows its change only to a new
    calibration (2 December 2026)."""
    if not cal or cal.get("dec_guided", True):
        return None
    if west != cal.get("west"):
        return PIER_STALE
    try:
        made = datetime.fromisoformat(cal["made"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return "a Dec-limited calibration with no date: measured again"
    if (now or time.time()) - made > 12 * 3600:
        return "a Dec-limited calibration from an earlier night: measured again in case Dec has changed"
    return None


def reuse(cal, dec, west):
    """The calibration's columns for a target at `dec` on side `west`, or
    (None, why) when it cannot be reused. RA is scaled by
    cos(target Dec)/cos(calibration Dec). Across the pier the camera has
    turned half round, so RA's columns turn round; which way Dec goes is
    taken only from what was measured on this mount (dec_after_flip), never
    assumed: until it is, Dec is left as calibrated and verify() measures
    it before any guiding."""
    if not cal:
        return None, "no calibration kept"
    try:
        from mount import dec_record_since
        newer = dec_record_since(datetime.fromisoformat(cal["made"]).timestamp())
    except Exception:
        newer = None
    if newer:
        # The Dec drive was measured or worked on after this calibration
        # (CAL-12): it describes a drive that may no longer be there.
        return None, (f"the Dec drive was {'changed' if newer.get('kind') == 'changed' else 'measured'} on "
                      f"{newer.get('date')}, after this calibration: measured again")
    if cal.get("pulses", "st4") != PATH:
        # 14 December 2026: the mount's own west moved the star the ST4 wire's east.
        return None, f"made with guide pulses by {cal.get('pulses', 'st4')}, now by {PATH}"
    if {k: cal.get(k) for k in light_path()} != light_path() or abs((cal.get("scale") or 0) - SCALE) > 0.01:
        return None, (f"made with another guide camera, scope or binning (binning {cal.get('binning')}, "
                      f"{cal.get('scale') or 0:.2f}\"/px; now {BIN}, {SCALE:.2f}\"/px)")
    factor = math.cos(math.radians(dec)) / max(math.cos(math.radians(cal["dec"])), 0.05)
    cols = {k: np.array(v, float) for k, v in cal["columns"].items()}
    for k in ("west", "east"):
        cols[k] = cols[k] * factor
    if west != cal["west"]:
        # Dec unknown after a flip: left as it was, and verify() finds out.
        for k in ("west", "east"):
            cols[k] = -cols[k]
        if cal["dec_after_flip"] == "negated":
            for k in ("north", "south"):
                cols[k] = -cols[k]
    return cols, ""


SLACK_PULSE = 5.0     # seconds a Dec step while the slack is crossed and the star has not moved: 570" took about
                      # 50 steps of 1.5 s, a frame after each (3 min); at 5 s it is about 15. Back to the
                      # calibration's own step once the star moves, so engagement is judged as before.
RETURN_MOST = 3.0     # a way back short by more than this many times what is allowed fails the check (5 December
                      # 2026: 1.3, 2.3 and 1.2 times, slack on the reversal, rates fine)
DRIFT_NEGLIGIBLE = 0.05   # "/s: under what the few still frames of calibration can tell from zero
LASH_ONE_WAY = 300.0     # arcsec lost on a Dec reversal above which calibration never reverses
LASH_FRESH_DAYS = 30     # a dectest older than this, or before the Dec drive last changed, is not used


SOUTH_SLOWEST = 0.5  # of the guide rate: a south leg slower than this is not the motor engaged
SMEAR_MOST = 3.0     # arcsec of Dec smear in one science frame said as a warning (about 2.6 pixels)
APART_MOST = 60      # degrees from square past which a one-way calibration is refused: north within 30 of RA
ONE_WAY_APART = 30   # degrees from square the RA and north columns may be for one-way north guiding
MOST_DUTY = 0.5   # share of each second Dec can be pulsed one way and still keep up with the seeing


CONFIRM_MOST_S = 30.0  # seconds of short Dec steps after a crossing to see the gears engaged
SLACK_MOST_S = 150.0   # most seconds of Dec pulses sent to cross the slack before giving up: the slack measured
                       # 540-570" (7.5"/s, about 76 s) with room for a slower motor, whatever the step length


FAST_SLACK_RATE = 120.0  # "/s: the Dec slack crossed through the mount's link at this rate (None: guide pulses; the rollback).
                         # Set from dectest --rate results on the sky (6 December 2026); at most the mount's
                         # SLACK_TEST_RATES largest.
FAST_SLACK_STEP = 60.0   # arcsec sent between looks while crossing fast: the most it can overshoot engagement


ST4_NORTH_MOTOR = {"west": 1, "east": None}   # the Dec motor's way (+1 plus) for an ST4 north pulse, by pier
                                              # side: west measured 6 December 2026 05:10 (guidecam.py pulse:
                                              # north +35.8" on the Dec axis); east not yet, so no fast crossing there


def predicted_slack(west, way):
    """mount.dec_blind for this side, the motor's direction for `way` and
    FAST_SLACK_RATE (G32), or None. Side unknown: None."""
    if west is None:
        return None
    sign = north_motor(west)
    if sign is None:
        return None
    motor = "plus" if (1 if way == "north" else -1) * sign > 0 else "minus"
    try:
        from mount import dec_blind
        return dec_blind("west" if west else "east", motor, FAST_SLACK_RATE)
    except Exception:
        return None


def fast_mover(held=None):
    """A function (way, seconds) turning Dec `way` ("north"/"south") at
    FAST_SLACK_RATE through the mount's own link, or None when off or the
    mount cannot be had. Motor plus is sky north east of the pier and sky
    south west of it (the Dec axis reads past 90 degrees over the pole).
    `held`: the guider's own mount when its pulses go by the mount's link
    (MountPulses). A second Mount is refused the port that one holds
    (16 December 2026: every crossing over the link fell back to guide
    pulses that way, and the measured slack was never sent)."""
    if not FAST_SLACK_RATE:
        return None
    try:
        import mount as scope
        m = held if held is not None else scope.Mount(None, watch=False)
        try:
            west = scope.over_pole(m.axes()[1])
        finally:
            m.let_go()
        north_sign = north_motor(west)
        if north_sign is None:          # not measured on this side: guide pulses, as before
            return None
    except (Exception, SystemExit):
        # SystemExit too: a refusal (the link held by this run's own pulses,
        # MOUNT_IN_USE) is one, and it stopped calibration on 12 December 2026.
        return None
    rate = min(FAST_SLACK_RATE, max(scope.SLACK_TEST_RATES))

    def move(way, seconds):
        """Returns the arcsec the motor counted (its own axis, read round the move)."""
        motion_check()
        # The way a north pulse turns the motor by the path in use (north_motor).
        sign = (1 if way == "north" else -1) * north_sign
        try:
            before = m.axes()[1]
            m.pulse(scope.DEC, sign * rate, seconds, creep=0.0, most=rate)
            return abs(m.axes()[1] - before) * 3600
        finally:
            m.let_go()
    return move


def cross(c, way, why, most_s=SLACK_MOST_S, rate=None, dec=None, west=None, reversal=False):
    """Dec pulsed `way` in SLACK_PULSE steps until the star first moves
    (SLACK_MOVED), at most `most_s` seconds of pulses in all. Each crossing
    is kept in dec-crossings.jsonl beside the calibration (way, seconds pulsed, steps, frames, time taken,
    where the scope pointed) so the slack can be predicted from them (6
    December 2026). True if the star moved."""
    begun, sent, n = time.monotonic(), 0.0, 0
    moved, problem = False, None
    fast = fast_mover(getattr(getattr(c, "cam", None), "scope", None))
    counted, blind, blind_moved = 0.0, None, None
    last, engaged_fast = None, False
    try:
        start = c.look()
        last = start
        if fast and reversal:
            # A confirmed full reversal: the predicted slack sent at speed in
            # one move, then looked at in FAST_SLACK_STEP steps (G11/G12).
            blind = predicted_slack(west, way)
            if blind:
                if c.tick:
                    c.tick()
                try:
                    counted += fast(way, blind / FAST_SLACK_RATE)
                except StopRequested:
                    raise
                except Exception as error:      # the mount refused (held, a limit): guide pulses instead
                    fast, blind = None, None
                    if hasattr(c, "say"):
                        c.say(f"  fast Dec move refused ({error}): crossing with guide pulses")
                sent = counted / (rate or GUIDE_RATE)
                # What the blind move did to the star, before any more is sent:
                # part of it may already turn the tube (G31).
                after = c.look()
                blind_moved = round(math.hypot(after[0] - start[0], after[1] - start[1]) * SCALE, 1)
                last = after
                if blind and blind_moved >= SLACK_MOVED * SCALE:
                    moved = True
        while (not moved or fast and not engaged_fast) and sent < most_s:
            if fast:
                # Through the mount's own link at FAST_SLACK_RATE, FAST_SLACK_STEP
                # between looks (6 December 2026); counted in guide-rate
                # seconds, so most_s bounds it the same way.
                if c.tick:
                    c.tick()            # a stop order is taken before the move, as c.step does (G27)
                try:
                    counted += fast(way, FAST_SLACK_STEP / FAST_SLACK_RATE)
                except StopRequested:
                    raise
                except Exception as error:      # as above: on with guide pulses, never stuck
                    fast = None
                    if hasattr(c, "say"):
                        c.say(f"  fast Dec move refused ({error}): crossing with guide pulses")
                    continue
                here = c.look()
                # Bounded by what the motor counted, not by what was asked (G26).
                pulse = max(FAST_SLACK_STEP, counted - sent * (rate or GUIDE_RATE)) / (rate or GUIDE_RATE)
            else:
                pulse = min(SLACK_PULSE, most_s - sent)
                here = c.step(way, pulse)
            sent, n = sent + pulse, n + 1
            if fast:
                # Fast, the first movement is only the creep before the gears
                # catch (20 December 2026: stopped at 62-124", then 88-116 s of
                # guide-rate steps took the rest). Carried on fast until one
                # step moves the star at the fast rate's share due: the gears
                # engaged, the overshoot at most one FAST_SLACK_STEP. The
                # guide-rate three-step rule (engaged) confirms it after (A03/A07).
                step_px = math.hypot(here[0] - last[0], here[1] - last[1]) if last is not None else 0.0
                last = here
                if math.hypot(here[0] - start[0], here[1] - start[1]) >= SLACK_MOVED:
                    moved = True
                    if step_px >= SLACK_RATE_SHARE * FAST_SLACK_STEP / SCALE:
                        engaged_fast = True
                        break
                continue
            if math.hypot(here[0] - start[0], here[1] - start[1]) >= SLACK_MOVED:
                moved = True
                break
    except Exception as error:          # kept even when a frame fails part way (G14)
        problem = error
    rate = rate or GUIDE_RATE
    row = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"), "way": way, "why": why,
           "moved": moved, "pulsed_s": round(sent, 1), "pulsed_arcsec": round(sent * rate, 0),
           "rate_arcsec_s": round(rate, 2), "steps": n, "frames": n + 1,
           "took_s": round(time.monotonic() - begun, 1), "dec": dec, "west": west,
           "failed": str(problem) if problem else None,
           "note": ("fast until a step moved the star at the fast rate; confirmed after" if fast else
                    "pulses until the star first moved; engagement confirmed after"),
           "engaged_fast": engaged_fast if fast else None,
           "fast_rate": FAST_SLACK_RATE if fast else None,
           "counted_arcsec": round(counted, 1) if fast else None, "blind_arcsec": blind,
           "blind_moved_arcsec": blind_moved}
    try:
        path = Path(CAL_FILE).parent / "dec-crossings.jsonl"     # beside the calibration it served
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass
    if hasattr(c, "say"):
        c.say(f"  Dec slack {way}: {'star first moved (engagement still to confirm)' if moved else 'star NOT moved'} after {sent:.0f} s of pulses "
              f"({n} steps, {row['took_s']:.0f} s)")
    if problem:
        raise problem
    return moved


def south_alone(c, columns, steps, ra_step, dec_step, dec, west, rate, why, say):
    """North did not move the star: south tried on its own, the slack crossed
    and a leg measured. A calibration guiding Dec south only if south moved
    the star steadily at right angles enough to RA, else None."""
    try:
        if not cross(c, "south", "north failed; trying south", rate=rate, dec=dec, west=west):
            return None
        # South's column is not known yet: engaged along RA's perpendicular,
        # either sense, at SOUTH_SLOWEST of the guide rate at least (A03/A07).
        west_col = np.asarray(columns["west"], float)
        across = np.array([-west_col[1], west_col[0]]) / max(float(np.hypot(*west_col)), 1e-9)
        here0 = c.look()
        probe = c.step("south", dec_step)
        if float(np.dot(np.subtract(probe, here0), across)) < 0:
            across = -across
        if not engaged(c, "south", dec_step, across, SOUTH_SLOWEST * rate / SCALE):
            say("  south crossed but never engaged: three steps running at the rate were not seen")
            return None
        points = c.leg("south", dec_step)
        steps["south"] = len(points) - 1
        _enough("south", points, steps["south"])
    except Fault as problem:
        say(f"  south did not answer either: {problem}")
        return None
    south = _rate(points, dec_step)
    strength = float(np.hypot(*south))
    west_col = np.asarray(columns["west"], float)
    apart = math.degrees(math.acos(np.clip(np.dot(west_col, -south) / (np.hypot(*west_col) * strength), -1, 1)))
    # Checked as north is: at least SOUTH_SLOWEST of the guide rate, and
    # within ONE_WAY_APART of square to RA, or Dec is not guided on it (G05).
    if strength * SCALE < SOUTH_SLOWEST * rate:
        say(f"  south moved the star at {strength * SCALE:.1f}\"/s, under {SOUTH_SLOWEST:.0%} of the guide rate: "
            "not used")
        return None
    if abs(apart - 90) > ONE_WAY_APART:
        say(f"  south moved the star {apart:.0f} degrees from RA, more than {ONE_WAY_APART} from square: not used")
        return None
    cal = ra_only(columns, steps, ra_step, dec_step, dec, west, rate, f"north failed ({why}); south measured",
                  say, keep=False)
    north = [-float(south[0]), -float(south[1])]
    cal["columns"]["north"], cal["columns"]["south"] = north, [float(south[0]), float(south[1])]
    cal["axes_apart_deg"] = round(apart, 1)
    cal["dec_rate"] = round(strength * SCALE, 2)
    cal["dec_works"] = "south"
    cal.update(dec_viability(columns["west"], north, c.drift, "south", say))
    cal.setdefault("notes", []).append("north failed; south measured and guided south only")
    say(f"  north failed; south measured ({cal['dec_rate']:.1f}\"/s, {apart:.0f} degrees from RA): "
        "Dec guided south only")
    keep_calibration(cal)
    return cal


def engaged(c, way, dec_step, along_unit, strength_px_s, most=None):
    """After a crossing, which stops at the star's first movement: Dec steps
    `way` until ENGAGED_STEPS running move the star along `along_unit` at
    SLACK_RATE_SHARE or more of `strength_px_s` (px/s). True when they did,
    within CONFIRM_MOST_S more of pulses, so the crossing's own limit is not
    reset here (G20). One rule for calibration, its check and the turn
    round (A03/A07)."""
    due_px = strength_px_s * dec_step
    limit = max(ENGAGED_STEPS, int(CONFIRM_MOST_S / dec_step))
    last, running = c.look(), 0
    for _ in range(min(most, limit) if most else limit):
        here = c.step(way, dec_step)
        along = float(np.dot(np.subtract(here, last), along_unit))
        last = here
        running = running + 1 if along >= SLACK_RATE_SHARE * due_px else 0
        if running >= ENGAGED_STEPS:
            return True
    return False


def engage(c, way, dec_step, along_unit, strength_px_s, most, west=None, reversal=True):
    """Step Dec `way` until three steps running move the star along
    `along_unit` at near `strength_px_s` (the slack crossed), then measure
    that way's rate over a leg. The rate (px/s, as a column), or None if the
    slack was not crossed in `most` steps."""
    if not cross(c, way, "turning Dec round", rate=strength_px_s * SCALE, west=west, reversal=reversal):
        return None
    if not engaged(c, way, dec_step, along_unit, strength_px_s, most):
        return None
    points = c.leg(way, dec_step)
    if len(points) < 3:
        return None
    return _rate(points, dec_step)


DRIFT_SURE = 0.025    # "/s: a drift this big is taken as real for choosing Dec's way (G03): apart from whether
                      # it matters, which is per science frame (0.025"/s is 7.5" in 300 s). M31 at 00:19 on 6
                      # December 2026 measured 0.03 needing south, called negligible; it ran 10" to 40".


DRIFT_MOST = 1.0      # "/s (60"/min): past this a measured drift is not believed (A04)


def drift_sure(cal):
    """The calibration's Dec drift is big enough to tell its way from zero,
    and not so big it cannot be real (A04): the way is then chosen by it,
    however small its effect on one frame."""
    return DRIFT_SURE <= (cal.get("dec_drift_arcsec_s") or 0) <= DRIFT_MOST


def dec_viability(west_col, north_col, drift_px_s, one_way, say=print):
    """Whether one-way Dec guiding (`one_way` "north" or "south") can hold
    the star's own drift here: the drift split onto the measured RA and Dec
    columns (not assumed at right angles, CAL-19), as seconds of Dec pulse
    per second. Drift that needs the other way's pulses cannot be held;
    drift needing more than MOST_DUTY of each second cannot be kept up with.
    Returns the fields kept with the calibration (CAL-06, CAL-16)."""
    m = np.column_stack([np.asarray(west_col, float), np.asarray(north_col, float)])
    try:
        _, dec_s = np.linalg.solve(m, -np.asarray(drift_px_s, float))   # pulses that cancel the drift
    except np.linalg.LinAlgError:
        return {"dec_viable": None, "dec_duty": None}
    # dec_s > 0: north pulses cancel it; < 0: south ones would.
    need = "north" if dec_s > 0 else "south"
    rate = float(np.hypot(*north_col)) * SCALE
    drift_dec = abs(dec_s) * rate                                     # "/s of Dec drift
    duty = abs(float(dec_s))
    if drift_dec <= DRIFT_NEGLIGIBLE:
        viable, words = True, f"Dec drift {drift_dec:.3f}\"/s: negligible"
    elif need != one_way:
        viable, words = False, (f"Dec drifts {drift_dec:.3f}\"/s needing {need} corrections; {one_way}-only "
                                "guiding cannot hold it: Dec will drift")
    elif duty > MOST_DUTY:
        viable, words = False, (f"Dec drifts {drift_dec:.3f}\"/s, needing {duty:.0%} of each second pulsed "
                                f"{need}: more than the {MOST_DUTY:.0%} it can keep up with")
    else:
        viable, words = True, f"Dec drift {drift_dec:.3f}\"/s, held by {duty:.0%} of each second pulsed {need}"
    say(("  WARNING: " if not viable else "  ") + words)
    return {"dec_viable": viable, "dec_drift_arcsec_s": round(drift_dec, 3), "dec_needs": need,
            "dec_duty": round(duty, 3), "dec_viability": words}


def mount_lash(side):
    """The newest Dec test (mount.py dectest, cache/dec-tests.jsonl) when it
    says a reversal loses more than LASH_ONE_WAY and is still to be trusted:
    under LASH_FRESH_DAYS old and newer than the last change to the Dec
    drive (`./mount.py dectest --changed`). None otherwise, and calibration
    measures for itself. 5 December 2026: every calibration sent the star
    into 530" of slack already measured."""
    try:
        from mount import dec_lash
        return dec_lash(LASH_ONE_WAY, LASH_FRESH_DAYS, side)
    except Exception:
        return None


def verify(cam, seconds, cal, cols, west, gain=None, say=print, tick=None, one_way=None, dec=None):
    """_verify, said on the status page while it runs."""
    import activity
    with activity.doing("Checking the guider's calibration", "a minute or two before imaging starts"):
        return _verify(cam, seconds, cal, cols, west, gain, say, tick, one_way, dec)


def _check_engaged(c, way, dec_step, cols, cal, west):
    """engaged() for the check, along the way's kept column. Across the pier
    with Dec's turn not yet known, along either sense of it (the check then
    finds which)."""
    col = np.asarray(cols[way], float)
    strength = float(np.hypot(*col))
    if strength <= 0:
        return False
    unit = col / strength
    if west != cal.get("west") and cal.get("dec_after_flip") is None:
        # Which sense is not known yet: the first step's way is taken as it.
        here0 = c.look()
        probe = c.step(way, dec_step)
        if float(np.dot(np.subtract(probe, here0), unit)) < 0:
            unit = -unit
    return engaged(c, way, dec_step, unit, strength)


def _verify(cam, seconds, cal, cols, west, gain=None, say=print, tick=None, one_way=None, dec=None):
    """The check on a reused calibration: VERIFY_STEPS steps west and back,
    north and back. Each must go the way the columns say, within
    VERIFY_ANGLE degrees and VERIFY_SIZE of the strength. Across the pier
    with Dec not yet known, a north move exactly reversed is recorded as
    what this mount does, once its strength has matched too. The way back
    is checked as well: within RETURN_PX of where it started plus what the
    calibration predicts it falls short by: for RA the difference between
    its west and east rates, for Dec the measured slack. Returns
    (True, "") or (False, why)."""
    ra_step, dec_step = (cal["step_ms"]["ra"] / 1000, cal["step_ms"]["dec"] / 1000)
    if dec is not None:
        # The target's Dec, not the calibration's: RA's step lengthens by
        # 1/cos(Dec), so the check moves the star as far as calibration did
        # (A06). The columns (reuse) are already scaled to this Dec.
        ra_step, dec_step = step_seconds(dec, cal.get("rate") or GUIDE_RATE)
    star = first_star(cam, seconds, gain, say, tick=tick)
    c = Calibrator(cam, seconds, gain, say, tick)
    c.where = (star.x, star.y)
    c.still_drift()             # the kept columns are without drift; so must the check be
    results = {}
    # A calibration that kept RA alone checks RA alone: Dec is never pulsed.
    # Asked for one way only, or calibrated that way: Dec is checked that way
    # alone below, never both ways (CAL-17).
    asked_way = one_way
    one_way = one_way or (cal.get("dec_works") if not cal.get("dec_guided", True) else None)
    checked = (("west", ra_step), ("north", dec_step)) if cal.get("dec_guided", True) and not one_way \
        else (("west", ra_step),)
    for direction, step in checked:
        start = c.look()
        if direction == "north":                    # the slack first, as in calibration
            if not cross(c, "north", "checking a calibration", rate=cal.get("dec_rate"), west=west):
                return False, "north did not take up the Dec slack"
            if not _check_engaged(c, "north", dec_step, cols, cal, west):
                return False, "north did not engage: no three steps running at the calibrated rate"
            start = c.look()
        end = c.back(direction, step, VERIFY_STEPS)[-1]
        home = c.back(OPPOSITE[direction], step, VERIFY_STEPS)[-1]
        results[direction] = np.subtract(end, start) / (VERIFY_STEPS * step)
        results[OPPOSITE[direction]] = np.subtract(home, end) / (VERIFY_STEPS * step)
        missed = math.hypot(home[0] - start[0], home[1] - start[1])
        # East is not west reversed: on this mount an east pulse moves the
        # star slower than a west one (calibrated 10 Nov 2026: W 0.82, E 0.65
        # px/s), so the way back falls short by the difference, which the
        # calibration already measured: (west + east) over the same time.
        if direction == "north":
            expected_miss = cal.get("backlash_s", 0.0) * float(np.hypot(*cols["north"]))
        else:
            expected_miss = float(np.hypot(*(cols["west"] + cols["east"]))) * VERIFY_STEPS * step
        allowed = RETURN_PX + expected_miss
        if missed > RETURN_MOST * allowed:
            return False, (f"{OPPOSITE[direction]} did not bring the star back: {missed:.1f} px from where "
                           f"it started, more than {RETURN_MOST:g} times the {allowed:.1f} allowed")
        if missed > allowed:
            # Said, not refused: the rates are what guiding uses, and they
            # are checked below. A short way back is slack taken up on the
            # reversal, which guiding meets all night anyway. Every reuse on
            # 5 December 2026 failed here (missed 1.4, 3.4 and 3.1 px, allowed
            # 1.1, 1.5 and 2.5) and each cost a full calibration of 7-10
            # minutes with the star's rates fine.
            say(f"  check: {OPPOSITE[direction]} brought the star back to {missed:.1f} px of where it "
                f"started (more than {allowed:.1f}): slack on the reversal; the rates decide")
            cal.setdefault("verify_notes", []).append(f"{OPPOSITE[direction]} return short {missed:.1f} px")
    if one_way in ("north", "south") and one_way in cols:
        # Guided one way only (north-only): that way is checked too, the
        # slack first, and never reversed into the known backlash. Before
        # 5 December 2026 a north-only calibration was reused on RA's check
        # alone, and north guided unchecked.
        start = c.look()
        if not cross(c, one_way, "checking a one-way calibration", rate=cal.get("dec_rate"), west=west):
            return False, f"{one_way} did not take up the Dec slack"
        if not _check_engaged(c, one_way, dec_step, cols, cal, west):
            return False, f"{one_way} did not engage: no three steps running at the calibrated rate"
        start = c.look()
        end = c.back(one_way, dec_step, VERIFY_STEPS)[-1]
        results[one_way] = np.subtract(end, start) / (VERIFY_STEPS * dec_step)
    say("  check: " + ", ".join(f"{k} {v[0]:+.2f},{v[1]:+.2f} px/s" for k, v in results.items()))
    measured_now = None             # Dec after a flip, if this check is what found it out
    for direction, got in results.items():
        want = -cols[direction] if direction == "south" and measured_now == "negated" else cols[direction]
        strength, expected = float(np.hypot(*got)), float(np.hypot(*want))
        if direction == "south" and one_way != "south":
            # The way back after a reversal: shortened by the slack by design,
            # so only its direction is judged.
            off = math.degrees(math.acos(np.clip(np.dot(got, want) / max(strength * expected, 1e-9), -1, 1)))
            if strength < 0.1 * expected or off > 90:
                return False, f"south did not move the star back towards where it came from ({off:.0f} degrees off)"
            continue
        if abs(strength / max(expected, 1e-9) - 1) > VERIFY_SIZE:
            return False, f"{direction} moved the star {strength:.2f} px/s against {expected:.2f}"
        off = math.degrees(math.acos(np.clip(np.dot(got, want) / max(strength * expected, 1e-9), -1, 1)))
        # The Dec way guided (south too, 6 December 2026) is the one that
        # finds out what a flip does to Dec on this mount.
        if direction == (one_way if one_way in ("north", "south") else "north") \
                and west != cal["west"] and cal.get("dec_after_flip") is None:
            what = "same" if off < VERIFY_ANGLE else "negated" if off > 180 - VERIFY_ANGLE else None
            if what is None:
                return False, f"north went {off:.0f} degrees from either way it could"
            cal["dec_after_flip"] = measured_now = what
            keep_calibration(cal)
            if what == "negated":
                # Used from here on, for the drift's way and for guiding (G22).
                for k in ("north", "south"):
                    cols[k] = -np.asarray(cols[k], float)
            say(f"  after a flip, Dec on this mount: {what}; kept")
            continue
        if off > VERIFY_ANGLE:
            return False, f"{direction} went {off:.0f} degrees off the calibrated way"
    if one_way in ("north", "south"):
        # Tonight's drift on this target, against the way Dec can be pulsed
        # (CAL-16): kept with the calibration for the imaging supervisor.
        cal.update(dec_viability(cols["west"], cols["north"], c.drift, one_way, say))
        keep_calibration(cal)
        if drift_sure(cal) and cal.get("dec_needs") != one_way and not asked_way:
            # The drift here needs the other way: RA's calibration stands;
            # only Dec is turned round, the slack crossed once and the new
            # way measured (6 December 2026), not a full calibration.
            other = cal["dec_needs"]
            unit_now = np.asarray(cols[one_way], float)
            strength = float(np.hypot(*unit_now))
            say(f"  the drift here needs {other} corrections: taking up the Dec slack {other}")
            rate_px = engage(c, other, dec_step, -unit_now / max(strength, 1e-9), strength, 2 * CAL_SLACK_STEPS, west=west)
            if rate_px is None:
                # Back the way it was, so Dec is guided at least as before.
                back = engage(c, one_way, dec_step, unit_now / max(strength, 1e-9), strength, 2 * CAL_SLACK_STEPS,
                              west=west, reversal=False)        # after a failed turn: no blind move (G30)
                if back is None:
                    return False, f"{other} did not take up, nor {one_way} again: a full calibration"
                say(f"  WARNING: {other} did not take up; guided {one_way} again, which cannot hold this drift")
                return True, ""
            got = float(np.hypot(*rate_px))
            off = math.degrees(math.acos(np.clip(np.dot(rate_px, -unit_now) / max(got * strength, 1e-9), -1, 1)))
            if abs(got / max(strength, 1e-9) - 1) > VERIFY_SIZE or off > VERIFY_ANGLE:
                return False, f"{other} moved the star {got:.2f} px/s, {off:.0f} degrees off: a full calibration"
            way = [float(rate_px[0]), float(rate_px[1])]
            north = way if other == "north" else [-way[0], -way[1]]
            # Kept in the calibration's own frame: reuse() turns it again for
            # this side of the pier, so a turn measured across a flip is
            # turned back first, or it would be turned twice (G22).
            flipped = west != cal["west"] and cal.get("dec_after_flip") == "negated"
            kept_north = [-north[0], -north[1]] if flipped else north
            cal["columns"]["north"], cal["columns"]["south"] = kept_north, [-kept_north[0], -kept_north[1]]
            cal["dec_works"] = other
            cal["dec_rate"] = round(got * SCALE, 2)
            cal.update(dec_viability(cols["west"], north, c.drift, other, say))
            cal.setdefault("notes", []).append(f"Dec turned to {other} on reuse, {datetime.now():%H:%M}")
            keep_calibration(cal)
            cols[other], cols[one_way] = np.asarray(rate_px, float), -np.asarray(rate_px, float)
            cols["north"] = np.asarray(north, float)
            say(f"  Dec now guided {other} only ({cal['dec_rate']:.1f}\"/s), RA's calibration kept")
    return True, ""


# ------------------------------------------------------------ the loop

class Controller:
    """Each frame's error (px from the lock) to pulses (signed seconds on
    RA and Dec: + is west and north): RA by hysteresis, Dec by resist
    switch, the Dec slack partly taken up on a reversal and adjusted by
    what follows, and the limits that make a fault."""

    def __init__(self, cols, backlash=0.0, spread=0.0, exposure=2.0, one_way=None, stuck_s=None, dec_guided=True):
        self.columns = {AXIS_SIGN[k]: np.asarray(v, float) for k, v in cols.items()}
        self.backlash, self.spread, self.exposure = backlash, spread, exposure
        self.dec_guided = dec_guided    # False: a calibration that kept RA alone (ra_only); Dec gets no pulses
        self.one_way = {"north": 1, "south": -1}.get(one_way)
        self.stuck_s = stuck_s          # the cap on Dec pulses unanswered, seconds; None: no cap
        self.dec_from = None            # (sign, |error| px) where the present run of Dec pushes began
        self.unanswered = 0.0           # Dec pulse seconds sent since then
        self.ra_last = 0.0
        self.dec_dir = None
        self.dec_waiting = 0
        self.slack_share = SLACK_START
        self.slack_most = (backlash + spread) / backlash if backlash > 0 else 0.0
        self.reversed_with = None       # the Dec error before a reversal with slack taken up
        self.reset_limits()

    def reset_limits(self):
        """The three limits start again: only on an acknowledged relock."""
        self.sent = {"RA": 0.0, "Dec": 0.0}
        self.far_frames = 0
        self.saturated = {"RA": (0, 0), "Dec": (0, 0)}     # (sign, frames running at the longest)

    def strength(self, axis, sign):
        return float(np.hypot(*self.columns[(axis, sign)]))

    def axis_errors(self, error):
        """The correction each axis needs to bring the star back, in guide
        px along that axis (signed: + west / north)."""
        seconds = guidemath.solve(self.columns, -np.asarray(error, float))
        return [s * self.strength(axis, 1 if s >= 0 else -1) for axis, s in zip(("RA", "Dec"), seconds)]

    def ra(self, x):
        if abs(x) < RA_MIN_MOVE:
            out = 0.0
        else:
            out = ((1 - RA_HYSTERESIS) * x + RA_HYSTERESIS * self.ra_last) * RA_AGGRESSION
        self.ra_last = out
        return out

    def dec(self, y):
        """The Dec move in px, and whether it reverses the Dec motor."""
        if self.reversed_with is not None:
            before = self.reversed_with
            self.reversed_with = None
            if y * before < 0 and abs(y) > DEC_MIN_MOVE:
                self.slack_share = max(self.slack_share - 0.1, 0.0)            # overshot
            elif y * before > 0 and abs(y) > 0.7 * abs(before):
                self.slack_share = min(self.slack_share + 0.1, self.slack_most)  # barely moved
        if abs(y) < DEC_MIN_MOVE:
            return 0.0, False
        want = 1 if y > 0 else -1
        if self.one_way and want != self.one_way:
            return 0.0, False
        if self.dec_dir is None or want == self.dec_dir:
            self.dec_dir, self.dec_waiting = want, 0
            return y * DEC_AGGRESSION, False
        self.dec_waiting += 1
        if self.dec_waiting >= DEC_SWITCH_FRAMES or abs(y) > DEC_FAST * DEC_MIN_MOVE:
            self.dec_dir, self.dec_waiting = want, 0
            self.reversed_with = y
            return y * DEC_AGGRESSION, True
        return 0.0, False

    def pulses(self, error):
        """Signed seconds (RA, Dec) for this frame, and what was decided."""
        error = np.asarray(error, float)
        if self.dec_guided:
            far = np.hypot(*error) > ERROR_FAULT_PX
        else:
            # RA alone guided: Dec is left to drift, so it is held only to the
            # wider DEC_DRIFT_PX (the framing), and RA to the usual limit. On
            # 1-2 December 2026 Dec's slow drift reached 15 px about once an
            # hour and ended each run while RA stayed within 2".
            ra_px, dec_px = self.axis_errors(error)
            far = abs(ra_px) > ERROR_FAULT_PX or abs(dec_px) > DEC_DRIFT_PX
        self.far_frames = self.far_frames + 1 if far else 0
        if self.far_frames >= ERROR_FAULT_FRAMES:
            raise Fault(f"The star has been over {ERROR_FAULT_PX} px from the lock for {self.far_frames} frames.")
        ra_px, dec_px = self.axis_errors(error)
        ra_move = self.ra(ra_px)
        dec_move, reversal = self.dec(dec_px)
        seconds = []
        for axis, move in (("RA", ra_move), ("Dec", dec_move)):
            sign = 1 if move >= 0 else -1
            seconds.append(move / self.strength(axis, sign) if move else 0.0)
        if reversal and self.backlash > 0:
            seconds[1] += math.copysign(self.slack_share * self.backlash, seconds[1])
        held = self.hold_dec(dec_px, seconds[1])
        if held or not self.dec_guided:
            seconds[1] = 0.0
        wanted = list(seconds)
        seconds = [max(-LONGEST_PULSE, min(LONGEST_PULSE, s)) for s in seconds]
        total = abs(seconds[0]) + abs(seconds[1])
        if total > self.exposure:
            seconds = [s * self.exposure / total for s in seconds]
        for axis, want in zip(("RA", "Dec"), wanted):
            sign, run = self.saturated[axis]
            at_most = abs(want) >= LONGEST_PULSE
            new_sign = 1 if want > 0 else -1
            self.saturated[axis] = (new_sign, run + 1 if at_most and new_sign == sign else int(at_most))
            if self.saturated[axis][1] >= RUNAWAY_FRAMES:
                raise Fault(f"{RUNAWAY_FRAMES} frames running wanted the longest {axis} pulse the same way: a runaway.")
        for axis, s in zip(("RA", "Dec"), seconds):
            if s:
                self.sent[axis] += s * self.strength(axis, 1 if s > 0 else -1) * SCALE
            # One-way Dec pushes only against the drift, so its corrections
            # add up all night by design (5 December 2026: M31 stopped at
            # 10' with the star held); a runaway there is caught by
            # RUNAWAY_FRAMES and the error limit, not by the sum.
            if abs(self.sent[axis]) > CORRECTION_FAULT and not (axis == "Dec" and self.one_way):
                raise Fault(f"{self.sent[axis] / 60:+.1f}' of {axis} correction since the lock was set, "
                            f"past {CORRECTION_FAULT / 60:.0f}'.")
        if seconds[1] and self.stuck_s:
            self.unanswered += float(abs(seconds[1]))
        return seconds, {"ra_px": ra_px, "dec_px": dec_px, "reversal": reversal,
                         "slack_share": round(self.slack_share, 2), "dec_held": held}

    def hold_dec(self, dec_px, want_s):
        """Whether this frame's Dec pulse is held back: the cap's seconds
        already sent the same way, the error neither down to DEC_MOVED of
        where the pushing began nor grown to DEC_ESCAPE times it."""
        if not self.stuck_s:
            return False
        if not want_s:
            self.dec_from, self.unanswered = None, 0.0     # nothing wanted: the run of pushes is over
            return False
        sign, size = (1 if want_s > 0 else -1), abs(dec_px)
        if (self.dec_from is None or sign != self.dec_from[0] or size <= DEC_MOVED * self.dec_from[1]
                or size >= DEC_ESCAPE * self.dec_from[1]):
            self.dec_from, self.unanswered = (sign, size), 0.0
            return False
        return bool(self.unanswered >= self.stuck_s)


def write_state(state, path=None):
    path = path or STATE_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    scratch = path.with_suffix(f".{threading.get_ident()}.tmp")
    scratch.write_text(json.dumps(state), encoding="utf-8")
    os.replace(scratch, path)


def read_state(path=None):
    try:
        return json.loads((path or STATE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def send(cam, seconds):
    """The pulses, RA then Dec, the second only once the first has ended
    (GuideCamera.pulse returns only then), the motion lock checked before
    each."""
    for (plus, minus), s in zip((("west", "east"), ("north", "south")), seconds):
        if abs(s) >= 0.01:
            motion_check()
            cam.pulse(plus if s > 0 else minus, abs(s))


# ------------------------------------------------- owning the guide camera

def alive(pid):
    try:
        os.kill(int(pid), 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except (TypeError, ValueError, OverflowError):
        return False
    return True


def owner(lock_path=None, info_path=None):
    """Who holds the guide camera ({pid, run, role, started}), or None. The
    kernel's lock on CAMERA_LOCK says whether it is held (it goes when the
    holder's process ends, however it ends); the pid file says by whom."""
    lock_path, info_path = lock_path or CAMERA_LOCK, info_path or PID_FILE
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        try:
            held = json.loads(info_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            held = {}
        return held if isinstance(held, dict) and held else {"pid": None, "role": "unknown"}
    else:
        fcntl.flock(fd, fcntl.LOCK_UN)
        return None
    finally:
        os.close(fd)


class Ownership:
    """The guide camera and its ST4 port held by this process for as long as
    the `with` lasts. Every command that opens the guide camera takes it,
    the guider and the diagnostics alike, so two can never use it at once.
    It is a kernel lock (flock), so it is atomic, and it is let go when the
    process ends, even by a crash or SIGKILL: no stale file to take over."""

    def __init__(self, run=None, role="guider", lock_path=None, info_path=None):
        self.lock_path, self.info_path = lock_path or CAMERA_LOCK, info_path or PID_FILE
        self.run, self.role, self.fd = run, role, None

    def __enter__(self):
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.lock_path, os.O_RDWR | os.O_CREAT, 0o644)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            try:
                held = json.loads(self.info_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                held = {}
            raise interface.Refusal("INVALID_REQUEST", f"The guide camera is in use ({held.get('role', 'unknown')}, "
                                    f"process {held.get('pid')}, run {held.get('run')}): one user at a time."
                                    + (" Stop the guider with ./guidecam.py tell stop." if held.get("role") == "guider"
                                       else "")) from None
        self.fd = fd
        scratch = self.info_path.with_suffix(".tmp")
        scratch.write_text(json.dumps({"pid": os.getpid(), "run": self.run, "role": self.role,
                                       "started": time.time()}), encoding="utf-8")
        os.replace(scratch, self.info_path)
        return self

    def __exit__(self, *exc):
        try:
            held = json.loads(self.info_path.read_text(encoding="utf-8"))
            if held.get("pid") == os.getpid():
                self.info_path.unlink()
        except (OSError, ValueError):
            pass
        if self.fd is not None:
            fcntl.flock(self.fd, fcntl.LOCK_UN)
            os.close(self.fd)
            self.fd = None


def process_start(pid):
    """When process `pid` started (clock ticks since boot, /proc/PID/stat),
    or None if there is no such process. With the pid it names one process:
    a pid can be used again by another once the first has gone."""
    try:
        stat = Path(f"/proc/{int(pid)}/stat").read_text()
    except (OSError, TypeError, ValueError):
        return None
    fields = stat.rsplit(")", 1)[1].split()
    if fields[0] in ("Z", "X"):
        # Dead, waiting only for its parent to read its exit: gone. On 1-2
        # December 2026 a guider ended by SIGTERM stayed a zombie of shoot.py,
        # was taken for "could not be ended", and stopped the run three times.
        return None
    return int(fields[19])


def process_state(pid):
    """What Linux says the process is doing (/proc/PID/status State: "D (disk
    sleep)" is stuck in the kernel, "Z (zombie)" dead and not yet reaped),
    so a guider that would not end says which it was."""
    try:
        for line in Path(f"/proc/{int(pid)}/status").read_text().splitlines():
            if line.startswith("State:"):
                return "state " + line.split(":", 1)[1].strip()
    except (OSError, TypeError, ValueError):
        pass
    return "state unknown"


def terminate(pid, start, wait=10.0, sleep=time.sleep):
    """End a guider that cannot end itself (its loop hung inside the camera
    library: the heartbeat's watch writes `fault` but cannot interrupt the
    call). SIGTERM first; SIGKILL if it is still there after `wait`
    seconds. The kernel then lets go of its lock on the camera.

    Only the process that is still the guider is signalled: `start` is the
    pid_start from its state file, checked before each signal, so a pid
    since used by another process is never touched. Returns True once that
    guider is gone."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        if process_start(pid) != start:
            return True                     # that guider has gone; the pid is not its any more
        try:
            os.kill(int(pid), sig)
        except ProcessLookupError:
            return True
        end = time.monotonic() + wait
        while time.monotonic() < end:
            if process_start(pid) != start:
                return True
            sleep(0.2)
    return process_start(pid) != start


# ------------------------------------------------- the heartbeat

class Heartbeat:
    """The state file, written by the loop whenever something changes and
    by a timer of its own every HEARTBEAT_S, whether or not a frame came
    in. The timer also watches the loop: if the loop has not moved for
    `stuck_after` seconds (the camera or a pulse hung inside the library),
    it writes `fault` and stops beating, so no reader takes a hung guider
    for a working one."""

    def __init__(self, base, stuck_after, path=None, say=print):
        self.path, self.stuck_after, self.say = path, stuck_after, say
        self.fields = dict(base)
        self.lock = threading.Lock()
        self.halt = threading.Event()
        self.moved = time.monotonic()
        self.thread = threading.Thread(target=self._beat, daemon=True, name="guide-heartbeat")

    def start(self):
        self.write()
        self.thread.start()
        return self

    def progress(self):
        self.moved = time.monotonic()

    def update(self, **fields):
        with self.lock:
            self.fields.update(fields, time=time.time())
        self.progress()
        self.write()

    def write(self):
        with self.lock:
            self.fields["heartbeat"] = time.time()
            write_state(self.fields, self.path)

    def _beat(self):
        while not self.halt.wait(HEARTBEAT_S):
            idle = time.monotonic() - self.moved
            if idle > self.stuck_after:
                with self.lock:
                    self.fields.update(state="fault", reason=f"the guide loop has not moved for {idle:.0f} s "
                                       "(the camera or a pulse hung)", time=time.time())
                try:
                    self.write()
                finally:
                    self.say(f"guiding stopped: the loop has not moved for {idle:.0f} s")
                return
            try:
                self.write()
            except OSError:
                pass

    def stop(self):
        self.halt.set()
        if self.thread.is_alive():
            self.thread.join(timeout=2 * HEARTBEAT_S)


def health(state, run=None, now=None):
    """Whether a state read from the file can be trusted: (True, "") or
    (False, why). A heartbeat older than STALE_S, a process that has gone,
    another run than the one expected, or `fault` all fail."""
    now = time.time() if now is None else now
    if not state:
        return False, "no guider state"
    if run is not None and state.get("run") != run:
        return False, f"the state is run {state.get('run')}'s, not {run}'s"
    if not alive(state.get("pid")):
        return False, f"the guider (process {state.get('pid')}) has gone"
    age = now - (state.get("heartbeat") or 0)
    if age > STALE_S:
        return False, f"the guider's heartbeat is {age:.0f} s old"
    if state.get("state") == "fault":
        return False, f"the guider is in fault: {state.get('reason')}"
    return True, ""


# ------------------------------------------------- orders

class StopRequested(Exception):
    """A stop order taken between pulses (calibration, its check, or the loop)."""

    def __init__(self, order):
        super().__init__("a stop order")
        self.order = order


def tell(order, args=(), run=None, folder=None, state_path=None):
    """An order for the running guider: a file of its own in ORDER_DIR,
    named by a random ID and naming the guider's run (the one in the state
    file unless `run` is given), so no order can overwrite another.
    Returns (id, run)."""
    if order not in ORDERS:
        raise interface.Refusal("INVALID_REQUEST", f"Unknown guider order '{order}'. Known: {', '.join(ORDERS)}")
    if run is None:
        state = read_state(state_path)
        ok, why = health(state)
        if not ok:
            raise Fault(f"No guider to tell: {why}.")
        run = state["run"]
    ident = uuid.uuid4().hex
    folder = folder or ORDER_DIR
    folder.mkdir(parents=True, exist_ok=True)
    scratch = folder / f"{ident}.tmp"
    scratch.write_text(json.dumps({"id": ident, "run": run, "order": order, "args": list(args),
                                   "at": time.time()}), encoding="utf-8")
    os.replace(scratch, folder / f"{ident}.order.json")
    return ident, run


def answer_order(order, done, why="", folder=None):
    """An order's result, in a file of its own beside it: written only once
    what it asked for is true."""
    folder = folder or ORDER_DIR
    result = {"id": order["id"], "run": order.get("run"), "order": order.get("order"),
              "outcome": "done" if done else "failed", "reason": why, "at": time.time()}
    scratch = folder / f"{order['id']}.result.tmp"
    scratch.write_text(json.dumps(result), encoding="utf-8")
    os.replace(scratch, folder / f"{order['id']}.result.json")
    (folder / f"{order['id']}.taken.json").unlink(missing_ok=True)
    return result


def wait_for(ident, run, timeout=None, order=None, state_path=None, folder=None, sleep=time.sleep):
    """The result of order `ident` sent to `run`. Only a result with both is
    accepted. A failed result, a guider that stops being healthy (or, for a
    stop, one that ends without answering), or the order's timeout is a
    Fault."""
    folder = folder or ORDER_DIR
    timeout = timeout or ORDER_TIMEOUT.get(order, 30)
    end = time.monotonic() + timeout
    path = folder / f"{ident}.result.json"
    while time.monotonic() < end:
        try:
            done = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            done = None
        if done and done.get("id") == ident and done.get("run") == run:
            if done.get("outcome") != "done":
                raise Fault(f"The guider's {done.get('order')} failed: {done.get('reason')}.")
            return done
        state = read_state(state_path)
        if order == "stop":
            if state and state.get("run") == run and not alive(state.get("pid")):
                raise Fault("The guider ended without answering the stop.")
        else:
            ok, why = health(state, run)
            if not ok:
                raise Fault(f"Waiting for the guider's {order or 'order'}: {why}.")
        sleep(0.2)
    raise Fault(f"The guider did not carry out {order or 'the order'} within {timeout:.0f} s.")


class OrderDesk:
    """The guider's side of the orders: each order file claimed once (by
    renaming it), in the order sent. One for another run, one sent before
    this guider started, or one older than ORDER_STALE_S is answered as
    failed, so its sender hears why rather than waiting."""

    def __init__(self, run, started=None, folder=None, say=print):
        self.run, self.started = run, started or time.time()
        self.folder, self.say = folder or ORDER_DIR, say
        self.folder.mkdir(parents=True, exist_ok=True)
        for old in self.folder.glob("*.result.json"):           # results nobody collected
            try:
                if time.time() - old.stat().st_mtime > 3600:
                    old.unlink()
            except OSError:
                pass

    def answer(self, order, done, why=""):
        answer_order(order, done, why, self.folder)
        self.say(f"  order {order.get('order')}: {'done' if done else 'failed'}" + (f" ({why})" if why else ""))

    def next(self, now=None):
        """The oldest order for this run waiting to be carried out, claimed,
        or None. One at a time: the rest stay unclaimed, and visible, until
        they can be handled."""
        now = time.time() if now is None else now
        found = []
        for path in self.folder.glob("*.order.json"):
            try:
                found.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        found.sort(key=lambda o: (o.get("at") or 0, o.get("id", "")))
        for order in found:
            source = self.folder / f"{order.get('id')}.order.json"
            claimed = self.folder / f"{order.get('id')}.taken.json"
            try:
                os.replace(source, claimed)          # claimed once, by one reader
            except OSError:
                continue
            if order.get("run") != self.run:
                self.answer(order, False, f"sent to run {order.get('run')}; this guider is run {self.run}")
            elif (order.get("at") or 0) < self.started:
                self.answer(order, False, "sent before this guider started")
            elif now - (order.get("at") or 0) > ORDER_STALE_S:
                self.answer(order, False, f"not taken within {ORDER_STALE_S:.0f} s")
            else:
                return order
        return None

    def close(self, why="the guider stopped"):
        """Every order still waiting when the guider ends gets an answer:
        failed, with why, so no sender waits on it until its timeout."""
        for path in self.folder.glob("*.order.json"):
            try:
                order = json.loads(path.read_text(encoding="utf-8"))
                os.replace(path, self.folder / f"{order.get('id')}.taken.json")
            except (OSError, ValueError):
                continue
            if order.get("run") == self.run:
                self.answer(order, False, why)
            else:                                   # not ours to answer: put it back
                os.replace(self.folder / f"{order.get('id')}.taken.json", path)

    def between_pulses(self, doing="calibrating"):
        """For calibration and its check, before every pulse: a stop ends it
        (StopRequested, answered by the caller once the pulses have stopped
        and the camera is let go); any other order is answered as failed."""
        while (order := self.next()) is not None:
            if order.get("order") == "stop":
                raise StopRequested(order)      # later orders stay unclaimed; close() answers them
            self.answer(order, False, f"{doing}: only stop is taken until guiding starts")


# ------------------------------------------------- the loop

def along_ra(ra, dx, dy):
    """The part of a move (pixels) along RA, `ra` being where an RA pulse takes the star."""
    unit = ra / max(float(np.hypot(*ra)), 1e-9)
    along = dx * unit[0] + dy * unit[1]
    return along * unit[0], along * unit[1]


HELPERS_MOST = 8       # other stars averaged with the guide star (PHD2's multi-star guiding)
HELPER_WINDOW = 4      # px: each helper looked for this close to where the guide star says it is
HELPER_AGREE = 1.5     # px: a helper whose error differs from the guide star's by more is not used this frame
HELPER_MISSES = 5      # frames running a helper is missing or disagrees, and it is dropped
HELPERS_LEAST = 2      # fewer helpers agreeing than this, and the guide star is used alone
MASS_CHANGE = 0.5      # a star whose SNR is under half, or over twice, its recent median is not guided on


def pick_helpers(frame, primary, most=HELPERS_MOST):
    """Other stars in the guide frame to average with the guide star, each
    [dx, dy, misses] from it: unsaturated, clear of the edge and of each
    other, SNR at least SNR_FIND. One star's centroid jumps with the seeing;
    the mean of several jumps less, so fewer needless pulses (PHD2 averages
    up to 12; 5 December 2026)."""
    med, noise = background(frame)
    h, w = frame.shape
    chosen = []
    for x, y, raw in _peaks(frame, med + 5 * noise):
        if len(chosen) >= most:
            break
        if raw >= SATURATED or x < EDGE or y < EDGE or x >= w - EDGE or y >= h - EDGE:
            continue
        if math.hypot(x - primary.x, y - primary.y) < NEIGHBOUR \
                or any(math.hypot(x - (primary.x + c[0]), y - (primary.y + c[1])) < NEIGHBOUR for c in chosen):
            continue
        star = measure(frame, x, y)
        if star is None or star.hfd < HFD_LEAST or star.snr < SNR_FIND:
            continue
        chosen.append([star.x - primary.x, star.y - primary.y, 0])
    return chosen


def combined_error(frame, primary, lock, helpers):
    """The guide star's error from the lock, averaged with each helper's that
    agrees with it to HELPER_AGREE; with fewer than HELPERS_LEAST agreeing,
    the guide star's alone (PHD2 falls back the same way). Helpers missing
    or disagreeing HELPER_MISSES frames running are dropped from `helpers`.
    Returns (error, helpers used)."""
    first = (primary.x - lock[0], primary.y - lock[1])
    errors = [first]
    for helper in list(helpers):
        dx, dy = helper[0], helper[1]
        star, _ = follow(frame, (primary.x + dx, primary.y + dy), window=HELPER_WINDOW, least_snr=SNR_LOST)
        if star is not None:
            e = (star.x - lock[0] - dx, star.y - lock[1] - dy)
            if math.hypot(e[0] - first[0], e[1] - first[1]) <= HELPER_AGREE:
                errors.append(e)
                helper[2] = 0
                continue
        helper[2] += 1
        if helper[2] >= HELPER_MISSES:
            helpers.remove(helper)
    if len(errors) - 1 < HELPERS_LEAST:
        return first, 0
    return (float(np.mean([e[0] for e in errors])), float(np.mean([e[1] for e in errors]))), len(errors) - 1


def mass_changed(snr, recent):
    """Why a guide star's brightness says it is not the same star, or None
    (PHD2's star-mass check): a hot pixel, another star or a satellite."""
    if len(recent) < 5:
        return None
    usual = float(np.median(recent))
    if snr < MASS_CHANGE * usual or snr > usual / MASS_CHANGE:
        return f"its brightness changed (SNR {snr:.0f} against a usual {usual:.0f})"
    return None


def not_used(found, where, lost):
    """Why a star found is not guided on, or None: saturated, or too far from
    `where` it last was (unless it is being looked for, `lost`)."""
    if found.peak >= 250:
        return "saturated"
    jump = math.hypot(found.x - where[0], found.y - where[1])
    if lost:
        # Back after cloud: only where it was last seen. 20 December 2026: the red giant's guider took a
        # neighbour 4.2 px off after cloud and sat 40" out in Dec for the rest of the run.
        return f"came back {jump:.1f} px from where it was last seen" if jump > RELOCK_JUMP else None
    return f"jumped {jump:.1f} px" if jump > JUMP else None


def rms_of(errors):
    """The RMS of (RA, Dec) errors in arcseconds, or None with none."""
    if not errors:
        return None
    e = np.array(errors)
    ra_rms, dec_rms = (float(np.sqrt(np.mean(e[:, k] ** 2))) for k in (0, 1))
    return {"ra": round(ra_rms, 2), "dec": round(dec_rms, 2), "total": round(math.hypot(ra_rms, dec_rms), 2)}


def dec_mode(cal, one_way=None):
    """(the one way Dec is guided or None, whether that way was measured to
    work). Asked a way, that way; not asked, a Dec the calibration found
    answering one way only is guided that way; Dec answering both ways is
    guided both ways (dec_guided) and this returns (None, False)."""
    chosen = one_way
    if not chosen and not cal.get("dec_guided", True) and cal.get("dec_works") in ("north", "south"):
        chosen = cal["dec_works"]
    return chosen, bool(chosen) and cal.get("dec_works") == chosen


def guide(cam, cols, cal, seconds=2.0, gain=None, minutes=None, one_way=None, say=print,
          state_path=None, log_folder=None, run_id=None, desk=None, stuck_s=None):
    """The closed loop, with its heartbeat and its orders. Finds a star,
    locks on it and keeps it there until `minutes` pass, a `stop` order,
    Ctrl-C or SIGTERM, or a fault. The state file has the heartbeat every
    second and everything else every frame; each frame is logged to
    guide-DATE.jsonl. The caller holds the camera (Ownership), and answers
    a stop order only once the camera is let go: this returns (the final
    state, the stop order or None)."""
    motion_check()
    run_id = run_id or uuid.uuid4().hex[:8]
    folder = log_folder or LOG_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    log = folder / f"guide-{datetime.now():%Y%m%d}.jsonl"
    # A Dec that answered one way only is guided that way when asked to
    # (cal["dec_works"], 20 November 2026), and not at all otherwise.
    # Not asked either way, a Dec the calibration found answering one way
    # only is guided that way by itself: on 1-2 December 2026 plain --guide
    # sent Dec nothing all night while each run's calibration named north,
    # the drift reached 15 px every hour, and north alone then held Dec to
    # 2.6" RMS (docs/nights/2026-12-02-dec-north-test.md).
    chosen, one_way_ok = dec_mode(cal, one_way)
    ctl = Controller(cols, cal.get("backlash_s", 0.0), cal.get("backlash_spread_s", 0.0), seconds, chosen, stuck_s,
                     dec_guided=cal.get("dec_guided", True) or one_way_ok)
    if one_way_ok and not cal.get("dec_guided", True):
        say(f"guiding Dec {chosen} only: the calibration found Dec answers {chosen} only"
            + ("" if one_way else " (chosen by itself; --dec-one-way not given)"))
    if not ctl.dec_guided:
        say("guiding RA only: the calibration found Dec does not follow guide pulses; Dec is sent none")
    stuck_after = 3 * seconds + 5 + RETRY_S + 2 * LONGEST_PULSE
    desk = desk or OrderDesk(run_id, say=say)
    beat = Heartbeat({"pid": os.getpid(), "pid_start": process_start(os.getpid()), "run": run_id,
                      "exposure": seconds, "state": "starting", "camera_held": True, "dec_one_way": one_way,
                      "dec_stuck_s": stuck_s},
                     stuck_after, state_path, say)
    errors = deque(maxlen=RMS_FRAMES)
    lock, state, reason = None, "starting", ""
    answer = desk.answer

    def starting():
        beat.progress()
        desk.between_pulses("finding the guide star")

    def sigterm(signum, frame):
        raise KeyboardInterrupt

    try:
        previous = signal.signal(signal.SIGTERM, sigterm)
    except ValueError:            # not the main thread
        previous = None
    beat.start()
    resuming = stopping = None
    dithering = None                # a dither order not yet settled: {order, since, good}
    whole = [0.0, 0.0, 0]           # the whole run's squared RA and Dec errors, and how many
    frames = 0                      # guide frames taken: what a reader counts samples by
    try:
        star = first_star(cam, seconds, gain, say, tick=starting)
        lock = where = origin = (star.x, star.y)      # origin: where relock set it; dithers are offsets from it
        helpers, snrs = None, deque(maxlen=20)         # chosen on the first frame after each lock
        say(f"locked on the star at {lock[0]:.1f}, {lock[1]:.1f} (SNR {star.snr:.1f}); guiding")
        lost, state = 0, "guiding"
        beat.update(state=state, lock=list(lock))
        ended = time.monotonic() + minutes * 60 if minutes else None
        while (ended is None or time.monotonic() < ended) and stopping is None:
            beat.progress()
            while (order := desk.next()) is not None:
                name = order.get("order")
                if name == "stop":
                    stopping = order
                    break
                elif name == "pause":
                    cam.stop_pulse()                # no pulse can be running: they finish before this
                    state = "paused"
                    if dithering:                   # it cannot settle with no guide frames
                        answer(dithering["order"], False, "paused before it settled")
                        dithering = None
                    beat.update(state=state, pulses=[0.0, 0.0])
                    answer(order, True)
                elif name == "resume":
                    if state != "paused":
                        answer(order, False, f"not paused ({state})")
                    else:
                        state, lost, resuming = "guiding", 0, order
                        beat.update(state=state)
                elif name == "relock":
                    state = "relocking"
                    beat.update(state=state)
                    def relocking():
                        beat.progress()
                        desk.between_pulses("relocking")     # a stop is taken here too
                    try:
                        star = first_star(cam, seconds, gain, say, patience=RELOCK_PATIENCE, tick=relocking)
                    except StopRequested:
                        answer(order, False, "a stop came first")
                        raise
                    except Fault as why:
                        state = "lost"
                        beat.update(state=state)
                        answer(order, False, why.message)
                    else:
                        lock = where = origin = (star.x, star.y)
                        helpers, snrs = None, deque(maxlen=20)
                        if dithering:
                            answer(dithering["order"], False, "a relock came before it settled")
                            dithering = None
                        ctl.reset_limits()
                        errors.clear()
                        lost, state = 0, "guiding"
                        beat.update(state=state, lock=list(lock), sent_arcsec=ctl.sent)
                        say(f"  relocked on the star at {lock[0]:.1f}, {lock[1]:.1f}")
                        answer(order, True)
                elif name == "dither":
                    # The lock moved to an offset from the origin (never from the
                    # last dither, so the field cannot wander); done once the
                    # star has settled on it.
                    try:
                        dx, dy = (float(v) for v in order.get("args", [])[:2])
                    except (TypeError, ValueError):
                        answer(order, False, "a dither needs DX and DY in guide pixels")
                        continue
                    if state != "guiding":
                        answer(order, False, f"not guiding ({state})")
                    elif math.hypot(dx, dy) > DITHER_MOST_PX:
                        answer(order, False, f"{math.hypot(dx, dy):.1f} px is past the {DITHER_MOST_PX:g} px a "
                                             "dither may go from the origin")
                    else:
                        if not ctl.dec_guided:
                            # RA alone: a lock moved in Dec could never be reached, so
                            # only the dither's RA part is made.
                            dx, dy = along_ra(ctl.columns[("RA", 1)], dx, dy)
                        if dithering:
                            answer(dithering["order"], False, "a newer dither came before it settled")
                        lock = (origin[0] + dx, origin[1] + dy)
                        dithering = {"order": order, "since": time.monotonic(), "good": 0}
                        beat.update(lock=list(lock), dither=[dx, dy])
                        say(f"  dither: lock moved {dx:+.2f}, {dy:+.2f} px from the origin")
                else:
                    answer(order, False, f"unknown order {name}")
            if stopping:
                break                       # no frame and no pulse after a stop
            if dithering and time.monotonic() - dithering["since"] > DITHER_SETTLE_MAX:
                # Still guiding on the moved lock: the dither is made, only slow
                # to settle, and the next frame waits for settling as every frame
                # does (Supervisor.settle marks it if not). 13 November 2026: two
                # Pacman runs ended here on a dither still guiding at 50 s.
                if state == "guiding":
                    answer(dithering["order"], True, f"moved; not settled within {DITHER_SETTLE_MAX:.0f} s, "
                                                     "the next frame waits for it")
                else:
                    answer(dithering["order"], False, f"not settled within {DITHER_SETTLE_MAX:.0f} s ({state})")
                dithering = None
            if state == "paused":
                time.sleep(0.5)
                continue
            frame, times = cam.timed_frame(seconds, gain)
            beat.progress()
            row = {"time": times, "state": state}
            looking = (lock, RELOCK_RADIUS) if state == "lost" else (where, WINDOW)
            found, why = follow(frame, looking[0], looking[1])
            # After any frame without the star, not only once it is called lost: a neighbour could otherwise
            # be taken in the two frames before (the 2 px rule, 20 December 2026).
            if found and (refused := not_used(found, where, state == "lost" or lost > 0)
                          or (state != "lost" and mass_changed(found.snr, snrs))):
                found, why = None, refused
            sent = (0.0, 0.0)
            if found is None:
                lost += 1
                row["rejected"] = why
                if lost >= LOST_FRAMES and state != "lost":
                    state = "lost"
                    if dithering:
                        answer(dithering["order"], False, f"the star was lost before it settled ({why})")
                        dithering = None
                    say(f"  star lost ({why}); no pulses; looking within {RELOCK_RADIUS} px of the lock")
                    if resuming:
                        answer(resuming, False, f"the star was not found after the pause ({why})")
                        resuming = None
            else:
                if state == "lost":
                    say("  star back; guiding")
                lost, state = 0, "guiding"
                where = (found.x, found.y)
                snrs.append(found.snr)
                if helpers is None:
                    helpers = pick_helpers(frame, found)
                    say(f"  {len(helpers)} other stars averaged with the guide star")
                error, used = combined_error(frame, found, lock, helpers)
                row["helpers"] = used
                sent, info = ctl.pulses(error)
                errors.append((info["ra_px"] * SCALE, info["dec_px"] * SCALE))
                whole[0] += (info["ra_px"] * SCALE) ** 2
                whole[1] += (info["dec_px"] * SCALE) ** 2
                whole[2] += 1
                pulsed = time.time()
                send(cam, sent)
                if resuming:
                    answer(resuming, True)
                    resuming = None
                if dithering:
                    near = math.hypot(*error) < DITHER_SETTLED_PX
                    dithering["good"] = dithering["good"] + 1 if near else 0
                    took = time.monotonic() - dithering["since"]
                    if dithering["good"] >= DITHER_SETTLED_FRAMES:
                        answer(dithering["order"], True, f"settled in {took:.0f} s")
                        row["dither_settled_s"] = round(took, 1)
                        dithering = None
                row.update(star={"x": round(found.x, 3), "y": round(found.y, 3), "snr": round(found.snr, 1),
                                 "hfd": round(found.hfd, 2), "peak": found.peak},
                           error_px=[round(error[0], 3), round(error[1], 3)],
                           ra_err=round(-info["ra_px"] * SCALE, 2), dec_err=round(-info["dec_px"] * SCALE, 2),
                           pulse_s=[round(sent[0], 3), round(sent[1], 3)], pulsed=pulsed,
                           delay_s=round(pulsed - times["mid"], 3), reversal=info["reversal"],
                           slack_share=info["slack_share"], dec_held=info["dec_held"], dec_stuck_s=stuck_s)
            rms = rms_of(errors)
            row["state"] = state
            with log.open("a", encoding="utf-8") as f:
                f.write(json.dumps({**row, "run": run_id}) + "\n")
            frames += 1
            beat.update(state=state, lock=list(lock), star=row.get("star"), ra_err=row.get("ra_err"),
                        dec_err=row.get("dec_err"), rms=rms, pulses=list(sent), sent_arcsec=dict(ctl.sent),
                        rejected=row.get("rejected"), frame=frames, frame_mid=times["mid"])
            if found is not None:
                say(f"  RA {row['ra_err']:+5.1f}\" Dec {row['dec_err']:+5.1f}\"  pulses {sent[0]:+.2f} "
                    f"{sent[1]:+.2f} s" + (f"  RMS {rms['total']:.2f}\"" if rms else ""))
        state, reason = "stopped", ("a stop order" if stopping else "its time was up")
        guided_for = (time.monotonic() - (ended - minutes * 60)) / 60 if minutes else None
        if guided_for is not None and guided_for >= CHECK_MINUTES * 0.99 and whole[2]:
            ra, dec = (math.sqrt(whole[k] / whole[2]) for k in (0, 1))
            keep_check(guided_for, {"ra": round(ra, 2), "dec": round(dec, 2), "total": round(math.hypot(ra, dec), 2),
                                    "frames": whole[2]}, run_id)
    except StopRequested as stop:
        stopping = stop.order
        state, reason = "stopped", "a stop order"
    except interface.Refusal as fault:
        state, reason = "fault", fault.message
        say(f"guiding stopped: {reason}")
        raise
    except KeyboardInterrupt:
        state, reason = "stopped", "Ctrl-C or SIGTERM"
    except Exception as failure:            # anything else is a fault too, never left as "guiding"
        state, reason = "fault", f"{type(failure).__name__}: {failure}"
        say(f"guiding stopped: {reason}")
        raise
    finally:
        if state not in ("stopped", "fault"):
            state, reason = "fault", reason or "ended unexpectedly"
        beat.stop()
        try:
            cam.stop_pulse()
        except Exception as failure:
            say(f"  the ST4 stop failed too: {failure}")
        if dithering:
            try:
                answer(dithering["order"], False, "the guider stopped before it settled")
            except OSError:
                pass
        final = {"state": state, "reason": reason, "lock": list(lock) if lock else None, "pulses": [0.0, 0.0]}
        try:
            with beat.lock:
                beat.fields.update(final, time=time.time(), heartbeat=time.time())
                write_state(beat.fields, state_path)
        except Exception as failure:        # never hide the error that ended the loop
            say(f"  the final state could not be written: {failure}")
        if previous is not None:
            signal.signal(signal.SIGTERM, previous)
    return state, stopping


# ------------------------------------------------- shoot.py's side: a guided run

GUIDE_START_S = 900.0      # a new guider has this long to calibrate and reach `guiding` (19 November 2026: with
                           # up to 60 steps for the Dec slack, a calibration on the west side ran past 480 s)
RESTART_S = 180.0          # a restarted guider, its calibration reused, has this long
SETTLE_PX = 0.5            # guide px (about 5"): every error under this...
SETTLE_FRAMES = 2          # ...for this many guide frames running, spanning at least SETTLE_SPAN
SETTLE_SPAN = 3.0          # seconds
SETTLE_S = 30.0            # still guiding but not settled after this: the frame is taken and marked
# Once a wait of SETTLE_S has not settled it and nothing has moved since, the
# next frames wait only this long. December 2026: 11 of 19 guided runs waited
# the full 30 s before most frames and then took them anyway, as sharp as the
# settled ones (14 December, FWHM 6.30 px against 6.33): a third of a 60 s run.
SETTLE_AGAIN_S = 5.0
LOST_WAIT_S = 300.0        # lost (cloud), relocking or calibrating this long: guided imaging stops
WRONG_SIDE_S = 600          # one-way Dec's error on the side it cannot push this long, and growing, turns it round
WRONG_SIDE_ARCSEC = 20.0    # ... once it is at least this far off
WRONG_SIDE_GROWN = 5.0      # ... and has grown by this much over the time
WRONG_SIDE_GAP_S = 1800     # at most one turn each half hour: the slack is 570"
REENGAGE_S = 600.0          # RA-only guiding this long, and Dec is measured again
REENGAGES_PER_WINDOW = 3    # at most this many such tries in RESTART_WINDOW_S
RESTART_WINDOW_S = 3600.0   # restarts are counted over this long
RESTARTS_PER_WINDOW = 4     # a guider failing more often than this is a fault a restart does not cure


def may_restart(times, now):
    """Whether another restart is allowed: a recoverable failure (a runaway,
    the star far off, a hung guider) is met with a restart each time, unless
    restarts come so often that restarting is not curing it (5 December 2026:
    one restart per run ended guided imaging on the second hiccup)."""
    return sum(now - t < RESTART_WINDOW_S for t in times) < RESTARTS_PER_WINDOW
RUN_LOG = filepaths.GUIDE_RUN_LOG
CHECK_FILE = config.DATA / "cache" / "guide-check.json"   # the last guiding check of 10 minutes or more
CHECK_MINUTES = 10
CHECK_RMS = 2.5            # arcsec total RMS: the first night's pass (docs/autoguiding.md, proof step 2)


def keep_check(minutes, rms, run, path=None):
    """A guiding run of CHECK_MINUTES or more, kept with its RMS, for the
    ladder to say before it starts."""
    records.write(path or CHECK_FILE, {"at": time.time(), "minutes": round(minutes, 1), "rms": rms, "run": run,
                                       **light_path()}, indent=None)


def check_note(path=None, now=None):
    """What the last guiding check says, in a line: passed, failed, or
    none tonight (within 12 hours)."""
    now = time.time() if now is None else now
    try:
        check = json.loads((path or CHECK_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        check = None
    if not check or now - check.get("at", 0) > 12 * 3600:
        return (f"  guiding check: none tonight. The first night's order is {CHECK_MINUTES} minutes of "
                f"./guidecam.py guide --minutes {CHECK_MINUTES} under {CHECK_RMS}\" RMS before the ladder.")
    rms = (check.get("rms") or {}).get("total")
    verdict = "passed" if rms is not None and rms < CHECK_RMS else "NOT passed"
    return (f"  guiding check: {check['minutes']:g} minutes, {rms}\" RMS, "
            f"{(now - check['at']) / 3600:.1f} h ago: {verdict} (under {CHECK_RMS}\")")
MARGIN_S = 10.0            # guide frames this long before an imaging frame began are read for its coverage


def supervisor(**kwargs):
    """The guiding shoot.py --guide uses: the project's own guider, or PHD2
    with [guider] backend = "phd2" (phd2.py), which answers the same."""
    if config.hardware().get("guider", {}).get("backend") == "phd2":
        import phd2
        return phd2.Supervisor(**kwargs)
    return Supervisor(**kwargs)


class Supervisor:
    """What shoot.py --guide does with the guider: starts one (or uses one
    already guiding), pauses it around every GoTo and relocks after, keeps
    the Dec creep off while it guides, waits for it to settle before each
    frame, says how guiding went during each frame, and recovers from a
    fault once before stopping guided imaging. It never lets a guided run
    carry on unguided: every way it gives up is a Fault."""

    def __init__(self, exposure=2.0, say=print, popen=None, site=None, dec_one_way=None):
        import subprocess
        self.exposure, self.say = exposure, say
        self.dec_one_way = dec_one_way      # "north" or "south": Dec pulsed only that way (no slack to cross)
        self.popen = popen or subprocess.Popen
        self.site = site
        self.run = self.pid = self.pid_start = None
        self.launched = False          # this run started it, so this run stops it
        self.west = None               # the pier side the guider was started on
        self.active = False
        self.restarts = []              # monotonic times of this run's guider restarts
        self.unsettled = False          # the last full wait did not settle it, and nothing has moved since
        self.dec_viable = None             # from the calibration: can one-way Dec hold tonight's drift

    # -- the mount's Dec creep: off while the guider owns Dec

    def creep_off(self):
        import mount
        try:
            scope = mount.Mount(watch=False)
            try:
                scope.dec_creep(0)
            finally:
                scope.let_go()
        except (OSError, SystemExit) as problem:
            raise Fault(f"The Dec creep could not be turned off for guiding ({problem}).") from None

    def creep_back(self):
        import mount
        try:
            scope = mount.Mount(watch=False)
            try:
                if self.site:
                    scope.apply_drift_correction(self.site)
            finally:
                scope.let_go()
        except (OSError, SystemExit, KeyError, ValueError) as problem:
            self.say(f"  guide: the Dec creep could not be put back ({problem})")

    # -- starting, and the guider's state

    def start(self):
        """A guider guiding, with the creep off. One already guiding (healthy)
        is used; otherwise one is started."""
        self.west = self.side()
        state = read_state()
        ok, _ = health(state)
        held = owner()
        if (ok and held and held.get("role") == "guider" and state.get("state") in ("guiding", "paused")
                and state.get("dec_one_way") == self.dec_one_way):
            self.run, self.pid, self.pid_start = state["run"], state["pid"], state.get("pid_start")
            self.say(f"  guide: using the guider already running (run {self.run})")
            self.active = True
            self.creep_off()
            self.order("relock")
            return
        if ok and held and held.get("role") == "guider" and state.get("dec_one_way") != self.dec_one_way:
            # Guiding Dec another way than this run asks: that guider is ended
            # and one started as asked, never used as it is.
            self.say(f"  guide: the guider running pulses Dec {state.get('dec_one_way') or 'both ways'}, this run "
                     f"asks {self.dec_one_way or 'both ways'}: starting one that does")
            if state.get("pid") and not terminate(state["pid"], state.get("pid_start")):
                raise Fault(f"The guider (process {state['pid']}, {process_state(state['pid'])}) could not be ended: "
                            "guided imaging stops.")
        self.creep_off()
        self.launch(GUIDE_START_S)
        self.dec_outlook()

    def dec_outlook(self):
        """Say, once guiding, whether one-way Dec guiding can hold tonight's
        drift and how far Dec will smear in one frame if not (CAL-16): the
        run goes on; the agent running the night decides (shorter frames,
        another target). Kept on self.dec_viable for the run's own record."""
        cal = load_calibration() or {}
        self.dec_viable = cal.get("dec_viable")
        frame_s = getattr(self, "science_s", None) or self.exposure
        way = self.dec_one_way or cal.get("dec_works")
        smear = (cal.get("dec_drift_arcsec_s") or 0) * frame_s
        # A drift called negligible still smears a long frame when it needs the
        # way this guider does not pulse (G03): judged by the frame's length.
        if (self.dec_viable is not False and way in ("north", "south") and cal.get("dec_needs")
                and cal["dec_needs"] != way and smear > SMEAR_MOST):
            self.say(f"  guide: WARNING Dec drifts {cal['dec_drift_arcsec_s']:.3f}\"/s the way not guided: "
                     f"about {smear:.0f}\" of smear in each {frame_s:g} s frame"
                     + ("; Dec will be turned round as soon as the error shows it" if FAST_SLACK_RATE else ""))
            # Acted on, not only said: with the slack crossed at speed a turn
            # costs seconds, so the error is judged over a third of the
            # usual time before turning Dec round (G03).
            self.turn_soon = bool(FAST_SLACK_RATE)
        if self.dec_viable is False:
            smear = (cal.get("dec_drift_arcsec_s") or 0) * frame_s
            self.say(f"  guide: WARNING {cal.get('dec_viability')}; about {smear:.0f}\" of Dec smear in each "
                     f"{frame_s:g} s frame")

    def launch(self, timeout):
        import sys
        self.launched_at = time.monotonic()
        RUN_LOG.parent.mkdir(parents=True, exist_ok=True)
        log = RUN_LOG.open("a", encoding="utf-8")
        # -u: unbuffered, so a guider ended before it guides still leaves its
        # lines in the log (11 November 2026: two failed starts, nothing written).
        # The guide camera's gain from [guider] gain, 400 unless set: started
        # without one it ran at the camera's default, and on 19 November 2026
        # a faint guide star (peak 18 at gain 400) was not found at all.
        gain = int(config.hardware().get("guider", {}).get("gain", 400))
        proc = self.popen([sys.executable, "-u", str(config.ROOT / "guidecam.py"), "guide",
                           "--exposure", f"{self.exposure:g}", "--gain", str(gain)]
                          + (["--dec-one-way", self.dec_one_way] if self.dec_one_way else []),
                          stdout=log, stderr=log, start_new_session=True)
        self.launched, self.pid = True, proc.pid
        self.say(f"  guide: guider started (process {proc.pid}); calibrating or checking its calibration")
        try:
            self._wait_guiding(proc, timeout)
        except BaseException:
            # A guider this run started and that did not reach guiding is
            # ended here, never left running behind a failed start.
            self.end_launched(proc)
            raise

    def end_launched(self, proc=None):
        """The guider this run launched, ended: a stop order if it can take
        one, else signalled (only if the pid is still that guider)."""
        state = read_state()
        ok, _ = health(state, self.run) if self.run else (False, "")
        if ok:
            try:
                ident, run = tell("stop", run=self.run)
                wait_for(ident, run, order="stop")
                return
            except interface.Refusal:
                pass
        start = self.pid_start if self.pid_start is not None else process_start(self.pid)
        if self.pid and start is not None:
            terminate(self.pid, start)
        if proc is not None:
            try:
                proc.wait(timeout=5)
            except Exception:
                pass

    def _wait_guiding(self, proc, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            state = read_state()
            if state and state.get("pid") == proc.pid:
                self.run, self.pid_start = state.get("run"), state.get("pid_start")
                if state.get("state") == "guiding":
                    self.active = True
                    self.say(f"  guide: guiding (run {self.run})")
                    return
                ok, why = health(state, self.run)
                if not ok or state.get("state") == "stopped":
                    raise Fault(f"The guider did not start guiding: {why or state.get('reason')}. "
                                f"Its log: {RUN_LOG}.")
            elif proc.poll() is not None:
                raise Fault(f"The guider ended before it started guiding. Its log: {RUN_LOG}.")
            time.sleep(1)
        raise Fault(f"The guider was not guiding within {timeout:.0f} s. Its log: {RUN_LOG}.")

    def order(self, name, args=()):
        ident, run = tell(name, args, run=self.run)
        return wait_for(ident, run, order=name)

    def dither(self, size_arcsec, rng):
        """The guider's lock moved a random way, between half and all of
        `size_arcsec` from where its last relock set it (never from the last
        dither, so the field cannot wander), and settled on: no GoTo.
        Returns (dx, dy) in guide pixels and the guider's word on settling."""
        size = size_arcsec / SCALE
        distance = size * (0.5 + 0.5 * rng.random())
        angle = rng.random() * 2 * math.pi
        dx, dy = distance * math.cos(angle), distance * math.sin(angle)
        cal = load_calibration() or {}
        if cal.get("dec_guided", True) is False and cal.get("dec_works") not in ("north", "south") \
                and cal.get("columns", {}).get("west"):
            # RA alone: the whole distance along RA, one way or the other, so
            # the dither is as big as asked and one the guider can reach.
            ra = np.asarray(cal["columns"]["west"], float)
            unit = ra / max(float(np.hypot(*ra)), 1e-9)
            way = 1 if rng.random() < 0.5 else -1
            dx, dy = way * distance * unit[0], way * distance * unit[1]
        elif cal.get("dec_works") in ("north", "south") and cal.get("columns", {}).get(cal["dec_works"]):
            # One-way Dec: a lock moved the other way could only be reached by
            # waiting for the drift, so the Dec part is turned to the way the
            # guider can push; each dither then also takes the Dec drive
            # through its slack and back to the gear (5 December 2026).
            way = np.asarray(cal["columns"][cal["dec_works"]], float)
            unit = way / max(float(np.hypot(*way)), 1e-9)
            along = dx * unit[0] + dy * unit[1]
            if along < 0:
                dx, dy = dx - 2 * along * unit[0], dy - 2 * along * unit[1]
        self.unsettled = False              # moved: the next frame waits for it in full
        done = self.order("dither", (round(dx, 3), round(dy, 3)))
        return (dx, dy), done.get("reason", "")

    # -- around a GoTo

    def before_move(self):
        """Paused, confirmed: no pulse goes while the mount slews."""
        if self.active:
            self.order("pause")

    def side(self):
        """True west of the pier, False east, None when the mount does not say."""
        import mount
        try:
            scope = mount.Mount(watch=False)
            try:
                return scope.west()
            finally:
                scope.let_go()
        except (OSError, SystemExit):
            return None

    def after_move(self):
        """The creep the GoTo set turned off again, and a new lock where the star now is.
        A GoTo that put the tube on the other side of the pier turns the guide
        camera half round: the guider running steers by the old side's columns
        and pushes the star away (21 November 2026, 02:42: a re-centre's swing
        over the pole, RA run away to 207" and guided imaging stopped). So that
        guider is ended and a new one started, which turns the calibration
        round (reuse) and checks it (verify) before guiding."""
        self.unsettled = False
        if not self.active:
            return
        now = self.side()
        if now is not None and self.west is not None and now != self.west:
            self.say(f"  guide: the tube is now {'west' if now else 'east'} of the pier: "
                     "restarting the guider for this side")
            self.end_launched()
            self.active, self.west = False, now
            self.creep_off()
            self.launch(GUIDE_START_S)
            return
        self.creep_off()
        self.order("relock")

    # -- before and during each frame

    def reengage_dec(self):
        """RA-only guiding is a degraded state, not the night's answer: every
        REENGAGE_S of it, between frames, the RA-only calibration is set
        aside and a new guider measures Dec again from scratch (the slack may
        have been taken up by the drift since). Bounded by REENGAGES_PER_WINDOW
        an hour (5 December 2026, the owner: unguided Dec is never accepted)."""
        if not self.active or time.monotonic() - getattr(self, "launched_at", time.monotonic()) < REENGAGE_S:
            return
        cal = load_calibration() or {}
        if cal.get("dec_works") or cal.get("dec_guided", True) and cal.get("dec_rate"):
            return                       # Dec is guided: nothing to recover
        now = time.monotonic()
        self.reengages = [t for t in getattr(self, "reengages", []) if now - t < RESTART_WINDOW_S]
        if len(self.reengages) >= REENGAGES_PER_WINDOW:
            return
        self.reengages.append(now)
        self.say(f"  guide: RA only for {REENGAGE_S / 60:.0f} minutes; measuring Dec again "
                 f"(attempt {len(self.reengages)} this hour)")
        try:
            CAL_FILE.rename(CAL_FILE.with_name(f"guide-cal-ra-only-{datetime.now():%Y%m%d-%H%M%S}.json"))
        except OSError:
            pass
        self.end_launched()
        self.active = False
        self.creep_off()
        self.launch(GUIDE_START_S)

    def dec_wrong_side(self, state=None, now=None):
        """One-way Dec whose error has stayed on the side it cannot push, and
        grown, for WRONG_SIDE_S: the drift has turned against it. Between
        frames the guider is started again; its check on the reused
        calibration measures the drift and turns Dec round if it needs the
        other way (verify). At most once each WRONG_SIDE_GAP_S, so seeing
        never sends the drive back and forth through its slack (6 December
        2026). True if it restarted the guider."""
        cal = load_calibration() or {}
        way = self.dec_one_way or cal.get("dec_works")
        if not self.active or way not in ("north", "south"):
            return False
        if state is None and now is None:
            # Every guide frame since the last look, from the guider's own
            # log, not one reading per science frame (G03: with 300 s frames
            # three readings took ten minutes). Times are the frames' own.
            rows = self.guide_rows_since(getattr(self, "dec_read_to", 0.0))
            if rows:
                turned = False
                for mid, err in rows:
                    turned = self.dec_wrong_side({"dec_err": err}, now=mid) or turned
                    if turned:
                        break
                self.dec_read_to = rows[-1][0]
                return turned
        state = state if state is not None else read_state()
        err = state.get("dec_err")
        now = time.time() if now is None else now      # UTC, as the guide log's frame times
        # Kept a frame's length longer than the time judged: with 300 s
        # frames the errors are read only between them, and a window of
        # exactly WRONG_SIDE_S never spanned it (6 December 2026).
        judge_s = WRONG_SIDE_S / 3 if getattr(self, "turn_soon", False) else WRONG_SIDE_S
        keep = judge_s + 2 * float(getattr(self, "science_s", None) or 300) + 60
        self.dec_seen = [(t, e) for t, e in getattr(self, "dec_seen", []) if now - t < keep]
        if not isinstance(err, (int, float)):
            return False
        self.dec_seen.append((now, float(err)))
        # North-only pushes a star whose Dec error is negative; positive
        # errors want south (M31, 6 December 2026: +10" with north only).
        wrong = [e > 0 if way == "north" else e < 0 for _, e in self.dec_seen]
        first, last = self.dec_seen[0], self.dec_seen[-1]
        if not (len(self.dec_seen) >= 3 and all(wrong) and last[0] - first[0] >= judge_s * 0.9 and abs(last[1]) >= WRONG_SIDE_ARCSEC
                and abs(last[1]) - abs(first[1]) >= WRONG_SIDE_GROWN):
            return False
        if now - getattr(self, "turned_at", -1e9) < WRONG_SIDE_GAP_S:
            return False
        self.turned_at, self.dec_seen, self.turn_soon = now, [], False
        self.say(f"  guide: Dec {last[1]:+.0f}\" and growing for {WRONG_SIDE_S / 60:.0f} min on the side "
                 f"{way}-only cannot push; starting the guider again to measure the drift and turn Dec round")
        self.end_launched()
        self.active = False
        self.creep_off()
        self.launch(GUIDE_START_S)
        return True

    def settle(self, sleep=time.sleep):
        """Waits until guiding has settled; True if it did, False if it was
        still guiding but not inside SETTLE_PX after SETTLE_S (the frame is
        taken and marked). lost, relocking or calibrating for LOST_WAIT_S, or
        a fault that a restart does not cure, is a Fault."""
        self.reengage_dec()
        self.dec_wrong_side()
        begun = time.monotonic()
        patience = SETTLE_AGAIN_S if self.unsettled else SETTLE_S
        seen = []                         # (frame time, error in guide px) of guide frames since asked
        troubled = None                   # when it was last found not guiding
        while True:
            state = read_state()
            ok, why = health(state, self.run)
            if not ok:
                self.recover(why)
                begun, seen, troubled = time.monotonic(), [], None
                patience = SETTLE_S
                continue
            now = time.monotonic()
            if state.get("state") != "guiding":
                patience = SETTLE_S
                troubled = troubled or now
                # Calibrating takes minutes and is the guider recovering, not
                # a star lost to cloud: it has a new guider's time.
                limit = GUIDE_START_S if state.get("state") == "calibrating" else LOST_WAIT_S
                if now - troubled > limit:
                    raise Fault(f"The guider has been {state.get('state')} for {limit / 60:.0f} minutes "
                                f"({state.get('rejected') or state.get('reason') or 'no star'}): guided imaging stops.")
            else:
                troubled = None
                # One sample per guide frame, by its number: a heartbeat, an
                # order's answer or a pause rewrites the file but is no new frame.
                number = state.get("frame")
                if number is not None and (not seen or seen[-1][0] != number):
                    if state.get("ra_err") is None or state.get("rejected"):
                        seen.append((number, None, state.get("frame_mid")))
                    else:
                        seen.append((number, math.hypot(state["ra_err"], state["dec_err"]) / SCALE,
                                     state.get("frame_mid")))
                recent = seen[-SETTLE_FRAMES:]
                if (len(recent) == SETTLE_FRAMES and all(e is not None and e < SETTLE_PX for _, e, _ in recent)
                        and recent[-1][2] - recent[0][2] >= SETTLE_SPAN * 0.99):
                    self.unsettled = False
                    return True
                if now - begun > patience:
                    self.unsettled = True
                    return False
            sleep(0.3)

    def recover(self, why):
        """One restart in a run: the hung or failed guider ended (only if it is
        still that process), a new one started with the calibration reused,
        the creep off. A second fault, or a restart that does not reach
        guiding, is a Fault."""
        now = time.monotonic()
        if not may_restart(self.restarts, now):
            raise Fault(f"The guider failed {len(self.restarts) + 1} times within "
                        f"{RESTART_WINDOW_S / 60:.0f} minutes ({why}): guided imaging stops.")
        self.restarts.append(now)
        self.say(f"  guide: {why}; restarting the guider (restart {len(self.restarts)} in the last "
                 f"{RESTART_WINDOW_S / 60:.0f} minutes)")
        try:
            if self.pid and self.pid_start is not None and not terminate(self.pid, self.pid_start):
                raise Fault(f"The guider (process {self.pid}, {process_state(self.pid)}) could not be ended: "
                            "guided imaging stops.")
            self.active = False
            self.creep_off()
            # A reused calibration that fails its check is measured again, which
            # takes minutes: the restart has a new guider's time, not RESTART_S
            # (5 December 2026, 20:50: M31 stopped mid-recalibration).
            self.launch(GUIDE_START_S)
        except Fault as fault:
            self.restart_kept(why, str(fault))
            raise
        self.restart_kept(why)

    def restart_kept(self, why, fault=None):
        """One line in frames/guide/restarts.jsonl for each restart and how it
        ended, for `ty stats`: a restart's record is otherwise only its job's
        log. Never stops guiding."""
        try:
            with (LOG_FOLDER / "restarts.jsonl").open("a", encoding="utf-8") as f:
                f.write(json.dumps({"time": time.time(), "run": self.run, "why": why,
                                    "guiding": fault is None, "fault": fault}) + "\n")
        except OSError:
            pass

    def guide_rows_since(self, after):
        """(frame mid UTC seconds, Dec error) of this run's guide frames after
        `after`, from today's guide log; [] when there is none."""
        out = []
        path = LOG_FOLDER / f"guide-{datetime.now():%Y%m%d}.jsonl"
        try:
            for line in path.read_text(encoding="utf-8").splitlines()[-2000:]:
                row = json.loads(line)
                mid = (row.get("time") or {}).get("mid", 0)
                if row.get("run") == getattr(self, "run", None) and mid > after and row.get("dec_err") is not None:
                    out.append((mid, float(row["dec_err"])))
        except (OSError, ValueError):
            return []
        return out

    def during(self, start, end):
        """How guiding went from `start` to `end` (UTC seconds): RMS and the
        largest error in arcseconds, and seconds without the star."""
        rows = []
        path = LOG_FOLDER / f"guide-{datetime.fromtimestamp(start):%Y%m%d}.jsonl"
        try:
            for line in path.read_text(encoding="utf-8").splitlines()[-2000:]:
                row = json.loads(line)
                mid = (row.get("time") or {}).get("mid", 0)
                # From a little before the frame began: a guide frame then
                # also covers the frame's first seconds.
                if row.get("run") == self.run and start - MARGIN_S <= mid <= end:
                    rows.append(row)
        except (OSError, ValueError):
            pass
        good = sorted((r["time"]["mid"], math.hypot(r["ra_err"], r["dec_err"]))
                      for r in rows if r.get("ra_err") is not None)
        inside = [r for r in rows if r["time"]["mid"] >= start]
        rejected = sum(1 for r in inside if r.get("ra_err") is None)
        errors = [e for t, e in good if t >= start]
        # The guider's own cycle (exposure, readout, pulses), from the spacing
        # of every frame it logged, good or not; the exposure plus a second
        # when there are too few to tell.
        mids = sorted((r.get("time") or {}).get("mid", 0) for r in rows)
        spacing = [b - a for a, b in zip(mids, mids[1:]) if b > a]
        cycle = float(np.median(spacing)) if len(spacing) >= 2 else self.exposure + 1.0
        # Never longer than a guide frame should take: a camera sending its
        # frames late (15 s apart where 3 s is due) must not make the late
        # cycle the normal one and the gaps between them count as guided.
        cycle = min(cycle, self.exposure + CYCLE_EXTRA_S)
        # Each good guide frame covers its own cycle, centred on its midpoint.
        # Lost: every part of the frame no good guide frame covered, a
        # rejected frame and one that never came alike, counted in full.
        # The last cycle is left out: the guide frame being taken as the frame
        # ends is not logged yet, and the guider's state at the end judges it.
        judged_to = max(start, end - cycle)
        covered = 0.0
        edge = start
        for t, _ in good:
            lo, hi = max(t - cycle / 2, edge, start), min(t + cycle / 2, judged_to)
            if hi > lo:
                covered += hi - lo
                edge = hi
        span = max(judged_to - start, 1e-9)
        lost = max(0.0, span - covered) if judged_to > start else 0.0
        state = read_state()
        ok, why = health(state, self.run)
        if ok and state.get("state") != "guiding":
            ok, why = False, f"the guider was {state.get('state')} at the frame's end"
        if ok and not errors:
            ok, why = False, "no guide frame during it"
        if ok and rejected:
            ok, why = False, f"{rejected} guide frame(s) without the star during it"
        if ok and lost > 0.5 * cycle:
            ok, why = False, f"{lost:.0f} s of it with no good guide frame"
        # A frame shorter than two guide cycles has no stretch to judge
        # coverage over: none is given, and GUIDED rests on a good guide frame
        # inside it, none rejected, and guiding at its end.
        coverage = round(covered / span, 3) if end - start >= 2 * cycle else None
        return {"rms": round(float(np.sqrt(np.mean(np.square(errors)))), 2) if errors else None,
                "max": round(max(errors), 2) if errors else None,
                "lost_s": round(lost, 1), "rejected": rejected, "coverage": coverage,
                "frames": len(rows), "guided": ok, "why": why, "by": ("the GPCAM's ST4 lead" if pulse_path() == "st4" else "the mount's own link")
                + " (guider.py)",
                "mode": self.mode()}

    def mode(self):
        """Which axes the guider corrects, from the calibration it guides by:
        "RA" when Dec was dropped (ra_only), "RA+Dec north" or "RA+Dec south" when Dec is guided one
        way (dec_guided False with dec_works set), "RA+Dec" otherwise."""
        cal = load_calibration() or {}
        way, works = dec_mode(cal, getattr(self, "dec_one_way", None))      # as the controller enables it
        if way is None:
            return "RA" if cal.get("dec_guided", True) is False else "RA+Dec"
        return f"RA+Dec {way}" if works or cal.get("dec_guided", True) else "RA"

    def stop(self):
        """The guider stopped if this run started it, and the creep put back.
        One this run found running is left guiding, the creep left off."""
        if not self.launched:
            return
        try:
            self.end_launched()          # whether or not it ever reached guiding
        finally:
            self.active = False
            self.creep_back()
