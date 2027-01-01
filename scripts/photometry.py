#!/usr/bin/env python3
"""One star's brightness in a session's frames, measured with Photutils
against a fixed set of comparison stars: a point a frame, each with its error.

    ./ty photometry frames/ssy-237913154949424640/20261231-215000
    ./ty photometry frames/Tabby/20261128-195313 --star Tabby
    ./ty photometry SESSION --new-stars     choose the comparison stars again

Every frame taken is calibrated with its own masters (refused without them)
and measured by itself: never stacked, resampled or cleaned. The quality
pass's pick for pictures is not used: a soft or cloudy frame is a point marked
so. A field's first usable night also fixes the camera, exposure and gain its
later nights are taken with.
The comparison and check stars are chosen once for a field and filter
(frames/FIELD/comparison-FILTER.json) and kept, so one night compares with
another; the check stars are never in the comparison, and say how far the
night can be trusted. The aperture is one size for the whole session, wide
enough for its softest frames: on 8 December 2026 apertures under about 2.3
times the star's width moved Tabby's star by up to 53 mmag
(docs/nights/2026-12-08/tabby-aperture-check.md).

Kept as photometry.json in the session. For a star another project asked for
(askedfor.py) the run also goes into its results file in the shared folder.
Magnitudes are on Gaia G's scale by the comparison stars, in the filter used:
good for change, not a standard magnitude. Times are the middle of each
exposure, UTC here on Earth, not barycentric. Nothing here moves the mount.
"""
import argparse
import functools
import json
import math
import re
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import interface
import jobs
import records

COMPARISONS = 8              # stars in the comparison; as many again are checks
BRIGHTER_REACH = 2.0         # comparison and check stars may be this many times NEAR_MAG brighter than the star
NEAR_MAG = 1.2               # comparison stars within this many magnitudes of the star...
NEAR_COLOUR = 0.6            # ...and this much Gaia BP-RP
EDGE = 150                   # pixels: comparison stars keep this far from the frame's edge
BOX = 60                     # pixels either side a star is looked for, from its place on the first frame
RADII = tuple(range(6, 42, 2))
WIDE = 2.5                   # aperture radius in star widths (FWHM), of the session's softest tenth
SKY = (46, 62)               # pixels: the sky's ring
FULL = 3800                  # raw counts of 4095: at or above, the star may have filled the camera's range
SOFT = 1.5                   # a frame this many times the session's usual star width is doubtful
LOST = 0.3                   # magnitudes of light lost (cloud) that make a frame doubtful and choose no comparison stars
NOISIER = 2.0                # a frame whose error is this many times the run's usual is doubtful (cloud, soft stars)
BEYOND_NOISE = 1.5           # check stars wandering this many times what their own noise predicts: something else moved
GROUP = 10                   # frames averaged when a run is judged
LEAST = 15                   # good points a run needs
STEADY = 0.02                # magnitudes: check stars wandering more than this, averaged by GROUP, make a run doubtful
MOVED = 0.015                # magnitudes the check stars' level may differ from the other nights'
GAP = 5                      # minutes between good points that count as not watched
FADE = 0.03                  # the shallowest fade called one, when it is also 3 times its error
GAIA_NEAR = 3.0              # arcseconds: the Gaia star at the target's place
WORKERS = 3


# --- one frame, in a worker --------------------------------------------------

def electrons_per_count(gain):
    """The 183M's, from the sensor's figures (instrument.PHOTOMETRY_GAIN), not yet measured."""
    return 3.66 * 100 / gain


def find(image, places):
    """Where the stars are in this frame: the places moved by the one shift
    most of them agree on, then each fitted. (places, widths), or None when
    under half the stars are there."""
    from photutils.psf import fit_2dgaussian
    from scipy.ndimage import uniform_filter
    shifts = []
    for x, y in places:
        x0, y0 = int(round(x)) - BOX, int(round(y)) - BOX
        box = image[max(y0, 0):y0 + 2 * BOX + 1, max(x0, 0):x0 + 2 * BOX + 1]
        if min(box.shape) < BOX:
            continue
        smooth = uniform_filter(box, 5)
        j, i = np.unravel_index(np.argmax(smooth), smooth.shape)
        if smooth[j, i] > np.median(smooth) + 5 * 1.4826 * np.median(np.abs(smooth - np.median(smooth))):
            shifts.append((i + max(x0, 0) - x, j + max(y0, 0) - y))
    if len(shifts) < len(places) / 2:
        return None
    shift = np.median(shifts, axis=0)
    near = np.hypot(*(np.array(shifts) - shift).T) < 6
    if near.sum() < len(places) / 2:
        return None
    start = np.asarray(places) + np.median(np.array(shifts)[near], axis=0)
    out, widths = [], []
    for x, y in start:
        place, width = (x, y), np.nan
        x0, y0 = int(round(x)) - 15, int(round(y)) - 15
        box = image[max(y0, 0):y0 + 31, max(x0, 0):x0 + 31]
        if box.shape == (31, 31):
            fit = fit_2dgaussian(box - np.median(box), xypos=[(x - x0, y - y0)], fwhm=6.0, fix_fwhm=False,
                                 fit_shape=(25, 25)).results
            fx, fy, fw = float(fit["x_fit"][0]) + x0, float(fit["y_fit"][0]) + y0, float(fit["fwhm_fit"][0])
            if math.hypot(fx - x, fy - y) < 6 and 1.5 < fw < 25:
                place, width = (fx, fy), fw
        out.append(place)
        widths.append(width)
    return (np.array(out), np.array(widths)) if np.isfinite(widths).sum() >= len(places) / 2 else None


def light(image, raw, places, per_count):
    """Each star's light in every one of RADII, its error from the light
    itself and the sky's own scatter, and its highest raw count."""
    from astropy.stats import SigmaClip
    from photutils.aperture import ApertureStats, CircularAnnulus, CircularAperture, aperture_photometry
    ring = ApertureStats(image, CircularAnnulus(places, *SKY), sigma_clip=SigmaClip(3.0))
    sky, noise, count = (np.atleast_1d(np.asarray(v, float)) for v in (ring.median, ring.std, ring.sum_aper_area.value))
    table = aperture_photometry(image, [CircularAperture(places, r) for r in RADII])
    area = math.pi * np.array(RADII, float)[None, :] ** 2
    flux = np.array([np.asarray(table[f"aperture_sum_{k}"], float) for k in range(len(RADII))]).T - sky[:, None] * area
    error = np.sqrt(np.clip(flux, 0, None) / per_count + area * noise[:, None] ** 2
                    + area ** 2 * noise[:, None] ** 2 / count[:, None])
    peak = [float(raw[max(int(y) - 6, 0):int(y) + 7, max(int(x) - 6, 0):int(x) + 7].max(initial=0)) for x, y in places]
    return flux, error, peak


def sky_places(image, stars, hint):
    """The stars' places by plate-solving this frame, and the solve."""
    import depth
    import solve
    h, w = (n // 2 * 2 for n in image.shape)
    small = image[:h, :w].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    found = solve.solve(small, *hint, radius=5)
    if not found or "cd" not in found:
        return None, None, small.shape
    wcs = depth.wcs_from(found, small.shape)
    x, y = wcs.world_to_pixel_values([s[0] for s in stars], [s[1] for s in stars])
    return np.column_stack([2 * np.asarray(x) + 0.5, 2 * np.asarray(y) + 0.5]), wcs, small.shape


def one(path, stars, places, hint):
    """One frame: every star's light, or why not."""
    import stacking
    raw, head = stacking.load_light(path)
    exposure, gain = float(head["EXPTIME"]), int(float(head["GAIN"]))
    image = stacking._calibration(exposure, gain, stacking.worker_cards(head)).apply(raw)
    began = datetime.fromisoformat(head["DATE-OBS"]).replace(tzinfo=timezone.utc)
    row = {"frame": Path(path).name, "utc": (began + timedelta(seconds=exposure / 2)).isoformat()}
    got = find(image, places)
    if got is None:                      # moved far, or the mount swung over: ask the sky
        again, _, _ = sky_places(image, stars, hint)
        got = None if again is None else find(image, again)
    if got is None:
        return dict(row, why="the stars were not found")
    where, widths = got
    inside = ((where > SKY[1] + 1) & (where < np.array(image.shape[::-1]) - SKY[1] - 1)).all(axis=1)
    if not inside[0]:
        return dict(row, why="the star was at the frame's edge")
    # A comparison or check star off this frame is left blank: pointings differ by minutes of arc.
    flux, error, peak = np.full((len(where), len(RADII)), np.nan), np.full((len(where), len(RADII)), np.nan), np.zeros(len(where))
    flux[inside], error[inside], peak[inside] = light(image, raw, where[inside], electrons_per_count(gain))
    peak = peak.tolist()
    return dict(row, fwhm=float(np.nanmedian(widths)), flux=flux.tolist(), error=error.tolist(), peak=peak)


# --- which stars -------------------------------------------------------------

def book_of(session, band, target):
    """(the kept comparison stars' file for this star, what its own files' names end with). The first star measured in a folder has the
    plain names; another has its own. On 31 December 2026 a second star in M81's folder was given the first one's magnitude,
    as the kept list begins with the star it was made for."""
    from vet import separation
    plain = session.parent / f"comparison-{band or 'none'}.json"
    for path in [plain, *sorted(session.parent.glob(f"comparison-{band or 'none'}-at-*.json"))]:
        held = records.read(path, None)
        if held and separation(target["ra"], target["dec"], *(np.array([held["stars"][0][k]]) for k in (0, 1)))[0] <= GAIA_NEAR:
            return path, path.stem.removeprefix(plain.stem)
    if not plain.exists():
        return plain, ""
    own = f"-at-{target['ra']:.4f}{target['dec']:+.4f}"
    return plain.with_name(f"{plain.stem}{own}.json"), own


def brightness(image, raw, gaia, xy, spot, per_count):
    """About how bright the light at `spot` is, in Gaia's G, from this frame's own stars: for a new star, which Gaia has not got.
    None when nothing stands out there."""
    away = np.array(image.shape[::-1]) - SKY[1] - 1
    ok = ((xy > SKY[1] + 1) & (xy < away)).all(axis=1) & (gaia[:, 2] > 10) & (gaia[:, 2] < 16)
    if ok.sum() < 6 or not ((np.array(spot) > SKY[1] + 1) & (np.array(spot) < away)).all():
        return None
    flux, error, peak = light(image, raw, np.vstack([[spot], xy[ok]]), per_count)
    k = RADII.index(12)
    fine = (np.array(peak[1:]) < FULL) & (flux[1:, k] > 5 * error[1:, k])
    if fine.sum() < 6 or flux[0, k] < 5 * error[0, k]:
        return None
    return float(np.median(gaia[ok][fine, 2] + 2.5 * np.log10(flux[1:, k][fine])) - 2.5 * math.log10(flux[0, k]))


def choose(stars, xy, shape, target, known=()):
    """(the target's Gaia row, the rows to compare it with): stars alone, about
    as bright and as coloured, off the edge, none of them a known variable,
    nearest in brightness first."""
    from variables import placed
    from vet import separation
    apart = separation(target["ra"], target["dec"], stars[:, 0], stars[:, 1])
    t = int(np.argmin(apart))
    if apart[t] <= GAIA_NEAR:
        me = stars[t]
    elif target.get("G") is not None:        # a new star, measured where it was said to be
        me = np.array([target["ra"], target["dec"], target["G"], np.nan])
    else:
        raise interface.Refusal("TARGET_UNKNOWN", f"No Gaia star within {GAIA_NEAR:g}\" of {target['name']}'s place, and no light "
                                "to measure there in the first good frame.")

    class Flat:                          # placed() asks a WCS; these places are known already
        world_to_pixel_values = staticmethod(lambda *_: (xy[:, 0], xy[:, 1]))
    # Brighter stars reach further than fainter ones (SignalSearchYoke, 21 December 2026: brighter checks,
    # so their noise says less and a smaller wander can be told): BRIGHTER_REACH times as far on the bright
    # side, nearest by that stretched distance first. Saturated ones are dropped later (FULL). A field's
    # stars, once kept, stay: this chooses only for a new field (or --new-stars).
    rows, where, alone = placed(stars, Flat, shape, brightest=me[2] - BRIGHTER_REACH * NEAR_MAG, faintest=me[2] + NEAR_MAG)
    ok = alone & (separation(me[0], me[1], rows[:, 0], rows[:, 1]) > 60)
    ok &= ((where > EDGE) & (where < np.array(shape[::-1]) - EDGE)).all(axis=1)
    if np.isfinite(me[3]):
        ok &= np.abs(rows[:, 3] - me[3]) <= NEAR_COLOUR
    for v in known:
        ok &= separation(v["ra"], v["dec"], rows[:, 0], rows[:, 1]) > 6
    away = rows[:, 2] - me[2]
    stretched = np.where(away < 0, -away / BRIGHTER_REACH, away)
    order = [i for i in np.argsort(stretched) if ok[i]][:2 * COMPARISONS + 4]
    if len(order) < 6:
        raise interface.Refusal("NO_SESSION", f"Only {len(order)} stars to compare {target['name']} with; 6 are needed. It is "
                                f"magnitude {me[2]:.1f}, and this field has {max(0, int((np.abs(stars[:, 2] - me[2]) <= NEAR_MAG).sum()) - 1)} "
                                f"other stars within {NEAR_MAG:g} of that; they must also be about its colour and stand alone.")
    return me, rows[order]


def source_ids(stars, get=None):
    """Each star's Gaia DR3 source number, as text; its place where the catalogue does not answer."""
    import requests
    from vet import separation
    out = [f"{s[0]:.6f} {s[1]:+.6f}" for s in stars]
    try:
        reply = (get or requests.get)("https://vizier.cds.unistra.fr/viz-bin/asu-tsv", timeout=(10, 60), params={
            "-source": "I/355/gaiadr3", "-c": f"{stars[0][0]:.5f} {stars[0][1]:+.5f}", "-c.rd": "1.2",
            "-out": "Source,RA_ICRS,DE_ICRS", "-out.max": "20000",
            "Gmag": f"{np.min(stars[:, 2]) - 0.1:.2f}..{np.max(stars[:, 2]) + 0.1:.2f}"})
        reply.raise_for_status()
    except requests.RequestException:
        return out
    found = [line.split("\t") for line in reply.text.splitlines() if line[:1].isdigit() and line.count("\t") == 2]
    if found:
        at = np.array([[float(f[1]), float(f[2])] for f in found])
        for i, s in enumerate(stars):
            apart = separation(s[0], s[1], at[:, 0], at[:, 1])
            if apart.min() < 1:
                out[i] = found[int(np.argmin(apart))][0].strip()
    return out


def sharing(me,stars, radius_arcsec):
    """The share of the aperture's light that is other stars'."""
    from vet import separation
    near = separation(me[0], me[1], stars[:, 0], stars[:, 1])
    others = stars[(near > 0.5) & (near < radius_arcsec)]
    return float(np.sum(10 ** (-0.4 * (others[:, 2] - me[2]))))


def steady(mags):
    """Which candidate stars hold still against the rest: each against the
    mean of the others, the worst left out until none stands far above the usual."""
    keep = list(range(mags.shape[1]))
    while len(keep) > 6:
        spread = np.array([np.nanstd(mags[:, i] - np.nanmean(mags[:, [k for k in keep if k != i]], axis=1)) for i in keep])
        worst = int(np.argmax(spread))
        if spread[worst] <= 2.5 * np.median(spread):
            break
        keep.pop(worst)
    return keep


# --- a session ---------------------------------------------------------------

def scintillation(exposure, airmass, aperture_mm=150):
    """The air's flicker, magnitudes (Young's formula, sea level)."""
    return 1.0857 * 0.09 * (aperture_mm / 10) ** (-2 / 3) * airmass ** 1.75 / math.sqrt(2 * exposure)


def groups(values, size=GROUP):
    """The medians of successive `size` frames or a few more, every frame in one of them."""
    n = len(values) // size
    return np.array([np.median(v) for v in np.array_split(np.asarray(values, float), n)]) if n else np.array([])


def points(rows, pick, comparison, checks, levels):
    """Each measured frame's magnitudes at one aperture: the star and the
    checks against the comparison's summed light. `levels` (each star's own
    magnitude) says what that light stands for, so a night with one of the
    comparison stars off its frame is on the same scale as the others."""
    flux = np.array([np.array(r["flux"])[:, pick] for r in rows])
    error = np.array([np.array(r["error"])[:, pick] for r in rows])
    total = flux[:, comparison].sum(axis=1)
    zero = -2.5 * math.log10(float(np.sum(10 ** (-0.4 * np.asarray(levels)[comparison]))))
    with np.errstate(invalid="ignore", divide="ignore"):
        mags = zero - 2.5 * np.log10(flux / total[:, None])
        noise = 1.0857 * np.sqrt((error / flux) ** 2
                                 + ((error[:, comparison] ** 2).sum(axis=1) / total ** 2)[:, None])
    return mags[:, 0], noise[:, 0], mags[:, checks], total, noise[:, checks]


def judge(mag, good, checks, exposure_flaws, others, limit=STEADY, check_noise=None):
    """(quality, why, figures) of a run, from its good points and its check
    stars, which may wander by `limit`."""
    flaws, figures = list(exposure_flaws), {"check_scatter": None, "check_expected": None, "check_level": None, "check_moved": None,
                              "check_spread": None}
    if good.sum() < LEAST:
        return "bad", f"{int(good.sum())} good points, {LEAST} needed", figures
    here = np.isfinite(checks[good]).all(axis=0)          # the check stars on every good frame
    if here.sum() < 3:
        return "bad", f"{int(here.sum())} check stars on the frames, 3 needed", figures
    own = checks[good][:, here] - np.median(checks[good][:, here], axis=0)
    wander = np.array([groups(own[:, i]) for i in range(own.shape[1])])
    if wander.shape[1] < 2:
        flaws.append(f"{int(good.sum())} good points are too few to show that it held steady, {2 * GROUP} needed")
    else:
        figures["check_scatter"] = round(float(np.median(np.std(wander, axis=1, ddof=1))), 4)
        # What their own light predicts for a group's median (1.25 x the mean's error), apart from the
        # science's limit: beyond their noise something moved (flat, pointing); within it they are only faint.
        expected = None if check_noise is None else \
            1.25 * float(np.nanmedian(check_noise[good][:, here])) / math.sqrt(GROUP)
        if expected and figures["check_scatter"] > BEYOND_NOISE * expected:
            flaws.append(f"the check stars wandered {figures['check_scatter']:.3f} mag, more than their noise "
                         f"predicts ({expected:.3f})")
        elif expected is None and figures["check_scatter"] > limit:
            flaws.append(f"the check stars wandered {figures['check_scatter']:.3f} mag, {limit:.3f} allowed")
        # Within their noise the run is sound, only faint: SignalSearchYoke asked (21 December 2026) for the
        # run to be flagged only beyond the noise, with the two figures side by side.
        figures["check_expected"] = None if expected is None else round(expected, 4)
    levels = np.where(here, np.median(checks[good], axis=0), np.nan)
    figures["check_level"] = [None if not np.isfinite(v) else round(float(v), 4) for v in levels]
    before = np.array([[np.nan if v is None else v for v in o["check_level"]] for o in others if o.get("check_level")], float)
    shared = here & np.isfinite(before).any(axis=0) if len(before) else np.zeros(len(here), bool)
    if shared.sum() >= 3:
        # Together (the comparison changed) and against each other (what one star's level is
        # worth from night to night: the target is one star too), a lone variable star aside.
        shift = levels[shared] - np.nanmedian(before[:, shared], axis=0)
        moved = float(np.median(shift))
        apart = float(1.4826 * np.median(np.abs(shift - moved)))
        figures |= {"check_moved": round(moved, 4), "check_spread": round(apart, 4)}
        # A night's level carries its own noise (its checks' error over its good frames, twice for a
        # difference): the fixed limits are raised to 1.5 times that where the checks are faint.
        level_noise = 0.0 if check_noise is None else BEYOND_NOISE * math.sqrt(2) * 1.25 * float(
            np.nanmedian(check_noise[good][:, shared])) / math.sqrt(max(int(good.sum()), 1))
        allowed_moved, allowed_apart = max(min(MOVED, limit), level_noise), max(limit, level_noise)
        if abs(moved) > allowed_moved:
            flaws.append(f"the check stars stand {moved:+.3f} mag from the other nights, {allowed_moved:.3f} allowed")
        if apart > allowed_apart:
            flaws.append(f"the check stars moved {apart:.3f} mag against each other since the other nights, "
                         f"{allowed_apart:.3f} allowed")
    elif len(before):
        flaws.append("too few check stars shared with the other nights to compare them")
    return ("doubtful" if flaws else "good"), "; ".join(flaws) or None, figures


def told(mag, noise, good, figures, usual, quality, depth=None, whole=False):
    """(what a run shows, in words, the shallowest fade it could have shown),
    against the star's `usual` levels (one a good night outside its events).
    It speaks only for the minutes it watched (coverage). "no fade" needs a
    good run that could have shown one of `depth`; short of that it is
    "inconclusive", never "no fade" (20 December 2026)."""
    steps = groups(mag[good])
    if quality == "bad" or not len(steps):
        return "inconclusive", "could not be judged", None
    doubt = "" if quality == "good" else " (a doubtful run)"
    # A step's error: its own frames', and how far the check stars wandered.
    within = math.hypot(max(figures.get("check_scatter") or 0.0, 0.003), 1.25 * float(np.median(noise[good])) / math.sqrt(GROUP))
    if len(usual) < 2:
        change = float(steps.max() - steps.min())
        if change >= max(4.5 * within, FADE):     # between two extremes of many, so more than three
            return "change", f"its brightness changed by {change:.3f} mag during the run; no usual level measured yet{doubt}", None
        return ("inconclusive", f"steady to {change:.3f} mag during the run; no usual level measured yet, "
                f"so a fade cannot be ruled out{doubt}", None)
    if whole and len(steps) >= 2:
        # The run lies wholly inside an event longer than it (a 4.8 h eclipse, SignalSearchYoke, 21 December
        # 2026): the whole run is one level, its error its groups' scatter, and the checks', over their number.
        within = math.hypot(float(np.std(steps, ddof=1)), max(figures.get("check_scatter") or 0.0, 0.003)) / math.sqrt(len(steps))
        steps = np.array([float(np.mean(steps))])
    level = float(np.median(usual))
    error = math.hypot(within, float(np.std(usual, ddof=1)), figures.get("check_moved") or 0.0, figures.get("check_spread") or 0.0)
    deepest, least = float(steps.max() - level), max(3 * error, FADE)
    if deepest >= least:
        return "fade", f"fade seen: {deepest:.3f} mag below its usual {level:.3f} at the deepest, error {error:.3f}{doubt}", round(least, 3)
    seen = f"never more than {max(deepest, 0):.3f} mag below its usual {level:.3f}, and a fade under {least:.3f} mag would not have shown"
    if quality != "good":
        return "inconclusive", f"inconclusive (a doubtful run): {seen}", round(least, 3)
    if depth and depth < least:
        return "inconclusive", f"inconclusive: {seen}; {depth:g} is expected", round(least, 3)
    return "no fade", f"no fade seen while it was watched: {seen}", round(least, 3)


def coverage(events, times):
    """How much of each event the good points (`times`) watched: nothing is
    counted across a gap of more than GAP minutes."""
    import askedfor
    out = []
    for e in events:
        start, end = askedfor.when(e["start"]), askedfor.when(e["end"])
        inside = [t for t in times if start <= t <= end]
        steps = [(b - a).total_seconds() / 60 for a, b in zip(inside, inside[1:])]
        row = {"what": e["what"], "start": e["start"], "end": e["end"],
               "minutes": round(sum(s for s in steps if s <= GAP), 1), "longest_gap_minutes": round(max(steps, default=0), 1)}
        if e.get("middle"):              # with none it is a visit inside something longer
            middle = askedfor.when(e["middle"])
            row |= {"share": round(row["minutes"] / ((end - start).total_seconds() / 60), 2),
                    "middle_watched": any(a <= middle <= b and (b - a).total_seconds() / 60 <= GAP
                                          for a, b in zip(inside, inside[1:]))}
        out.append(row)
    return out


def stars_used(book):
    """What makes two nights' levels one scale: the comparison and check stars, and what each stands for."""
    return json.dumps([book["levels"], book["comparison"], book["checks"]])


def comparable(run, book):
    """Whether a measured run belongs to the field's series: the same stars, camera, telescope, exposure and gain."""
    return bool(book and book.get("taken_with") and run.get("stars_used") == stars_used(book)
                and run.get("taken_with") == book["taken_with"])


def clock_known(session):
    """Whether the computer's clock was right when the run began: "unknown" is not."""
    try:
        return ((json.loads((session / "session.json").read_text(encoding="utf-8")).get("clock") or {})
                .get("synchronized")) is True
    except (OSError, ValueError):
        return False


PLACE = re.compile(r"^(\d{1,3}(?:\.\d+)?)[ ,]+([-+]?\d{1,2}(?:\.\d+)?)$")       # RA and Dec, degrees


def target_of(session, name=None):
    import askedfor
    import mount
    name = name or session.parent.name
    if place := PLACE.match(name):      # a star with no name of its own, by where it is
        return {"name": f"star at {place[1]} {place[2]}", "ra": float(place[1]), "dec": float(place[2])}, None
    asked = askedfor.request(name)
    found = asked or mount.find_target(name)
    return {"name": found["name"] if asked else found["id"], "ra": found["ra"], "dec": found["dec"]}, asked


def measure(session, name=None, new_stars=False, say=print):
    import askedfor
    import depth
    import requests
    import stacking
    import vet
    from astropy.io import fits
    import restack
    session = Path(restack.find_session(str(session))).resolve()
    target, asked = target_of(session, name)
    # Every frame with a good sensor temperature, not the quality pass's pick: that leaves
    # the softest out for a sharp picture, and here each frame is judged for its light.
    everything = sorted(session.glob("light-*.fits"))
    frames = stacking.on_target(everything, say)
    if not frames:
        raise interface.Refusal("NO_SESSION", f"No frames to measure in {session}.")
    stacking.require_frames(frames, "Photometry")
    heads = [fits.getheader(f, 1) for f in frames]
    made = {tuple(h.get(k) for k in ("INSTRUME", "TELESCOP", "FILTER", "EXPTIME", "GAIN")) for h in heads}
    if len(made) > 1:
        raise interface.Refusal("INVALID_REQUEST", f"{session.name} mixes cameras, filters or exposures: {sorted(made, key=str)}")
    head = heads[0]
    band, exposure, gain = head.get("FILTER"), float(head["EXPTIME"]), int(float(head["GAIN"]))
    hint = target["ra"], target["dec"]
    taken_with = {"camera": head.get("INSTRUME"), "train": head.get("TELESCOP"), "exposure_s": exposure, "gain": gain}
    calibration = stacking._calibration(exposure, gain, stacking.worker_cards(head))
    for first in frames[::max(1, len(frames) // 6)]:         # the first may be cloud
        raw, _ = stacking.load_light(first)
        places, wcs, small = sky_places(calibration.apply(raw), [hint], hint)
        if places is not None:
            break
    else:
        raise interface.Refusal("PLATE_SOLVE_FAILED", f"No frame tried of {session.name} would plate-solve.")
    scale = 1800 * math.sqrt(abs(np.linalg.det(wcs.wcs.cd)))       # arcsec a raw pixel: the solve is of 2x2 blocks

    def place(stars):
        x, y = wcs.world_to_pixel_values(stars[:, 0], stars[:, 1])
        return np.column_stack([2 * np.asarray(x) + 0.5, 2 * np.asarray(y) + 0.5])

    ra, dec = (float(v) for v in wcs.wcs.crval)
    around = math.hypot(*small) * 2 * scale / 3600 / 2
    gaia = depth.gaia(ra, dec, round(around + 0.01, 2))
    book, ending = book_of(session, band, target)
    kept = None if new_stars else records.read(book, None)
    if kept:
        stars = np.array([[np.nan if v is None else v for v in s] for s in kept["stars"]], float)
        comparison, checks = kept["comparison"], kept["checks"]
        if any(" " in i for i in kept["ids"]):           # the catalogue did not answer last time
            kept["ids"] = source_ids(stars)
            records.write(book, kept)
    else:
        try:
            known = vet.variables(ra, dec, around)
        except requests.RequestException as problem:
            say(f"VSX not asked ({problem.__class__.__name__}): a known variable may be among the comparison stars")
            known = []
        if PLACE.match(name or ""):
            spot = place(np.array([[target["ra"], target["dec"]]]))[0]
            target["G"] = brightness(calibration.apply(raw), raw, gaia, place(gaia), spot, electrons_per_count(gain))
        me, others = choose(gaia, place(gaia), raw.shape, target, known)
        stars, comparison, checks = np.vstack([me, others]), None, None
    say(f"{target['name']}, {session.name}: {len(frames)} frames of {exposure:g} s in {band or 'no filter'}, "
        f"{len(stars) - 1} stars to compare with")
    rows = [{"frame": f.name, "utc": (datetime.fromisoformat(h["DATE-OBS"]).replace(tzinfo=timezone.utc)
                                      + timedelta(seconds=float(h["EXPTIME"]) / 2)).isoformat(),
             "why": "the sensor was not at its temperature"}
            for f in everything if f not in set(frames) for h in [fits.getheader(f, 1)]]
    with ProcessPoolExecutor(min(WORKERS, stacking.cores()), initializer=stacking.end_with_parent) as pool:
        work = functools.partial(one, stars=stars[:, :2].tolist(), places=place(stars), hint=hint)
        for i, row in enumerate(pool.map(work, map(str, frames)), 1):
            rows.append(row)
            if i % 20 == 0 or i == len(frames):
                say(f"  measured {i} of {len(frames)} frames")
    seen = [r for r in rows if "flux" in r]
    if len(seen) < 2:
        raise interface.Refusal("NO_USABLE_FRAMES", f"{target['name']} was found in {len(seen)} of {len(rows)} frames.")
    widths = np.array([r["fwhm"] for r in seen])
    sharp = widths <= SOFT * np.median(widths)
    pick = int(np.argmin(np.abs(np.array(RADII) - WIDE * np.percentile(widths[sharp], 90))))
    # Cloud and soft frames are kept as points, but choose nothing.
    bright = np.array([np.nansum(np.array(r["flux"])[1:, pick]) for r in seen])
    clear = [r for r, ok in zip(seen, sharp & (bright >= 10 ** (-0.4 * LOST) * np.percentile(bright, 90))) if ok]
    if comparison is None:
        every = np.array([np.array(r["flux"])[1:, pick] for r in clear])
        full = np.array([r["peak"][1:] for r in clear]).max(axis=0) >= FULL
        with np.errstate(invalid="ignore", divide="ignore"):
            usable = np.flatnonzero(~full & (np.nan_to_num(every) > 0).all(axis=0))
            if len(usable) < 6:
                raise interface.Refusal("NO_USABLE_FRAMES", f"Only {len(usable)} comparison stars can be used (too bright or lost).")
            still = [int(usable[i]) + 1 for i in steady(-2.5 * np.log10(every[:, usable]))][:2 * COMPARISONS]
        comparison, checks = still[0::2], still[1::2]
    everyone = list(range(1, len(stars)))
    if kept:
        levels = np.array([np.nan if v is None else v for v in kept["levels"]], float)
    else:
        # The comparison's light stands for its Gaia magnitudes on this first
        # night; each star's own level on that scale is then kept.
        _, _, first, _, _ = points(clear, pick, comparison, everyone, stars[:, 2])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)          # a star never on the frame
            levels = np.concatenate([[np.nan], np.nanmedian(first, axis=0)])
    there = np.isfinite(np.array([np.array(r["flux"])[:, pick] for r in clear])).mean(axis=0) >= 0.9
    used = [k for k in comparison if there[k]]
    if len(used) < 4:
        raise interface.Refusal("NO_USABLE_FRAMES", f"Only {len(used)} of the field's comparison stars are on these frames; 4 "
                                "are needed. The pointing differs too much from the first night's.")
    mag, noise, check, total, check_noise = points(seen, pick, used, checks, levels)
    lost = -2.5 * np.log10(np.clip(np.nan_to_num(total), 1, None) / np.nanpercentile(total, 90))
    quality, why = [], []
    for i, r in enumerate(seen):
        if not np.isfinite(mag[i]) or not np.isfinite(noise[i]):
            q, w = "bad", "no light measured"
        elif max(r["peak"][k] for k in [0, *used]) >= FULL:
            q, w = "bad", "the star or a comparison star filled the camera's range"
        elif r["fwhm"] > SOFT * np.median(widths):
            q, w = "doubtful", f"soft stars ({r['fwhm']:.1f} px)"
        elif lost[i] > LOST:
            # Measured, 20 December 2026 (the March giant, 364 frames): its check stars wandered 0.003-0.008
            # mag in groups losing under 0.1 mag of light, 0.015-0.02 at 0.2-0.35, and 0.03-0.055 at 0.6-1.0:
            # cloud that thick is patchy across the field and differential photometry does not cancel it.
            q, w = "doubtful", f"{lost[i]:.1f} mag of light lost (cloud)"
        elif noise[i] > NOISIER * np.nanmedian(noise):
            q, w = "doubtful", f"{NOISIER:g} times the run's usual error"
        else:
            q, w = "good", None
        quality.append(q)
        why.append(w)
    good = np.array([q == "good" for q in quality])
    from starwatch import altitude
    middle = datetime.fromisoformat(seen[len(seen) // 2]["utc"])
    up = altitude(target, middle.timestamp() / 86400 + 2440587.5)
    noise = np.hypot(noise, scintillation(exposure, 1 / max(math.sin(math.radians(up)), 0.2)))
    # What the check stars really scatter, when that is more than the sum says.
    if good.sum() >= LEAST:
        # Each check star's scatter against its own predicted noise, not the target's: fainter checks
        # would otherwise swell the target's error by their brightness alone (21 December 2026).
        with np.errstate(invalid="ignore", divide="ignore"):
            ratio = np.std(check[good], axis=0, ddof=1) / np.nanmedian(check_noise[good], axis=0)
        if np.isfinite(ratio).any():
            noise = noise * max(1.0, float(np.nanmedian(ratio)))
    flaws = []
    if getattr(calibration, "flat_other_gain", False):
        flaws.append("its flat was taken at another gain")
    if not clock_known(session):
        flaws.append("the computer's clock was not known to be right")
    shared = sharing(stars[0], gaia, RADII[pick] * scale)
    if shared > 0.02:
        flaws.append(f"other stars give {100 * shared:.0f}% as much light in its aperture, so a fade looks shallower")
    fresh = kept is None
    if fresh:
        kept = {"stars": [[None if not np.isfinite(v) else float(v) for v in s] for s in stars],
                "levels": [None if not np.isfinite(v) else round(float(v), 4) for v in levels],
                "ids": source_ids(stars), "comparison": comparison, "checks": checks, "chosen_from": session.name}
    series = kept.get("taken_with")
    if series and series != taken_with:
        flaws.append(f"taken with {exposure:g} s at gain {gain} on {taken_with['train']}, its other nights with "
                     f"{series['exposure_s']:g} s at gain {series['gain']} on {series['train']}: not one series")
    mine = {**kept, "taken_with": taken_with}
    others = [o for p in session.parent.glob(f"*/photometry{ending}.json") if p.parent != session
              for o in [records.read(p, {})] if comparable(o, mine) and o.get("quality") == "good"]
    # A shallow eclipse needs a steadier night: a tenth of its depth.
    depths = [e["depth"] for e in (asked or {}).get("events", []) if e.get("depth")]
    limit = min([STEADY, *(d / 10 for d in depths)])
    verdict, reason, figures = judge(mag, good, check, flaws, others, limit, check_noise)
    if figures.get("check_scatter") is not None:
        # Where the check stars wandered, beside what could cause it: the light lost (cloud), the stars'
        # width (focus, seeing) and the sky's level, each a group of GROUP good frames.
        here = np.isfinite(check[good]).all(axis=0)
        own = check[good][:, here] - np.median(check[good][:, here], axis=0)
        kept_rows = [r for r, g in zip(seen, good) if g]
        say("check stars by group: start, their spread (mag), light lost (mag), FWHM (px), sky level")
        for k in range(0, len(kept_rows) - GROUP + 1, GROUP):
            part = slice(k, k + GROUP)
            sky = float(np.mean([r.get("background", np.nan) for r in kept_rows[part]]))
            say(f"  {kept_rows[k]['utc'][11:19]}  {float(np.median(np.abs(own[part].mean(axis=0)))):.4f}  "
                f"{float(np.mean(lost[good][part])):.3f}  {float(np.mean([r['fwhm'] for r in kept_rows[part]])):.2f}  "
                + (f"{sky:.0f}" if np.isfinite(sky) else "not recorded"))
    if verdict != "bad" and not series:      # the field's series: every later night is taken and measured this way
        records.write(book, mine, stamp=True)
    peak = [int(max(r["peak"][0] for r in seen)), int(max(r["peak"][k] for r in seen for k in used))]
    utc = lambda t: datetime.fromisoformat(t).strftime("%Y-%m-%dT%H:%M:%SZ")      # noqa: E731
    out = [{"utc": utc(r["utc"]), "mag": None, "error": None, "quality": "bad", "why": r["why"]} for r in rows if "flux" not in r]
    for r, m, e, q, w, cm, ce in zip(seen, mag, noise, quality, why, check, check_noise):
        fine = np.isfinite(m) and np.isfinite(e)
        # The check stars' own magnitudes and errors each frame, kept so what their wander is worth
        # (BEYOND_NOISE) can be measured by planting drifts in them (fadestudy.py, 21 December 2026).
        keep = lambda v: [round(float(x), 4) if np.isfinite(x) else None for x in v]      # noqa: E731
        out.append({"utc": utc(r["utc"]), "mag": round(float(m), 4) if fine else None,
                    "error": round(float(e), 4) if fine else None, "quality": q, **({"why": w} if w else {}),
                    "checks": keep(cm), "check_errors": keep(ce)})
    out.sort(key=lambda p: p["utc"])
    # Which nights were in an event is worked out from the request as it is now, for every night, as the planner does.
    during = lambda run: askedfor.events_in(asked, askedfor.when(run["start"]), askedfor.when(run["end"])) if asked else []  # noqa: E731
    events = during({"start": out[0]["utc"], "end": out[-1]["utc"]})
    usual = [o["level"] for o in others if not during(o) and o.get("level") is not None]
    # A run wholly inside one event is judged as one level (its mean), not by its deepest few minutes.
    inside = bool(events) and any(askedfor.when(e["start"]) <= askedfor.when(out[0]["utc"])
                                  and askedfor.when(out[-1]["utc"]) <= askedfor.when(e["end"]) for e in events)
    shows, found, least = told(mag, noise, good, figures, usual, verdict, max((e.get("depth") or 0 for e in events), default=0),
                               whole=inside)
    watched = coverage(events, [askedfor.when(p["utc"]) for p in out if p["quality"] == "good"])
    for w in watched:
        found += f"; {w['minutes']:g} min of the {w['what']} watched" + (f", {100 * w['share']:.0f}% of it" if "share" in w else "")
    answer = {"star": target["name"], "session": session.name, "start": out[0]["utc"], "end": out[-1]["utc"],
              "filter": band, "exposure_s": exposure, "gain": gain, "taken_with": taken_with, "frames": len(everything), "good": int(good.sum()),
              "level": round(float(np.median(mag[good])), 4) if good.any() else None, "in_event": bool(events),
              "fwhm_px": round(float(np.median(widths)), 2), "aperture_px": RADII[pick], "altitude": round(up, 1),
              "other_light": round(shared, 4), "comparison_used": used, "peak_counts": peak, "quality": verdict, "why": reason,
              "found": found, "shows": shows, "shallowest_fade": least, "coverage": watched,
              "request": askedfor.revision(asked) if asked else None,
              **figures, "masters": calibration.masters, "stars_used": stars_used(kept), "points": out, "kind": "measured"}
    records.write(session / f"photometry{ending}.json", answer, stamp=True)
    typical = float(np.median(noise[good])) if good.any() else float("nan")
    say(f"{target['name']}: {answer['level']} in {band or 'no filter'}, {answer['good']} good points of {len(everything)}, "
        f"{typical:.3f} mag a point; aperture {RADII[pick]} px, stars {answer['fwhm_px']} px; check stars wandered "
        f"{figures['check_scatter']} mag; highest count {peak[0]}, comparison stars {peak[1]} ({FULL} is too bright)")
    say(f"{verdict}{': ' + reason if reason else ''}; {answer['found']}")
    if asked:
        path = askedfor.keep_result(asked, answer, kept)
        say(f"Kept for {asked['from']} in {path}, committed and pushed there")
    return answer


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", help="a session's folder under frames/")
    ap.add_argument("--star", help="the star, when it is not the folder's name; or its RA and Dec in degrees: 149.03,+69.03")
    ap.add_argument("--new-stars", action="store_true",
                    help="choose the comparison stars again (the field's earlier nights then no longer compare)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("photometry", lambda: jobs.run_as("photometry", lambda: measure(args.session, args.star, args.new_stars)),
                   args.json)


if __name__ == "__main__":
    main()
