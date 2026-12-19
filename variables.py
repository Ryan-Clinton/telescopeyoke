#!/usr/bin/env python3
"""Variable stars in the frames already taken: light curves of every star
bright enough, and the ones that vary more than their brightness allows.

    ./variables.py M31                every session of M31 with frames enough
    ./variables.py M31 --session 20261014-021118 --session 20261006-214958
    ./variables.py M31 --bin 20 --json
    ./variables.py M31 --offline      without asking VSX which are known

Each night's frames (those restack.py kept) are stacked in batches of
--bin, all lined up on the night's first frame, so each batch is one point
of a light curve. Every Gaia star in the picture between BRIGHTEST and
FAINTEST, with no other star near enough to share its light and not on
a galaxy's bright glow, is measured in every batch at its Gaia place.
Each batch is put on Gaia's G scale by a smooth surface fitted over the
picture to all those stars, so haze, the height of the field, and the
vignetting each night's pointing puts in a different place (there are no
flats) all cancel. Each night's measurements are kept in its session
(variables-BIN.json), so judging them again does not stack again.
A star's scatter is then set beside the scatter of the stars as bright as
it: one that scatters LOUD times more than they do, over LEAST points or
more, is listed; so is one that dips, however quiet it is otherwise:
DIP_RUN points or more in a row, in time order, each fainter than its
usual level by DIP_SIGMA times the scatter of stars as bright and by
DIP_DEPTH magnitudes at least (a star like KIC 8462852, Tabby's star, is
quiet for months between dips). VSX is asked which stars are known variables: a known one
found is the proof that this works, and one that VSX does not have is a
candidate new variable for a person to look at, not a discovery yet.

Kept as frames/FIELD/variables.json with each listed star's light curve,
and a picture of each curve beside it. Nothing here moves the mount or
uses the camera; reporting a new variable to VSX is a person's decision.
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import requests
from astropy.time import Time
from scipy.spatial import cKDTree

import config
import interface
import jobs
import records

BIN = 10             # frames in each point of a light curve
BRIGHTEST = 10.5     # G: brighter stars are not even measured
TRUSTED = 13.0       # G: brighter ones fill the camera's wells in a 16 s frame on a sharp night (14 October 2026's
                     # 6" stars: G 11 to 12.7 lost light then), so are left out of judging; 4 s frames reach 11.5
TRUSTED_FOR = 16.0   # seconds: the exposure TRUSTED is for (`trusted` scales it to another)
TRUSTED_GAIN = 1500  # the gain TRUSTED was found at; a lower gain fills the camera's range with a brighter star
FAINTEST = 16.0      # G: fainter ones are too noisy in one batch
ALONE = 15.0         # arcseconds: a star with a neighbour within this, less than CROWD mag fainter, shares its light
CROWD = 3.0
MARGIN = 60          # pixels from the edge of the picture
LOUD = 3.0           # scatter this many times its brightness's usual scatter is variable
LEAST = 8            # points a light curve needs before it can be called variable
MATCH = 6.0          # arcseconds to a VSX star
GLOW = 1.2           # a star on light this many times the picture's median sky is on a galaxy: left out
SURFACE = 30         # stars a batch needs before its zero point is a surface rather than one number
VERSION = 2          # of the kept measurements: a change in what is measured makes them again
# 2: from 20 November 2026 each frame is calibrated with its own masters (vet.stacked)
STEP = 0.5           # magnitudes in each bin of the usual scatter
DIP_RUN = 3          # points in a row that make a dip
DIP_SIGMA = 3.0      # each that many times the usual scatter fainter than the star's median
DIP_DEPTH = 0.02     # and at least this many magnitudes fainter
NEIGHBOURS = 10.0    # arcminutes: the stars round a dip, which must not dip with it
SHARED = 0.2         # a dip is the sky's, not the star's, when this share of its neighbours are low too
LOW = 2.0            # a neighbour is low at this many times its own noise fainter


# --- measuring ---------------------------------------------------------------

def sessions_of(name, least):
    """The sessions of a field with at least `least` kept frames, oldest first."""
    import stacking
    import vet
    folder = config.DATA / "frames" / stacking.folder_name(name)
    return [s for s in sorted(p for p in folder.glob("*") if p.is_dir() and any(p.glob("light-*.fits")))
            if len(vet.restack_frames(s)) >= least]


def session_series(session):
    """(camera, filter) of a session, from its own frames: light curves
    are only ever compared within one."""
    import filters
    import stacking
    from astropy.io import fits
    session = Path(session)
    lights = sorted(session.glob("light-*.fits"))
    if lights:
        return filters.band_key(stacking.load_light(lights[0])[1])
    final = session / "final.fits"
    return filters.band_key(fits.getheader(final)) if final.exists() else (config.LEGACY_CAMERA, None)


def one_series(sessions, wanted=None):
    """The sessions of one camera and filter: `wanted`'s filter, else the
    newest session's. Returns (series, kept, left out with why)."""
    named = [(s, session_series(s)) for s in sessions]
    matching = [k for _, k in named if k[1] == wanted] if wanted else [named[-1][1]] if named else []
    if not matching:
        raise interface.Refusal("NO_SESSION", f"No session in {wanted}.")
    chosen = matching[-1]
    kept = [s for s, k in named if k == chosen]
    left = [{"session": s.name, "why": f"another camera or filter ({k[0]}, {k[1] or 'unfiltered'})"}
            for s, k in named if k != chosen]
    return chosen, kept, left


def batches(paths, size):
    """The frames in groups of `size`; a last group under half that is left out."""
    groups = [paths[i:i + size] for i in range(0, len(paths), size)]
    return [g for g in groups if len(g) >= max(2, size // 2)]


def middle_time(paths):
    """The middle of a batch of frames, as a Julian date."""
    import stacking
    stamps = []
    for p in paths:
        head = stacking.load_light(p)[1]
        if head.get("DATE-OBS"):
            stamps.append(Time(head["DATE-OBS"]).jd + float(head.get("EXPTIME", 0)) / 2 / 86400)
    return float(np.mean(stamps)) if stamps else None


def placed(stars, wcs, shape, brightest=BRIGHTEST, faintest=FAINTEST):
    """The Gaia stars in range and inside the picture: their rows, pixel
    places, and whether each is alone (no neighbour within ALONE less than
    CROWD mag fainter, among all the stars given)."""
    stars = np.asarray(stars, float)
    if not len(stars):
        return stars, np.zeros((0, 2)), np.zeros(0, bool)
    x, y = wcs.world_to_pixel_values(stars[:, 0], stars[:, 1])
    inside = (x >= MARGIN) & (y >= MARGIN) & (x < shape[1] - MARGIN) & (y < shape[0] - MARGIN)
    cosd = math.cos(math.radians(float(np.median(stars[:, 1]))))
    tree = cKDTree(np.column_stack([stars[:, 0] * cosd, stars[:, 1]]) * 3600)
    rows = np.nonzero(inside & (stars[:, 2] >= brightest) & (stars[:, 2] <= faintest))[0]
    alone = np.array([all(j == i or stars[j, 2] > stars[i, 2] + CROWD
                          for j in tree.query_ball_point((stars[i, 0] * cosd * 3600, stars[i, 1] * 3600), ALONE))
                      for i in rows], bool)
    return stars[rows], np.column_stack([x[rows], y[rows]]) if len(rows) else np.zeros((0, 2)), alone


def chosen(stars, wcs, shape, brightest=BRIGHTEST, faintest=FAINTEST):
    """The Gaia stars worth a light curve: in range, inside the picture, and
    alone. Returns their rows and pixel places."""
    rows, xy, alone = placed(stars, wcs, shape, brightest, faintest)
    return rows[alone], xy[alone]


def surface(xy, values, extra=(), rounds=3):
    """A smooth surface (x, y and their squares and product, and any
    `extra` columns: the glow under each star, its brightness) through the
    values at the places, refitted with the far-off ones left out."""
    xy = np.asarray(xy, float)
    scale = np.maximum(np.abs(xy).max(axis=0), 1.0)
    u, v = (xy / scale).T
    more = [np.asarray(e, float) - np.nanmedian(e) for e in extra]
    design = np.column_stack([np.ones_like(u), u, v, u * u, v * v, u * v, *more])
    use = np.isfinite(values)
    fit = None
    for _ in range(rounds):
        if use.sum() < design.shape[1] * 3:
            break
        fit, *_ = np.linalg.lstsq(design[use], values[use], rcond=None)
        left = values - design @ fit
        spread = 1.4826 * np.nanmedian(np.abs(left[use] - np.nanmedian(left[use])))
        use = np.isfinite(values) & (np.abs(left) <= 3 * max(spread, 1e-3))
    if fit is None:
        return np.full(len(values), np.nanmedian(values))
    return design @ fit


def on_gaia(fluxes, g, xy=None, glow=None, colour=None, held=None):
    """Each batch's measured light put on Gaia's G scale: by a smooth
    surface over the picture through all its stars where they are many
    (with `xy`), also following the glow under each star (with `glow`) and
    its brightness, as sharp seeing measures a star on a galaxy and a
    nearly full well differently from soft; else by their median. With
    `colour` (each star's Gaia BP-RP, for a filtered band, which is not G),
    the surface also follows the stars' colour, batch by batch, so a blue
    or red filter's colour term and its change with airmass do not move a
    star's level. Rows of batches, columns of stars, NaN where unmeasured.
    `held` (a mask over the stars): measured on the scale but left out of
    fitting it, so a target and its check stars cannot move the yardstick
    they are read against (2 December 2026: Tabby's star was in its own fit)."""
    fluxes = np.asarray(fluxes, float)
    with np.errstate(invalid="ignore", divide="ignore"):
        inst = np.where(fluxes > 0, -2.5 * np.log10(fluxes), np.nan)
    offsets = g[None, :] - inst
    if held is not None and np.any(held):
        offsets = np.where(np.asarray(held, bool)[None, :], np.nan, offsets)
    out = np.empty_like(inst)
    tint = ()
    if colour is not None and np.isfinite(colour).any():
        tint = (np.where(np.isfinite(colour), colour, np.nanmedian(colour)),)
    for b in range(len(inst)):
        if xy is not None and np.isfinite(offsets[b]).sum() >= SURFACE:
            extra = () if glow is None else (np.nan_to_num(glow, nan=1.0), g, (g - np.nanmedian(g)) ** 2)
            out[b] = inst[b] + surface(xy, offsets[b], extra + tint)
        else:
            out[b] = inst[b] + np.nanmedian(offsets[b])
    return out


def noise_of(mags, g, step=STEP, floor=0.003):
    """Each point's noise: the spread, in its own batch, of the stars as
    bright as it about their own medians for the night. A hazy or shallow
    batch is noisier for every star in it, and counts for less."""
    mags = np.asarray(mags, float)
    left = mags - np.nanmedian(mags, axis=0)[None, :]
    out = np.full(mags.shape, np.nan)
    bins = np.floor(np.asarray(g, float) / step)
    for b in range(len(mags)):
        row = left[b]
        whole = row[np.isfinite(row)]
        overall = 1.4826 * float(np.median(np.abs(whole - np.median(whole)))) if len(whole) >= 5 else np.nan
        for k in np.unique(bins):
            inside = (bins == k) & np.isfinite(row)
            v = row[inside]
            spread = 1.4826 * float(np.median(np.abs(v - np.median(v)))) if len(v) >= 5 else overall
            out[b, bins == k] = max(spread, floor) if np.isfinite(spread) else np.nan
    return out


def measure(lum, xy, fwhm):
    """The light of each star in one stack, weighted by a star's shape."""
    import difference
    import forced
    flat = lum - difference.glow(lum)
    return forced.weighted(flat, xy, fwhm, max(fwhm, 2.0))


def plain(values):
    """Numbers for JSON: NaN as null."""
    return [None if v is None or not np.isfinite(v) else round(float(v), 6) for v in values]


def progress(total, say, every=1, clock=time.monotonic):
    """A `done` for vet.stacked that says how far the stacking has got and
    about how long is left, every `every` batches (20 October 2026: an
    hour and more of stacking said nothing until the end). Every batch:
    one of the 183M's takes two minutes and more, so five said nothing for
    longer than ./ty jobs waits before calling a job stalled (2 December 2026)."""
    began, count = clock(), [0]

    def done(part):
        count[0] += 1
        n, spent = count[0], clock() - began
        if n % every == 0 or n == total:
            say(f"  stacked {n} of {total} batches; about {spent / n * (total - n) / 60:.0f} min left for the "
                "stacking" if n < total else f"  stacked all {total} batches in {spent / 60:.0f} min")
    return done


# The code a kept measurement depends on: any change to one of these files
# makes it again. On 2 December 2026, 21 November's L was still read from a
# measurement made on 21 November, before the 24 November fix to hot-pixel
# cleaning cutting star cores (f266206), because only VERSION and the frame
# count were checked; 22 November's, made again, had moved 38 mmag.
MEASURED_BY = ("variables.py", "stacking.py", "vet.py", "calibrate.py", "difference.py", "depth.py", "forced.py")


def fingerprint(frames):
    """What a kept measurement must match: the code above, byte for byte,
    the exact frames by name, size and when each was written, and the
    masters they are calibrated with (a new dark or flat is a new measurement)."""
    import hashlib
    import stacking
    root = Path(__file__).resolve().parent
    code = hashlib.sha256(b"".join((root / f).read_bytes() for f in MEASURED_BY)).hexdigest()
    seen = hashlib.sha256("\n".join(f"{Path(f).name} {Path(f).stat().st_size} {Path(f).stat().st_mtime_ns}"
                                    for f in frames).encode()).hexdigest()
    return {"code": code, "frame_list": seen, "masters": stacking.masters_of(frames)}


def measured(session, name, size, say=print, stack=None, solve=None, gaia=None, fresh=False):
    """One night's measurements of every Gaia star in range in every batch,
    kept in the session (variables-BIN.json) and read back from there while
    the session has the same frames (one measured during the run is made
    again once the run has added more)."""
    import depth
    import difference
    import stacking
    import vet
    kept = session / f"variables-{size}.json"
    print_ = fingerprint(vet.restack_frames(session))
    if kept.exists():
        record = json.loads(kept.read_text(encoding="utf-8"))
        if not fresh and record.get("version") == VERSION and record.get("fingerprint") == print_:
            say(f"{session.name}: {len(record['jd'])} batches of {size} frames, as measured before")
            return record
        # Kept beside, never overwritten: the evidence of what older code measured.
        made = (record.get("provenance") or {}).get("git_commit", "unknown")[:8]
        old = session / f"variables-{size}.{made}.json"
        if not old.exists():
            kept.rename(old)
        say(f"{session.name}: measuring again (the kept one, by {made}, is not this code or these frames)")
    stack = stack or vet.stacked
    solve = solve or (lambda lum: depth.plate(lum, name))
    gaia = gaia or depth.gaia
    frames = vet.restack_frames(session)
    stacking.require_frames(frames, "Photometry")
    groups = batches(frames, size)
    if len(groups) < 2:
        raise interface.Refusal("NO_SESSION", f"{session.name}: too few frames for {size}-frame batches.")
    say(f"{session.name}: {len(groups)} batches of {size} frames")
    images = stack(groups, done=progress(len(groups), say)) if stack is vet.stacked else stack(groups)
    say("lining the stacks up with the star catalogue")
    wcs = solve(images[0])
    h, w = images[0].shape
    corners = wcs.pixel_to_world_values([0, w, 0, w, w / 2], [0, 0, h, h, h / 2])
    ra, dec = float(corners[0][4]), float(corners[1][4])
    reach = float(vet.separation(ra, dec, np.array(corners[0][:4]), np.array(corners[1][:4])).max()) / 3600
    stars, xy, alone = placed(gaia(ra, dec, round(reach + 0.01, 2)), wcs, (h, w))
    found = stacking.find_stars(images[0], limit=2000)
    fwhm = float(np.median(found[:200, 3])) if len(found) else 4.0
    light = difference.glow(images[0])
    sky = float(np.nanmedian(light))
    under = [float(light[int(round(y)), int(round(x))]) / sky if sky > 0 else 1.0 for x, y in xy]
    say(f"measuring {len(xy)} stars in {len(images)} stacks")
    record = {"version": VERSION, "session": session.name, "bin": size, "frames": len(frames), "fingerprint": print_,
              "fwhm_px": round(fwhm, 2),
              "jd": [middle_time(g) for g in groups],
              "stars": [plain(row) + [None] * (4 - len(row)) for row in stars], "xy": [plain(p) for p in xy],
              "alone": [bool(a) for a in alone], "glow": plain(under),
              "flux": [plain(measure(image, xy, fwhm)) for image in images]}
    records.write(kept, record, stamp=True, record_version=VERSION, indent=None)
    return record


def trusted(exposure, gain=None):
    """The brightest G trusted in frames of `exposure` seconds: a shorter
    frame fills the wells with a brighter star (WASP-12, G 11.50, in the 4 s
    frames of 20 October 2026, peaked at 270 of 4095)."""
    level = TRUSTED + 2.5 * math.log10(exposure / TRUSTED_FOR) if exposure else TRUSTED
    # Altair's gain is percent of 1x (SharpCap's developer: relative gain about gain / 100), so the range
    # fills with a star brighter by 2.5 log10(TRUSTED_GAIN / gain).
    return level - 2.5 * math.log10(TRUSTED_GAIN / gain) if gain else level


CHECKS = 10     # check stars held out with a target: the nearest it in brightness


def night(session, name, size, say=print, stack=None, solve=None, gaia=None, brightest=TRUSTED, hold=None,
          fresh=False):
    """One night's light curves: the batches' times, and their magnitudes
    for the stars alone, off any galaxy's glow, and no brighter than
    `brightest`. With `hold` ((ra, dec, within arcsec) of a target), the
    target and the CHECKS stars nearest it in brightness are left out of
    the fit that sets the scale, and named ("target", "checks": columns),
    so the checks are an independent test of it."""
    r = measured(session, name, size, say, stack, solve, gaia, fresh)
    stars = np.array([[np.nan if v is None else v for v in row] for row in r["stars"]], float).reshape(-1, 4)
    flux = np.array([[np.nan if v is None else v for v in row] for row in r["flux"]], float)
    xy = np.array(r["xy"], float).reshape(-1, 2)
    glow = np.array([np.inf if v is None else v for v in r["glow"]], float)
    keep = np.array(r["alone"], bool) & (glow <= GLOW) & (stars[:, 2] >= brightest)
    tint = stars[keep, 3] if session_series(session)[1] else None
    target, checks, held = None, [], None
    if hold is not None and keep.any():
        import vet
        kept = stars[keep]
        near = vet.separation(hold[0], hold[1], kept[:, 0], kept[:, 1])
        if float(near.min()) <= hold[2]:
            target = int(np.argmin(near))
            measured_in = np.isfinite(flux[:, keep]).sum(axis=0) >= 3
            order = np.argsort(np.abs(kept[:, 2] - kept[target, 2]))
            checks = [int(i) for i in order if i != target and measured_in[i]][:CHECKS]
            held = np.zeros(len(kept), bool)
            held[[target, *checks]] = True
    mags = on_gaia(flux[:, keep], stars[keep, 2], xy[keep], glow[keep], tint, held=held)
    return {"session": r["session"], "jd": r["jd"], "stars": stars[keep], "mags": mags,
            "noise": noise_of(mags, stars[keep, 2]), "fwhm_px": r["fwhm_px"],
            "target": target, "checks": checks}


# --- judging -----------------------------------------------------------------

def key(ra, dec):
    return f"{ra:.5f}{dec:+.5f}"


def gather(nights):
    """Every star's light curve over all the nights: {key: {ra, dec, g, colour,
    jd: [...], mag: [...]}}."""
    curves = {}
    for n in nights:
        for j, row in enumerate(n["stars"]):
            c = curves.setdefault(key(row[0], row[1]), {"ra": float(row[0]), "dec": float(row[1]),
                                                        "g": float(row[2]),
                                                        "colour": None if len(row) < 4 or not np.isfinite(row[3])
                                                        else float(row[3]),
                                                        "jd": [], "mag": [], "noise": [], "session": []})
            noise = n.get("noise")
            for b, (t, m) in enumerate(zip(n["jd"], n["mags"][:, j])):
                if np.isfinite(m) and t is not None:
                    c["jd"].append(float(t))
                    c["mag"].append(float(m))
                    c["noise"].append(float(noise[b, j]) if noise is not None and np.isfinite(noise[b, j]) else None)
                    c["session"].append(n["session"])
    return curves


def scatter(mags):
    """A light curve's scatter, robust to one bad point."""
    mags = np.asarray(mags, float)
    return 1.4826 * float(np.median(np.abs(mags - np.median(mags))))


def usual(curves, step=STEP):
    """The usual scatter at each brightness: the median over the stars in
    each STEP-magnitude bin, as a function of magnitude."""
    rows = [(float(np.median(c["mag"])), scatter(c["mag"])) for c in curves.values() if len(c["mag"]) >= LEAST]
    if not rows:
        return lambda m: float("nan")
    mags, spreads = np.array(rows).T
    edges = np.arange(math.floor(mags.min()), math.ceil(mags.max()) + step, step)
    centres, levels = [], []
    for lo in edges:
        inside = (mags >= lo) & (mags < lo + step)
        if inside.sum() >= 5:
            centres.append(lo + step / 2)
            levels.append(float(np.median(spreads[inside])))
    if not centres:
        level = float(np.median(spreads))
        return lambda m: level
    return lambda m: float(np.interp(m, centres, levels))


def dips(jd, mag, noise, run=DIP_RUN, sigma=DIP_SIGMA, depth=DIP_DEPTH):
    """The dips in a light curve: runs of `run` points or more in time
    order, each fainter than the median by `sigma` times `noise` and by
    `depth`. Each as {start, end (JD), points, depth (mag)}."""
    order = np.argsort(jd)
    jd, mag = np.asarray(jd, float)[order], np.asarray(mag, float)[order]
    noise = np.broadcast_to(np.asarray(noise, float), mag.shape)[order]
    middle = float(np.median(mag))
    low = (mag - middle >= sigma * noise) & (mag - middle >= depth)
    out, i = [], 0
    while i < len(mag):
        if not low[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(mag) and low[j + 1]:
            j += 1
        if j - i + 1 >= run:
            out.append({"start": round(float(jd[i]), 5), "end": round(float(jd[j]), 5), "points": j - i + 1,
                        "depth": round(float(np.max(mag[i:j + 1]) - middle), 3)})
        i = j + 1
    return out


def night_to_night(curves, step=STEP):
    """How far a steady star's nights wander from each other, at each
    brightness: the median, over the stars as bright, of the spread of
    each one's nightly medians. What one night's correction leaves."""
    rows = []
    for c in curves.values():
        nights = {}
        for m, n in zip(c["mag"], c["session"]):
            nights.setdefault(n, []).append(m)
        if len(nights) >= 3:
            medians = np.array([np.median(v) for v in nights.values()])
            rows.append((float(np.median(c["mag"])), 1.4826 * float(np.median(np.abs(medians - np.median(medians))))))
    if len(rows) < 5:
        return lambda m: 0.0
    mags, spreads = np.array(rows).T
    centres, levels = [], []
    for lo in np.arange(math.floor(mags.min()), math.ceil(mags.max()) + step, step):
        inside = (mags >= lo) & (mags < lo + step)
        if inside.sum() >= 5:
            centres.append(lo + step / 2)
            levels.append(float(np.median(spreads[inside])))
    if not centres:
        return lambda m: float(np.median(spreads))
    return lambda m: float(np.interp(m, centres, levels))


def with_nights(curves):
    """Each point's whole noise: its own batch's, and the night-to-night
    wander of stars as bright, together (as `total`)."""
    wander = night_to_night(curves)
    for c in curves.values():
        noise = c.get("noise") or []
        if len(noise) == len(c["mag"]) and all(v is not None for v in noise):
            extra = wander(float(np.median(c["mag"])))
            c["total"] = [math.hypot(v, extra) for v in noise]
    return curves


def lows(curves):
    """For each batch's time, the stars measured then and whether each was
    low (LOW times its own noise fainter than its median)."""
    out = {}
    for c in curves.values():
        noise = c.get("total") or c.get("noise") or []
        if len(noise) != len(c["mag"]) or any(v is None for v in noise):
            continue
        middle = float(np.median(c["mag"]))
        for t, m, n in zip(c["jd"], c["mag"], noise):
            out.setdefault(round(t, 5), []).append((c["ra"], c["dec"], (m - middle) / n >= LOW))
    return out


def shared(dip, ra, dec, low_at, jd):
    """Whether a dip is the sky's: in its batches, SHARED or more of the
    stars within NEIGHBOURS arcminutes were low too."""
    for t in jd:
        if not dip["start"] - 1e-6 <= t <= dip["end"] + 1e-6:
            continue
        near = [lo for r, d, lo in low_at.get(round(t, 5), [])
                if (r, d) != (ra, dec) and 0 < 60 * math.hypot((r - ra) * math.cos(math.radians(dec)), d - dec) <= NEIGHBOURS]
        if len(near) >= 5 and sum(near) / len(near) >= SHARED:
            return True
    return False


def judge(curves, known=(), loud=LOUD, least=LEAST):
    """Each star's scatter beside the usual for its brightness; the loud
    ones and every VSX star, with their light curves."""
    expected = usual(curves)
    with_nights(curves)
    low_at = lows(curves)
    tree = None
    if known:
        cosd = math.cos(math.radians(float(np.median([k["dec"] for k in known]))))
        tree = cKDTree([(k["ra"] * cosd * 3600, k["dec"] * 3600) for k in known])
    out = []
    for c in curves.values():
        if len(c["mag"]) < least:
            continue
        mag, spread = float(np.median(c["mag"])), scatter(c["mag"])
        noise = np.array([np.nan if v is None else v
                          for v in c.get("total") or c.get("noise") or [None] * len(c["mag"])], float)
        if np.isfinite(noise).all():
            # In units of each point's own noise: about 1 for a steady star on any night.
            ratio = scatter((np.array(c["mag"]) - mag) / noise)
            typical = float(np.median(noise))
        else:
            noise = np.full(len(c["mag"]), expected(mag))
            ratio = spread / expected(mag) if expected(mag) > 0 else float("nan")
            typical = expected(mag)
        vsx = None
        if tree is not None:
            d, i = tree.query((c["ra"] * cosd * 3600, c["dec"] * 3600))
            if d <= MATCH:
                vsx = known[i]
        dipped = dips(c["jd"], c["mag"], noise) if np.isfinite(noise).all() else []
        dipped = [d for d in dipped if not shared(d, c["ra"], c["dec"], low_at, c["jd"])]
        if ratio >= loud or vsx or dipped:
            lo, hi = np.percentile(c["mag"], [5, 95])
            out.append({"ra": round(c["ra"], 5), "dec": round(c["dec"], 5), "g": round(c["g"], 2),
                        "colour": None if c["colour"] is None else round(c["colour"], 2),
                        "points": len(c["mag"]), "median": round(mag, 3), "scatter": round(spread, 3),
                        "usual": round(typical, 3), "loudness": round(ratio, 1),
                        "range": round(float(hi - lo), 3), "variable": bool(ratio >= loud), "dips": dipped,
                        "vsx": None if vsx is None else {"name": vsx["name"], "type": vsx["type"]},
                        "jd": [round(t, 5) for t in c["jd"]], "mag": [round(m, 3) for m in c["mag"]],
                        "session": c["session"]})
    return sorted(out, key=lambda s: (s["vsx"] is not None, not s["dips"], -s["loudness"]))


# --- showing -----------------------------------------------------------------

def draw(star, path, size=(640, 320)):
    """A light curve as a picture: brighter up, each night's points in turn."""
    from PIL import Image, ImageDraw
    image = Image.new("RGB", size, "white")
    pen = ImageDraw.Draw(image)
    jd, mag = np.array(star["jd"]), np.array(star["mag"])
    nights = sorted(set(star["session"]))
    # Each night side by side, as the gaps between them are days long.
    slot = (size[0] - 60) / max(len(nights), 1)
    lo, hi = float(mag.min()) - 0.05, float(mag.max()) + 0.05
    for k, n in enumerate(nights):
        pick = np.array([s == n for s in star["session"]])
        t = jd[pick]
        span = max(float(t.max() - t.min()), 1e-6)
        left = 50 + k * slot
        pen.text((left + 4, size[1] - 16), f"{n[4:6]}-{n[6:8]} {n[9:11]}:{n[11:13]}", fill="grey")
        for tt, mm in zip(t, mag[pick]):
            x = left + 6 + (tt - t.min()) / span * (slot - 12)
            y = 10 + (mm - lo) / (hi - lo) * (size[1] - 40)
            pen.ellipse([x - 3, y - 3, x + 3, y + 3], fill="black")
    pen.text((4, 4), f"{lo:.2f}", fill="grey")                    # brighter at the top
    pen.text((4, size[1] - 34), f"{hi:.2f}", fill="grey")
    title = star["vsx"]["name"] if star["vsx"] else f"{star['ra']:.5f} {star['dec']:+.5f}"
    pen.text((60, 4), f"{title}  G {star['g']:.2f}  scatter {star['scatter']:.3f} ({star['loudness']}x usual)",
             fill="black")
    image.save(path)
    return str(path)


def compare_bands(name, say=print):
    """Each listed star's scatter in every band of one camera that has its own
    record: a change seen in only one band points at that band's systematics,
    and one larger in blue than red at colour. Reads the kept records only."""
    import stacking
    folder = config.DATA / "frames" / stacking.folder_name(name)
    stars = {}
    for path in sorted(folder.glob("variables-*-*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        for s in record.get("stars_listed", []):
            row = stars.setdefault(key(s["ra"], s["dec"]), {"ra": s["ra"], "dec": s["dec"], "bands": {}})
            row["bands"][f"{record['camera']} {record['filter']}"] = s.get("scatter")
    shared = [s for s in stars.values() if len(s["bands"]) >= 2]
    for s in shared:
        say(f"  {s['ra']:.5f} {s['dec']:+.5f}: " + ", ".join(f"{b} {v:.3f}" for b, v in s["bands"].items() if v is not None))
    say(f"{len(shared)} listed star(s) measured in two bands or more")
    return {"field": name, "stars": shared, "kind": "measured"}


def run(args, say=print):
    if config.DEMO:
        raise interface.Refusal("DEMO_UNSUPPORTED", "Light curves need real frames.")
    if getattr(args, "compare_bands", False):
        return compare_bands(args.name, say)
    import stacking
    import vet
    folder = config.DATA / "frames" / stacking.folder_name(args.name)
    sessions = [folder / s for s in args.session] if args.session else sessions_of(args.name, 2 * args.bin)
    if not sessions:
        raise interface.Refusal("NO_SESSION", f"No session of {args.name} with {2 * args.bin} frames or more.")
    series, sessions, skipped = one_series(sessions, getattr(args, "filter", None))
    say(f"{args.name}: {series[0]}, {series[1] or 'unfiltered'}: {len(sessions)} session(s)")
    # The 183C's unfiltered record stays where it was; each filtered band has its own.
    stem = f"variables-{series[0]}-{series[1]}" if series[1] else "variables"
    nights = []
    for s in sessions:
        try:
            nights.append(night(s, args.name, args.bin, say))
        except interface.Refusal as error:
            say(f"  {s.name}: left out: {error}")
            skipped.append({"session": s.name, "why": str(error)})
    if not nights:
        raise interface.Refusal("NO_SESSION", "No night could be measured.")
    curves = gather(nights)
    known = []
    if not args.offline:
        stars = np.array([(c["ra"], c["dec"]) for c in curves.values()])
        ra, dec = float(np.median(stars[:, 0])), float(np.median(stars[:, 1]))
        reach = float(vet.separation(ra, dec, stars[:, 0], stars[:, 1]).max()) / 3600 + 0.02
        try:
            known = vet.variables(ra, dec, reach)
        except requests.RequestException as error:
            say(f"  VSX not asked ({error.__class__.__name__})")
    listed = judge(curves, known)
    out = folder / stem
    out.mkdir(parents=True, exist_ok=True)
    for s in listed:
        s["picture"] = draw(s, out / f"{key(s['ra'], s['dec'])}.png")
    measured = sum(len(c["mag"]) >= LEAST for c in curves.values())
    new = [s for s in listed if (s["variable"] or s["dips"]) and not s["vsx"]]
    found = [s for s in listed if (s["variable"] or s["dips"]) and s["vsx"]]
    quiet = [s for s in listed if s["vsx"] and not s["variable"] and not s["dips"]]
    answer = {"field": args.name, "camera": series[0], "filter": series[1], "bin": args.bin,
              "sessions": [n["session"] for n in nights], "skipped": skipped,
              "stars": measured, "vsx_asked": not args.offline,
              "known_found": len(found), "known_quiet": len(quiet), "candidates": len(new),
              "stars_listed": listed, "kind": "measured"}
    records.write(folder / f"{stem}.json", answer, schema="variables", stamp=True)
    say(f"{measured} stars measured over {len(nights)} nights in batches of {args.bin} frames")
    for s in found:
        say(f"  known, and seen to vary: {s['vsx']['name']} ({s['vsx']['type']}), G {s['median']:.2f}, "
            f"scatter {s['scatter']:.3f} = {s['loudness']}x usual")
    for s in quiet:
        say(f"  known, flat here: {s['vsx']['name']} ({s['vsx']['type']}), G {s['median']:.2f}, "
            f"scatter {s['scatter']:.3f} = {s['loudness']}x usual")
    for s in new:
        dipped = "".join(f"; dipped {d['depth']:.2f} mag over {d['points']} points from JD {d['start']:.3f}"
                         for d in s["dips"])
        say(f"  NOT IN VSX: RA {s['ra']:.5f} Dec {s['dec']:+.5f}, G {s['median']:.2f}, scatter {s['scatter']:.3f} = "
            f"{s['loudness']}x usual, range {s['range']:.2f}{dipped}: {s['picture']}")
    if new:
        say("Look at each curve. A real variable repeats on another night, and a real dip shows on the star alone, "
            "not on its neighbours; a blend, an edge or a satellite does not.")
    say(f"kept as {folder / (stem + '.json')}")
    return answer


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", help="the field, as the frames' folder is named (M31)")
    ap.add_argument("--session", action="append", help="one session folder's name (repeat for more; default all)")
    ap.add_argument("--filter", help="the filter to measure (default: the newest session's camera and filter)")
    ap.add_argument("--compare-bands", action="store_true", help="each listed star's scatter across the kept bands; only reads")
    ap.add_argument("--bin", type=int, default=BIN, help=f"frames in each point (default {BIN})")
    ap.add_argument("--offline", action="store_true", help="do not ask VSX which stars are known")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("variables", lambda: jobs.run_as("variables", lambda: run(args)), args.json)


if __name__ == "__main__":
    main()
