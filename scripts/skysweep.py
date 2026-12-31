#!/usr/bin/env python3
"""The skyline from the security camera: a daylight sweep, stitched by Hugin.

    ./ty skysweep probe                  how far a second of pan and of tilt turns the view
    ./ty skysweep run [--in-place]       the sweep, the stitch and the skyline, set aside
    ./ty skysweep run --add FOLDER       another sweep (the camera leant back) stitched in with it
    ./ty skysweep stitch FOLDER          Hugin again on a sweep's pictures
    ./ty skysweep skyline FOLDER [--turn DEG]    the skyline from a stitched sweep, set aside
    ./ty skysweep use FILE --checked "what you saw"   put a set-aside sweep in use
    ./ty skysweep selftest               the stitch and the angles on a made-up garden

The Reolink stands on a tripod where the telescope's open end would be, on a
cloudy afternoon if need be: no mount, no clear sky. It is turned to the
bottom and left of its travel, then sweeps row by row up its tilt, taking a
picture at each step; a picture that matches the one before it says the
travel has ended. Hugin (cpfind, autooptimiser, nona, enblend) finds each
picture's direction, the lens's field and its distortion from their overlaps
and makes one cylindrical panorama, the projection panorama.py reads: across
it, bearing runs evenly; up it, height goes as the tangent.

Heights come from Hugin's levelled panorama; the compass (where north is in
it) from the shape of the skyline in use, turned until it fits best, or from
--turn. The heights are never fitted to the old skyline: it is a reference,
and the tripod's legs have been lowered since it was measured. The result is
set aside (horizon.set_aside), never put in use by itself: `use` does that
on a person's word, and keeps the skyline in use wherever the sweep saw
nothing. Then the telescope checks chosen bearings (./ty horizon --trace).

While it runs it holds the camera's steering (reolink.Steering), so the sky
watch and gearcam's moves leave it alone. It saves no framing over the
camera's own. Unless --in-place, it marks the sky watch's calibration as
stale (skycam.MOVED): the camera has been taken off its stand, and
./ty skycam calibrate --sky is owed once it is back.

Pictures are kept full size in horizon/sweeps/WHEN/, never in the repository:
they show the garden.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

import config
import horizon
import interface
import records

SWEEPS = config.DATA / "horizon" / "sweeps"
PROBE = config.DATA / "cache" / "skysweep-probe.json"
HFOV = 90.0             # the E1 Outdoor's field across at its widest (Reolink's figure); Hugin refines it
PER_DEG = 1 / 0.15      # panorama pixels to a degree: a pole 0.15° wide is a pixel
TOP = 80.0              # degrees up the panorama runs to (a cylinder cannot reach the zenith)
BOTTOM = -15.0
STIFF = 0.5             # panorama.line_under's cost of a step: low, so a pole a pixel wide stays
SAME = 2.0              # mean grey difference (of 255) under which two pictures are one view
OVERLAP = 0.4           # of the field shared by neighbouring pictures


def say(text):
    print(text, file=sys.stderr, flush=True)


# --- the camera ------------------------------------------------------------------

def grey(path, size=160):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert("L").resize((size, size * 3 // 4)), np.float32)


def shift(a, b):
    """How far picture b's view has moved from a's, in shares of the picture
    (across, down): where a's centre lands in b, by SIFT features, Lowe's
    ratio test and a RANSAC homography. None when they share too little
    (two looks at bare sky).
    Plain ORB matches were fooled by the rendered wall and moving cloud
    (21 December 2026: neighbours along one row came out moving both ways)."""
    import cv2
    ga, gb = (grey(x, 960).astype(np.uint8) for x in (a, b))
    sift = cv2.SIFT_create(3000)
    ka, da = sift.detectAndCompute(ga, None)
    kb, db = sift.detectAndCompute(gb, None)
    if da is None or db is None or len(ka) < 10 or len(kb) < 10:
        return None
    good = [m for m, n in cv2.BFMatcher().knnMatch(da, db, k=2) if m.distance < 0.7 * n.distance]
    if len(good) < 12:
        return None
    src = np.float32([ka[m.queryIdx].pt for m in good])
    dst = np.float32([kb[m.trainIdx].pt for m in good])
    hom, mask = cv2.findHomography(src, dst, cv2.RANSAC, 6)
    if hom is None or mask.sum() < 12:
        return None
    cx, cy = cv2.perspectiveTransform(np.float32([[[480, 360]]]), hom)[0, 0]
    return float(cx - 480) / 960, float(cy - 360) / 720


# The camera's own words burnt into every picture (its name, the clock, the
# framing's name): cut off before stitching, or Hugin matches them across
# pictures as though they were the garden. Shares of the picture's height.
# Of the picture as the camera sends it: its name and clock along the top,
# the framing's name at the bottom.
OVERLAY_TOP, OVERLAY_BOTTOM = 0.10, 0.06


def snap(cam, path, flip):
    """A full-size picture without the words it burns in, turned the right
    way up when the camera stands upside down on its base (the E1 is made to
    hang from it), which is how its tilt reaches high (about 60° up on
    21 December 2026, 40° down)."""
    from PIL import Image
    cam.snap(path)
    with Image.open(path) as im:
        w, h = im.size
        im = im.crop((0, round(h * OVERLAY_TOP), w, round(h * (1 - OVERLAY_BOTTOM))))
    (im.rotate(180) if flip else im).save(path, "JPEG", quality=95)
    return path


def probe(args):
    """A second's pan and a second's tilt, measured on the pictures, then back."""
    import reolink
    folder = SWEEPS / f"probe-{time.strftime('%Y%m%d-%H%M%S')}"
    folder.mkdir(parents=True, exist_ok=True)
    got = {}
    with reolink.Steering("skysweep.py probe"), reolink.Camera() as cam:
        cam.move("ZoomDec", 6.0)
        time.sleep(3)
        for way, back, axis in (("Right", "Left", 0), ("Up", "Down", 1)):
            before = snap(cam, folder / f"{way}-0.jpg", args.flip)
            cam.move(way, args.secs, args.speed)
            time.sleep(3)
            after = snap(cam, folder / f"{way}-1.jpg", args.flip)
            moved = abs((shift(before, after) or (0.0, 0.0))[axis])
            field = HFOV if axis == 0 else HFOV * 0.75
            got[way] = round(moved * field / args.secs, 2)
            say(f"{way}: the view moved {moved:.2f} of the picture in {args.secs:g} s: about "
                f"{got[way]:g}°/s at speed {args.speed}")
            cam.move(back, args.secs, args.speed)
    records.write(PROBE, {"t": time.time(), "speed": args.speed, "deg_per_s": got, "folder": str(folder)})
    return got


def pictures_of(folder):
    return sorted(folder.glob("*r*c*.jpg"))


def sweep(args, folder):
    """Bottom left of the travel, then row by row up it, snaking, a picture at
    each step, until a step up changes nothing."""
    import reolink
    speed = records.read(PROBE) or {}
    rate = speed.get("deg_per_s", {})
    pan_s = args.pan_step or (HFOV * (1 - OVERLAP) / rate["Right"] if rate.get("Right") else 2.0)
    tilt_s = args.tilt_step or (HFOV * 0.75 * (1 - OVERLAP) / rate["Up"] if rate.get("Up") else 1.5)
    say(f"steps: {pan_s:.2f} s of pan, {tilt_s:.2f} s of tilt, at speed {args.speed}")
    with reolink.Steering("skysweep.py run"):
        cam, tilted, tries = reached(), None, {}
        # What the folder already has is kept: a run started again goes on from the picture after it.
        have = lambda row: order([p.name for p in folder.glob(f"{args.prefix}r{row}c*.jpg")])      # noqa: E731
        row = max((r for r in range(args.max_rows) if have(r)), default=0)
        lights = panned = None
        try:
            while row < args.max_rows:
                right = row % 2 == 0
                col = place_in_row(have(row)[-1])[1] + 1 if have(row) else 0
                path = folder / f"{args.prefix}r{row}c{col:02d}.jpg"
                try:
                    if lights is None:
                        lights = cam.lights()
                        if lights["spotlight"] or lights["ir"] != "Off":
                            cam.set_lights(spotlight=False, ir="Off")
                    if tilted is None:                # the start, or the link dropped in a tilt
                        cam.move("ZoomDec", 6.0)
                        cam.move("Down", 20.0, 64)
                        for _ in range(row):
                            cam.move("Up", tilt_s, args.speed)
                        tilted, panned = row, None
                    if tilted != row:
                        tilted = None                 # until it is known to have been done
                        cam.move("Up", tilt_s, args.speed)
                        tilted = row
                    if panned != col:                 # from the end of the pan's travel, the one place known for certain
                        # A picture that keeps failing is taken from a little short of its place, in case the camera's
                        # aerial is hidden just there.
                        back = 0.15 * tries.get(path.name, 0)
                        cam.move("Left" if right else "Right", 20.0, 64)
                        if col:
                            cam.move("Right" if right else "Left", pan_s * (col - back), args.speed)
                        panned = col
                    time.sleep(args.settle)           # it refocuses after each move
                    fresh = path.with_suffix(".part")
                    for again in (2, 1, 0):           # it stands still: a picture lost on the way is asked for again
                        try:
                            snap(cam, fresh, args.flip)
                            break
                        except OSError as problem:
                            if not again:
                                raise
                            say(f"{path.name} did not arrive ({problem}): asked again")
                    fresh.replace(path)
                    before = folder / (have(row)[-2] if col else have(row - 1)[-1]) if col or row else None
                    if before and same_view(before, path):
                        path.unlink()
                        if not col:                   # a row snakes back from where the last ended: the tilt went nowhere
                            say(f"tilt's end reached after {row} rows")
                            return
                        row, panned = row + 1, 0      # the end of the pan's travel, where the next row starts
                        continue
                    say(f"row {row + 1}, picture {col + 1}: {path.name}")
                    if col + 1 >= args.max_cols:
                        row, panned = row + 1, None
                        continue
                    panned = None
                    cam.move("Right" if right else "Left", pan_s, args.speed)
                    panned = col + 1
                except OSError as problem:
                    tries[path.name] = tries.get(path.name, 0) + 1
                    say(f"the camera's link dropped ({problem}): on with {path.name} once it answers")
                    cam, panned = reached(), None
            say(f"stopped at {args.max_rows} rows (--max-rows)")
        finally:
            for left in folder.glob("*.part"):
                left.unlink()
            cam.logout()


def same_view(a, b):
    """Whether the camera has not turned between two pictures. The things in the view say so: moving cloud alone
    changes the greys by more than SAME (27 December 2026: 3.3 to 3.9 at the end of the travel, six pictures over)."""
    if np.abs(grey(a) - grey(b)).mean() < SAME:
        return True
    moved = shift(a, b)
    return moved is not None and max(map(abs, moved)) < 0.03


def place_in_row(name):
    """(row, column) of a sweep's picture, from its name."""
    row, col = name.split("-")[-1].removesuffix(".jpg")[1:].split("c")
    return int(row), int(col)


def reached(minutes=45):
    """The camera, logged in and standing still, waited for while its Wi-Fi is away: a lost Stop leaves it turning."""
    import reolink
    until, told = time.time() + 60 * minutes, 0
    while True:
        try:
            cam = reolink.Camera()
            cam._call("PtzCtrl", {"channel": 0, "op": "Stop"})
            return cam
        except (OSError, SystemExit) as problem:
            if time.time() > until:
                raise
            if time.time() - told > 60:
                say(f"no answer from the camera yet ({problem})")
                told = time.time()
            time.sleep(2)


def put_back():
    """The camera on its "telescope" framing again. The calibration stays
    stale: a preset is not proof of the framing (the stand may have moved),
    so ./ty skycam look gives a plain picture until it is calibrated again."""
    import reolink
    try:
        with reolink.Camera() as cam:
            views = {p["name"]: p["id"] for p in cam.presets()}
            cam.preset_goto(views["telescope"])
        say("security camera: back on its telescope framing; check it with ./ty skycam look")
    except (Exception, SystemExit) as problem:     # noqa: BLE001 - said, never hidden
        say(f"security camera: NOT put back ({problem}): ./ty gearcam preset goto 4")


def run(args):
    import skycam
    # --add FOLDER: a second sweep (the camera leant back to see higher) into
    # an earlier one's folder; Hugin stitches both together by their overlap.
    folder = Path(args.add or args.resume or SWEEPS / time.strftime("%Y%m%d-%H%M%S"))
    args.prefix = time.strftime("%H%M%S-") if args.add else ""
    if args.dry_run:
        say(f"would sweep into {folder}, stitch with Hugin, and set the skyline aside"
            + ("" if args.in_place else "; the sky watch's calibration marked stale"))
        return {"dry_run": True, "folder": str(folder)}
    folder.mkdir(parents=True, exist_ok=True)
    if not args.in_place:
        skycam.MOVED.parent.mkdir(parents=True, exist_ok=True)
        skycam.MOVED.write_text(f"taken off its stand for a skyline sweep, {time.strftime('%Y-%m-%d %H:%M')}\n")
    try:
        sweep(args, folder)
    finally:
        # Back to where the night uses it, whether the sweep ended, failed or
        # was stopped (21 December 2026: left looking at the ground all evening).
        put_back()
    say(f"{len(pictures_of(folder))} pictures in {folder}")
    stitch(folder)
    return skyline(folder, args.turn)


# --- Hugin -----------------------------------------------------------------------

def hugin(*cmd, cwd):
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if done.returncode:
        raise interface.Refusal("TOOL_FAILED", f"{cmd[0]} failed: {(done.stderr or done.stdout).strip()[-600:]}")
    return done.stdout


TOP_TILT = 37.0        # the picture's centre at the top of the tilt, camera on its base (measured 21 Dec 2026)


def order(names):
    """A sweep's pictures in the order they were taken (row by row, snaking)."""
    return sorted(names, key=place_in_row)


def chain(folder, names, start):
    """Rough directions (yaw, pitch) for pictures taken one after another,
    from how far the view moved between each and the last (shift()), starting
    from `start`. Hugin only refines them, so its result does not depend on
    finding every picture's place from nothing (21 December 2026: its own
    alignment put the same 21 pictures right one time and on their side the
    next). A step across bare sky, where nothing matches, is taken as the
    usual step of that row's direction."""
    def row(n):
        return int(n.split("-")[-1][1:].split("c")[0])
    steps = [(a, b, shift(folder / a, folder / b)) for a, b in zip(names, names[1:])]
    along = [abs(d[0]) for a, b, d in steps if d and row(a) == row(b) and abs(d[0]) > 0.05]
    down = [d[1] for a, b, d in steps if d and row(a) != row(b)]
    usual_x = float(np.median(along)) if along else 1 - OVERLAP
    usual_y = float(np.median(down)) if down else -(1 - OVERLAP)
    signs = {}
    for a, b, d in steps:
        if d and row(a) == row(b) and abs(d[0]) > 0.05:
            signs.setdefault(row(a), []).append(np.sign(d[0]))
    out = {names[0]: start}
    yaw, pitch = start
    for a, b, d in steps:
        if d is None:
            if row(a) == row(b):
                sign = np.sign(np.sum(signs.get(row(a), []))) or (1 if row(a) % 2 == 0 else -1)
                d = (sign * usual_x, 0.0)
            else:
                d = (0.0, usual_y)
        # Along a row the camera only pans, and between rows only tilts:
        # the other share of a step is the lens's perspective, not a turn.
        if row(a) == row(b):
            yaw -= d[0] * hfov_of(folder / a)
        else:
            pitch += d[1] * hfov_of(folder / a) * 0.75
        out[b] = (yaw, pitch)
    return out


def hfov_of(path):
    """The field across one picture (the overlays cut off do not change it)."""
    return HFOV


def place(folder, pto, names, guesses):
    """Write rough directions into a project, by each picture's number in it."""
    lines = [line for line in (folder / pto).read_text().splitlines() if line.startswith("i ")]
    index = {Path(line.split(' n"')[-1].rstrip('"')).name: i for i, line in enumerate(lines)}
    sets = ",".join(f"y{index[n]}={((y + 180) % 360) - 180:.2f},p{index[n]}={max(-89, min(89, p)):.2f},r{index[n]}=0"
                    for n, (y, p) in guesses.items() if n in index)
    hugin("pto_var", "--set", sets, "-o", pto, pto, cwd=folder)


def placed_on(reference, picture):
    """Where a picture sits on a cylindrical reference panorama (360° across,
    horizon across its middle): (yaw, pitch, roll) of its centre, by SIFT
    and a RANSAC homography, or None if it shares too little with it."""
    import cv2
    from PIL import Image
    ref = np.asarray(Image.open(reference).convert("L"))
    h, w = ref.shape
    radius = w / (2 * math.pi)
    with Image.open(picture) as im:
        pic = np.asarray(im.convert("L").resize((960, round(960 * im.height / im.width))))
    sift = cv2.SIFT_create(4000)
    kr, dr = sift.detectAndCompute(ref, None)
    kp, dp = sift.detectAndCompute(pic, None)
    if dp is None or len(kp) < 12:
        return None
    good = [m for m, n in cv2.BFMatcher().knnMatch(dp, dr, k=2) if m.distance < 0.7 * n.distance]
    if len(good) < 15:
        return None
    hom, mask = cv2.findHomography(np.float32([kp[m.queryIdx].pt for m in good]),
                                   np.float32([kr[m.trainIdx].pt for m in good]), cv2.RANSAC, 4)
    if hom is None or mask.sum() < 15:
        return None
    cy = pic.shape[0] / 2
    (x, y), (ux, uy) = cv2.perspectiveTransform(np.float32([[[480, cy]], [[480, cy - 100]]]), hom)[:, 0]
    yaw = x / w * 360 - 180
    pitch = math.degrees(math.atan((h / 2 - y) / radius))
    roll = math.degrees(math.atan2(ux - x, y - uy))
    return yaw, pitch, roll


def render(folder):
    """The project as a cylindrical panorama, 360° across, TOP up and as far
    down, the horizon across its middle (pano.tif)."""
    width = round(360 * PER_DEG)
    radius = width / (2 * math.pi)
    height = round(2 * radius * math.tan(math.radians(TOP)))
    hugin("pano_modify", "--projection=1", "--fov=360x%.3f" % (2 * TOP), f"--canvas={width}x{height}",
          "-o", "pano.pto", "pano.pto", cwd=folder)
    hugin("nona", "-m", "TIFF_m", "-o", "part", "pano.pto", cwd=folder)
    parts = sorted(p.name for p in folder.glob("part*.tif"))
    hugin("enblend", f"-f{width}x{height}", "-o", "pano.tif", *parts, cwd=folder)
    for p in parts:
        (folder / p).unlink()


CPFIND = ["--fullscale", "--sieve2width", "10", "--sieve2height", "10", "--sieve2size", "3"]


def stitch(folder, hfov=HFOV, top=TOP_TILT):
    """A levelled cylindrical panorama of known scale (pano.tif, pano.pto).

    Hugin's own alignment from nothing (autooptimiser -a) gave three
    different answers on three runs of the same 21 pictures on 21 December
    2026, some pictures flipped over: too few points tie bare sky and
    rendered walls together. So each picture starts from where the sweep
    put it (chain()), with many more points (CPFIND), and the optimiser only
    refines: 1.4 px rms, every roll under 1.2°, rows level. The first picture
    is held, at the measured top of the tilt with no roll.

    A sweep added with the camera tilted (--add) did not turn round one
    upright axis, so its pictures start from where each lands on the first
    sweep's panorama (placed_on()), and only they are refined: the first
    sweep holds the level and the bearings."""
    for tool in ("pto_gen", "cpfind", "cpclean", "autooptimiser", "pano_modify", "nona", "enblend", "pto_merge"):
        if not shutil.which(tool):
            raise interface.Refusal("TOOL_MISSING", f"Hugin's {tool} is not installed: sudo apt install hugin-tools enblend")
    names = [p.name for p in sorted(folder.glob("*r*c*.jpg")) if not p.name.startswith("check")]
    if len(names) < 2:
        raise interface.Refusal("INVALID_REQUEST", f"{folder} has {len(names)} picture(s): nothing to stitch.")
    base = order([n for n in names if "-" not in n])
    added = order([n for n in names if "-" in n])
    say(f"stitching {len(base)} pictures with Hugin" + (f", then {len(added)} added" if added else ""))
    hugin("pto_gen", "-o", "base.pto", "-f", str(hfov), *base, cwd=folder)
    place(folder, "base.pto", base, chain(folder, base, (0.0, top)))
    hugin("cpfind", "--prealigned", *CPFIND, "-o", "base.pto", "base.pto", cwd=folder)
    hugin("cpclean", "-o", "base.pto", "base.pto", cwd=folder)
    hugin("pto_var", "--opt", "y,p,r,!y0,!p0,!r0", "-o", "base.pto", "base.pto", cwd=folder)
    hugin("autooptimiser", "-n", "-o", "base.pto", "base.pto", cwd=folder)
    hugin("pto_var", "--opt", "y,p,r,v,b,!y0,!p0,!r0", "-o", "base.pto", "base.pto", cwd=folder)
    hugin("autooptimiser", "-n", "-o", "base.pto", "base.pto", cwd=folder)
    shutil.copy(folder / "base.pto", folder / "pano.pto")
    if added:
        render(folder)
        shutil.copy(folder / "pano.tif", folder / "base.tif")    # the first sweep alone, for skyline()
        reference = folder / "check-base-panorama.jpg"
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(folder / "pano.tif") as im:
            small = im.convert("RGB")
            small.thumbnail((1800, 4000))
            small.save(reference, quality=92)
        guesses = {n: placed_on(reference, folder / n) for n in added}
        found = [n for n in added if guesses[n]]
        say(f"{len(found)} of {len(added)} added pictures placed on the first sweep; the rest from their neighbours")
        if not found:
            raise interface.Refusal("INVALID_REQUEST", "None of the added pictures matches the first sweep.")
        for i, n in enumerate(added):
            if not guesses[n]:
                guesses[n] = guesses[min(found, key=lambda m: abs(added.index(m) - i))]
        lens = next(line for line in (folder / "base.pto").read_text().splitlines() if line.startswith("i "))
        v = float(next(w[1:] for w in lens.split() if w.startswith("v") and w[1:2] != "="))
        b = float(next(w[1:] for w in lens.split() if w.startswith("b") and w[1:2] != "="))
        hugin("pto_gen", "-o", "added.pto", "-f", f"{v:.4f}", *added, cwd=folder)
        hugin("pto_merge", "-o", "pano.pto", "base.pto", "added.pto", cwd=folder)
        lines = [x for x in (folder / "pano.pto").read_text().splitlines() if x.startswith("i ")]
        index = {Path(x.split(' n"')[-1].rstrip('"')).name: i for i, x in enumerate(lines)}
        sets = ",".join(f"y{index[n]}={y:.2f},p{index[n]}={p:.2f},r{index[n]}={r:.2f},b{index[n]}={b:.5f}"
                        for n, (y, p, r) in guesses.items())
        hugin("pto_var", "--set", sets, "-o", "pano.pto", "pano.pto", cwd=folder)
        hugin("cpfind", "--prealigned", *CPFIND, "-o", "pano.pto", "pano.pto", cwd=folder)
        hugin("cpclean", "-o", "pano.pto", "pano.pto", cwd=folder)
        opt = ",".join(f"y{index[n]},p{index[n]},r{index[n]}" for n in added)
        hugin("pto_var", "--opt", opt, "-o", "pano.pto", "pano.pto", cwd=folder)
        hugin("autooptimiser", "-n", "-o", "pano.pto", "pano.pto", cwd=folder)
    render(folder)
    return quality(folder)


def quality(folder):
    """What the optimiser says of its fit: control points and their error."""
    text = (folder / "pano.pto").read_text()
    points = [line for line in text.splitlines() if line.startswith("c ")]
    images = [line for line in text.splitlines() if line.startswith("i ")]
    got = {"pictures": len(images), "control_points": len(points)}
    linked = set()
    for line in points:
        for word in line.split():
            if word[0] in "nN" and word[1:].isdigit():
                linked.add(int(word[1:]))
    got["pictures_linked"] = len(linked)
    say(f"Hugin: {len(points)} control points over {len(linked)} of {len(images)} pictures")
    return got


def image_angles(pto):
    """{picture: (yaw, pitch)} from a project's i lines."""
    out = {}
    for line in pto.read_text().splitlines():
        if line.startswith("i "):
            words = {w[0]: w[1:] for w in line.split() if w[:1] in "yp" and w[1:2] not in ("=",)}
            out[Path(line.split(' n"')[-1].rstrip('"')).name] = (float(words["y"]), float(words["p"]))
    return out


def geometry(folder):
    """The panorama's scale and horizon row, from its own p line."""
    text = (folder / "pano.pto").read_text()
    p = next(line for line in text.splitlines() if line.startswith("p "))
    words = {w[0]: w[1:] for w in p.split()[1:]}
    width, height, fov = int(words["w"]), int(words["h"]), float(words["v"])
    radius = width / math.radians(fov)
    return {"width": width, "height": height, "per_px": fov / width, "radius": radius,
            "row0": height / 2}     # a cylinder's field is even about its horizon


# --- the skyline -----------------------------------------------------------------

def sky_from_top(rgba, k=3, edge=3.0):
    """Sky: the smooth part of the panorama that runs down unbroken from the
    top of the pictures, stopping at the first edge (a roof, a tree). Not
    colour or brightness: under grey cloud on 21 December 2026 those took
    the wet patio for sky and the sky for wall. Worked at a third of the
    size, where cloud is smooth and a roof's edge is still sharp."""
    from PIL import Image
    from scipy import ndimage
    h, w = rgba.shape[:2]
    small = np.asarray(Image.fromarray(rgba).resize((w // k, h // k), Image.BOX)).astype(np.float32)
    valid = small[..., 3] > 250
    soft = np.dstack([ndimage.gaussian_filter(small[..., i], 1.0) for i in range(3)])
    slope = np.sqrt(sum(ndimage.sobel(soft[..., i], a) ** 2 for i in range(3) for a in (0, 1))) / 8
    calm = (slope < edge) & valid
    first = np.where(valid.any(axis=0), valid.argmax(axis=0), valid.shape[0])
    seed = calm & (np.arange(valid.shape[0])[:, None] < first[None, :] + 4)
    pieces, count = ndimage.label(calm)
    keep = np.zeros(count + 1, bool)
    keep[np.unique(pieces[seed])] = True
    keep[0] = False
    return np.asarray(Image.fromarray(keep[pieces]).resize((w, h), Image.NEAREST))


def profile(folder, name="pano.tif"):
    """The skyline at each column of the panorama: [(bearing from its centre,
    height, how)], how "seen", "least" (blocked to the top of what was seen)
    or "unseen" (no picture there)."""
    import panorama
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    g = geometry(folder)
    with Image.open(folder / name) as im:
        rgba = np.asarray(im.convert("RGBA"))
    # Nothing below BOTTOM matters, and the line is found faster without it.
    rgba = rgba[:int(g["row0"] + g["radius"] * math.tan(math.radians(-BOTTOM)))]
    covered = rgba[..., 3] > 0
    sky = sky_from_top(rgba) & covered
    # Above the highest picture nothing is known: counted as sky for finding
    # the line, so the line is not pushed to the top of the canvas, and a
    # top that reaches it is marked "least" below.
    # Where no picture reached, above the horizon, nothing is known: counted
    # as sky for finding the line, so a gap in the pictures is not drawn as
    # a wall, and a top that reaches the gap is marked "least" below.
    sky |= ~covered & (np.arange(covered.shape[0])[:, None] < g["row0"])
    line = panorama.line_under(sky, STIFF)
    out = []
    for x in range(g["width"]):
        col = covered[:, x]
        rows = np.flatnonzero(col)
        rel = (x + 0.5) * g["per_px"] - 180
        if not rows.size:
            out.append((rel, 0.0, "unseen"))
            continue
        top, bottom = rows.min(), rows.max()
        r = int(np.clip(line[x], top, bottom))
        above = r - 2 >= 0 and not covered[r - 2, x]
        how = "least" if (r <= top + 1 or above) else ("unseen" if r >= bottom - 1 else "seen")
        out.append((rel, math.degrees(math.atan((g["row0"] - r) / g["radius"])), how))
    return out


def by_degree(points, turn):
    """Points as a skyline round the compass: the highest in each degree."""
    bins = {}
    for rel, alt, how in points:
        key = int(((rel + turn) % 360) // 1)
        if how == "unseen":
            bins.setdefault(key, None)
            continue
        old = bins.get(key)
        if old is None or alt > old["alt"]:
            bins[key] = {"az": key + 0.5, "alt": round(max(alt, 0.0), 2), **({"least": True} if how == "least" else {})}
    seen = [b for b in bins.values() if b]
    unseen = [{"az": k + 0.5, "alt": 0.0, "open": True, "unseen": True} for k in range(360)
              if k not in bins or bins[k] is None]
    return sorted(seen + unseen, key=lambda p: p["az"])


SURE_FIT = 3.0      # degrees: the median height difference under which two skylines can be one


def compass(points, reference):
    """The turn that best lays the panorama's skyline on the reference's: the
    median height difference over the bearings both can judge (seen to its
    top in the sweep, under 55° in the reference, where a survey's own
    "blocked to here" stands in for a house wall), and the best turn more
    than 15° away from it, to say how clearly it wins."""
    from tylib import skyline as skyline_lib
    ref = skyline_lib.limit(reference, np.arange(360) + 0.5)
    tops = np.full(360, np.nan)
    for p in by_degree(points, 0.0):
        if not p.get("unseen") and not p.get("least"):
            tops[int(p["az"])] = p["alt"]
    if (~np.isnan(tops)).sum() < 90:
        return None, None
    scores = np.full(360, np.inf)
    for turn in range(360):
        moved = np.roll(tops, turn)
        use = ~np.isnan(moved) & (ref < 55)
        if use.sum() >= 60:
            scores[turn] = np.median(np.abs(moved[use] - ref[use]))
    best = int(np.argmin(scores))
    away = np.abs((np.arange(360) - best + 180) % 360 - 180) > 15
    return best, {"mean_diff_deg": round(float(scores[best]), 2),
                  "next_best_deg": round(float(scores[away].min()), 2)}


def skyline(folder, turn=None, keep=None):
    folder = Path(folder)
    points = profile(folder)
    earlier = (horizon.measured() or {}).get("skyline")
    fit = None
    if turn is None:
        if not earlier:
            raise interface.Refusal("INVALID_REQUEST", "No skyline is in use to find north by: give --turn DEG "
                                    "(the bearing of the panorama's centre).")
        turn, fit = compass(points, earlier)
        if turn is None:
            raise interface.Refusal("INVALID_REQUEST", "Under 90° of skyline was seen: too little to find north by.")
        # Another spot has another skyline, and still one turn fits it best (27 December 2026: 24° wrong, at 6.2° against 7.4°).
        if fit["mean_diff_deg"] > SURE_FIT or fit["next_best_deg"] < 1.5 * fit["mean_diff_deg"]:
            raise interface.Refusal("INVALID_REQUEST", f"This skyline does not match the one in use well enough to find north by: the best "
                                    f"turn is {fit['mean_diff_deg']}° out and another {fit['next_best_deg']}°. The pictures are kept. Find "
                                    f"something in {folder / 'pano.tif'} whose bearing is known, then ./ty skysweep skyline {folder} "
                                    "--turn DEG (the bearing of the panorama's centre).")
    result = by_degree(points, turn)
    if keep:
        # An earlier sweep's skyline (set aside) stands wherever it saw the
        # top; this one fills only where that ran out (the camera tilted
        # towards the house, 21 December 2026). Their skies, hours apart,
        # meet at a seam in the panorama that is not a skyline.
        earlier_sweep = {int(p["az"]): p for p in (records.read(Path(keep)) or {}).get("skyline", [])}
        result = [earlier_sweep[int(p["az"])] if int(p["az"]) in earlier_sweep
                  and not earlier_sweep[int(p["az"])].get("least") and not earlier_sweep[int(p["az"])].get("unseen")
                  else p for p in result]
    seen = [p for p in result if not p.get("unseen")]
    warnings = []
    if len(seen) < 350:
        warnings.append(f"{360 - len(seen)}° of the compass was not seen; `use` keeps the skyline in use there.")
    least = [p["az"] for p in seen if p.get("least")]
    if least:
        warnings.append(f"Blocked to the top of the pictures at {len(least)} bearings (near {least[len(least) // 2]:g}°).")
    aside = horizon.set_aside(result, "a security-camera sweep: not checked yet", source="skysweep",
                              folder=str(folder), turn=turn, compass_fit=fit, warnings=warnings,
                              hugin=quality(folder))
    shown = page(folder, result, earlier, turn, fit, warnings)
    if earlier:
        print(compare(earlier, result))
    print(f"The map to look at: {shown} (http://laptop:8080/skyline.html)")
    for w in warnings:
        print(f"CHECK: {w}")
    print(f"Set aside in {aside.name}: not used by the planner until ./ty skysweep use {aside.name} --checked ...")
    return {"aside": str(aside), "turn": turn, "compass_fit": fit, "seen_deg": len(seen), "warnings": warnings}


WEB_PAGE = config.DATA / "web" / "skyline.html"


def page(folder, result, earlier, turn, fit, warnings):
    """The panorama with the sweep's skyline (red) and the one in use
    (yellow) drawn on, bearings and heights marked, for a person to judge
    (web/skyline.html, on the read-only page server)."""
    from PIL import Image, ImageDraw
    from tylib import skyline as skyline_lib
    Image.MAX_IMAGE_PIXELS = None
    g = geometry(folder)
    with Image.open(folder / "pano.tif") as im:
        pano = im.convert("RGBA")
    bottom = int(g["row0"] + g["radius"] * math.tan(math.radians(-BOTTOM)))
    back = Image.new("RGBA", pano.size, (40, 40, 40, 255))
    pano = Image.alpha_composite(back, pano).convert("RGB").crop((0, 0, g["width"], bottom))
    # Turn the panorama so north is at the left edge.
    shift_px = int(round(((turn - 180) % 360) / g["per_px"]))
    pano = Image.fromarray(np.roll(np.asarray(pano), shift_px, axis=1))
    draw = ImageDraw.Draw(pano)
    w = g["width"]

    def xy(az, alt):
        return az / 360 * w, g["row0"] - g["radius"] * math.tan(math.radians(alt))
    for alt in (0, 20, 30, 45, 60):
        y = xy(0, alt)[1]
        draw.line([(0, y), (w, y)], fill=(255, 255, 255) if alt == 20 else (150, 150, 150), width=1)
        draw.text((4, y - 12), f"{alt}°", fill=(255, 255, 255))
    for az in range(0, 360, 15):
        x = xy(az, 0)[0]
        draw.line([(x, 0), (x, bottom)], fill=(120, 120, 120), width=1)
        draw.text((x + 3, 4), {0: "N", 90: "E", 180: "S", 270: "W"}.get(az, str(az)), fill=(255, 255, 0))
    if earlier:
        az = np.arange(0, 360, 0.25)
        old = skyline_lib.limit(earlier, az)
        draw.line([xy(a, h) for a, h in zip(az, old)], fill=(255, 220, 0), width=2)
    run, runs = [], []
    for p in result:
        if p.get("unseen"):
            if run:
                runs.append(run)
            run = []
        else:
            run += [xy(p["az"] - 0.5, p["alt"]), xy(p["az"] + 0.5, p["alt"])]
    runs.append(run)
    for r in runs:
        if len(r) > 1:
            draw.line(r, fill=(255, 40, 40), width=3)
    # Where it was blocked to the top of the pictures: shaded up to the top
    # of the map, since `use` keeps those bearings as blocked all the way.
    shade = Image.new("RGBA", pano.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for p in result:
        if p.get("least"):
            x0, y = xy(p["az"] - 0.5, p["alt"])
            sd.rectangle([x0, 0, xy(p["az"] + 0.5, 0)[0], y], fill=(255, 40, 40, 90))
    pano = Image.alpha_composite(pano.convert("RGBA"), shade).convert("RGB")
    picture = WEB_PAGE.with_name("skyline-sweep.jpg")
    picture.parent.mkdir(parents=True, exist_ok=True)
    pano.save(picture, quality=88)
    notes = "".join(f"<li>{w_}</li>" for w_ in warnings)
    diff = compare(earlier, result) if earlier else "No skyline in use to compare with."
    fit_text = (f"North found by laying this skyline's shape on the one in use: best fit {fit['mean_diff_deg']}° "
                f"median difference, next best {fit['next_best_deg']}°.") if fit else f"North given: turn {turn}°."
    WEB_PAGE.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Skyline sweep</title>
<style>body{{background:#111;color:#ddd;font-family:sans-serif;margin:12px}}
.scroll{{overflow-x:auto}} img{{height:80vh}} pre{{font-size:13px}}</style></head><body>
<h2>Skyline from the security camera, {time.strftime('%d %b %Y %H:%M', time.localtime())}</h2>
<p><b style="color:#f33">Red</b>: this sweep; shaded red where something (the house) runs above the top
of the camera's reach, about 60° up: kept as blocked all the way up. <b style="color:#fd0">Yellow</b>: the skyline in use (measured
by the telescope, before the legs were lowered). White line: 20°, the mount's lowest. North at the left;
scroll sideways. Not in use by the planner: set aside until checked.</p>
<div class="scroll"><img src="skyline-sweep.jpg?{int(time.time())}" alt="panorama"></div>
<p>{fit_text}</p><ul>{notes}</ul><pre>{diff}</pre>
<p>Pictures: {folder}</p></body></html>""", encoding="utf-8")
    return WEB_PAGE


def compare(earlier, new):
    """Where the sweep and the skyline in use differ by more than 3°."""
    from tylib import skyline as skyline_lib
    az = np.arange(360) + 0.5
    old = skyline_lib.limit(earlier, az)
    lines = []
    for p in new:
        if p.get("unseen"):
            continue
        d = p["alt"] - old[int(p["az"])]
        if abs(d) > 3:
            lines.append(f"  {p['az']:5.1f}°: sweep {p['alt']:4.1f}°, in use {old[int(p['az'])]:4.1f}° ({d:+.1f})")
    head = f"Where the sweep differs from the skyline in use by over 3° ({len(lines)} degrees of bearing):"
    return "\n".join([head] + lines[:40] + (["  ..."] if len(lines) > 40 else []))


def use(args):
    path = Path(args.file)
    if not path.exists():
        path = horizon.RESULTS.parent / path.name
    saved = records.read(path) or {}
    if saved.get("source") != "skysweep":
        raise interface.Refusal("INVALID_REQUEST", f"{path.name} is not a set-aside sweep.")
    if not args.checked:
        raise interface.Refusal("INVALID_REQUEST", 'Say what was checked, with --checked "...".')
    current = horizon.measured() or {}
    # Blocked to the top of the pictures (the house close by, above the
    # camera's ~60° reach): kept as blocked all the way up, not open above.
    tops = [dict(p, alt=90.0, seen_to=p["alt"]) if p.get("least") else p for p in saved["skyline"]]
    skyline_now = horizon.fill_unseen(tops, current.get("skyline"))
    kept = horizon.keep(skyline_now, "skysweep", warnings=saved.get("warnings", []), checked_by_eye=args.checked,
                        was_set_aside=path.name, folder=saved.get("folder"), turn=saved.get("turn"))
    print(f"Kept from {path.name} on the word: {args.checked}. Unseen bearings keep the skyline that was in use.")
    return {"points": len(kept["skyline"])}


# --- the made-up garden ----------------------------------------------------------

def selftest(args):
    """Hugin renders views of a made-up garden of known skyline from known
    directions; they are stitched and read back as a sweep would be. Says how
    far the heights come back from the truth."""
    from PIL import Image
    work = SWEEPS / f"selftest-{time.strftime('%Y%m%d-%H%M%S')}"
    work.mkdir(parents=True)
    rng = np.random.default_rng(1)
    w, h = 3600, 1800                                       # equirectangular, 0.1° a pixel
    az = np.arange(w) / 10
    truth = 12 + 8 * np.sin(np.radians(az * 2)) + 5 * np.sin(np.radians(az * 5 + 40))
    truth[(az > 100) & (az < 100.6)] = 55                  # a pole 0.6° wide
    truth[(az > 250) & (az < 280)] += 15                   # a roof
    rows = np.arange(h)[:, None]
    alt = 90 - rows / 10
    ground = alt < truth[None, :]
    img = np.empty((h, w, 3), np.uint8)
    sky = np.clip(np.stack([120 + alt / 3, 160 + alt / 3, 235 + 0 * alt], -1), 0, 255).astype(np.uint8)
    img[:] = np.broadcast_to(sky, (h, w, 3))
    tex = rng.integers(20, 140, (h // 4, w // 4, 3)).astype(np.uint8)
    tex = np.asarray(Image.fromarray(tex).resize((w, h), Image.NEAREST))
    img[ground] = tex[ground]
    Image.fromarray(img).save(work / "world.tif")
    shots = [(yaw, pitch) for pitch in (5, 40) for yaw in range(-180, 180, 45)]
    for n, (yaw, pitch) in enumerate(shots):
        # A camera that pans then tilts: the world turned by the yaw alone,
        # then looked at through the tilt (Hugin turns an image by roll, then
        # pitch, then yaw, so both in one go would be the wrong way round).
        pto = work / "view.pto"
        pto.write_text(f"p f2 w{w} h{h} v360 n\"TIFF\"\nm i0\n"
                       f"i w{w} h{h} f4 v360 y{-yaw} p0 r0 n\"world.tif\"\n")
        hugin("nona", "-o", "turned", "view.pto", cwd=work)
        pto.write_text(f"p f0 w1280 h960 v{HFOV} n\"TIFF\"\nm i0\n"
                       f"i w{w} h{h} f4 v360 y0 p{-pitch} r0 n\"turned.tif\"\n")
        hugin("nona", "-o", f"r{n // 8}c{n % 8:02d}", "view.pto", cwd=work)
        (work / "turned.tif").unlink()
    for p in work.glob("r*c*.tif"):
        Image.open(p).convert("RGB").save(p.with_suffix(".jpg"), quality=95)
        p.unlink()
    (work / "world.tif").rename(work / "check-world.tif")
    (work / "view.pto").unlink()
    got = stitch(work, top=5.0)          # its first view looks 5° up
    points = profile(work)
    rel = np.array([p[0] for p in points])
    alts = np.array([p[1] for p in points])
    ok = np.array([p[2] == "seen" for p in points])
    # The made-up camera's first view looked at yaw -180: the panorama's centre is bearing 0 of the world
    # only if Hugin kept that anchor; find the turn the same way a sweep would, by shape.
    best, err = None, None
    for turn in np.arange(0, 360, 0.5):
        a = np.interp((rel[ok] + turn) % 360, az, truth)
        e = np.median(np.abs(alts[ok] - a))
        if err is None or e < err:
            best, err = turn, e
    a = np.interp((rel[ok] + best) % 360, az, truth)
    diff = alts[ok] - a
    pole = ok & (np.abs(((rel + best) % 360) - 100.3) < 1.0)
    result = {"folder": str(work), "hugin": got, "turn": float(best), "median_err_deg": round(float(np.median(np.abs(diff))), 2),
              "p95_err_deg": round(float(np.percentile(np.abs(diff), 95)), 2),
              "pole_found_deg": round(float(alts[pole].max()), 1) if pole.any() else None,
              "seen_share": round(float(ok.mean()), 3)}
    say(json.dumps(result))
    return result


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("--secs", type=float, default=0.4)
    p.add_argument("--speed", type=int, default=32)
    p.add_argument("--upright", dest="flip", action="store_false",
                   help="the camera hangs from its base as made; by default it stands on its base on a tripod, upside "
                        "down, so its tilt reaches up and its picture comes upside down")
    r = sub.add_parser("run")
    r.add_argument("--in-place", action="store_true", help="the camera was not moved off its stand")
    r.add_argument("--pan-step", type=float, help="seconds of pan between pictures (default from probe)")
    r.add_argument("--tilt-step", type=float, help="seconds of tilt between rows (default from probe)")
    r.add_argument("--speed", type=int, default=32)
    r.add_argument("--upright", dest="flip", action="store_false",
                   help="the camera hangs from its base as made; by default it stands on its base on a tripod, upside "
                        "down, so its tilt reaches up and its picture comes upside down")
    r.add_argument("--settle", type=float, default=3.0)
    r.add_argument("--max-rows", type=int, default=6)
    r.add_argument("--max-cols", type=int, default=16)
    r.add_argument("--turn", type=float, help="the bearing of the panorama's centre, if known")
    r.add_argument("--add", metavar="FOLDER", help="sweep into an earlier sweep's folder and stitch them together")
    r.add_argument("--resume", metavar="FOLDER", help="go on with a sweep that stopped, from the picture after its last")
    r.add_argument("--dry-run", action="store_true")
    s = sub.add_parser("stitch")
    s.add_argument("folder")
    k = sub.add_parser("skyline")
    k.add_argument("folder")
    k.add_argument("--turn", type=float)
    k.add_argument("--keep", metavar="FILE", help="an earlier sweep's set-aside skyline, kept wherever it saw the top")
    u = sub.add_parser("use")
    u.add_argument("file")
    u.add_argument("--checked")
    sub.add_parser("selftest")
    args = ap.parse_args()
    try:
        if args.cmd == "probe":
            out = probe(args)
        elif args.cmd == "run":
            out = run(args)
        elif args.cmd == "stitch":
            out = stitch(Path(args.folder))
        elif args.cmd == "skyline":
            out = skyline(args.folder, args.turn, args.keep)
        elif args.cmd == "use":
            out = use(args)
        else:
            out = selftest(args)
    except interface.Refusal as refused:
        print(f"{refused.code}: {refused}", file=sys.stderr)
        return 1
    print(json.dumps(out, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
