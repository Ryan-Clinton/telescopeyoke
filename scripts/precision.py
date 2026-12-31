#!/usr/bin/env python3
"""How precise a night's photometry is, and what limits it.

    ./ty precision frames/WASP-12/20261020-014726 --planet "WASP-12 b"
    ./ty precision SESSION --planet "WASP-12 b" --again     measure the frames again

The night's own frames, measured every way at once, so the ways can be
compared on the same light: plain round apertures of 1 to 3 times the stars'
width and the star-shaped weighting `variables.py` uses; the brightness of
all four Bayer sites and of red, green and blue on their own (each 2x2
superpixel, so nothing is interpolated); each frame with and without its row
stripes taken out; and the target compared with every steady star, the best
20, 10 and 5 of them, the ones like it in brightness and colour, and the 10
nearest it on the sensor.

For every way it reports the target's scatter before the transit (per 10
frames), the bright stars' own scatter, how the scatter falls as more frames
are averaged (it falls as one over the square root of their number for
random noise, and stops falling at a systematic floor: the ratio to that is
`beta`), the depth a box fits, the baseline's slope, and how the target's
light follows the stars' drift across the sensor, their width, the sky and
the airmass. The best ways first.

Stars are found in each frame where its registration (frames.jsonl: the
shift and rotation onto the first frame) puts them, and centred again there.
The measurements are kept (precision-flux.npz) so a second look is quick;
the answer in precision.json. 20 October 2026: the first transit,
WASP-12 b, had a floor of about 20 mmag for every star brighter than G 13,
where photon noise is under 1 mmag (docs/discovery/transit-wasp12b-2026-10-20).
Nothing here moves the mount or uses the camera.
"""
import argparse
import json
import math
import time
from pathlib import Path

import numpy as np

import config
import interface
import jobs
import records

RADII = (1.0, 1.5, 2.0, 2.5, 3.0)     # aperture radii, times the stars' width (FWHM)
ANNULUS = (4.0, 6.0)                  # the sky round each star, times the FWHM
MEASURED_VERSION = 2   # of precision-flux.npz: raise it when calibration or the measuring changes
CHANNELS = ("all", "red", "green", "blue")
VARIANTS = ("destriped", "as read")
APERTURES = tuple(f"{r:g} FWHM" for r in RADII) + ("weighted",)
BIN = 10                              # frames in each point of a light curve
BINS = (1, 2, 5, 10, 20, 40)          # frames averaged, for the scatter's fall
FAINTEST = 14.0                       # G: comparison stars no fainter than this
EDGE = 80                             # pixels: stars nearer the edge than this are left out
SETS = ("all", "best 20", "best 10", "best 5", "like it", "nearest 10")


def positions(xy, shift, rotation):
    """Where stars at `xy` on the first frame are in a frame that
    registration moved onto it by `rotation` degrees and `shift` (p_first =
    R p + t, stacking.warp)."""
    a = math.radians(rotation)
    r = np.array([[math.cos(a), -math.sin(a)], [math.sin(a), math.cos(a)]])
    return (np.asarray(xy, float) - np.asarray(shift, float)) @ r


def centred(image, xy, box=5):
    """Each star centred again on its light within `box` pixels; where there
    is too little light, the place given."""
    out = np.array(xy, float)
    h, w = image.shape
    for k, (x, y) in enumerate(out):
        ix, iy = int(round(x)), int(round(y))
        if not (box <= ix < w - box and box <= iy < h - box):
            continue
        cut = image[iy - box:iy + box + 1, ix - box:ix + box + 1]
        light = np.clip(cut - np.median(cut), 0, None)
        total = light.sum()
        if total > 0:
            yy, xx = np.mgrid[-box:box + 1, -box:box + 1]
            out[k] = (ix + (light * xx).sum() / total, iy + (light * yy).sum() / total)
    return out


def apertures(image, xy, fwhm, radii=RADII, annulus=ANNULUS):
    """Each star's light in round apertures of `radii` times the FWHM, less
    the sky's median in the annulus round it: [stars, radii]."""
    outer = int(math.ceil(annulus[1] * fwhm)) + 1
    yy, xx = np.mgrid[-outer:outer + 1, -outer:outer + 1]
    out = np.full((len(xy), len(radii)), np.nan)
    h, w = image.shape
    for k, (x, y) in enumerate(xy):
        ix, iy = int(round(x)), int(round(y))
        if not (outer <= ix < w - outer and outer <= iy < h - outer):
            continue
        cut = image[iy - outer:iy + outer + 1, ix - outer:ix + outer + 1]
        d = np.hypot(xx - (x - ix), yy - (y - iy))
        ring = cut[(d >= annulus[0] * fwhm) & (d < annulus[1] * fwhm)]
        sky = float(np.median(ring)) if ring.size else 0.0
        for j, r in enumerate(radii):
            inside = d < r * fwhm
            out[k, j] = float(cut[inside].sum() - sky * inside.sum())
    return out


def measure_frame(path, exposure, gain, xy, shift, rotation, fwhm):
    """One frame, every way: [variants, channels, stars, apertures]."""
    import forced
    import stacking
    from tylib.rawimage import colour, is_mono
    mosaic, header = stacking.load_light(path)
    # The frame's own header chooses its masters (camera, filter, settings)
    # and says whether its pixels are a Bayer mosaic at all.
    calibration = stacking._calibration(exposure, gain, stacking.worker_cards(header))
    raw = calibration.apply(mosaic)
    mono = is_mono(header)
    here = positions(xy, shift, rotation)
    out = np.full((len(VARIANTS), len(CHANNELS), len(xy), len(APERTURES)), np.nan)
    for v, frame in enumerate((stacking.destripe(raw), raw)):
        rgb = stacking.clean(colour(frame, mono=mono, block=stacking.PROCESSING_SCALE if mono else 2))
        lum = rgb.sum(axis=2)
        if v == 0:
            here = centred(lum, here)
        for c, image in enumerate((lum, rgb[..., 0], rgb[..., 1], rgb[..., 2])):
            out[v, c, :, :len(RADII)] = apertures(image, here, fwhm)
            out[v, c, :, -1] = forced.weighted(image - np.median(image), here, fwhm, max(fwhm, 2.0))
    return out


def chosen_stars(session, planet):
    """The target and the comparison stars, from the night's measurements
    (variables-BIN.json): rows (ra, dec, G, colour), their places on the
    first stack, the target's index, and the stars' width."""
    import transits
    import variables
    kept = json.loads((session / f"variables-{BIN}.json").read_text(encoding="utf-8"))
    p = next((r for r in transits.planets() if r["planet"].replace(" ", "").lower()
              == planet.replace(" ", "").lower()), None)
    if p is None:
        raise interface.Refusal("TARGET_UNKNOWN", f"'{planet}' is not among the transiting planets kept.")
    stars = np.array([[np.nan if v is None else v for v in row] for row in kept["stars"]], float)
    xy = np.array(kept["xy"], float)
    near = np.hypot((stars[:, 0] - p["ra"]) * math.cos(math.radians(p["dec"])), stars[:, 1] - p["dec"]) * 3600
    target = int(np.argmin(near))
    if near[target] > 5:
        raise interface.Refusal("NO_SESSION", f"{p['star']} is not among the stars measured in {session.name}.")
    kept_session = json.loads((session / "session.json").read_text(encoding="utf-8"))
    exposure, gain = kept_session.get("exposure"), kept_session.get("gain")
    alone = np.array(kept["alone"], bool)
    glow = np.array([np.inf if v is None else v for v in kept["glow"]], float)
    comps = alone & (glow <= variables.GLOW) & (stars[:, 2] >= variables.trusted(exposure, gain)) \
        & (stars[:, 2] <= FAINTEST)
    comps[target] = False
    pick = np.r_[target, np.flatnonzero(comps)]
    return p, stars[pick], xy[pick], float(kept["fwhm_px"])


def measure_night(session, planet, say=print, again=False, workers=None, first=None):
    """Every kept frame (or the `first` few, for a quick try) measured every
    way, kept in precision-flux.npz."""
    import stacking
    import vet
    kept = session / "precision-flux.npz"
    p, stars, xy, fwhm = chosen_stars(session, planet)
    frames = vet.restack_frames(session)[:first]
    stacking.require_frames(frames, "Photometry")
    import variables
    print_ = json.dumps(variables.fingerprint(frames), sort_keys=True)
    if first:
        kept = session / f"precision-flux-first{first}.npz"
    if kept.exists() and not again:
        saved = np.load(kept)
        # The flux is [variants, channels, frames, stars, apertures].
        current = "version" in saved.files and int(saved["version"]) == MEASURED_VERSION
        made = str(saved["fingerprint"]) if "fingerprint" in saved.files else None
        if current and made == print_ and saved["flux"].shape[3] == len(xy):
            say(f"{session.name}: {len(frames)} frames, as measured before")
            return p, stars, {k: saved[k] for k in saved.files if k not in ("version", "fingerprint")}
    log = {r["index"]: r for r in stacking.log_entries(session / "frames.jsonl")}
    head = stacking.load_light(frames[0])[1]
    exposure, gain = float(head.get("EXPTIME", 0)), int(float(head.get("GAIN", 0)))
    rows, began = [], time.monotonic()
    say(f"{session.name}: measuring {len(xy)} stars in {len(frames)} frames, {len(VARIANTS) * len(CHANNELS)} ways")
    with stacking.worker_pool(workers) as pool:
        jobs = []
        for path in frames:
            r = log.get(int(path.stem.split("-")[1]), {})
            jobs.append(pool.submit(measure_frame, path, exposure, gain, xy, r.get("shift") or (0.0, 0.0),
                                    r.get("rotation") or 0.0, fwhm))
            rows.append(r)
        flux = []
        for n, job in enumerate(jobs, 1):
            flux.append(job.result())
            if n % 100 == 0 or n == len(jobs):
                left = (time.monotonic() - began) / n * (len(jobs) - n)
                say(f"  {n} of {len(jobs)} frames" + (f"; about {left / 60:.0f} min left" if n < len(jobs) else ""))
    # Each frame's middle, from its own DATE-OBS (the start of the exposure).
    from astropy.time import Time
    jd = np.array([Time(stacking.load_light(f)[1]["DATE-OBS"]).jd + exposure / 2 / 86400 for f in frames])
    out = {"flux": np.moveaxis(np.array(flux), 0, 2),      # [variants, channels, frames, stars, apertures]
           "jd": jd,
           "x": np.array([(r.get("shift") or (0, 0))[0] for r in rows], float),
           "y": np.array([(r.get("shift") or (0, 0))[1] for r in rows], float),
           "fwhm": np.array([r.get("fwhm", np.nan) for r in rows], float),
           "sky": np.array([r.get("background", np.nan) for r in rows], float)}
    np.savez_compressed(kept, version=MEASURED_VERSION, fingerprint=print_, **out)
    return p, stars, out


def airmass(jd, ra, dec):
    """The target's airmass at each time, from the site in config.toml; NaN
    without one."""
    try:
        site = config.load()["site"]
    except (SystemExit, KeyError, OSError):
        return np.full(len(jd), np.nan)
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time
    import astropy.units as u
    where = EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg,
                          height=site.get("elevation_m", 0) * u.m)
    alt = SkyCoord(ra * u.deg, dec * u.deg).transform_to(AltAz(obstime=Time(jd, format="jd"), location=where)).alt
    return 1 / np.sin(np.radians(np.clip(alt.deg, 5, 90)))


def robust(values):
    v = np.asarray(values, float)
    v = v[np.isfinite(v)]
    return 1.4826 * float(np.median(np.abs(v - np.median(v)))) if len(v) > 4 else np.nan


def binned(values, n):
    v = np.asarray(values, float)
    m = len(v) // n
    return np.nanmean(v[:m * n].reshape(m, n), axis=1) if m else np.array([])


def falls(mag, bins=BINS):
    """The scatter (mmag) as more frames are averaged, and beta: the scatter
    of the averages against what random noise alone would leave, the median
    over the averages of 5 frames or more (one size alone is a noisy guide)."""
    mag = np.asarray(mag, float)
    mag = mag[np.isfinite(mag)]
    rms = {}
    for n in bins:
        means = binned(mag, n)
        if len(means) >= 5:
            rms[n] = 1000 * float(np.std(means, ddof=1))
    if 1 not in rms:
        return rms, np.nan
    ratios = [rms[n] / (rms[1] / math.sqrt(n)) for n in rms if n >= 5]
    return rms, float(np.median(ratios)) if ratios else np.nan


PRESENT = 0.95       # a comparison star is used only if measured in this share of the frames


def steady_sum(comps):
    """(the comparison stars' summed light, which stars are in it). One fixed
    set for the whole night: a star often missing is left out of every frame,
    and a frame without one of the rest has no sum. Summing whatever is there
    would make the target jump each time a comparison star is lost."""
    good = np.isfinite(comps)
    frames = good.any(axis=1)
    used = good[frames].mean(axis=0) >= PRESENT if frames.any() else np.zeros(comps.shape[1], bool)
    return (comps[:, used].sum(axis=1) if used.any() else np.full(len(comps), np.nan)), used


def light_curve(target, comps):
    """The target's magnitude against the sum of the comparison stars."""
    total, _ = steady_sum(comps)
    with np.errstate(divide="ignore", invalid="ignore"):
        return -2.5 * np.log10(target / total)


def ranked(flux):
    """The comparison stars in order of their own steadiness over the whole
    night, each against the sum of the others. Not over the target's
    baseline alone: stars picked for being steady there would flatter the
    target's scatter there, where it is judged."""
    scores = []
    total, used = steady_sum(flux)
    for j in range(flux.shape[1]):
        if not used[j]:
            scores.append(np.nan)
            continue
        with np.errstate(divide="ignore", invalid="ignore"):
            m = -2.5 * np.log10(flux[:, j] / (total - flux[:, j]))
        scores.append(robust(binned(m, BIN)))
    return np.argsort(np.nan_to_num(scores, nan=np.inf))


def comparison_sets(flux, stars, xy=None):
    """The comparison sets: indices into the comparison stars."""
    order = ranked(flux)
    target = stars[0]
    comps = stars[1:]
    sets = {"all": np.arange(flux.shape[1]), "best 20": order[:20], "best 10": order[:10], "best 5": order[:5]}
    if np.isfinite(target[3]):
        like = np.flatnonzero((np.abs(comps[:, 2] - target[2]) < 1.0) & (np.abs(comps[:, 3] - target[3]) < 0.3))
        if len(like) >= 3:
            sets["like it"] = like
    if xy is not None:
        sets["nearest 10"] = np.argsort(np.hypot(*(xy[1:] - xy[0]).T))[:10]
    return sets


def correlation(a, b):
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 10 or np.std(a[ok]) == 0 or np.std(b[ok]) == 0:
        return None
    return round(float(np.corrcoef(a[ok], b[ok])[0, 1]), 2)


def accepted_only(session, data, frames):
    """The measurements of the frames the run kept (frames.jsonl
    "accepted"): a frame thrown out for cloud is not the star's light.
    20 October 2026: the 19 cloudy frames at the end made the depths nonsense."""
    import stacking
    log = {r["index"]: r for r in stacking.log_entries(session / "frames.jsonl")}
    keep = np.array([log.get(int(f.stem.split("-")[1]), {}).get("accepted", False) for f in frames])
    out = dict(data)
    out["flux"] = data["flux"][:, :, keep]
    for k in ("jd", "x", "y", "fwhm", "sky"):
        out[k] = data[k][keep]
    return out


def judge(p, stars, xy, data):
    """Every way's figures, the best first."""
    import transits
    flux, jd = data["flux"], data["jd"]
    middle = transits.transits_between(p, np.nanmin(jd) - 0.5, np.nanmax(jd) + 0.5)
    middle = min(middle, key=lambda m: abs(m - np.nanmean(jd))) if middle else None
    half = p["hours"] / 48
    before = jd < (middle - half) if middle else np.ones(len(jd), bool)
    if before.sum() < 3 * BIN:
        raise interface.Refusal("NO_SESSION", "Too little of the night was before the transit to measure its baseline.")
    mass = airmass(jd, p["ra"], p["dec"])
    rows = []
    # A mono frame's three "colours" are one grey: ranked once, as "all".
    grey = np.array_equal(flux[0, 1], flux[0, 2], equal_nan=True) and np.array_equal(flux[0, 2], flux[0, 3], equal_nan=True)
    for v, variant in enumerate(VARIANTS):
        for c, channel in enumerate(CHANNELS):
            if grey and c:
                continue
            for a, aperture in enumerate(APERTURES):
                f = flux[v, c, :, :, a]
                target, comps = f[:, 0], f[:, 1:]
                total, used = steady_sum(comps)
                bright = [robust(binned(-2.5 * np.log10(comps[:, j] / (total - comps[:, j]))[before], BIN))
                          for j in np.flatnonzero((stars[1:, 2] < 13.0) & used)]
                bright_rms = 1000 * float(np.nanmedian(bright)) if bright else np.nan
                for name, pick in comparison_sets(comps, stars, xy).items():
                    mag = light_curve(target, comps[:, pick])
                    mag = mag - np.nanmedian(mag[before])
                    scatter, beta = falls(mag[before])
                    # The scatter in the transit too, about its own level: a way picked
                    # for a quiet baseline alone could be quiet there by chance.
                    during = binned(np.where(before, np.nan, mag), BIN)
                    inside = 1000 * robust(during[np.isfinite(during)]) if np.isfinite(during).sum() > 4 else np.nan
                    t = binned(jd, BIN)
                    m = binned(mag, BIN)
                    fit = transits.fit(t, m, middle, p["hours"]) if middle else None
                    ok = before & np.isfinite(mag)
                    slope = 1000 / 24 * float(np.polyfit(jd[ok], mag[ok], 1)[0]) if ok.sum() > 10 else np.nan   # mmag an hour
                    rows.append({
                        "stripes": variant, "channel": channel, "aperture": aperture, "comparison": name,
                        "comparison_stars": int(len(pick)),
                        "baseline_rms_mmag": round(scatter.get(BIN, np.nan), 2),
                        "transit_rms_mmag": round(inside, 2),
                        "bright_star_rms_mmag": round(bright_rms, 2),
                        "rms_by_frames": {str(k): round(val, 2) for k, val in scatter.items()},
                        "beta": round(beta, 2) if np.isfinite(beta) else None,
                        "depth": fit and fit["depth"], "depth_error": fit and fit["depth_error"],
                        "baseline_slope_mmag_per_h": round(slope, 2) if np.isfinite(slope) else None,
                        "follows": {k: correlation(mag[before], data[s][before] if s != "airmass" else mass[before])
                                    for k, s in (("x", "x"), ("y", "y"), ("width", "fwhm"), ("sky", "sky"),
                                                 ("airmass", "airmass"))}})
    # The worse of the two scatters, so a way is not chosen for one quiet stretch.
    rows.sort(key=lambda r: np.nan_to_num(np.nanmax([r["baseline_rms_mmag"], r["transit_rms_mmag"]]), nan=1e9))
    return {"planet": p["planet"], "predicted_middle": middle, "frames": int(len(jd)),
            "frames_before": int(before.sum()), "ways": rows}


def run(args, say=print):
    session = Path(args.session)
    if not session.is_dir():
        raise interface.Refusal("NO_SESSION", f"No session folder {session}.")
    p, stars, data = measure_night(session, args.planet, say, again=args.again, first=args.first)
    import vet
    data = accepted_only(session, data, vet.restack_frames(session)[:args.first])
    _, _, xy, _ = chosen_stars(session, args.planet)
    answer = judge(p, stars, xy, data)
    answer["session"] = session.name
    records.write(session / "precision.json", answer, stamp=True, default=float)
    ways = answer["ways"]
    usual = next((w for w in ways if (w["stripes"], w["channel"], w["aperture"], w["comparison"])
                  == ("destriped", "all", "weighted", "all")), None)
    say(f"{p['planet']}, {answer['frames']} frames ({answer['frames_before']} before the transit); "
        f"scatter per {BIN} frames before it / during it, best ways first (the worse of the two):")
    for w in ways[:12] + ([usual] if usual and usual not in ways[:12] else []):
        say(f"  {w['baseline_rms_mmag']:6.1f} / {w['transit_rms_mmag']:5.1f} mmag  (stars G<13: "
            f"{w['bright_star_rms_mmag']:5.1f})  beta "
            f"{w['beta']}  {w['stripes']}, {w['channel']}, {w['aperture']}, {w['comparison']} "
            f"({w['comparison_stars']})  depth {w['depth']} ± {w['depth_error']}%  follows {w['follows']}"
            + ("   <- as measured until now" if w is usual else ""))
    say(f"All {len(ways)} ways: {session / 'precision.json'}")
    return answer


def compare_filters(field, say=print):
    """Which filter has measured a field's transits best, from the kept
    precision.json of each session: the worse of each session's baseline
    and in-transit scatter for its best way. Filters are weighed only
    against each other on the same night with one camera, so the sky is
    shared. One such night is provisional; a firm choice needs the same
    filter to win on two or more."""
    import datetime
    import stacking
    import variables
    rows = []
    for kept in sorted((config.DATA / "frames" / stacking.folder_name(field)).glob("*/precision.json")):
        ways = json.loads(kept.read_text(encoding="utf-8")).get("ways") or []
        scatter = [v for v in (ways[0].get("baseline_rms_mmag"), ways[0].get("transit_rms_mmag"))
                   if v is not None and np.isfinite(v)] if ways else []
        if not scatter:
            continue
        camera, band = variables.session_series(kept.parent)
        began = datetime.datetime.strptime(kept.parent.name[:15], "%Y%m%d-%H%M%S")
        rows.append({"camera": camera, "filter": band, "session": kept.parent.name,
                     "night": f"{began - datetime.timedelta(hours=12):%Y-%m-%d}", "mmag": round(float(max(scatter)), 2)})
    for r in rows:
        say(f"  {r['night']} {r['camera']}, {r['filter'] or 'unfiltered'}: {r['mmag']} mmag ({r['session']})")
    newest = max(rows, key=lambda r: r["session"])["camera"] if rows else None
    nights = {}
    for r in rows:
        if r["camera"] == newest and r["filter"]:
            held = nights.setdefault(r["night"], {})
            held[r["filter"]] = min(r["mmag"], held.get(r["filter"], r["mmag"]))
    wins = [min(held, key=held.get) for held in nights.values() if len(held) >= 2]
    choice = wins[0] if wins and len(set(wins)) == 1 else None
    firm = bool(choice and len(wins) >= 2)
    say(f"Use {choice}: lowest scatter on {len(wins)} shared night(s)" + ("." if firm else ", provisional.") if choice
        else f"No choice: {len(wins)} night(s) with two filters, and they {'disagree' if wins else 'are needed'}.")
    return {"field": field, "filters": rows, "shared_nights": len(wins), "choice": choice, "firm": firm,
            "kind": "measured"}


# --- the floor: how far averaging takes it ------------------------------------

FLOOR_G = (9.5, 16.0)               # the stars the floor is measured on
FLOOR_STARS = 60
FLOOR_MINUTES = (1, 2, 5, 10, 20, 30, 60)
CLEAR = 0.1                         # magnitudes of light lost: thicker cloud is patchy (photometry.LOST's note)
SENSOR_ELECTRONS = 3.66 * 100       # a count at gain 100: the IMX183's in both cameras, from the maker's figures


def floor_flux(session, say=print, again=False, faint=None):
    """Many bright stars' light in every frame of any session, kept in
    floor-flux.npz: G, flux [frames, stars], its error from photons, sky and
    read noise, times. A run already measured by measure_night is not
    measured again; its errors are photons alone."""
    import functools
    import depth
    import photometry as ph
    import stacking
    import variables
    from concurrent.futures import ProcessPoolExecutor
    from datetime import datetime
    head = stacking.load_light(sorted(session.glob("light-*.fits"))[0])[1]
    exposure, gain = float(head["EXPTIME"]), int(float(head["GAIN"]))
    told = {"exposure": exposure, "gain": gain, "camera": head.get("INSTRUME"), "filter": head.get("FILTER")}
    if faint is None and (session / "precision-flux.npz").exists():
        saved = np.load(session / "precision-flux.npz")
        planet = json.loads((session / "precision.json").read_text(encoding="utf-8"))["planet"]
        _, stars, _, _ = chosen_stars(session, planet)
        flux = saved["flux"][0, 0, :, :, APERTURES.index("2 FWHM")]
        electrons = np.clip(flux, 0, None) * SENSOR_ELECTRONS / gain
        ok = (stars[:, 2] >= FLOOR_G[0]) & (stars[:, 2] <= FLOOR_G[1])
        with np.errstate(divide="ignore", invalid="ignore"):
            error = flux / np.sqrt(electrons)
        return stars[ok], saved["jd"], flux[:, ok], error[:, ok], dict(told, errors="photons alone")
    kept = session / ("floor-flux.npz" if faint is None else "floor-flux-faint.npz")
    if kept.exists() and not again:
        z = np.load(kept)
        scatter = []
        for a in range(z["flux"].shape[2]):
            f, e = z["flux"][:, :, a], z["error"][:, :, a]
            ok = (np.isfinite(f) & (f > 0)).mean(axis=0) >= PRESENT
            row = (np.isfinite(f[:, ok]) & (f[:, ok] > 0)).all(axis=1)
            scatter.append(1000 * float(np.median([robust(m) for m in against_the_rest(f[row][:, ok], e[row][:, ok])[0].T]))
                           if ok.sum() >= 8 and row.sum() >= 10 else np.inf)
        a, wide = int(np.argmin(scatter)), float(z["fwhm"])
        ways = {f"{radius / wide:.1f} FWHM": round(v, 1) for radius, v in zip(ph.RADII, scatter) if np.isfinite(v)}
        say("  one frame's scatter by aperture radius, mmag: " + ", ".join(f"{k} {v}" for k, v in ways.items()))
        return (z["stars"], z["jd"], z["flux"][:, :, a], z["error"][:, :, a],
                dict(told, errors="photons, sky and read noise", apertures_mmag=ways, aperture_px=ph.RADII[a]))
    frames = stacking.on_target(sorted(session.glob("light-*.fits")), say)
    calibration = stacking._calibration(exposure, gain, stacking.worker_cards(head))
    target, _ = ph.target_of(session)
    hint = target["ra"], target["dec"]
    for first in frames[::max(1, len(frames) // 6)]:
        raw = calibration.apply(stacking.load_light(first)[0])
        _, wcs, small = ph.sky_places(raw, [hint], hint)
        if wcs is not None:
            break
    else:
        raise interface.Refusal("PLATE_SOLVE_FAILED", f"No frame tried of {session.name} would plate-solve.")
    ra, dec = (float(v) for v in wcs.wcs.crval)
    scale = 3600 * math.sqrt(abs(np.linalg.det(wcs.wcs.cd)))
    stars, xy, alone = variables.placed(depth.gaia(ra, dec, round(math.hypot(*small) * scale / 7200, 2)), wcs, small,
                                        *(faint or FLOOR_G))
    # The brightest that leave room under the camera's full range (half of it: seeing sharpens some frames).
    counts = stacking.load_light(first)[0]
    peaks = np.array([counts[max(int(y) - 8, 0):int(y) + 9, max(int(x) - 8, 0):int(x) + 9].max(initial=0)
                      if a else np.inf for (x, y), a in zip(2 * xy + 0.5, alone)], float)
    pick = np.flatnonzero(peaks < ph.FULL / 2)
    pick = pick[np.argsort(stars[pick, 2])][:FLOOR_STARS]
    stars, places = stars[pick], 2 * xy[pick] + 0.5
    # photometry.one() drops a frame whose first star is off it: put the most central first.
    central = int(np.argmin(np.hypot(*(places - np.array(raw.shape[::-1]) / 2).T)))
    order = np.r_[central, np.delete(np.arange(len(stars)), central)]
    stars, places = stars[order], places[order]
    say(f"{session.name}: {len(stars)} stars in {len(frames)} frames of {exposure:g} s")
    rows = []
    with ProcessPoolExecutor(ph.WORKERS, initializer=stacking.end_with_parent) as pool:
        for i, row in enumerate(pool.map(functools.partial(ph.one, stars=stars[:, :2].tolist(), places=places,
                                                           hint=hint), map(str, frames)), 1):
            rows.append(row)
            if i % 40 == 0 or i == len(frames):
                say(f"  measured {i} of {len(frames)} frames")
    rows = [r for r in rows if "flux" in r]
    widths = np.array([r["fwhm"] for r in rows])
    every, errors = (np.array([np.array(r[k], float) for r in rows]) for k in ("flux", "error"))     # [frames, stars, radii]
    peak = np.array([r["peak"] for r in rows], float)
    fine = np.nanpercentile(peak, 99, axis=0) < ph.FULL                 # never near the camera's full range
    jd = np.array([datetime.fromisoformat(r["utc"]).timestamp() / 86400 + 2440587.5 for r in rows])
    np.savez_compressed(kept, stars=stars[fine], jd=jd, flux=every[:, fine], error=errors[:, fine], fwhm=np.median(widths))
    return floor_flux(session, say, False, faint)


def against_the_rest(flux, error):
    """Each star's magnitude against the others' summed light, weighted by
    how steady each is; and the noise that light alone predicts."""
    level = np.nanmedian(flux, axis=0)
    rel, err = flux / level, error / level
    weight = np.ones(flux.shape[1])
    for _ in range(3):
        mean = np.array([np.average(np.delete(rel, j, 1), axis=1, weights=np.delete(weight, j)) for j in range(rel.shape[1])]).T
        mags = -2.5 * np.log10(rel / mean)
        mags -= np.median(mags, axis=0)
        weight = 1 / np.maximum([robust(m) for m in mags.T], 1e-4) ** 2
    w = weight / weight.sum()
    noise = 1.0857 * np.sqrt(np.median(err, axis=0) ** 2 + np.sum((w * np.median(err, axis=0)) ** 2))
    return mags, noise, w


def by_time(jd, mags, minutes):
    """The means of successive stretches of `minutes`, and how many frames
    each holds; only stretches at least half full."""
    slot = np.floor((jd - jd[0]) * 1440 / minutes).astype(int)
    sizes = np.bincount(slot)
    full = np.flatnonzero(sizes >= 0.5 * np.max(sizes))
    return np.array([mags[slot == k].mean(axis=0) for k in full]), sizes[full]


def box_error(jd, mag, hours):
    """The depth (mag) of a box of `hours` in the run's middle, fitted with a
    straight line through the baseline."""
    t = (jd - jd.mean()) * 24
    x = np.column_stack([np.ones_like(t), t, np.abs(t - (t[0] + t[-1]) / 2) < hours / 2])
    return float(np.linalg.lstsq(x, mag, rcond=None)[0][2])


def floor(session, say=print, again=False, faint=None):
    """How the scatter falls with time averaged, against what photons and the
    air allow, and what that says of a dip of a few hundred parts a million."""
    import photometry as ph
    stars, jd, flux, error, about = floor_flux(session, say, again, faint)
    seen = np.isfinite(flux) & (flux > 0)
    stars, flux, error = (stars[seen.mean(axis=0) >= PRESENT], flux[:, seen.mean(axis=0) >= PRESENT],
                          error[:, seen.mean(axis=0) >= PRESENT])
    whole = (np.isfinite(flux) & (flux > 0)).all(axis=1)
    # Light lost against the half hour round it: the slow loss as the field sinks is the air, not cloud.
    total = np.where(whole, np.nansum(flux, axis=1), np.nan)
    usual = np.array([np.nanpercentile(total[np.abs(jd - t) < 15 / 1440], 90) if whole[np.abs(jd - t) < 15 / 1440].any() else np.nan
                      for t in jd])
    with np.errstate(invalid="ignore"):
        lost = np.nan_to_num(-2.5 * np.log10(total / usual), nan=9.0)
    clear = whole & (lost < CLEAR)
    jd, flux, error = jd[clear], flux[clear], error[clear]
    if len(jd) < 20 or flux.shape[1] < 8:
        raise interface.Refusal("NO_USABLE_FRAMES", f"{len(jd)} clear frames and {flux.shape[1]} stars: too few.")
    mags, noise, weight = against_the_rest(flux, error)
    # A star far noisier than its brightness explains is variable or badly placed.
    own = np.array([robust(m) for m in mags.T])
    keep = own < 2 * np.median(own / noise) * noise
    stars, mags, noise = stars[keep], mags[:, keep], noise[keep]
    mass = float(np.nanmedian(airmass(jd, *np.median(stars[:, :2], axis=0))))
    air = ph.scintillation(about["exposure"], mass if np.isfinite(mass) else 1.3)
    span = (jd[-1] - jd[0]) * 24
    duty = len(jd) * about["exposure"] / 3600 / (span + about["exposure"] / 3600)
    say(f"{session.name}: {about['camera']}, {about['filter'] or 'no filter'}, {about['exposure']:g} s, gain {about['gain']}; "
        f"{len(jd)} clear frames over {span:.1f} h (shutter open {100 * duty:.0f}%), {len(stars)} stars, airmass {mass:.2f}")
    line = np.column_stack([np.ones_like(jd), jd - jd.mean()])
    straight = mags - line @ np.linalg.lstsq(line, mags, rcond=None)[0]
    rows = []
    for lo, hi in ((7.0, 8.5), (8.5, 9.5), (9.5, 10.5), (10.5, 11.5), (11.5, 12.0), (12.0, 13.0), (13.0, 14.0), (14.0, 15.0), (15.0, 16.0), (16.0, 17.0), (17.0, 18.0)):
        this = (stars[:, 2] >= lo) & (stars[:, 2] < hi)
        if this.sum() < 3:
            continue
        rate = np.median(np.nanmedian(flux[:, keep][:, this], axis=0)) * SENSOR_ELECTRONS / about["gain"] / about["exposure"]
        one_frame = 1000 * float(np.median(np.std(mags[:, this], axis=0, ddof=1)))
        light = 1000 * float(np.median(noise[this]))
        row = {"G": [lo, hi], "stars": int(this.sum()), "electrons_per_s": round(float(rate)),
               "one_frame_mmag": round(one_frame, 2), "photons_sky_mmag": round(light, 2), "air_mmag": round(1000 * air, 2),
               "averaged": []}
        for minutes in FLOOR_MINUTES:
            means, sizes = by_time(jd, mags[:, this], minutes)
            level, _ = by_time(jd, straight[:, this], minutes)
            if len(means) < 3 or np.median(sizes) < 2:
                continue
            n = float(np.median(sizes))
            row["averaged"].append({
                "minutes": minutes, "stretches": len(means), "frames": n,
                "mmag": round(1000 * float(np.median(np.std(means, axis=0, ddof=1))), 2),
                "less_a_line_mmag": round(1000 * float(np.median(np.std(level, axis=0, ddof=min(2, len(level) - 1)))), 2),
                "if_random_mmag": round(one_frame / math.sqrt(n), 2),
                "light_and_air_mmag": round(math.hypot(light, 1000 * air) / math.sqrt(n), 2)})
        rows.append(row)
        say(f"  G {lo}-{hi}: {row['stars']} stars, {row['electrons_per_s']} electrons/s; one frame {one_frame:.1f} mmag, "
            f"light allows {light:.1f}, the air {1000 * air:.1f}")
        for a in row["averaged"]:
            say(f"    {a['minutes']:3d} min x{a['stretches']:<3d} {a['mmag']:6.2f} mmag; less a line {a['less_a_line_mmag']:6.2f}; "
                f"if random {a['if_random_mmag']:6.2f}; light and air {a['light_and_air_mmag']:6.2f}")
    answer = {"session": session.name, **about, "clear_frames": len(jd), "hours": round(span, 2), "duty": round(duty, 2),
              "airmass": round(mass, 2), "stars": len(stars), "scatter": rows, "dips": None, "kind": "measured"}
    if span >= 2.8:
        answer["dips"] = planted_dips(jd, mags, stars, say)
    records.write(session / ("precision-floor.json" if faint is None else "precision-floor-faint.json"), answer, stamp=True, default=float)
    return answer


def planted_dips(jd, mags, stars, say, hours=1.4, depths=(200, 300, 500, 1000), brightest=30):
    """Dips of `hours` planted in the brightest stars' curves and fitted with a
    line through the baseline, at a known time: how often each depth stands 3
    and 5 times clear of what the same fit finds with nothing planted. Then
    looked for without the time. The stars share one night's air and
    comparison stars, so their spread stands in for nights, imperfectly."""
    m = mags[:, np.argsort(stars[:, 2])[:brightest]]
    t = (jd - jd[0]) * 24
    x = np.column_stack([np.ones_like(t), t - t.mean()])

    def fits(middles):
        """[middles, stars]: the depth of a box at each middle."""
        out = []
        for mid in middles:
            box = (np.abs(t - mid) < hours / 2).astype(float)
            out.append(np.linalg.lstsq(np.column_stack([x, box]), m, rcond=None)[0][2])
        return np.array(out)
    middle = t[-1] / 2
    inside = (np.abs(t - middle) < hours / 2).astype(float)
    none = fits([middle])[0]
    error = robust(none)
    random = np.median(np.std(m, axis=0, ddof=1)) * math.sqrt(1 / inside.sum() + 1 / (len(t) - inside.sum()))
    ppm = 1 / 1.0857e-6
    middles = np.arange(hours / 2 + 0.2, t[-1] - hours / 2 - 0.2, 0.05)
    bare = fits(middles)
    out = {"hours": hours, "stars": m.shape[1], "one_night_error_ppm": round(error * ppm), "if_random_ppm": round(random * ppm),
           "planted": []}
    say(f"  a {hours:g} h dip, {m.shape[1]} stars: one night's error on its depth {error * ppm:.0f} ppm; random noise alone "
        f"{random * ppm:.0f}")
    for depth in depths:
        put = depth / ppm
        with_it = none - np.median(none) + put
        # A planted box adds, at every trial middle, exactly what the same fit makes of the bare box.
        shape = np.array([np.linalg.lstsq(np.column_stack([x, np.abs(t - mid) < hours / 2]), inside, rcond=None)[0][2]
                          for mid in middles])[:, None] * put
        near = float(np.mean(np.abs(middles[np.argmax(bare + shape, axis=0)] - middle) < 0.25)) if len(middles) else None
        row = {"ppm": depth, "found_3_sigma": round(float(np.mean(with_it > 3 * error)), 2),
               "found_5_sigma": round(float(np.mean(with_it > 5 * error)), 2), "blind_within_15_min": near,
               "nights_for_5_sigma": math.ceil((5 * error / put) ** 2)}
        out["planted"].append(row)
        say(f"    {depth} ppm: 3 sigma on {100 * row['found_3_sigma']:.0f}% of curves, 5 sigma on {100 * row['found_5_sigma']:.0f}%; "
            f"{row['nights_for_5_sigma']} nights for 5 sigma if they average down")
    out["blind_by_chance"] = float(np.mean(np.abs(middles[np.argmax(bare, axis=0)] - middle) < 0.25)) if len(middles) else None
    return out


# --- the budget: what a telescope could do on a bright star ------------------

RATE = 4000             # electrons a second from a G 10.5 star, 150 mm, L filter, 183M (measured, 5 and 20 December 2026)
SKY_RATE = 690          # electrons a second of sky in its aperture in the garden (5 December 2026)
TURBULENCE = 1.57       # C_Y, m^(2/3) s^(1/2): Paranal's (Osborn 2015; Bryant 2020). Ours is not known
SCALE_HEIGHT = 8000     # metres


def budget(mag, hours, duty, diameter=150, site_m=50, sky=1.0, compare=3.0, airmass_=1.2, baseline=2.0, floor_ppm=0.0,
           telescopes=1):
    """The error (ppm) on one dip's depth: light, sky and the air's flicker
    (the modified Young's formula, Bryant et al. 2020, equation 2), the
    comparison stars giving `compare` times the star's light, `baseline` hours
    outside the dip, and a floor that no averaging within a night beats."""
    area = (diameter / 150) ** 2
    rate = RATE * 10 ** (-0.4 * (mag - 10.5)) * area
    seconds = hours * 3600 * duty
    light = (rate * (1 + 1 / compare) + SKY_RATE * sky * area * (1 + 1 / compare)) / (rate ** 2 * seconds)
    air = 1e-5 * TURBULENCE ** 2 * (diameter / 1000) ** (-4 / 3) * airmass_ ** 3 * math.exp(-2 * site_m / SCALE_HEIGHT) / seconds
    air *= 1 + 1 / 4            # some four comparison stars share the flicker between them
    outside = 1 + hours / baseline
    return {"light": 1e6 * math.sqrt(light * outside), "air": 1e6 * math.sqrt(air * outside),
            "one_dip": math.sqrt((1e12 * (light + air) * outside + floor_ppm ** 2) / telescopes)}


def budgets(mag, hours, depths, say=print):
    rows = []
    for name, kw in (("150 mm, garden, shutter open 55% as now", dict(duty=0.55)),
                     ("the same, shutter open 85%", dict(duty=0.85)),
                     ("the same, with a 300 ppm floor", dict(duty=0.85, floor_ppm=300)),
                     ("the same, sky 1 mag darker", dict(duty=0.85, sky=0.4)),
                     ("the same, 1 mag darker and 500 m up", dict(duty=0.85, sky=0.4, site_m=500)),
                     ("200 mm, garden, 85%", dict(duty=0.85, diameter=200)),
                     ("254 mm, garden, 85%", dict(duty=0.85, diameter=254)),
                     ("350 mm, garden, 85%", dict(duty=0.85, diameter=350)),
                     ("254 mm, 1 mag darker and 500 m up", dict(duty=0.85, diameter=254, sky=0.4, site_m=500))):
        b = budget(mag, hours, **kw)
        rows.append({"case": name, **{k: round(v) for k, v in b.items()},
                     "dips_for_5_sigma": {str(d): math.ceil((5 * b["one_dip"] / d) ** 2) for d in depths}})
        say(f"  {name:42s} light {b['light']:4.0f}, air {b['air']:4.0f}, one dip {b['one_dip']:4.0f} ppm; dips for 5 sigma: "
            + ", ".join(f"{d:g} ppm {n}" for d, n in zip(depths, rows[-1]["dips_for_5_sigma"].values())))
    return {"G": mag, "hours": hours, "cases": rows, "kind": "calculated"}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", nargs="?", help="the night's session folder")
    ap.add_argument("--planet", help="the planet, as the archive names it (\"WASP-12 b\")")
    ap.add_argument("--compare", metavar="FIELD", help="which filter has measured this field's transits best; only reads")
    ap.add_argument("--again", action="store_true", help="measure the frames again, not from precision-flux.npz")
    ap.add_argument("--floor", action="store_true",
                    help="any run: how far averaging takes it, against photons and the air, and what a dip of 250 ppm would need")
    ap.add_argument("--budget", nargs="+", type=float, metavar="N",
                    help="G HOURS PPM...: a calculation, how many dips this and larger telescopes would need")
    ap.add_argument("--faint", nargs=2, type=float, metavar=("FROM", "TO"),
                    help="with --floor: stars of these Gaia magnitudes, not the brightest that are not overexposed")
    ap.add_argument("--first", type=int, metavar="N", help="only the first N frames: a quick try")
    args = ap.parse_args()
    if args.compare:
        interface.main("precision", lambda: compare_filters(args.compare), False)
        return
    if args.budget:
        if len(args.budget) < 3:
            ap.error("--budget needs a magnitude, the dip's hours and at least one depth in ppm")
        interface.main("precision", lambda: budgets(args.budget[0], args.budget[1], args.budget[2:]), False)
        return
    if args.floor and args.session:
        interface.main("precision", lambda: jobs.run_as(
            "precision", lambda: floor(Path(args.session).resolve(), again=args.again,
                                        faint=tuple(args.faint) if args.faint else None)), False)
        return
    if not args.session or not args.planet:
        ap.error("name a session and --planet or --floor, or --compare FIELD")
    interface.main("precision", lambda: jobs.run_as("precision", lambda: run(args)), False)


if __name__ == "__main__":
    main()
