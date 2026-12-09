#!/usr/bin/env python3
"""One filter's stacks of different exposure lengths made into one, each
weighted by its own measured noise.

    ./mergestacks.py IC405 OIII frames/IC405/combined-OIII frames/IC405/20261206-021855

The stacks are lined up on the first (as colour.py lines up its filters),
scaled to the first by their stars' measured brightness (not by exposure:
another night's sky and clarity change it), and averaged with weights
1/noise^2, the noise measured in each one's sky after scaling. Only where
every stack reaches is kept. The result is frames/NAME/combined-FILTER-merged/
(final.fits, restack.json), which colour.py takes as FILTER's stack when it
holds the most exposure. The record says each stack's noise and weight and
the merged noise, so the gain is measured rather than assumed.

Why not one restack of every frame: restack's quality pass judges each frame's
star flux and noise against the best frame's without allowing for its length,
so 120 s and 300 s frames would be judged against each other unfairly, and
mixing lengths there lost NGC 2174's deep Ha (21 November 2026). Made
9 December 2026 for IC 405's 55 minutes of 300 s OIII."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits
from scipy import ndimage

import colour
import config
import records
import stacking


def per_frame_exposure(folder):
    """The exposure every frame of a stack was scaled to: its first frame's."""
    try:
        frames = json.loads((folder / "restack.json").read_text())["frames"]
        return float(frames[0]["exposure"])
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        head = fits.getheader(folder / "final.fits")
        return float(head["EXPTIME"]) / max(int(head.get("NFRAMES", 1)), 1)


def sky_noise(plane):
    """The pixel-to-pixel noise of the sky: what is left after a smooth
    version is taken off, stars clipped out, as a robust deviation."""
    finite = np.isfinite(plane) & (plane != 0)
    fill = np.where(finite, plane, np.nanmedian(plane[finite]))
    rest = (fill - ndimage.gaussian_filter(fill, 8))[finite]
    for _ in range(3):
        spread = 1.4826 * np.median(np.abs(rest - np.median(rest)))
        rest = rest[np.abs(rest - np.median(rest)) < 4 * spread]
    return float(1.4826 * np.median(np.abs(rest - np.median(rest))))


def star_ratio(plane, first, stars):
    """How much brighter the same stars are in `plane` than in `first`: the
    median over the first's stars of their light above the local sky. Not
    the exposures' ratio: IC 405's 300 s OIII stars were 1.14 times the 120 s
    ones, not 2.5, the sky and its clarity being another night's (9 December
    2026)."""
    rows, cols = first.shape
    ratios = []
    for x, y, *_ in stars[:200]:
        x, y = int(x), int(y)
        if not (15 < x < cols - 15 and 15 < y < rows - 15):
            continue
        light = []
        for image in (first, plane):
            near = image[y - 15:y + 16, x - 15:x + 16]
            core = image[y - 6:y + 7, x - 6:x + 7]
            if not (np.all(np.isfinite(near))):
                break
            light.append(float(core.sum() - np.median(near) * core.size))
        if len(light) == 2 and light[0] > 0 and light[1] > 0:
            ratios.append(light[1] / light[0])
    if len(ratios) < 20:
        raise SystemExit(f"only {len(ratios)} stars to compare: cannot scale the stacks to each other")
    return float(np.median(ratios)), len(ratios)


def merge(name, band, folders, say=print):
    folders = [Path(f) for f in folders]
    heads = [fits.getheader(f / "final.fits") for f in folders]
    if any(str(h.get("FILTER", "")).strip() != band for h in heads):
        raise SystemExit(f"not all {band}: " + ", ".join(f"{f.name} {h.get('FILTER')}" for f, h in zip(folders, heads)))
    if not all(h.get("TY_CALIB") is True for h in heads):
        raise SystemExit("a stack is not calibrated: " + ", ".join(f.name for f, h in zip(folders, heads)
                                                                       if h.get("TY_CALIB") is not True))
    base = per_frame_exposure(folders[0])
    loaded = [colour.brightness(f / "final.fits") for f in folders]
    # Cut to the size they share before lining up, as colour.combine does.
    size = (min(i.shape[0] for i in loaded), min(i.shape[1] for i in loaded))
    loaded = [i[:size[0], :size[1]] for i in loaded]
    first = loaded[0]
    reference = {"square": stacking.centre_square(np.nan_to_num(first)), "stars": stacking.find_stars(np.nan_to_num(first))}
    planes, rows = [], []
    for folder, head, plane in zip(folders, heads, loaded):
        exposure = per_frame_exposure(folder)
        plane = np.where(colour.covered(plane), plane, np.nan)
        info = {"matched": None, "residual": 0.0}
        if folder != folders[0]:
            plane, info, turned = colour.lined_up(plane, reference)
            if not colour.fits_well(info):
                raise SystemExit(f"{folder.name} does not line up on {folders[0].name}: {info}")
        ratio, compared = (1.0, None) if folder == folders[0] else star_ratio(plane, first, reference["stars"])
        plane = plane / ratio
        noise = sky_noise(plane)
        planes.append(plane)
        rows.append({"stack": str(folder / "final.fits"), "exposure_s": exposure, "scaled_by": round(1 / ratio, 4),
                     "by_exposure_would_be": round(base / exposure, 4), "stars_compared": compared,
                     "minutes": round(float(head["EXPTIME"]) / 60, 1), "frames": head.get("NFRAMES"),
                     "matched": info.get("matched"), "residual_px": info.get("residual"), "noise": round(noise, 4)})
        say(f"  {folder.name}: {rows[-1]['minutes']} min at {exposure:g} s, "
            f"stars x{ratio:.3f} the first's ({compared} stars), sky noise after scaling {noise:.3f}")
    weights = np.array([1 / r["noise"] ** 2 for r in rows])
    weights /= weights.sum()
    everywhere = np.all([np.isfinite(p) for p in planes], axis=0)
    merged = sum(w * np.nan_to_num(p) for w, p in zip(weights, planes))
    merged = np.where(everywhere, merged, 0).astype(np.float32)
    noise = sky_noise(np.where(everywhere, merged, np.nan))
    expected = float(1 / np.sqrt(sum(1 / r["noise"] ** 2 for r in rows)))
    for r, w in zip(rows, weights):
        r["weight"] = round(float(w), 4)
    total = sum(float(h["EXPTIME"]) for h in heads)
    out = config.DATA / "frames" / stacking.folder_name(name) / f"combined-{band}-merged"
    out.mkdir(parents=True, exist_ok=True)
    head = heads[0].copy()
    for key in ("NAXIS1", "NAXIS2", "NAXIS3"):
        head.remove(key, ignore_missing=True)
    head["EXPTIME"] = total
    head["NFRAMES"] = sum(int(h.get("NFRAMES", 0)) for h in heads)
    head["TY_MERGE"] = (len(folders), "stacks of other lengths merged by mergestacks.py")
    fits.writeto(out / "final.fits", np.repeat(merged[None], 3, axis=0), head, overwrite=True)
    held = sorted({s for f in folders for s in colour.holds(f)})
    summary = {"sessions": [str((config.DATA / "frames" / stacking.folder_name(name) / s).relative_to(config.DATA))
                            for s in held],
               "total_exposure_s": total, "noise": round(noise, 4), "noise_expected": round(expected, 4),
               "noise_first": rows[0]["noise"], "gain_in_snr": round(rows[0]["noise"] / noise, 3),
               "covered_share": round(float(everywhere.mean()), 3), "stack": str(out / "final.fits")}
    records.write(out / "restack.json", {"merged": rows, "summary": summary, "kept": [], "frames": []})
    say(f"merged: {total / 60:.0f} min, sky noise {noise:.3f} against {rows[0]['noise']:.3f} in the first "
        f"(expected {expected:.3f}): signal to noise x{summary['gain_in_snr']:.2f}; {out / 'final.fits'}")
    return summary


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", help="the object, as its folder under frames/")
    ap.add_argument("band", help="the filter, as the stacks' FILTER card says")
    ap.add_argument("stacks", nargs="+", help="stack folders (each with final.fits), the first the reference")
    args = ap.parse_args(argv)
    if len(args.stacks) < 2:
        sys.exit("two stacks at least")
    merge(args.name, args.band, args.stacks)


if __name__ == "__main__":
    main()
