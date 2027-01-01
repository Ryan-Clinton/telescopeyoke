#!/usr/bin/env python3
"""Set the mount's azimuth by day, from a landmark it has seen before.
Also the mount's Dec drive measured on a fixed light or wall, with no stars
(lash, still, hold, methods, oneway): docs/mount-diagnostics.md.

    ./ty landmark remember chimney     the telescope is on the landmark now: keep it
    ./ty landmark check chimney        turn back to it and show where it sits now
    ./ty landmark check chimney --watch 20     keep looking, while you turn the bolts
    ./ty landmark list
    ./ty landmark lash                 the Dec slack measured on whatever fixed light is in view
    ./ty landmark lash --rounds 3 --pulse 60
    ./ty landmark check chimney --dry-run

With the polar axis's height set once, the only thing that changes from one
setting-up to the next is which way the mount faces. A distant fixed thing (a
chimney, a mast, a street lamp) tells you: remember it once, with the
telescope's two axis readings, on a night when the star measurement says the
axis is right. Next time, by day, "check" turns the telescope to the same
readings and shows the view with a cross where the landmark was. Turn the
mount's azimuth bolts until the landmark sits on the cross.

It compares the telescope with itself, so it needs no map and no compass.
It does need the tripod back on its marks, the landmark a few hundred metres
away or more, and the home position set the same way each time: the axis
readings count from wherever the mount was when it was switched on. A miss
left to right is what the azimuth bolts put right. A miss up or down means
the home position was set a little differently.

"check" moves the mount. It is checked against the Sun and the meridian
limit first, and the motion lock is respected.
"""
import argparse
import json
import math
import re
import sys
import time
import zipfile

import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw

import config
import interface
import records
import mount

FOLDER = config.DATA / "landmarks"
VIEW = config.DATA / "web" / "landmark.jpg"       # what the telescope sees now, marked up
SQUARE = 512        # side of the central square the two views are compared over
ON_THE_CROSS = 0.02  # degrees to one side that no turn of a bolt puts right
SURE = 12.0         # how far the best match must stand above the rest (in their spread) to be believed


def scale():
    """Degrees of sky per pixel of the half-size pictures used here."""
    cfg = config.hardware()
    return math.degrees(2 * cfg["camera"]["pixel_size_um"] / 1000 / config.focal_length(cfg))


def name_ok(name):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,39}", name or ""):
        raise interface.Refusal("INVALID_REQUEST", "Give the landmark a short name of letters and digits, "
                                "such as chimney.")
    return name.strip().replace(" ", "-").lower()


def exposed(cam, start=0.002, longest=2.0):
    """A frame neither burnt out nor black, by day or by night: (brightness
    image at half size, exposure in seconds). Raw values follow the light, so
    one or two tries usually find it."""
    from camera import WHITE, luminance
    exposure = start
    for _ in range(8):
        mosaic, _ = cam.frame(exposure)
        level = float(np.percentile(mosaic[::8, ::8], 99)) / WHITE
        if 0.2 <= level <= 0.85 or (level < 0.2 and exposure >= longest) or (level > 0.85 and exposure <= 0.0001):
            break
        exposure = min(max(exposure * 0.5 / max(level, 0.01), 0.0001), longest)
    return luminance(mosaic), exposure, mosaic


def light_centre(picture):
    """The middle of the one bright light in a dark picture (a lamp's
    doughnut out of focus), or None when there is no clear one: the
    pixels well above the background, weighted by how bright."""
    small = picture[::4, ::4].astype(float)
    back, top = np.median(small), np.percentile(small, 99.99)
    if top < back + 200:
        return None
    lit = small > back + 0.5 * (top - back)
    if lit.sum() < 20:
        return None
    if lit.mean() > 0.05:
        # Something big is as bright (9 December 2026, at dusk: a lit wall
        # beside the LED's doughnut): the one compact bright patch, if there
        # is exactly one, is the light.
        from scipy.ndimage import label
        parts, n = label(lit)
        sizes = np.bincount(parts.ravel())[1:]
        small_ones = [k + 1 for k in range(n) if 20 <= sizes[k] <= 0.005 * lit.size]
        if len(small_ones) != 1:
            return None
        lit = parts == small_ones[0]
    y, x = np.nonzero(lit)
    w = small[y, x] - back
    return 4 * float((x * w).sum() / w.sum()), 4 * float((y * w).sum() / w.sum())


def track_light(picture, near, reach):
    """The LED itself, followed (6 December 2026): the bright point within
    `reach` pixels of `near` (x, y, full size), measured at full size as the
    brightness-weighted middle of its core. Returns (x, y, peak, fwhm_px) or
    None when there is no clear single point there: a second light nearly
    as bright in the reach is ambiguous and refused, never guessed. The old
    light_centre averaged every bright pixel in the frame, so by day other
    lights and bright sky made it jump hundreds of pixels while it said it
    was sure."""
    from scipy import ndimage
    h, w = picture.shape
    # Never smaller than the light itself: 9 December 2026, 30" moves gave a
    # 36 px reach round an LED 36 px across, the box all light, and it was
    # 'lost' while sitting still.
    r = int(max(60, reach))
    x0, y0 = int(max(0, near[0] - r)), int(max(0, near[1] - r))
    cut = picture[y0:min(h, int(near[1] + r)), x0:min(w, int(near[0] + r))].astype(float)
    if cut.size < 100:
        return None
    back = np.median(cut)
    noise = 1.4826 * np.median(np.abs(cut - back)) + 1e-9
    peak = cut.max()
    if peak - back < 15 * noise:
        return None
    lit = cut > back + 0.5 * (peak - back)
    labels, n = ndimage.label(lit)
    if n == 0:
        return None
    tops = np.array(ndimage.maximum(cut, labels, range(1, n + 1)), float)
    # A lone hot pixel is not a light: it never moves, and on 7 December
    # 2026 the lash run locked onto one and measured 0.0 for every move.
    sizes = np.array(ndimage.sum(lit, labels, range(1, n + 1)))
    tops[sizes < 4] = back
    if tops.max() - back < 15 * noise:
        return None
    peak = float(tops.max())
    order = np.argsort(tops)[::-1]
    if n > 1 and tops[order[1]] - back > 0.7 * (peak - back):
        return None
    best = labels == order[0] + 1
    ys, xs = np.nonzero(best)
    fill = best.sum() / ((np.ptp(ys) + 1) * (np.ptp(xs) + 1))
    # A lit patch of sky or wall, not a point; a saturated LED (about 900
    # pixels at 2 s) is a round blob, which fills its box.
    # A short exposure leaves the LED a ring, not a filled disc (7 December
    # 2026, 0.2 s: 405 px, fill 0.499, refused): rings down to 0.35 pass.
    if best.sum() > 400 and (best.sum() > 5000 or fill < 0.35):
        return None
    cy, cx = ndimage.center_of_mass(cut - back, best)
    k = max(8, int(1.5 * np.sqrt(best.sum() / np.pi)))
    yy, xx = np.mgrid[0:cut.shape[0], 0:cut.shape[1]]
    box = (abs(xx - cx) <= k) & (abs(yy - cy) <= k)
    wgt = np.where(box, np.clip(cut - back - 3 * noise, 0, None), 0)
    if wgt.sum() <= 0:
        return None
    mx, my = (xx * wgt).sum() / wgt.sum(), (yy * wgt).sum() / wgt.sum()
    var = ((xx - mx) ** 2 * wgt + (yy - my) ** 2 * wgt).sum() / wgt.sum() / 2
    return x0 + float(mx), y0 + float(my), float(peak), float(2.355 * np.sqrt(var))


def still(cam, frames=50, say=print):
    """How steady the scene's measured place is with nothing moving: the
    floor under every lash or reversal figure. Tracking must already be off
    (the caller's job). Returns the RMS in arcseconds and the LED's size."""
    from camera import luminance, WHITE
    first, exposure, _ = exposed(cam)
    per_px = scale() * 3600
    xs, ys, peaks, sizes = [], [], [], []
    others = {"patches": [], "tracked": []}       # the same frames by the other two ways (7 December 2026)
    for i in range(frames):
        mosaic, _ = cam.frame(exposure)
        now = luminance(mosaic)
        p = shift_patches(first, now, 15)
        if p[2] > 0:
            others["patches"].append(p[:2])
        t = shift_tracked(first, now)
        if t is not None:
            others["tracked"].append(t[:2])
        dx, dy, sure = shift_near(first, now, 15)
        if sure < SURE:
            say(f"  {i + 1}/{frames}: not matched (sure {sure:.0f})")
            continue
        xs.append(dx); ys.append(dy); peaks.append(float(np.percentile(now, 99.9))); sizes.append(sure)
        say(f"  {i + 1}/{frames}: {dx:+.2f},{dy:+.2f} px (sure {sure:.0f})")
    if len(xs) < frames // 2:
        raise interface.Refusal("NO_STARS", f"The light was found in only {len(xs)} of {frames} frames.")
    xs, ys = np.array(xs), np.array(ys)
    rms = float(np.sqrt(np.var(xs) + np.var(ys))) * per_px
    result = {"frames": frames, "found": len(xs), "exposure_s": exposure, "arcsec_per_px": round(per_px, 3),
              "rms_arcsec": round(rms, 2), "rms_x_arcsec": round(float(np.std(xs)) * per_px, 2),
              "rms_y_arcsec": round(float(np.std(ys)) * per_px, 2),
              "sure_median": round(float(np.median(sizes)), 1), "peak": round(float(np.median(peaks)), 1),
              "peak_of_white": round(float(np.median(peaks)) / WHITE, 3), "when": time.time()}
    for way, got in others.items():         # each way's own steadiness on the same frames
        if len(got) >= frames // 2:
            g = np.array(got)
            result[f"{way}_rms_arcsec"] = round(float(np.sqrt(g[:, 0].var() + g[:, 1].var())) * per_px, 3)
            result[f"{way}_found"] = len(got)
    say(f"  the five patches: RMS {result.get('patches_rms_arcsec')}\"; OpenCV tracking: RMS "
        f"{result.get('tracked_rms_arcsec')}\"")
    say(f"Still: {len(xs)}/{frames} found, RMS {rms:.2f}\" (x {result['rms_x_arcsec']}, y {result['rms_y_arcsec']}), "
        f"sure {result['sure_median']}, 99.9% level {result['peak_of_white']:.0%} of white, exposure {exposure:g} s.")
    LASH.mkdir(parents=True, exist_ok=True)
    records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-still.json", result, indent=None)
    return result


def shift_near(before, now, reach, t=600):
    """The scene's shift between two pictures to a fraction of a pixel, by
    day (6 December 2026): (dx, dy, sure). First scene_shift's coarse match
    (quarter size, normalised correlation, which the camera's fixed pattern
    cannot win: phase matching said 0 px for every 60" move); a coarse
    answer beyond `reach` (the motor's turn and a margin) is refused, as the
    cladding repeats and a stripe away can look sure. Then a full-size
    normalised match of the middle within 6 px of it, refined by a parabola.
    `sure` 0 means refused."""
    from scipy.ndimage import gaussian_filter
    from scipy.signal import fftconvolve
    cx, cy, _, score = scene_shift(before, now)
    sure = score * 20          # as acquire: SURE (12) is a score of 0.6
    if sure < SURE or np.hypot(cx, cy) > reach + 8:
        return cx, cy, 0.0

    def band(image):
        img = gaussian_filter(image.astype(np.float64), 3.0)   # the pixels' own pattern blurred away
        return img - gaussian_filter(img, 20)
    a, b = band(before), band(now)
    H, W = a.shape
    m = 8
    y0, x0 = (H - t) // 2, (W - t) // 2
    tpl = a[y0:y0 + t, x0:x0 + t]
    tpl = (tpl - tpl.mean()) / (tpl.std() * tpl.size)
    oy, ox = int(round(cy)), int(round(cx))
    ys, xs = y0 + oy - m, x0 + ox - m
    if ys < 0 or xs < 0 or ys + t + 2 * m > H or xs + t + 2 * m > W:
        return cx, cy, 0.0
    reg = b[ys:ys + t + 2 * m, xs:xs + t + 2 * m]
    num = fftconvolve(reg, tpl[::-1, ::-1], mode="valid")
    ones = np.ones_like(tpl)
    s1 = fftconvolve(reg, ones, mode="valid")
    s2 = fftconvolve(reg * reg, ones, mode="valid")
    ncc = num / np.sqrt(np.maximum(s2 / tpl.size - (s1 / tpl.size) ** 2, 1e-12))
    y, x = np.unravel_index(np.argmax(ncc), ncc.shape)
    if y in (0, ncc.shape[0] - 1) or x in (0, ncc.shape[1] - 1):
        return cx, cy, 0.0

    def vertex(m1, m0, p1):
        d = m1 - 2 * m0 + p1
        return 0.0 if d >= 0 else 0.5 * (m1 - p1) / d
    fy = vertex(ncc[y - 1, x], ncc[y, x], ncc[y + 1, x])
    fx = vertex(ncc[y, x - 1], ncc[y, x], ncc[y, x + 1])
    # The fine match judged on its own, not only the coarse one's word: its
    # peak as a score (SURE is 0.6, as acquire), and refused when another
    # peak in its window, six pixels or more away (past the blur's own width),
    # comes within 0.02 of it.
    away = np.ones_like(ncc, bool)
    away[max(0, y - 5):y + 6, max(0, x - 5):x + 6] = False
    if away.any() and ncc[away].max() > ncc[y, x] - 0.02:
        return float(ox - m + x), float(oy - m + y), 0.0
    return float(ox - m + x + fx), float(oy - m + y + fy), min(sure, float(ncc[y, x]) * 20)


def detailed_patches(image, n=5, t=200, margin=80):
    """The `n` squares of side `t` with the most fine detail (the gradient's
    energy after the blur the measurement uses), not overlapping and at least
    `margin` from the edges: where a shift can be measured best (7 December
    2026: the fine match used the middle 600 px, which on the box was plain
    wall). Returns their top-left corners (x, y)."""
    from scipy.ndimage import gaussian_filter, uniform_filter
    img = gaussian_filter(image.astype(np.float64), 3.0)
    gy, gx = np.gradient(img - gaussian_filter(img, 20))
    energy = uniform_filter(gx * gx + gy * gy, t)
    H, W = energy.shape
    keep = np.zeros_like(energy, bool)
    keep[margin + t // 2:H - margin - t // 2, margin + t // 2:W - margin - t // 2] = True
    energy = np.where(keep, energy, -1)
    corners = []
    for _ in range(n):
        y, x = np.unravel_index(np.argmax(energy), energy.shape)
        if energy[y, x] <= 0:
            break
        corners.append((int(x - t // 2), int(y - t // 2)))
        # kept well apart, so the patches spread over the scene rather than
        # crowd one stretch of pebbledash (7 December 2026)
        apart = max(t, min(H, W) // 4)
        energy[max(0, y - apart):y + apart, max(0, x - apart):x + apart] = -1
    return corners


def shift_patches(before, now, reach, n=5, t=200):
    """The scene's shift measured separately in the `n` most detailed patches
    (detailed_patches), each as shift_near's fine match, and how well they
    agree: (dx, dy, sure, spread_px, patches), dx and dy the median of the
    patches the fine match was sure of, spread their largest distance from
    it; `patches` lists each (x, y, dx, dy, sure) to show where it measured.
    sure 0 when fewer than three agree within 1 px."""
    cx, cy, _, _ = scene_shift(before, now)
    found = []
    for x, y in detailed_patches(before, n, t):
        a = before[y:y + t, x:x + t]
        dx, dy, sure = _fine(a, now, x, y, cx, cy, t)
        found.append((x, y, dx, dy, sure))
    good = [(dx, dy) for *_, dx, dy, sure in found if sure > 0]
    if len(good) < 3:
        return cx, cy, 0.0, None, found
    mx, my = np.median(good, axis=0)
    near = [(dx, dy) for dx, dy in good if np.hypot(dx - mx, dy - my) <= 1.0]
    spread = max(np.hypot(dx - mx, dy - my) for dx, dy in good)
    score = SURE * 2 if len(near) >= 3 else 0.0
    return float(mx), float(my), score, round(float(spread), 2), found


def _fine(tpl_img, now, x0, y0, cx, cy, t, m=8):
    """shift_near's fine match for one patch at (x0, y0) of the earlier picture,
    searched within m px of the coarse shift: (dx, dy, sure), sure 0 refused."""
    from scipy.ndimage import gaussian_filter
    from scipy.signal import fftconvolve

    def band(image):
        img = gaussian_filter(image.astype(np.float64), 3.0)
        return img - gaussian_filter(img, 20)
    tpl = band(tpl_img)
    tpl = (tpl - tpl.mean()) / (tpl.std() * tpl.size + 1e-12)
    oy, ox = int(round(cy)), int(round(cx))
    H, W = now.shape
    ys, xs = y0 + oy - m, x0 + ox - m
    if ys < 0 or xs < 0 or ys + t + 2 * m > H or xs + t + 2 * m > W:
        return cx, cy, 0.0
    reg = band(now[ys:ys + t + 2 * m, xs:xs + t + 2 * m])
    num = fftconvolve(reg, tpl[::-1, ::-1], mode="valid")
    ones = np.ones_like(tpl)
    s1 = fftconvolve(reg, ones, mode="valid")
    s2 = fftconvolve(reg * reg, ones, mode="valid")
    ncc = num / np.sqrt(np.maximum(s2 / tpl.size - (s1 / tpl.size) ** 2, 1e-12))
    y, x = np.unravel_index(np.argmax(ncc), ncc.shape)
    if y in (0, ncc.shape[0] - 1) or x in (0, ncc.shape[1] - 1) or ncc[y, x] < 0.6:
        return cx, cy, 0.0

    def vertex(m1, m0, p1):
        d = m1 - 2 * m0 + p1
        return 0.0 if d >= 0 else 0.5 * (m1 - p1) / d
    fy = vertex(ncc[y - 1, x], ncc[y, x], ncc[y + 1, x])
    fx = vertex(ncc[y, x - 1], ncc[y, x], ncc[y, x + 1])
    return float(ox - m + x + fx), float(oy - m + y + fy), float(ncc[y, x]) * 20


def shift_tracked(before, now, most=50):
    """The scene's shift by OpenCV's own feature tracking: up to `most` corners
    chosen by goodFeaturesToTrack, each followed by pyramidal Lucas-Kanade to
    a fraction of a pixel, those far from the median dropped (3 median
    absolute deviations, at least 0.3 px). Returns (dx, dy, kept, spread_px,
    points) or None with fewer than 8 tracked."""
    import cv2

    def eight(img):
        lo, hi = np.percentile(img, (1, 99.5))
        return np.clip((img - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
    a, b = eight(before.astype(np.float32)), eight(now.astype(np.float32))
    pts = cv2.goodFeaturesToTrack(a, most, 0.01, 40, blockSize=15)
    if pts is None or len(pts) < 8:
        return None
    got, ok, _ = cv2.calcOpticalFlowPyrLK(a, b, pts, None, winSize=(41, 41), maxLevel=4,
                                          criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 50, 0.01))
    d = (got - pts).reshape(-1, 2)[ok.ravel() == 1]
    if len(d) < 8:
        return None
    med = np.median(d, axis=0)
    dist = np.hypot(*(d - med).T)
    keep = dist <= max(0.3, 3 * np.median(dist))
    d = d[keep]
    mx, my = d.mean(axis=0)
    return (float(mx), float(my), int(keep.sum()), round(float(np.hypot(*(d - [mx, my]).T).max()), 2),
            pts.reshape(-1, 2)[ok.ravel() == 1][keep].round(1).tolist())


def light_shift(before, now):
    """How far the one bright light moved between two pictures, as
    shift_between answers (dx, dy, sure), or None without one in both."""
    a, b = light_centre(before), light_centre(now)
    if a is None or b is None:
        return None
    return b[0] - a[0], b[1] - a[1], 100.0


def shift_between(before, now):
    """How far the view has moved between two pictures: (pixels right, pixels
    down, how sure). Found by sliding one over the other; `sure` is how far
    the best fit stands above the rest, and below SURE it is not to be
    believed (a different light, or nothing in common)."""
    def middle(image):
        h, w = image.shape
        cut = image[(h - SQUARE) // 2:(h + SQUARE) // 2, (w - SQUARE) // 2:(w + SQUARE) // 2].astype(np.float64)
        cut = cut - cut.mean()
        return cut * np.outer(np.hanning(SQUARE), np.hanning(SQUARE))
    a, b = np.fft.fft2(middle(before)), np.fft.fft2(middle(now))
    cross = b * np.conj(a)
    match = np.abs(np.fft.ifft2(cross / np.maximum(np.abs(cross), 1e-12)))
    y, x = np.unravel_index(np.argmax(match), match.shape)
    sure = float((match[y, x] - match.mean()) / (match.std() + 1e-12))
    dy = y - SQUARE if y > SQUARE // 2 else y
    dx = x - SQUARE if x > SQUARE // 2 else x
    return float(dx), float(dy), sure


def scene_shift(before, now, k=4):
    """shift_between for the whole scene, as acquire needs it: (pixels right,
    pixels down, how sure). shift_between's phase match locked onto the
    camera's own fixed pattern (dust rings, the corners' fall-off), which never
    moves, and said 0 px for views 377 px apart (6 December 2026). Here the
    middle half of the kept picture is slid over the new one, blurred and at
    quarter size, and scored by normalised correlation, which the pattern
    cannot win: `sure` is the best score (1 a perfect match) in units of how
    far it stands above the rest."""
    from scipy.ndimage import gaussian_filter
    from scipy.signal import fftconvolve

    def small(image):
        out = gaussian_filter(image.astype(np.float64), 2)[::k, ::k]
        return out - gaussian_filter(out, 25)     # the fall-off to the corners taken out
    a, b = small(before), small(now)
    H, W = a.shape
    th, tw = H // 2, W // 2
    y0, x0 = (H - th) // 2, (W - tw) // 2
    t = a[y0:y0 + th, x0:x0 + tw]
    t = (t - t.mean()) / (t.std() * t.size)
    num = fftconvolve(b, t[::-1, ::-1], mode="valid")
    ones = np.ones_like(t)
    s1 = fftconvolve(b, ones, mode="valid")
    s2 = fftconvolve(b * b, ones, mode="valid")
    sd = np.sqrt(np.maximum(s2 / t.size - (s1 / t.size) ** 2, 1e-12))
    ncc = num / sd
    y, x = np.unravel_index(np.argmax(ncc), ncc.shape)
    sure = float((ncc[y, x] - ncc.mean()) / (ncc.std() + 1e-12))
    return float((x - x0) * k), float((y - y0) * k), sure, float(ncc[y, x])


def picture(lum, cross=None, note=""):
    """A view as a picture, with a cross where the landmark belongs."""
    lo, hi = np.percentile(lum[::4, ::4], (1, 99.7))
    grey = (255 * np.clip((lum - lo) / max(hi - lo, 1e-6), 0, 1) ** 0.6).astype(np.uint8)
    image = Image.fromarray(grey).convert("RGB")
    draw = ImageDraw.Draw(image)
    h, w = lum.shape
    x, y = cross if cross else (w / 2, h / 2)
    for dx, dy in ((1, 0), (0, 1)):
        draw.line([(x - 60 * dx - 0 * dy, y - 60 * dy), (x - 12 * dx, y - 12 * dy)], fill=(255, 190, 60), width=2)
        draw.line([(x + 12 * dx, y + 12 * dy), (x + 60 * dx, y + 60 * dy)], fill=(255, 190, 60), width=2)
    if note:
        draw.text((12, 10), note, fill=(255, 190, 60))
    return image


def place(name):
    return FOLDER / f"{name}.json"


def saved(name):
    path = place(name)
    if not path.exists():
        known = ", ".join(note["name"] for note in listed())
        raise interface.Refusal("INVALID_REQUEST", f"No landmark called {name} has been remembered"
                                + (f". Known: {known}." if known else " yet."))
    return json.loads(path.read_text(encoding="utf-8"))


def altaz(ra_axis, dec_axis, latitude):
    """The bearing and height a pair of axis readings aims at. For something
    on the ground this does not change with the time."""
    import polaralign
    if dec_axis <= 90:
        hour_angle, dec = ra_axis - 90, dec_axis
    else:
        hour_angle, dec = ra_axis + 90, 180 - dec_axis
    altitude, azimuth = polaralign.to_altaz(polaralign.vector(hour_angle, dec), latitude)
    return azimuth % 360, altitude


# A landmark search is pointed by bearing and height through a polar axis that
# may be degrees out (the tripod moved, not yet measured by the stars), so the
# tube can land further towards the Sun than asked: the search keeps this much
# more than mount.py's 40 degrees (6 December 2026).
SEARCH_SUN_MARGIN = 10.0


def sun_clear(bearing, height, site, margin=SEARCH_SUN_MARGIN):
    """Refuse a search place within 40 degrees plus `margin` of the Sun while it is up."""
    import sky  # noqa: F401
    from astropy import units as u
    from astropy.coordinates import AltAz, SkyCoord, get_sun
    from astropy.time import Time
    now = Time.now()
    frame = AltAz(obstime=now, location=mount.location(site))
    sun = get_sun(now).transform_to(frame)
    spot = SkyCoord(az=bearing * u.deg, alt=height * u.deg, frame=frame)
    if sun.alt.deg > -1 and spot.separation(sun).deg < 40 + margin:
        raise interface.Refusal("TARGET_NEAR_SUN", f"Bearing {bearing:.1f}°, {height:.1f}° up is within "
                                f"{40 + margin:g}° of the Sun: a landmark search keeps {margin:g}° more than a "
                                "GoTo, for an axis that may be out.")


def remember(name, scope, site, cam_class=None):
    """Keep the view the telescope has now, and the axis readings it has it at."""
    from camera import Camera
    name = name_ok(name)
    scope.tracking(False)       # hold still on it: it is not a star
    ra_axis, dec_axis = scope.axes()
    with (cam_class or Camera)() as cam:
        lum, exposure, _ = exposed(cam)
    azimuth, altitude = altaz(ra_axis, dec_axis, site["latitude"])
    polar = scope.drift_model(site).polar
    FOLDER.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    for kind in ("npy", "jpg"):                 # the earlier picture is kept, never replaced
        old = FOLDER / f"{name}.{kind}"
        if old.exists():
            old.rename(FOLDER / f"{name}-before-{stamp}.{kind}")
    np.save(FOLDER / f"{name}.npy", lum.astype(np.float32))
    picture(lum, note=f"{name}: remembered").save(FOLDER / f"{name}.jpg", quality=90)
    note = {"name": name, "ra_axis_deg": round(ra_axis, 4), "dec_axis_deg": round(dec_axis, 4),
            "bearing_deg": round(azimuth, 2), "height_deg": round(altitude, 2), "exposure_s": exposure,
            "remembered": time.time(),
            # What the star measurement last said about the axis, if it has
            # been made: a landmark is only as true as the alignment it was
            # remembered under.
            "polar_when_remembered": polar}
    # Remembering again never loses what was kept: the earlier readings go to
    # "history", and anything else kept with the landmark (its focus, a
    # reference direction set on a star-measured night) is carried over.
    # A reference is changed only on purpose, never by finding it again.
    try:
        before = saved(name)
    except (OSError, ValueError, SystemExit, interface.Refusal):
        before = None
    if before:
        mine = set(note) | {"history"}
        note.update({k: v for k, v in before.items() if k not in mine})
        earlier = {k: before[k] for k in ("ra_axis_deg", "dec_axis_deg", "bearing_deg", "height_deg",
                                          "exposure_s", "remembered", "polar_when_remembered") if k in before}
        earlier["pictures"] = f"{name}-before-{stamp}"
        note["history"] = before.get("history", []) + [earlier]
    records.write(place(name), note)
    print(f"Remembered {name}: bearing {azimuth:.1f}°, {altitude:.1f}° up "
          f"(axes: RA {ra_axis:.2f}°, Dec {dec_axis:.2f}°).")
    if not polar:
        print("The polar axis has not been measured against the stars yet, so this only records where "
              "the mount faces now. Remember it again after ./ty polaralign says the axis is right.")
    return note


def plan(name, site):
    """What turning back to a landmark would do, checked against the Sun, the
    meridian limit and the motion lock, without moving anything."""
    note = saved(name_ok(name))
    found = mount.plan_point(note["bearing_deg"], max(2.0, min(89.0, note["height_deg"])), site, behind_ok=True)
    sun_clear(note["bearing_deg"], note["height_deg"], site)
    return dict(found, landmark=note["name"], bearing_deg=note["bearing_deg"], height_deg=note["height_deg"],
                warnings=found.get("warnings", []) + ["The mount is turned to the axis readings it had "
                                                      "when the landmark was remembered, and held there."])


def look(name, scope, cam, note, before):
    """One view of the landmark as things stand, with where it has moved to."""
    lum, _, _ = exposed(cam, start=note["exposure_s"])
    dx, dy, sure = shift_between(before, lum)
    per_pixel, believed = scale(), sure >= SURE
    h, w = lum.shape
    off = math.hypot(dx, dy) * per_pixel
    words = (f"{off:.2f}° from where it was ({abs(dx) * per_pixel:.2f}° {'right' if dx > 0 else 'left'}, "
             f"{abs(dy) * per_pixel:.2f}° {'down' if dy > 0 else 'up'} in the picture)" if believed else
             "the two views could not be matched; compare them by eye")
    VIEW.parent.mkdir(parents=True, exist_ok=True)
    # The cross is where the landmark's remembered place has gone to in this
    # view; with no match it stays in the middle, where the landmark belongs.
    marked = picture(lum, note=f"{name}: {words}")
    marked.save(VIEW.with_suffix(".part.jpg"), quality=88)
    VIEW.with_suffix(".part.jpg").replace(VIEW)
    print(f"  {words}", flush=True)
    return {"right_px": round(dx, 1), "down_px": round(dy, 1), "off_deg": round(off, 3) if believed else None,
            "right_deg": round(dx * per_pixel, 3) if believed else None,
            "down_deg": round(dy * per_pixel, 3) if believed else None, "matched": believed}


def check(name, scope, site, watch=0, cam_class=None, pause=3.0):
    """Turn back to a landmark and say where it sits now. With `watch`, keep
    looking that many times, for turning the azimuth bolts by."""
    from camera import Camera
    name = name_ok(name)
    note = saved(name)
    plan(name, site)                       # refuses here, before anything moves
    before = np.load(FOLDER / f"{name}.npy")
    print(f"Turning to {name}: bearing {note['bearing_deg']:.1f}°, {note['height_deg']:.1f}° up.", flush=True)
    scope.tracking(False)
    scope.dec_creep(0)
    with scope.watching():
        # By the axis readouts, as home is found: Dec first, then RA.
        scope.seek(mount.DEC, note["dec_axis_deg"])
        scope.seek(mount.RA, note["ra_axis_deg"])
    scope.tracking(False)
    seen = []
    with (cam_class or Camera)() as cam:
        for i in range(max(1, watch)):
            seen.append(look(name, scope, cam, note, before))
            if i + 1 < max(1, watch):
                time.sleep(pause)
    last = seen[-1]
    if last["matched"]:
        print(("The landmark is on the cross: leave the azimuth bolts alone. " if abs(last["right_deg"]) < ON_THE_CROSS else
               f"Turn the azimuth bolts until the landmark is back on the cross: it is {abs(last['right_deg']):.2f}° "
               f"to the {'right' if last['right_deg'] > 0 else 'left'} of it. ")
              + (f"It is also {abs(last['down_deg']):.2f}° {'low' if last['down_deg'] > 0 else 'high'}, which the "
                 "azimuth bolts will not change: the home position was set a little differently."
                 if abs(last["down_deg"]) > 0.1 else ""))
    else:
        print("Compare the remembered picture with this one by eye, and turn the azimuth bolts until the "
              "landmark is in the same place.")
    # Kept so that ./ty polaris knows the mount faces the right way and can
    # look over a small patch only.
    records.write((FOLDER / "last check.json"), dict(last, name=name, checked=time.time()), indent=None)
    return dict(last, landmark=name, looks=len(seen), picture=str(VIEW))


ACQUIRED = config.DATA / "cache" / "landmark-acquire.jsonl"
ACQUIRE_STEP = 0.12     # degrees on each axis to measure how the scene moves (about 300 px)
ACQUIRE_LEAD = 1.0      # degrees short of each mark it is approached from: 0.3 left RA moving the
                        # scene a fifth of its due on 6 December 2026 (its slack is over 0.3 deg); 1.0 was right


def acquire(name, scope, site, cam, start=None, tolerance_deg=0.03, tries=4, say=print, lead=None, here=False):
    """Find a remembered landmark and centre it, with no one steering: from
    `start` (bearing, height offsets in degrees, to begin somewhere else),
    turn to its kept axis readings, match the view against its kept picture
    (shift_between), turn the shift level by the measured camera angle
    (CAMERA_LEVEL) and move the tube by it, until it is within
    `tolerance_deg` of the middle. Says and keeps each step: how far off the
    kept readings put it (the pointing's repeat), how far off it ended, how
    long it took."""
    note = saved(name_ok(name))
    before = np.load(FOLDER / f"{name}.npy")
    began = time.time()
    run = {"landmark": name, "began": began, "start_offset": start, "lead_deg": lead or ACQUIRE_LEAD, "steps": []}
    scope.tracking(False)
    scope.dec_creep(0)
    if start:
        b0, h0 = note["bearing_deg"] + start[0], note["height_deg"] + start[1]
        say(f"Starting away from it: bearing {b0:.1f}°, {h0:.1f}° up.")
        scope.point(b0, h0, site, clearance_test=True, behind_ok=True)
    if not here:        # here: a search has just put it in view; its kept readings are out of date
        # Where it was last centred, before the readings kept with its picture
        # (17 December 2026: those were 9 December's, 4.8° in Dec from the
        # 13 December centring, and the search looked at the wrong wall).
        ra_to, dec_to = last_axes(name, note)
        with scope.watching():              # as check(): Dec first, then RA
            scope.seek(mount.DEC, dec_to)
            scope.seek(mount.RA, ra_to)
    scope.tracking(False)
    per_px = scale()

    def see(k):
        lum, _, _ = exposed(cam, start=note["exposure_s"])
        # every look kept and shown, so a claimed match can be checked by eye
        ACQUIRED.with_suffix("").mkdir(parents=True, exist_ok=True)
        np.save(ACQUIRED.with_suffix("") / f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(began))}_{k}.npy",
                lum.astype(np.float32))
        picture(lum, note=f"{name}: acquire look {k + 1}").save(VIEW, quality=88)
        dx, dy, _, score = scene_shift(before, lum)
        sure = score * 20          # SURE (12) is a score of 0.6
        off = math.hypot(dx, dy) * per_px
        step = {"look": k, "matched": sure >= SURE, "sure": round(sure, 1), "right_px": dx, "down_px": dy,
                "off_deg": round(off, 4), "axes": [round(x, 4) for x in scope.axes()],
                "t_s": round(time.time() - began, 1)}
        run["steps"].append(step)
        say(f"  look {k + 1}: " + (f"{off * 60:.1f}' off ({dx:+.0f}, {dy:+.0f} px), {step['t_s']:.0f} s in"
                                   if step["matched"] else f"no match with the kept picture (sure {sure:.1f})"))
        return step

    def go(ra, dec):
        # Each axis reaches its mark moving the same way (up its readout), from
        # LEAD short of it, so the slack (Dec about 9') is taken up the same way
        # every time, as it was for the calibration steps.
        for axis, mark in ((mount.DEC, dec), (mount.RA, ra)):
            scope.seek(axis, mark - (lead or ACQUIRE_LEAD))
            scope.seek(axis, mark)
        scope.tracking(False)

    with scope.watching():
        ra0, dec0 = scope.axes()
        go(ra0, dec0)                       # the slack taken up before the first look
        first = see(0)
        if not first["matched"] or first["off_deg"] <= tolerance_deg:
            return finish(run, name, tolerance_deg, say)
        # How the scene moves for each axis: measured, as a guider calibrates,
        # so neither the camera's angle nor the axes' signs are assumed.
        go(ra0 + ACQUIRE_STEP, dec0)
        on_ra = see(1)
        go(ra0, dec0 + ACQUIRE_STEP)
        on_dec = see(2)
        if not (on_ra["matched"] and on_dec["matched"]):
            say("  lost the match while calibrating; stopping.")
            run["failed"] = "calibration lost the match"
            return finish(run, name, tolerance_deg, say)
        J = np.array([[on_ra["right_px"] - first["right_px"], on_dec["right_px"] - first["right_px"]],
                      [on_ra["down_px"] - first["down_px"], on_dec["down_px"] - first["down_px"]]]) / ACQUIRE_STEP
        run["px_per_axis_deg"] = J.round(1).tolist()
        # each axis should move the scene at least a third of what the scale
        # says (RA shrinks with cos Dec), and the two not the same way
        least = ACQUIRE_STEP / 3 / per_px
        if min(np.hypot(*J.T[0]), np.hypot(*J.T[1])) * ACQUIRE_STEP < least or \
                abs(np.linalg.det(J)) < 0.3 * np.prod(np.hypot(*J.T)):
            say(f"  the calibration moved the scene too little or one way only ({J.round(0).tolist()} px a degree); "
                "stopping.")
            run["failed"] = "calibration too small"
            return finish(run, name, tolerance_deg, say)
        say(f"  calibrated: RA moves the scene {J[0, 0]:+.0f}, {J[1, 0]:+.0f} px a degree; "
            f"Dec {J[0, 1]:+.0f}, {J[1, 1]:+.0f}")
        ra, dec, now = ra0, dec0 + ACQUIRE_STEP, on_dec
        for k in range(3, 3 + tries):
            d_ra, d_dec = np.linalg.solve(J, -np.array([now["right_px"], now["down_px"]]))
            if math.hypot(d_ra, d_dec) > 1.0:
                say("  the correction would be over 1 degree: not believed; stopping.")
                break
            ra, dec = ra + d_ra, dec + d_dec
            sun_clear(*altaz(ra, dec, site["latitude"]), site)
            go(ra, dec)
            before_off, now = now["off_deg"], see(k)
            if not now["matched"] or now["off_deg"] <= tolerance_deg:
                break
            if now["off_deg"] > before_off:
                say("  further off than before the move; stopping.")
                break
    return finish(run, name, tolerance_deg, say)


AXES_PX = config.DATA / "cache" / "landmark-axes-px.json"


def axes_px():
    """How a degree of each axis moves the scene in a quarter-size look, as
    kept: rows RA then Dec, each (x, y) pixels, so pixels = degrees @ P (as
    step and drive use it). None when none is kept."""
    try:
        return np.array(json.loads(AXES_PX.read_text(encoding="utf-8"))["px_per_deg"], float)
    except (OSError, ValueError, KeyError):
        return None


def keep_axes_px(P, how):
    records.write(AXES_PX, {"px_per_deg": [[round(float(v), 1) for v in row] for row in P],
                            "measured": time.strftime("%Y-%m-%d %H:%M"), "how": how})


def quarter(grey):
    q = grey[: grey.shape[0] // 4 * 4, : grey.shape[1] // 4 * 4]
    return q.reshape(q.shape[0] // 4, 4, q.shape[1] // 4, 4).mean(axis=(1, 3))


def map_file(name):
    return config.DATA / "cache" / f"landmark-map-{name}.json"


def map_entry(file, axes, led_axes, P, source):
    """One look on a landmark's map: where the landmark sits in that look,
    in quarter-size pixels from its middle (`e`), from the look's axes read
    back against the landmark's own axes found in the same session, through
    that session's mapping P. The pixels, not the degrees, are what carry to
    a later session: a sethome or the drive taken apart changes the counts
    and even an axis's sign (8 December 2026: Dec's way on the picture had
    turned over since the 7th), but not where things are in the scene."""
    d = np.array([(axes[0] - led_axes[0] + 180) % 360 - 180, axes[1] - led_axes[1]])
    e = d @ P
    return {"file": file, "e": [round(float(v), 1) for v in e], "d_ra": round(float(d[0]), 4),
            "d_dec": round(float(d[1]), 4), "axes": [round(float(a), 4) for a in axes],
            "mark": [round(float(a), 4) for a in led_axes], "source": source}


def map_add(name, entries):
    """Entries put on a landmark's map; a look already there is not added
    twice. Each later search adds to it: the more of the scene it holds, the
    further off a lost landmark can still be recognised (the owner,
    8 December 2026)."""
    path = map_file(name)
    known = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"looks": []}
    have = {e["file"] for e in known["looks"]}
    new = [e for e in entries if e["file"] not in have]
    known["looks"] += new
    records.write(path, known)
    return len(new)


def _u8(a):
    a = np.asarray(a, np.float32)
    lo, hi = np.percentile(a, (1, 99.5))
    return (np.clip((a - lo) / max(hi - lo, 1e-6), 0, 1) * 255).astype(np.uint8)


def _look_features(file, cv2, sift):
    if file not in _FEATURES:
        try:
            look = np.load(LOOKS / file)["look"]
        except (OSError, ValueError, zipfile.BadZipFile):
            # a damaged file (11 December 2026: one look with a bad CRC
            # stopped every check and every --from-logs): no features, so
            # it matches nothing and is passed over, said once
            print(f"  {file}: unreadable, passed over", file=sys.stderr)
            _FEATURES[file] = (np.zeros((0, 2), np.float32), None)
            return _FEATURES[file]
        _features(file, _u8(look), cv2, sift)
    return _FEATURES[file]


def _matched_count(fa, fb, cv2, need):
    """_matched, and how many features agreed: the strongest match is the
    one with the most."""
    (pa, da), (pb, db) = fa, fb
    if da is None or db is None or len(pa) < 8 or len(pb) < 8:
        return None
    good = [m[0] for m in cv2.BFMatcher().knnMatch(da, db, k=2)
            if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
    if len(good) < need:
        return None
    m, inliers = cv2.estimateAffinePartial2D(pb[[g.trainIdx for g in good]], pa[[g.queryIdx for g in good]],
                                            ransacReprojThreshold=3)
    if m is None or inliers is None or int(inliers.sum()) < need:
        return None
    if abs(math.hypot(m[0, 0], m[0, 1]) - 1) > 0.03 or abs(math.degrees(math.atan2(m[1, 0], m[0, 0]))) > 1.5:
        return None
    return m[:, 2].copy(), int(inliers.sum())



def map_picture(name):
    """The map's looks laid where their matches put them round the light
    (the light at the cross), for a person to see what the search knows
    (11 December 2026, the owner: "can you show me the map its learned?")."""
    import cv2
    looks = json.loads(map_file(name).read_text(encoding="utf-8"))["looks"] if map_file(name).exists() else []
    tiles = []
    for e in looks:
        f = LOOKS / e["file"]
        if f.exists():
            try:
                a = _u8(np.load(f)["look"])
            except Exception:              # a damaged look file (one, 11 December 2026): left out
                continue
            tiles.append((a, e["e"]))
    if not tiles:
        raise interface.Refusal("INVALID_REQUEST", f"{name}'s map has no looks on disk.")
    h, w = tiles[0][0].shape
    xs = [-ee[0] for _, ee in tiles]
    ys = [-ee[1] for _, ee in tiles]
    x0, y0 = min(xs) - w / 2, min(ys) - h / 2
    W, H = int(max(xs) - x0 + w / 2) + 1, int(max(ys) - y0 + h / 2) + 1
    canvas = np.zeros((H, W), np.uint8)
    for (a, ee), x, y in zip(tiles, xs, ys):
        cx, cy = int(x - x0 - w / 2), int(y - y0 - h / 2)
        canvas[cy:cy + a.shape[0], cx:cx + a.shape[1]] = a
    lx, ly = int(-x0), int(-y0)
    out = cv2.cvtColor(canvas, cv2.COLOR_GRAY2BGR)
    cv2.drawMarker(out, (lx, ly), (0, 0, 255), cv2.MARKER_CROSS, 80, 4)
    scale = min(1.0, 2400 / max(W, H))
    out = cv2.resize(out, (int(W * scale), int(H * scale)))
    path = config.DATA / "web" / "landmark-map.jpg"
    cv2.imwrite(str(path), out)
    print(f"{len(tiles)} of {len(looks)} looks drawn round {name} (red cross): {path}")
    return {"drawn": len(tiles), "picture": str(path)}

def map_locate(name, look, need=12, skip=(), entries=None):
    """Where the landmark sits in a quarter-size look, in its pixels from the
    middle, from the map's looks by shared features (SIFT, RANSAC on a
    near-pure shift: wrong matches are refused, not guessed). The strongest
    match decides; the others that agree with it within TRUST px are counted.
    Returns {"e", "via", "features", "agree", "of"} or None."""
    import cv2
    looks = entries if entries is not None else (
        json.loads(map_file(name).read_text(encoding="utf-8"))["looks"] if map_file(name).exists() else [])
    if not looks:
        return None
    sift = cv2.SIFT_create()
    k, d = sift.detectAndCompute(_u8(look), None)
    now = (np.float32([p.pt for p in k]) if k else np.zeros((0, 2), np.float32), d)
    found = []
    for entry in looks:
        if entry["file"] in skip or not (LOOKS / entry["file"]).exists():
            continue
        got = _matched_count(_look_features(entry["file"], cv2, sift), now, cv2, need)
        if got:
            shift, n = got
            # now's pixel p sits at p + shift on the entry, whose landmark is at
            # middle + e: so in now it is at middle + e - shift
            found.append((n, np.array(entry["e"]) - shift, entry["file"]))
    if not found:
        return map_place(name, look, skip=skip, entries=looks)
    found.sort(key=lambda f: -f[0])
    n, e, via = found[0]
    agree = sum(1 for f in found if np.hypot(*(f[1] - e)) < TRUST)
    return {"e": e, "via": via, "features": n, "agree": agree, "of": len(found)}


def map_place(name, look, top=5, need=3, skip=(), entries=None):
    """Where the landmark sits in a quarter-size look, by the whole scene
    rather than features, for when map_locate's SIFT finds none: every map
    look is compared with this one (scene_shift both ways round, as its
    template is only the middle half and cannot see a shift past a quarter
    of the frame), each gives where the landmark is, and the place is taken
    only when `need` of the `top` best agree within 2 x TRUST. One best
    score alone is not trusted: on 17 December 2026 the right pictures
    scored 0.70-0.77 and a wrong one 0.67. Built from that night's pipe look,
    which SIFT could not place (its 989 features mostly the camera's banding).
    Returns map_locate's dict ("features" the number agreeing) or None."""
    looks = entries if entries is not None else (
        json.loads(map_file(name).read_text(encoding="utf-8"))["looks"] if map_file(name).exists() else [])
    now = np.asarray(look, np.float32)
    ranked = []
    for entry in looks:
        if entry["file"] in skip or not (LOOKS / entry["file"]).exists():
            continue
        try:
            ref = np.load(LOOKS / entry["file"])["look"].astype(np.float32)
        except (OSError, ValueError, zipfile.BadZipFile):
            continue
        f, b = scene_shift(ref, now), scene_shift(now, ref)
        dx, dy, s = (f[0], f[1], f[3]) if f[3] >= b[3] else (-b[0], -b[1], b[3])
        ranked.append((s, np.array(entry["e"], float) + (dx, dy), entry["file"]))
    ranked.sort(key=lambda r: -r[0])
    # A blank or foreign look scores near nothing against every map look, and
    # every shift is then about zero, so neighbouring map looks "agree" on
    # their own places: only real matches vote (right ones scored 0.70-0.77).
    best = [r for r in ranked[:top] if r[0] >= PLACE_LEAST]
    for s, e, via in best:
        near = [r[1] for r in best if np.hypot(*(r[1] - e)) < 2 * TRUST]
        if len(near) >= need:
            return {"e": np.median(near, axis=0), "via": via, "features": len(near), "agree": len(near),
                    "of": len(best), "ranked": [(round(r[0], 3), r[2]) for r in best]}
    return None


PLACE_LEAST = 0.3   # scene_shift score under which a map look is no match at all
TRUST = 150    # quarter-size px (about 0.25 degree): how far the map may be from a look's counts (the Dec slack)


def map_from_logs(name, since, mark, P, say=print):
    """Scan looks from one session put on a landmark's map: each scan job's
    log since `since` (a job-folder time, after that session's sethome)
    gives where the grid was centred and, per look, the axes read back
    (not the ones asked for); its looks are the files that job kept, in
    order, checked against the offsets in their names. A look with too few
    features to match is left out. `mark` is the light's own axes in the
    same session."""
    import cv2
    sift = cv2.SIFT_create()
    entries, skipped = [], 0
    for log in sorted((config.DATA / "cache" / "jobs").glob("*/log.txt")):
        job = log.parent.name
        if job[:15] < since:
            continue
        text = log.read_text(encoding="utf-8", errors="replace")
        head = re.search(r"round RA axis ([\d.]+)°, Dec axis ([\d.]+)°", text)
        if not head:
            continue
        home = (float(head.group(1)), float(head.group(2)))
        rows = re.findall(r"^\s+\d+/\d+: RA ([+-][\d.]+)°, Dec ([+-][\d.]+)°: brightest.*axes read ([+-][\d.]+)°, "
                          r"([+-][\d.]+)°", text, re.M)
        end = time.strftime("%Y%m%d-%H%M%S", time.localtime(log.stat().st_mtime + 2))
        # A queued job's folder has the time it was queued, not when it ran
        # (11 December 2026: two queued scans claimed each other's looks).
        began = job[:15]
        proc = log.parent / "process.json"
        if proc.exists():
            started = json.loads(proc.read_text(encoding="utf-8")).get("started")
            if started:
                began = time.strftime("%Y%m%d-%H%M%S", time.localtime(started))
        files = sorted(f.name for f in LOOKS.glob("*_q.npz") if began <= f.name[:15] <= end
                       and "_find_" not in f.name)
        if len(files) != len(rows):
            say(f"  {job}: {len(rows)} looks in the log, {len(files)} kept: left out")
            continue
        for f, (a, b, ra, dec) in zip(files, rows):
            if f.split("_")[1:3] != [f"{float(a):.2f}", f"{float(b):.2f}"]:
                say(f"  {job}: {f} is not the look the log has next: job left out")
                break
            if len(_look_features(f, cv2, sift)[0]) < 30:
                skipped += 1
                continue
            entries.append(map_entry(f, (home[0] + float(ra), home[1] + float(dec)), mark, P, f"scan {job}"))
    say(f"  {len(entries)} looks with axes read back; {skipped} left out with too few features")
    return entries


def map_check(name, entries=None, say=print):
    """Each look on the map placed from the others alone, its own position
    withheld: how far the map's answer is from where it was (the historical
    replay of 8 December 2026). Says the share placed, the share placed
    within TRUST px, and the worst; a look that disagrees by more is
    listed: a wrong position in the map or a false match. The positions are
    the motor's counts, and the Dec slack (about 10') puts the tube up to
    that far from them, about 100 px: hence TRUST, not a few pixels."""
    looks = entries if entries is not None else json.loads(map_file(name).read_text(encoding="utf-8"))["looks"]
    placed, out = 0, []
    errors = []
    vias = []
    for entry in looks:
        f = LOOKS / entry["file"]
        if not f.exists():
            continue
        # its whole search withheld, not only itself
        same = {e["file"] for e in looks if e.get("source", "") == entry.get("source", "") and e.get("source")}
        try:
            look = np.load(f)["look"].astype(np.float32)
        except (OSError, ValueError, zipfile.BadZipFile):
            say(f"  {entry['file']}: unreadable, passed over")
            continue
        got = map_locate(name, look, skip=same | {entry["file"]}, entries=looks)
        if got is None:
            continue
        placed += 1
        vias.append("scene" if "ranked" in got else "sift")
        err = float(np.hypot(*(got["e"] - np.array(entry["e"]))))
        say(f"  {entry['file']}: {err:.0f} px off ({vias[-1]})")
        errors.append(err)
        if err > TRUST:
            out.append((entry["file"], round(err), got["via"], got["features"]))
    say(f"  {placed} of {len(looks)} placed from the others; {sum(e <= TRUST for e in errors)} within {TRUST} px; "
        f"median {np.median(errors) if errors else float('nan'):.1f} px, 95% {np.percentile(errors, 95) if errors else float('nan'):.0f} px, "
        f"worst {max(errors) if errors else 0:.0f} px; by SIFT {sum(1 for v in vias if v == 'sift')}, by the whole scene "
        f"{sum(1 for v in vias if v == 'scene')}")
    for f, err, via, n in out:
        say(f"    {f}: {err} px off (by {via}, {n} features)")
    return {"looks": len(looks), "placed": placed, "within_trust": sum(e <= TRUST for e in errors),
            "disagree": [o[0] for o in out]}


def light_in_look(look, burnt=0.9 * 16376, most=2000):
    """Where the light itself is in a quarter-size look, in its pixels from
    the middle (as a map entry's `e`), or None: the one compact patch burnt
    out (the LED saturates at 4 s, 11 December 2026). None when nothing is
    burnt out, when more than one patch is, or when the patch is too big to
    be the light (`most` pixels)."""
    from scipy.ndimage import label
    q = np.asarray(look, np.float32)
    parts, n = label(q >= burnt)
    if n == 0:
        return None
    sizes = np.bincount(parts.ravel())[1:]
    big = [k + 1 for k in range(n) if sizes[k] >= 3]
    if len(big) != 1 or sizes[big[0] - 1] > most:
        return None
    y, x = np.nonzero(parts == big[0])
    return np.array([x.mean() - q.shape[1] / 2, y.mean() - q.shape[0] / 2])


def map_check_by_light(name, say=print):
    """The map's positions checked against the light itself (11 December
    2026): every look with the light in it (light_in_look) gives where the
    light truly is in it, set against where the map puts it (`e`, from the
    mount's counts). Grouped by scan, since the counts' error should be one
    shift per scan (the Dec slack taken up one way for the whole scan), not
    one per look. Proposes one correction per scan, its median, when at
    least two looks agree within TRUST / 2 of it; changes nothing: the
    proposal is put to the owner first."""
    looks = json.loads(map_file(name).read_text(encoding="utf-8"))["looks"]
    scans = {}
    for e in looks:
        f = LOOKS / e["file"]
        if not f.exists():
            continue
        try:
            seen = light_in_look(np.load(f)["look"])
        except (OSError, ValueError, zipfile.BadZipFile) as err:
            say(f"  {e['file']}: unreadable ({err}): left out")
            continue
        if seen is not None:
            scans.setdefault(e.get("source", ""), []).append((e["file"], seen, np.array(e["e"], float)))
    proposals = {}
    say(f"  {sum(len(v) for v in scans.values())} looks with the light in them, in {len(scans)} scans "
        f"(of {len(looks)} looks); off = where the light is in the look less where the map puts it, quarter px")
    for source, rows in sorted(scans.items()):
        off = np.array([s - e for _, s, e in rows])
        mid = np.median(off, axis=0)
        spread = float(np.max(np.hypot(*(off - mid).T)))
        say(f"  {source}: {len(rows)} looks, median off ({mid[0]:+.0f}, {mid[1]:+.0f}), "
            f"{np.hypot(*mid):.0f} px; the looks within {spread:.0f} px of it")
        for f, s, e in rows:
            d = s - e
            say(f"    {f}: light at ({s[0]:+.0f}, {s[1]:+.0f}), map ({e[0]:+.0f}, {e[1]:+.0f}): "
                f"off ({d[0]:+.0f}, {d[1]:+.0f})")
        if len(rows) >= 4:
            # The scan's own geometry: where the light is seen against each
            # look's axes from the mark, "seen = d @ P + c" by least squares:
            # P the degrees-to-pixels mapping, c where the light is when the
            # axes read the mark. Said beside the map's own (axes_px).
            dd = np.array([[e["d_ra"], e["d_dec"]] for e in looks
                           if e["file"] in {f for f, _, _ in rows}])
            seen = np.array([s for _, s, _ in rows])
            A = np.hstack([dd, np.ones((len(dd), 1))])
            sol = np.linalg.lstsq(A, seen, rcond=None)[0]
            fit = np.hypot(*(A @ sol - seen).T)
            say(f"    fitted: P [[{sol[0, 0]:.0f}, {sol[0, 1]:.0f}], [{sol[1, 0]:.0f}, {sol[1, 1]:.0f}]] px per degree "
                f"(map's {[[round(float(v)) for v in r] for r in axes_px()] if axes_px() is not None else 'none'}), "
                f"c ({sol[2, 0]:+.0f}, {sol[2, 1]:+.0f}); fit within {fit.max():.0f} px (median {np.median(fit):.0f})")
            proposals.setdefault("_fits", {})[source] = {"P": sol[:2].round(1).tolist(), "c": sol[2].round(1).tolist(),
                                                        "worst_px": round(float(fit.max()), 1)}
        if len(rows) >= 2 and spread <= TRUST / 2:
            proposals[source] = [round(float(mid[0]), 1), round(float(mid[1]), 1)]
            say(f"    proposed: shift every look of this scan's e by ({mid[0]:+.0f}, {mid[1]:+.0f})")
        else:
            say("    no proposal: " + ("one look only" if len(rows) < 2 else
                                         f"its looks disagree by up to {spread:.0f} px"))
    return {"scans": {s: len(r) for s, r in scans.items()}, "proposed": proposals}


def scene_kind(look):
    """What kind of scene a quarter-size look holds, as numbers that survive
    the scene being out of focus (looks are taken at the light's focus, so
    nearer and further things are blurred by distance, not by fault; the
    owner, 11 December 2026): the row banding taken out first, then at a
    coarse scale (sigma 3 px) the strongest edges, the broad shading, how
    much the detail runs one way (coherence, 0-1) and which way (the
    doubled angle as cos, sin), and the brightness."""
    from scipy.ndimage import gaussian_filter, sobel
    q = np.asarray(look, np.float64)
    q = q - np.median(q, axis=1, keepdims=True) + np.median(q)
    b = gaussian_filter(q, 3)
    level = max(float(np.median(q)) - 300.0, 5.0)        # above the camera's dark level (about 300)
    gx, gy = sobel(b, 1), sobel(b, 0)
    g = np.hypot(gx, gy) / level
    jxx, jyy, jxy = (gaussian_filter(v, 8).mean() for v in (gx * gx, gy * gy, gx * gy))
    tr = jxx + jyy
    coh = float(np.hypot(jxx - jyy, 2 * jxy) / tr) if tr > 0 else 0.0
    ang = math.atan2(2 * jxy, jxx - jyy)
    return np.array([np.log10(np.percentile(g, 99) + 1e-3), np.log10(np.std(b) / level + 1e-3),
                     coh, coh * math.cos(ang), coh * math.sin(ang), np.log10(level)])


# Which way the light is from each kind of scene, in a look's own pixels
# (x right, y down), from the owner's account of the scene round the LED
# (11 December 2026): "blurry below to the left, focused to the right, sky
# above". From sky the light is below; from the blurred pipes (below and
# left of it) up and right; from the sharp pipes, sills and fascias up and
# left. (The first rule had sky down-left and blurred pipes straight right,
# which the map's own looks did not bear out: from blurred pipes the light
# is at 42-73 degrees, from sky at -109, weakly.)
SCENE_WAY = {"sky": (0.0, 1.0), "blurred pipes": (1.0, -1.0), "sharp structure": (-1.0, -1.0)}


def scene_label(f):
    """A look's kind of scene by rule, from scene_kind's numbers, none of
    them the brightness itself: "near the light" (bright broad shading),
    "sky" (no detail and no direction to it), "blurred pipes" (weak edges
    but running one way), "sharp structure", or None. The limits were set
    by eye on both nights' looks (11 December 2026), not fitted."""
    edge, shading, coh = f[0], f[1], f[2]
    if shading > -0.3:
        return "near the light"
    if coh < 0.08:
        return "sky" if shading < -1.2 else None
    return "blurred pipes" if edge < -1.25 else "sharp structure"


def map_directions(name, hold="scan", k=7, firm=0.6, sift=False, say=print):
    """Coarse navigation tried offline: from a look's kind of scene alone,
    which way the light is, two ways, each judged on looks it did not learn
    from (`hold`: "scan", each look's own scan withheld; "night", one night
    learnt and the other tested, both ways round).

    - "scene": scene_label's kind and SCENE_WAY, the owner's layout. Learns
      nothing, so is the same on any night.
    - "similar": the k looks with the most alike numbers (scene_kind
      without brightness, scaled on the learnt looks only); their
      directions averaged, said only when they agree (at least `firm`
      long) and when they are as close as the learnt looks are to each
      other (within the 90th percentile of the learnt looks' own k-th
      nearest distance); otherwise "unknown".

    A direction is right when it is within 90 degrees of the way to the
    light (any short step that way brings it nearer), so a correct way
    that would overshoot is not counted wrong; how many are within 45 is
    said too. In a night test the looks are split by whether the learnt
    night has a look within 300 px of theirs (coverage). With `sift`,
    each look is also tried by map_locate (its scan withheld), and the
    two methods are said again on the looks it could not place."""
    looks = [e for e in json.loads(map_file(name).read_text(encoding="utf-8"))["looks"] if (LOOKS / e["file"]).exists()]
    F = np.array([scene_kind(np.load(LOOKS / e["file"])["look"]) for e in looks])
    E = np.array([e["e"] for e in looks], float)           # where the light is from each look's middle
    unit = E / np.maximum(np.hypot(E[:, 0], E[:, 1]), 1.0)[:, None]
    src = np.array([e.get("source", "") for e in looks])
    night = np.array([e["file"][:8] for e in looks])
    labels = [scene_label(f) for f in F]
    X = F[:, :5]                                            # without the brightness
    placed = set()
    if sift:
        for i, e in enumerate(looks):
            got = map_locate(name, np.load(LOOKS / e["file"])["look"].astype(np.float32),
                             skip=set(f["file"] for f in looks if f.get("source") == e.get("source")), entries=looks)
            # placed only when SIFT put it where the map has it (within TRUST)
            if got is not None and np.hypot(*(got["e"] - E[i])) <= TRUST:
                placed.add(i)

    def judge(v, i):
        if v is None:
            return "unknown"
        c = float(np.dot(v / np.hypot(*v), unit[i]))
        return "right45" if c > math.cos(math.radians(45)) else "right" if c > 0 else "wrong"

    def similar(i, learn):
        mu, sd = X[learn].mean(axis=0), np.maximum(X[learn].std(axis=0), 1e-9)
        Z = (X[learn] - mu) / sd
        if len(Z) <= k:
            return None
        d = np.linalg.norm(Z - (X[i] - mu) / sd, axis=1)
        near = np.argsort(d)[:k]
        own = np.sort(np.linalg.norm(Z[:, None] - Z[None], axis=2), axis=1)[:, k]    # each learnt look's k-th
        v = unit[learn][near].mean(axis=0)
        if np.hypot(*v) < firm or d[near].mean() > np.percentile(own, 90):
            return None
        return v

    tests = [("each scan withheld", None)] if hold == "scan" else [
        (f"learnt on {a}, tested on {b}", (a, b)) for a in sorted(set(night)) for b in sorted(set(night)) if a != b]
    result = {}
    for title, pair in tests:
        rows = []
        for i in range(len(looks)):
            if pair and night[i] != pair[1]:
                continue
            learn = (src != src[i]) if pair is None else (night == pair[0])
            way = SCENE_WAY.get(labels[i])
            way = None if way is None else np.array(way) / np.hypot(*way)
            covered = pair is None or bool(np.min(np.hypot(*(E[learn] - E[i]).T)) < 300)
            like = similar(i, learn)
            like = None if like is None else like / np.hypot(*like)
            # both: said only when the two agree within 90 degrees (their mean);
            # then: the similar looks' way, else the scene's
            both = None if way is None or like is None or np.dot(way, like) <= 0 else way + like
            rows.append({"i": i, "covered": covered, "sift": i in placed, "label": labels[i],
                         "scene": judge(way, i), "similar": judge(like, i), "both": judge(both, i),
                         "then": judge(like if like is not None else way, i),
                         "said": {"scene": way, "similar": like}})
        say(f"  {title}: {len(rows)} looks")

        def count(rs, m):
            n = {v: sum(r[m] == v for r in rs) for v in ("right45", "right", "wrong", "unknown")}
            return (f"{n['right45'] + n['right']} right ({n['right45']} within 45°), {n['wrong']} wrong, "
                    f"{n['unknown']} unknown"), n
        parts = [("all", rows)]
        if pair:
            parts += [("where the learnt night has looks", [r for r in rows if r["covered"]]),
                      ("where it has none", [r for r in rows if not r["covered"]])]
        if sift:
            parts.append(("that SIFT could not place", [r for r in rows if not r["sift"]]))
        out = {}
        for what, rs in parts:
            for m in ("scene", "similar", "both", "then"):
                text, n = count(rs, m)
                say(f"    {m:8s} {what} ({len(rs)}): {text}")
                out[f"{m} {what}"] = n
        kinds = {}
        for r in rows:
            kinds.setdefault(r["label"] or "unknown", []).append(r["scene"])
        say("    by kind of scene: " + "; ".join(
            f"{k_}: {sum(v.startswith('right') for v in vs)} right, {vs.count('wrong')} wrong of {len(vs)}"
            for k_, vs in sorted(kinds.items())))
        # Where each kind truly has the light from it (the map's own way, the
        # mean of the unit vectors), to set against SCENE_WAY: said, not used.
        for k_ in sorted(set(r["label"] for r in rows if r["label"] in SCENE_WAY)):
            v = unit[[r["i"] for r in rows if r["label"] == k_]].mean(axis=0)
            say(f"    {k_}: the light is truly at {math.degrees(math.atan2(-v[1], v[0])):.0f}° "
                f"(0 right, 90 up; agreement {np.hypot(*v):.2f}); the rule says "
                f"{math.degrees(math.atan2(-SCENE_WAY[k_][1], SCENE_WAY[k_][0])):.0f}°")
        result[title] = out
        if pair is None:
            _directions_picture(looks, E, rows)
    return result


def _directions_picture(looks, E, rows):
    """Each look as a dot where it sits round the light (the light at the
    cross; as map_picture lays them), coloured by its kind of scene, with
    each method's way drawn from it: green right within 45 degrees, yellow
    right, red wrong (11 December 2026, to see where the failures lie)."""
    import cv2
    xy = -E                                                  # a look's middle from the light
    x0, y0 = xy.min(axis=0) - 200
    W, H = (xy.max(axis=0) - (x0, y0) + 200).astype(int)
    f = min(1.0, 2000 / max(W, H))
    out = np.full((int(H * f), int(W * f), 3), 30, np.uint8)
    kind = {"sky": (230, 160, 60), "blurred pipes": (180, 180, 180), "sharp structure": (255, 255, 255),
            "near the light": (0, 200, 255)}
    shade = {"right45": (0, 200, 0), "right": (0, 220, 220), "wrong": (0, 0, 255)}
    for r in rows:
        p = ((xy[r["i"]] - (x0, y0)) * f).astype(int)
        cv2.circle(out, tuple(int(v) for v in p), 7, kind.get(r["label"], (90, 90, 90)), -1)
        for m, dash in (("scene", 0), ("similar", 1)):
            v = r["said"][m]
            if v is None or r[m] == "unknown":
                continue
            q = (p + np.array(v) * (60 if dash else 90)).astype(int)
            cv2.arrowedLine(out, tuple(int(a) for a in p), tuple(int(a) for a in q), shade[r[m]], 1 + dash, tipLength=0.3)
    cv2.drawMarker(out, (int(-x0 * f), int(-y0 * f)), (0, 0, 255), cv2.MARKER_CROSS, 60, 3)
    cv2.putText(out, "dot: sky blue, blurred pipes grey, sharp white, near the light orange; "
                "thin arrow the scene rule, thick the similar looks; green within 45, yellow within 90, red wrong",
                (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    path = config.DATA / "web" / "landmark-directions.jpg"
    cv2.imwrite(str(path), out)
    print(f"  the ways drawn: {path}")


LATITUDE = [None]     # the site's, set by the command, for _go's checks


def _go(scope, ra, dec, lead):
    """Each axis to its mark from `lead` below, Dec first, as acquire's go()
    does, so the slack is taken up the same way every time. The lead-in and
    the mark are each checked against scan_ok first (the clearance test's
    hour angle, 2 degrees above the horizon)."""
    if LATITUDE[0] is not None:
        r0, d0 = scope.axes()
        for a, b in ((r0, dec - lead), (r0, dec), (ra - lead, dec), (ra, dec)):
            if not scan_ok(a, b, LATITUDE[0]):
                raise interface.Refusal("TARGET_BEYOND_HOUR_ANGLE_LIMIT",
                                        f"A move through RA axis {a:.2f}, Dec axis {b:.2f} is outside the limits.")
    with scope.watching():
        for axis, mark in ((mount.DEC, dec), (mount.RA, ra)):
            scope.seek(axis, mark - lead)
            scope.seek(axis, mark)
    scope.tracking(False)


def _reach(scope, ra, dec, rate=600.0):
    """To the axes by timed moves, as scan's looks are reached: quick, no
    lead-in; where it lands is read back, not assumed."""
    # A move over a degree goes by the mount's own seek first (9 December
    # 2026: from home the timed pulses, each capped at PULSE_LONGEST, crept
    # 40 degrees of RA at about 2.5 degrees a minute).
    for axis, want in ((mount.DEC, dec), (mount.RA, ra)):
        d = want - scope.axes()[0 if axis == mount.RA else 1]
        if abs((d + 180) % 360 - 180) > 1.0:
            with scope.watching():
                scope.seek(axis, want)
        for _ in range(20):
            d = want - scope.axes()[0 if axis == mount.RA else 1]
            d = (d + 180) % 360 - 180
            if abs(d) * 3600 < 30:
                break
            scope.pulse(axis, math.copysign(rate, d), abs(d) * 3600 / rate, most=rate)
    scope.tracking(False)
    time.sleep(0.3)


def measure_axes_px(scope, cam, step=0.05, lead=ACQUIRE_LEAD, say=print):
    """How the scene moves for each axis here and now, from two small steps,
    each approached from below: by the light if one is in view, else by the
    scene's own features. Kept (rows RA, Dec) for step, drive and the map.
    None when neither could see the steps (8 December 2026: the mapping from
    before the drive was apart sent a correction the wrong way)."""
    import cv2
    sift = cv2.SIFT_create()
    ra0, dec0 = scope.axes()
    shots = []
    for ra, dec in ((ra0, dec0), (ra0 + step, dec0), (ra0, dec0 + step)):
        _go(scope, ra, dec, lead)
        lum, _, _ = exposed(cam, start=2.0)
        shots.append(lum)
        _show(quarter(lum), f"measuring the axes: step {len(shots)} of 3")
        say(f"  measuring the axes: step {len(shots)} of 3 at RA axis {ra:.2f}°, Dec axis {dec:.2f}°")
    lights = [light_centre(s) for s in shots]
    if all(at is not None for at in lights):
        p = [np.array(at[:2], float) / 4 for at in lights]
        moves = [p[1] - p[0], p[2] - p[0]]
        how = "the light"
    else:
        f = [_features(("m", k, time.time()), _u8(quarter(s)), cv2, sift) for k, s in enumerate(shots)]
        got = [_matched_count(f[0], f[k], cv2, 12) for k in (1, 2)]
        if not all(got):
            say("  the axes' mapping could not be measured here (no light, too few shared features)")
            return None
        moves = [-g[0] for g in got]        # where now's pixels sit on the first, so the scene moved the other way
        how = "the scene's features"
    P = np.array(moves) / step
    if abs(np.linalg.det(P)) < 1e3:
        say("  the small steps hardly moved the picture: no mapping from them")
        return None
    # The scale is fixed by the optics: each axis moves the scene about the
    # same number of pixels a degree whatever is in view (450-750 here). A
    # measurement far from that is a wrong patch followed, not the mount
    # (9 December 2026: RA "10768 px a degree", the light check having
    # jumped from the LED to a lit wall; centring then chased it).
    sizes = np.hypot(P[:, 0], P[:, 1])
    if not ((sizes > 150) & (sizes < 2500)).all():
        say(f"  the measured mapping makes no sense ({sizes[0]:.0f} and {sizes[1]:.0f} px a degree, "
            "where 450-750 is right): not kept or used")
        return None
    keep_axes_px(P, f"two {step:g} degree steps, by {how}")
    say(f"  measured by {how}: RA moves the scene {P[0, 0]:+.0f}, {P[0, 1]:+.0f} px a degree, "
        f"Dec {P[1, 0]:+.0f}, {P[1, 1]:+.0f}")
    return P


def centre_light(scope, cam, P=None, within=150, tries=6, lead=None, say=print):
    """The light in view brought to the middle by itself, not by a kept
    picture: the move the mapping says from where its pixel sits, each axis
    reaching its mark from `lead` below. The mapping is measured here first
    unless given (8 December 2026: the one kept from the 7th, before the
    drive was apart, lost the LED). Returns the centred look too."""
    lead = lead or ACQUIRE_LEAD
    # As done by hand (9 December 2026: one picture, one move by the kept
    # mapping, a picture to check, two minutes, where measuring first took
    # twenty and followed a wall): the kept mapping first, measured here only
    # when a move by it does not bring the light at least halfway in.
    measured = P is not None
    if P is None:
        P = axes_px()
        if P is None:
            P, measured = measure_axes_px(scope, cam, lead=lead, say=say), True
        if P is None:
            raise interface.Refusal("NO_STARS", "No light in view to centre on: nothing more moved.")
    # The slack taken up where it stands, each axis from below as every
    # centring move comes, before the first picture (13 December 2026: the
    # first move after a search missed by about 0.4° RA and 0.14° Dec every
    # cycle, and each later move by the same mapping landed).
    if hasattr(scope, "seek"):
        _go(scope, *scope.axes(), lead)
    before, again = None, False
    for k in range(tries):
        lum, _, _ = exposed(cam, start=2.0)
        _show(quarter(lum), f"centring: look {k + 1}")
        h, w = lum.shape
        at = light_centre(lum)
        if at is None:
            raise interface.Refusal("NO_STARS", "The light went from view while centring.")
        off = np.array([at[0] - w / 2, at[1] - h / 2])
        say(f"  look {k + 1}: the light at ({at[0]:.0f}, {at[1]:.0f}) px, {np.hypot(*off):.0f} px from the middle")
        if np.hypot(*off) <= within:
            say(f"centred: {np.hypot(*off):.0f} px from the middle")
            return {"centred": True, "off_px": [round(float(x)) for x in off], "axes": list(scope.axes()),
                    "look": quarter(lum), "light_e": off / 4}
        if before is not None and np.hypot(*off) > 0.5 * before and not measured and not again:
            # Once more by the same mapping first (13 December 2026: each cycle
            # the first move after the search left the light about 800 px out,
            # the mapping measured afresh came out the same as the kept one,
            # and the very next move centred it; measuring cost 90 s a time).
            say("  the first move did not bring it halfway in: once more by the same mapping")
            again = True
            before = None
        elif before is not None and np.hypot(*off) > 0.5 * before and not measured:
            say("  the kept mapping did not bring it halfway in: measuring the mapping here")
            fresh = measure_axes_px(scope, cam, lead=lead, say=say)
            measured = True
            if fresh is None:
                raise interface.Refusal("NO_STARS", "No light in view to centre on: nothing more moved.")
            P = fresh
            continue
        before = np.hypot(*off)
        d = np.linalg.solve(P.T, -off / 4)          # degrees @ P = the scene's move wanted
        if np.hypot(*d) > 1.0:
            raise interface.Refusal("NO_STARS", f"A centring move of {d[0]:+.2f}, {d[1]:+.2f} degrees: "
                                    "the mapping is not to be trusted.")
        ra, dec = scope.axes()
        _go(scope, ra + d[0], dec + d[1], lead)
    raise interface.Refusal("NO_STARS", f"The light did not come within {within} px of the middle in {tries} moves.")


def search_spots(step_ra, step_dec, reach_ra, reach_dec):
    """Places round the start, a step apart, out to reach each way, the
    nearest first."""
    nx, ny = int(reach_ra / step_ra), int(reach_dec / step_dec)
    out = [(i * step_ra, j * step_dec) for i in range(-nx, nx + 1) for j in range(-ny, ny + 1)]
    return sorted(out, key=lambda s: (s[0] / step_ra) ** 2 + (s[1] / step_dec) ** 2)


# Where a lost light's search starts, by the horizon from its kept readings:
# at them. It was 3 degrees down and left (9 December 2026, readings off a
# hand-set home); the owner's order since 10 December is the kept place first,
# then --start toward whatever known thing is seen. On 12 December the old
# start looked 7 times at nothing; from the readings the LED was in look 4.
START = (0.0, 0.0)
SHARP_ENOUGH = 30.0      # sharpness() of the quarter-size look: blurred 1-10, the wall in focus 58-820 (full size the noise swamps it: 14-18 either way)
SCENE_CONTRAST = 0.4     # (99th - 1st percentile) / median: blank sky 0.18-0.26; anything in view above (a blurred windowsill 0.65-0.85, a roofline 1.9-3.8)


GOOD_FOCUS = "landmark-focus.json"     # under cache/: where each scene was seen sharp, and at which axes


def keep_good_focus(score, axes):
    """The focuser's place, kept as known good for the scene at `axes`. The
    scene's things lie at different distances (9 December 2026: the wall
    sharp at -9597 in one place, -15197 and -19197 in others, the alarm box
    elsewhere), so each place keeps its own; kept across sessions."""
    import focuser
    path = config.DATA / "cache" / GOOD_FOCUS
    old = records.read(path, empty=None) or {}
    places = [p for p in old.get("places", [])
              if np.hypot((p["axes"][0] - axes[0] + 180) % 360 - 180, p["axes"][1] - axes[1]) > 0.3]
    places.append({"position": focuser.position()["position"], "sharpness": round(float(score), 1),
                   "axes": [round(float(axes[0]), 3), round(float(axes[1]), 3)], "when": time.time()})
    records.write(path, {"places": places[-50:]}, indent=None)


def good_focus_for(axes):
    """The kept focus of the nearest place seen sharp (within 3°), else the
    latest; None when none is kept."""
    path = config.DATA / "cache" / GOOD_FOCUS
    places = (records.read(path, empty=None) or {}).get("places", [])
    if not places:
        return None
    near = sorted(places, key=lambda p: np.hypot((p["axes"][0] - axes[0] + 180) % 360 - 180,
                                                 p["axes"][1] - axes[1]))
    d = np.hypot((near[0]["axes"][0] - axes[0] + 180) % 360 - 180, near[0]["axes"][1] - axes[1])
    return (near[0] if d <= 3.0 else max(places, key=lambda p: p["when"]))["position"]


def focus_to_good(cam, enough, axes, say=print, step=500):
    """To the focus kept for the nearest place seen sharp, arriving upward as
    sharpen does, and True if the picture is sharp there. Cheaper than a
    sweep, and a sweep from a focuser left far out can miss focus altogether
    (9 December 2026)."""
    import focuser
    good = good_focus_for(axes)
    if good is None:
        return False
    here = focuser.position()["position"]
    if here == good:
        return False
    motor = focuser.Focuser.open(full=False)
    try:
        motor.move(good - step - here)
        motor.move(step)
    finally:
        motor.close()
    lum, _, _ = exposed(cam, start=0.1)
    now = sharpness(quarter(lum), whole=True)
    say(f"  focuser back to the last sharp place, {good:+d}: sharpness {now:.0f}")
    return now >= enough


def scene_contrast(lum):
    a, m, b = np.percentile(np.asarray(lum, np.float32)[::4, ::4], (1, 50, 99))
    return float((b - a) / max(m, 1.0))


def find_light(name, scope, cam, latitude, reach=(8.0, 3.0), spacing=1.5, most=80, lead=None, start=None,
               focus=True, say=print):
    """A lost light found and centred without anyone reading search sheets.
    Looks go out from its readings, `spacing` frames apart (gaps on purpose:
    the map, not the look, has to cover the scene), the nearest first, out
    to `reach` axis degrees (8 December 2026: the LED was 7.2 degrees RA from
    its readings after the drive was apart). At each look: the light in view
    is centred and then checked against the map; otherwise the look is
    matched against the map and, if it matches, the tube goes where the map
    says the light is and looks again, until the light is in view or the map
    stops agreeing with itself, then the search goes on. Every look is kept
    with its axes. Only a light the map confirms is "verified"; the caller
    keeps readings and adds to the map only then."""
    lead = lead or ACQUIRE_LEAD
    LATITUDE[0] = latitude
    note = saved(name)
    P = axes_px()                     # only until measured here: never trusted for a move (below)
    fresh = False
    hints = []                        # where the map has put the light, for a closer search at the end
    step_ra, step_dec = scan_steps(note["dec_axis_deg"], overlap=spacing)
    spots = search_spots(step_ra, step_dec, *reach)
    base = (note["ra_axis_deg"], note["dec_axis_deg"])
    start = START if start is None else start
    if start and any(start):
        # --start D_BEARING D_HEIGHT: the search centred this far from the
        # readings by the horizon, toward where the scene is (9 December 2026:
        # the readings showed only sky; the owner: "sky is up and to the right,
        # things we can see are down left").
        base = tuple(toward_place(note, base, *start, latitude))
        say(f"  starting {start[0]:+g}° in bearing, {start[1]:+g}° in height from its readings: "
            f"RA axis {base[0]:.2f}°, Dec axis {base[1]:.2f}°")
    kept, refused, hops, looked = [], [], 0, 0
    focused, focus_tries = False, 0
    last_exposure = 2.0
    say(f"Finding {name}: up to {min(most, len(spots))} looks {step_ra:g}° x {step_dec:g}° apart, out to "
        f"{reach[0]:g}° RA and {reach[1]:g}° Dec from its readings; the map has "
        f"{len(json.loads(map_file(name).read_text(encoding='utf-8'))['looks']) if map_file(name).exists() else 0} looks")
    queue = list(spots)
    target = None                     # where the map last said the light is
    while looked < most and (queue or target or hints):
        if not queue and target is None:
            # The sparse looks are done and the map pointed somewhere: overlapping
            # looks round its last answer, once (not a gapless grid everywhere).
            h = hints.pop()
            hints.clear()
            c_ra, c_dec = scan_steps(h[1])
            queue = [(h[0] - base[0] + i * c_ra, h[1] - base[1] + j * c_dec)
                     for i in (0, -1, 1) for j in (0, -1, 1)]
            say(f"  the wide looks are done: 9 overlapping looks round where the map last put {name}")
            continue
        by_hop = target is not None
        if target is not None:
            ra, dec = target
            target = None
            hops += 1
        else:
            d_ra, d_dec = queue.pop(0)
            ra, dec = base[0] + d_ra, base[1] + d_dec
        if not scan_ok(ra, dec, latitude) or not scan_ok(ra - lead, dec - lead, latitude):
            say(f"  RA axis {ra:.2f}°, Dec axis {dec:.2f}°: outside the limits, skipped")
            continue
        _reach(scope, ra, dec)
        # Each look starts from the last one's exposure: by day a few
        # thousandths, by night up to 2 s, found once rather than every look
        # walking down from 2 s (9 December 2026, the owner).
        lum, exposure, _ = exposed(cam, start=last_exposure)
        last_exposure = exposure
        got = scope.axes()
        q = quarter(lum)
        looked += 1
        file = f"{time.strftime('%Y%m%d-%H%M%S')}_find_q.npz"
        LOOKS.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(LOOKS / file, look=q.astype(np.float16), exposure=exposure,
                            ra_axis=got[0], dec_axis=got[1])
        kept.append((file, got))
        _show(q, f"find {name}: look {looked}")
        # Focus once, at the first look with something in view (9 December
        # 2026, the owner: "if you see something check focus then start the
        # search"): inspect first; sharp is kept as it is and its place
        # remembered; blurred is first sent back to the last place known sharp,
        # then swept, and the result verified; two failed tries and it says so
        # and goes on. Once one scene is sharp, a blurred look later is another
        # distance, not lost focus: no more sweeps ("gonna be here all night if
        # it does a focus sweep on every picture").
        # A light in view comes first: its doughnut is what is sought, and a
        # focus sweep would swing it away (9 December 2026, the owner saw the
        # LED's doughnut while the search began to focus on the box).
        if (focus and not focused and focus_tries < 2 and light_centre(lum) is None
                and scene_contrast(lum) > SCENE_CONTRAST):
            now_sharp = sharpness(quarter(lum), whole=True)
            if now_sharp >= SHARP_ENOUGH:
                if not focused:
                    say(f"  look {looked}: something in view, sharp ({now_sharp:.0f}); focus left as it is")
                focused = True
                keep_good_focus(now_sharp, got)
            else:
                say(f"  look {looked}: something in view but blurred (sharpness {now_sharp:.0f}); "
                    f"{'focus lost since: ' if focused else ''}focusing before searching on")
                focus_tries += 1
                if not focus_to_good(cam, SHARP_ENOUGH, got, say):
                    nudge(cam, whole=True, say=say)
                lum, exposure, _ = exposed(cam, start=last_exposure)
                last_exposure = exposure
                q = quarter(lum)
                np.savez_compressed(LOOKS / file, look=q.astype(np.float16), exposure=exposure,
                                    ra_axis=got[0], dec_axis=got[1])
                after = sharpness(quarter(lum), whole=True)
                focused = after >= SHARP_ENOUGH
                if focused:
                    focus_tries = 0
                    keep_good_focus(after, got)
                say(f"  look {looked}: sharpness now {after:.0f}: "
                    + ("in focus, searching on" if focused else "still blurred; searching on and trying again "
                       "at the next scene" if focus_tries < 2 else "still blurred after two tries; searching on"))
                _show(q, f"find {name}: look {looked}, sharpness {after:.0f}")
        say(f"  look {looked}: RA axis {got[0]:.2f}°, Dec axis {got[1]:.2f}°")
        at = light_centre(lum)
        if at is not None and not any(np.hypot((got[0] - r[0] + 180) % 360 - 180, got[1] - r[1]) < 0.3
                                      for r in refused):
            say(f"  look {looked}: a light in view at ({at[0]:.0f}, {at[1]:.0f}) px; centring on it")
            try:
                run = centre_light(scope, cam, P=P if fresh else None, lead=lead, say=say)
            except interface.Refusal as why:
                if why.code_name != "NO_STARS":
                    raise                   # the mount's limits or the hardware: not a lost light
                say(f"  lost it while centring ({why}); the search goes on")
                continue
            fresh, P = True, axes_px()
            ok, how = identify(name, run.pop("look"), run.pop("light_e"))
            if not ok:
                say(f"  not {name}: {how}; the search goes on")
                refused.append(scope.axes())
                continue
            run.update(verified=True, identity=how, looks=looked, hops=hops, kept=kept)
            return run
        found = map_locate(name, q)
        if found is None:
            say(f"  look {looked}/{min(most, len(spots))}: no light, nothing on the map matches")
            if by_hop:
                # The map sent it here and nothing shows yet: stay and look
                # round this place first, overlapping, before the wide pattern
                # (9 December 2026: a hop landed on the alarm box, then the
                # search walked away from it; the owner: "make it stay and look
                # around the box").
                c_ra, c_dec = scan_steps(got[1])
                queue[:0] = [(got[0] - base[0] + i * c_ra, got[1] - base[1] + j * c_dec)
                             for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]
                say("  the map's place shows no light yet: 8 overlapping looks round it next")
            continue
        if not fresh:
            # The map matched: measure how the axes move the scene here before
            # following it (8 December 2026: the kept mapping had Dec's way
            # turned over), then look again from here.
            measured = measure_axes_px(scope, cam, lead=lead, say=say)
            if measured is None:
                say("  the mapping could not be measured here: the map is not followed from this look")
                continue
            P, fresh = measured, True
            target = got
            hops -= 1
            continue
        d = np.linalg.solve(P.T, found["e"])        # this look's axes less the light's
        want = (got[0] - d[0], got[1] - d[1])
        say(f"  look {looked}: the map ({found['features']} features with {found['via']}, {found['agree']} of "
            f"{found['of']} agree) puts {name} {-d[0]:+.2f}° RA, {-d[1]:+.2f}° Dec away")
        if np.hypot(*d) > 1.5 * max(reach) or hops >= 6:
            say("  too far or too many hops: not followed")
            continue
        target = want
        hints.append(want)
    raise interface.Refusal("NO_STARS", f"{name}: not found in {looked} looks out to {reach[0]:g}° RA and "
                            f"{reach[1]:g}° Dec of its readings. Nothing kept or changed.")


def identify(name, look, light_e):
    ok, how = _identify(name, look, light_e)
    _show_pair(look, FOLDER / f"{name}.npy", f"is this {name}? {'YES' if ok else 'no'}: {how}")
    return ok, how


def _show_pair(look, ref, label):
    """The candidate beside the landmark's kept picture on the 8080 page, so a
    person sees what is being judged (9 December 2026, the owner)."""
    try:
        a = _u8(look)
        b = _u8(quarter(np.load(ref))) if ref.exists() else np.zeros_like(a)
        b = np.array(Image.fromarray(b).resize((a.shape[1], a.shape[0])))
        img = Image.fromarray(np.hstack([a, np.full((a.shape[0], 8), 255, np.uint8), b])).convert("RGB")
        d = ImageDraw.Draw(img)
        d.text((6, 6), "now", fill=(255, 200, 0))
        d.text((a.shape[1] + 14, 6), "kept picture", fill=(255, 200, 0))
        d.text((6, a.shape[0] - 16), label[:150], fill=(255, 200, 0))
        img.save(config.DATA / "web" / "landmark.jpg", quality=85)
    except OSError:
        pass


def _identify(name, look, light_e):
    """Whether the centred light is the landmark: its kept picture (taken
    when it was remembered) matched on the scene round it, the light then
    expected within 30 px of where it is; without a match there, the map
    within TRUST. (ok, how)."""
    import cv2
    sift = cv2.SIFT_create()
    ref = FOLDER / f"{name}.npy"
    if ref.exists():
        r = np.load(ref)
        at = light_centre(r)
        got = _matched_count(_features(("ref", name, ref.stat().st_mtime), _u8(quarter(r)), cv2, sift),
                             _features(("now", time.time()), _u8(look), cv2, sift), cv2, 12)
        if at is not None and got is not None:
            e_ref = (np.array(at[:2], float) - np.array(r.shape[::-1]) / 2) / 4
            miss = float(np.hypot(*(e_ref - got[0] - light_e)))
            return miss <= 30, f"its kept picture: {got[1]} features, the light {miss:.0f} px from where it puts it"
    check = map_locate(name, look)
    if check is None:
        return False, "neither its kept picture nor the map matches here"
    miss = float(np.hypot(*(check["e"] - light_e)))
    return miss <= TRUST, (f"the map: {check['features']} features with {check['via']}, "
                           f"{check['agree']} of {check['of']} agree, the light {miss:.0f} px from where it puts it")


def _show(q, label):
    """A look on the 8080 page as the search goes."""
    try:
        img = Image.fromarray(_u8(q)).convert("RGB")
        ImageDraw.Draw(img).text((6, 6), label, fill=(255, 200, 0))
        (config.DATA / "web").mkdir(exist_ok=True)
        img.save(config.DATA / "web" / "landmark.jpg", quality=85)
    except OSError:
        pass


def finish(run, name, tolerance_deg, say):
    last = run["steps"][-1]
    run.update(seconds=round(time.time() - run["began"], 1), first_off_arcmin=round(run["steps"][0]["off_deg"] * 60, 1),
               final_off_arcmin=round(last["off_deg"] * 60, 1),
               centred=bool(last["matched"] and last["off_deg"] <= tolerance_deg and not run.get("failed")))
    ACQUIRED.parent.mkdir(parents=True, exist_ok=True)
    with ACQUIRED.open("a", encoding="utf-8") as f:
        f.write(json.dumps(run) + "\n")
    say(f"{name}: {'centred' if run['centred'] else 'NOT centred'}, {run['final_off_arcmin']}' from the middle; "
        f"the kept readings put it {run['first_off_arcmin']}' off; {run['seconds']:.0f} s.")
    return run


LASH = config.DATA / "cache" / "dec-lash"
LOOKS = config.DATA / "cache" / "landmark-looks"
PANORAMA = config.DATA / "web" / "landmark-panorama.jpg"
# The 183M at 675 mm: the half-size picture used here is 2720 x 1824 at 1.47"
# a pixel (5440 x 3648 at 0.73"), 1.11 by 0.74 degrees. It said 2.22 by 1.49 until
# 6 December 2026 (the full-size count times the half-size scale), which tiled
# the mosaic at half its true scale and left gaps the 1 degree steps did not cover.
FRAME_DEG = (1.11, 0.74)


def keep_look(bearing, height, small, exposure):
    """Every search look kept, small, by where it was pointed, so all the
    searches can be laid out as one panorama."""
    LOOKS.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(LOOKS / f"{time.strftime('%Y%m%d-%H%M%S')}_{bearing:.2f}_{height:.2f}.npz",
                        small=small.astype(np.float32), bearing=bearing, height=height, exposure=exposure)


def panorama(path=PANORAMA, since=None):
    """All kept looks on one map: bearing left to right, height upwards,
    each picture where it was pointed, the newest on top. The camera's own
    turn is not taken out, so edges meet roughly, not exactly."""
    files = sorted(f for f in LOOKS.glob("*.npz") if not f.stem.endswith("_q") and (not since or f.name >= since))
    if not files:
        return None
    looks = [np.load(f) for f in files]
    th, tw = looks[0]["small"].shape
    per_deg = tw / FRAME_DEG[0]
    left = min(float(k["bearing"]) for k in looks) - FRAME_DEG[0] / 2
    top = max(float(k["height"]) for k in looks) + FRAME_DEG[1] / 2
    width = round((max(float(k["bearing"]) for k in looks) + FRAME_DEG[0] / 2 - left) * per_deg) + tw
    tall = round((top - min(float(k["height"]) for k in looks) + FRAME_DEG[1] / 2) * per_deg) + th
    whole = np.full((tall, width), np.nan)
    for k in looks:
        x = round((float(k["bearing"]) - FRAME_DEG[0] / 2 - left) * per_deg)
        y = round((top - float(k["height"]) - FRAME_DEG[1] / 2) * per_deg)
        t = k["small"]
        whole[y:y + t.shape[0], x:x + t.shape[1]] = t[: tall - y, : width - x]
    low, high = np.nanpercentile(whole, 1), np.nanpercentile(whole, 99.9)
    grey = np.nan_to_num(np.clip((whole - low) / max(high - low, 1), 0, 1) ** 0.5, nan=0)
    picture = Image.fromarray((grey * 255).astype(np.uint8))
    draw = ImageDraw.Draw(picture)
    for b in range(int(left) + 1, int(left + width / per_deg) + 1):
        draw.text(((b - left) * per_deg + 2, 2), f"{b}°", fill=255)
    for h in range(int(top - tall / per_deg) + 1, int(top) + 1):
        draw.text((2, (top - h) * per_deg + 2), f"{h}° up", fill=255)
    path.parent.mkdir(exist_ok=True)
    picture.save(path, quality=85)
    return path


# How far the camera's picture is turned from level, measured 6 December 2026
# at the vent pipe (bearing 43.5, 16.3 up, east of the pier) from three looks
# 0.3 degrees apart: a step right moved the scene 171 px at 154 degrees, a step
# up 182 px at 64 degrees (quarter-size pixels; 177 and 184 expected from
# FRAME_DEG), at right angles to each other within a degree. Turning each look
# by this much stands the pipe upright and joins it across the seams. It holds
# while the camera is not turned in its holder; near here only (the mount turns
# the camera further as the bearing and height change).
CAMERA_LEVEL = -25.7
CAMERA_LEVEL_AT = (43.5, 16.3)      # where CAMERA_LEVEL was measured (east of the pier)
FIELD_SIGN = -1                     # which way the field's turn adds to it: -1 joined every seam of the yellow box's mosaic (6 December 2026); +1 did not


def field_turn(bearing, height, lat):
    """How far an equatorial mount turns the view of a level scene at this
    bearing and height (the parallactic angle), and which side of the pier
    the tube is on (the handset's rule: west past 0.5 h of hour angle)."""
    b, h, p = (math.radians(x) for x in (bearing, height, lat))
    dec = math.asin(math.sin(h) * math.sin(p) + math.cos(h) * math.cos(p) * math.cos(b))
    ha = math.atan2(-math.sin(b) * math.cos(h), math.sin(h) * math.cos(p) - math.cos(h) * math.sin(p) * math.cos(b))
    q = math.degrees(math.atan2(math.sin(ha), math.tan(p) * math.cos(dec) - math.sin(dec) * math.cos(ha)))
    return q, "west" if math.degrees(ha) / 15 > 0.5 else "east"


def look_turn(bearing, height, lat):
    """CAMERA_LEVEL carried from where it was measured to this look: the
    field's turn between the two, and half a turn across the pier (6 December
    2026: the yellow box's mosaic, west of the pier, drawn with the east
    side's angle, was upside down and its seams did not join)."""
    q0, side0 = field_turn(*CAMERA_LEVEL_AT, lat)
    q, side = field_turn(bearing, height, lat)
    return CAMERA_LEVEL + FIELD_SIGN * (q - q0) + (180.0 if side != side0 else 0.0)


def _stretched(t):
    lo, hi = np.percentile(t, (1, 99.5))
    return np.clip((t - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)


_FEATURES = {}   # look file -> its SIFT keypoints and descriptors, kept across rebuilds
_PAIRS = {}      # (file, file) -> the shift between them, or None, kept across rebuilds


def _features(key, img, cv2, sift):
    if key not in _FEATURES:
        k, d = sift.detectAndCompute(img, None)
        _FEATURES[key] = (np.float32([p.pt for p in k]) if k else np.zeros((0, 2), np.float32), d)
    return _FEATURES[key]


def _matched(fa, fb, cv2, need):
    """Where b's pixels sit on a's (a shift, x and y) from their shared
    features: SIFT, Lowe's ratio test, RANSAC on a rotation, scale and shift;
    only a near-pure shift (the camera does not turn or zoom between looks)
    backed by `need` agreeing features. None otherwise."""
    (pa, da), (pb, db) = fa, fb
    if da is None or db is None or len(pa) < 8 or len(pb) < 8:
        return None
    good = [m[0] for m in cv2.BFMatcher().knnMatch(da, db, k=2)
            if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
    if len(good) < need:
        return None
    m, inliers = cv2.estimateAffinePartial2D(pb[[g.trainIdx for g in good]], pa[[g.queryIdx for g in good]],
                                            ransacReprojThreshold=3)
    if m is None or inliers is None or int(inliers.sum()) < need:
        return None
    if abs(math.hypot(m[0, 0], m[0, 1]) - 1) > 0.03 or abs(math.degrees(math.atan2(m[1, 0], m[0, 0]))) > 1.5:
        return None
    return m[:, 2].copy()


def _overlap(a, b, cv2, sure=0.75):
    """Where b's pixels sit on a's (a shift) by finding b's middle half in a,
    both blurred and normalised: for soft, out-of-focus scenes where features
    fail. None unless the best place scores `sure` and clearly beats every
    other place (a repeating window bar would match twice)."""
    def norm(x):
        x = cv2.GaussianBlur(x.astype(np.float32), (0, 0), 2)
        return (x - x.mean()) / max(float(x.std()), 1e-6)
    a, b = norm(a), norm(b)
    h, w = a.shape
    y0, x0 = h // 4, w // 4
    pad = cv2.copyMakeBorder(a, h // 2, h // 2, w // 2, w // 2, cv2.BORDER_CONSTANT, value=0)
    r = cv2.matchTemplate(pad, b[y0:y0 + h // 2, x0:x0 + w // 2], cv2.TM_CCOEFF_NORMED)
    _, best, _, (lx, ly) = cv2.minMaxLoc(r)
    if best < sure:
        return None
    r[max(0, ly - h // 4):ly + h // 4, max(0, lx - w // 4):lx + w // 4] = -1
    if r.max() > best - 0.05:
        return None
    return np.array([lx - w // 2 - x0, ly - h // 2 - y0], float)


def _agreeing(edges, where, w, slack=0.12, tries=400):
    """Only the matches that agree with where the mount says the looks were.
    Within one search, a look's pixel shift from another is one fixed 2x2
    map of their difference in recorded position; that map is found from
    the matches themselves (RANSAC: two matches at a time, the map most
    matches agree with within `slack` of a frame), and a match it does not
    explain is dropped (7 December 2026: on the windows 27 matches disagreed
    by 75-420 px, repeating bars matched to the wrong bar). With fewer than
    four matches nothing can be checked, and they are all kept."""
    if len(edges) < 4:
        return edges
    rng = np.random.default_rng(0)
    move = np.array([np.subtract(where[j], where[i]) for i, j, _ in edges])
    shift = np.array([d for _, _, d in edges])
    best, best_in = None, np.zeros(len(edges), bool)
    for _ in range(tries):
        pick = rng.choice(len(edges), 2, replace=False)
        if abs(np.linalg.det(move[pick])) < 1e-6:
            continue
        m = np.linalg.solve(move[pick], shift[pick])
        inside = np.hypot(*(move @ m - shift).T) < slack * w
        if inside.sum() > best_in.sum():
            best, best_in = m, inside
    if best is None:            # all in one line: a drive; the map along it only
        m, *_ = np.linalg.lstsq(move, shift, rcond=None)
        best_in = np.hypot(*(move @ m - shift).T) < slack * w
    return [e for e, keep in zip(edges, best_in) if keep]


def _solve(n, edges, tolerance):
    """Each look's place from the measured shifts between pairs, all at once
    by least squares, the worst-fitting shift dropped and the rest solved
    again until every kept shift agrees with the places within `tolerance`
    pixels (so one wrong match, as on a repeating window, cannot carry the
    looks after it away). Returns the places of the largest group joined
    together, the edges kept, and the worst disagreement left."""
    edges = list(edges)
    while True:
        joined = {}
        for i, j, _ in edges:                 # groups joined by kept shifts
            gi, gj = joined.setdefault(i, {i}), joined.setdefault(j, {j})
            if gi is not gj:
                gi |= gj
                for k in gj:
                    joined[k] = gi
        groups = {id(g): g for g in joined.values()}.values()
        group = max(groups, key=len, default={0})
        order = sorted(group)
        index = {k: m for m, k in enumerate(order)}
        mine = [e for e in edges if e[0] in group]
        rows = np.zeros((len(mine) + 1, len(order)))
        rhs = np.zeros((len(mine) + 1, 2))
        for r, (i, j, d) in enumerate(mine):
            rows[r, index[j]], rows[r, index[i]], rhs[r] = 1, -1, d
        rows[-1, 0] = 1                       # the first look of the group stays at 0, 0
        place, *_ = np.linalg.lstsq(rows, rhs, rcond=None)
        misfit = [np.hypot(*(place[index[j]] - place[index[i]] - d)) for i, j, d in mine]
        worst = max(misfit, default=0.0)
        if worst <= tolerance:
            return {k: place[index[k]] for k in order}, mine, worst
        edges.remove(mine[int(np.argmax(misfit))])


def stitched(files, path=None, turn=0.0, need=25, near=1.3, tolerance=4.0):
    """The looks registered from the pictures themselves, one shift each
    (7 December 2026, rewritten after the mosaics put the window in several
    places). Every pair of looks taken within `near` degrees of each other
    on both axes (the looks' own recorded positions, so pairs side by side
    in a grid are tried whatever order they were taken in) is matched by
    shared features, or, failing that, by overlap; the places are then
    solved together and checked against every match (_solve). Only the
    largest group that joins up is blended into the mosaic; a look that
    does not join it is never guessed into place: it is shown apart, in a
    row under the mosaic, outlined in red. Turned by `turn` degrees to make
    the scene level. Returns (picture, places, worst disagreement in pixels,
    the looks not placed) or None; places are 3x3 look-to-mosaic transforms."""
    import cv2
    looks = []
    for f in files:
        k = np.load(f)
        looks.append((str(f), _stretched((k["look"] if "look" in k else k["small"]).astype(np.float32)),
                      float(k["bearing"]), float(k["height"])))
    if not looks:
        return None
    sift = cv2.SIFT_create(4000)
    n, (h, w) = len(looks), looks[0][1].shape
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            if abs(looks[i][2] - looks[j][2]) >= near or abs(looks[i][3] - looks[j][3]) >= near:
                continue
            key = (looks[i][0], looks[j][0])
            if key not in _PAIRS:
                d = _matched(_features(key[0], looks[i][1], cv2, sift), _features(key[1], looks[j][1], cv2, sift),
                             cv2, need)
                _PAIRS[key] = d if d is not None else _overlap(looks[i][1], looks[j][1], cv2)
            d = _PAIRS[key]
            if d is not None and abs(d[0]) < 0.95 * w and abs(d[1]) < 0.95 * h:   # they must overlap
                edges.append((i, j, d))
    edges = _agreeing(edges, [(lk[2], lk[3]) for lk in looks], w)
    place, kept, worst = _solve(n, edges, tolerance)
    alone = [i for i in range(n) if i not in place]
    every = np.array(list(place.values()))
    x0, y0 = every.min(0)
    size = (int(every[:, 0].max() - x0) + w, int(every[:, 1].max() - y0) + h)
    total, weight = np.zeros(size[::-1], np.float32), np.zeros(size[::-1], np.float32)
    edge = np.minimum.outer(np.minimum(np.arange(h), np.arange(h)[::-1]),
                            np.minimum(np.arange(w), np.arange(w)[::-1])).astype(np.float32) + 1
    pos = {}
    for i, (x, y) in place.items():
        pos[i] = np.array([[1, 0, x - x0], [0, 1, y - y0], [0, 0, 1]], float)
        total += cv2.warpAffine(looks[i][1].astype(np.float32) * edge, pos[i][:2], size)
        weight += cv2.warpAffine(edge, pos[i][:2], size)
    mosaic = Image.fromarray((total / np.maximum(weight, 1e-6)).clip(0, 255).astype(np.uint8))
    mosaic = mosaic.rotate(turn, expand=True, resample=Image.BILINEAR)
    if alone:       # apart, a row of their own, each turned the same way and outlined in red
        side = [Image.fromarray(looks[i][1]).rotate(turn, expand=True).convert("RGB") for i in alone]
        scale = min(1.0, mosaic.width / sum(t.width + 8 for t in side))
        side = [t.resize((max(1, int(t.width * scale)), max(1, int(t.height * scale)))) for t in side]
        sheet = Image.new("RGB", (max(mosaic.width, sum(t.width + 8 for t in side)),
                                  mosaic.height + 30 + max(t.height for t in side) + 8))
        sheet.paste(mosaic.convert("RGB"), (0, 0))
        draw = ImageDraw.Draw(sheet)
        draw.text((4, mosaic.height + 8), f"{len(alone)} not joined to the mosaic, shown apart:", fill=(255, 80, 80))
        x = 0
        for t in side:
            sheet.paste(t, (x + 4, mosaic.height + 30))
            draw.rectangle((x + 3, mosaic.height + 29, x + 4 + t.width, mosaic.height + 30 + t.height),
                           outline=(255, 0, 0), width=2)
            x += t.width + 8
        picture = sheet
    else:
        picture = mosaic.convert("RGB")
    if path:
        path.parent.mkdir(exist_ok=True)
        picture.save(path, quality=90)
    return picture, pos, worst, alone


def steer_picture(files, path=None, turn=0.0):
    """The search's looks as one picture for the owner to steer by (7 December
    2026: "stop re-inventing the wheel"): OpenCV's own stitcher in its scans
    mode (cv2.Stitcher, affine, made for flat scans such as ours), as its
    documentation asks, on the looks turned upright and stretched to 8 bits.
    Its requirement is overlap; find and drive step for it. When it cannot
    join them (a status other than OK, or it leaves looks out), the looks are
    shown instead as a grid, each where it was pointed and labelled with its
    axis offsets: never guessed into place. Returns ("stitched" or "grid",
    how many looks joined)."""
    import cv2
    looks = []
    for f in files:
        k = np.load(f)
        img = Image.fromarray(_stretched((k["look"] if "look" in k else k["small"]).astype(np.float32)))
        looks.append((np.asarray(img.rotate(turn, expand=True)), float(k["bearing"]), float(k["height"])))
    if not looks:
        return None
    picture, how, joined = None, "grid", 0
    if len(looks) >= 2:
        st = cv2.Stitcher_create(cv2.Stitcher_SCANS)
        try:
            status, pano = st.stitch([cv2.cvtColor(t, cv2.COLOR_GRAY2BGR) for t, _, _ in looks])
            # component() (which looks it kept) is not in every OpenCV build
            joined = (len(st.component()) if hasattr(st, "component") else len(looks)) \
                if status == cv2.Stitcher_OK else 0
        except cv2.error:
            status, joined = -1, 0
        if status == cv2.Stitcher_OK and joined == len(looks):
            picture, how = Image.fromarray(cv2.cvtColor(pano, cv2.COLOR_BGR2RGB)), "stitched"
    if picture is None:      # the grid: columns by the first axis, rows by the second, as pointed
        xs = sorted({round(b, 2) for _, b, _ in looks})
        ys = sorted({round(h, 2) for _, _, h in looks})
        th, tw = looks[0][0].shape
        tw, th = tw // 2, th // 2
        picture = Image.new("RGB", (len(xs) * (tw + 6), len(ys) * (th + 6) + 24))
        draw = ImageDraw.Draw(picture)
        draw.text((4, 4), f"{len(looks)} looks, not joined: each where it was pointed (RA axis across, Dec down)",
                  fill=(255, 200, 0))
        for t, b, h in looks:
            x, y = xs.index(round(b, 2)) * (tw + 6), ys.index(round(h, 2)) * (th + 6) + 24
            picture.paste(Image.fromarray(t).resize((tw, th)).convert("RGB"), (x, y))
            draw.text((x + 4, y + 4), f"RA {b:+.2f}  Dec {h:+.2f}", fill=(255, 255, 0))
    if path:
        path.parent.mkdir(exist_ok=True)
        picture.save(path, quality=90)
    return how, joined


def glued(files, path=None, turn=None):
    """The looks put together as with scissors and glue: each turned level,
    laid where it was pointed (FRAME_DEG gives the scale), on one brightness
    scale, and where two overlap the one whose middle is nearer wins; no
    blending. Uses the quarter-size looks (*_q.npz)."""
    looks = []
    for f in files:
        k = np.load(f)
        looks.append(((k["look"] if "look" in k else k["small"]).astype(np.float32), float(k["bearing"]),
                      float(k["height"])))
    if not looks:
        return None
    th, tw = looks[0][0].shape
    per_deg = tw / FRAME_DEG[0]
    # The typical look's range, not the extremes: by day every look had
    # 0.5% of its pixels burnt out (16376), and stretching to them left the
    # search picture black (6 December 2026, the yellow alarm box).
    low = float(np.median([np.percentile(t, 1) for t, _, _ in looks]))
    high = float(np.median([np.percentile(t, 97) for t, _, _ in looks]))
    bs, hs = [b for _, b, _ in looks], [h for _, _, h in looks]
    flat = math.cos(math.radians(sum(hs) / len(hs)))
    pad = max(tw, th)
    width = round((max(bs) - min(bs)) * flat * per_deg) + 2 * pad
    tall = round((max(hs) - min(hs)) * per_deg) + 2 * pad
    whole, nearest = np.zeros((tall, width), np.uint8), np.full((tall, width), np.inf)
    lat = config.load()["site"]["latitude"] if turn is None else None
    for t, b, h in looks:
        angle = look_turn(b, h, lat) if turn is None else turn
        grey = np.clip((t - low) / max(high - low, 1), 0, 1) ** 0.5 * 254 + 1
        a = np.asarray(Image.fromarray(grey.astype(np.float32)).rotate(angle, expand=True, resample=Image.BILINEAR,
                                                                        fillcolor=0))
        y = round((max(hs) - h) * per_deg) + pad - a.shape[0] // 2
        x = round((b - min(bs)) * flat * per_deg) + pad - a.shape[1] // 2
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        d = np.hypot(yy - a.shape[0] / 2, xx - a.shape[1] / 2)
        ys = slice(max(y, 0), min(y + a.shape[0], tall))
        xs = slice(max(x, 0), min(x + a.shape[1], width))
        sub = (slice(ys.start - y, ys.stop - y), slice(xs.start - x, xs.stop - x))
        win = (a[sub] > 0.5) & (d[sub] < nearest[ys, xs])
        whole[ys, xs][win] = a[sub][win].astype(np.uint8)
        nearest[ys, xs][win] = d[sub][win]
    rows, cols = np.nonzero(whole)
    picture = Image.fromarray(whole[rows.min():rows.max() + 1, cols.min():cols.max() + 1])
    top, left = rows.min(), cols.min()
    draw = ImageDraw.Draw(picture)
    for b in range(math.ceil(min(bs)), math.floor(max(bs)) + 1):
        draw.text(((b - min(bs)) * flat * per_deg + pad - left + 2, 2), f"{b}°", fill=255)
    for h in range(math.ceil(min(hs)), math.floor(max(hs)) + 1):
        draw.text((2, (max(hs) - h) * per_deg + pad - top + 2), f"{h}° up", fill=255)
    if path:
        path.parent.mkdir(exist_ok=True)
        picture.save(path, quality=90)
    return picture


def step(scope, cam, name, way, frames=0.7, exposure=0.004, say=print):
    """Move the picture `way` (left, right, up, down) as the owner sees the
    scene upright, `frames` of a frame, and take a picture (7 December 2026:
    "can you not move left like you move down?"). The scene's turn is the
    camera's at the landmark (look_turn); how a degree of each axis moves the
    picture is the last measured (cache/landmark-axes-px.json)."""
    from camera import luminance
    note = saved(name_ok(name))
    kept = json.loads((config.DATA / "cache" / "landmark-axes-px.json").read_text(encoding="utf-8"))
    per_deg = np.array(kept["px_per_deg"])
    turn = math.radians(look_turn(note["bearing_deg"], note["height_deg"], config.load()["site"]["latitude"]))
    w = 680                                    # a quarter-size look's width: the mapping's pixels
    want = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[way]
    ux, uy = want[0] * frames * w, want[1] * frames * w * 0.67
    # Upright back to the camera's own pixels: the picture is turned `turn` anticlockwise to stand it up.
    cx = ux * math.cos(turn) - uy * math.sin(turn)
    cy = ux * math.sin(turn) + uy * math.cos(turn)
    d_ra, d_dec = np.array([cx, cy]) @ np.linalg.inv(per_deg)
    if max(abs(d_ra), abs(d_dec)) > 1.0:
        raise interface.Refusal("INVALID_REQUEST", f"A step of RA {d_ra:+.2f}°, Dec {d_dec:+.2f}° is too far.")
    ra, dec = scope.axes()
    say(f"{way}: RA axis {d_ra:+.2f}°, Dec axis {d_dec:+.2f}°")
    scope.seek(mount.DEC, dec + d_dec)
    scope.seek(mount.RA, ra + d_ra)
    mosaic, _ = cam.frame(exposure)
    grey = luminance(mosaic)[::4, ::4]
    picture = Image.fromarray(np.clip(grey / max(float(np.percentile(grey, 99.5)), 1) * 255, 0, 255).astype(np.uint8))
    picture.rotate(math.degrees(turn), expand=True).save(config.DATA / "web" / "landmark.jpg", quality=90)
    say(f"picture: http://{_page()}/landmark.jpg")
    return {"way": way, "d_ra": round(float(d_ra), 3), "d_dec": round(float(d_dec), 3)}


def drive(scope, cam, name, way, steps=8, frames=0.5, exposure=0.004, rate=600.0, say=print, measure=False):
    """Keep moving the upright scene `way`, `frames` of a frame at a time, a
    picture on the 8080 page after each and the mosaic rebuilt beside it,
    until `steps` are done or the job is stopped (7 December 2026: steering
    by single steps or whole searches took minutes). Each move is one timed
    pulse per axis, the way known, so no seek's trial start the other way
    and no reversal; RA tracking stays off. Says how long each part took."""
    import threading
    from camera import luminance
    import cv2
    note = saved(name_ok(name))
    turn = math.radians(look_turn(note["bearing_deg"], note["height_deg"], config.load()["site"]["latitude"]))
    w = 680

    def look():
        g = luminance(cam.frame(exposure)[0])
        q = g[: g.shape[0] // 4 * 4, : g.shape[1] // 4 * 4]
        return q.reshape(q.shape[0] // 4, 4, q.shape[1] // 4, 4).mean(axis=(1, 3))

    def upright(q):
        return np.array(Image.fromarray(np.clip(q / max(float(np.percentile(q, 99.5)), 1) * 255, 0, 255)
                                        .astype(np.uint8)).rotate(math.degrees(turn), expand=True), np.float32)

    # How each axis moves the upright picture here and now, measured by two
    # small moves (7 December 2026: the morning's mapping, used after the
    # mount restarted, sent "left" down the page). Dec twice the same way so
    # its slack is taken up before the measured one.
    scope.tracking(False)
    probe = 0.25
    cols = []
    kept = config.DATA / "cache" / "landmark-axes-px.json"
    # 7 December 2026, dusk: the probe could not see its moves and drive
    # refused to move at all. Finding a landmark needs no precision: the
    # last measured mapping (as step uses), turned upright, unless asked to
    # measure afresh; the owner judges each picture.
    if not measure and kept.exists():
        c, s_ = math.cos(turn), math.sin(turn)
        cols = list(np.array(json.loads(kept.read_text(encoding="utf-8"))["px_per_deg"]) @ np.array([[c, -s_], [s_, c]]))
        say("  moving by the last measured mapping (--measure to measure it afresh)")
    for axis, times in (() if cols else ((mount.RA, 1), (mount.DEC, 2))):
        for _ in range(times):
            before = look()
            scope.pulse(axis, rate, probe * 3600 / rate, most=rate)
            scope.tracking(False)
            time.sleep(0.3)
        got = _overlap(upright(before), upright(look()), cv2, sure=0.6)
        if got is None:
            raise interface.Refusal("NO_USABLE_FRAMES", "The picture gave nothing to measure a move by; step instead.")
        cols.append(-np.asarray(got) / probe)          # where the scene went, in upright pixels per degree
        say(f"  {'RA' if axis == mount.RA else 'Dec'} moves the scene {cols[-1][0]:+.0f}, {cols[-1][1]:+.0f} px/°")
    per_deg = np.array(cols)                      # rows: RA, Dec
    if abs(np.linalg.det(per_deg)) < (0.2 * w) ** 2:
        raise interface.Refusal("NO_USABLE_FRAMES", "The two test moves did not move the picture two different ways; "
                                "step instead.")
    want = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}[way]
    shift = np.array([want[0] * frames * w, want[1] * frames * w * 0.67])
    d_ra, d_dec = shift @ np.linalg.inv(per_deg)
    if max(abs(d_ra), abs(d_dec)) > 1.0:
        raise interface.Refusal("INVALID_REQUEST", f"A step of RA {d_ra:+.2f}°, Dec {d_dec:+.2f}° is too far.")
    started = time.strftime("%Y%m%d-%H%M%S")
    home_ra, home_dec = scope.axes()
    off = [0.0, 0.0]
    stitching = None
    timings = []
    scope.tracking(False)
    say(f"{way}: {steps} steps of RA {d_ra:+.2f}°, Dec {d_dec:+.2f}°; stop the job to stop")
    for i in range(steps):
        t0 = time.monotonic()
        for axis, d in ((mount.DEC, d_dec), (mount.RA, d_ra)):
            if abs(d) * 3600 >= 1:
                scope.pulse(axis, math.copysign(rate, d), abs(d) * 3600 / rate, most=rate)
        scope.tracking(False)                  # pulse puts RA tracking back on
        ra_now, dec_now = scope.axes()        # where the counts say it is, not what was asked (MOS-06)
        off = [ra_now - home_ra, dec_now - home_dec]
        t1 = time.monotonic()
        time.sleep(0.3)                        # the tube settling
        mosaic, _ = cam.frame(exposure)
        t2 = time.monotonic()
        grey = luminance(mosaic)
        quarter = grey[: grey.shape[0] // 4 * 4, : grey.shape[1] // 4 * 4]
        quarter = quarter.reshape(quarter.shape[0] // 4, 4, quarter.shape[1] // 4, 4).mean(axis=(1, 3))
        picture = Image.fromarray(np.clip(quarter / max(float(np.percentile(quarter, 99.5)), 1) * 255, 0, 255)
                                  .astype(np.uint8))
        picture.rotate(math.degrees(turn), expand=True).save(config.DATA / "web" / "landmark.jpg", quality=90)
        LOOKS.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(LOOKS / f"{time.strftime('%Y%m%d-%H%M%S')}_{off[0]:.2f}_{off[1]:.2f}_q.npz",
                            look=quarter.astype(np.float16), bearing=off[0], height=off[1], exposure=exposure)
        t3 = time.monotonic()
        if stitching is None or not stitching.is_alive():     # never holds up the next move
            files = sorted(f for f in LOOKS.glob("*_q.npz") if f.name >= started)
            stitching = threading.Thread(target=lambda fs=files: steer_picture(fs, SHEET, turn=math.degrees(turn)),
                                         daemon=True)
            stitching.start()
        timings.append({"move_s": round(t1 - t0, 2), "settle_capture_s": round(t2 - t1, 2),
                        "publish_s": round(t3 - t2, 2)})
        say(f"  {i + 1}/{steps}: moving {t1 - t0:.1f} s, settle and picture {t2 - t1:.1f} s, "
            f"page {t3 - t2:.1f} s; RA {off[0]:+.2f}°, Dec {off[1]:+.2f}° from the start")
    if stitching:
        stitching.join(120)
    # Always one last mosaic with every look (MOS-07): the one in the
    # background may have started before the last looks were kept.
    steer_picture(sorted(f for f in LOOKS.glob("*_q.npz") if f.name >= started), SHEET, turn=math.degrees(turn))
    return {"way": way, "steps": steps, "ra_deg": round(off[0], 3), "dec_deg": round(off[1], 3), "timings": timings}


def scan_ok(ra_ax, dec_ax, latitude):
    """The watched-move limits straight from the axes: 2° above the horizon
    and the clearance test's hour angle."""
    _, h = altaz(ra_ax, dec_ax, latitude)
    ha = ((ra_ax - 90) if dec_ax <= 90 else (ra_ax + 90)) % 360
    return h >= 2 and abs((ha + 180) % 360 - 180) <= mount.CLEARANCE_TEST_HOURS * 15


def _together(scope, ra, dec, latitude):
    """A long leg (over 2° on either axis) with both axes at once, as home
    goes. Only when every point on the way is inside the limits: both turn at
    about the same speed, so the shorter one is there first. False when it is
    short, not clear or the mount has no such move: one axis at a time then."""
    if latitude is None or not hasattr(scope, "both_to"):
        return False
    ra0, dec0 = scope.axes()
    d_ra, d_dec = (ra - ra0 + 180) % 360 - 180, dec - dec0
    far = max(abs(d_ra), abs(d_dec))
    if far <= 2.0:
        return False
    for i in range(1, int(far) + 2):
        gone = min(float(i), far)
        a = ra0 + math.copysign(min(gone, abs(d_ra)), d_ra)
        b = dec0 + math.copysign(min(gone, abs(d_dec)), d_dec)
        if not scan_ok(a % 360, b, latitude):
            return False
    return scope.both_to(ra, dec)


def _to(scope, ra, dec, latitude, rate=600.0):
    """Both axes to these readings: a long leg together, the rest by timed moves."""
    _together(scope, ra, dec, latitude)
    # One timed move is cut at mount.PULSE_LONGEST (10 s, 1.67° at 600"/s):
    # repeated until the counts say it is there (7 December 2026: the
    # 2.5° scan's looks stopped short, so tiles were not where labelled).
    for axis, want in ((mount.DEC, dec), (mount.RA, ra)):
        for _ in range(20):
            d = want - scope.axes()[0 if axis == mount.RA else 1]
            d = (d + 180) % 360 - 180          # RA's counts wrap at 0/360
            if abs(d) * 3600 < 30:
                break
            if abs(d) > 2.0:
                # A long leg at the slew rates home uses, steered by the
                # readout; the timed pulses only for the last of it
                # (10 December 2026: 52° from home took 6 minutes at
                # 600"/s, "these slow moves are taking the piss").
                # One stage at rate 9, the top, to within 1° (no fine stages: they
                # crept the last degrees at rates 6 and 4, 161 s a leg).
                scope.seek(axis, want % 360 if axis == mount.RA else want, stages=((9, 1.0),))
                continue
            scope.pulse(axis, math.copysign(rate, d), abs(d) * 3600 / rate, most=rate)


def last_file(name):
    return config.DATA / "cache" / f"landmark-last-{name}.json"


def keep_last(name, axes):
    """Where a light was last centred, for the next search to begin from."""
    records.write(last_file(name), {"axes": [round(float(a), 4) for a in axes],
                                    "at": time.strftime("%Y-%m-%d %H:%M:%S")})


def last_axes(name, note):
    """Where it was last centred, or its kept readings before there is one."""
    try:
        ra, dec = json.loads(last_file(name).read_text(encoding="utf-8"))["axes"]
        return ra, dec
    except (OSError, ValueError, KeyError):
        return note["ra_axis_deg"], note["dec_axis_deg"]


SWEEP = 10.0
SATURATED = 16000           # the LED's look reads 16376; tonight's other lights under 1000     # degrees each way: home set by eye put Dec 7.6 out on 12 December 2026, RA within 0.01


def sweep(name, scope, cam, site, touched, reach=SWEEP, say=print):
    """A light looked for only along the axis that was worked on since it was
    last centred (the owner, 12 December 2026: a two-axis search took 12
    minutes when only Dec had been touched). One look at its last place, then
    out along that axis: for Dec the plus side first, since a blank view is
    most likely the sky on its minus side, then the minus side; for RA, the
    nearest first. "none" is the one look. The other axis is left where it
    was. Every look is matched against the map, and where the map puts the
    light is looked at next. Stops with the light in view; None when it is
    not there."""
    from camera import luminance
    latitude = site["latitude"]
    ra0, dec0 = last_axes(name, saved(name))
    axis = {"ra": 0, "dec": 1}.get(touched)
    size = scan_steps(dec0)[axis] if axis is not None else 1.0
    n = math.ceil(reach / size) if axis is not None else 0
    if axis == 0:
        order = [k for i in range(1, n + 1) for k in (i, -i)]
    else:
        # One step either side first: home set by eye is often only a frame
        # out (13 December 2026: the LED half a frame below its last place,
        # found after 20 looks up the plus side, 352 s).
        order = [1, -1, *range(2, n + 1), *range(-2, -n - 1, -1)] if n else []
    left = [0.0] + [k * size for k in order]
    P, hint, seen = axes_px(), None, []
    say(f"Looking for {name} from where it was last centred (RA axis {ra0:.2f}°, Dec axis {dec0:.2f}°)"
        + (f", along {touched.upper()} only, up to {reach:g}° each way" if n else ": one look"))
    scope.tracking(False)
    while left or hint is not None:
        off = left.pop(0) if hint is None else hint
        hint = None
        ra, dec = ra0 + (off if axis == 0 else 0.0), dec0 + (off if axis == 1 else 0.0)
        if not scan_ok(ra % 360, dec, latitude):
            say(f"  {off:+.2f}°: outside the limits, skipped")
            continue
        sun_clear(*altaz(ra, dec, latitude), site)
        _to(scope, ra, dec, latitude)
        scope.tracking(False)                  # pulse puts RA tracking back on
        time.sleep(0.3)
        seen.append(off)
        left = [x for x in left if abs(x - off) > size / 2]
        q = quarter(luminance(cam.frame(1.0)[0]))
        _show(q, f"{name}: {off:+.2f} degrees along {touched}")
        got = scope.axes()
        LOOKS.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(LOOKS / f"{time.strftime('%Y%m%d-%H%M%S')}_{ra - ra0:.2f}_{dec - dec0:.2f}_q.npz",
                            look=q.astype(np.float16), bearing=ra - ra0, height=dec - dec0, exposure=1.0,
                            ra_axis=got[0], dec_axis=got[1])
        where = map_locate(name, q)
        sure = where is not None and where["agree"] >= 2
        light = light_in_look(q)
        if light is not None:
            # A saturated light is the LED whatever the map says (13 December
            # 2026, 01:27: 13 features put it 0.4° off and the search walked
            # past the LED itself; nothing else in view reaches saturation).
            if not sure or q.max() >= SATURATED or np.hypot(*(where["e"] - light)) <= 2 * TRUST:
                say(f"  {off:+.2f}°: the light is in view; stopped here")
                return {"axis": touched, "moved_deg": round(off, 2), "looks": len(seen),
                        "map_agrees": sure, "axes": [round(float(a), 4) for a in got]}
            say(f"  {off:+.2f}°: a light, but the map puts {name} elsewhere: going on")
        said = "nothing matches the map" if where is None else f"{where['features']} features match the map"
        if sure and P is not None and axis is not None:
            # Only along the axis being searched: the other was not touched.
            at = off - float((where["e"] @ np.linalg.inv(P))[axis])
            said += f", which puts it at {at:+.2f}°"
            if abs(at) <= reach + 2 and all(abs(at - x) > size / 2 for x in seen):
                hint = at
                left.sort(key=lambda x: abs(x - at))       # not there: the looks nearest it come next
        say(f"  {off:+.2f}°: no light; {said}")
    return None


def scan_steps(dec_axis, overlap=0.7):
    """Motor-axis degrees between looks that leave no gap, whatever the
    camera's angle (8 December 2026: 2° steps with a 0.75 x 1.1° frame left
    most of the ground unseen, and the LED could sit between looks): the
    frame's short side, cut to `overlap`, for Dec; the same sky on the RA
    axis is wider in its degrees by 1/cos(Dec)."""
    cfg = config.hardware()["camera"]
    short = min(cfg["width"], cfg["height"]) / 2 * scale()      # scale() is per half-size pixel
    dec = short * overlap
    return round(dec / max(abs(math.cos(math.radians(dec_axis))), 0.2), 3), round(dec, 3)


def scan(scope, cam, cols=5, rows=5, step=None, exposure=1.0, rate=600.0, say=print, centre=(0.0, 0.0), latitude=None,
         wide=0.0, stop_on_light=False):
    """The owner's raster (7 December 2026: "picture, move dec or ra, another
    picture, move the same thing the same amount ... stitch them together
    side by side"): a grid of cols x rows looks centred on where the tube
    points, `step` degrees of motor axis apart, each reached by one timed
    move per axis from the last (no GoTo, no lead-in), back and forth row by
    row. The page lays every look in its place in the grid by its row and
    column, labelled with its axis offsets and its brightest pixel: nothing
    is matched or guessed, so it is right in the dark too, where a lamp is
    the one bright tile. Ends where the last look was taken."""
    from camera import luminance
    home_ra, home_dec = scope.axes()
    home_ra, home_dec = home_ra + centre[0], home_dec + centre[1]   # --at: centred off where it points
    order = [(c if r % 2 == 0 else cols - 1 - c, r) for r in range(rows) for c in range(cols)]
    # wide: a reconnaissance, looks `wide` frames apart, gaps on purpose: when
    # where the tube points is unknown, find something the person recognises
    # first, then search it closely (8 December 2026, the owner).
    step_ra, step_dec = scan_steps(home_dec, overlap=wide) if wide else \
        scan_steps(home_dec) if step is None else (step, step)
    gap = step_dec > scan_steps(home_dec)[1] / 0.7
    scope.tracking(False)
    tiles, found = {}, []
    say(f"Scan: {cols} x {rows} looks {step_ra:g}° (RA) x {step_dec:g}° (Dec) apart round RA axis {home_ra:.2f}°, "
        f"Dec axis {home_dec:.2f}°, about {(cols - 1) * step_ra:.1f}° x {(rows - 1) * step_dec:.1f}° of axis between "
        "the outer looks" + (f"; wide: {wide:g} frames apart, gaps on purpose" if wide else
                            "; GAPS between looks: a step wider than one frame" if gap else "; no gaps")
        + "; stop the job to stop")
    for n, (c, r) in enumerate(order, 1):
        t0 = time.monotonic()
        d_ra, d_dec = (c - (cols - 1) / 2) * step_ra, ((rows - 1) / 2 - r) * step_dec   # row 0 at the top: Dec +
        if latitude is not None and not scan_ok(home_ra + d_ra, home_dec + d_dec, latitude):
            say(f"  {n}/{cols * rows}: RA {d_ra:+.2f}°, Dec {d_dec:+.2f}°: outside the limits, skipped")
            continue
        _to(scope, home_ra + d_ra, home_dec + d_dec, latitude, rate)
        scope.tracking(False)                 # pulse puts RA tracking back on
        time.sleep(0.3)
        got_ra, got_dec = scope.axes()
        grey = luminance(cam.frame(exposure)[0])
        q = grey[: grey.shape[0] // 4 * 4, : grey.shape[1] // 4 * 4]
        q = q.reshape(q.shape[0] // 4, 4, q.shape[1] // 4, 4).mean(axis=(1, 3))
        peak = float(grey.max())
        found.append({"col": c, "row": r, "ra_off": round(d_ra, 2), "dec_off": round(d_dec, 2),
                      "brightest": round(peak)})
        LOOKS.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(LOOKS / f"{time.strftime('%Y%m%d-%H%M%S')}_{d_ra:.2f}_{d_dec:.2f}_q.npz",
                            look=q.astype(np.float16), bearing=d_ra, height=d_dec, exposure=exposure,
                            ra_axis=got_ra, dec_axis=got_dec)     # where it was, for the map (map_add)
        lo, hi = float(np.percentile(q, 1)), float(np.percentile(q, 99.9))
        tile = Image.fromarray(np.clip((q - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8)).convert("RGB")
        tile = tile.resize((tile.width // 2, tile.height // 2))
        tw, th = tile.size
        tiles[(c, r)] = (tile, d_ra, d_dec, peak)
        sheet = Image.new("RGB", (cols * (tw + 4), rows * (th + 4) + 22))
        draw = ImageDraw.Draw(sheet)
        draw.text((4, 4), f"scan {n}/{cols * rows}: placed by row and column as moved (camera's own way up); "
                          "brightest pixel on each", fill=(255, 200, 0))
        for (cc, rr), (t, a, b, p) in tiles.items():
            x, y = cc * (tw + 4), rr * (th + 4) + 22
            sheet.paste(t, (x, y))
            draw.text((x + 4, y + 4), f"RA {a:+.2f} Dec {b:+.2f}  max {p:.0f}",
                      fill=(255, 80, 80) if p > 4000 else (255, 255, 0))
        SHEET.parent.mkdir(exist_ok=True)
        sheet.save(SHEET, quality=90)
        say(f"  {n}/{cols * rows}: RA {d_ra:+.2f}°, Dec {d_dec:+.2f}°: brightest {peak:.0f} "
            f"({time.monotonic() - t0:.1f} s); axes read {(got_ra - home_ra + 180) % 360 - 180:+.2f}°, {got_dec - home_dec:+.2f}°")
        if stop_on_light:
            at = light_centre(grey)
            if at is not None and abs(at[0] - grey.shape[1] / 2) < grey.shape[1] / 3 \
                    and abs(at[1] - grey.shape[0] / 2) < grey.shape[0] / 3:
                # Stay here: going back to a tile does not land on the same view
                # (8 December 2026: the Dec slack, about 10', lost the LED twice).
                say(f"  the light is in view at ({at[0]:.0f}, {at[1]:.0f}) px: stopped here")
                found[-1]["light"] = [round(float(at[0])), round(float(at[1]))]
                break
    return {"looks": found, "start_axes": [home_ra, home_dec]}


def toward_place(note, axes, d_bearing, d_height, latitude):
    """The axes that aim d_bearing and d_height degrees (by the horizon) from
    where `axes` aim, by Newton's method on altaz."""
    bearing, height = altaz(*axes, latitude)
    want = np.array([bearing + d_bearing, height + d_height])
    x = np.array(axes, float)

    def miss(v):
        b, h = altaz(*v, latitude)
        return np.array([(b - want[0] + 180) % 360 - 180, h - want[1]])
    for _ in range(20):
        m = miss(x)
        if np.hypot(*m) < 0.01:
            break
        jac = np.column_stack([(miss(x + d) - m) / 0.01 for d in (np.array([0.01, 0]), np.array([0, 0.01]))])
        x = x - np.linalg.solve(jac, m)
    return float(x[0]), float(x[1])


def toward(note, axes, way, degrees, latitude):
    """The axis offsets from a landmark's readings of the place `degrees`
    `way` (left, right, up, down) of where the tube points now, as a person
    beside it sees the horizon: the bearing and height moved, then the axes
    that aim there found by Newton's method on altaz from the current ones."""
    bearing, height = altaz(*axes, latitude)
    db, dh = {"left": (-1, 0), "right": (1, 0), "up": (0, 1), "down": (0, -1)}[way]
    want = np.array([bearing + db * degrees / max(math.cos(math.radians(height)), 0.2), height + dh * degrees])
    x = np.array(axes, float)

    def miss(v):
        b, h = altaz(*v, latitude)
        return np.array([(b - want[0] + 180) % 360 - 180, h - want[1]])
    for _ in range(20):
        m = miss(x)
        if np.hypot(*m) < 0.01:
            break
        jac = np.column_stack([(miss(x + d) - m) / 0.01 for d in (np.array([0.01, 0]), np.array([0, 0.01]))])
        x = x - np.linalg.solve(jac, m)
    return round(float(x[0] - note["ra_axis_deg"]), 2), round(float(x[1] - note["dec_axis_deg"]), 2)


def spots(bearing, height, radius=2.0, step=1.0):
    """Bearing and height pairs on a grid round the start, the nearest first,
    out to `radius` each way: `step` apart, but never further than nine
    tenths of the frame (FRAME_DEG) across or up, so neighbours overlap and
    nothing falls between them."""
    wide, tall = covered()
    up = min(step, 0.9 * tall)
    across = min(step, 0.9 * wide) / max(math.cos(math.radians(height)), 0.2)   # less sky when high
    nx = int(radius / min(step, 0.9 * wide) + 1e-9)
    ny = int(radius / up + 1e-9)
    # Row by row, top to bottom, each row left to right: every look is reached
    # moving the same way as its neighbours, so the drives' slack (about 0.15
    # degrees in Dec, 6 December 2026: a 0.3 degree step moved the picture about
    # half that) shifts every look alike instead of each one its own way.
    found = [(x, y) for y in range(ny, -ny - 1, -1) for x in range(-nx, nx + 1)]
    return [(round(bearing + x * across, 2), round(height + y * up, 2)) for x, y in found]


def lead_in(looks, step=1.0):
    """The place to start from before each row's first look, one step to its left
    (and the first a step above), so it too is reached moving right and down."""
    out, last = [], None
    for b, h in looks:
        out.append(last is None or h != last[1] or b < last[0])
        last = (b, h)
    return out


def covered(turn=None):
    """The biggest level box (degrees across, up) that fits inside one look
    turned by the camera's angle: looks spaced by it leave no gaps between
    them. A look turned 25.7 degrees covers a level box of only 0.85 by 0.41
    of its 1.11 by 0.74 (6 December 2026: spaced by the unturned frame, the
    glued mosaic had a black sliver at every corner)."""
    t = math.radians(abs(CAMERA_LEVEL if turn is None else turn))
    c, s = math.cos(t), math.sin(t)
    w, h = FRAME_DEG
    best = (0.0, 0.0, 0.0)
    for k in range(1, 1001):
        x = w * k / 1000
        y = (h - x * s) / c
        if y > 0 and x * c + y * s <= w and x * y > best[0]:
            best = (x * y, x, y)
    return best[1], best[2]


def column(bearing, height, down, step):
    """Straight down from the start, `down` steps no taller than the frame allows."""
    up = min(step, 0.9 * covered()[1])
    return [(bearing, round(height - k * up, 2)) for k in range(down + 1)]


SHEET = config.DATA / "web" / "landmark-search.jpg"


def sheet(looks, thumbs, path=None):
    """Every look so far laid out by bearing (left to right) and height (up),
    all on one stretch so their brightness compares: what the patch looks
    like, rooflines and lit walls, to tell where the search is."""
    path = path or SHEET      # looked up at the call, so a test that moves SHEET is obeyed
    bearings = sorted({b for b, _ in looks})
    heights = sorted({h for _, h in looks}, reverse=True)
    th, tw = thumbs[0].shape
    whole = np.zeros((len(heights) * (th + 4), len(bearings) * (tw + 4)))
    for (b, h), t in zip(looks, thumbs):
        y, x = heights.index(h) * (th + 4), bearings.index(b) * (tw + 4)
        whole[y:y + th, x:x + tw] = t
    lit = np.concatenate([t.ravel() for t in thumbs])
    low, high = np.percentile(lit, 1), np.percentile(lit, 99.9)
    picture = Image.fromarray((np.clip((whole - low) / max(high - low, 1), 0, 1) ** 0.5 * 255).astype(np.uint8))
    draw = ImageDraw.Draw(picture)
    for (b, h) in looks:
        draw.text((bearings.index(b) * (tw + 4) + 4, heights.index(h) * (th + 4) + 2), f"{b:.1f} {h:.1f}", fill=255)
    path.parent.mkdir(exist_ok=True)
    picture.save(path, quality=85)


def _page():
    try:
        from serve import lan_address
        return f"{lan_address()}:8080"
    except Exception:
        return "localhost:8080"


def find(scope, site, bearing, height, cam, radius=2.0, step=1.0, exposure=2.0, brighter=None, down=0, say=print,
         axes=None, level_at=None):
    """Look for a fixed light round a bearing and height, as polaris.py find
    looks for Polaris (3 December 2026: a fixed light, for the Dec
    slack under cloud): a picture at each spot of a spiral, pointed as the
    clearance test points (the person watching), every one laid into the
    mosaic on the 8080 page. The owner judges the mosaic by eye and says
    where to go next (6 December 2026: by day the brightness test stopped
    on a bright patch of sky by a tree); so every place is looked at, and
    the brightness test stops the search only when `brighter` is given.
    Moves nothing further than `radius` from the start.
    axes: (RA axis, Dec axis) of a remembered landmark: the grid is laid out
    round those motor readings and each look reached by the axes, as acquire
    is (7 December 2026: with home set a little off by eye, the sky positions
    crossed the meridian and swung the tube over the pole for a box nearby);
    the offsets stand in for bearing and height."""
    from camera import luminance
    looks = column(bearing, height, down, step) if down else spots(bearing, height, radius, step)   # down: the owner's "nudge down"
    say(f"Looking for a light in up to {len(looks)} places within {radius:g}° of bearing {bearing:g}°, "
        f"{height:g}° up, {step:g}° apart.")
    say(f"Watch the mosaic build: http://{_page()}/{SHEET.name}")   # the owner judges it by eye
    darkest, seen, thumbs = None, [], []
    started = time.strftime("%Y%m%d-%H%M%S")
    starts = lead_in(looks)
    # The scene's turn in the camera, to stand the mosaic level: at the
    # landmark (axes) or the search's middle.
    upright = look_turn(*(level_at or (bearing, height)), config.load()["site"]["latitude"])
    for i, (b, h) in enumerate(looks):
        try:
            if axes:
                if starts[i]:                   # a row's first look reached from its left, as below
                    scope.seek(mount.RA, axes[0] + b - 0.5 * FRAME_DEG[0])
                scope.seek(mount.DEC, axes[1] + h)
                scope.seek(mount.RA, axes[0] + b)
            else:
                if starts[i] and not down:      # a row's first look reached from its left, moving right
                    scope.point(b - 0.5 * FRAME_DEG[0], h + (0.5 * FRAME_DEG[1] if i == 0 else 0), site,
                                clearance_test=True, behind_ok=True)
                scope.point(b, h, site, clearance_test=True, behind_ok=True)
        except interface.Refusal as e:
            # 3 December 2026: the Wi-Fi adapter dropped one answer three times
            # in an hour, each ending the search; one more try, then give up.
            if e.code_name != "HANDSET_NOT_ANSWERING":
                raise
            say(f"  the mount missed an answer ({e}); trying this place again")
            time.sleep(3)
            scope.stop()
            scope.point(b, h, site, clearance_test=True, behind_ok=True)
        mosaic, _ = cam.frame(exposure)
        level = float(np.percentile(luminance(mosaic), 99.5))
        try:                                    # the newest look on the 8080 page; never stops the search
            import snap
            snap.publish(mosaic, kind="landmark search", detail=f"look {i + 1}: bearing {b:.1f}°, {h:.1f}° up",
                         quick=True, mono=True)
        except Exception as e:
            say(f"  (no picture for the page: {e})")
        small = luminance(mosaic)
        small = small[: small.shape[0] // 16 * 16, : small.shape[1] // 16 * 16]
        thumbs.append(small.reshape(small.shape[0] // 16, 16, small.shape[1] // 16, 16).mean(axis=(1, 3)))
        keep_look(b, h, thumbs[-1], exposure)
        # The look itself at a quarter of full size, kept beside the thumbnail so
        # the mosaic can be worked on later from the same pictures, without the mount.
        quarter = luminance(mosaic)
        quarter = quarter[: quarter.shape[0] // 4 * 4, : quarter.shape[1] // 4 * 4]
        np.savez_compressed(LOOKS / f"{time.strftime('%Y%m%d-%H%M%S')}_{b:.2f}_{h:.2f}_q.npz",
                            look=quarter.reshape(quarter.shape[0] // 4, 4, quarter.shape[1] // 4, 4)
                            .mean(axis=(1, 3)).astype(np.float16), bearing=b, height=h, exposure=exposure)
        try:        # the looks so far registered from their own features, level, on the 8080 page
            how, joined = steer_picture(sorted(f for f in LOOKS.glob("*_q.npz") if f.name >= started), SHEET, turn=upright)
            say(f"  page: {'stitched by OpenCV' if how == 'stitched' else 'the looks in a grid, as pointed'}")
        except Exception as e:      # never stops the search: the plain grid instead
            say(f"  (mosaic failed: {e}; the plain grid instead)")
            sheet(looks[: i + 1], thumbs)
        panorama()
        seen.append({"bearing": b, "height": h, "level": round(level, 1)})
        darkest = level if darkest is None else min(darkest, level)
        say(f"  {i + 1:2d}: bearing {b:.1f}°, {h:.1f}° up: brightest {level:.0f}")
        if brighter and i and level >= brighter * darkest:
            say(f"Found: bearing {b:.1f}°, {h:.1f}° up, {level / darkest:.1f} times the darkest. Left pointing there.")
            return {"found": True, "bearing": b, "height": h, "looks": seen}
    say(f"Every place looked at; left at the last. Judge the mosaic: http://{_page()}/{SHEET.name}")
    return {"found": False, "looks": seen}


def lash_leg(leg, way, pulse):
    """One leg of a lash run measured four ways, from the motor's own counts
    (7 December 2026; the single "slack" figure took the first move that
    reached half its due as engagement and left the counts and the
    wrong-way swing out): `dead_moves`, moves before the picture moved a
    tenth of a pulse the asked way; `engaged_move`, the first of three
    running that each moved at least 80% of their counts; `lost_arcsec`, the
    counted motion before that minus what the picture moved the asked way
    (a wrong-way move adds to it); `wrong_way_arcsec`, how far the picture
    went the wrong way before engaging; `ratio`, the picture's motion over the
    counts after engaging. A move whose picture was not matched is
    `unmatched`: before engagement it leaves `lost_arcsec` None (unknown,
    never counted as no movement), with `lost_matched_arcsec` over the matched
    moves only. Engaged means 80-125% of a count of at least half a pulse.
    `residual_arcsec`: counted minus moved after engaging.
    `engagement` (11 December 2026, the catch then let-go): "stable", engaged
    and staying so; "unstable", engaged and then two moves running under half
    their counts; "none", never engaged within the leg, when `lost_arcsec` is
    the motion deficit at the end of the leg and `deficit_only` is true (stable
    engagement not established: not a lost motion, and not a sure bound on one,
    since a later catch-up could recover part of it); "short leg" under 6
    moves, too few to judge. For "unstable", `lost_arcsec` is the shortfall
    before it first engaged, leaving out what was lost after it let go. The
    two-move rule is a screen, not a proof of steady engagement: `ratio` and
    `unmatched` are the checks beside it."""
    seen = [(s["move"], abs(s["counts_arcsec"]), None if s.get("moved_arcsec") is None else s["moved_arcsec"] * way)
            for s in leg]
    dead = next((k for k, (_, _, m) in enumerate(seen) if m is not None and m > 0.1 * pulse), len(seen))
    engaged = None
    for k in range(len(seen) - 2):
        if all(m is not None and c >= 0.5 * pulse and 0.8 * c <= m <= 1.25 * c for _, c, m in seen[k:k + 3]):
            engaged = k
            break
    before = seen[:engaged] if engaged is not None else seen
    matched = sum(c - m for _, c, m in before if m is not None)
    lost = None if any(m is None for _, _, m in before) else matched
    walk, low = 0.0, 0.0
    for _, _, m in before:
        walk += m or 0.0
        low = min(low, walk)
    after = [(c, m) for _, c, m in seen[engaged:] if m is not None] if engaged is not None else []
    state = "short leg" if len(seen) < 6 else "none"
    if engaged is not None:
        weak = [m is not None and m < 0.5 * c for _, c, m in seen[engaged + 3:]]
        state = "unstable" if any(a and b for a, b in zip(weak, weak[1:])) else "stable"
    return {"engagement": state, "deficit_only": engaged is None,
            "dead_moves": dead, "engaged_move": seen[engaged][0] if engaged is not None else None,
            "lost_arcsec": None if lost is None else round(lost, 0), "lost_matched_arcsec": round(matched, 0),
            "residual_arcsec": round(sum(c - m for c, m in after), 0) if after else None,
            "wrong_way_arcsec": round(-low, 1),
            "ratio": round(sum(m for _, m in after) / sum(c for c, _ in after), 3) if after else None,
            "unmatched": sum(m is None for _, _, m in seen),
            "sideways_arcsec": _sideways(leg)}


def _sideways(leg):
    """The furthest the picture went across the Dec line during a leg, from
    where the leg began (None when a picture was missed or the run predates
    across_arcsec)."""
    across = [s.get("across_arcsec") for s in leg]
    if not across or any(a is None for a in across):
        return None
    walk = np.cumsum(across)
    return round(float(np.max(np.abs(walk))), 1)


def lash_return(steps, rounds):
    """Each round's return error: where the picture ended against where the
    motor's counts say it should be, out and back (arcsec, along the line)."""
    out = []
    for r in range(1, rounds + 1):
        leg = [s for s in steps if s["round"] == r]
        if any(s.get("moved_arcsec") is None for s in leg):
            out.append(None)
            continue
        counted = sum(abs(s["counts_arcsec"]) * s["way"] for s in leg)
        moved = sum(s["moved_arcsec"] for s in leg)
        out.append(round(moved - counted, 1))
    return out


def lash_video(folder, run, out, seconds=1.0, quarter=1):
    """A lash run's own frames as a video, unmoved and uncropped (7 December
    2026: the owner judges the wrong-way jumps by eye): a fixed crosshair at
    the first frame's middle, a ring where the scene's feature began, and on
    each frame the move, the motor's count, the measured shift and the
    reading (dead, wrong way, partial, engaged). `quarter`: quarter turns
    anticlockwise that stand the scene upright (the camera sits about 96°
    round on the ADT box), the whole frame turned, nothing else changed.
    Written as H.264, which browsers play."""
    import cv2
    steps = run["steps"]
    names = sorted(p for p in Path(folder).glob("*.npy") if "later" not in p.name)
    first = np.rot90(np.load(names[0]).astype(np.float32), quarter)
    lo, hi = np.percentile(first, (1, 99.5))
    h, w = first.shape
    size = (w // 2 * 2, h // 2 * 2)
    video = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), 1 / seconds, (size[0] // 2, size[1] // 2))
    sum_counts = sum_seen = 0.0
    cx, cy = w // 2, h // 2
    rx = ry = 0.0
    for k, path in enumerate(names):
        raw = np.clip((np.load(path).astype(np.float32) - lo) / max(hi - lo, 1) * 255, 0, 255).astype(np.uint8)
        img = cv2.cvtColor(raw, cv2.COLOR_GRAY2BGR)
        # Where the shift into this frame was measured: each patch drawn where
        # it was in the frame before, its own shift beside it (magenta when
        # the fine match refused it).
        for x, y, pdx, pdy, sure in (steps[k - 1].get("patches") or []) if k else []:
            c = (255, 0, 255) if sure <= 0 else (255, 200, 0)
            cv2.rectangle(img, (x, y), (x + 200, y + 200), c, 3)
            cv2.putText(img, f"{pdx:+.1f},{pdy:+.1f}", (x, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 1.2, c, 3)
        img = np.ascontiguousarray(np.rot90(img, quarter))
        cv2.line(img, (cx - 60, cy), (cx + 60, cy), (0, 0, 255), 2)
        cv2.line(img, (cx, cy - 60), (cx, cy + 60), (0, 0, 255), 2)
        text = ["start"]
        if k:
            s = steps[k - 1]
            if k > 1 and steps[k - 2]["way"] != s["way"]:
                sum_counts = sum_seen = 0.0
            m = s.get("moved_arcsec")
            sum_counts += abs(s["counts_arcsec"])
            sum_seen += (m or 0.0) * s["way"]
            dx, dy = s["dx_px"], s["dy_px"]
            for _ in range(quarter % 4):        # the shift turned with the picture (rot90: x, y -> y, -x)
                dx, dy = dy, -dx
            rx, ry = rx + dx, ry + dy
            due = abs(s["counts_arcsec"])
            mine = None if m is None else m * s["way"]
            state = ("not matched" if mine is None else "WRONG WAY" if mine < -3 else "dead" if mine < 0.1 * due
                     else "engaged" if 0.8 * due <= mine <= 1.25 * due else "partial")
            text = [f"frame {k}  t {s.get('shot_s', 0):.1f} s  round {s['round']} {'PLUS' if s['way'] > 0 else 'MINUS'}"
                    f" move {s['move']}",
                    f"motor {s['counts_arcsec']:+.0f}\"  since turn {sum_counts:.0f}\"",
                    f"seen {'?' if mine is None else f'{mine:+.1f}'}\" asked way  since turn {sum_seen:+.0f}\"",
                    f"match {s['sure']}  a second later {s.get('later_dx_px', 0):+.1f},{s.get('later_dy_px', 0):+.1f} px",
                    f"patches {s.get('patch_dx_px', 0):+.1f},{s.get('patch_dy_px', 0):+.1f} px, "
                    f"spread {s.get('patch_spread_px')} px",
                    state]
            colour = (0, 0, 255) if state == "WRONG WAY" else (0, 255, 255)
        else:
            colour = (0, 255, 255)
        cv2.circle(img, (int(cx + rx), int(cy + ry)), 30, (0, 255, 0), 3)     # the start's middle, where it is now
        for i, line in enumerate(text):
            cv2.putText(img, line, (20, 60 + 55 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.6, (0, 0, 0), 8)
            cv2.putText(img, line, (20, 60 + 55 * i), cv2.FONT_HERSHEY_SIMPLEX, 1.6, colour, 3)
        video.write(cv2.resize(img[: size[1], : size[0]], (size[0] // 2, size[1] // 2)))
    video.release()
    import subprocess
    plain = Path(out).with_suffix(".h264.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(out), "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(plain)], check=True)
    plain.replace(out)
    return out


def hold(scope, cam, sizes, way=1, loops=0, preload=900.0, rate=120.0, watch_s=30.0, say=print):
    """Stop part way through the slack and watch (DEC-M01), and go out and
    back inside it (DEC-M02) (7 December 2026, docs/dec-investigation.md).
    For each size in `sizes` (arcsec; 0 is the control): load the drive
    `way` (Dec motor plus 1, minus -1) by going `preload` the other way and
    back to the start's count, so every trial begins engaged in the same
    state at the same place; then one move of `size` against it, the motor
    stopped, and the light's place every couple of seconds for `watch_s`.
    With `loops`, then `size` back and out again `loops` times, the place
    after each, to see whether the same count gives the same place. Places
    are along the line the engaged moves carry the light, in arcsec, from
    where it stood engaged. Kept as it goes in cache/dec-lash/."""
    from camera import luminance
    per_px = scale() * 3600
    scope.tracking(False)
    scope.dec_creep(0)
    start = scope.axes()[1]

    def to(counts_deg):            # the Dec motor to a count, in moves of at most 10 s
        for _ in range(20):
            d = (counts_deg - scope.axes()[1]) * 3600
            if abs(d) < 3:
                return
            scope.pulse(mount.DEC, math.copysign(rate, d), abs(d) / rate, creep=0.0, most=rate)

    first, exposure, _ = exposed(cam)
    h, w = first.shape
    if track_light(first, (w / 2, h / 2), max(h, w)) is None:
        raise interface.Refusal("NO_STARS", "No single light in view to watch.")

    def look():
        frame = luminance(cam.frame(exposure)[0])
        got = track_light(frame, (w / 2, h / 2), max(h, w))
        return (got[0], got[1]) if got else None

    # The line the light moves along, and its scale, from engaged moves.
    to(start - way * preload / 3600)
    to(start)
    a = look()
    to(start + way * 240 / 3600)
    b = look()
    if not (a and b) or math.hypot(b[0] - a[0], b[1] - a[1]) * per_px < 120:
        raise interface.Refusal("NO_STARS", "The light did not follow 240\" of engaged movement: is it in view?")
    unit = np.array([b[0] - a[0], b[1] - a[1]]) / math.hypot(b[0] - a[0], b[1] - a[1])
    say(f"Engaged {'plus' if way > 0 else 'minus'}: 240\" moved the light {math.hypot(b[0]-a[0], b[1]-a[1]) * per_px:.0f}\". "
        f"Sizes {sizes}, watch {watch_s:g} s, loops {loops}.")
    keep = LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-hold.jsonl"
    LASH.mkdir(parents=True, exist_ok=True)
    trials = []
    for size in sizes:
        to(start - way * preload / 3600)
        scope.pulse(mount.DEC, way * rate, preload / rate, creep=0.0, most=rate)   # ends moving the loaded way: no correction back
        time.sleep(2)
        base = look()
        if base is None:
            raise interface.Refusal("NO_STARS", "Lost the light before a trial.")
        along = lambda p: None if p is None else round(float(np.dot(np.subtract(p, base), unit)) * per_px, 1)
        t0 = time.monotonic()
        if size:
            to(start - way * size / 3600)
        watch = []
        while time.monotonic() - t0 < watch_s + size / rate:
            watch.append([round(time.monotonic() - t0, 1), along(look())])
        loop = []
        for _ in range(loops):
            to(start)
            time.sleep(2)
            back = along(look())
            to(start - way * size / 3600)
            time.sleep(2)
            loop.append([back, along(look())])
        trial = {"way": way, "size_arcsec": size, "watch": watch, "loops": loop,
                 "counts_off_arcsec": round((scope.axes()[1] - start) * 3600, 1)}
        trials.append(trial)
        with open(keep, "a", encoding="utf-8") as f:
            f.write(json.dumps(trial) + "\n")
        seen = [p for _, p in watch if p is not None]
        say(f"  {size:>4g}\" against: at the stop {seen[0] if seen else None}\", after {watch_s:g} s "
            f"{seen[-1] if seen else None}\" (min {min(seen) if seen else None}, max {max(seen) if seen else None})"
            + (f"; loops back/out {loop}" if loop else ""))
    to(start)
    return {"trials": trials, "kept": str(keep)}


def methods(scope, cam, way=1, size=720.0, step=60.0, repeat=2, preload=900.0, rate=120.0, say=print, fixed=None, stepped=False):
    """DEC-M08 (7 December 2026): the same reversal of `size` driven three
    ways, interleaved `repeat` times: one continuous move; `size/step` moves
    with almost no pause (0.2 s); the same with the lash run's pauses (3 s).
    The light is followed the whole time in a thread, so a swing during a
    move is seen, not only at the stops; each move's start and stop time
    kept beside it. Each trial loaded `way` from the same count first (as
    hold). Kept in cache/dec-lash/*-methods.jsonl."""
    import threading
    from camera import luminance
    per_px = scale() * 3600
    scope.tracking(False)
    scope.dec_creep(0)
    start = scope.axes()[1]

    def to(counts_deg):
        for _ in range(20):
            d = (counts_deg - scope.axes()[1]) * 3600
            if abs(d) < 3:
                return
            scope.pulse(mount.DEC, math.copysign(rate, d), abs(d) / rate, creep=0.0, most=rate)

    first, exposure, _ = exposed(cam)
    if fixed:                      # DEC-M08 again: short enough for many looks during a move
        exposure = fixed
    h, w = first.shape

    def look():
        frame = luminance(cam.frame(exposure)[0])
        got = track_light(frame, (w / 2, h / 2), max(h, w))
        if got is None and not (LASH / "methods-unfollowed.npy").exists():   # kept to see why (7 Dec: 0.2 s)
            np.save(LASH / "methods-unfollowed.npy", frame.astype(np.float32))
        return (got[0], got[1]) if got else None

    to(start - way * preload / 3600)
    to(start)
    a = look()
    to(start + way * 240 / 3600)
    b = look()
    if not (a and b) or math.hypot(b[0] - a[0], b[1] - a[1]) * per_px < 120:
        raise interface.Refusal("NO_STARS", "The light did not follow 240\" of engaged movement: is it in view?")
    unit = np.array([b[0] - a[0], b[1] - a[1]]) / math.hypot(b[0] - a[0], b[1] - a[1])
    keep = LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-methods.jsonl"
    LASH.mkdir(parents=True, exist_ok=True)
    say(f"Engaged {'plus' if way > 0 else 'minus'}; exposure {exposure:g} s; {size:g}\" against, three ways, x{repeat}.")
    out = []
    for r in range(repeat):
        for method, pause in (("continuous", None), ("steps-quick", 0.2), ("steps-paused", 3.0)):
            to(start - way * preload / 3600)
            if stepped:   # the lash test's way in: moves of `step` with two looks' pause each (7 Dec: 40" against 15")
                for _ in range(int(round(preload / step))):
                    scope.pulse(mount.DEC, way * rate, step / rate, creep=0.0, most=rate)
                    time.sleep(5.0)
            else:
                scope.pulse(mount.DEC, way * rate, preload / rate, creep=0.0, most=rate)   # no correction back (it unloaded the drive)
            time.sleep(2)
            base = look()
            if base is None:
                raise interface.Refusal("NO_STARS", "Lost the light before a trial.")
            seen, moves, done = [], [], threading.Event()
            t0 = time.monotonic()

            def follow():
                while not done.is_set():
                    p = look()
                    seen.append([round(time.monotonic() - t0, 2),
                                 None if p is None else round(float(np.dot(np.subtract(p, base), unit)) * per_px, 1),
                                 # across the Dec line (RA-wise): a swing with a part across
                                 # points at the carrier, the head or flexure, not the worm's turn
                                 None if p is None else round(float(np.dot(np.subtract(p, base),
                                                                           [-unit[1], unit[0]])) * per_px, 1)])
            watcher = threading.Thread(target=follow, daemon=True)
            watcher.start()
            time.sleep(1.5)
            if pause is None:
                s = time.monotonic() - t0
                scope.pulse(mount.DEC, -way * rate, size / rate, creep=0.0, most=rate)
                moves.append([round(s, 2), round(time.monotonic() - t0, 2)])
            else:
                for _ in range(int(round(size / step))):
                    s = time.monotonic() - t0
                    scope.pulse(mount.DEC, -way * rate, step / rate, creep=0.0, most=rate)
                    moves.append([round(s, 2), round(time.monotonic() - t0, 2)])
                    time.sleep(pause)
            time.sleep(5)
            done.set()
            watcher.join(10)
            vals = [v for _, v, _ in seen if v is not None]
            across = [c for _, _, c in seen if c is not None]
            trial = {"round": r + 1, "method": method, "way": way, "size_arcsec": size, "moves": moves,
                     "looks": seen, "counts_off_arcsec": round((scope.axes()[1] - start) * 3600, 1)}
            out.append(trial)
            with open(keep, "a", encoding="utf-8") as f:
                f.write(json.dumps(trial) + "\n")
            say(f"  {r + 1} {method:12s}: {len(vals)} looks; most wrong way {max(vals + [0]):+.1f}\", "
                f"end {vals[-1] if vals else None}\"; across {min(across + [0]):+.1f} to {max(across + [0]):+.1f}\"")
    to(start)
    return {"trials": out, "kept": str(keep)}


def lash(scope, cam, pulses=12, pulse=60.0, rounds=2, settle=1.0, say=print, fast=None, axis=None, light=False, lead_in=True):
    """The Dec drive's slack on a fixed light (3 December 2026, under cloud):
    tracking off, so only the tube moves the picture; `pulses` Dec moves of
    `pulse` arcseconds one way, as many the other, `rounds` times. After each
    the picture's shift from the frame before (shift_between) and the Dec
    motor counts. The shifts are laid along the line they mostly follow,
    whatever the camera's angle, signed so the first way is plus. The moves
    sent after a reversal before the picture follows are the slack. Kept in
    cache/dec-lash/. Never moves further than pulses x pulse from where it
    began, and ends near there."""
    from camera import luminance
    # fast: the Dec motor at that rate (one of mount.SLACK_TEST_RATES), as
    # dectest --rate does on stars, for the light when the sky is clouded
    # (6 December 2026); each move at least 0.25 s.
    rate = min(fast, max(mount.SLACK_TEST_RATES)) if fast else min(mount.PULSE_RATE, pulse / 2)
    seconds = max(0.25, pulse / rate)
    per_px = scale() * 3600
    # axis: mount.RA to move the other motor the same way (7 December 2026:
    # the direction RA moves the scene, to split the Dec reversal's jumps
    # into their Dec and across parts). Dec by default.
    axis = mount.DEC if axis is None else axis
    index = 0 if axis == mount.RA else 1
    # mount.pulse puts RA tracking back on after each RA move (7 December
    # 2026: the RA run's "back" moves were swamped by tracking, and it was
    # left on, carrying the tube 3° off the box in 12 minutes): RA is
    # measured with tracking off after every move, and stopped at the end.
    scope.tracking(False)
    scope.dec_creep(0)
    time.sleep(settle)
    last, exposure, _ = exposed(cam)
    h, w = last.shape
    pos = track_light(last, (w / 2, h / 2), max(h, w))   # a lamp anywhere in view by night; None by day: the scene
    if light and not pos:
        # --light: the run is against the lamp or not at all (8 December 2026:
        # a run meant for the LED would have measured an empty grey frame).
        raise interface.Refusal("NO_STARS", "No light in view, and --light asks for one: nothing moved. "
                                "Find it first (landmark.py acquire, then scan).")
    # The light must stay in view through the whole run (7 December 2026: it
    # began 113 px from the edge, left the frame part way, and the run went
    # on measuring nothing): refused before the first move when it is nearer
    # an edge than the furthest the run can carry it, pulses x pulse.
    if pos:
        need = pulses * pulse / per_px + 20
        # Along the way the moved axis carries the picture, not the
        # nearest edge in any direction: the camera is turned, so a Dec run
        # walks the light mostly sideways (8 December 2026: the nearest-edge
        # test asked for the LED within 74 px of the middle, which the 10'
        # slack never lands on).
        try:
            u = axes_px()[0 if axis == mount.RA else 1]       # rows RA, Dec: the scene's (x, y) a degree
            u = u / np.hypot(*u)
            # plus first, then as many back: the light goes out along +u and
            # returns (short, by the lost motion), never far the other way
            ends = [np.array(pos[:2], float) + need * u]
            edge = min(min(e[0], e[1], w - e[0], h - e[1]) for e in ends) + need
        except (TypeError, IndexError) as why:
            say(f"  (the kept axes mapping could not be used: {why}; the nearest edge instead)")
            edge = min(pos[0], pos[1], w - pos[0], h - pos[1])
        say(f"  the light at ({pos[0]:.0f}, {pos[1]:.0f}) px; room along the run {edge:.0f} px, needs {need:.0f}")
        if edge < need:
            raise interface.Refusal("INVALID_REQUEST", f"The light is {edge:.0f} px from the frame's edge and "
                                    f"{pulses} moves of {pulse:g}\" can carry it {need:.0f} px: centre it, or "
                                    f"fewer moves (--pulses {max(1, int((edge - 20) * per_px // pulse))}).")
    say(f"By {'the light' if pos else 'the scene'}. Exposure {exposure:g} s; {per_px:.2f}\" a pixel; {rounds} rounds of {pulses} moves of {pulse:g}\" "
        f"each way ({rate:g}\"/s for {seconds:g} s).")
    steps = []
    LASH.mkdir(parents=True, exist_ok=True)
    (LASH / "running.jsonl").unlink(missing_ok=True)
    # Every picture kept, with its time and the motor's count, and a second
    # picture a second later to show whether the first was already settled
    # or stale (7 December 2026: no frames were kept, so the reported
    # wrong-way jumps could not be checked by eye).
    frames = LASH / f"frames-{time.strftime('%Y%m%d-%H%M%S')}"
    frames.mkdir()
    t0 = time.monotonic()
    np.save(frames / "0000-start.npy", last.astype(np.float16))
    unseen = 0      # pictures in a row where the light, or the scene, was not followed
    for r in range(rounds):
        for way in (1, -1):
            for k in range(1, pulses + 1):
                counts = scope.axes()[index]
                scope.pulse(axis, way * rate, seconds, creep=0.0, most=rate if fast else mount.PULSE_RATE)
                if axis == mount.RA:
                    scope.tracking(False)
                sent_t = time.monotonic() - t0
                time.sleep(settle)
                shot_t = time.monotonic() - t0
                mosaic, _ = cam.frame(exposure)
                now = luminance(mosaic)
                counts_at_shot = scope.axes()[index]
                time.sleep(1.0)
                again = luminance(cam.frame(exposure)[0])
                n = len(steps) + 1
                np.save(frames / f"{n:04d}-r{r + 1}{'p' if way > 0 else 'm'}{k:02d}.npy", now.astype(np.float16))
                np.save(frames / f"{n:04d}-r{r + 1}{'p' if way > 0 else 'm'}{k:02d}-later.npy", again.astype(np.float16))
                # Reach: as far as the motor turned (the tube may not have
                # followed it: inside the slack it stays put), and a margin.
                moved = abs(scope.axes()[index] - counts) * 3600
                reach = moved / per_px * 1.3 + 10
                got = track_light(now, pos[:2], reach) if pos else None
                if got is not None:
                    dx, dy, sure = got[0] - pos[0], got[1] - pos[1], 100.0
                    pos = got
                else:
                    dx, dy, sure = shift_near(last, now, reach)
                # The second look and the patches are worked out after the
                # run from the kept frames (13 December 2026: 5 s of each
                # 12 s move went on them, and nothing during the run reads them).
                steps.append({"round": r + 1, "way": way, "move": k, "dx_px": dx, "dy_px": dy, "reach_px": reach,
                              "sure": round(sure, 1), "dx_exact": round(dx, 2), "dy_exact": round(dy, 2),
                              "counts_arcsec": round((scope.axes()[index] - counts) * 3600, 1),
                              "sent_s": round(sent_t, 2), "shot_s": round(shot_t, 2), "counts_deg": counts_at_shot})
                last = now
                step = steps[-1]
                say(f"  {len(steps)}/{rounds * 2 * pulses} round {r + 1} {'plus ' if way > 0 else 'minus'} "
                    f"move {k}: motor {step['counts_arcsec']:+.0f}\", picture "
                    f"{step['dx_px']:+.1f},{step['dy_px']:+.1f} px "
                    f"({'matched' if sure >= SURE else 'NOT matched'})")
                with open(LASH / "running.jsonl", "a", encoding="utf-8") as kept:
                    kept.write(json.dumps(step) + "\n")   # kept as it comes, for an interrupted run
                # Two pictures in a row not followed: the measurement is lost,
                # so stop moving rather than collect a run of nothing; what
                # was taken is kept, marked failed (7 December 2026).
                unseen = unseen + 1 if (pos and got is None) or sure < SURE else 0
                if unseen >= 2:
                    records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-failed.json",
                                  {"steps": steps, "stopped": "lost", "frames": str(frames)}, indent=None)
                    raise interface.Refusal("NO_STARS", f"Lost the {'light' if pos else 'scene'} for two pictures "
                                            f"running at move {len(steps)}: stopped there. The frames are in "
                                            f"{frames}: look where it went before anything else.")
                # The first leg only takes up the slack before the first
                # measured reversal: it ends once three moves in a row follow
                # (13 December 2026, about 1.5 minutes a test). Every
                # measured leg keeps all its moves, so results compare with
                # the earlier ones.
                if r == 0 and way > 0 and lead_in:
                    follows = [abs(np.hypot(s["dx_px"], s["dy_px"]) * per_px) > pulse / 2 and s["sure"] >= SURE
                               for s in steps[-3:]]
                    if len(follows) == 3 and all(follows):
                        say(f"  following for three moves: the first leg ends at move {k}")
                        break
    # The line the picture moves along, from every believed shift, each
    # turned to point the first way.
    say("Working out the second looks and the patches from the kept frames")
    before = np.load(frames / "0000-start.npy").astype(np.float32)
    for n, s in enumerate(steps, 1):
        stem = f"{n:04d}-r{s['round']}{'p' if s['way'] > 0 else 'm'}{s['move']:02d}"
        now = np.load(frames / f"{stem}.npy").astype(np.float32)
        late = shift_near(now, np.load(frames / f"{stem}-later.npy").astype(np.float32), 20)
        pdx, pdy, psure, spread, patches = shift_patches(before, now, s.pop("reach_px"))
        s.update({"patch_dx_px": round(pdx, 2), "patch_dy_px": round(pdy, 2), "patch_sure": round(psure, 1),
                  "patch_spread_px": spread,
                  "patches": [[x, y, round(a, 2), round(b, 2), round(c, 1)] for x, y, a, b, c in patches],
                  "later_dx_px": round(late[0], 2), "later_dy_px": round(late[1], 2), "later_sure": round(late[2], 1)})
        before = now
    good = [s for s in steps if s["sure"] >= SURE and (s["dx_px"] or s["dy_px"])]
    if len(good) < 4:
        LASH.mkdir(parents=True, exist_ok=True)
        records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-failed.json", {"steps": steps}, indent=None)
        raise interface.Refusal("NO_STARS", "The light was not followed from frame to frame "
                                "(too few matched pictures that moved): is it in view and steady?")
    xy = np.array([[s["dx_px"], s["dy_px"]] for s in good]) * np.array([[s["way"]] for s in good])
    line = np.linalg.svd(xy, full_matrices=False)[2][0]
    if np.dot(xy.sum(0), line) < 0:
        line = -line
    for s in steps:
        s["moved_arcsec"] = (round(float(np.dot([s["dx_px"], s["dy_px"]], line)) * per_px, 1)
                             if s["sure"] >= SURE else None)
        # Across the line: the picture moving sideways to the Dec motion
        # (8 December 2026: the slack's small moves leave the line).
        s["across_arcsec"] = (round(float(line[0] * s["dy_px"] - line[1] * s["dx_px"]) * per_px, 1)
                              if s["sure"] >= SURE else None)
    legs = []
    for r in range(rounds):
        for way in (1, -1):
            leg = [s for s in steps if s["round"] == r + 1 and s["way"] == way]
            seen = [s for s in leg if s["moved_arcsec"] is not None]
            follows = [s for s in seen if s["moved_arcsec"] * way > pulse / 2]
            first = follows[0]["move"] if follows else None
            slack = (first - 1) * pulse if first else None
            moving = [s["moved_arcsec"] * way for s in seen if first and s["move"] > first]
            legs.append({"round": r + 1, "way": "plus" if way > 0 else "minus", "first_followed": first,
                         "slack_arcsec": slack, **lash_leg(leg, way, pulse),
                         "per_move_arcsec": round(float(np.mean(moving)), 1) if moving else None,
                         "counts_per_move_arcsec": round(float(np.mean([abs(s["counts_arcsec"]) for s in leg])), 1)})
            say(f"  round {r + 1} {'plus ' if way > 0 else 'minus'}: "
                + (f"{legs[-1]['per_move_arcsec']}\" a move for {pulse:g}\" sent once moving"
                   if first else f"the picture never followed in {len(leg)} moves")
                + f" (counts {legs[-1]['counts_per_move_arcsec']}\" a move; "
                f"{len(seen)} of {len(leg)} pictures matched); lost {legs[-1]['lost_arcsec']}\" counted, "
                f"engaged from move {legs[-1]['engaged_move']} ({legs[-1]['engagement']}"
                + ("; never engaged: the deficit at the end of the leg, not a lost motion" if legs[-1]['deficit_only'] else "")
                + f"), wrong way {legs[-1]['wrong_way_arcsec']}\"")
    result = {"pulse_arcsec": pulse, "pulses": pulses, "rounds": rounds, "exposure_s": exposure,
              "arcsec_per_px": round(per_px, 3), "legs": legs, "return_arcsec": lash_return(steps, rounds),
              "steps": steps, "when": time.time()}
    LASH.mkdir(parents=True, exist_ok=True)
    records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}.json", result, indent=None)
    return result


# The small-pulse test (15 December 2026; docs/dec-investigation.md, 14
# December, "Next" 0): Dec pulsed one way only, in the pulses guiding really
# sent (1,710: median 0.37 s, 8 in 10 between 0.27 and 0.78 s), at guiding's
# own gaps. "nov10" is 10 November's cycle: 45 s still, then 6 pulses of
# 0.7 s 4 s apart; "steady" a 0.37 s pulse every 10 s.
ONEWAY_PATTERNS = {"nov10": {"still": 45.0, "burst": 6, "pulse": 0.7, "gap": 4.0},
                   "steady": {"still": 0.0, "burst": 1, "pulse": 0.37, "gap": 10.0}}


def oneway_schedule(pattern="nov10", cycles=10, look_every=5.0, tail=60.0):
    """The timeline, in seconds from its start: ("pulse", t, seconds, cycle)
    and ("look", t, None, cycle), in time order. Each cycle is its still,
    then its burst. A look 1.2 s after each pulse begins, one every
    `look_every` s through each still, and through `tail` s of stillness
    after the last pulse (counted as cycle cycles + 1)."""
    p = ONEWAY_PATTERNS[pattern]
    events, t = [], 0.0
    for c in range(1, cycles + 1):
        n = 0
        while n * look_every < p["still"]:
            events.append(("look", t + n * look_every, None, c))
            n += 1
        t += p["still"]
        for _ in range(p["burst"]):
            events.append(("pulse", t, p["pulse"], c))
            events.append(("look", t + p["pulse"] + 0.5, None, c))
            t += p["gap"]
    n = 0
    while n * look_every < tail:
        events.append(("look", t + n * look_every, None, cycles + 1))
        n += 1
    return sorted(events, key=lambda e: (e[1], e[0] == "look"))


def _guide_rate():
    import guider
    return guider.GUIDE_RATE


def oneway_summary(rows, pattern):
    """Asked for against moved, from a run's rows (each with "kind",
    "cycle", and "asked_arcsec" and "seen_arcsec" added up from the start).
    Each cycle: what its pulses asked, what was seen by its last pulse's
    picture (on time), what by the end of the still after it (late), and the
    biggest single step between pictures (a staircase sticks, a straight
    line follows)."""
    seen = [r for r in rows if r.get("seen_arcsec") is not None]
    cycles = []
    for c in sorted({r["cycle"] for r in rows}):
        mine = [r for r in seen if r["cycle"] == c]
        pulsed = [r for r in mine if r["kind"] == "after-pulse"]
        if not pulsed:
            continue
        before = [r for r in seen if r["cycle"] < c]
        start = before[-1] if before else {"asked_arcsec": 0.0, "seen_arcsec": 0.0}
        after = [r for r in seen if r["cycle"] == c + 1 and r["kind"] == "look"]
        late = after[-1] if after else pulsed[-1]
        steps = [b["seen_arcsec"] - a["seen_arcsec"] for a, b in zip([start] + mine, mine)]
        cycles.append({"cycle": c, "asked_arcsec": round(pulsed[-1]["asked_arcsec"] - start["asked_arcsec"], 1),
                       "on_time_arcsec": round(pulsed[-1]["seen_arcsec"] - start["seen_arcsec"], 1),
                       "by_end_of_still_arcsec": round(late["seen_arcsec"] - start["seen_arcsec"], 1),
                       "biggest_step_arcsec": round(max(steps, key=abs), 1)})
    asked = seen[-1]["asked_arcsec"] if seen else 0.0
    given = seen[-1]["seen_arcsec"] if seen else 0.0
    steps = [b["seen_arcsec"] - a["seen_arcsec"] for a, b in zip(seen, seen[1:])]
    big = 3 * ONEWAY_PATTERNS[pattern]["pulse"] * _guide_rate()
    return {"asked_arcsec": round(asked, 1), "given_arcsec": round(given, 1),
            "given_share": round(given / asked, 2) if asked else None,
            "biggest_step_arcsec": round(max(steps, key=abs), 1) if steps else None,
            "steps_over_3_pulses": sum(abs(s) > big for s in steps), "cycles": cycles}


def oneway_plot(rows, path, title):
    """Asked for (grey) and moved (black), added up, against time, and the
    Dec motor's count (blue). Kept beside the run's record."""
    w, h, m = 1000, 500, 50
    pts = [r for r in rows if r.get("seen_arcsec") is not None]
    if not pts:
        return None
    tmax = max(r["t"] for r in rows) or 1.0
    vals = ([r["asked_arcsec"] for r in rows] + [r["seen_arcsec"] for r in pts]
            + [r["counts_arcsec"] for r in rows] + [0.0])
    lo, hi = min(vals), max(vals)
    hi = hi if hi > lo else lo + 1

    def xy(t, v):
        return m + (w - 2 * m) * t / tmax, h - m - (h - 2 * m) * (v - lo) / (hi - lo)
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([m, m, w - m, h - m], outline="black")
    for key, colour, rs in (("asked_arcsec", (160, 160, 160), rows), ("counts_arcsec", (40, 90, 220), rows),
                            ("seen_arcsec", (0, 0, 0), pts)):
        line = [xy(r["t"], r[key]) for r in rs]
        if len(line) > 1:
            d.line(line, fill=colour, width=2)
    d.text((m, 10), f"{title}   grey: asked  black: moved  blue: motor count   "
                    f"{lo:.0f} to {hi:.0f}\", 0 to {tmax:.0f} s", fill="black")
    img.save(path)
    return str(path)


def oneway(scope, cam, way=1, pattern="nov10", cycles=10, leg=8, tail=60.0, look_every=5.0, follow_at=30.0,
           run_up=20, say=print):
    """Dec pulsed one way only on the fixed light, tracking off. The slack
    is taken up first by 60" moves the same way until three in a row move
    the light; then the pattern's guide-rate pulses (sent as MountPulses
    sends them, by the mount's own link), a picture after each and through
    the stills; then `tail` s with no pulses; then a leg of `leg` 60" moves
    the same way. Each picture: the motion asked for (pulses x the guide
    rate), the motor's count and the light's motion along the Dec line, all
    added up from the end of the run-up and signed so the asked way is
    plus. Kept as it goes in cache/dec-lash/ (the rows, and a crop round
    the light each picture), with a plot at the end. Never reverses: it ends
    the run-up, the pattern and the leg from where it began."""
    from camera import luminance
    guide = _guide_rate()
    rate = min(mount.PULSE_RATE, 30.0)
    per_px = scale() * 3600
    events = oneway_schedule(pattern, cycles, look_every, tail)
    asked_total = sum(e[2] for e in events if e[0] == "pulse") * guide
    scope.tracking(False)
    scope.dec_creep(0)
    time.sleep(1.0)
    last, exposure, _ = exposed(cam)
    h, w = last.shape
    pos = track_light(last, (w / 2, h / 2), max(h, w))
    if not pos:
        raise interface.Refusal("NO_STARS", "No light in view: nothing moved. Find it first (landmark.py acquire).")
    # Room: the run-up's three following moves, the pattern and the leg, all
    # one way, along the Dec axis as the kept mapping has it.
    need = (3 * 60.0 + asked_total + leg * 60.0) / per_px + 20
    try:
        u = axes_px()[1]
        u = way * u / np.hypot(*u)
        end = np.array(pos[:2], float) + need * u
        edge = min(end[0], end[1], w - end[0], h - end[1]) + need
    except (TypeError, IndexError) as why:
        say(f"  (the kept axes mapping could not be used: {why}; the nearest edge instead)")
        edge = min(pos[0], pos[1], w - pos[0], h - pos[1])
    say(f"  the light at ({pos[0]:.0f}, {pos[1]:.0f}) px; room along the run {edge:.0f} px, needs {need:.0f}")
    if edge < need:
        raise interface.Refusal("INVALID_REQUEST", f"The light is {edge:.0f} px from the frame's edge the way the "
                                f"run goes, and it needs {need:.0f}: centre it, or a shorter run (--cycles, --leg 0).")
    stamp = time.strftime("%Y%m%d-%H%M%S")
    LASH.mkdir(parents=True, exist_ok=True)
    keep = LASH / f"{stamp}-oneway.jsonl"
    crops = LASH / f"frames-{stamp}-oneway"
    crops.mkdir()
    name = "plus" if way > 0 else "minus"
    say(f"Dec motor {name} only. Exposure {exposure:g} s; {per_px:.2f}\" a pixel; {pattern} x {cycles}: "
        f"{asked_total:.0f}\" asked at {guide:g}\"/s over {events[-1][1] / 60:.0f} min, the last {tail:g} s still; "
        f"then {leg} x 60\".")
    t0 = time.monotonic()
    rows = []
    state = {"lost": 0, "n": 0}

    def look(kind, cycle, asked, counts0, origin, line):
        nonlocal pos
        now = luminance(cam.frame(exposure)[0])
        counts = (scope.axes()[1] - counts0) * 3600 * way
        reach = max(abs(counts - (rows[-1]["counts_arcsec"] if rows else 0.0)), 60.0) / per_px * 1.5 + 15
        got = track_light(now, pos[:2], reach)
        state["n"] += 1
        x, y = int(pos[0]), int(pos[1])
        np.save(crops / f"{state['n']:04d}.npy",
                now[max(0, y - 100):y + 100, max(0, x - 100):x + 100].astype(np.float16))
        row = {"n": state["n"], "t": round(time.monotonic() - t0, 2), "kind": kind, "cycle": cycle,
               "asked_arcsec": round(asked, 2), "counts_arcsec": round(counts, 1), "seen_arcsec": None,
               "across_arcsec": None, "x_px": None, "y_px": None}
        if got is not None:
            pos = got
            state["lost"] = 0
            if origin is not None:
                d = np.array(got[:2]) - origin
                row.update({"seen_arcsec": round(float(d @ line) * per_px, 1),
                            "across_arcsec": round(float(line[0] * d[1] - line[1] * d[0]) * per_px, 1)})
            row.update({"x_px": round(got[0], 2), "y_px": round(got[1], 2)})
        else:
            state["lost"] += 1
        rows.append(row)
        with open(keep, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")      # kept as it comes, for an interrupted run
        if state["lost"] >= 2:
            raise interface.Refusal("NO_STARS", f"Lost the light for two pictures running at picture {state['n']}: "
                                    f"stopped there. Kept: {keep}.")
        return row

    # The run-up: 60" moves the asked way until three in a row each move the
    # light over follow_at (30" unless asked; at most run_up moves, 20 unless
    # asked). On 17 December minus took 13 moves to pass 30" and was still
    # rising (32, 37, 42" a 60" move): --follow 50 waits for full moves.
    counts0 = scope.axes()[1]
    start = np.array(pos[:2], float)
    shifts, follow = [], 0
    for k in range(1, run_up + 1):
        before = np.array(pos[:2], float)
        scope.pulse(mount.DEC, way * rate, 60.0 / rate, creep=0.0, most=mount.PULSE_RATE)
        time.sleep(1.0)
        r = look("run-up", 0, 0.0, counts0, None, None)
        moved = np.array(pos[:2], float) - before
        shifts.append(moved)
        follow = follow + 1 if r["x_px"] is not None and np.hypot(*moved) * per_px > follow_at else 0
        say(f"  run-up {k}: the light moved {np.hypot(*moved) * per_px:.0f}\" (motor {r['counts_arcsec']:+.0f}\")")
        if follow >= 3:
            break
    else:
        raise interface.Refusal("NO_STARS", f"{run_up} run-up moves and the light never followed three in a row: "
                                f"stopped. Kept: {keep}.")
    # The Dec line, the way it went: from the three moves that followed.
    line = np.sum(shifts[-3:], axis=0)
    line = line / np.hypot(*line)
    say(f"  following: the run-up ended after {k} moves, the light "
        f"{np.hypot(*(np.array(pos[:2]) - start)) * per_px:.0f}\" from where it began")
    time.sleep(2.0)
    origin = np.array(pos[:2], float)
    counts0 = scope.axes()[1]
    asked = 0.0
    t0 = time.monotonic()
    for kind, t, seconds, cycle in events:
        time.sleep(max(0.0, t - (time.monotonic() - t0)))
        if kind == "pulse":
            scope.pulse(mount.DEC, way * guide, seconds, creep=0.0)
            asked += seconds * guide
            continue
        fresh = not rows or rows[-1]["asked_arcsec"] < round(asked, 2)
        r = look("after-pulse" if fresh and asked else "look", cycle, asked, counts0, origin, line)
        if r["kind"] == "after-pulse" or r["n"] % 10 == 0:
            say(f"  {r['t']:6.1f} s cycle {cycle}: asked {asked:6.1f}\", moved "
                + ("lost" if r["seen_arcsec"] is None else f"{r['seen_arcsec']:6.1f}\"")
                + f", motor {r['counts_arcsec']:6.1f}\"")
    summary = oneway_summary([r for r in rows if r["kind"] != "run-up"], pattern)
    say(f"Pattern: asked {summary['asked_arcsec']}\", moved {summary['given_arcsec']}\" "
        f"(share {summary['given_share']}); biggest step between pictures {summary['biggest_step_arcsec']}\"")
    for c in summary["cycles"]:
        say(f"  cycle {c['cycle']}: asked {c['asked_arcsec']}\", moved by its last pulse {c['on_time_arcsec']}\", "
            f"by the end of the still after {c['by_end_of_still_arcsec']}\", biggest step {c['biggest_step_arcsec']}\"")
    # The 60" leg beside it, the same way.
    legs = []
    for _ in range(leg):
        was = rows[-1]["seen_arcsec"]
        scope.pulse(mount.DEC, way * rate, 60.0 / rate, creep=0.0, most=mount.PULSE_RATE)
        asked += 60.0
        time.sleep(1.0)
        r = look("leg", cycles + 2, asked, counts0, origin, line)
        if was is not None and r["seen_arcsec"] is not None:
            legs.append(r["seen_arcsec"] - was)
    if legs:
        say(f"  60\" leg: {np.mean(legs):.1f}\" a move ({', '.join(f'{v:.0f}' for v in legs)})")
    plot = oneway_plot([r for r in rows if r["kind"] != "run-up"], LASH / f"{stamp}-oneway.png",
                       f"Dec {name}, {pattern} x {cycles}, {time.strftime('%d %b %Y %H:%M')}")
    result = {"way": name, "pattern": pattern, "cycles": cycles, "guide_rate": guide, "exposure_s": exposure,
              "arcsec_per_px": round(per_px, 3), "run_up_moves": k, "line": [round(float(v), 4) for v in line],
              "summary": summary, "leg_arcsec": [round(v, 1) for v in legs],
              "leg_mean_arcsec": round(float(np.mean(legs)), 1) if legs else None,
              "rows": rows, "plot": plot, "frames": str(crops), "when": time.time()}
    records.write(LASH / f"{stamp}-oneway.json", result, indent=None)
    if plot:
        say(f"Plot: {plot}")
    return result


def sharpness(lum, whole=False):
    """How sharp the middle of a daytime view is: the spread of its fine
    detail (a Laplacian of the lightly smoothed middle half), divided by its
    brightness (which does not undo a light coming on: sharpen looks twice for
    that). `whole`: the average over a 4 x 4 grid of the whole picture
    instead, so a scene with things near and far focuses where most of it is
    sharp, not on whatever sits in the middle (9 December 2026, the owner:
    "it should probably average"). The average is of the logs: a part with
    nothing in it adds only its steady grain, and one bright part does not
    drown the rest. It was the median until 12 December 2026, when a pipe in
    4 of the 16 parts came sharp (8 to 26) and the median stayed at 7.4."""
    from scipy.ndimage import gaussian_filter, laplace

    def score(part):
        part = part.astype(np.float64)
        return float(np.var(laplace(gaussian_filter(part, 1.0))) / max(part.mean(), 1.0) ** 2 * 1e6)
    h, w = lum.shape
    if whole:
        parts = [score(lum[i * h // 4:(i + 1) * h // 4, j * w // 4:(j + 1) * w // 4])
                 for i in range(4) for j in range(4)]
        return float(np.exp(np.mean(np.log(np.maximum(parts, 1e-9)))))
    return score(lum[h // 4:3 * h // 4, w // 4:3 * w // 4])


REPEATS = 0.15  # two looks at one place, both arrived at upward, agree within this; more and the scene changed
FLAT = 0.03     # both first steps within 3% of where it began: nothing for the climb to follow


def light_width(lum, near):
    """How wide the light at `near` is, in pixels of `lum`: the spread of its
    brightness about its own middle, ring or dot. Small is in focus."""
    r = 160
    x0, y0 = max(0, int(near[0]) - r), max(0, int(near[1]) - r)
    cut = lum[y0:int(near[1]) + r, x0:int(near[0]) + r].astype(float)
    back = np.median(cut)
    noise = 1.4826 * np.median(np.abs(cut - back)) + 1e-9
    w = np.where(cut - back > max(5 * noise, 0.1 * (cut.max() - back)), cut - back, 0.0)
    if w.sum() <= 0:
        return None
    yy, xx = np.mgrid[0:cut.shape[0], 0:cut.shape[1]]
    mx, my = (xx * w).sum() / w.sum(), (yy * w).sum() / w.sum()
    return float(2 * np.sqrt((((xx - mx) ** 2 + (yy - my) ** 2) * w).sum() / w.sum()))


def nudge(cam, span=1000, step=100, whole=False, say=print, keep=True):
    """Focus that is already near, refined as a camera does it (12 December
    2026, the owner): a step, a look, on while it improves, back when it
    stops, then the same in quarter steps. With one light in view the light's
    own width is judged, on an exposure short enough not to burn it out: that
    evening the scene's sharpness scored the LED in focus below the LED as a
    ring. Without one, the scene's sharpness. Looks that stop changing end
    that way (the best focus, the stop, or nothing to measure), never a
    bigger move. The way back to the best is by what is seen there, not by the
    count, which may have lost steps. Never more than `span` from the start,
    never past a known stop. Kept as sharpen() keeps its runs."""
    import focuser
    from camera import WHITE, luminance
    lum, exposure, _ = exposed(cam)
    near = light_centre(lum)
    if near is None:                # in focus it is too small for light_centre: a clear point near the middle
        point = track_light(lum, (lum.shape[1] / 2, lum.shape[0] / 2), 200)
        near = point and point[:2]
    if near is not None:            # a lamp, not a bright patch of the scene
        x, y = int(near[0]), int(near[1])
        if lum[max(0, y - 160):y + 160, max(0, x - 160):x + 160].max() < 2.5 * np.median(lum):
            near = None
    motor = focuser.Focuser.open(full=False)
    start = focuser.position()["position"]
    limit = focuser.out_limit()
    # A light's width tells in half the step and half the looks a scene needs,
    # so little is pushed against a stop nobody has recorded.
    patience, step = (2, step // 2) if near else (4, step)
    readings = []
    frames = LASH / "sharpen-frames" / time.strftime("%Y%m%d-%H%M%S") if keep else None

    def look():
        """The score here, more is better: 1000 over the light's width, or the scene's sharpness."""
        nonlocal exposure
        for _ in range(6):
            mosaic, _ = cam.frame(exposure)
            lum = luminance(mosaic)
            if near is None:
                break
            x, y = int(near[0]), int(near[1])
            top = float(lum[max(0, y - 160):y + 160, max(0, x - 160):x + 160].max()) - float(np.median(lum))
            if top > 0.6 * WHITE and exposure > 0.0005:
                exposure /= 4
            elif top < 0.02 * WHITE and exposure < 2.0:
                exposure = min(2.0, exposure * 3)
            else:
                break
        width = None if near is None else light_width(lum, near)
        q = quarter(lum)
        score = sharpness(q, whole=whole) if near is None else 1000 / width if width else 0.0
        at = focuser.position()["position"]
        readings.append({"position": at, "sharpness": round(score, 3), "width_px": width and round(width, 2),
                         "exposure_s": exposure, "when": time.time()})
        if frames is not None:
            frames.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(frames / f"{len(readings):03d}_{at:+d}.npz", look=q.astype(np.float16), position=at,
                                exposure=exposure, sharpness=score, when=readings[-1]["when"])
        _show(q, f"focusing: {at:+d}, " + (f"light {width:.1f} px wide" if width else f"sharpness {score:.1f}"))
        say(f"  focus {at:+d}: " + (f"light {width:.1f} px wide" if width else f"sharpness {score:.2f}"))
        return score

    def go(by):
        """That many half-steps, or False when it would leave the span or pass the stop."""
        to = focuser.position()["position"] + by
        if abs(to - start) > span or (by < 0 and limit is not None and to < limit):
            return False
        motor.move(by)
        return True

    def good(score, best):
        """As good as the best, as near as a look can tell (a pixel of the light's width)."""
        return score >= best * (1 - FLAT) or bool(near and score and 1000 / score <= 1000 / best + 1)

    def follow(way, best):
        """On that way while it improves: (best score, how many moves past it we ended)."""
        past = still = 0
        while past < patience and still < patience and go(way):
            score, before = look(), readings[-2]["sharpness"]
            if score > best * (1 + FLAT / 3):
                best, past = score, 0
            else:
                past += 1
                if score < best * (1 - 3 * FLAT):
                    break                           # clearly past it
            still = still + 1 if abs(score - before) <= before * FLAT / 3 else 0
        return best, past

    def back(way, best):
        """Back that way until it looks as good as the best did; the last look's score."""
        score, last = readings[-1]["sharpness"], 0.0
        for _ in range(24):
            if good(score, best):
                break
            last = score
            if not go(way):
                break
            score = look()
            if score < last * (1 - FLAT) and last >= best * (1 - 3 * FLAT):
                go(-way)
                score = look()
                break
        return score

    done = found = False
    try:
        first = best = look()
        for size in (step, max(step // 4, 10)):
            for way in (-size, size):
                was, moved = best, len(readings)
                best, past = follow(way, best)
                if best > was * (1 + FLAT / 3):     # this was the way
                    if past and not good(readings[-1]["sharpness"], best):
                        back(-way // 2, best)
                    break
                moved = len(readings) - moved
                # Nothing that way: back to where it set off, unless it is as good here
                # (against the stop the count moved and the drawtube did not).
                if moved and not good(readings[-1]["sharpness"], best):
                    go(-way * moved)
                    if not good(look(), best):
                        back(-way // 2, best)
            worst = min(r["sharpness"] for r in readings)
            found = best > first * (1 + FLAT) or worst < first * (1 - FLAT)
            if not found:
                break
        done = True
        if not found:
            # As good here as anywhere: left here. Going back by the count moved the drawtube in off
            # the place it would not go out from, and softened the LED (12 December 2026).
            say(f"  NOTHING MEASURABLE: no change over the {patience} looks each way tried; left as it is. Look at the picture "
                "(is anything in view with edges or light?), then at whether the drawtube moves, before any bigger move")
    finally:
        if not done:
            here = focuser.position()["position"]
            if here != start:
                motor.move(start - here)
            say(f"  stopped part way: focuser put back to {start:+d}")
        motor.close()
    end = focuser.position()["position"]
    last = readings[-1]["sharpness"]
    confirmed = found and good(last, best * (1 - FLAT))
    if found:
        say(f"Ends at {end:+d} (was {start:+d}), {len(readings)} looks in {time.time() - readings[0]['when']:.0f} s: "
            + (f"light {1000 / last:.1f} px wide, best seen {1000 / best:.1f}" if near and last else
               f"sharpness {last:.2f}, best seen {best:.2f}")
            + ("" if confirmed else ". NOT CONFIRMED: not as good as the best seen"))
    result = {"start": start, "best": end, "confirmed": confirmed, "found": found, "readings": readings,
              "judged_by": "scene" if near is None else "light", "exposure_s": exposure,
              "frames": str(frames) if frames else None, "when": time.time()}
    LASH.mkdir(parents=True, exist_ok=True)
    records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-sharpen.json", result, indent=None)
    return result


def sharpen(cam, span=1000, step=500, fine=100, whole=False, say=print, keep=True):
    """Focus on whatever is in view by day (6 December 2026: the yellow alarm
    box across the road): a sweep of the focuser `span` half-steps either side
    of where it is, `step` apart, a picture and its sharpness at each, then
    `fine` steps either side of the best; ends at the best, always arriving
    from the same side (upward) so the focuser's own slack is taken up the
    same way each time. Pictures are taken only within `span`; taking up the
    slack may go one step below it. The best place is looked at again at the
    end: if it does not score the same, the scene changed under the sweep (12
    December 2026: a light came on, 7.5 to 16 at one place) and the start and
    the fine pass are measured once more; `confirmed` says whether the last
    two looks agreed. Only the focuser moves. Kept in cache/dec-lash/, every
    reading in the order taken;
    with `keep`, every picture too (quarter size, with its focuser place) in
    cache/dec-lash/sharpen-frames/STAMP/, so a run can be replayed in a test
    (9 December 2026)."""
    import focuser
    from camera import luminance
    _, exposure, _ = exposed(cam)
    motor = focuser.Focuser.open(full=False)
    start = focuser.position()["position"]
    # Never past the drawtube's fully out stop (12 December 2026).
    limit = focuser.out_limit()
    lowest = start - span if limit is None else max(start - span, limit)
    scores, readings = {}, []           # the latest at each place; every one, in order
    frames = LASH / "sharpen-frames" / time.strftime("%Y%m%d-%H%M%S") if keep else None

    def go(to):
        here = focuser.position()["position"]
        if to != here:
            motor.move(to - here)
        mosaic, _ = cam.frame(exposure)
        q = quarter(luminance(mosaic))
        scores[to] = sharpness(q, whole=whole)
        readings.append({"position": to, "sharpness": round(scores[to], 3), "when": time.time()})
        if frames is not None:
            frames.mkdir(parents=True, exist_ok=True)
            np.savez_compressed(frames / f"{len(readings):03d}_{to:+d}.npz", look=q.astype(np.float16), position=to,
                                exposure=exposure, sharpness=scores[to], when=readings[-1]["when"])
        _show(q, f"focusing: {to:+d}, sharpness {scores[to]:.1f}")
        say(f"  focus {to:+d}: sharpness {scores[to]:.2f}")
        return scores[to]

    def arrive(to):
        """To a step below `to`, no picture: the move up to it takes up the slack."""
        below = to - step if limit is None else max(to - step, limit)
        by = below - focuser.position()["position"]
        if by:
            motor.move(by)

    first = go(start)                           # how sharp it is before anything is changed
    done = False
    try:
        # Climb from where it is, not a sweep from one end of the span to the
        # other: a step each way, then on the way it gets sharper until it
        # has fallen twice past the best (9 December 2026, the owner: "the
        # sweep takes too long ... and goes so badly out of focus first").
        # Only within `span`; the fine pass below still arrives upward.
        go(start + step)
        if start - step >= lowest:
            go(start - step)
        if all(abs(scores[start + d] - first) <= FLAT * first for d in (step, -step) if start + d in scores):
            # Flat either way: far out of focus, where a step changes nothing
            # the climb could follow. Marching one way would run to the end of
            # the span on a guess; a wide sweep, upward, sees the whole span.
            say(f"  flat either way ({first:.1f}): a wide sweep of {span} either side")
            for to in range(start - span, start + span + 1, step):
                if to not in scores and to >= lowest:
                    go(to)
        else:
            way = 1 if scores[start + step] >= scores.get(start - step, 0) else -1
            to, falls = start + way * step, 0
            while abs(to + way * step - start) <= span and to + way * step >= lowest and falls < 2:
                to += way * step
                go(to)
                falls = falls + 1 if scores[to] < max(scores.values()) else 0
        best = max(scores, key=scores.get)
        was = 0.0
        for again in (False, True):
            if again:
                say(f"  {best:+d} read {was:.1f} and then {scores[best]:.1f}: the scene changed during the sweep "
                    "(a light, cloud); measuring the start and the fine steps once more")
                arrive(start)
                first = go(start)
            # Within the span, and the slack taken up below the lowest first.
            low, high = max(best - step, lowest), min(best + step, start + span)
            arrive(low)
            fine_scores = {to: go(to) for to in range(low, high + 1, fine)}
            best = max(fine_scores, key=fine_scores.get)
            if fine_scores[best] < first * 1.05:
                # No better than where it began: go back there (9 December 2026:
                # a sharp wall was swept away and left blurred).
                say(f"  no sharper than where it began ({fine_scores[best]:.1f} against {first:.1f}): back to "
                    f"{start:+d}. Either it was already in focus, or nothing in view has enough detail or light to tell")
                best = start
            was = scores[best]
            arrive(best)
            confirmed = abs(go(best) - was) <= REPEATS * was
            if confirmed:
                break
        done = True
    finally:
        if not done:
            # Stopped part way: back to where it began, not wherever the
            # sweep had reached (each stopped run left it further out).
            here = focuser.position()["position"]
            below = start - step if limit is None else max(start - step, limit)
            for by in (below - here, start - below):
                if by:
                    motor.move(by)
            say(f"  sweep stopped part way: focuser put back to {start:+d}")
        motor.close()
    say(f"Sharpest at {best:+d} (was {start:+d}): {scores[best]:.2f}; exposure {exposure:g} s."
        + ("" if confirmed else " NOT CONFIRMED: two looks at that place still disagree; the scene is changing."))
    result = {"start": start, "best": best, "confirmed": confirmed, "readings": readings,
              "scores": {str(k): round(v, 3) for k, v in sorted(scores.items())},
              "exposure_s": exposure, "frames": str(frames) if frames else None, "when": time.time()}
    LASH.mkdir(parents=True, exist_ok=True)
    records.write(LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-sharpen.json", result, indent=None)
    return result


class SceneGuide:
    """The guider's view (guider.cross's `c`) made from the main camera on a
    fixed scene by day, tracking off (6 December 2026): look() is where the
    scene has moved to since the start, in guide-camera pixels, matched
    frame to frame within the motor's reach; step() is a Dec move at the
    guide rate through the mount's link, the way guider.fast_mover turns
    it. Every look is kept with the time and the motor's count."""

    def __init__(self, scope, cam, exposure, north_sign, say=print):
        import guider
        self.scope, self.cam, self.exposure, self.sign, self.say = scope, cam, exposure, north_sign, say
        self.to_guide = scale() * 3600 / guider.SCALE
        self.tick = None
        self.rows = []
        self.keep = None        # a file: each look appended as it is taken (7 December 2026)
        self.label = {}         # added to each kept look (which reversal it belongs to)
        self.refused = False
        self.x = self.y = 0.0
        self.last = self._frame()
        self.counts = scope.axes()[1]
        self.t0 = time.monotonic()

    def _frame(self):
        from camera import luminance
        mosaic, _ = self.cam.frame(self.exposure)
        return luminance(mosaic)

    def look(self, frames=3):
        # The median of `frames` pictures' shifts: on the alarm at rest, 5 of
        # 60 single frames jumped 3-4 px and came back (wind or the air,
        # 6 December 2026, 13:25); the rest kept within 0.5 px.
        counts = self.scope.axes()[1]
        reach = abs(counts - self.counts) * 3600 / (scale() * 3600) * 1.3 + 10
        got = [(shift_near(self.last, f, reach), f) for f in (self._frame() for _ in range(frames))]
        good = [(g, f) for g, f in got if g[2] >= SURE]
        if good:
            dx = float(np.median([g[0] for g, _ in good]))
            dy = float(np.median([g[1] for g, _ in good]))
            sure = min(g[2] for g, _ in good)
            now = min(good, key=lambda gf: abs(gf[0][0] - dx) + abs(gf[0][1] - dy))[1]
        else:
            (dx, dy, sure), now = got[0]
        # A look that matched nothing is not "still": flagged (self.refused), the
        # position left as it was, and the motor's count kept from the last good
        # look, so the next look's search reaches far enough (7 December 2026).
        self.refused = sure < SURE
        if not self.refused:
            self.x, self.y, self.last = self.x + dx, self.y + dy, now
            self.counts = counts
        row = {"t": round(time.monotonic() - self.t0, 2), "counts_deg": counts,
               "x_px": round(self.x, 2), "y_px": round(self.y, 2), "sure": round(sure, 1),
               "refused": self.refused, "seen_dx": round(dx, 2), "seen_dy": round(dy, 2), **self.label}
        self.rows.append(row)
        if self.keep:
            with open(self.keep, "a", encoding="utf-8") as f:
                f.write(json.dumps({"look": row}) + "\n")
        if self.say:        # every look said as it is taken (7 December 2026), as well as kept
            self.say(f"    look {len(self.rows)} at {row['t']} s {row.get('phase', '')}: "
                     + (f"matched nothing (sure {sure:.1f}); not counted as still" if self.refused else
                        f"scene {row['x_px']:+.1f},{row['y_px']:+.1f} px, Dec counts {counts:.4f}°"))
        return self.x * self.to_guide, self.y * self.to_guide

    def step(self, way, seconds):
        import guider
        sign = (1 if way == "north" else -1) * self.sign
        self.scope.pulse(mount.DEC, sign * guider.GUIDE_RATE, seconds, creep=0.0)
        return self.look()


def reversal(scope, cam, times=10, blind=None, step=None, target=None, rate=None, rest=0.0, control=False, say=print,
             trial_s=60.0):
    """The guider's own Dec reversal (guider.cross, as guiding and
    calibration call it) tried on a fixed scene by day, `times` each way,
    alternating. Before each, the slack is taken up the other way (fast
    steps until the picture follows, then one more). Each reversal: the
    seconds from the turn to the scene first moving, the motor's count to
    there, where the scene stood when cross() stopped (the overshoot, along
    the line it moves), and the seconds until three guide-rate steps
    running moved it by at least half their due (settled). `blind`: the
    predicted move in arcsec by motor direction, {"plus": .., "minus": ..},
    standing in for mount.dec_blind (which keeps stars only); None for
    looked-at fast steps throughout. Kept as it goes in cache/dec-lash/."""
    import guider
    west = mount.over_pole(scope.axes()[1])
    side = "west" if west else "east"
    sign = guider.ST4_NORTH_MOTOR.get(side) or 1   # east unmeasured for ST4: here only a label, the moves are the mount's own
    scope.tracking(False)
    scope.dec_creep(0)
    time.sleep(1.0)
    _, exposure, _ = exposed(cam)
    c = SceneGuide(scope, cam, exposure, sign, say)
    per_guide = guider.SCALE
    keep = LASH / f"{time.strftime('%Y%m%d-%H%M%S')}-reversal.jsonl"
    LASH.mkdir(parents=True, exist_ok=True)
    c.keep = keep
    saved = guider.ST4_NORTH_MOTOR.copy(), guider.predicted_slack
    guider.ST4_NORTH_MOTOR[side] = sign
    motor_of = {"north": "plus" if sign > 0 else "minus", "south": "minus" if sign > 0 else "plus"}
    guider.predicted_slack = (lambda w, way: (blind or {}).get(motor_of[way]))
    saved_step, saved_rate = guider.FAST_SLACK_STEP, guider.FAST_SLACK_RATE
    if rate:
        guider.FAST_SLACK_RATE = rate      # a slower fast move, to see whether the spring-back follows the speed
    if step:
        # Through the soft take-up (250-600" on 6 December 2026) a 60" step
        # moves the scene 5-40": smaller steps, at least 0.25 s of motor.
        guider.FAST_SLACK_STEP = max(step, 0.25 * guider.FAST_SLACK_RATE)
    fast = guider.fast_mover()
    if fast is None:
        raise interface.Refusal("INVALID_REQUEST", "guider.FAST_SLACK_RATE is off: nothing fast to try.")
    say(f"{side} of the pier; {times} reversals each way; blind {blind or 'none'}; exposure {exposure:g} s.")
    results = []
    try:
        for i in range(times * 2):
            way = "north" if i % 2 == 0 else "south"
            back = "south" if way == "north" else "north"
            # Load the other way: fast 60" steps until three running each move the
            # scene over 30" and the same way as the one before (7 December 2026:
            # two, by distance in any direction, let a wrong-way jump count).
            c.label = {"n": i + 1, "phase": "loading"}
            # Each counted against the motor's own count: 80-125% of it (7 December 2026).
            # No move after a look that matched nothing: look again, and give up after three.
            here, running, last_move = c.look(), 0, None
            loaded_from = here
            for _ in range(20):
                misses = 0
                while c.refused and misses < 3:
                    here, misses = c.look(), misses + 1
                if c.refused:
                    raise interface.Refusal("NO_STARS", "Three looks running matched nothing while loading.")
                before = scope.axes()[1]
                fast(back, 60.0 / guider.FAST_SLACK_RATE)
                now = c.look()
                if c.refused:
                    running = 0
                    continue
                counted = abs(scope.axes()[1] - before) * 3600
                move = (now[0] - here[0], now[1] - here[1])
                seen = math.hypot(*move) * per_guide
                same = last_move is None or move[0] * last_move[0] + move[1] * last_move[1] > 0
                running = running + 1 if same and counted > 30 and 0.8 * counted <= seen <= 1.25 * counted else 0
                here, last_move = now, move
                if running >= 3:
                    break
            else:
                raise interface.Refusal("NO_STARS", "The scene never followed while taking up the slack.")
            # A rest after loading: the spring-back grew with the time the fast move took (15-25" at 60"/s,
            # 5-17" at 120"/s), as if the tube were still creeping the old way after the loading jumps.
            time.sleep(rest)
            first = len(c.rows)
            c.label = {"n": i + 1, "phase": "reversal"}
            start, t0, counts0 = c.look(), time.monotonic(), scope.axes()[1]
            if control:
                # The control (6 December 2026, the ChatGPT review): the same
                # loading and rest, then no reversal: does the tube still move?
                drift = []
                for _ in range(6):
                    time.sleep(3.0)
                    now = c.look()
                    drift.append(round(math.hypot(now[0] - start[0], now[1] - start[1]) * per_guide, 2))
                r = {"n": i + 1, "way": way, "control": True, "rest_s": rest, "drift_arcsec": drift,
                     "looks": c.rows[first:]}
                results.append(r)
                with open(keep, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r) + "\n")
                say(f"  {i + 1}/{times * 2} control after loading {back}: no reversal; moved {drift}\" over 18 s")
                continue
            if target:
                # A small correction the other way (6 December 2026, the
                # ChatGPT review: can 1-3" be made inside the soft take-up,
                # without driving to full engagement?): the predicted move
                # fast, then 1 s guide-rate steps until the scene has moved
                # `target`, then 5 s still and where it settled.
                b = (blind or {}).get(motor_of[way])
                if b:
                    fast(way, b / guider.FAST_SLACK_RATE)
                # Judged along the way asked for, the opposite of the loading
                # moves just made: a distance in any direction took the
                # spring-back (6-14" the old way) for the correction.
                ux, uy = loaded_from[0] - start[0], loaded_from[1] - start[1]
                norm = math.hypot(ux, uy) or 1.0
                ux, uy = ux / norm, uy / norm

                def along(p):
                    return ((p[0] - start[0]) * ux + (p[1] - start[1]) * uy) * per_guide
                now = c.look()
                after_blind = along(now)
                gone, steps, blind_looks, stopped = after_blind, 0, 0, None
                # A trial is a measurement, not a recovery (7 December 2026: one
                # ran 5 minutes after the fast move left it 190" off): it stops
                # when it is already failed, the reason kept.
                # Wrong way beyond the measurement's own scatter (about 3") fails it,
                # and so does passing the target by more than the target itself.
                wrong_limit = max(3.0, target)
                while gone < target:
                    if c.refused:
                        blind_looks += 1
                        if blind_looks >= 3:
                            stopped = "three looks running matched nothing"
                            break
                        now = c.look()          # look again before moving any more
                        gone = along(now)
                        continue
                    blind_looks = 0
                    if gone < -wrong_limit:
                        stopped = f"{-gone:.0f}\" the wrong way (over {wrong_limit:.0f}\")"
                        break
                    if time.monotonic() - t0 > trial_s:
                        stopped = f"over its {trial_s:g} s"
                        break
                    now = c.step(way, 1.0)
                    gone = along(now)
                    steps += 1
                t_reach = time.monotonic() - t0
                time.sleep(5.0)
                after = c.look()
                settled = along(after)
                r = {"n": i + 1, "way": way, "motor": motor_of[way], "target_arcsec": target, "blind_arcsec": b,
                     "reached": target <= gone <= 2 * target + 2, "overshot": gone > 2 * target + 2,
                     "within_6_s": t_reach <= 6.0, "stopped": stopped, "steps": steps, "reach_s": round(t_reach, 1),
                     "after_blind_arcsec": round(after_blind, 2), "moved_at_reach_arcsec": round(gone, 2), "settled_arcsec": round(settled, 2),
                     "overshoot_arcsec": round(settled - target, 2),
                     "counted_arcsec": round(abs(scope.axes()[1] - counts0) * 3600, 0), "looks": c.rows[first:]}
                results.append(r)
                with open(keep, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r) + "\n")
                say(f"  {i + 1}/{times * 2} {way} (motor {r['motor']}): {target:g}\" asked, "
                    f"{'reached' if r['reached'] else 'NOT reached' + (' (' + stopped + ')' if stopped else '')} in {r['reach_s']} s ({steps} steps, motor "
                    f"{r['counted_arcsec']:.0f}\", {after_blind:+.1f}\" after the fast move); settled at {r['settled_arcsec']}\" (over {r['overshoot_arcsec']:+}\")")
                continue
            moved = guider.cross(c, way, "daytime reversal test", rate=guider.GUIDE_RATE, west=west, reversal=True)
            t_cross = time.monotonic() - t0
            end = c.look()
            counted = abs(scope.axes()[1] - counts0) * 3600
            at_end = math.hypot(end[0] - start[0], end[1] - start[1]) * per_guide
            # Settled: three guide-rate steps of 2 s running each moving the scene at least half their due.
            due, last, running, steps = guider.GUIDE_RATE * 2.0, end, 0, 0
            while running < 3 and steps < 30:
                now = c.step(way, 2.0)
                d = math.hypot(now[0] - last[0], now[1] - last[1]) * per_guide
                running = running + 1 if d >= 0.5 * due else 0
                last, steps = now, steps + 1
            t_settle = time.monotonic() - t0
            r = {"n": i + 1, "way": way, "motor": motor_of[way], "moved": moved, "cross_s": round(t_cross, 1),
                 "counted_arcsec": round(counted, 0), "seen_at_cross_end_arcsec": round(at_end, 1),
                 "settled": running >= 3, "settle_s": round(t_settle, 1), "settle_steps": steps,
                 "blind_arcsec": (blind or {}).get(motor_of[way]), "looks": c.rows[first:]}
            results.append(r)
            with open(keep, "a", encoding="utf-8") as f:
                f.write(json.dumps(r) + "\n")
            say(f"  {i + 1}/{times * 2} {way} (motor {r['motor']}): crossed {'yes' if moved else 'NO'} in "
                f"{r['cross_s']} s, motor {r['counted_arcsec']:.0f}\", scene at the end {r['seen_at_cross_end_arcsec']}\"; "
                f"settled {'yes' if r['settled'] else 'NO'} at {r['settle_s']} s")
    finally:
        guider.ST4_NORTH_MOTOR.clear()
        guider.ST4_NORTH_MOTOR.update(saved[0])
        guider.predicted_slack = saved[1]
        guider.FAST_SLACK_STEP = saved_step
        guider.FAST_SLACK_RATE = saved_rate
    return {"side": side, "blind": blind, "reversals": [{k: v for k, v in r.items() if k != "looks"} for r in results],
            "kept": str(keep)}


def listed():
    if not FOLDER.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(FOLDER.glob("*.json")) if p.name != "last check.json"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0] + " Also tests the Dec drive on a fixed light or "
                                 "wall, with no stars (lash, still, hold, methods, oneway): docs/mount-diagnostics.md.")
    ap.add_argument("command", choices=["remember", "check", "list", "lash", "oneway", "find", "acquire", "still", "reversal", "sharpen",
                                        "step", "drive", "scan", "hold", "methods", "map"])
    ap.add_argument("--sizes", default="0,60,120,240,360,480,720",
                    help="with hold: arcsec against the engaged way, one trial each (0 the control)")
    ap.add_argument("--follow", type=float, default=30.0, help="with oneway: a run-up move follows when the light moves over this, arcsec (of 60)")
    ap.add_argument("--run-up", type=int, default=20, help="with oneway: at most this many 60\" run-up moves")
    ap.add_argument("--way-dec", type=int, choices=(1, -1), default=1,
                    help="with hold: engaged Dec motor plus 1 or minus -1; with oneway: the way it pulses")
    ap.add_argument("--pattern", choices=sorted(ONEWAY_PATTERNS), default="nov10",
                    help="with oneway: nov10 (45 s still, 6 x 0.7 s pulses 4 s apart) or steady (0.37 s every 10 s)")
    ap.add_argument("--cycles", type=int, default=10, help="with oneway: times through the pattern (10; steady: pulses)")
    ap.add_argument("--leg", type=int, default=8, help="with oneway: 60\" moves the same way after it (8)")
    ap.add_argument("--loops", type=int, default=0, help="with hold: out-and-backs inside the slack after each hold")
    ap.add_argument("--stepped", action="store_true", help="with methods: the run-up in 60\" steps with pauses, as the lash test")
    ap.add_argument("--preload", type=float, default=900.0, help="with methods: the run-up the loaded way before each trial, arcsec")
    ap.add_argument("--cols", type=int, default=5, help="with scan: looks across (RA axis)")
    ap.add_argument("--rows", type=int, default=5, help="with scan: looks down (Dec axis)")
    ap.add_argument("--here", action="store_true",
                    help="with acquire: centre from where the tube points now (a search has found it), "
                         "not from its kept readings")
    ap.add_argument("--find", action="store_true",
                    help="with acquire: a lost light found by looks round its readings and the landmark's map, "
                         "then centred on itself")
    ap.add_argument("--touched", choices=["none", "dec", "ra"],
                    help="with acquire: what was worked on since the light was last centred: looked for from its "
                         "last place along that axis only (none: one look there), then centred")
    ap.add_argument("--from-logs", metavar="SINCE",
                    help="with map: add the scan looks of jobs since SINCE (YYYYmmdd-HHMMSS, after that session's "
                         "sethome), placed against --mark")
    ap.add_argument("--mark", type=float, nargs=2, metavar=("RA", "DEC"),
                    help="with map --from-logs: the light's own axes in that session")
    ap.add_argument("--picture", action="store_true",
                    help="map: draw its looks where they sit round the light, to web/landmark-map.jpg")
    ap.add_argument("--check", action="store_true",
                    help="with map: place each look from the others, its position withheld, and say how far off")
    ap.add_argument("--check-by-light", action="store_true",
                    help="with map: each look with the light in it, where the light is against where the map "
                         "puts it, by scan, with a proposed shift per scan (offline; changes nothing)")
    ap.add_argument("--directions", action="store_true",
                    help="with map: from each look's kind of scene alone, which way the light is, judged against "
                         "the other sessions' looks (offline; nothing moves)")
    ap.add_argument("--wide", type=float, default=0.0, metavar="FRAMES",
                    help="with scan: a reconnaissance, looks this many frames apart (gaps on purpose), "
                         "for when where it points is unknown")
    ap.add_argument("--at", type=float, nargs=2, default=(0.0, 0.0), metavar=("RA", "DEC"),
                    help="with scan: centre the grid this far (axis degrees) from where the tube points, or, with a NAME, from its kept readings")
    ap.add_argument("--steps", type=int, default=8, help="with drive: how many half-frame steps (at most 20)")
    ap.add_argument("--toward", nargs=2, metavar=("WAY", "DEG"),
                    help="with find NAME: start the search DEG degrees left/right/up/down of where the tube points, "
                         "by the horizon (a fist at arm's length is about 10)")
    ap.add_argument("--measure", action="store_true", help="with drive: measure the axes' mapping first (needs a lit, detailed scene)")
    ap.add_argument("--way", choices=["left", "right", "up", "down"], help="with step: which way the scene moves")
    ap.add_argument("--start", nargs=2, type=float, metavar=("D_BEARING", "D_HEIGHT"),
                    help="with acquire: begin this many degrees away from the landmark")
    ap.add_argument("--lead", type=float, help="with acquire: degrees short of each mark it is approached from "
                    "(default ACQUIRE_LEAD); at most 1.5")
    ap.add_argument("--from", dest="start", nargs=2, type=float, metavar=("BEARING", "HEIGHT"),
                    help="with find: where to start, degrees")
    ap.add_argument("--radius", type=float, default=2.0, help="with find: how far to look each way (2°)")
    ap.add_argument("--down", type=int, default=0, metavar="N",
                    help="with find: straight down from --from, N steps of --step, a picture at each")
    ap.add_argument("--exposure", type=float, default=None,
                    help="with find: seconds a look (2, for night; by day a few thousandths, or every look is white)")
    ap.add_argument("--step", type=float, default=0.4,
                    help="with find: degrees between looks (0.4°: the overlap OpenCV's stitcher needs, 7 December 2026)")
    ap.add_argument("name", nargs="?", default="landmark")
    ap.add_argument("--watch", type=int, default=0, metavar="N",
                    help="with check: look N times a few seconds apart, for adjusting by")
    ap.add_argument("--pulses", type=int, default=12, help="with lash: Dec moves each way (12)")
    ap.add_argument("--pulse", type=float, default=60.0, help="with lash: arcseconds a move (60)")
    ap.add_argument("--rate", type=float, choices=mount.SLACK_TEST_RATES, metavar="ARCSEC_S",
                    help="with lash: the Dec motor's rate for each move, one of "
                         + ", ".join(f"{r:g}" for r in mount.SLACK_TEST_RATES) + " (default: the guide pulses)")
    ap.add_argument("--times", type=int, default=10, help="with reversal: reversals each way (10)")
    ap.add_argument("--control", action="store_true", help="with reversal: load and rest as usual, then no reversal; watch for creep")
    ap.add_argument("--rest", type=float, default=0.0, help="with reversal: seconds still after loading, before the turn")
    ap.add_argument("--target", type=float, help="with reversal: a small correction (arcsec) the other way instead of a full crossing")
    ap.add_argument("--step-arcsec", type=float, help="with reversal: fast step between looks (guider's 60; at least 30)")
    ap.add_argument("--blind", type=float, nargs=2, metavar=("PLUS", "MINUS"),
                    help="with reversal: the predicted move in arcsec into motor plus and minus")
    ap.add_argument("--frames", type=int, default=50, help="with still: pictures to take (50)")
    ap.add_argument("--ra", action="store_true", help="with lash: move the RA motor instead of Dec")
    ap.add_argument("--rounds", type=int, default=2, help="with lash: out and back how many times (2)")
    ap.add_argument("--full-lead-in", action="store_true",
                    help="with lash: the first leg all its moves, not ended once three in a row follow")
    ap.add_argument("--light", action="store_true", help="with lash: measure against a light or refuse, never the scene")
    ap.add_argument("--span", type=int, default=1000,
                    help="with sharpen: never further than this from here (1000), in steps of 100 that follow the "
                         "improvement; above 1000, a wide sweep, only for a known reason")
    ap.add_argument("--dry-run", action="store_true", help="say what it would do; no camera, no mount")
    ap.add_argument("--json", action="store_true", help="answer in JSON at the end")
    args = ap.parse_args()
    kind = f"landmark.{args.command}" + (".dry_run" if args.dry_run else "")
    return interface.main(kind, lambda: run(args), args.json)


LOOKS_AT_A_LIGHT = {"remember", "check", "find", "acquire", "still", "reversal", "scan", "hold", "lash", "oneway", "drive", "step"}


def run(args):
    # The light's focus before any picture of it, enforced here rather than
    # remembered by whoever runs it (17 December 2026: the LED was searched
    # for at star focus). sharpen is left out: it is how a focus unknown to
    # to_light_focus is found.
    if args.command in LOOKS_AT_A_LIGHT and not args.dry_run:
        import focus
        focus.to_light_focus()
    if args.command == "list":
        found = listed()
        for note in found:
            print(f"{note['name']}: bearing {note['bearing_deg']:.1f}°, {note['height_deg']:.1f}° up, remembered "
                  f"{time.strftime('%d %b %H:%M', time.localtime(note['remembered']))}")
        if not found:
            print("No landmarks remembered yet.")
        return {"landmarks": found}
    if args.command == "remember":
        if args.dry_run:
            print("Would not move the mount: takes a picture where the telescope is and keeps it.")
            return {"would_move": False, "safe": True}
        return remember(args.name, mount.Mount(watch=False), config.load()["site"])
    # The lock comes first: before the settings are read or the mount opened.
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED",
                                f"Motion is locked: {mount.motion_locked()}")
    site = config.load()["site"]
    if args.command == "find" and args.name:
        # Round a remembered landmark's own motor readings (7 December 2026).
        note = saved(name_ok(args.name))
        centre = args.start or (0.0, 0.0)      # --from: degrees across and up from its readings
        if args.toward:
            # "About a fist to the left" (7 December 2026): where the owner
            # thinks it is, by the horizon as they see it from the telescope.
            # One move straight there and the search starts round it; the
            # offset is made in bearing and height, then turned into the axes
            # here, so "left" stays level wherever the tube points.
            centre = toward(note, mount.Mount().axes(), args.toward[0], float(args.toward[1]), site["latitude"])
            print(f"{args.toward[1]}° {args.toward[0]}: the search's middle is RA axis {centre[0]:+.2f}°, "
                  f"Dec axis {centre[1]:+.2f}° from {note['name']}'s readings")
        looks = spots(*centre, args.radius, args.step)
        for x, y in looks:
            mount.plan_point(note["bearing_deg"] + x, note["height_deg"] + y, site, clearance_test=True, behind_ok=True)
            sun_clear(note["bearing_deg"] + x, note["height_deg"] + y, site)
        if args.dry_run:
            print(f"Would look in {len(looks)} places within {args.radius:g}° of {note['name']}'s motor readings, "
                  "by the axes (no swing over the pole), a picture at each.")
            return {"would_move": True, "looks": len(looks)}
        from camera import Camera
        scope = mount.Mount()
        try:
            with Camera() as cam:
                # --exposure when given (its default is the night's 2 s): 7 December's brighter
                # day saturated the box's own 0.015 s into a white mosaic.
                shot = args.exposure if args.exposure is not None else note.get("exposure_s", 2.0)
                return find(scope, site, *centre, cam, args.radius, args.step, exposure=shot,
                            axes=(note["ra_axis_deg"], note["dec_axis_deg"]),
                            level_at=(note["bearing_deg"], note["height_deg"]))
        except BaseException:
            scope.stop()
            raise
    if args.command == "find":
        if not args.start:
            raise interface.Refusal("INVALID_REQUEST", "find needs --from BEARING HEIGHT.")
        looks = column(*args.start, args.down, args.step) if args.down else spots(*args.start, args.radius, args.step)
        import schedule
        if schedule.view()["runner"]:
            # 6 December 2026: the night's schedule, still running, took the mount
            # for its next step the moment a search ended.
            raise interface.Refusal("MOUNT_IN_USE", "The night's schedule is still running and moves the mount "
                                    "between its steps: end it (./ty schedule end) before a landmark search.")
        for b, h in looks:                     # every spot checked before anything moves, with its lead-in
            for pb, ph in ((b, h), (b - 0.5 * FRAME_DEG[0], h + 0.5 * FRAME_DEG[1])):
                mount.plan_point(pb, ph, site, clearance_test=True, behind_ok=True)
                sun_clear(pb, ph, site)
        if args.dry_run:
            print(f"Would look in {len(looks)} places within {args.radius:g}° of bearing {args.start[0]:g}°, "
                  f"{args.start[1]:g}° up, a picture at each; every place passes the clearance test's limits.")
            return {"would_move": True, "looks": len(looks)}
        from camera import Camera
        scope = mount.Mount()
        try:
            with Camera() as cam:
                return find(scope, site, *args.start, cam, args.radius, args.step, exposure=args.exposure if args.exposure is not None else 2.0, down=args.down)
        except BaseException:
            scope.stop()
            raise
    if args.command == "drive":
        if not args.way:
            raise interface.Refusal("INVALID_REQUEST", "drive needs --way left, right, up or down.")
        note = saved(name_ok(args.name))
        mount.plan_point(note["bearing_deg"], note["height_deg"], site, clearance_test=True, behind_ok=True)
        if args.dry_run:
            print(f"Would move the scene {args.way} half a frame at a time, {min(args.steps, 20)} times, "
                  "a picture after each.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount()
        with Camera() as cam:
            return drive(scope, cam, args.name, args.way, steps=min(args.steps, 20), measure=args.measure,
                         **({"exposure": args.exposure} if args.exposure is not None else {"exposure": note.get("exposure_s", 2.0)}))
    if args.command == "scan":
        if args.cols * args.rows > 81 or args.step * max(args.cols, args.rows) > 30:
            raise interface.Refusal("INVALID_REQUEST", "A scan is at most 9 x 9 looks and 30° across.")
        if config.DEMO:                               # the demo's pretend mount stands at the example site
            site = config.example()["site"]
        scope = mount.Mount()
        ra0, dec0 = scope.axes()
        if args.name and args.name != "landmark":     # "landmark" is the default: no name given
            # scan NAME: centred on that landmark's own readings, not on where
            # the last scan happened to end (8 December 2026: a second scan
            # began 4° off the LED, at the first one's last look).
            note = saved(name_ok(args.name))
            args.at = [(note["ra_axis_deg"] - ra0 + 180) % 360 - 180 + args.at[0], note["dec_axis_deg"] - dec0 + args.at[1]]
        ra0, dec0 = ra0 + args.at[0], dec0 + args.at[1]
        if not scan_ok(ra0, dec0, site["latitude"]):   # each look is checked again as the scan reaches it
            raise interface.Refusal("INVALID_REQUEST", "The scan's centre is outside the limits for a watched move.")
        if args.dry_run:
            print(f"Would scan {args.cols} x {args.rows} looks "
                  + (f"{args.step:g}° apart" if args.step != 0.4 else "apart by the frame (no gaps)")
                  + " round where the tube points, "
                  "one timed move per axis between looks, a picture at each.")
            return {"would_move": True}
        from camera import Camera
        try:
            with Camera() as cam:
                return scan(scope, cam, args.cols, args.rows, args.step if args.step != 0.4 else None,
                            args.exposure if args.exposure is not None else 1.0, centre=tuple(args.at), latitude=site["latitude"],
                            wide=args.wide, stop_on_light=args.light)
        except BaseException:
            scope.stop()
            raise
    if args.command == "step":
        if not args.way:
            raise interface.Refusal("INVALID_REQUEST", "step needs --way left, right, up or down.")
        note = saved(name_ok(args.name))
        mount.plan_point(note["bearing_deg"], note["height_deg"], site, clearance_test=True, behind_ok=True)
        if args.dry_run:
            print(f"Would move the scene {args.way} about 0.7 of a frame (well under 1° on either axis) and take a picture.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount()
        with Camera() as cam:
            return step(scope, cam, args.name, args.way, exposure=args.exposure if args.exposure is not None else note.get("exposure_s", 2.0))
    if args.command == "acquire":
        if args.lead is not None and not 0 < args.lead <= 1.5:
            raise interface.Refusal("INVALID_REQUEST", "--lead is between 0 and 1.5 degrees.")
        note = saved(name_ok(args.name))
        note["landmark"] = note["name"]
        # Checked as the searches are (the clearance test's limits: it was found
        # beyond 7.5 h of hour angle, where the tube clears the tripod pointing
        # this low), with the Sun's wider margin.
        mount.plan_point(note["bearing_deg"], note["height_deg"], site, clearance_test=True, behind_ok=True)
        sun_clear(note["bearing_deg"], note["height_deg"], site)
        if args.start:
            b0, h0 = note["bearing_deg"] + args.start[0], note["height_deg"] + args.start[1]
            mount.plan_point(b0, h0, site, clearance_test=True, behind_ok=True)
            sun_clear(b0, h0, site)
        if args.dry_run and args.touched:
            ra, dec = last_axes(args.name, note)
            print(f"Would look for {args.name} from RA axis {ra:.2f}°, Dec axis {dec:.2f}°"
                  + (f", then along {args.touched.upper()} only, up to {SWEEP:g}° each way"
                     if args.touched != "none" else "") + ", and centre it.")
            return {"would_move": True}
        if args.dry_run:
            print(f"Would turn to {note['landmark']}" + (f" from {args.start[0]:+g}°, {args.start[1]:+g}° away"
                                                         if args.start else "")
                  + ", match its kept picture and centre it.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount()
        try:
            with Camera() as cam:
                if args.here and args.light:
                    run = centre_light(scope, cam, lead=args.lead)
                    run.pop("look"), run.pop("light_e")
                    keep_last(args.name, run["axes"])
                    return run
                if args.touched:
                    got = sweep(args.name, scope, cam, site, args.touched)
                    if got is None:
                        raise interface.Refusal("NO_STARS", f"{args.name} was not found with {args.touched} taken as "
                                                f"what was touched. Both axes next: one 'scan {args.name} --cols 3 "
                                                "--rows 3' at a time where the owner says, or --find.")
                    run = centre_light(scope, cam, lead=args.lead)
                    run.pop("look"), run.pop("light_e")
                    keep_last(args.name, run["axes"])
                    return {**run, "search": got}
                began = time.strftime("%Y%m%d-%H%M%S")
                if args.find:
                    run = find_light(name_ok(args.name), scope, cam, site["latitude"], lead=args.lead,
                                     start=args.start)
                else:
                    run = acquire(args.name, scope, site, cam, start=args.start, lead=args.lead, here=args.here)
            if args.find:
                looks = run.pop("kept")
                if not run.get("verified"):
                    # A light the map did not confirm may be another lamp: its
                    # readings, picture and map are left as they were.
                    raise interface.Refusal("NO_STARS", f"A light is centred but the map did not confirm it is "
                                            f"{args.name} ({run.get('why')}): nothing kept. Look at it on the 8080 page.")
                # Confirmed: its readings and picture kept again (the camera
                # closed first: remember opens its own), and this search's
                # looks put on its map against the light's axes now.
                remember(name_ok(args.name), scope, site)
                light = np.array(run["axes"]) - np.linalg.solve(axes_px().T, np.array(run["off_px"]) / 4)
                mark = (float(light[0]), float(light[1]))
                import cv2
                sift = cv2.SIFT_create()
                run["map_added"] = map_add(name_ok(args.name), [
                    map_entry(f, a, mark, axes_px(), f"find {began}") for f, a in looks
                    if len(_look_features(f, cv2, sift)[0]) >= 30])      # as map_from_logs leaves out
                return run
        except BaseException:
            scope.stop()
            raise
        # Not centred is a failure, so a measurement queued --after it is held
        # rather than run on whatever is in view (8 December 2026: twice in a
        # day a lash started on the wrong scene, the second after the drive
        # had been apart and the counts no longer pointed at the light).
        if not run.get("centred"):
            raise interface.Refusal("NO_STARS", f"{args.name} was not found where its readings point "
                                    f"({run.get('final_off_arcmin')}' off by the counts, no match): after work on "
                                    "the mount the counts may no longer point where they did. Follow the troubleshoot skill: "
                                    "'./ty diagnose' (both cameras, the mount, the focuser), then 'landmark.py scan' "
                                    "to find it, before measuring.")
        return run
    if args.command == "map":
        name = name_ok(args.name)
        if args.from_logs:
            if not args.mark or axes_px() is None:
                raise interface.Refusal("INVALID_REQUEST", "--from-logs needs --mark RA DEC and a kept mapping.")
            entries = map_from_logs(name, args.from_logs, tuple(args.mark), axes_px())
            agrees = map_check(name, entries)
            # Looks the others place more than 40 px from where they were are
            # left off: a wrong position or a false match.
            bad = set(agrees["disagree"])
            added = map_add(name, [e for e in entries if e["file"] not in bad])
            print(f"{added} looks added to {name}'s map; {len(bad)} left off as disagreeing")
            return {"added": added, "check": agrees}
        if args.check:
            return map_check(name)
        if args.check_by_light:
            return map_check_by_light(name)
        if args.directions:
            return map_directions(name, hold="scan", sift=True) | map_directions(name, hold="night")
        if args.picture:
            return map_picture(name)
        known = json.loads(map_file(name).read_text(encoding="utf-8"))["looks"] if map_file(name).exists() else []
        print(f"{name}'s map: {len(known)} looks")
        return {"looks": len(known)}
    if args.command == "sharpen":
        if args.dry_run:
            print(f"Would sweep the focuser {args.span} half-steps either side of here, a picture at each, and "
                  "end at the sharpest. The mount does not move.")
            return {"would_move": False}
        from camera import Camera
        with Camera() as cam:
            # From the focus kept for this place, when there is one, not from
            # wherever the focuser was left (9 December 2026). The axes are
            # only read; with no answer it starts from where the focuser is.
            try:
                axes = mount.Mount(watch=False).axes()
            except Exception as e:
                axes = None
                print(f"  no axes from the mount ({e}): starting from where the focuser is", file=sys.stderr)
            if axes is not None:
                focus_to_good(cam, SHARP_ENOUGH, axes)
            # The wide sweep only when a span beyond 1000 is asked for: never fallen into.
            return (sharpen if args.span > 1000 else nudge)(cam, span=args.span, whole=True)
    if args.command == "reversal":
        blind = None
        if args.blind:
            blind = {"plus": args.blind[0], "minus": args.blind[1]}
        if args.dry_run:
            print(f"Would turn tracking off and reverse Dec {args.times} times each way through guider.cross, "
                  f"fast moves at the guider's rate, blind {blind or 'none'}; each within about 0.5° of here.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount(watch=False)
        try:
            with Camera() as cam:
                return reversal(scope, cam, args.times, blind, args.step_arcsec, args.target, args.rate, args.rest, args.control)
        except BaseException:
            scope.stop()
            raise
    if args.command == "still":
        if args.dry_run:
            print(f"Would turn tracking off and take {args.frames} pictures of the light, moving nothing else.")
            return {"would_move": False}
        from camera import Camera
        scope = mount.Mount(watch=False)
        scope.tracking(False)
        with Camera() as cam:
            return still(cam, args.frames)
    if args.command == "methods":
        if args.dry_run:
            print(f"Would load Dec {'plus' if args.way_dec > 0 else 'minus'} and reverse 720\" three ways "
                  "(continuous, 12 quick steps, 12 paused steps), twice, the light followed throughout; "
                  "at most 0.25° from here.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount(watch=False)
        try:
            with Camera() as cam:
                return methods(scope, cam, way=args.way_dec, fixed=args.exposure if args.exposure is not None else None,
                               preload=args.preload, stepped=args.stepped)
        except BaseException:
            scope.stop()
            raise
    if args.command == "hold":
        sizes = [float(x) for x in args.sizes.split(",")]
        if max(sizes) > 900 or min(sizes) < 0:
            raise interface.Refusal("INVALID_REQUEST", "hold sizes are 0 to 900 arcsec.")
        if args.dry_run:
            print(f"Would turn tracking off, load Dec {'plus' if args.way_dec > 0 else 'minus'} (900\" back and "
                  f"forth) before each of {sizes}\", move that far against it, watch 30 s"
                  f"{f', then {args.loops} out-and-backs' if args.loops else ''}; at most 0.25° from here.")
            return {"would_move": True}
        from camera import Camera
        scope = mount.Mount(watch=False)
        try:
            with Camera() as cam:
                return hold(scope, cam, sizes, way=args.way_dec, loops=args.loops)
        except BaseException:
            scope.stop()
            raise
    if args.command == "oneway":
        events = oneway_schedule(args.pattern, args.cycles)
        asked = sum(e[2] for e in events if e[0] == "pulse") * _guide_rate()
        most = args.run_up * 60 + asked + args.leg * 60
        minutes = (events[-1][1] + args.run_up * 13 + args.leg * 13) / 60
        if args.dry_run:
            print(f"Would turn tracking off and move Dec {'plus' if args.way_dec > 0 else 'minus'} only: "
                  f"60\" moves until three in a row move the light over {args.follow:.0f}\" (at most {args.run_up}), then {args.pattern} x {args.cycles} "
                  f"({asked:.0f}\" in guide pulses), 60 s still, then {args.leg} x 60\"; at most "
                  f"{most / 3600:.2f}° from here, never back. Up to about {minutes:.0f} min.")
            return {"would_move": True, "most_deg": round(most / 3600, 3), "minutes": round(minutes, 1)}
        if most > 3600:
            raise interface.Refusal("INVALID_REQUEST", "oneway moves at most 1°: fewer --cycles or a shorter --leg.")
        from camera import Camera
        scope = mount.Mount(watch=False)
        try:
            with Camera() as cam:
                return oneway(scope, cam, args.way_dec, args.pattern, args.cycles, args.leg,
                              follow_at=args.follow, run_up=args.run_up)
        except BaseException:
            scope.stop()
            raise
    if args.command == "lash":
        most = args.pulses * args.pulse
        if args.dry_run:
            print(f"Would turn tracking off and move Dec {args.pulses} x {args.pulse:g}\" ({most / 3600:.2f}°) "
                  f"each way, {args.rounds} times, a picture after each; ends near where it began.")
            # How long, from the measured pace (9 December 2026: 12.2 s a move
            # at 120"/s, 18 s at 7.5"/s, the move itself plus about 12 s of
            # pictures and settling), said before it starts: a 96-move check
            # was guessed at 12 minutes and took 29 with the owner outside.
            moves = 2 * args.rounds * args.pulses
            minutes = moves * (args.pulse / (args.rate or 7.5) + 12) / 60     # no rate: guide pulses, about 7.5"/s
            print(f"About {minutes:.0f} min: {moves} moves.")
            return {"would_move": True, "most_deg": most / 3600, "minutes": round(minutes, 1)}
        if most > 3600:
            raise interface.Refusal("INVALID_REQUEST", "lash moves at most 1° each way.")
        from camera import Camera
        scope = mount.Mount(watch=False)
        try:
            with Camera() as cam:
                return lash(scope, cam, args.pulses, args.pulse, args.rounds, fast=args.rate,
                            axis=mount.RA if args.ra else None, light=args.light, lead_in=not args.full_lead_in)
        except BaseException:
            scope.stop()
            raise
    if args.dry_run:
        found = plan(args.name, site)
        print(f"Would turn to {found['landmark']}: bearing {found['bearing_deg']:.1f}°, "
              f"{found['height_deg']:.1f}° up, on the {found['pier_side']} side.")
        return found, found["warnings"]
    scope = mount.Mount()
    try:
        return check(args.name, scope, site, watch=args.watch)
    except BaseException:
        scope.stop()     # never leave a motor running after an error or Ctrl+C
        raise


if __name__ == "__main__":
    main()
