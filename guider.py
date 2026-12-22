"""What is left of the project's own guider (retired 22 December 2026:
PHD2 guides, phd2.py and docs/autoguiding.md; its calibration and guiding
loop are in git before this). Kept because other commands share it:

- the guide scope's figures (SCALE, FOCAL_MM, PIXEL_UM, BIN, GUIDE_RATE);
- finding, measuring and following a guide star (skywatch, guidecam star
  and focus, mountprobe);
- the Dec slack crossing (cross, fast_mover, predicted_slack), which
  landmark.py's daytime reversal test drives;
- who holds the guide camera (owner, Ownership);
- supervisor(), which gives shoot.py --guide PHD2.

The guide scope is the 50 mm Orion Mini (162 mm) with the GPCAM's 3.75 um
pixels read 2 x 2 binned: 9.55" a pixel (4.77" at full size). The guide
rate is the handset's, measured on 6 November 2026 at about 7.1"/s.
"""
import fcntl
import json
import math
import os
import time
from collections import namedtuple
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from scipy import ndimage

import config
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
RETRY_S = 10         # seconds between looks for a star when there is none

SLACK_RATE_SHARE = 0.5  # the slack is taken up only once a step moves the star this share of the rate due
SLACK_MOVED = 0.8    # px: the star has started to move (the Dec slack taken up); three times it, a leg that moved at all



DITHER_MOST_PX = 5.0       # guide px (about 48"): the furthest a dither may put the lock from where relock set it

PID_FILE = config.DATA / "cache" / "guide.pid"          # who holds the guide camera (information only)
CAMERA_LOCK = config.DATA / "cache" / "guide.lock"      # the kernel lock that decides it
CAL_FILE = config.DATA / "cache" / "guide-cal.json"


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





















PATH = "st4"        # how this run's pulses go (guidecam.py sets it): a calibration holds for one path only


def north_motor(west):
    """The Dec motor's way (+1 plus) for a north pulse on this side, or None
    when not known. The ST4 wire's was measured; on the mount's own link
    north is the sky's, as MountPulses sends it."""
    if PATH == "mount":
        return -1 if west else 1
    return ST4_NORTH_MOTOR.get("west" if west else "east")










                   # Kept calibrations: 6.8-13.2"/s at 7.1 sent; 32-41"/s on 16-17 December (the
                   # mount's own link, RA only) was not the guide rate at all.


























SLACK_PULSE = 5.0     # seconds a Dec step while the slack is crossed and the star has not moved: 570" took about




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








                      # it matters, which is per science frame (0.025"/s is 7.5" in 300 s). M31 at 00:19 on 6
                      # December 2026 measured 0.03 needing south, called negligible; it ran 10" to 40".
















# ------------------------------------------------------------ the loop









# ------------------------------------------------- owning the guide camera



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
                                    + (" Stop it by its own job (./ty jobs --stop JOB)." if held.get("role") == "guider"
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








# ------------------------------------------------- the heartbeat





# ------------------------------------------------- orders

class StopRequested(Exception):
    """A stop order taken between pulses (calibration, its check, or the loop)."""

    def __init__(self, order):
        super().__init__("a stop order")
        self.order = order










# ------------------------------------------------- the loop



















# ------------------------------------------------- shoot.py's side: a guided run









def supervisor(**kwargs):
    """The guiding shoot.py --guide uses: PHD2 (phd2.py), the guider since
    22 December 2026 (the owner, 17 December: "your job was to move guiding
    to phd2"). The project's own guider is retired and cannot be chosen; its
    history is in git."""
    import phd2
    return phd2.Supervisor(**kwargs)


