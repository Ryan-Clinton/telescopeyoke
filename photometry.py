#!/usr/bin/env python3
"""One star's brightness in a session's frames, measured with Photutils
against a fixed set of comparison stars: a point a frame, each with its error.

    ./photometry.py frames/ssy-237913154949424640/20261231-215000
    ./photometry.py frames/Tabby/20261128-195313 --star Tabby
    ./photometry.py SESSION --new-stars     choose the comparison stars again

Each frame the quality pass kept is calibrated with its own masters (refused
without them) and measured by itself: never stacked, resampled or cleaned.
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
import os
import warnings
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

import interface
import jobs
import records

COMPARISONS = 8              # stars in the comparison; as many again are checks
NEAR_MAG = 1.2               # comparison stars within this many magnitudes of the star...
NEAR_COLOUR = 0.6            # ...and this much Gaia BP-RP
EDGE = 150                   # pixels: comparison stars keep this far from the frame's edge
BOX = 60                     # pixels either side a star is looked for, from its place on the first frame
RADII = tuple(range(6, 42, 2))
WIDE = 2.5                   # aperture radius in star widths (FWHM), of the session's softest tenth
SKY = (46, 62)               # pixels: the sky's ring
FULL = 3800                  # raw counts of 4095: at or above, the star may have filled the camera's range
SOFT = 1.5                   # a frame this many times the session's usual star width is doubtful
LOST = 0.3                   # magnitudes of light lost (cloud) that make a frame doubtful
GROUP = 10                   # frames averaged when a run is judged
LEAST = 15                   # good points a run needs
STEADY = 0.02                # magnitudes: check stars wandering more than this, averaged by GROUP, make a run doubtful
MOVED = 0.015                # magnitudes the check stars' level may differ from the other nights'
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

def choose(stars, xy, shape, target, known=()):
    """(the target's Gaia row, the rows to compare it with): stars alone, about
    as bright and as coloured, off the edge, none of them a known variable,
    nearest in brightness first."""
    from variables import placed
    from vet import separation
    apart = separation(target["ra"], target["dec"], stars[:, 0], stars[:, 1])
    t = int(np.argmin(apart))
    if apart[t] > GAIA_NEAR:
        raise interface.Refusal("TARGET_UNKNOWN", f"No Gaia star within {GAIA_NEAR:g}\" of {target['name']}'s place.")
    me = stars[t]

    class Flat:                          # placed() asks a WCS; these places are known already
        world_to_pixel_values = staticmethod(lambda *_: (xy[:, 0], xy[:, 1]))
    rows, where, alone = placed(stars, Flat, shape, brightest=me[2] - NEAR_MAG, faintest=me[2] + NEAR_MAG)
    ok = alone & (separation(me[0], me[1], rows[:, 0], rows[:, 1]) > 60)
    ok &= ((where > EDGE) & (where < np.array(shape[::-1]) - EDGE)).all(axis=1)
    if np.isfinite(me[3]):
        ok &= np.abs(rows[:, 3] - me[3]) <= NEAR_COLOUR
    for v in known:
        ok &= separation(v["ra"], v["dec"], rows[:, 0], rows[:, 1]) > 6
    order = [i for i in np.argsort(np.abs(rows[:, 2] - me[2])) if ok[i]][:2 * COMPARISONS + 4]
    if len(order) < 6:
        raise interface.Refusal("NO_SESSION", f"Only {len(order)} stars to compare {target['name']} with; 6 are needed.")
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
    n = len(values) // size
    return np.median(np.asarray(values[:n * size], float).reshape(n, size), axis=1) if n else np.array([])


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
    return mags[:, 0], noise[:, 0], mags[:, checks], total


def judge(mag, good, checks, exposure_flaws, others, limit=STEADY):
    """(quality, why, figures) of a run, from its good points and its check
    stars, which may wander by `limit`."""
    flaws, figures = list(exposure_flaws), {"check_scatter": None, "check_level": None}
    if good.sum() < LEAST:
        return "bad", f"{int(good.sum())} good points, {LEAST} needed", figures
    here = np.isfinite(checks[good]).all(axis=0)          # the check stars on every good frame
    if here.sum() < 3:
        return "bad", f"{int(here.sum())} check stars on the frames, 3 needed", figures
    own = checks[good][:, here] - np.median(checks[good][:, here], axis=0)
    wander = np.array([groups(own[:, i]) for i in range(own.shape[1])])
    if wander.shape[1] > 1:
        figures["check_scatter"] = round(float(np.median(np.std(wander, axis=1, ddof=1))), 4)
        if figures["check_scatter"] > limit:
            flaws.append(f"the check stars wandered {figures['check_scatter']:.3f} mag, {limit:.3f} allowed")
    levels = np.where(here, np.median(checks[good], axis=0), np.nan)
    figures["check_level"] = [None if not np.isfinite(v) else round(float(v), 4) for v in levels]
    before = np.array([[np.nan if v is None else v for v in o["check_level"]] for o in others if o.get("check_level")], float)
    shared = here & np.isfinite(before).any(axis=0) if len(before) else np.zeros(len(here), bool)
    if shared.sum() >= 3:
        moved = float(np.median(levels[shared] - np.nanmedian(before[:, shared], axis=0)))
        figures["check_moved"] = round(moved, 4)
        if abs(moved) > MOVED:
            flaws.append(f"the check stars stand {moved:+.3f} mag from the other nights")
    return ("doubtful" if flaws else "good"), "; ".join(flaws) or None, figures


def told(mag, good, spread, usual, quality):
    """What a run shows, in words, against the star's `usual` levels (one a
    good night outside its events)."""
    if quality == "bad":
        return "could not be judged"
    steps = groups(mag[good])
    if not len(steps):
        return "could not be judged"
    doubt = "" if quality == "good" else " (a doubtful run)"
    within = max(spread or 0.0, 0.003)
    if len(usual) >= 2:
        level, error = float(np.median(usual)), math.hypot(within, float(np.std(usual, ddof=1)))
        deepest = float(steps.max() - level)
        if deepest >= max(3 * error, FADE):
            return f"fade seen: {deepest:.3f} mag below its usual {level:.3f} at the deepest{doubt}"
        return f"no fade seen: never more than {max(deepest, 0):.3f} mag below its usual {level:.3f}, error {error:.3f}{doubt}"
    change = float(steps.max() - steps.min())
    if change >= max(4.5 * within, FADE):     # between two extremes of many, so more than three
        return f"its brightness changed by {change:.3f} mag during the run; no usual level measured yet{doubt}"
    return f"steady to {change:.3f} mag during the run; no usual level measured yet, so a fade cannot be ruled out{doubt}"


def target_of(session, name=None):
    import askedfor
    import mount
    name = name or session.parent.name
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
    session = Path(session).resolve()
    target, asked = target_of(session, name)
    frames = vet.restack_frames(session)
    if not frames:
        raise interface.Refusal("NO_SESSION", f"No frames kept in {session}.")
    stacking.require_frames(frames, "Photometry")
    heads = [fits.getheader(f, 1) for f in frames]
    made = {tuple(h.get(k) for k in ("INSTRUME", "FILTER", "EXPTIME", "GAIN")) for h in heads}
    if len(made) > 1:
        raise interface.Refusal("INVALID_REQUEST", f"{session.name} mixes cameras, filters or exposures: {sorted(made, key=str)}")
    head = heads[0]
    band, exposure, gain = head.get("FILTER"), float(head["EXPTIME"]), int(float(head["GAIN"]))
    hint = target["ra"], target["dec"]
    raw, _ = stacking.load_light(frames[0])
    calibration = stacking._calibration(exposure, gain, stacking.worker_cards(head))
    places, wcs, small = sky_places(calibration.apply(raw), [hint], hint)
    if places is None:
        raise interface.Refusal("PLATE_SOLVE_FAILED", f"The first frame of {session.name} would not plate-solve.")
    scale = 1800 * math.sqrt(abs(np.linalg.det(wcs.wcs.cd)))       # arcsec a raw pixel: the solve is of 2x2 blocks

    def place(stars):
        x, y = wcs.world_to_pixel_values(stars[:, 0], stars[:, 1])
        return np.column_stack([2 * np.asarray(x) + 0.5, 2 * np.asarray(y) + 0.5])

    ra, dec = (float(v) for v in wcs.wcs.crval)
    around = math.hypot(*small) * 2 * scale / 3600 / 2
    gaia = depth.gaia(ra, dec, round(around + 0.01, 2))
    book = session.parent / f"comparison-{band or 'none'}.json"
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
        me, others = choose(gaia, place(gaia), raw.shape, target, known)
        stars, comparison, checks = np.vstack([me, others]), None, None
    say(f"{target['name']}, {session.name}: {len(frames)} frames of {exposure:g} s in {band or 'no filter'}, "
        f"{len(stars) - 1} stars to compare with")
    rows = []
    with ProcessPoolExecutor(min(WORKERS, os.cpu_count() or 1)) as pool:
        work = functools.partial(one, stars=stars[:, :2].tolist(), places=place(stars), hint=hint)
        for i, row in enumerate(pool.map(work, map(str, frames)), 1):
            rows.append(row)
            if i % 20 == 0 or i == len(frames):
                say(f"  measured {i} of {len(frames)} frames")
    seen = [r for r in rows if "flux" in r]
    if len(seen) < 2:
        raise interface.Refusal("NO_USABLE_FRAMES", f"{target['name']} was found in {len(seen)} of {len(rows)} frames.")
    widths = np.array([r["fwhm"] for r in seen])
    pick = int(np.argmin(np.abs(np.array(RADII) - WIDE * np.percentile(widths, 90))))
    if comparison is None:
        every = np.array([np.array(r["flux"])[1:, pick] for r in seen])
        full = np.array([r["peak"][1:] for r in seen]).max(axis=0) >= FULL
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
        _, _, first, _ = points(seen, pick, comparison, everyone, stars[:, 2])
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)          # a star never on the frame
            levels = np.concatenate([[np.nan], np.nanmedian(first, axis=0)])
    there = np.isfinite(np.array([np.array(r["flux"])[:, pick] for r in seen])).mean(axis=0) >= 0.9
    used = [k for k in comparison if there[k]]
    if len(used) < 4:
        raise interface.Refusal("NO_USABLE_FRAMES", f"Only {len(used)} of the field's comparison stars are on these frames; 4 "
                                "are needed. The pointing differs too much from the first night's.")
    mag, noise, check, total = points(seen, pick, used, checks, levels)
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
            q, w = "doubtful", f"{lost[i]:.1f} mag of light lost (cloud)"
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
        real = np.median(np.std(check[good], axis=0, ddof=1))
        noise = noise * max(1.0, float(real / np.median(noise[good])))
    flaws = []
    if getattr(calibration, "flat_other_gain", False):
        flaws.append("its flat was taken at another gain")
    try:
        clock = (json.loads((session / "session.json").read_text(encoding="utf-8")).get("clock") or {}).get("synchronized")
    except (OSError, ValueError):
        clock = None
    if not clock:
        flaws.append("the computer's clock was not known to be right")
    shared = sharing(stars[0], gaia, RADII[pick] * scale)
    if shared > 0.02:
        flaws.append(f"other stars give {100 * shared:.0f}% as much light in its aperture, so a fade looks shallower")
    if kept is None:
        kept = records.write(book, {"stars": [[None if not np.isfinite(v) else float(v) for v in s] for s in stars],
                                    "levels": [None if not np.isfinite(v) else round(float(v), 4) for v in levels],
                                    "ids": source_ids(stars), "comparison": comparison, "checks": checks, "chosen_from": session.name}, stamp=True)
    names = json.dumps([kept["levels"], comparison, checks])
    others = [o for p in session.parent.glob("*/photometry.json") if p.parent != session
              for o in [records.read(p, {})] if o.get("stars_used") == names and o.get("exposure_s") == exposure
              and o.get("gain") == gain]
    # A shallow eclipse needs a steadier night: a tenth of its depth.
    depths = [e["depth"] for e in (asked or {}).get("events", []) if e.get("depth")]
    limit = min([STEADY, *(d / 10 for d in depths)])
    verdict, reason, figures = judge(mag, good, check, flaws, [o for o in others if o.get("quality") == "good"], limit)
    peak = [int(max(r["peak"][0] for r in seen)), int(max(r["peak"][k] for r in seen for k in used))]
    utc = lambda t: datetime.fromisoformat(t).strftime("%Y-%m-%dT%H:%M:%SZ")      # noqa: E731
    out = [{"utc": utc(r["utc"]), "mag": None, "error": None, "quality": "bad", "why": r["why"]} for r in rows if "flux" not in r]
    for r, m, e, q, w in zip(seen, mag, noise, quality, why):
        fine = np.isfinite(m) and np.isfinite(e)
        out.append({"utc": utc(r["utc"]), "mag": round(float(m), 4) if fine else None,
                    "error": round(float(e), 4) if fine else None, "quality": q, **({"why": w} if w else {})})
    out.sort(key=lambda p: p["utc"])
    in_event = bool(asked) and askedfor.in_event(asked, askedfor.when(out[0]["utc"]), askedfor.when(out[-1]["utc"]))
    usual = [o["level"] for o in others if o.get("quality") == "good" and not o.get("in_event") and o.get("level") is not None]
    answer = {"star": target["name"], "session": session.name, "start": out[0]["utc"], "end": out[-1]["utc"],
              "filter": band, "exposure_s": exposure, "gain": gain, "frames": len(frames), "good": int(good.sum()),
              "level": round(float(np.median(mag[good])), 4) if good.any() else None, "in_event": in_event,
              "fwhm_px": round(float(np.median(widths)), 2), "aperture_px": RADII[pick], "altitude": round(up, 1),
              "other_light": round(shared, 4), "comparison_used": used, "peak_counts": peak, "quality": verdict, "why": reason,
              "found": told(mag, good, figures["check_scatter"], usual, verdict),
              **figures, "masters": calibration.masters, "stars_used": names, "points": out, "kind": "measured"}
    records.write(session / "photometry.json", answer, stamp=True)
    typical = float(np.median(noise[good])) if good.any() else float("nan")
    say(f"{target['name']}: {answer['level']} in {band or 'no filter'}, {answer['good']} good points of {len(frames)}, "
        f"{typical:.3f} mag a point; aperture {RADII[pick]} px, stars {answer['fwhm_px']} px; check stars wandered "
        f"{figures['check_scatter']} mag; highest count {peak[0]}, comparison stars {peak[1]} ({FULL} is too bright)")
    say(f"{verdict}{': ' + reason if reason else ''}; {answer['found']}")
    if asked:
        path = askedfor.keep_result(asked, answer, kept)
        say(f"Kept for {asked['from']} in {path}: commit that file there and push it")
    return answer


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", help="a session's folder under frames/")
    ap.add_argument("--star", help="the star, when it is not the folder's name")
    ap.add_argument("--new-stars", action="store_true",
                    help="choose the comparison stars again (the field's earlier nights then no longer compare)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("photometry", lambda: jobs.run_as("photometry", lambda: measure(args.session, args.star, args.new_stars)),
                   args.json)


if __name__ == "__main__":
    main()
