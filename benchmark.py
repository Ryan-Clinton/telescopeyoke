#!/usr/bin/env python3
"""Run a published processing workflow on the same frames picture.py uses, to compare the pictures.

    ./benchmark.py autosiril IC405 --palette HOO      autoSiril (github.com/jcdoll/autoSiril) on IC 405
    ./benchmark.py autosiril NGC2174 --palette SHO --plan   the job it would run, nothing written

The frames and the calibration masters are the ones picture.py chooses (picture.plan), so a difference
between the pictures is the workflow's, not the data's. autoSiril expects its own folder layout:
lights as plain FITS (header in the primary HDU) in BASE/NAME/DATE/FILTEREXP/, masters in
BASE/calibration/masters/{darks,flats,biases}/ named by exposure, temperature and filter, and a job
file. This builds that under config.DATA/bench/autosiril/ (the lights rewritten uncompressed, the
masters picture.py would give Siril) and runs autoSiril there with its own defaults. Run on the
desktop, where Siril and autoSiril are (TY_AUTOSIRIL: its checkout, with its .venv).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from astropy.io import fits

import config
import picture

# autoSiril's job keys for each filter, and the job type for each palette (its README).
CHANNEL = {"Ha": "H", "OIII": "O", "SII": "S", "L": "L", "R": "R", "G": "G", "B": "B"}
DATE = "2026_12_10"
# The 183M writes its 12-bit values as they are (at most 4095), not shifted into 16 bits as most capture software
# does, so Siril sees the brightest pixel as 0.0625. autoSiril's stretches and StarNet are tuned for full-range data:
# on ours its star layer came out zero (NGC 281, 10 December 2026). Lights and darks are multiplied by 16 for it,
# which changes no information; the flats are normalised and stay as they are. picture.py's stacking normalises
# its output, which is why it did not show there.
# The factor comes from the native bit depth: the TY_BITS card written at capture since 10 December 2026, or for
# older frames the camera profile named in INSTRUME. A frame with neither stops the build rather than being guessed
# from its brightest pixel. TY_BENCH_SHIFT overrides.
NATIVE_BITS = {"183m": 12}


def shift_for(lights):
    if "TY_BENCH_SHIFT" in os.environ:
        return int(os.environ["TY_BENCH_SHIFT"])
    bits = set()
    for f in lights:
        with fits.open(f) as h:
            header = next(u for u in h if u.data is not None).header
        n = header.get("TY_BITS") or NATIVE_BITS.get(str(header.get("INSTRUME", "")).lower())
        if not n:
            raise SystemExit(f"{f}: no TY_BITS card and camera {header.get('INSTRUME')!r} has no known bit depth")
        bits.add(int(n))
    if len(bits) != 1:
        raise SystemExit(f"one group with mixed bit depths {sorted(bits)}")
    return 2 ** (16 - bits.pop())
# autoSiril names masters by a calibration date; one date for this bench


def build(name, palette, say=print, write=True):
    """The bench folder and the job: lights and masters for autoSiril, from picture.plan."""
    lum = picture.LUMINANCE.get(palette)
    bands = list(dict.fromkeys(picture.PALETTES[palette] + ((lum,) if lum else ())))
    chosen = picture.plan(name, bands, say=lambda *_: None)
    # One folder for each target and palette, made afresh, so no frame or master from another target or an
    # earlier run is in it.
    base = config.DATA / "bench" / "autosiril" / f"{name}-{palette}"
    masters = base / "calibration" / "masters"
    if write and base.exists():
        # The inputs are remade; an earlier run's results (autoSiril's processed_* folders, with its stacks,
        # pictures and logs) are kept, moved under results/ by the time they were made.
        for done in base.glob(f"{name}/processed_*"):
            keep = config.DATA / "bench" / "autosiril" / "results" / \
                f"{name}-{palette}-{time.strftime('%Y%m%d-%H%M%S', time.localtime(done.stat().st_mtime))}"
            keep.mkdir(parents=True, exist_ok=True)
            shutil.move(str(done), keep / done.name)
            say(f"earlier results kept: {keep}")
        shutil.rmtree(base)
    lights, written, total = {}, {}, {}
    for band in bands:
        for g in chosen[band]:
            if g["missing"]:
                say(f"{band} {g['exposure_s']:g} s: left out ({'; '.join(g['missing'])})")
                continue
            if len(g["lights"]) == 1:
                # autoSiril registers each group on its own and fails on a group of one (NGC 2174's lone 300 s Ha,
                # 10 December 2026); picture.py stacks it. Said, so the comparison counts it.
                say(f"{band} {g['exposure_s']:g} s: 1 frame left out (autoSiril cannot register a group of one)")
                continue
            exposure = int(round(g["exposure_s"]))
            folder = base / name / DATE / f"{CHANNEL[band]}{exposure}"
            if f"{band}{exposure}" in written:
                # autoSiril tells groups apart only by filter and whole seconds, and names its masters the same way:
                # two groups picture.py keeps apart (gain, offset, binning) would be merged or calibrated wrongly.
                raise SystemExit(f"{band} {exposure} s: two groups picture.py calibrates apart; autoSiril cannot")
            written[f"{band}{exposure}"] = (folder, len(g["lights"]))
            total[band] = total.get(band, 0) + len(g["lights"])
            lights.setdefault(CHANNEL[band], []).append(f"{name}/{DATE}/{CHANNEL[band]}{exposure}")
            temp = int(round(float(fits.getheader(g["lights"][0], 1).get("CCD-TEMP", -5))))
            say(f"{band} {exposure} s: {len(g['lights'])} frames at {temp} C -> {folder.relative_to(base)}")
            if not write:
                continue
            folder.mkdir(parents=True, exist_ok=True)
            shift = shift_for(g["lights"])
            say(f"{band} {exposure} s: lights and dark multiplied by {shift}")
            for n, light in enumerate(g["lights"], 1):
                out = folder / f"light_{n:05d}.fit"
                if not out.exists():
                    with fits.open(light) as h:
                        hdu = next(u for u in h if u.data is not None)
                        header = hdu.header.copy()
                        data = hdu.data
                        if shift > 1:
                            data = (data.astype(np.uint32) * shift).clip(0, 65535).astype(np.uint16)
                        # autoSiril names its stacks by the FILTER card and its palettes want H, O, S, not Ha, OIII, SII.
                        header["FILTER"] = CHANNEL[band]
                        fits.PrimaryHDU(data, header).writeto(out)
            cal = g["calibration"]
            for kind, data, stem in (("darks", cal.dark * shift, f"dark_{exposure}s_{temp}C_{DATE}"),
                                     ("flats", cal.flat, f"flat_{CHANNEL[band]}_{DATE}")):
                (masters / kind).mkdir(parents=True, exist_ok=True)
                out = masters / kind / f"{stem}.fit"
                if out.exists() and not np.array_equal(fits.getdata(out), data.astype(np.float32)):
                    raise SystemExit(f"{out.name}: two different masters for one name; autoSiril would use one for both")
                fits.writeto(out, data.astype(np.float32), overwrite=True)
    if write:
        for key, (folder, n) in written.items():
            got = len(list(folder.glob("*.fit")))
            if got != n:
                raise SystemExit(f"{key}: {got} frames written, picture.py chose {n}")
        say("frames for autoSiril, as picture.py chose them: " + ", ".join(f"{b} {n}" for b, n in total.items()))
        # autoSiril requires a bias master to exist, but calibrates lights with the dark alone when there
        # is one (preprocessing_pipeline.run_pipeline), and our flats are already masters: this zero
        # frame is never applied to anything. Said here so nobody takes it for a real bias.
        (masters / "biases").mkdir(parents=True, exist_ok=True)
        shape = fits.getdata(next((masters / "darks").glob("*.fit"))).shape
        fits.writeto(masters / "biases" / f"bias_{DATE}.fit", np.zeros(shape, np.float32), overwrite=True)
    job = {"name": f"{name}_{palette}_bench", "type": palette,
           "calibration": {"bias": DATE, "darks": DATE, "flats": DATE},
           "lights": lights, "options": {"palette": palette,
           # VeraLux StarComposer's star intensity starts at Log D 1.0, the identity, and its own tooltip calls it
           # the primary control for the person to raise; autoSiril, unattended, keeps 1.0, which left our faint
           # linear stars invisible (NGC 281, 10 December 2026). Its curve is not HyperMetric Stretch's: faint signal
           # is raised by 3**((log_d-1)/2), so 9x at 5, 81x at 9. compose_stars() run on the saved NGC 281 starless
           # image and star mask: of 168 star peaks, 84 were lifted 0.1 or more at 5, all 168 by 0.3 or more at 9.
           "veralux_starcomposer_log_d": 9.0}}
    jobfile = base / "jobs" / f"{name}-{palette}.json"
    if write:
        jobfile.parent.mkdir(parents=True, exist_ok=True)
        jobfile.write_text(json.dumps(job, indent=2))
    return base, jobfile, job


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("workflow", choices=["autosiril"])
    ap.add_argument("name")
    ap.add_argument("--palette", choices=sorted(picture.PALETTES), default="HOO")
    ap.add_argument("--plan", action="store_true", help="say the job, write and run nothing")
    args = ap.parse_args(argv)
    base, jobfile, job = build(args.name, args.palette, write=not args.plan)
    print(json.dumps(job, indent=2))
    if args.plan:
        return 0
    checkout = Path(os.environ.get("TY_AUTOSIRIL", Path.home() / "telescopeyoke-laptop/bench/autoSiril"))
    # autoSiril looks for Siril's output as .fit, Siril's default; this desktop's Siril is set to .fits, which
    # picture.py relies on. Its Siril gets its own settings folder, so neither changes the other's.
    # The desktop's own settings (StarNet's path among them) copied in, with only the extension changed.
    own = Path.home() / ".config/siril"
    mine = base / "siril-config" / "siril"
    mine.mkdir(parents=True, exist_ok=True)
    for ini in own.glob("*.ini"):
        (mine / ini.name).write_text(ini.read_text().replace("extension=.fits", "extension=.fit"))
    env = {**os.environ, "XDG_CONFIG_HOME": str(base / "siril-config")}
    done = subprocess.run([str(checkout / ".venv/bin/python"), str(checkout / "run_job.py"), str(jobfile),
                           "--base-path", str(base), "--log"], cwd=checkout, env=env)
    return done.returncode


if __name__ == "__main__":
    sys.exit(main())
