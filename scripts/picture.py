#!/usr/bin/env python3
"""A finished picture of one object, made the established way: Siril's own
documented workflow (siril.org/tutorials/tuto-scripts and rgb_composition),
its commands with their normal settings. TelescopeYoke only chooses the frames
and their calibration masters, writes the Siril script, runs it and delivers
the picture.

    ./ty picture IC405                      the palette from the filters there are
    ./ty picture IC405 --palette HOO        Ha red, OIII green and blue
    ./ty picture IC405 --plan               the frames and masters, nothing run
    ./ty picture IC405 --restack            stacked from the raw frames, not the stacks already made
    ./ty picture IC405 --gain 800           only the frames taken at that gain (web/IC405-SHO-g800.jpg)
    ./ty picture M81-M82 --on desktop       made on the desktop, brought back
    ./ty picture --tonight --on desktop     every object of the night just ended

An object whose filters already have stacks (frames/NAME/combined-FILTER) is
finished from them; otherwise, or with --restack, each filter: calibrate (dark, flat, cosmetic correction; a colour camera's
frames debayered), register, stack (rejection 3 3, additive-with-scale
normalisation). Then: filters aligned and cropped to what they share, combined
(rgbcomp), background removed (subsky), colour calibrated by PCC against the
local Gaia catalogue for colour pictures, denoised, stretched (autostretch)
and saved as a JPEG. The record beside it (web/NAME-PALETTE.json) names the
frames, masters and commands; notify.py reads it before sending the picture.
TY_SIRIL names Siril when it is not on the PATH; TY_PICTURE_WORK puts the work
folders on a fast disk."""
import argparse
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
import software
import stacking
from planning import pictures

# Each palette's red, green and blue filters (Siril's RGB composition tutorial); one filter is a mono picture.
PALETTES = {"OSC": ("OSC",), "Ha": ("Ha",), "L": ("L",),
            "RGB": ("R", "G", "B"), "LRGB": ("R", "G", "B"),
            "HOO": ("Ha", "OIII", "OIII"), "SHO": ("SII", "Ha", "OIII"),
            "SHH": ("SII", "Ha", "Ha")}     # asked for by name: SII and Ha, where there is no OIII yet
CFA = " -cfa -equalize_cfa -debayer"   # Siril's OSC_Preprocessing script
RESTACK = False                        # --restack passed on to the other computer
GAIN = None                            # --gain: only the frames at this gain, the picture named for it
SKY = None                             # --sky: how subsky models the background, when asked for
AIM_SKY = "rbf"                        # and when not: `sky` in the picture's aim (aims.toml), else rbf
CENTRE = None                          # "RA,DEC" in degrees, for the plate solve PCC needs


def program(name, env, default):
    found = os.environ.get(env) or shutil.which(default)
    if not found:
        raise SystemExit(f"{name} not found: set {env} or put {default} on the PATH")
    return found


def siril_words():
    words = software.siril()
    if not words:
        raise SystemExit("Siril not found: ./install.sh --pictures, or set TY_SIRIL to its siril-cli")
    return words


def turned_down(session):
    """The names of the frames the run did not accept (cloud, trailed), by its own record: Siril's stack weighs
    every frame alike, so one with its stars half gone costs the picture (27 December 2026: every picture
    until then had them in)."""
    rows = stacking.log_entries(session / "frames.jsonl") if (session / "frames.jsonl").exists() else []
    out = {f"light-{r['index']:04d}.fits" for r in rows if r.get("accepted") is False and "index" in r}
    # A frame the run had no time to judge was judged by the quality pass after it (restack.py).
    kept = {Path(str(f)).name for f in (records.read(session / "restack.json", empty=None) or {}).get("kept", [])}
    unjudged = {f"light-{r['index']:04d}.fits" for r in rows if r.get("deferred") and "index" in r}
    return out - (unjudged & kept)


def after_the_quality_pass(name, say, most_s=1800, sleep=time.sleep):
    """Wait for the quality pass still judging this object's newest frames (31 December 2026: a picture asked for as a
    run ended was made from the 23 frames judged by then, of 60)."""
    import jobs
    waited = 0
    while waited < most_s and any(j["name"] == f"restack-{stacking.folder_name(name)}" and j["phase"] == "running"
                                  for j in jobs.look_all()):
        if not waited:
            say("waiting for the quality pass to finish judging the last run's frames")
        sleep(5)
        waited += 5


def stem_of(name, palette):
    """The picture's file name in web/, without its ending."""
    return (f"{stacking.folder_name(name)}-{palette}" + (f"-g{GAIN}" if GAIN else "")
            + (f"-sky{SKY}" if SKY else ""))


def frames_of(name, band):
    """{dark settings: [light paths]} of one filter, every session of the object: the frames accepted, at --gain
    when one is asked for."""
    groups = {}
    for session in sorted((config.DATA / "frames" / stacking.folder_name(name)).glob("2*")):
        if (session / "not-for-pictures").exists():
            continue                                 # its text is the reason (stitch.py honours it too)
        bad = turned_down(session)
        for light in sorted(p for p in session.glob("light-*.fits") if p.name not in bad):
            head = fits.getheader(light, 1)
            filt = str(head.get("FILTER") or "").strip()
            if (band == "OSC") != (not filt and bool(head.get("BAYERPAT"))) or (band != "OSC" and filt != band):
                break                                # a session is one filter
            if GAIN and int(float(head.get("GAIN") or 0)) != GAIN:
                break                                # and one gain
            key = tuple(str(head.get(card, "")) for card in stacking.DARK_CARDS)
            groups.setdefault(key, []).append(light)
    return groups


class Legacy:
    """The colour camera's old masters (calibration/dark-16s-g1500.fits and the like), good enough for a
    picture, never for the science."""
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
        flat, names = fits.getdata(path).astype(np.float32), names + [path.name]
    return Legacy(data, flat, names)


def plan(name, bands, say=print):
    """Each filter's groups of frames with their masters; a group without masters is left out and said."""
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
    # setmem: leave the desktop usable while it runs. setext: a fresh Siril writes .fit, and every step here looks for .fits
    path.write_text("requires 1.3.0\nsetmem 0.5\nsetext fits\n" + script)
    done = subprocess.run([*siril_words(), "-d", str(folder), "-s", str(path)],
                          capture_output=True, text=True)
    path.with_suffix(".log").write_text(done.stdout + done.stderr)
    if done.returncode:
        tail = "\n".join((done.stdout + done.stderr).splitlines()[-15:])
        raise SystemExit(f"Siril failed on {path.name}:\n{tail}")
    return done.stdout


BANDS = ("L", "R", "G", "B", "Ha", "OIII", "SII", "OSC")


def work_root():
    """Where a picture's work folder goes: with the data, or on the storage disk while the data's own is short of room."""
    from planning import disk
    if named := os.environ.get("TY_PICTURE_WORK"):
        return Path(named)
    here, store = config.DATA / "pictures", disk.archive()
    if store and disk.free(here) < disk.ROOMY and disk.free(store) > disk.free(here):
        return store / "pictures"
    return here


def tidy_work(root, say, older_s=6 * 3600):
    """Frame copies a run left behind, in working folders whose run is over: its owner (the OWNER file,
    the process that made the folder) gone, and nothing touched for six hours. The stacks and finished
    files beside them are kept. Returns the bytes really freed."""
    import host
    freed = 0
    for sub in (p for b in BANDS for p in root.glob(f"*/{b}") if p.is_dir()):
        try:
            owner = int((sub.parent / "OWNER").read_text().split()[0])
        except (OSError, ValueError, IndexError):
            owner = None
        if owner and host.alive(owner):
            continue
        if time.time() - max((f.stat().st_mtime for f in sub.rglob("*")), default=sub.stat().st_mtime) < older_s:
            continue
        size = sum(f.stat().st_size for f in sub.rglob("*") if f.is_file() and not f.is_symlink())
        shutil.rmtree(sub, ignore_errors=True)
        if sub.exists():
            say(f"could not remove {sub}: left for a look")
        else:
            freed += size
    if freed:
        say(f"removed {freed / 1e9:.0f} GB of frame copies left by earlier runs")
    return freed


def stack_band(band, groups, work, say):
    """Siril's preprocessing script for one filter: each group of frames calibrated with its own masters,
    the groups put in one sequence, registered and stacked."""
    out = work / f"{band}_stack.fits"
    if out.exists():
        return out
    try:
        return _stack_band(band, groups, work, out, say)
    finally:
        # The frame copies go however the stack ends (21 December 2026: failed runs left them behind, 79 GB
        # for one, until the desktop's disk refused six pictures). The stack and the finished files stay.
        shutil.rmtree(work / band, ignore_errors=True)


def _stack_band(band, groups, work, out, say):
    folder = work / band
    folder.mkdir(parents=True, exist_ok=True)
    cfa = CFA if band == "OSC" else ""
    # Siril keeps a calibrated and a registered copy of every frame: 16-bit, three planes for a colour
    # camera. Refused rather than filling the disk every project there shares (11 December 2026: 360
    # colour frames at 32 bits took the desktop to 97%).
    lights = [g["lights"][0] for g in groups if not g["missing"]]
    count = sum(len(g["lights"]) for g in groups if not g["missing"])
    head = fits.getheader(lights[0], 1)
    need = count * head["NAXIS1"] * head["NAXIS2"] * 2 * (3 if band == "OSC" else 1) * 2 + 20e9
    free = shutil.disk_usage(work).free
    if free < need:
        raise SystemExit(f"{band}: {count} frames need about {need / 1e9:.0f} GB free in {work}; "
                         f"{free / 1e9:.0f} GB is")
    for i, group in enumerate(g for g in groups if not g["missing"]):
        sub = folder / f"g{i}"
        sub.mkdir(exist_ok=True)
        for n, light in enumerate(group["lights"], 1):
            (sub / f"light_{n:05d}.fits").unlink(missing_ok=True)
            (sub / f"light_{n:05d}.fits").symlink_to(Path(light).resolve())
        cal = group["calibration"]
        fits.writeto(folder / f"dark{i}.fits", cal.dark.astype(np.float32), overwrite=True)
        flat = ""
        if cal.flat is not None:
            fits.writeto(folder / f"flat{i}.fits", cal.flat.astype(np.float32), overwrite=True)
            flat = f" -flat=flat{i}.fits"
        if len(group["lights"]) == 1:   # Siril makes no sequence of one frame
            siril(f"set16bits\ncd {folder}\ncalibrate_single {sub}/light_00001.fits -dark=dark{i}.fits{flat} -cc=dark{cfa} "
                  f"-prefix=pp_g{i}_\n", folder, say)
        else:
            siril(f"set16bits\ncd {sub}\nconvert g{i}_ -out={folder}\ncd {folder}\n"
                  f"calibrate g{i}_ -dark=dark{i}.fits{flat} -cc=dark{cfa}\n", folder, say)
    every = folder / "all"
    every.mkdir(exist_ok=True)
    for k, f in enumerate(sorted(folder.glob("pp_g*.fits")), 1):
        (every / f"cal_{k:05d}.fits").unlink(missing_ok=True)
        (every / f"cal_{k:05d}.fits").symlink_to(f.resolve())
    say(f"{band}: registering and stacking")
    # -2pass: Siril chooses the best frame as the reference, not the first, which may be cloudy (IC 405's
    # had no stars, 11 December 2026); seqapplyreg then writes the registered frames.
    siril(f"set16bits\ncd {every}\nlink all_\nregister all_ -2pass\nseqapplyreg all_\n", every, say)
    for f in folder.glob("pp_g*.fits"):   # registered now; the calibrated copies are spent
        f.unlink()
    rgb = " -rgb_equal" if band == "OSC" else ""   # as Siril's OSC_Preprocessing script stacks
    siril(f"cd {every}\nstack r_all_ rej 3 3 -norm=addscale -output_norm{rgb} -32b -out={out}\n", every, say)
    return out   # the calibrated and registered frames (tens of GB) are removed by stack_band


def finish(palette, stacks, work, say):
    """Siril's processing of the stacks to a JPEG, as its tutorials do it."""
    bands = PALETTES[palette]
    if len(set(bands)) == 1:
        lines = [f"load {stacks[bands[0]]}"]
    else:
        # The filters' stacks aligned and cropped to what they share (Siril's own framing), matched to the
        # first one's levels (linear_match), and combined.
        names = list(dict.fromkeys(bands + (("L",) if palette == "LRGB" else ())))
        comp = work / "comp"
        comp.mkdir(exist_ok=True)
        lines = [f"cd {comp}"]
        for i, band in enumerate(names, 1):
            lines += [f"load {stacks[band]}", f"save comp_{i:05d}"]
        lines += ["register comp_ -2pass", "seqapplyreg comp_ -framing=min"]
        for i, band in enumerate(names, 1):
            lines += [f"load r_comp_{i:05d}", "linear_match r_comp_00001 0 0.92" if i > 1 else "", f"save {band}"]
        r, g, b = bands
        lines += [f"rgbcomp {r} {g} {b} -out=colour", "load colour"]
    # Every picture is plate solved, so the FITS kept beside the JPEG carries its sky position (WCS).
    # The scale from the camera: restack.py's stacks are 2x2 blocks (config.scale), Siril's own are not.
    cam = config.hardware()["camera"]
    width = cam["width"]
    if config.DEMO:
        import simulator
        if not simulator.sky()["replay"]:       # a real night played back is the real sensor's
            width = 2 * simulator.SHAPE[1]      # the pretend sensor is a smaller one
    block = 2 if fits.getheader(next(iter(stacks.values())))["NAXIS1"] < 0.75 * width else 1
    lines += [f"subsky {'-rbf' if (SKY or AIM_SKY) == 'rbf' else SKY or AIM_SKY}",   # Siril's gradient tutorial: RBF for a stacked image's gradients
              f"platesolve {CENTRE + ' ' if CENTRE else ''}-focal={config.focal_length(config.hardware()):.0f} "
              f"-pixelsize={cam['pixel_size_um'] * block:g} -catalog=localgaia"]
    if palette in ("OSC", "RGB", "LRGB"):
        lines += ["pcc -catalog=localgaia"]
    if palette == "LRGB":
        lines += ["save colour", "rgbcomp -lum=L colour -out=lrgb", "load lrgb"]
    lines += ["denoise", "autostretch -linked" if palette in ("OSC", "RGB", "LRGB") else "autostretch",
              # pcc leaves a colour stack marked as linear light, and saving then brightened it a second time: the sky of
              # every colour-camera picture was at 136 of 255, the filters' at 64 (31 December 2026).
              "icc_assign sRGB" if palette in ("OSC", "RGB") else "",
              "rmgreen" if palette == "SHO" else "",   # Siril's tutorial: green removal, stretched SHO
              f"save {work}/picture", f"savejpg {work}/picture 95"]
    script = "\n".join(x for x in lines if x) + "\n"
    siril(f"cd {work}\n" + script, work, say)
    return work / "picture.jpg", script


def existing_stacks(name, bands):
    """{filter: the stack already made of it} (frames/NAME/combined-FILTER/final.fits), or None unless every
    filter has one."""
    folder = config.DATA / "frames" / stacking.folder_name(name)
    stacks = {band: folder / f"combined-{band}" / "final.fits" for band in bands}
    return stacks if all(p.exists() for p in stacks.values()) else None


def palette_for(name):
    """The palette an object's frames make: narrowband, else colour filters, else a colour camera, else one
    filter."""
    have = {b for b in ("Ha", "OIII", "SII", "L", "R", "G", "B", "OSC") if frames_of(name, b)}
    for palette in ("SHO", "HOO", "LRGB", "RGB", "OSC", "Ha", "L"):
        if set(PALETTES[palette]) | ({"L"} if palette == "LRGB" else set()) <= have:
            return palette
    return None


def tonight(hours=18):
    """Objects with a session folder started within the last HOURS: the night just ended."""
    since = time.time() - hours * 3600
    return sorted({p.parent.name for p in (config.DATA / "frames").glob("*/2*")
                   if p.is_dir() and p.stat().st_mtime > since and not p.parent.name.startswith(".")})


# The desktop where Siril is: an SSH host whose folder holds run-picture.sh (Siril's path) beside a copy of
# this code (pipe-siril) and of the data (site-siril).
HOST_FOLDER = "telescopeyoke-laptop/freetools"


def centre_of(name):
    """"RA,DEC" in degrees from this computer's catalogue, or None when it does not know the object."""
    from planning.targets import find_target
    try:
        found = find_target(name)
    except SystemExit:
        return None
    return f"{found['ra']:.5f},{found['dec']:.5f}"


def centre_arg(name):
    """" --centre RA,DEC" for the other computer, whose catalogue lacks the night's own fields (M81-M82)."""
    centre = centre_of(name)
    return f" --centre {centre}" if centre else ""


def send_code(host):
    """The commit's code in a folder of its own on HOST, code-COMMIT, filled under a
    temporary name and renamed when whole, so a picture being made keeps the
    code it started with and its record names it (remote.send_code does the
    same for stacking). The desktop's own settings, pipe-siril/config.toml,
    go into each. Returns (the folder's name, the commit)."""
    import remote
    sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=config.ROOT, capture_output=True, text=True,
                         check=True).stdout.strip()
    folder = f"code-{sha[:12]}"
    final, partial = f"{HOST_FOLDER}/{folder}", f"{HOST_FOLDER}/{folder}.partial-{os.getpid()}-{time.time_ns()}"
    if remote.ssh(host, f"test -f {final}/.complete", timeout=30).returncode:
        code = subprocess.run(["git", "archive", "HEAD"], cwd=config.ROOT, capture_output=True, check=True).stdout
        sent = remote.ssh(host, f"rm -rf {partial} && mkdir -p {partial} && tar -x -C {partial} && "
                                f"cp {HOST_FOLDER}/pipe-siril/config.toml {partial}/ && touch {partial}/.complete && "
                                f"(mv -T {partial} {final} 2>/dev/null || rm -rf {partial})", input=code)
        if sent.returncode:
            raise SystemExit(f"the code could not be sent to {host}")
        remote.ssh(host, remote.prune(HOST_FOLDER, folder))
    return folder, sha


def on_host(host, name, palette, say=print, resume=None):
    """picture.py run on HOST: the code, the object's frames and the masters sent, the picture made there,
    and the picture and its record brought back to web/."""
    import remote
    code_folder, sha = send_code(host)
    data = f"{host}:{HOST_FOLDER}/site-siril/"
    bands = list(dict.fromkeys(PALETTES[palette] + (("L",) if palette == "LRGB" else ())))
    stacks = existing_stacks(name, bands)
    if stacks and not RESTACK:   # the stacks alone: no raw frames or masters are needed to finish them
        folder = stacking.folder_name(name)
        remote.ssh(host, f"mkdir -p {HOST_FOLDER}/site-siril/frames/{folder}")
        remote.rsync([config.DATA / "frames" / folder / f"combined-{b}" for b in bands],
                     data + f"frames/{folder}/", "-L")
        libraries = []
    else:
        remote.rsync([config.DATA / "frames" / stacking.folder_name(name)], data + "frames/", "-L")   # files, not links
        libraries = sorted({config.DATA / "calibration", *config.DATA.glob("*/calibration")})
    for library in libraries:
        if library.is_dir():
            target = library.relative_to(config.DATA).parent.as_posix()
            remote.ssh(host, f"mkdir -p {HOST_FOLDER}/site-siril/{target}")
            remote.rsync([library], data + ("" if target == "." else target + "/"), "-L", "--exclude", "*.md")     # files, not links: they are on the storage disk
    say(f"{name} {palette}: frames and masters on {host}; making the picture there")
    # -tt: stopping this job hangs the picture up on HOST too.
    done = subprocess.run(["ssh", "-tt", "-o", "BatchMode=yes", host,
                           f"TY_PIPE={code_folder} TY_CODE_COMMIT={sha} "
                           f"{HOST_FOLDER}/run-picture.sh {shlex.quote(name)} --palette {palette}{centre_arg(name)}"
                           + (" --restack" if RESTACK else "") + (f" --gain {GAIN}" if GAIN else "")
                           + (f" --sky {SKY}" if SKY else "") + (f" --resume {shlex.quote(resume)}" if resume else "")],
                          stdin=subprocess.DEVNULL)
    if done.returncode:
        raise SystemExit(f"{name}: the picture failed on {host}")
    stem = stem_of(name, palette)
    (config.DATA / "web").mkdir(exist_ok=True)
    remote.rsync([f"{host}:{HOST_FOLDER}/site-siril/web/{stem}.{ext}" for ext in ("jpg", "json", "fits")],
                 str(config.DATA / "web") + "/")
    say(f"saved {config.DATA / 'web' / (stem + '.jpg')} (made on {host})")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("name", nargs="?", help="the object, as its folder under frames/")
    ap.add_argument("--palette", choices=sorted(PALETTES) + ["auto"], default="auto",
                    help="auto (the default): from the filters the object has")
    ap.add_argument("--centre", metavar="RA,DEC", help="the object's position in degrees (--on gives it)")
    ap.add_argument("--tonight", action="store_true", help="every object imaged in the last 18 hours")
    ap.add_argument("--on", metavar="HOST", help="make it on HOST (an SSH name) and bring the picture back")
    ap.add_argument("--restack", action="store_true",
                    help="stack from the raw frames, even where stacks already exist (new frames, or a stack shown "
                         "to be faulty); --tonight does, for the night's new frames")
    ap.add_argument("--gain", type=int, help="only the frames taken at this gain, stacked from the raw frames")
    ap.add_argument("--sky", choices=("rbf", "1", "2", "3", "4"),
                    help="Siril's background model: rbf (used unless the picture's aim says otherwise), or a polynomial's degree, which cannot take a "
                         "nebula that fills the frame for sky")
    ap.add_argument("--plan", action="store_true", help="say the frames and masters, run nothing")
    ap.add_argument("--resume", metavar="WORK", help="a work folder of an earlier run: its stacks used again")
    args = ap.parse_args(argv)
    if args.tonight:
        args.restack = True   # the night's new frames are not in any stack yet
    if args.gain or args.resume:
        args.restack = True   # the stacks kept are of every gain; a run taken up again has its own
    globals().update(CENTRE=args.centre, RESTACK=args.restack, GAIN=args.gain, SKY=args.sky)
    if args.tonight or args.on:
        failed = []
        for name in tonight() if args.tonight else [args.name]:
            palette = palette_for(name) if args.palette == "auto" else args.palette
            if not palette:
                print(f"{name}: no frames a picture can be made from")
                continue
            try:
                on_host(args.on, name, palette, resume=args.resume) if args.on else main([name, "--palette", palette])
            except SystemExit as problem:
                print(f"{name}: {problem}")
                failed.append(name)
        return 1 if failed else 0
    if not args.name:
        ap.error("name an object, or --tonight")
    globals()["AIM_SKY"] = pictures.sky_of(args.name)
    # Siril's plate solve starts from it: the frames' own headers may not say where they point.
    globals()["CENTRE"] = args.centre or centre_of(args.name)
    if not args.plan:
        after_the_quality_pass(args.name, print)
    if args.palette == "auto":
        args.palette = palette_for(args.name) or ap.error(f"{args.name}: no frames a picture can be made from")
    bands = list(dict.fromkeys(PALETTES[args.palette] + (("L",) if args.palette == "LRGB" else ())))
    stacks = existing_stacks(args.name, bands)
    if stacks and not args.restack:
        # Never restacked to change the finishing (AGENTS.md): the stacks already made are finished as they are.
        work = work_root() / (
            f"{stacking.folder_name(args.name)}-{args.palette}-{time.strftime('%Y%m%d-%H%M%S')}")
        work.mkdir(parents=True, exist_ok=True)
        for band, path in stacks.items():
            data, head = fits.getdata(path, header=True)
            data = data.astype(np.float32)
            if data.ndim == 3 and all(np.array_equal(data[0], plane) for plane in data[1:]):
                data = data[0]   # restack.py kept a mono stack as three identical planes; a colour stack stays
            # The stack's own cards go with it (exposure, filter, gain, masters); the shape cards follow the data.
            keep = fits.Header([c for c in head.cards if not c.keyword.startswith(("NAXIS", "BITPIX", "SIMPLE",
                                                                                      "EXTEND", "BZERO", "BSCALE"))])
            fits.writeto(work / f"{band}_stack.fits", data, keep, overwrite=True)
        picture, script = finish(args.palette, {b: work / f"{b}_stack.fits" for b in bands}, work, print)
        out = config.DATA / "web" / f"{stem_of(args.name, args.palette)}.jpg"
        out.parent.mkdir(exist_ok=True)
        shutil.copyfile(picture, out)
        shutil.copyfile(picture.with_suffix(".fits"), out.with_suffix(".fits"))   # the finished picture, plate solved
        records.write(out.with_suffix(".json"), {"name": args.name, "palette": args.palette, "picture": str(out),
                      "filters": {b: [{"stack": str(p)}] for b, p in stacks.items()}, "finish": script,
                      "made_by": "picture.py", "finished": True}, stamp=True)
        print(f"saved {out}")
        return 0
    chosen = plan(args.name, bands)
    if args.plan:
        return 0
    tidy_work(work_root(), print)
    work = Path(args.resume).resolve() if args.resume else (
        work_root()
        / f"{stacking.folder_name(args.name)}-{args.palette}-{time.strftime('%Y%m%d-%H%M%S')}")
    work.mkdir(parents=True, exist_ok=True)
    (work / "OWNER").write_text(f"{os.getpid()}\n")   # this run's folder: tidy_work leaves it while it lives
    stacks = {band: stack_band(band, chosen[band], work, print) for band in bands}
    picture, script = finish(args.palette, stacks, work, print)
    # copyfile, not copy: the desktop's D: refuses a file's permissions, and three finished pictures were lost to it (1 January 2027).
    out = config.DATA / "web" / f"{stem_of(args.name, args.palette)}.jpg"
    out.parent.mkdir(exist_ok=True)
    shutil.copyfile(picture, out)
    shutil.copyfile(picture.with_suffix(".fits"), out.with_suffix(".fits"))   # the finished picture, plate solved
    version = subprocess.run([*siril_words(), "--version"], capture_output=True, text=True)
    record = {"name": args.name, "palette": args.palette, "picture": str(out), "work": str(work),
              "filters": {band: [{k: v for k, v in g.items() if k not in ("lights", "calibration")}
                                 for g in chosen[band]] for band in bands},
              "stacked": {band: fits.getheader(path).get("STACKCNT") for band, path in stacks.items()},
              "siril": next((ln for ln in version.stdout.splitlines() if ln.startswith("siril")), None),
              "finish": script, "made_by": "picture.py", "finished": True}
    if config.DEMO:
        from planning import pretendsky
        record["simulated"] = f"a pretend camera's frames, not an observation; {pretendsky.CREDIT}"
    records.write(out.with_suffix(".json"), record, stamp=True)
    print(f"saved {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
