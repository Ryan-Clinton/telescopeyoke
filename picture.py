#!/usr/bin/env python3
"""A finished picture of one object, made by the established tools: Siril
calibrates, registers and stacks each filter from the raw frames (every
exposure length together, its own normalisation and noise weighting) and
lines the filters up; GraXpert takes off the background and the noise;
StarNet (through Siril) takes the stars off the linear data; the VeraLux suite
(autoSiril's copies, and Alchemy's own script without its window) balances the
filters (Alchemy), stretches (HyperMetric Stretch) and puts the stars back
(StarComposer). TY_AUTOSIRIL and TY_VERALUX name where they are.

    ./picture.py IC405 --palette HOO         Ha red, OIII green and blue
    ./picture.py NGC2174 --palette SHO       SII, Ha, OIII
    ./picture.py IC405 --palette Ha          the Ha alone
    ./picture.py IC405 --palette HOO --plan  the frames and masters, nothing run

Runs where the tools are (the owner's desktop): TY_SIRIL, TY_GRAXPERT and
TY_STARNET name them when they are not on the PATH; TY_PICTURE_WORK puts the
work folders on a fast disk when the data lives on a slow one (the desktop's D:). The image processing
is the tools' own (Siril, GraXpert, StarNet, VeraLux); what this file computes itself is orchestration
and integration: the exposure-coverage map and the crop to it, the legacy masters' preparation,
putting filters in palette order and the star masks into VeraLux's shape. It keeps a record of every
command and version beside the picture (web/NAME-PALETTE.json): "finished" says every step ran, not
that the picture is good; "gaps" lists what the workflow knowingly lacks for that palette, and
"accepted" stays null until the picture passes its acceptance check
(docs/picture-workflow.md). notify.py reads it before sending it. Replaces colour.py
(docs/development/retire-picture-code.md, 9 December 2026)."""
import argparse
import hashlib
import json
import os
import shlex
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
            "Ha": ("Ha", "Ha", "Ha"), "RGB": ("R", "G", "B"),
            "OSC": ("OSC", "OSC", "OSC")}   # a colour camera: one band, debayered by Siril
# A palette's luminance filter. LRGB is not offered (11 December 2026): its luminance was stacked but never
# composed into the picture, which was still called LRGB. It comes back with Siril's own rgbcomp -lum,
# tested on M33 once M33's missing master is made (docs/picture-workflow.md).
LUMINANCE = {}
DENOISE = 0.8          # GraXpert's denoising strength (0.5 left the 9 December IC 405 grainy)
# A colour camera's frames: Siril equalises the colour sites' flat response and debayers while calibrating,
# as its own OSC preprocessing script does.
CFA = " -cfa -equalize_cfa -debayer"
OVERLAP_MAX = 150   # frames; see stack_band
# Siril's working frames kept at 16 bits (set16bits): half the disk of 32, and the raw frames are 12-bit.
COVERAGE = 0.75       # a filter is cropped to where at least this share of its exposure reaches
FEATHER = 150          # px: Siril blends each frame's edge over this distance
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
            filt = str(head.get("FILTER") or "").strip()
            if (band == "OSC") != (not filt and bool(head.get("BAYERPAT"))) or (band != "OSC" and filt != band):
                break                                # a session is one filter
            # Every setting a dark is matched on, not only the exposure and gain.
            key = tuple(str(head.get(card, "")) for card in stacking.DARK_CARDS)
            groups.setdefault(key, []).append(light)
    return groups


class Legacy:
    """The colour camera's old masters (calibration/dark-16s-g1500.fits and the like, from before the
    library matched every setting): good enough for a picture, never for the science, which keeps refusing
    these frames. The picture's record names them."""
    def __init__(self, dark, flat, names):
        self.dark, self.flat, self.missing = dark, flat, []
        self.masters = {"legacy": ", ".join(names)}


def legacy_masters(head, exposure, gain):
    if head.get("INSTRUME") or not head.get("BAYERPAT"):
        return None
    folder = stacking.library(config.LEGACY_CAMERA)
    dark = folder / f"dark-{exposure:g}s-g{gain}.fits"
    if not dark.exists():
        return None
    data = fits.getdata(dark).astype(np.float32)
    flat, names = None, [dark.name]
    path = folder / "flat-default.fits"
    if path.exists() and fits.getdata(path).shape == data.shape:
        f = fits.getdata(path).astype(np.float32)
        flat, names = np.clip(f / np.median(f), 0.2, None), names + [path.name]
    return Legacy(data, flat, names)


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
            if calibration.missing:
                calibration = legacy_masters(head, exposure, gain) or calibration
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


def coverage(folder, seq):
    """Seconds of exposure reaching each pixel of a filter's stack, binned as the stack is, from the frames
    Siril registered (r_SEQ.seq: each frame's size and its offset on the -maximize canvas, the H line's
    h02 and h12) and their EXPTIME. Rows counted from the canvas's far side, as Siril places them: checked on
    IC 405's Ha and OIII, where its nonzero area matches the stack's in 99.95% of pixels (10 December 2026)."""
    lines = (folder / f"r_{seq}.seq").read_text().splitlines()
    frames = []
    # Registration is kept per layer (R0, R1, ...); colour frames registered by Siril 1.4.5 carry only R1, the
    # green it aligned on (11 December 2026, M81-M82): use the first layer the file has.
    layer = next(ln[:2] for ln in lines if ln[:1] == "R" and ln[1:2].isdigit())
    for i, r in zip((ln for ln in lines if ln.startswith("I ")), (ln for ln in lines if ln.startswith(layer))):
        _, n, sel, size = i.split()[:4]
        h = [float(v) for v in r.split(" H ")[1].split()]
        frames.append((int(n), int(sel), *map(int, size.split(",")), h[2], h[5]))
    gone = [n for n, sel, *_ in frames if sel and not (folder / f"r_{seq}{n:05d}.fits").exists()]
    if gone:
        # A coverage map from some of the frames would crop to the wrong box without saying so.
        raise SystemExit(f"{folder}: {len(gone)} registered frames of r_{seq} are gone (deleted to free space?); "
                         "make the picture afresh (no --resume)")
    x0, y0 = min(f[4] for f in frames), min(f[5] for f in frames)
    width = int(round(max(f[4] + f[2] for f in frames) - x0))
    height = int(round(max(f[5] + f[3] for f in frames) - y0))
    cover = np.zeros((height, width), np.float32)
    for n, sel, w, h, dx, dy in frames:
        if not sel:
            continue
        path = folder / f"r_{seq}{n:05d}.fits"
        data = np.atleast_3d(fits.getdata(path).T).T[0]
        x, y = int(round(dx - x0)), int(round(dy - y0))
        y = height - y - h
        cover[y:y + h, x:x + w] += (data != 0) * float(fits.getheader(path).get("EXPTIME", 1.0))
    hb, wb = height // BIN, width // BIN
    return cover[:hb * BIN, :wb * BIN].reshape(hb, BIN, wb, BIN).mean(axis=(1, 3))


def inner_box(good):
    """A box (left, top, right, bottom) with no bad pixel anywhere in it: trimmed one row or column at a
    time from whichever edge has the most bad pixels; when the edges are clean but a bad pixel is inside,
    from the edge nearest it. Not guaranteed the largest such box."""
    top, bottom, left, right = 0, good.shape[0], 0, good.shape[1]
    while True:
        box = good[top:bottom, left:right]
        if box.all():
            return left, top, right, bottom
        edges = {"top": (~box[0]).sum(), "bottom": (~box[-1]).sum(), "left": (~box[:, 0]).sum(),
                 "right": (~box[:, -1]).sum()}
        worst = max(edges, key=edges.get)
        if edges[worst] == 0:
            y, x = np.argwhere(~box)[0]
            h, w = box.shape
            worst = min({"top": y, "bottom": h - 1 - y, "left": x, "right": w - 1 - x}.items(), key=lambda kv: kv[1])[0]
        if worst == "top": top += 1
        elif worst == "bottom": bottom -= 1
        elif worst == "left": left += 1
        else: right -= 1


def siril_box(box, height):
    """A box (left, top, right, bottom) in numpy rows as Siril's crop takes it (x y width height): Siril
    counts rows from the other end. Checked on a coverage map cropped both ways (10 December 2026); until then
    the crop cut its rows from the wrong edge and left the blended edges in."""
    left, top, right, bottom = box
    return f"{left} {height - bottom} {right - left} {bottom - top}"


def stack_band(band, groups, work, say):
    """One filter's stack by Siril from every calibrated group: each group
    converted and calibrated with its own dark and flat, the groups merged,
    registered, stacked with rejection, normalised and weighted by noise."""
    if (work / f"{band}_stack.fits").exists():
        say(f"{band}: stacked already ({work / f'{band}_stack.fits'})")
        if not (work / f"{band}_cover.fits").exists():
            seqs = sorted((work / band).rglob("r_*.seq"))
            if not seqs:
                raise SystemExit(f"{work}: no {band}_cover.fits and no registered frames to make it from "
                                 "(deleted to free space); make the picture afresh (no --resume)")
            fits.writeto(work / f"{band}_cover.fits", coverage(seqs[0].parent, seqs[0].name[2:-4]), overwrite=True)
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
        flat = ""
        if cal.flat is not None:
            fits.writeto(folder / f"flat{i}.fits", cal.flat.astype(np.float32), overwrite=True)
            flat = f" -flat=flat{i}.fits"
        if len(group["lights"]) == 1:
            # Siril makes no sequence of one frame: the lone frame calibrated by calibrate_single and gathered
            # with the rest below (NGC 2174's and NGC 281's lone 300 s Ha, left out before 10 December 2026).
            siril(f"requires 1.2.0\nset16bits\ncd {folder}\ncalibrate_single {sub}/light_00001.fits -dark=dark{i}.fits"
                  f"{flat} -cc=dark 3 3{CFA if band == 'OSC' else ''} -prefix=pp_g{i}_\n", folder, say)
            parts.append(None)
            continue
        parts.append(f"g{i}_")
        siril(f"requires 1.2.0\nset16bits\ncd {sub}\nconvert g{i}_ -out={folder}\ncd {folder}\n"
              f"calibrate g{i}_ -dark=dark{i}.fits{flat} -cc=dark 3 3{CFA if band == 'OSC' else ''}\n", folder, say)
    if len(parts) == 1 and parts[0]:
        merged = "pp_" + parts[0]
    else:
        # Every calibrated frame, lone ones too, gathered into one sequence by Siril's link.
        every = folder / "all"
        every.mkdir(exist_ok=True)
        calibrated = sorted(f for f in folder.glob("pp_g*.fits"))
        for k, f in enumerate(calibrated, 1):
            (every / f"cal_{k:05d}.fits").unlink(missing_ok=True)
            (every / f"cal_{k:05d}.fits").symlink_to(f.resolve())
        siril(f"requires 1.2.0\ncd {every}\nlink all_\n", every, say)
        folder, merged = every, "all_"
    # -2pass: Siril picks the best frame (most stars, roundest) as the reference, not the first,
    # which may be a cloudy one (9 December 2026: one star in the first 120 s Ha, alignment aborted).
    siril(f"requires 1.2.0\ncd {folder}\nregister {merged} -2pass\n", folder, say)
    # Every frame Siril registered is stacked. Frames from different nights cover different parts of the
    # field; Siril's own mosaic options stack them all (-framing=max, -maximize), match their levels on the
    # overlaps (-overlap_norm) and blend their edges (-feather), so no session's edge shows as a step.
    # (9 December 2026: setting aside frames framed "too far" from the rest threw away 32 of NGC 2174's
    # 60 minutes of Ha; cropping to what every frame covers halved the field.)
    # -overlap_norm compares every frame with every other: 329 colour frames of M81 read 1.5 TB in 7 hours
    # without finishing (11 December 2026). Above OVERLAP_MAX frames the global -norm=addscale and the
    # feathered edges are left to even the sessions out.
    frames = len(list(folder.glob(f"{merged}[0-9]*.fit*")))
    overlap = "-overlap_norm " if frames <= OVERLAP_MAX else ""
    if not overlap:
        say(f"  {band}: {frames} frames, more than {OVERLAP_MAX}: stacking without overlap normalisation")
    # setmem 0.5: Siril 1.4.5 took 27 of the desktop's 35 GB stacking 329 colour frames and stalled the
    # machine (11 December 2026); half leaves room for everything else.
    script = ["requires 1.2.0", "setmem 0.5", "set16bits", f"cd {folder}", f"seqapplyreg {merged} -framing=max", "set32bits",
              f"stack r_{merged} rej 3 3 -norm=addscale -output_norm -weight=noise -maximize {overlap}"
              f"-feather={FEATHER} -out={work}/{band}_stack",
              f"load {work}/{band}_stack", f"binxy {BIN}", f"save {work}/{band}_stack"]
    siril("\n".join(script) + "\n", folder, say)
    fits.writeto(work / f"{band}_cover.fits", coverage(folder, merged), overwrite=True)
    # The per-frame files (calibrated, registered) are spent once the stack and its coverage are made: a
    # resume needs only those two. 360 debayered colour frames needed 80 GB (M81-M82, 10 December 2026).
    for spent in (work / band).rglob("*_[0-9][0-9][0-9][0-9][0-9].fits"):
        spent.unlink()
    return work / f"{band}_stack.fits"


def graxpert(source, out, command, extra, say):
    program_path = program("GraXpert", "TY_GRAXPERT", "GraXpert")
    done = subprocess.run([program_path, str(source), "-cli", "-cmd", command, "-output", str(out), *extra],
                          capture_output=True, text=True, stdin=subprocess.DEVNULL)
    if done.returncode or not Path(str(out) + ".fits").exists():
        raise SystemExit(f"GraXpert {command} failed on {source.name}: {(done.stdout + done.stderr)[-800:]}")
    say(f"  graxpert {command}: {source.name}")
    return Path(str(out) + ".fits")


CENTRE = None   # "RA,DEC" in degrees from --centre, else the catalogue's


def colour_calibrate(name, path, work, say):
    """Siril's photometric colour calibration on a linear colour image with its background off: plate
    solved on the local Gaia catalogue at the target's catalogue position (our lights carry no RA/Dec),
    then PCC against Gaia's colours. SPCC is the aim, but Siril 1.4.5's spcc crashes (signal 11) while
    measuring the stars, on the local catalogue and the online one alike, where pcc on the same image
    works (M81-M82, 11 December 2026: 335 stars)."""
    if CENTRE:
        ra, dec = (float(v) for v in CENTRE.split(","))
    else:
        from planning.targets import find_target
        found = find_target(name)
        ra, dec = found["ra"], found["dec"]
    try:
        focal = config.light_path()[1]
    except Exception:   # no config.toml where it runs: the owner's 150P with its corrector
        focal = 675
    out = work / f"{Path(path).stem}_pcc"
    log = siril(f"requires 1.3.0\nload {path}\n"
                f"platesolve {ra:.5f},{dec:.5f} -focal={focal} -pixelsize={2.4 * BIN:g} "
                f"-catalog=localgaia\npcc -catalog=localgaia\nsave {out}\n", work, say)
    if "color calibration" not in log.lower() or not Path(str(out) + ".fits").exists():
        raise SystemExit(f"{name}: Siril's colour calibration did not run; no picture without it")
    say("  colour: calibrated by Siril PCC against Gaia DR3")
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
    # Each filter cropped first to where most of its exposure reaches (COVERAGE of its most), as Siril's
    # guide says to crop stacking borders before background extraction and colour work: a border few frames
    # reach is noisier and a different level, and it threw off the statistics (IC 405's cyan bottom edge,
    # 9 December 2026). Then Siril lines the filters up and keeps what they share (-framing=min).
    for i, band in enumerate(bands, 1):
        cover = fits.getdata(Path(stacks[band]).with_name(f"{band}_cover.fits"))
        box = inner_box(cover >= COVERAGE * cover.max())
        say(f"  {band}: cropped to {box[2] - box[0]} x {box[3] - box[1]} (at least {COVERAGE:.0%} of its exposure)")
        siril(f"requires 1.2.0\nload {stacks[band]}\ncrop {siril_box(box, cover.shape[0])}\n"
              f"save {align}/f_{i:05d}\n", work, say)
    if len(bands) > 1:
        siril(f"requires 1.2.0\ncd {align}\nregister f_ -2pass\nseqapplyreg f_ -framing=min\n", align, say)
        lined = {band: align / f"r_f_{i:05d}.fits" for i, band in enumerate(bands, 1)}
    else:
        lined = {bands[0]: align / "f_00001.fits"}
    # What -framing=min leaves can still have an empty wedge where the filters' fields are turned a little
    # against each other: trimmed until no edge has an empty pixel.
    data = [fits.getdata(p) for p in lined.values()]
    full = np.all([np.atleast_3d(d.T).T[0] > 0 for d in data], axis=0)
    left, top, right, bottom = inner_box(full)
    box = siril_box((left, top, right, bottom), full.shape[0])
    say(f"  cropped to {right - left} x {bottom - top} (no empty pixel on its edges)")
    siril("requires 1.2.0\n" + "".join(f"load {p}\ncrop {box}\nsave {work}/{b}_crop\n" for b, p in lined.items()),
          work, say)
    lined = {b: work / f"{b}_crop.fits" for b in lined}
    starnet = program("StarNet", "TY_STARNET", "starnet2")
    ready = {}
    for band, path in lined.items():
        bg = graxpert(path, work / f"{band}_bg", "background-extraction", ["-correction", "Subtraction"], say)
        if band == "OSC":
            bg = colour_calibrate(name, bg, work, say)
        dn = graxpert(bg, work / f"{band}_dn", "denoising", ["-strength", f"{DENOISE:g}"], say)
        ready[band] = dn
    # From here the established VeraLux suite does the picture, run without its windows; we only feed it:
    # StarNet takes each filter's stars off the linear data (Siril, -stretch for linear input), Alchemy
    # balances the filters linearly (background aligned, signal matched to the Ha), HyperMetric Stretch
    # stretches the colour image as one, and StarComposer puts the stars back (Log D 9, measured on NGC 281,
    # docs/development/image-pipeline-benchmark.md). picture.py's own stretch and colour recipe is gone
    # (10 December 2026).
    starnet = program("StarNet", "TY_STARNET", "starnet2")
    lines = ["requires 1.2.0", f"cd {work}", f"set core.starnet_exe={starnet}"]
    for band, path in ready.items():
        lines += [f"load {Path(path).stem}", "starnet -stretch", f"save {band}_lin"]
    siril("\n".join(lines) + "\n", work, say)
    starless = {b: fits.getdata(work / f"starless_{Path(p).stem}.fits").astype(np.float32) for b, p in ready.items()}
    masks = {b: fits.getdata(work / f"starmask_{Path(p).stem}.fits").astype(np.float32) for b, p in ready.items()}
    picture = veralux(palette, starless, masks, base, lum, work, say)
    fits.writeto(work / "picture.fits", picture, overwrite=True)
    siril(f"requires 1.2.0\ncd {work}\nload picture\nsavejpg {work}/picture 95\n", work, say)
    return work / "picture.jpg"


def veralux(palette, starless, masks, base, lum, work, say):
    """The VeraLux suite's own code on linear starless filters and their star masks."""
    import ast
    sys.path.insert(0, os.environ.get("TY_AUTOSIRIL", str(Path.home() / "telescopeyoke-laptop/bench/autoSiril")))
    from siril_job_runner.config import Config
    from siril_job_runner.veralux_starcomposer import compose_stars
    from siril_job_runner.veralux_stretch import apply_stretch
    # Alchemy's processing class, taken from its script without the window (Qt) around it.
    source = Path(os.environ.get("TY_VERALUX", str(Path.home() / "telescopeyoke-laptop/bench/VeraLux"))) / "VeraLux_Alchemy.py"
    tree = ast.parse(source.read_text())
    core = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "VeraLuxNBCore")
    space = {"np": np, "QUANTUM_COEFFS": {}}
    exec(compile(ast.Module([core], []), str(source), "exec"), space)
    nb = space["VeraLuxNBCore"]
    r, g, b = PALETTES[palette]
    if palette == "Ha":
        linear = starless["Ha"]          # mono: VeraLux's stretch takes it as one 2-D channel
    elif palette == "OSC":
        linear = starless["OSC"]   # already colour; its sky made neutral by GraXpert
    elif palette in ("HOO", "HSS"):
        # Alchemy's own use: Ha in red, the other line in green and blue, matched to the Ha, its default mix.
        fitted = nb.linear_fit_channels(np.stack([starless[r], starless[g], starless[b]]), True, True, 1.0)
        linear = nb.mix_channels(fitted, 0.0, 1.0, 1.0)
    else:
        # SHO and colour filters: Alchemy's linear fit with the Ha (or green) as its reference, then put
        # back in palette order.
        ref = "Ha" if "Ha" in (r, g, b) else g
        others = [x for x in (r, g, b) if x != ref]
        fitted = nb.linear_fit_channels(np.stack([starless[ref]] + [starless[x] for x in others]), True, True, 1.0)
        order = {ref: fitted[0], others[0]: fitted[1], others[1]: fitted[2]}
        linear = np.stack([order[r], order[g], order[b]])

    class Quiet:   # apply_stretch reloads its result into Siril at the end; nothing here needs that
        def load(self, _):
            return True
    lin = work / "veralux_linear.fit"
    fits.writeto(lin, linear.astype(np.float32), overwrite=True)
    ok, log_d = apply_stretch(Quiet(), lin, Config(), say)
    if not ok:
        raise SystemExit("VeraLux HyperMetric Stretch failed")
    stretched = fits.getdata(lin.with_name(lin.stem + "_stretched.fit")).astype(np.float32)
    if stretched.ndim == 2:
        stretched = np.repeat(stretched[None], 3, 0)
    mask = (masks["OSC"] if palette == "OSC" else np.stack([masks[x] for x in (r, g, b)]) if palette in ("RGB", "LRGB")
            else np.repeat(masks[base][None], 3, 0))
    picture, stats = compose_stars(stretched, np.clip(mask, 0, 1), log_d=9.0)
    say(f"  VeraLux: stretch log_d {log_d:.2f}, stars put back at Log D 9")
    return picture.astype(np.float32)



def versions():
    out = {}
    for label, env, default, flag in (("siril", "TY_SIRIL", "siril-cli", "--version"),
                                      ("graxpert", "TY_GRAXPERT", "GraXpert", "-v")):
        try:
            done = subprocess.run([program(label, env, default), flag], capture_output=True, text=True, timeout=60)
            # The line naming the program and a number: Siril's AppImage prints warnings around it.
            lines = (done.stdout + done.stderr).strip().splitlines()
            out[label] = next((ln for ln in reversed(lines) if label in ln.lower() and any(c.isdigit() for c in ln)
                               and "warning" not in ln.lower()), lines[-1])[:120]
        except (SystemExit, OSError, subprocess.SubprocessError, IndexError):
            out[label] = None
    out["starnet"] = os.environ.get("TY_STARNET") or shutil.which("starnet2")
    # The VeraLux code used: autoSiril's checkout (HyperMetric Stretch, StarComposer) by its commit,
    # Alchemy by its own VERSION line and the script's hash; GraXpert's AI models by their folders.
    autosiril = Path(os.environ.get("TY_AUTOSIRIL", str(Path.home() / "telescopeyoke-laptop/bench/autoSiril")))
    done = subprocess.run(["git", "-C", str(autosiril), "rev-parse", "HEAD"], capture_output=True, text=True)
    out["autosiril"] = done.stdout.strip() or None
    alchemy = Path(os.environ.get("TY_VERALUX", str(Path.home() / "telescopeyoke-laptop/bench/VeraLux"))) / "VeraLux_Alchemy.py"
    if alchemy.exists():
        text = alchemy.read_bytes()
        line = next((ln for ln in text.decode(errors="replace").splitlines() if ln.startswith("VERSION")), "")
        out["veralux_alchemy"] = {"version": line.split("=")[-1].strip().strip('"') or None,
                                  "sha256": hashlib.sha256(text).hexdigest()}
    models = Path.home() / ".local/share/GraXpert"
    out["graxpert_models"] = {d.name: sorted(v.name for v in d.iterdir()) for d in sorted(models.glob("*-ai-models"))}
    return out


# What the workflow knowingly lacks, by palette (docs/picture-workflow.md): a picture with any of these is
# made and kept, but not accepted.
GAPS = {"OSC": [],   # calibrated by Siril's PCC; SPCC once Siril's crash in it is fixed
        "RGB": ["no colour calibration: Siril SPCC not yet run; the channels are matched by VeraLux Alchemy's "
                "linear fit, a narrowband tool"]}


def palette_for(name):
    """The palette an object's frames make: the narrowband filters it has, else its colour filters, else
    a colour camera's frames."""
    have = {b for b in ("Ha", "OIII", "SII", "L", "R", "G", "B", "OSC") if frames_of(name, b)}
    for palette, need in (("SHO", {"SII", "Ha", "OIII"}), ("HOO", {"Ha", "OIII"}), ("RGB", {"R", "G", "B"}), ("OSC", {"OSC"}), ("Ha", {"Ha"})):
        if need <= have:
            return palette
    return None


def tonight(hours=18):
    """Objects with a session folder started within the last HOURS: the night just ended."""
    since = time.time() - hours * 3600
    return sorted({p.parent.name for p in (config.DATA / "frames").glob("*/2*")
                   if p.is_dir() and p.stat().st_mtime > since and not p.parent.name.startswith(".")})


# The desktop where Siril, GraXpert, StarNet and the VeraLux suite are: an SSH host whose folder holds
# run-picture.sh (the tools' paths) beside a copy of this code (pipe-siril) and of the data (site-siril).
HOST_FOLDER = "telescopeyoke-laptop/freetools"


def centre_arg(name):
    """" --centre RA,DEC" from this computer's catalogue, which knows the night's own fields (M81-M82) that
    the other computer's checkout may not; empty when it does not know the object either."""
    from planning.targets import find_target
    try:
        found = find_target(name)
    except SystemExit:
        return ""
    return f" --centre {found['ra']:.5f},{found['dec']:.5f}"


def on_host(host, name, palette, say=print):
    """picture.py run on HOST: the code (this commit), the object's frames and the masters sent, the
    picture made there, and the picture and its record brought back to web/. No step needs a person."""
    import remote
    code = subprocess.run(["git", "archive", "HEAD"], cwd=Path(__file__).parent, capture_output=True, check=True).stdout
    sent = subprocess.run(["ssh", "-o", "BatchMode=yes", host, f"tar -x -C {HOST_FOLDER}/pipe-siril"], input=code)
    if sent.returncode:
        raise SystemExit(f"the code could not be sent to {host}")
    data = f"{host}:{HOST_FOLDER}/site-siril/"
    # -L: the archive's frames are links to the storage drive; the files themselves go, not the links.
    remote.rsync([config.DATA / "frames" / stacking.folder_name(name)], data + "frames/", "-L")
    for library in sorted({config.DATA / "calibration", *config.DATA.glob("*/calibration")}):
        if library.is_dir():
            target = library.relative_to(config.DATA).parent.as_posix()
            remote.ssh(host, f"mkdir -p {HOST_FOLDER}/site-siril/{target}")
            remote.rsync([library], data + ("" if target == "." else target + "/"), "--exclude", "*.md")
    say(f"{name} {palette}: frames and masters on {host}; making the picture there")
    # -tt: a terminal on HOST, so stopping this job hangs the picture up there too (without it, a stopped
    # job left Siril and GraXpert running on the desktop, 10 December 2026), and its lines come as they go.
    done = subprocess.run(["ssh", "-tt", "-o", "BatchMode=yes", host,
                           f"{HOST_FOLDER}/run-picture.sh {shlex.quote(name)} --palette {palette}{centre_arg(name)}"],
                          stdin=subprocess.DEVNULL)
    if done.returncode:
        raise SystemExit(f"{name}: the picture failed on {host}")
    stem = f"{stacking.folder_name(name)}-{palette}"
    (config.DATA / "web").mkdir(exist_ok=True)
    remote.rsync([f"{host}:{HOST_FOLDER}/site-siril/web/{stem}.jpg", f"{host}:{HOST_FOLDER}/site-siril/web/{stem}.json"],
                 str(config.DATA / "web") + "/")
    say(f"saved {config.DATA / 'web' / (stem + '.jpg')} (made on {host})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", nargs="?", help="the object, as its folder under frames/")
    ap.add_argument("--centre", metavar="RA,DEC", help="the object's position in degrees, for the plate solve "
                    "(given by --on from this computer's catalogue)")
    ap.add_argument("--palette", choices=sorted(PALETTES) + ["auto"], default="auto",
                    help="auto (the default): from the filters the object has")
    ap.add_argument("--tonight", action="store_true", help="every object imaged in the last 18 hours")
    ap.add_argument("--on", metavar="HOST", help="make it on HOST (an SSH name) and bring the picture back")
    ap.add_argument("--plan", action="store_true", help="say the frames and masters, run nothing")
    ap.add_argument("--resume", metavar="WORK", help="a work folder of an earlier run: its stacks kept, the rest made again")
    # The recipe, each setting with the value that made the 9 December pictures as its default.
    ap.add_argument("--denoise", type=float, default=DENOISE, help="GraXpert denoising strength, 0-1")
    ap.add_argument("--coverage", type=float, default=COVERAGE, help="crop each filter to where this share of its exposure reaches")
    ap.add_argument("--feather", type=int, default=FEATHER, help="px over which Siril blends each frame's edge")
    args = ap.parse_args(argv)
    globals().update(CENTRE=args.centre, DENOISE=args.denoise, FEATHER=args.feather, COVERAGE=args.coverage)
    if args.tonight or args.on:
        names = tonight() if args.tonight else [args.name]
        failed = []
        for name in names:
            palette = palette_for(name) if args.palette == "auto" else args.palette
            if not palette:
                print(f"{name}: no frames a picture can be made from")
                continue
            try:
                if args.on:
                    on_host(args.on, name, palette)
                else:
                    main([name, "--palette", palette])
            except SystemExit as problem:
                print(f"{name}: {problem}")
                failed.append(name)
        return 1 if failed else 0
    if not args.name:
        ap.error("name an object, or --tonight")
    if args.palette == "auto":
        args.palette = palette_for(args.name) or ap.error(f"{args.name}: no frames a picture can be made from")
    bands = list(dict.fromkeys(PALETTES[args.palette] + ((LUMINANCE[args.palette],) if args.palette in LUMINANCE else ())))
    chosen = plan(args.name, bands)
    if args.plan:
        return
    work = Path(args.resume) if args.resume else (
        Path(os.environ.get("TY_PICTURE_WORK") or config.DATA / "pictures") / f"{stacking.folder_name(args.name)}-{args.palette}-{time.strftime('%Y%m%d-%H%M%S')}")
    work.mkdir(parents=True, exist_ok=bool(args.resume))
    manifest = {band: [{"lights": g["lights"], "masters": g["masters"]} for g in chosen[band] if not g["missing"]]
                for band in bands}
    manifest["feather"] = FEATHER   # the stacks depend on it; the rest of the recipe is applied after them
    kept = work / "inputs.json"
    if args.resume:
        # Stacks made before the feather was recorded (9 December 2026) were all made with 150.
        if not kept.exists() or {"feather": 150, **json.loads(kept.read_text())} != manifest:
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
              "recipe": {"finish": "VeraLux Alchemy, HyperMetric Stretch, StarComposer Log D 9", "denoise": DENOISE, "feather": FEATHER, "coverage": COVERAGE},
              "tools": versions(), "made_by": "picture.py", "finished": True,
              "gaps": GAPS.get(args.palette, []), "accepted": None}
    records.write(out.with_suffix(".json"), record, stamp=True)
    print(f"saved {out}")


if __name__ == "__main__":
    sys.exit(main())
