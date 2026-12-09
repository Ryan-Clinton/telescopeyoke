#!/usr/bin/env python3
"""A finished picture of one object, made by the established tools: Siril
calibrates, registers and stacks each filter from the raw frames (every
exposure length together, its own normalisation and noise weighting) and
lines the filters up; GraXpert takes off the background and the noise;
StarNet (through Siril) takes the stars off; Siril stretches and combines.

    ./picture.py IC405 --palette HOO         Ha red, OIII green and blue
    ./picture.py NGC2174 --palette SHO       SII, Ha, OIII
    ./picture.py IC405 --palette Ha          the Ha alone
    ./picture.py IC405 --palette HOO --plan  the frames and masters, nothing run

Runs where the tools are (the owner's desktop): TY_SIRIL, TY_GRAXPERT and
TY_STARNET name them when they are not on the PATH. Nothing here does
arithmetic on an image: it chooses the frames, hands Siril the masters
stacking.MatchedCalibration already chooses, writes the tools' scripts, runs
them, and keeps a record of every command and version beside the picture
(web/NAME-PALETTE.json, "finished" only when every step ran), which
notify.py reads before sending it. Replaces colour.py
(docs/development/retire-picture-code.md, 9 December 2026)."""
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
import records
import stacking

PALETTES = {"HOO": ("Ha", "OIII", "OIII"), "SHO": ("SII", "Ha", "OIII"), "HSS": ("Ha", "SII", "SII"),
            "Ha": ("Ha", "Ha", "Ha"), "RGB": ("R", "G", "B"), "LRGB": ("R", "G", "B")}
LUMINANCE = {"LRGB": "L"}   # a palette's luminance filter, combined over the colour by Siril (rgbcomp -lum)
DENOISE = 0.8          # GraXpert's denoising strength (0.5 left the 9 December IC 405 grainy)
# The stretch: Siril's generalised hyperbolic stretch (autoghs, symmetry point half a sigma under each filter's
# median, strength 6) three times, then the black point (linstretch). Chosen on IC 405 on 9 December 2026
# beside autostretch (grey sky at 0.25, dim nebula at 0.10) and a stretch linked across the filters
# (the Ha swamped the OIII): cache/exp-20261209/ghs/.
GHS = "autoghs -0.5 6"   # -1 sigma failed on NGC 2174 (GraXpert leaves the sky near 0, the point fell below 0); 0 clipped the sky black
GHS_PASSES = 3
BLACK = 0.45
CROP = 0.02            # off each side after the filters are lined up: the stacks' ragged edges
BIN = 2                # the 183M at 675 mm samples 0.7"/px: binned 2x2 after stacking, as the stacks always were


def program(name, env, default):
    found = os.environ.get(env) or shutil.which(default)
    if not found:
        raise SystemExit(f"{name} not found: set {env} or put {default} on the PATH")
    return found


def frames_of(name, band):
    """{(exposure, gain): [light paths]} of one filter, every session of the object."""
    groups = {}
    for session in sorted((config.DATA / "frames" / stacking.folder_name(name)).glob("2*")):
        for light in sorted(session.glob("light-*.fits")):
            head = fits.getheader(light, 1)
            if str(head.get("FILTER", "")).strip() != band:
                break                                # a session is one filter
            # Every setting a dark is matched on, not only the exposure and gain.
            key = tuple(str(head.get(card, "")) for card in stacking.DARK_CARDS)
            groups.setdefault(key, []).append(light)
    return groups


def plan(name, bands, say=print):
    """Each filter's groups of frames with their masters; a group without
    matched masters is left out and said."""
    out = {}
    for band in bands:
        out[band] = []
        for _, lights in sorted(frames_of(name, band).items()):
            head = fits.getheader(lights[0], 1)
            exposure, gain = float(head["EXPTIME"]), int(float(head["GAIN"]))
            calibration = stacking.MatchedCalibration(exposure, gain, head)
            if len(lights) < 2:   # Siril makes no sequence of one frame (NGC 2174's lone 300 s Ha, 9 December 2026)
                calibration.missing = list(calibration.missing) + ["a second frame: Siril stacks no group of one"]
            row = {"exposure_s": exposure, "gain": gain, "frames": len(lights),
                   "settings": {card: head.get(card) for card in stacking.DARK_CARDS},
                   "minutes": round(exposure * len(lights) / 60, 1), "masters": calibration.masters,
                   "missing": calibration.missing, "lights": [str(p) for p in lights], "calibration": calibration}
            out[band].append(row)
            say(f"{band} {exposure:g} s: {len(lights)} frames, {row['minutes']} min; "
                + ("masters " + ", ".join(f"{k} {v}" for k, v in calibration.masters.items()) if not calibration.missing
                   else "LEFT OUT, missing " + "; ".join(calibration.missing)))
        if not any(not r["missing"] for r in out[band]):
            raise SystemExit(f"no calibrated {band} frames of {name}")
    return out


def siril(script, folder, say):
    """Run a Siril script; its log kept beside it."""
    path = folder / f"step-{int(time.time() * 1000)}.ssf"
    path.write_text(script)
    done = subprocess.run([program("Siril", "TY_SIRIL", "siril-cli"), "-d", str(folder), "-s", str(path)],
                          capture_output=True, text=True)
    path.with_suffix(".log").write_text(done.stdout + done.stderr)
    if done.returncode:
        tail = "\n".join((done.stdout + done.stderr).splitlines()[-15:])
        raise SystemExit(f"Siril failed on {path.name}:\n{tail}")
    for line in done.stdout.splitlines():
        if any(w in line for w in ("Stacking result", "Background noise", "registered", "Rejection")):
            say("  siril: " + line.split(":", 1)[-1].strip())
    return done.stdout


def stack_band(band, groups, work, say):
    """One filter's stack by Siril from every calibrated group: each group
    converted and calibrated with its own dark and flat, the groups merged,
    registered, stacked with rejection, normalised and weighted by noise."""
    if (work / f"{band}_stack.fits").exists():
        say(f"{band}: stacked already ({work / f'{band}_stack.fits'})")
        return work / f"{band}_stack.fits"
    folder = work / band
    folder.mkdir(parents=True, exist_ok=True)
    parts = []
    for i, group in enumerate(g for g in groups if not g["missing"]):
        sub = folder / f"g{i}"
        sub.mkdir(exist_ok=True)
        for n, light in enumerate(group["lights"], 1):
            link = sub / f"light_{n:05d}.fits"
            link.unlink(missing_ok=True)
            link.symlink_to(Path(light).resolve())
        cal = group["calibration"]
        fits.writeto(folder / f"dark{i}.fits", cal.dark.astype(np.float32), overwrite=True)
        fits.writeto(folder / f"flat{i}.fits", cal.flat.astype(np.float32), overwrite=True)
        parts.append(f"g{i}_")
        siril(f"requires 1.2.0\ncd {sub}\nconvert g{i}_ -out={folder}\ncd {folder}\n"
              f"calibrate g{i}_ -dark=dark{i}.fits -flat=flat{i}.fits -cc=dark 3 3\n", folder, say)
    merged = "pp_" + parts[0]
    if len(parts) > 1:
        siril(f"requires 1.2.0\ncd {folder}\nmerge {' '.join('pp_' + p for p in parts)} all_\n", folder, say)
        merged = "all_"
    # -2pass: Siril picks the best frame (most stars, roundest) as the reference, not the first,
    # which may be a cloudy one (9 December 2026: one star in the first 120 s Ha, alignment aborted).
    siril(f"requires 1.2.0\ncd {folder}\nregister {merged} -2pass\n", folder, say)
    # Frames framed far from where most sit are set aside, from the shifts Siril found: stacked with the rest
    # they leave a hard-edged patch at another level (NGC 2174's 20 November Ha, 680 px off, 9 December 2026),
    # and cropping to the area all frames share (-framing=min) halved the field.
    keep, drop, centre = framing(folder / f"{merged}.seq")
    if drop:
        say(f"{band}: {len(drop)} frames set aside, framed more than {FRAMING_OFF:.0%} of the width from the rest")
    script = ["requires 1.2.0", f"cd {folder}", f"setref {merged} {centre}"]
    script += [f"unselect {merged} {n} {n}" for n in drop]
    script += [f"seqapplyreg {merged} -filter-incl",
               f"stack r_{merged} rej 3 3 -norm=addscale -output_norm -weight=noise -out={work}/{band}_stack",
               f"load {work}/{band}_stack", f"binxy {BIN}", f"save {work}/{band}_stack"]
    siril("\n".join(script) + "\n", folder, say)
    (work / f"{band}_setaside.json").write_text(json.dumps({"frames": drop}))
    return work / f"{band}_stack.fits"


FRAMING_OFF = 0.10     # of the frame's width: a frame shifted further than this from most frames is set aside


def framing(seq):
    """From Siril's sequence file after registration: the frames to keep and to set aside, and the kept frame
    nearest the middle of the kept ones' framing (Siril's numbering, from 1). Each R row ends with the frame's
    homography (H h00 h01 h02 h10 h11 h12 ...); a row of zeros was not registered. How far a frame is framed
    from the rest is where its centre lands, not h02 and h12 alone: a frame from across the meridian flip is
    turned 180 degrees, and its h02, h12 are about 6300 px however well it is framed (NGC 2174's SII and OIII,
    9 December 2026: 45 frames wrongly set aside)."""
    shifts = {}
    rows = seq.read_text().splitlines()
    images = [r for r in rows if r.startswith("I ")]
    regs = [r for r in rows if r.startswith("R")]
    head = fits.getheader(next(seq.parent.glob(seq.stem + "*.fits")))
    width, cx, cy = head["NAXIS1"], head["NAXIS1"] / 2, head["NAXIS2"] / 2
    for n, (image, reg) in enumerate(zip(images, regs), 1):
        h = [float(v) for v in reg.split(" H ")[1].split()] if " H " in reg else []
        if image.split()[2] == "1" and len(h) >= 9 and any(h):
            w = h[6] * cx + h[7] * cy + h[8] or 1.0
            shifts[n] = ((h[0] * cx + h[1] * cy + h[2]) / w, (h[3] * cx + h[4] * cy + h[5]) / w)
    xs = np.median([v[0] for v in shifts.values()])
    ys = np.median([v[1] for v in shifts.values()])
    off = {n: np.hypot(x - xs, y - ys) for n, (x, y) in shifts.items()}
    keep = [n for n, d in off.items() if d <= FRAMING_OFF * width]
    drop = [n for n, d in off.items() if d > FRAMING_OFF * width]
    centre = min(keep, key=off.get)
    return keep, drop, centre


def graxpert(source, out, command, extra, say):
    program_path = program("GraXpert", "TY_GRAXPERT", "GraXpert")
    done = subprocess.run([program_path, str(source), "-cli", "-cmd", command, "-output", str(out), *extra],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode or not Path(str(out) + ".fits").exists():
        raise SystemExit(f"GraXpert {command} failed on {source.name}: {(done.stdout + done.stderr)[-800:]}")
    say(f"  graxpert {command}: {source.name}")
    return Path(str(out) + ".fits")


def finish(name, palette, stacks, work, say):
    """The filters lined up and cropped to what they share (Siril), each
    with its background and noise taken off (GraXpert), its stars taken off
    (StarNet), stretched (Siril), and combined; the stars put back."""
    lum = LUMINANCE.get(palette)
    bands = list(dict.fromkeys(PALETTES[palette] + ((lum,) if lum else ())))
    base = lum or ("Ha" if "Ha" in bands else bands[0])
    align = work / "align"
    align.mkdir(exist_ok=True)
    for i, band in enumerate(bands, 1):
        shutil.copy(stacks[band], align / f"f_{i:05d}.fits")
    if len(bands) > 1:
        siril(f"requires 1.2.0\ncd {align}\nregister f_ -2pass\nseqapplyreg f_ -framing=min\n", align, say)
        lined = {band: align / f"r_f_{i:05d}.fits" for i, band in enumerate(bands, 1)}
    else:
        lined = {bands[0]: align / "f_00001.fits"}
    # The stacks' ragged edges cropped off, the same box for every filter (Siril crop).
    rows, cols = fits.getdata(next(iter(lined.values()))).shape[-2:]
    box = f"{int(cols * CROP)} {int(rows * CROP)} {int(cols * (1 - 2 * CROP))} {int(rows * (1 - 2 * CROP))}"
    siril("requires 1.2.0\n" + "".join(f"load {p}\ncrop {box}\nsave {work}/{b}_crop\n" for b, p in lined.items()),
          work, say)
    lined = {b: work / f"{b}_crop.fits" for b in lined}
    starnet = program("StarNet", "TY_STARNET", "starnet2")
    ready = {}
    for band, path in lined.items():
        bg = graxpert(path, work / f"{band}_bg", "background-extraction", ["-correction", "Subtraction"], say)
        dn = graxpert(bg, work / f"{band}_dn", "denoising", ["-strength", f"{DENOISE:g}"], say)
        ready[band] = dn
    # Siril's usual order: each filter stretched whole (autostretch), its stars taken off the stretched
    # image by StarNet, the starless filters combined, and the stars put back once, from the Ha alone
    # (white): a star layer stretched on its own is all star and blew the first picture out (9 December 2026).
    # Each filter stretched on its own (each to its own background, so the faint OIII is not swamped by the
    # Ha), the black point set, its stars taken off by StarNet.
    lines = ["requires 1.2.0", f"cd {work}", f"set core.starnet_exe={starnet}"]
    for band, path in ready.items():
        lines += [f"load {path}", *[GHS] * GHS_PASSES, f"linstretch -BP={BLACK:g}", f"save {band}_str", "starnet"]
    r, g, b = PALETTES[palette]
    if palette == "Ha":
        lines += ["load starless_Ha_str", "save neb"]
    else:
        lines += [f"rgbcomp starless_{r}_str starless_{g}_str starless_{b}_str -out=neb", "load neb", "satu 0.6",
                  "save neb"]
        if lum:
            lines += [f"rgbcomp -lum=starless_{lum}_str neb -out=neb"]
    # Narrowband stars white from the base filter; broadband stars in their own colours.
    stars = (f"starmask_{r}_str starmask_{g}_str starmask_{b}_str" if palette in ("RGB", "LRGB")
             else f"starmask_{base}_str starmask_{base}_str starmask_{base}_str")
    lines += [f"rgbcomp {stars} -out=stars",
              'pm "~((~$neb$) * (~$stars$))"', f"savejpg {work}/picture 95", f"save {work}/picture"]
    siril("\n".join(lines) + "\n", work, say)
    return work / "picture.jpg"


def versions():
    out = {}
    for label, env, default, flag in (("siril", "TY_SIRIL", "siril-cli", "--version"),
                                      ("graxpert", "TY_GRAXPERT", "GraXpert", "-v")):
        try:
            done = subprocess.run([program(label, env, default), flag], capture_output=True, text=True, timeout=60)
            out[label] = (done.stdout + done.stderr).strip().splitlines()[-1][:120]
        except (SystemExit, OSError, subprocess.SubprocessError, IndexError):
            out[label] = None
    out["starnet"] = os.environ.get("TY_STARNET") or shutil.which("starnet2")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", help="the object, as its folder under frames/")
    ap.add_argument("--palette", choices=sorted(PALETTES), default="HOO")
    ap.add_argument("--plan", action="store_true", help="say the frames and masters, run nothing")
    ap.add_argument("--resume", metavar="WORK", help="a work folder of an earlier run: its stacks kept, the rest made again")
    args = ap.parse_args(argv)
    bands = list(dict.fromkeys(PALETTES[args.palette] + ((LUMINANCE[args.palette],) if args.palette in LUMINANCE else ())))
    chosen = plan(args.name, bands)
    if args.plan:
        return
    work = Path(args.resume) if args.resume else (
        config.DATA / "pictures" / f"{stacking.folder_name(args.name)}-{args.palette}-{time.strftime('%Y%m%d-%H%M%S')}")
    work.mkdir(parents=True, exist_ok=bool(args.resume))
    manifest = {band: [{"lights": g["lights"], "masters": g["masters"]} for g in chosen[band] if not g["missing"]]
                for band in bands}
    kept = work / "inputs.json"
    if args.resume:
        if not kept.exists() or json.loads(kept.read_text()) != manifest:
            raise SystemExit(f"{work}: its stacks were made from other frames or masters than these; "
                             "make the picture afresh (no --resume)")
        shutil.rmtree(work / "align", ignore_errors=True)
    else:
        kept.write_text(json.dumps(manifest, indent=1))
    stacks = {band: stack_band(band, chosen[band], work, print) for band in bands}
    picture = finish(args.name, args.palette, stacks, work, print)
    out = config.DATA / "web" / f"{stacking.folder_name(args.name)}-{args.palette}.jpg"
    out.parent.mkdir(exist_ok=True)
    shutil.copy(picture, out)
    stacked = {}
    for band, path in stacks.items():
        head = fits.getheader(path)
        stacked[band] = {"frames_stacked": head.get("STACKCNT"),
                         "minutes_stacked": round(float(head.get("LIVETIME", 0)) / 60, 1) or None,
                         "frames_offered": sum(g["frames"] for g in chosen[band] if not g["missing"])}
        print(f"{band}: {stacked[band]['frames_stacked']} of {stacked[band]['frames_offered']} frames stacked, "
              f"{stacked[band]['minutes_stacked']} min")
    record = {"name": args.name, "palette": args.palette, "picture": str(out), "work": str(work),
              "filters": {band: [{k: v for k, v in g.items() if k not in ("lights", "calibration")}
                                 for g in chosen[band]] for band in bands},
              "stacked": stacked,
              "recipe": {"stretch": f"{GHS} x{GHS_PASSES}, black point {BLACK}", "denoise": DENOISE, "crop": CROP},
              "tools": versions(), "made_by": "picture.py", "finished": True}
    records.write(out.with_suffix(".json"), record, stamp=True)
    print(f"saved {out}")


if __name__ == "__main__":
    sys.exit(main())
