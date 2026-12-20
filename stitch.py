#!/usr/bin/env python3
"""Every night's stacks of one galaxy or mosaic as one deep picture, by Siril.

    ./stitch.py M31                 its panels and the object taken whole, every night, as one picture
    ./stitch.py M33                 one field, every night
    ./stitch.py M31 --dry-run       the sessions that would go in and those left out, with why
    ./stitch.py M31 --on desktop    where Siril is (the default: config.toml's [pictures] host)

A nova patrol's frames are a picture of the galaxy too: the patrol runs this when
it ends, so each night adds to the picture. The nights' own stacks are read, never
changed, and nothing is restacked. The colour camera's stacks (OSC) and the mono
camera's L are each joined by Siril's documented mosaic workflow: a linear gradient
taken off each (seqsubsky), placed by plate solve (a mosaic) or by its stars (one
field), and stacked with -overlap_norm and -feather, weighted by the frames in each.
With both there are two pictures: the colour over all it covers, and L with that
colour under it (rgbcomp -lum) where both are.

Left out, and said: a mono stack made without its full calibration, one whose frames
were not lined up, one that would not plate-solve or solves to somewhere else, one
under a minute, and a session holding a file named not-for-pictures (its text is the
reason).

Kept: mosaics/NAME-OSC.fits and NAME-L.fits (linear), web/NAME-mosaic-OSC.jpg and
-LRGB.jpg, and web/NAME-mosaic.json, which names every session used and left out. Nothing here
moves the mount or uses the camera."""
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
from astropy.wcs import WCS

import config
import interface
import records

ROOT = Path(__file__).parent
SHORTEST = 60           # seconds of exposure under which a session adds nothing but its edges
PEDESTAL = 1000         # ADU added: the stacks have their sky taken off, and seqsubsky refuses negative pixels
ASTRAY = 0.75           # degrees from its field's own place beyond which a session is not a picture of it
MISMATCH = 2            # pixels: stars matched no closer than this were not lined up (the good stacks: under 0.5)
FEATHER = 200           # pixels over which a session fades in from its edge
BANDS = ("OSC", "L")
SIRIL = "dl/siril-1.4.5/siril-cli"      # on the host, under picture.HOST_FOLDER


def fields(name):
    """The folders that make up NAME's picture: its mosaic's panels, if it has one, and itself."""
    import mosaic
    plan = mosaic.load(name)
    return ([p["id"] for p in plan["panels"]] if plan else []) + [name]


def sessions(field):
    """Every saved session of a field, oldest first."""
    return sorted(d for d in (config.DATA / "frames" / field).glob("2*") if d.is_dir())


def placed(session, field, stack, solved):
    """The stack's plate solve, kept in SOLVED until the stack changes; None when it would not solve."""
    import depth
    key, stamp = str(session), stack.stat().st_mtime
    known = solved.get(key)
    if not known or known.get("mtime") != stamp:
        try:
            wcs = depth.plate(depth.brightness(np.asarray(fits.getdata(stack), dtype=np.float32)), field)
        except interface.Refusal:
            wcs = None
        known = solved[key] = {"mtime": stamp, "header": wcs.to_header().tostring(sep="\n") if wcs is not None else None}
    return known["header"]


def astray(field, header, shape):
    """How many degrees a stack's middle lies from where its field is."""
    from planning.targets import find_target
    target = find_target(field)
    wcs = WCS(fits.Header.fromstring(header, sep="\n"))
    ra, dec = wcs.pixel_to_world_values(shape[1] / 2, shape[0] / 2)
    return float(np.hypot((ra - target["ra"]) * np.cos(np.radians(dec)), dec - target["dec"]))


def refused(session, head):
    """Why a session's stack stays out of the picture, or None."""
    note = session / "not-for-pictures"
    if note.exists():
        return note.read_text(encoding="utf-8").strip() or "marked not-for-pictures"
    if (head.get("FILTER") or "OSC") not in BANDS:
        return f"{head['FILTER']}: picture.py's, not joined here"
    if head.get("TY_CALIB") is False:
        return "stacked without its full calibration (restack.py it once the masters exist)"
    if float(head.get("EXPTIME") or 0) < SHORTEST:
        return f"under {SHORTEST} s"
    try:
        apart = json.loads((session / "restack.json").read_text(encoding="utf-8"))["summary"]["median_residual_px"] or 0
    except (OSError, ValueError, KeyError, TypeError):
        apart = 0
    if apart > MISMATCH:        # M31 of 19 October 2026: two pointings on top of each other, the core seen twice
        return f"its frames were not lined up (stars matched to {apart:.1f} pixels)"
    return None


def choose(name, solve=True, say=print):
    """([{session, band, minutes, frames, stack, header}], [{session, why}])."""
    names = fields(name)
    path = config.DATA / "mosaics" / f"{name.lower()}-stitch.json"
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    solved = kept.setdefault("solved", {})
    used, left = [], []
    for field in names:
        for session in sessions(field):
            label, stack = f"{field}/{session.name}", session / "final.fits"
            if not stack.exists():
                if any(session.glob("light-*.fits")):
                    left.append({"session": label, "why": "no stack"})
                continue
            head = fits.getheader(stack)
            why = refused(session, head)
            header = placed(session, field, stack, solved) if not why and solve and len(names) > 1 else None
            if not why and solve and len(names) > 1 and not header:
                why = "would not plate-solve"
            elif header and (off := astray(field, header, (head["NAXIS2"], head["NAXIS1"]))) > ASTRAY:
                why = f"its plate solve puts it {off:.1f} degrees from {field}"
            if why:
                left.append({"session": label, "why": why})
                continue
            used.append({"session": label, "band": head.get("FILTER") or "OSC", "stack": str(stack), "header": header,
                         "minutes": round(float(head["EXPTIME"]) / 60, 1), "frames": int(head.get("NFRAMES") or 1)})
    if solve and len(names) > 1:
        path.parent.mkdir(parents=True, exist_ok=True)
        records.write(path, kept)
    for band in BANDS:      # Siril stacks a sequence: one session alone is not one
        if len(alone := [u for u in used if u["band"] == band]) == 1:
            used.remove(alone[0])
            left.append({"session": alone[0]["session"], "why": f"the only {band} session"})
    for band in BANDS:
        own = [u for u in used if u["band"] == band]
        say(f"{name} {band}: {len(own)} sessions, {sum(u['minutes'] for u in own):.0f} min")
    for item in left:
        say(f"  left out: {item['session']}: {item['why']}")
    return used, left


def prepare(name, used, work):
    """The stacks written as Siril sequences under WORK, with what the join needs to know."""
    from planning.targets import find_target
    shutil.rmtree(work, ignore_errors=True)
    for band in BANDS:
        for n, item in enumerate((u for u in used if u["band"] == band), 1):
            data = np.nan_to_num(np.asarray(fits.getdata(item["stack"]), dtype=np.float32))
            if band != "OSC" and data.ndim == 3:
                data = data[0]          # restack.py keeps a mono stack as three identical planes
            head = fits.Header.fromstring(item["header"], sep="\n") if item["header"] else fits.Header()
            head["STACKCNT"] = item["frames"]       # Siril's -weight=nbstack
            (work / band).mkdir(parents=True, exist_ok=True)
            fits.writeto(work / band / f"s_{n:05d}.fits", (data + PEDESTAL) / 65535, head)
    target, rig = find_target(name), config.hardware()
    (work / "join.json").write_text(json.dumps({
        "bands": [b for b in BANDS if any(u["band"] == b for u in used)], "mosaic": bool(used[0]["header"]),
        "centre": f"{target['ra']:.5f},{target['dec']:.5f}",
        # restack.py's stacks are 2x2 blocks (config.scale)
        "optics": f"-focal={config.focal_length(rig):.0f} -pixelsize={rig['camera']['pixel_size_um'] * 2:g}"}),
        encoding="utf-8")


def siril(work, step, lines):
    script = work / f"{step}.ssf"
    script.write_text("\n".join(["requires 1.3.0", "setmem 0.4", f"cd {work}", *lines]) + "\n", encoding="utf-8")
    done = subprocess.run([os.environ.get("TY_SIRIL") or "siril-cli", "-d", str(work), "-s", str(script)],
                          capture_output=True, text=True, errors="replace")
    script.with_suffix(".log").write_text(done.stdout + done.stderr, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"Siril failed at {step}:\n" + "\n".join(
            [ln for ln in done.stdout.splitlines() if ln.startswith("log:")][-12:]))


def box(masks, step=8):
    """(row, column, rows, columns) of the largest rectangle every mask covers: a mosaic's edge is a
    zigzag, and Siril has only the hand-drawn crop for it."""
    rows, cols = (n // step for n in masks[0].shape)
    ok = np.ones((rows, cols), bool)
    for mask in masks:
        ok &= mask[:rows * step, :cols * step].reshape(rows, step, cols, step).mean(axis=(1, 3)) > 0.95
    best, height = (0, 0, 0, 0, 0), np.zeros(cols + 1, int)
    for r in range(rows):
        height[:cols] = np.where(ok[r], height[:cols] + 1, 0)
        stack = []
        for c in range(cols + 1):
            start = c
            while stack and stack[-1][1] >= height[c]:
                start, h = stack.pop()
                if h * (c - start) > best[0]:
                    best = (h * (c - start), r - h + 1, start, h, c - start)
            stack.append((start, height[c]))
    if not best[0]:
        raise SystemExit("the sessions share no area to make a picture of")
    return tuple(int(v) * step for v in best[1:])


def join(work):
    """Where Siril is: each band's sessions as one stack, then the picture (WORK/picture.jpg)."""
    work = Path(work).resolve()
    job = json.loads((work / "join.json").read_text(encoding="utf-8"))
    need = 4 * sum(f.stat().st_size for f in work.glob("*/s_*.fits")) + 5e9
    if shutil.disk_usage(work).free < need:
        raise SystemExit(f"joining needs about {need / 1e9:.0f} GB free in {work}")
    for band in job["bands"]:
        if (work / f"{band}.fits").exists():
            continue                # joined by a run that stopped later on
        place = (f"seqplatesolve bkg_s_ {job['centre']} {job['optics']} -nocache -catalog=localgaia" if job["mosaic"]
                 else "register bkg_s_ -2pass")
        siril(work, f"join-{band}", [
            f"cd {band}", "seqsubsky s_ 1", place, "seqapplyreg bkg_s_ -framing=max",
            f"stack r_bkg_s_ rej 3 3 -norm=addscale -maximize -overlap_norm -feather={FEATHER} -weight=nbstack "
            f"-output_norm -32b -out={work / band}"])
        shutil.rmtree(work / band)
    if len(job["bands"]) == 1:
        return finish(work, job, job["bands"][0], job["bands"])
    # Two pictures: the colour alone over all it covers (L reaches only some of M31's panels so far), and
    # L with that colour under it where both are. The colour is laid on L's own frame, as one image: moved
    # plane by plane on its stars, M31's green would not match and was dropped (20 December 2026).
    finish(work, job, "OSC", ["OSC"])
    siril(work, "align", ["load OSC", "save comp_00001", "rgbcomp L L L -out=comp_00002", "setref comp_ 2",
                          f"seqplatesolve comp_ {job['centre']} {job['optics']} -nocache -catalog=localgaia"
                          if job["mosaic"] else "register comp_", "seqapplyreg comp_"])
    finish(work, job, "LRGB", ["r_comp_00001", "r_comp_00002"])


def finish(work, job, name, layers):
    """WORK/picture-NAME.jpg: the layers (the second is L) cut to what all of them cover, then picture.py's
    finish."""
    planes = [fits.getdata(work / f"{n}.fits") for n in layers]
    if len(planes) == 2:
        planes[1] = planes[1][0]
    r, c, h, w = box([(p if p.ndim == 2 else p.min(axis=0)) > 0 for p in planes])
    for n, p in enumerate(planes):
        head = fits.getheader(work / f"{layers[n]}.fits")
        if "CRPIX1" in head:        # a mosaic's sky position, kept through the crop
            head["CRPIX1"], head["CRPIX2"] = head["CRPIX1"] - c, head["CRPIX2"] - r
        fits.writeto(work / f"cut_{n}.fits", p[..., r:r + h, c:c + w], head, overwrite=True)
    # -noflip: the solver otherwise turns the colour over and leaves L as it was. A mosaic is already
    # placed, and solved again whole M31 found no solution.
    solve = "" if job["mosaic"] else f"platesolve {job['centre']} {job['optics']} -noflip -catalog=localgaia"
    colour = name != "L"
    siril(work, f"finish-{name}", [
        *(["load cut_1", "subsky -rbf", "save lum"] if len(planes) == 2 else []),
        "load cut_0", "subsky -rbf", solve, "pcc -catalog=localgaia" if colour else "",
        *(["save colour", "rgbcomp -lum=lum colour -out=lrgb", "load lrgb"] if len(planes) == 2 else []),
        "denoise", "autostretch" + (" -linked" if colour else ""), f"savejpg picture-{name} 95"])


def run(name, host=None, dry_run=False, say=print):
    host = host or config.load().get("pictures", {}).get("host")
    used, left = choose(name, solve=not dry_run, say=say)
    answer = {"name": name, "used": [{k: u[k] for k in ("session", "band", "minutes", "frames")} for u in used],
              "left_out": left}
    if dry_run:
        return dict(answer, dry_run=True)
    if not used:
        raise interface.Refusal("NO_SESSION", f"No two sessions of {name} can be joined.")
    folder, web = config.DATA / "mosaics", config.DATA / "web"
    work = folder / f"work-{name}"
    folder.mkdir(parents=True, exist_ok=True)
    web.mkdir(parents=True, exist_ok=True)
    prepare(name, used, work)
    bands = sorted({u["band"] for u in used})
    if host:
        import picture
        import remote
        base = f"{picture.HOST_FOLDER}/stitch"
        remote.ssh(host, f"mkdir -p {base}/{work.name}", check=True)
        remote.rsync([ROOT / f for f in ("stitch.py", "config.py", "interface.py", "records.py", "host.py")], f"{host}:{base}/")
        remote.rsync([f"{work}/"], f"{host}:{base}/{work.name}/", "--delete")
        say(f"{name}: joining {len(used)} sessions on {host}")
        done = remote.ssh(host, f"cd {base} && TY_SIRIL=$PWD/../{SIRIL} nice -n 10 ../../venv/bin/python stitch.py "
                                f"--join {work.name}", stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if done.returncode:
            raise interface.Refusal("REMOTE_FAILED", f"Joining {name} on {host} failed: {(done.stderr or done.stdout)[-1500:]}")
        remote.rsync([f"{host}:{base}/{work.name}/{f}" for f in [*(f"{b}.fits" for b in bands), "picture-*.jpg", "finish-*.ssf"]],
                     f"{work}/")
        remote.ssh(host, f"rm -rf {base}/{work.name}")
    else:
        join(work)
    for band in bands:
        shutil.move(work / f"{band}.fits", folder / f"{name}-{band}.fits")
    pictures = {}
    for made in sorted(work.glob("picture-*.jpg")):
        kind = made.stem.split("-", 1)[1]
        pictures[kind] = str(shutil.move(made, web / f"{name}-mosaic-{kind}.jpg"))
    answer.update(pictures=pictures, saved=time.time(),
                  finish={k: (work / f"finish-{k}.ssf").read_text(encoding="utf-8") for k in pictures})
    records.write(web / f"{name}-mosaic.json", answer, stamp=True)
    record_each(answer)
    shutil.rmtree(work)
    say("saved " + " and ".join(pictures.values()))
    tell(answer)
    return answer


def record_each(answer):
    """Each picture's own record beside it, as picture.py keeps: notify.py sends no colour picture without
    one. Siril failing at any step stops the run before this, so a picture that is here was finished."""
    for kind, path in answer["pictures"].items():
        bands = (kind,) if kind in BANDS else BANDS
        records.write(Path(path).with_suffix(".json"), {
            "name": answer["name"], "palette": kind, "picture": path, "finish": answer["finish"][kind],
            "filters": {b: [u for u in answer["used"] if u["band"] == b] for b in bands},
            "calibration": {b: "each stack fully calibrated" if b == "L" else
                            "not recorded: the colour camera's stacks are older than that record" for b in bands},
            "made_by": "stitch.py", "finished": True}, stamp=True)


def tell(answer):
    """The pictures to the person's phone, as every stack goes."""
    import notify
    for kind, path in answer["pictures"].items():
        minutes = sum(u["minutes"] for u in answer["used"] if u["band"] in (("OSC",) if kind == "OSC" else BANDS))
        notify.stack_ready(f"{answer['name']}, every night ({kind}), {minutes:.0f} min of light", Path(path))


def later(name, start=subprocess.Popen):
    """Join in the background at low priority, its lines in mosaics/NAME-stitch.log: the patrol calls this
    when it ends."""
    folder = config.DATA / "mosaics"
    folder.mkdir(parents=True, exist_ok=True)
    lowly = {"creationflags": subprocess.BELOW_NORMAL_PRIORITY_CLASS} if os.name == "nt" else \
        {"preexec_fn": lambda: os.nice(19), "start_new_session": True}
    with open(folder / f"{name}-stitch.log", "w", encoding="utf-8") as log:
        start([sys.executable, str(ROOT / "stitch.py"), name], stdout=log, stderr=subprocess.STDOUT,
              stdin=subprocess.DEVNULL, **lowly)
    return str(folder / f"{name}-stitch.log")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", nargs="?", help="the object or mosaic (M31, M33)")
    ap.add_argument("--on", metavar="HOST", help="the computer with Siril, named in ~/.ssh/config")
    ap.add_argument("--dry-run", action="store_true", help="say what would go in and what would not; do nothing")
    ap.add_argument("--join", metavar="WORK", help=argparse.SUPPRESS)      # the half that runs where Siril is
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    if args.join:
        return join(args.join)
    if not args.name:
        ap.error("name an object")
    return interface.main("stitch", lambda: run(args.name, args.on, args.dry_run), args.json)


if __name__ == "__main__":
    main()
