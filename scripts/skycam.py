#!/usr/bin/env python3
"""The security camera as a cloud watch: where in its view the sky is clear.

    ./ty skycam look                  one look now: a stacked picture and the cloud map
    ./ty skycam watch [--every 1] [--until HH:MM]   a look a minute, said as it changes
    ./ty skycam watch --sky "x,y x,y ..."   the same before it is calibrated: stars counted, no map
    ./ty skycam at ALT AZ             the newest look's word on one direction
    ./ty skycam stack [--secs 300]    a deep picture, every frame turned with the sky
    ./ty skycam calibrate --sky "x,y x,y ..."   where the camera's "sky" framing points
    ./ty skycam webcam                whether this computer's own webcam, pointed up, sees stars: a trial of three minutes
    ./ty skycam --show                the last looks, from the record

One picture from a Reolink shows hardly a star; two dozen averaged show
stars to about magnitude 4.5. Once it is known where the camera points
(calibrate), each catalogue star has a place in the picture. A star where it
should be is a clear line of sight, and a star that should show and does not
is cloud, so patchy cloud is mapped star by star. The camera's fixed bright
pixels are told from stars by their staying put between looks while the sky
turns.

What it says is only about its own view, not the whole sky. It is kept in
cache/skycam.jsonl, and each look's one answer, with the map or without, in
cache/skycam-answers.jsonl (newest()). It never starts or stops the telescope
itself, but when a step of the schedule fails, the map's "cloud" is taken as
the reason, ahead of the satellite, and a star count's only where the satellite
does not call it clear (schedule.lost_to_cloud). It has not yet been checked against the
telescope's frames over a night, and stars can be missing for want of a clean
lens as well as for cloud.

Uses the Reolink's saved framings "sky" and "telescope" and puts it back on
"telescope" at the end. Never its lights, never the mount.
"""
import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np

import config
import records

CALIBRATION = config.DATA / "calibration" / "skycam.json"
RECORD = config.DATA / "cache" / "skycam.jsonl"
PLAIN_LOOK = config.DATA / "cache" / "skycam-plain.json"     # the last look of watch_plain, which has no map
ANSWERS = config.DATA / "cache" / "skycam-answers.jsonl"     # each look's one answer, map or count (docs/skycam-spec.md)
WATCHER = config.DATA / "cache" / "skycam-weather.txt"      # the newest answer for INDI's Weather Watcher (docs/skycam-spec.md)
LAST = config.DATA / "cache" / "skycam-last.npz"
PICTURES = config.DATA / "gearcam" / "sky"
NEWEST = PICTURES / "skycam.jpg"
LOCK = config.DATA / "cache" / "skycam.lock"      # reolink.PTZ_LOCK: the one hold on its steering

FRAMES = 24             # about 35 s of the camera's stills
MISSED_MOST = 3         # stills that may fail to come in one capture
APART_S = 60            # two looks this far apart: the stars have left the pixels they were on
SEEN, MISSING = 5.5, 4.0    # a star's signal over the noise: there, not there, between dimmed
PART = 0.35, 0.2        # and as a part of what a clear sky gives: a bright star much dimmed is cloud too
SHOULD = 12.0           # a star is judged only when a clear sky would give it this much over the noise
LEAST = 8               # judged stars before the view as a whole is given a word
CLEAR, CLOUD = 0.8, 0.2     # share of the sky clear, by its stars: clear, cloud, between patchy
TREND_S = (8 * 60, 30 * 60)   # the trend is against the newest look at least this old (20 December
                              # 2026: against the oldest, a gap closing again was called clearing)
MIN_ALT = 10
STALE_S = 20 * 60       # an older look is not the sky now
GAP_S = 100             # the least counted between two looks of a watch, for when three are missed
PAIR_S = 100, 240       # two bursts compared for a star count: this far apart (90 s between them, as first proven, is about 125 s)
PICTURE_S = 300         # a picture is kept this often, or when the sky changes: one a minute would be half a gigabyte a night


# ------------------------------------------------------------ where a star falls in the picture

def stars(path=None):
    import csv
    path = path or config.ROOT / "data" / "bright-stars.csv"
    rows = list(csv.DictReader(line for line in path.read_text(encoding="utf-8").splitlines()
                               if not line.startswith("#")))
    return ([r["name"] for r in rows], *(np.array([float(r[k]) for r in rows]) for k in ("ra", "dec", "mag")))


def directions(ra, dec, t, site):
    """Each star as a vector (east, north, up) at time t."""
    import astropy.units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time
    from astropy.utils import iers
    where = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg)
    # A week-old table of the Earth's rotation is right to far better than a pixel here.
    with iers.conf.set_temp("auto_download", False), iers.conf.set_temp("auto_max_age", None):
        there = SkyCoord(ra * u.deg, dec * u.deg).transform_to(AltAz(obstime=Time(t, format="unix"), location=where))
    return vectors(there.alt.deg, there.az.deg)


def vectors(alt, az):
    alt, az = np.radians(alt), np.radians(az)
    return np.stack([np.cos(alt) * np.sin(az), np.cos(alt) * np.cos(az), np.sin(alt)], axis=-1)


def altaz(v):
    return np.degrees(np.arcsin(np.clip(v[..., 2], -1, 1))), np.degrees(np.arctan2(v[..., 0], v[..., 1])) % 360


def _turn(q):
    from scipy.spatial.transform import Rotation
    return Rotation.from_rotvec(q[:3]).as_matrix()


def project(v, q, size):
    """Pixels of directions v. q: the camera's rotation vector, its focal
    length in pixels, how its wide lens bends (r = f(a + k a^3)), and how
    far the lens's middle is from the picture's, in pixels."""
    c = v @ _turn(q)
    a = np.arccos(np.clip(c[..., 2], -1, 1))
    r = q[3] * (a + q[4] * a ** 3) / (np.hypot(c[..., 0], c[..., 1]) + 1e-12)
    return np.stack([size[0] / 2 + q[5] + c[..., 0] * r, size[1] / 2 + q[6] + c[..., 1] * r], axis=-1)


def unproject(xy, q, size):
    d = xy - np.array(size) / 2 - q[5:7]
    r = np.hypot(d[..., 0], d[..., 1])
    a = np.linspace(0, 1.4, 1400)
    angle = np.interp(r, q[3] * (a + q[4] * a ** 3), a)
    s = np.sin(angle) / np.maximum(r, 1e-9)
    return np.stack([d[..., 0] * s, d[..., 1] * s, np.cos(angle)], axis=-1) @ _turn(q).T


def turned_sky(v, seconds, latitude):
    """Where directions v have got to `seconds` later: the sky turning about the pole."""
    from scipy.spatial.transform import Rotation
    pole = np.array([0, np.cos(np.radians(latitude)), np.sin(np.radians(latitude))])
    return v @ Rotation.from_rotvec(-pole * seconds * 7.2921e-5).as_matrix().T


# ------------------------------------------------------------ the stacker

def bumps(image):
    """What stands above its surroundings within a few pixels: stars, and
    the camera's fixed bright pixels."""
    import cv2
    image = image.astype(np.float32)
    smooth = cv2.GaussianBlur(image, (0, 0), 8)
    return cv2.GaussianBlur(image - smooth, (0, 0), 0.8)


def fixed(now, before):
    """The bright pixels that stayed put between two looks: both have them."""
    import cv2
    three = np.ones((3, 3), np.uint8)
    both = np.minimum(now, cv2.dilate(before, three))
    return np.clip(both, 0, None)


class Stack:
    """Frames added one at a time, each turned with the sky to the time of
    the stack, so the stars stay sharp however long it runs."""

    def __init__(self, q, size, latitude, t, step=32):
        self.q, self.size, self.t, self.latitude, self.n = q, size, t, latitude, 0
        xs, ys = (np.arange(0, s + step, step, dtype=float) for s in size)
        self.step, self.grid = step, unproject(np.stack(np.meshgrid(xs, ys), axis=-1), q, size)
        self.total = np.zeros(size[::-1], np.float32)

    def add(self, frame, t):
        import cv2
        there = project(turned_sky(self.grid, t - self.t, self.latitude), self.q, self.size).astype(np.float32)
        w, h = self.size
        whole = cv2.resize(there, None, fx=self.step, fy=self.step, interpolation=cv2.INTER_LINEAR)
        # cv2.resize puts each small pixel's centre half a step in: cut from there.
        half = self.step // 2
        xy = whole[half:half + h, half:half + w] - 0.5
        self.total += cv2.remap(frame.astype(np.float32), xy[..., 0], xy[..., 1], cv2.INTER_LINEAR,
                                borderMode=cv2.BORDER_REPLICATE)
        self.n += 1

    @property
    def mean(self):
        return self.total / max(self.n, 1)


# ------------------------------------------------------------ the cloud map

def sky_mask(cal):
    import cv2
    mask = np.zeros(cal["size"][::-1], np.uint8)
    cv2.fillPoly(mask, [np.array(cal["sky"], np.int32)], 1)
    return mask.astype(bool)


def clear_signal(mag, alt, level):
    """The signal a star gives through a clear sky, in grey levels: `level`
    is magnitude 4.3 overhead. 0.345 a magnitude, not 0.4: the camera's own
    curve (20 December 2026, 40 stars). Low stars are dimmed by the air."""
    air = 1 / np.sin(np.radians(np.maximum(alt, 5)))
    return level * 10 ** (0.345 * (4.3 - mag)) * 10 ** (-0.12 * (air - 1))


def _peak(image, x, y, r):
    """(value, x, y) of the brightest pixel within r of a place."""
    x, y = int(round(x)), int(round(y))
    x0, y0 = max(x - r, 0), max(y - r, 0)
    cut = image[y0:y + r + 1, x0:x + r + 1]
    if not cut.size:
        return 0.0, x, y
    j, i = np.unravel_index(int(cut.argmax()), cut.shape)
    return float(cut[j, i]), x0 + i, y0 + j


def shift_of(image, xy, noise, reach=35, agree=4):
    """How far the whole view is from its calibration: the one shift most
    bright stars share. (shift, stars that agree). The camera comes back to a
    saved framing to within about 15 pixels, not exactly."""
    found = []
    for x, y in xy:
        value, i, j = _peak(image, x, y, reach)
        if value > 8 * noise:
            found.append((i - x, j - y))
    if not found:
        return None, 0
    found = np.array(found)
    near = np.hypot(*(found[:, None] - found[None]).transpose(2, 0, 1)) < agree
    best = near.sum(1).argmax()
    return found[near[best]].mean(0), int(near[best].sum())


def settle(image, q, v, size, noise, shift):
    """The camera's pointing in this look: back on a saved framing it is
    turned a little as well as shifted, which near the edges is more than a
    star's width. (pointing, stars it rests on)."""
    from scipy.optimize import least_squares
    q, n = np.array(q, float), 0
    for reach in (10, 6, 5):
        xy = project(v, q, size) + (shift if n == 0 else 0)
        peaks = np.array([_peak(image, x, y, reach) for x, y in xy])
        good = peaks[:, 0] > 8 * noise
        if good.sum() < 5:
            return None, int(good.sum())
        n = int(good.sum())
        turn = least_squares(lambda p: (project(v[good], np.r_[p, q[3:]], size) - peaks[good, 1:]).ravel(),
                             q[:3], x_scale=0.01, loss="soft_l1").x
        q = np.r_[turn, q[3:]]
    return q, n


def judge(image, t, cal, site, pointing=None):
    """Each star that should show in a stacked picture (`bumps`, its fixed
    pixels taken out) with its place, and whether it is seen (True), missing
    or much dimmed (False) or between (None); the noise; and the camera's
    pointing, which is `pointing` (the look before's) when too few stars show."""
    names, ra, dec, mag = stars()
    v = directions(ra, dec, t, site)
    alt, az = altaz(v)
    size, (w, h), mask = cal["size"], cal["size"], sky_mask(cal)
    noise = max(1.4826 * float(np.median(np.abs(image[mask]))), 0.05)
    should = clear_signal(mag, alt, cal["level"]) / noise

    def in_view(q):
        """The stars whose place is in the sky part of the picture, and the places."""
        xy = project(v, q, size)
        good = (alt > MIN_ALT) & (xy[:, 0] > 12) & (xy[:, 0] < w - 12) & (xy[:, 1] > 12) & (xy[:, 1] < h - 12)
        good[good] = mask[xy[good, 1].astype(int), xy[good, 0].astype(int)]
        return np.flatnonzero(good & (should >= SHOULD)), xy

    use, xy = in_view(np.array(cal["q"]))
    bright = use[np.argsort(mag[use])][:40]
    shift, agree = shift_of(image, xy[bright], noise)
    q, how = None, "stars"
    if agree >= 6:
        q, agree = settle(image, cal["q"], v[bright], size, noise, shift)
    if q is None:
        q, how = (np.array(pointing), "the last look") if pointing is not None else (np.array(cal["q"]), None)
    use, xy = in_view(q)
    out = []
    for i in use:
        snr = _peak(image, *xy[i], 5)[0] / noise
        seen = True if snr >= max(SEEN, PART[0] * should[i]) else False if snr < max(MISSING, PART[1] * should[i]) else None
        out.append({"name": names[i], "mag": float(mag[i]), "alt": round(float(alt[i]), 1), "az": round(float(az[i]), 1),
                    "x": round(float(xy[i][0])), "y": round(float(xy[i][1])),
                    "snr": round(snr, 1), "should": round(float(should[i]), 1), "seen": seen})
    return {"t": t, "stars": out, "noise": round(noise, 2), "pointing": [round(float(p), 6) for p in q],
            "placed_by": how, "agree": int(agree)}


def share(some):
    """(how much of these stars' sky is clear, how many stars). A star that
    is there but dimmed (None: thin cloud) counts as half."""
    worth = [0.5 if s["seen"] is None else float(s["seen"]) for s in some]
    return (sum(worth) / len(worth) if worth else None), len(worth)


def word(part):
    return "unknown" if part is None else "clear" if part >= CLEAR else "cloud" if part <= CLOUD else "patchy"


def state(look):
    """The view's word: unknown with too few stars to judge by, or when the
    view was never placed on the stars (a wrong framing looks like cloud)."""
    part, n = share(look["stars"])
    return "unknown" if n < LEAST or look["placed_by"] is None else word(part)


def patches(look):
    """The view in parts, compass point by height, each with two judged
    stars or more: [(name, share, stars)]."""
    import sky
    parts = {}
    for s in look["stars"]:
        band = "low" if s["alt"] < 30 else "half way up" if s["alt"] < 50 else "high"
        parts.setdefault((sky.compass(s["az"]), band), []).append(s)
    out = [(f"{way} {band}", *share(some)) for (way, band), some in sorted(
        parts.items(), key=lambda p: (("low", "half way up", "high").index(p[0][1]), np.mean([s["az"] for s in p[1]])))]
    return [p for p in out if p[2] >= 2]


def toward(look, alt, az, reach=12):
    """The word on one direction: the judged stars within `reach` degrees."""
    way = vectors(alt, az)
    near = [s for s in look["stars"] if vectors(s["alt"], s["az"]) @ way > np.cos(np.radians(reach))]
    part, n = share(near)
    if n < 2 or look["placed_by"] is None:
        return f"unknown: {n} judged stars within {reach}° of there (out of the camera's view, or too few)"
    return f"{word(part)}: {_count(near)} within {reach}° of there"


def trend(look, before):
    """How the same stars have changed since an earlier look: (words, opened,
    closed), or None with too few in both."""
    then = {s["name"]: s["seen"] for s in before["stars"]}
    both = [(then[s["name"]], s["seen"]) for s in look["stars"]
            if s["seen"] is not None and then.get(s["name"]) is not None]
    if len(both) < LEAST or None in (look["placed_by"], before["placed_by"]):
        return None
    opened, closed = (sum(1 for b in both if b == pair) for pair in ((False, True), (True, False)))
    net = (opened - closed) / len(both)
    words = "clearing" if net >= 0.2 else "clouding over" if net <= -0.2 else \
        "cloud moving through" if opened + closed >= 0.2 * len(both) else "steady"
    return words, opened, closed


def _count(some):
    """How many stars are seen and dimmed, in words."""
    seen, dim = (sum(1 for s in some if s["seen"] is kind) for kind in (True, None))
    return f"{seen} of {len(some)} stars that should show are seen" + (f", {dim} more dimmed" if dim else "")


def lines(look):
    """One look in words."""
    at = datetime.fromtimestamp(look["t"]).strftime("%H:%M")
    now = state(look)
    head = f"security camera {at}: {now}" + (f", {_count(look['stars'])}" if look["stars"] else
                                             ", no stars to judge by")
    if now == "unknown" and look["placed_by"] is None:
        head += " (no star pattern found and none before it tonight: thick cloud, or the camera is not on its sky view)"
    out = [head + (f"; {look['trend']}" if look.get("trend") else "")]
    if now == "patchy":
        groups = {}
        for name, p, _ in patches(look):
            groups.setdefault(word(p), []).append(name)
        out += [f"  {k}: {', '.join(groups[k])}" for k in ("clear", "patchy", "cloud") if k in groups]
    return out


# ------------------------------------------------------------ the camera

MOVED = config.DATA / "cache" / "skycam-moved"   # the camera was taken off its stand (skysweep.py); its text says when


def calibration():
    """Where the camera points, or None: never calibrated, or moved since
    (a skyline sweep), when its cloud map would be about the wrong sky."""
    try:
        if MOVED.exists() and (not CALIBRATION.exists() or MOVED.stat().st_mtime > CALIBRATION.stat().st_mtime):
            return None
        return records.read(CALIBRATION) or None
    except (OSError, ValueError):
        return None


def capture(n=FRAMES, camera=None, secs=None):
    """The camera's stills, the right way up, each with its time: n of them, or for `secs`. A few that do not come are
    left out: one late picture used to throw the whole look away (29 December 2026, 25 looks of 51 lost in an evening)."""
    import cv2
    import reolink
    import tempfile
    with tempfile.TemporaryDirectory(dir=config.DATA / "cache") as spare, (camera or reolink.Camera)() as cam:
        began, i, missed = time.time(), 0, 0
        while (time.time() - began < secs) if secs else i < n:
            path = os.path.join(spare, "now.jpg")
            before = time.time()
            i += 1
            try:
                cam.snap(path)
            except OSError:
                missed += 1
                if missed > MISSED_MOST:
                    raise
                continue
            frame = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if frame is not None:
                yield frame[::-1, ::-1], (before + time.time()) / 2


def picture(image, look, path, cal=None):
    """The stack brightened, each judged star ringed: green seen, red
    missing. Only the sky is kept: the houses beside it are not."""
    import cv2
    mask = sky_mask(cal or calibration())
    low, high = np.percentile(image[mask][::7], [1, 99.8])
    grey = np.clip((cv2.GaussianBlur(image.astype(np.float32), (0, 0), 0.8) - low * 0.8)
                   / max(high * 1.3 - low * 0.8, 1), 0, 1) ** 0.7 * 255
    out = cv2.cvtColor(np.where(mask, grey, 0).astype(np.uint8), cv2.COLOR_GRAY2BGR)
    for s in look["stars"] if look else []:
        colour = {True: (90, 220, 90), False: (70, 70, 255), None: (150, 150, 150)}[s["seen"]]
        cv2.circle(out, (s["x"], s["y"]), 16, colour, 2, cv2.LINE_AA)
    if look:
        cv2.putText(out, f"{datetime.fromtimestamp(look['t']):%d %b %H:%M}  {state(look)}", (1250, 1860),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.6, (230, 230, 230), 3, cv2.LINE_AA)
    path.parent.mkdir(parents=True, exist_ok=True)
    spare = path.with_name(path.stem + ".part.jpg")
    cv2.imwrite(str(spare), out, [cv2.IMWRITE_JPEG_QUALITY, 88])
    os.replace(spare, path)


def looks(since_s=12 * 3600):
    """The kept looks, oldest first."""
    try:
        return [r for r in records.lines(RECORD, 400) if r["t"] > time.time() - since_s]
    except (OSError, ValueError):
        return []


EVENTS = {"clear": "clear", "cloud": "obscured", "unknown": "unknown"}


def event(was, now):
    """What a change of state is called, None when it is none. Out of `unknown` into patchy nothing is known to have changed."""
    if was in (None, now):
        return None
    if now == "patchy":
        return {"cloud": "clearing", "clear": "clouding over"}.get(was)
    return EVENTS[now]


def answer(t, now, method, framing, words, seen=None, judged=None, every=5):
    """Keep one look's answer, with the event it makes. The look before counts only from the same view by the same method, and
    while it was still good: across a gap, nobody saw the sky change."""
    before = next(iter(reversed(answers())), None)
    if before and not (before["method"] == method and before["framing"] == framing and before["t"] <= t <= before["good_until"]):
        before = None
    was = before["state"] if before else None
    kept = {"t": t, "state": now, "event": event(was, now), "since": before["since"] if was == now else t, "method": method,
            "framing": framing, "seen": seen, "judged": judged, "good_until": t + 3 * max(every * 60, GAP_S), "words": words}
    records.check(kept, "skycam")
    ANSWERS.parent.mkdir(parents=True, exist_ok=True)
    with ANSWERS.open("a", encoding="utf-8") as log:
        log.write(json.dumps(kept) + "\n")
    for_the_watcher(t, now)
    return kept


CLOUDS = {"clear": 0, "patchy": 50, "cloud": 100, "unknown": -1}


def for_the_watcher(t, now):
    """The state as INDI's Weather Watcher reads it. Unknown has its own line, so it is never told as cloud; -1 is no measurement.
    The file's own time is the look's: a reader that knows a maximum age sees a watch that has died."""
    new = WATCHER.with_suffix(f".{os.getpid()}")
    new.write_text(f"clouds={CLOUDS[now]}\nunknown={int(now == 'unknown')}\n"
                   f"time={datetime.fromtimestamp(t, timezone.utc):%Y-%m-%dT%H:%M:%SZ}\n", encoding="utf-8")
    os.utime(new, (t, t))
    new.replace(WATCHER)


def answers(last=1):
    try:
        return records.lines(ANSWERS, last)
    except (OSError, ValueError):
        return []


def newest(now=None):
    """The camera's newest answer while it is still the sky now, or None: {state, method, words, t, ...}."""
    now = now or time.time()
    kept = [a for a in answers() if now <= a["good_until"]]
    # A watch started before answers were kept writes only its count (28 December 2026).
    plain = records.read(PLAIN_LOOK, None) or {}
    if plain.get("sky") and 0 <= now - plain["t"] <= 600 and (not kept or plain["t"] > kept[-1]["t"] + 1):
        return {"t": plain["t"], "state": plain["sky"], "method": "count", "framing": plain.get("framing", "sky"),
                "seen": plain.get("stars"), "words": plain["words"]}
    return kept[-1] if kept else None


CLEARING_TOLD = config.DATA / "cache" / "skycam-clearing-told.json"
CLEARING_AGAIN_S = 30 * 60      # broken cloud clears over and over: one message for it


def get_ready(said, say=print):
    """What the person chose to have done as the sky starts to clear ([skycam] in config.toml, all off by default).
    Calling them once it is clear is alert.cleared's. Never the mount, and a failure here never stops the watch."""
    if said["event"] not in ("clearing", "clear"):
        return
    chosen = config.hardware().get("skycam", {})
    if chosen.get("clearing_message"):
        try:
            told = records.read(CLEARING_TOLD, {}) or {}
            if said["t"] - told.get("t", 0) >= CLEARING_AGAIN_S:
                import notify
                records.write(CLEARING_TOLD, {"t": said["t"]})
                notify.send(f"The sky is clearing, by the security camera ({said['state']}).")
        except Exception as problem:      # noqa: BLE001
            say(f"  sky clearing: no message sent ({problem})")
    if chosen.get("clearing_cool"):
        try:
            why = not_cooled()
            if why:
                say(f"  sky clearing: the camera is not cooled ({why})")
            else:
                import keeper
                keeper.bring_up(say)
        except (Exception, SystemExit) as problem:      # noqa: BLE001
            say(f"  sky clearing: the camera is not cooled ({problem})")


def not_cooled():
    """Why a clearing sky does not cool the camera, or None: only with the kit out and a night's work waiting for it."""
    import cameralock
    import keeper
    import kitwatch
    import schedule
    if config.DEMO:
        return "the demo has no camera to cool"
    if kitwatch.status().get("state") != "out":
        return "the kit is not recorded outside and uncovered"
    if keeper.running():
        return "it is held cold already"
    holder = cameralock.holder()
    if holder and schedule.alive(holder[0]):
        return "another program has it"
    try:
        going = schedule.alive(int(schedule.RUNNER.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        going = False
    if not going:
        return "no schedule is running"
    if not any(s.get("status") in ("queued", "running") and schedule.is_sky_step(s) for s in schedule.load()["steps"]):
        return "the schedule has nothing left under the sky"
    return None


def opening(within=180):
    """Whether the camera saw the sky start to clear in the last few minutes, for a wait to look more often."""
    said = newest()
    return bool(said and said["state"] in ("clear", "patchy") and said.get("event") != "clouding over"
                and time.time() - said.get("since", 0) <= within)


def over(ra, dec, site):
    """The map's word on one place in the sky now (degrees): clear, patchy, cloud or unknown. Always unknown from a star count."""
    said, kept = newest(), looks(STALE_S)
    if not said or said["method"] != "map" or not kept or abs(kept[-1]["t"] - said["t"]) > 1:
        return "unknown"
    alt, az = altaz(directions(np.array([float(ra)]), np.array([float(dec)]), time.time(), site))
    return toward(kept[-1], float(alt[0]), float(az[0])).split(":")[0]


def _last_bumps():
    """The look before's bumps and time, to tell fixed pixels from stars; None when too old or too new."""
    for path in (LAST, _older()):       # a minute apart, the last look is too new and the one before it serves
        try:
            with np.load(path) as kept:
                if APART_S <= time.time() - float(kept["t"]) < 3600:
                    return kept["bumps"].astype(np.float32)
        except (OSError, ValueError, KeyError):
            pass
    return None


def _older():
    return LAST.with_name("skycam-before.npz")


def look(cal, site, say=print, camera=None, every=5, was=None):
    """One look: a burst, its stack, the map, the record and the picture.
    With no look in the last hour a second burst follows a minute after the
    first, since the fixed pixels are only told apart by the stars moving."""
    before = _last_bumps()
    if before is None:
        first = [f for f, _ in capture(camera=camera)]
        before = bumps(np.mean(first, axis=0))
        time.sleep(APART_S)
    frames = list(capture(camera=camera))
    t = float(np.mean([when for _, when in frames]))
    plain = np.mean([f for f, _ in frames], axis=0)
    here = bumps(plain)
    stay = fixed(here, before)
    stack = Stack(cal["q"], cal["size"], site["latitude"], t)
    for frame, when in frames:
        stack.add(frame - stay, when)
    kept = looks()
    placed = [k for k in kept if k["placed_by"] == "stars"]
    pointing = placed[-1]["pointing"] if placed and t - placed[-1]["t"] < 3 * 3600 else None
    found = judge(bumps(stack.mean), t, cal, site, pointing)
    earlier = [k for k in kept if TREND_S[0] <= t - k["t"] <= TREND_S[1]]
    change = trend(found, earlier[-1]) if earlier else None
    if change:
        found["trend"] = (f"{change[0]} since {datetime.fromtimestamp(earlier[-1]['t']):%H:%M} "
                          f"({change[1]} stars opened, {change[2]} covered)")
    found["state"] = state(found)
    with RECORD.open("a", encoding="utf-8") as log:
        log.write(json.dumps(found) + "\n")
    spare = LAST.with_name("skycam-last.part.npz")
    np.savez_compressed(spare, bumps=here.astype(np.float16), t=t)
    if LAST.exists():
        os.replace(LAST, _older())
    os.replace(spare, LAST)
    if not kept or kept[-1].get("state") != found["state"] or t // PICTURE_S != kept[-1]["t"] // PICTURE_S:
        picture(stack.mean, found, PICTURES / f"{datetime.fromtimestamp(t):%Y%m%d-%H%M%S}.jpg")
    picture(stack.mean, found, NEWEST)
    for line in lines(found):
        say(line)
    get_ready(answer(t, settled(found, was), "map", "sky", lines(found)[0], sum(s["seen"] is True for s in found["stars"]),
                     len(found["stars"]), every), say)
    return found


def newest_lines(now=None):
    """The last look in words for a briefing, or [] when it is not the sky now."""
    kept = looks(STALE_S)
    if kept:
        return [line.strip() for line in lines(kept[-1])]
    # Counting stars with no map (watch_plain) keeps its looks apart: they say nothing of directions.
    last = records.read(PLAIN_LOOK, None) or {}
    return [last["words"]] if (now or time.time()) - last.get("t", 0) < STALE_S else []


class OnTheSky:
    """The camera on its "sky" framing (or another saved one), back on
    "telescope" at the end. One at a time (a lock), and not while the stream
    shows the telescope by it."""

    def __init__(self, framing="sky"):
        self.framing = framing

    def __enter__(self):
        import fcntl
        import reolink
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        self.lock = LOCK.open("a+")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.seek(0)
            raise SystemExit("the security camera is already being steered "
                             f"({self.lock.read().strip() or 'another skycam.py'})") from None
        self.lock.truncate(0)
        self.lock.write(f"skycam.py, pid {os.getpid()}\n")
        self.lock.flush()
        if on_the_stream():
            raise SystemExit("the stream is showing the telescope through the security camera: left as it is")
        with reolink.Camera() as cam:
            views = {p["name"]: p["id"] for p in cam.presets()}
            if not {self.framing, "telescope"} <= set(views):
                raise SystemExit(f'no "{self.framing}" and "telescope" framings saved in the camera (./ty gearcam preset save)')
            lights = cam.lights()
            if lights["spotlight"] or lights["ir"] != "Off":
                cam.set_lights(spotlight=False, ir="Off")
            self.back = views.get("stream", views["telescope"])     # the stream's crop is for its own framing
            self.sky, self.fresh = views[self.framing], True
            cam.preset_goto(self.sky)
        time.sleep(5)           # it arrives and refocuses
        return self

    def again(self):
        """Back on the sky before a look: the camera turns by itself to follow a person who comes into view, and stays there
        (the owner, 29 December 2026, who likes that it does)."""
        if not self.fresh:
            import reolink
            with reolink.Camera() as cam:
                cam.preset_goto(self.sky)
            time.sleep(5)
        self.fresh = False

    def __exit__(self, *_):
        import reolink
        from broadcast import scopecam
        if scopecam.waiting():      # on the stream: it stays on the sky
            print("security camera: left on the sky, which the stream is showing", flush=True)
            self.lock.close()
            return
        try:
            with reolink.Camera() as cam:
                cam.preset_goto(self.back)
            print("security camera: back on the telescope", flush=True)
        except (Exception, SystemExit) as problem:     # noqa: BLE001
            print(f"security camera: NOT put back on the telescope ({problem}): "
                  f"./ty gearcam preset goto {self.back}", flush=True)
        self.lock.close()


def on_the_stream():
    """Whether the stream is up and set to show the telescope by this camera.
    20 December 2026: it was taken to be whenever the stream ran, and with
    no crop set the stream does not use the camera at all."""
    import readiness
    from broadcast import scopecam
    return scopecam.settings() is not None and not scopecam.waiting() and readiness.check_streams(False)["state"] == "ok"


def settled(look, was, margin=0.1):
    """The word said on a change: a share near a boundary keeps the word it
    had until it is `margin` past it (20 December 2026: thin cloud turned
    clear and patchy over every ten minutes, each a message)."""
    now = state(look)
    part, _ = share(look["stars"])
    if {now, was} == {"clear", "patchy"} and abs(part - CLEAR) < margin:
        return was
    if {now, was} == {"cloud", "patchy"} and abs(part - CLOUD) < margin:
        return was
    return now


def watch(cal, site, every, until=None, say=print, call=None):
    import activity
    import alert
    with activity.job("skycam", kind="service") as job, OnTheSky() as sky:
        was, failed, asked = None, 0, time.time()
        while until is None or datetime.now() < until:
            began = time.time()
            try:
                sky.again()
                found = look(cal, site, say, every=every, was=was)
                failed = 0
            except (OSError, RuntimeError, ValueError, SystemExit) as problem:
                if isinstance(problem, SystemExit) and problem.code == 143:
                    raise
                failed += 1
                say(f"{datetime.now():%H:%M} security camera: no look ({problem})")
                if failed >= 6:
                    raise SystemExit("the security camera has given no look six times running") from None
            else:
                now = settled(found, was)
                alert.cleared(now, say, room=call, since=asked)
                if now != was:
                    job.milestone(lines(found)[0])
                    was = now
            time.sleep(max(5, every * 60 - (time.time() - began)))


# ------------------------------------------------------------ another camera: this computer's webcam

def webcam_stills(n, number=0, longest=8000):
    """`n` stills from the webcam at its longest exposure (0.8 s on the HP HD Camera, in its own units of 0.1 ms), and the exposure
    it says it took: [(frame, time)], seconds. Left on automatic again."""
    import cv2
    cam = cv2.VideoCapture(number, cv2.CAP_V4L2)
    if not cam.isOpened():
        raise SystemExit(f"no webcam at /dev/video{number}, or something else has it")
    try:
        cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"YUYV"))      # not squeezed: JPEG smooths faint stars away
        cam.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)          # by hand
        cam.set(cv2.CAP_PROP_EXPOSURE, longest)
        out = []
        for i in range(n + 3):          # the first few are at the exposure before
            good, frame = cam.read()
            if good and i >= 3:
                out.append((cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), time.time()))
        return out, cam.get(cv2.CAP_PROP_EXPOSURE) / 10000
    finally:
        cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 3)
        cam.release()


def try_webcam(say=print, wait=90, number=0):
    """Two bursts, and how many stars moved between them: whether this camera is worth fitting in (docs/skycam-spec.md, "Other
    cameras"). Refused while guiding: it shares a USB controller with the guide camera."""
    import cv2
    import guider
    if guider.owner():
        raise SystemExit("the guide camera is in use, on the same USB controller: try when nothing is guiding")
    stacks = []
    for last in (False, True):
        began = time.time()
        stills, exposure = webcam_stills(FRAMES, number)
        if len(stills) < FRAMES // 2:
            raise SystemExit(f"the webcam gave {len(stills)} of {FRAMES} stills")
        stacks.append(np.mean([f for f, _ in stills], axis=0))
        say(f"{len(stills)} stills of {exposure:g} s in {time.time() - began:.0f} s, level {np.median(stacks[-1]):.1f} of 255")
        if not last:
            time.sleep(wait)
    one, two = map(bumps, stacks)
    n = len(drifting(one, two, np.ones(two.shape, bool)))
    PICTURES.mkdir(parents=True, exist_ok=True)
    path = PICTURES / f"webcam-{datetime.now():%Y%m%d-%H%M%S}"
    np.savez_compressed(f"{path}.npz", one=stacks[0].astype(np.float32), two=stacks[1].astype(np.float32))
    low, high = np.percentile(stacks[1], (1, 99.9))
    cv2.imwrite(f"{path}.jpg", np.clip((stacks[1] - low) * 255 / max(high - low, 1), 0, 255).astype(np.uint8))
    say(f"webcam: {n} stars moving across its view. Look at it before believing it: {path}.jpg")
    return n


# ------------------------------------------------------------ where the camera points

PLAIN = 10, 4           # moving stars with no map to judge by: clear at the first, cloud under the second


def by_count(n):
    return "clear" if n >= PLAIN[0] else "patchy" if n >= PLAIN[1] else "cloud"


DARK_ENOUGH = -8        # the sun this far down before stars are counted (28 December 2026: 40 "stars" in twilight)


def calibrate_sun():
    from calibrate import sun_altitude
    return sun_altitude()


def watch_plain(outline, site, every, until=None, say=print, call=None, framing="sky"):
    """The watch while where the camera points is not known (it was taken off its stand): how many stars drift across
    the part of the picture that is sky. The first clear look finds the pointing again; that is returned, for
    watch(). None when `until` came first. 26 December 2026: cloud and rain, the telescope bagged, and the owner
    wanted the sky watched by this camera, which had refused since a skyline sweep.
    On another framing (27 December 2026, the west) it only counts: the map kept is the "sky" framing's."""
    import activity
    import alert
    with activity.job("skycam", kind="service") as job, OnTheSky(framing) as sky:
        was, failed, asked, recent = None, 0, time.time(), []
        while until is None or datetime.now() < until:
            began = time.time()
            try:
                sky.again()
                bursts = pair_up(recent)
                failed = 0
            except (OSError, RuntimeError, ValueError) as problem:
                failed += 1
                say(f"{datetime.now():%H:%M} security camera: no look ({problem})")
                if failed == 6:         # its Wi-Fi comes and goes in the garden (28 December 2026): said once, and kept at
                    job.milestone("the security camera has given no look six times running: still trying")
            else:
                means = [np.mean([f for f, _ in b], axis=0) for b in bursts]
                one, two = map(bumps, means)
                here = {"size": list(means[0].shape[::-1]), "sky": outline}
                picture(means[1], None, NEWEST, here)       # for judging by eye
                if calibrate_sun() > DARK_ENOUGH:           # no stars yet: twigs and cloud would be counted for them
                    if was is None:
                        say(f"security camera {datetime.now():%H:%M}: a picture taken, too light yet to count stars")
                        was = "light"
                    answer(time.time(), "unknown", "count", framing, "too light yet to count stars", every=every)
                    time.sleep(max(5, every * 60 - (time.time() - began)))
                    continue
                n = len(drifting(one, two, sky_mask(here)))
                now = by_count(n)
                alert.cleared(now, say, room=call, since=asked)
                words = f"security camera {datetime.now():%H:%M}: {now}, {n} stars moving across its view (no map yet)"
                say(words)
                records.write(PLAIN_LOOK, {"t": time.time(), "words": words, "sky": now, "stars": n, "framing": framing})
                get_ready(answer(time.time(), now, "count", framing, words, n, every=every), say)
                if now != was:
                    job.milestone(words)
                    was = now
                if now == "clear" and framing == "sky":
                    try:
                        return calibrate(outline, site, say, bursts)
                    except SystemExit as problem:
                        say(f"  the map not found yet: {problem}")
            time.sleep(max(5, every * 60 - (time.time() - began)))
    return None


def pair_up(recent, wait=90):
    """A burst now and an earlier one far enough back for the stars to have moved: one of `recent` (kept by the watch,
    changed here), so a look a minute costs one burst; or, with none, one taken now and another after `wait`."""
    burst = list(capture())
    recent.append((time.time(), burst))
    earlier = [b for t, b in recent[:-1] if PAIR_S[0] <= recent[-1][0] - t <= PAIR_S[1]]
    if not earlier:
        time.sleep(wait)
        earlier = [burst]
        burst = list(capture())
        recent.append((time.time(), burst))
    del recent[:-3]
    return earlier[-1], burst


def drifting(now, later, mask, least=2, most=40):
    """The stars of two looks with no idea where the camera points: places
    bright in the later look that were not in the earlier, (x, y, signal)."""
    from scipy import ndimage
    moved = later - fixed(later, now)
    noise = 1.4826 * float(np.median(np.abs(later[mask])))
    spots, _ = ndimage.label((moved > 4 * noise) & mask)
    best = np.unique(spots[(moved > 8 * noise) & mask])
    best = best[best > 0]
    if not len(best):
        return np.zeros((0, 3))
    peaks = ndimage.maximum(moved, spots, best)
    places = np.array(ndimage.center_of_mass(moved, spots, best))
    return np.array(sorted(zip(places[:, 1], places[:, 0], peaks), key=lambda s: -s[2]))[:most]


def _frame(a, b):
    one, three = a / np.linalg.norm(a), np.cross(a, b)
    three = three / np.linalg.norm(three)
    return np.stack([one, np.cross(three, one), three], axis=1)


def find_pointing(found, v, mag, alt, size, focal=range(1200, 2400, 25)):
    """The camera's pointing and lens from its stars alone. Each pair of the
    brightest is tried as each pair of bright catalogue stars the same angle
    apart; the pointing that puts most of the others on stars is refined.
    (q, stars matched, rms in pixels)."""
    from scipy.spatial import cKDTree
    from scipy.spatial.transform import Rotation
    places = found[:, :2]
    up = alt > 5
    bright, all_ = np.flatnonzero(up & (mag < 2.6)), np.flatnonzero(up & (mag < 4.3))
    tree = cKDTree(v[all_])
    apart = np.arccos(np.clip(v[bright] @ v[bright].T, -1, 1))
    best = (0, 0.0, None)
    for f in focal:
        rays = unproject(places, np.array([0, 0, 0, f, 0, 0, 0], float), size)
        for i, j in ((i, j) for j in range(1, min(5, len(rays))) for i in range(j)):
            angle = np.arccos(np.clip(rays[i] @ rays[j], -1, 1))
            for m, n in zip(*np.nonzero((np.abs(apart - angle) < 0.035) & (apart > 0.02))):
                turn = _frame(v[bright[m]], v[bright[n]]) @ _frame(rays[i], rays[j]).T
                off, _ = tree.query(rays @ turn.T)
                near = off < 0.025
                score = (int(near.sum()), -float(off[near].mean()) if near.any() else 0.0)
                if score > best[:2]:
                    best = (*score, np.r_[Rotation.from_matrix(turn).as_rotvec(), f, 0, 0, 0])
    q = best[2]
    if q is None:
        return None, 0, 0.0
    return refine(q, places, v[up & (mag < 4.8)], size)


FREE = [0.01, 0.01, 0.01, 50, 0.05, 20, 20]      # how far each part of the pointing is likely to move in a fit


def refine(q, places, v, size, steps=(45, 25, 12, 8)):
    """The pointing and lens fitted to the moving points found (the lens's middle held)."""
    from scipy.optimize import least_squares
    from scipy.spatial import cKDTree
    for reach in (*steps, steps[-1]):
        off, which = cKDTree(project(v, q, size)).query(places)
        near = off < reach
        if near.sum() < 6:
            return q, int(near.sum()), 0.0
        part = least_squares(lambda p: (project(v[which[near]], np.r_[p, 0, 0], size) - places[near]).ravel(), q[:5],
                             x_scale=FREE[:5], loss="soft_l1").x
        q = np.r_[part, 0, 0]
    off, _ = cKDTree(project(v, q, size)).query(places)
    near = off < steps[-1]
    return q, int(near.sum()), float(np.sqrt((off[near] ** 2).mean())) if near.any() else 0.0


def sharpen(q, image, v, mag, size, mask):
    """The pointing and the whole lens fitted to every catalogue star that
    shows, out to the edges: (q, rms in pixels, which stars, their signals)."""
    from scipy.optimize import least_squares
    noise = max(1.4826 * float(np.median(np.abs(image[mask]))), 0.05)
    w, h = size
    for reach in (14, 10, 6, 5):
        xy = project(v, q, size)
        good = (mag < 4.6) & (v[:, 2] > 0.17) & (xy > 12).all(1) & (xy[:, 0] < w - 12) & (xy[:, 1] < h - 12)
        good[good] = mask[xy[good, 1].astype(int), xy[good, 0].astype(int)]
        which = np.flatnonzero(good)
        peaks = np.array([_peak(image, *xy[i], reach) for i in which])
        shows = peaks[:, 0] > 8 * noise
        which, peaks = which[shows], peaks[shows]
        q = least_squares(lambda p: (project(v[which], p, size) - peaks[:, 1:]).ravel(), q, x_scale=FREE, loss="soft_l1").x
    off = np.hypot(*(project(v[which], q, size) - peaks[:, 1:]).T)
    return q, float(np.sqrt((off ** 2).mean())), which, peaks[:, 0]


def calibrate(sky_outline, site, say=print, bursts=None):
    """Find where the "sky" framing points and keep it. Needs a mostly clear
    sky. `sky_outline`: the corners of the part that is sky, in the picture
    the right way up."""
    if bursts is None:
        with OnTheSky():
            say("two bursts, 90 s apart, so the stars move off the fixed pixels")
            first = list(capture())
            time.sleep(90)
            bursts = first, list(capture())
    size = list(bursts[0][0][0].shape[::-1])
    one, two = (bumps(np.mean([f for f, _ in b], axis=0)) for b in bursts)
    t = float(np.mean([when for _, when in bursts[1]]))
    cal = {"size": size, "sky": sky_outline}
    found = drifting(one, two, sky_mask(cal))
    say(f"{len(found)} moving points of light")
    if len(found) < 10:
        raise SystemExit("too few stars to find the pointing by: wait for a clearer sky")
    _, ra, dec, mag = stars()
    v = directions(ra, dec, t, site)
    alt, _ = altaz(v)
    q, n, rms = find_pointing(found, v, mag, alt, size)
    if n < max(10, 0.6 * len(found)) or rms > 6:
        raise SystemExit(f"no pointing fits: {n} of {len(found)} stars matched, {rms:.1f} px; nothing kept")
    q, rms, which, gave = sharpen(q, two - fixed(two, one), v, mag, size, sky_mask(cal))
    if len(which) < 20 or rms > 4:
        raise SystemExit(f"the lens does not fit: {len(which)} stars, {rms:.1f} px; nothing kept")
    cal.update(q=[float(p) for p in q], stars=len(which), rms_px=round(rms, 2), level=1.0,
               made=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    # What a star gives through a clear sky, measured as a look measures it.
    stack = Stack(q, size, site["latitude"], t)
    for frame, when in bursts[1]:
        stack.add(frame - fixed(two, one), when)
    sharp, xy = bumps(stack.mean), project(v[which], q, size)
    ratio = [_peak(sharp, x, y, 5)[0] / clear_signal(mag[i], alt[i], 1.0) for (x, y), i in zip(xy, which)]
    cal["level"] = round(float(np.median(ratio)), 2)
    records.write(CALIBRATION, cal)
    middle = altaz(unproject(np.array(size) / 2.0, q, size))
    say(f"the sky framing points {middle[0]:.0f}° up, bearing {middle[1]:.0f}°: {len(which)} stars, {rms:.1f} px. Kept.")
    return cal


# ------------------------------------------------------------ the command

def _until(text):
    if not text:
        return None
    hour, minute = (int(p) for p in text.split(":"))
    end = datetime.now().replace(hour=hour, minute=minute, second=0, microsecond=0)
    return end if end > datetime.now() else end + timedelta(days=1)


def _stopped(_number, _frame):
    raise SystemExit(143)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--show", action="store_true", help="the last looks, from the record; touches nothing")
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("look", help="one look now")
    w = sub.add_parser("watch", help="a look every few minutes")
    w.add_argument("--every", type=float, default=1, metavar="MINUTES")
    w.add_argument("--until", metavar="HH:MM")
    w.add_argument("--call", metavar="ROOM", help="when it clears, call the owner by this room's lights (the Hue app's "
                   "name), a message and the phone's alarm, whether or not the telescope is recorded bagged")
    w.add_argument("--sky", help="with no calibration: the corners of the sky, as calibrate takes them; stars are "
                                 "counted there until a clear look finds where the camera points")
    w.add_argument("--stay", action="store_true", help="asked for with the telescope indoors: the night's end leaves it "
                                                        "running (./ty jobs --stop skycam, or --until, ends it)")
    w.add_argument("--framing", default="sky", help="another of the camera's saved framings (./ty gearcam preset save), "
                   "with --sky: stars are counted there, with no map")
    a = sub.add_parser("at", help="the newest look's word on one direction")
    a.add_argument("alt", type=float)
    a.add_argument("az", type=float)
    s = sub.add_parser("stack", help="a deep picture of the sky")
    s.add_argument("--secs", type=float, default=300)
    sub.add_parser("webcam", help="whether this computer's own webcam sees stars")
    c = sub.add_parser("calibrate", help="where the sky framing points")
    c.add_argument("--sky", required=True, help='the corners of the sky in the picture the right way up: "x,y x,y ..."')
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(line_buffering=True)
    signal.signal(signal.SIGTERM, _stopped)
    kept = looks()
    if args.show or args.cmd is None:
        for one in kept[-12:]:
            print("\n".join(lines(one)))
        now = newest()
        if now and now["method"] == "count":
            print(now["words"])
        if not kept and not now:
            print("no looks in the last 12 hours")
        return 0
    if args.cmd == "at":
        if not kept or time.time() - kept[-1]["t"] > STALE_S:
            print("no look in the last 20 minutes")
            return 1
        print(f"{datetime.fromtimestamp(kept[-1]['t']):%H:%M} {toward(kept[-1], args.alt, args.az)}")
        return 0
    os.nice(10)             # imaging comes first on this computer
    if args.cmd == "webcam":
        try_webcam()
        return 0
    site = config.load()["site"]
    if args.cmd == "calibrate":
        calibrate([[int(p) for p in pair.split(",")] for pair in args.sky.split()], site)
        return 0
    cal = calibration()
    if args.cmd == "watch" and args.framing != "sky":
        if not args.sky:
            ap.error("--framing needs --sky, the corners of the sky in that view")
        watch_plain([[int(p) for p in pair.split(",")] for pair in args.sky.split()], site, args.every,
                    _until(args.until), call=args.call, framing=args.framing)
        return 0
    if cal is None and args.cmd == "look":
        # Calibration places cloud by bearing; a plain picture still shows
        # cloud, gaps and whether it points at the ground (21 December 2026).
        with OnTheSky(), __import__("reolink").Camera() as cam:
            PICTURES.mkdir(parents=True, exist_ok=True)
            cam.snap(NEWEST)
        print(f"not calibrated{' (' + MOVED.read_text().strip() + ')' if MOVED.exists() else ''}: "
              f"a plain picture only, to judge by eye: {NEWEST}")
        return 0
    if cal is None and args.cmd == "watch" and args.sky:
        cal = watch_plain([[int(p) for p in pair.split(",")] for pair in args.sky.split()], site, args.every,
                          _until(args.until), call=args.call)
        if cal is None:
            return 0
    if cal is None:
        why = f" (moved: {MOVED.read_text().strip()})" if MOVED.exists() else ""
        raise SystemExit(f"where the camera points is not known{why}: ./ty skycam calibrate --sky, under a clear sky")
    if args.cmd == "watch":
        watch(cal, site, args.every, _until(args.until), call=args.call)
        return 0
    with OnTheSky():
        if args.cmd == "look":
            look(cal, site)
            print(NEWEST)
            return 0
        from itertools import islice
        before, taken = _last_bumps(), capture(secs=args.secs)
        first = list(islice(taken, FRAMES))
        stay = 0 if before is None else fixed(bumps(np.mean([f for f, _ in first], axis=0)), before)
        stack = Stack(cal["q"], cal["size"], site["latitude"], first[0][1] + args.secs / 2)
        for some in (first, taken):
            for frame, when in some:
                stack.add(frame - stay, when)
        path = PICTURES / f"stack-{datetime.now():%Y%m%d-%H%M%S}.jpg"
        picture(stack.mean, None, path)
        print(f"{stack.n} frames stacked: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
