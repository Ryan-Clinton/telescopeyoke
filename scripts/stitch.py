#!/usr/bin/env python3
"""Every night's stacks of one galaxy or mosaic as one deep picture, by Siril.

    ./ty stitch M31                 its panels and the object taken whole, every night, as one picture
    ./ty stitch M33                 one field, every night
    ./ty stitch M31 --dry-run       the sessions that would go in and those left out, with why
    ./ty stitch M31 --on desktop    where Siril is (the default: config.toml's [pictures] host)

A nova patrol's frames are a picture of the galaxy too: the patrol runs this when
it ends, so each night adds to the picture. The nights' own stacks are read, never
changed, and nothing is restacked. The colour camera's stacks (OSC) and the mono
camera's L are each joined by Siril's documented mosaic workflow: a linear gradient
taken off each (seqsubsky), placed by plate solve (a mosaic) or by its stars (one
field), and stacked with -overlap_norm and -feather, weighted by their exposure.
With both there are two pictures: the colour over all it covers, and L with that
colour under it (rgbcomp -lum) where both are.

Left out, and said: a stack not marked fully calibrated (but for the old colour camera's, which have no
record of it and go in pictures only), one whose frames
were not lined up, one that would not plate-solve or solves to somewhere else, one
under a minute, and a session holding a file named not-for-pictures (its text is the
reason).

Kept: mosaics/NAME-OSC.fits and NAME-L.fits (linear), web/NAME-mosaic-OSC.jpg and
-LRGB.jpg, web/NAME-mosaic.json, which names every session Siril put in and every one left out, and
Siril's logs in mosaics/NAME-siril/. A picture without the galaxy's middle, or without a panel the last one
had, does not replace it (mosaics/NAME-KIND-kept-back.jpg). Nothing here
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
import software

ROOT = config.ROOT
SHORTEST = 60           # seconds of exposure under which a session adds nothing but its edges
PEDESTAL = 1000         # ADU added: the stacks have their sky taken off, and seqsubsky refuses negative pixels
ASTRAY = 0.75           # degrees from its field's own place beyond which a session is not a picture of it
MISMATCH = 2            # pixels: stars matched no closer than this were not lined up (the good stacks: under 0.5)
FEATHER = 200           # pixels over which a session fades in from its edge
GAP = 0.001             # the share of a picture an enclosed gap may be and still be spanned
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


def old_colour(session, head):
    """Whether a stack is the old colour camera's: it names no camera, filter or calibration, and its raw
    frames are a colour sensor's (BAYERPAT) that name no camera either. With the raw frames gone, its three
    planes must differ: restack.py keeps a mono stack as three identical ones."""
    if any(card in head for card in ("TY_CALIB", "INSTRUME", "FILTER")) or head.get("NAXIS") != 3:
        return False
    raw = next(iter(sorted(session.glob("light-*.fits*"))), None)
    if raw:
        with fits.open(raw) as f:
            return bool(f[-1].header.get("BAYERPAT")) and not f[-1].header.get("INSTRUME")
    planes = fits.getdata(session / "final.fits")
    return not np.array_equal(planes[0], planes[1], equal_nan=True)


def calibration(session, head):
    """"full", or "not recorded" for a stack of the old colour camera: pictures only, as picture.py takes them
    (stacking.py keeps them out of science). Anything else not marked calibrated: None."""
    if head.get("TY_CALIB") is True:
        return "full"
    return "not recorded" if old_colour(session, head) else None


def refused(session, head):
    """Why a session's stack stays out of the picture, or None."""
    note = session / "not-for-pictures"
    if note.exists():
        return note.read_text(encoding="utf-8").strip() or "marked not-for-pictures"
    if (head.get("FILTER") or "OSC") not in BANDS:
        return f"{head['FILTER']}: picture.py's, not joined here"
    if not calibration(session, head):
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
                         "made": stack.stat().st_mtime, "calibration": calibration(session, head),
                         "minutes": round(float(head["EXPTIME"]) / 60, 1), "frames": int(head.get("NFRAMES") or 1)})
    if solve and len(names) > 1:
        path.parent.mkdir(parents=True, exist_ok=True)
        records.write(path, kept)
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
            # What Siril's -weight=nbstack goes by: seconds, not frames, as they were 16 s to 60 s long. (Its
            # -weight=noise is ignored beside -overlap_norm, its log says.)
            head["STACKCNT"] = round(item["minutes"] * 60)
            (work / band).mkdir(parents=True, exist_ok=True)
            fits.writeto(work / band / f"s_{n:05d}.fits", (data + PEDESTAL) / 65535, head)
    target, rig = find_target(name), config.hardware()
    (work / "join.json").write_text(json.dumps({
        "bands": [b for b in BANDS if any(u["band"] == b for u in used)], "mosaic": bool(used[0]["header"]),
        "centre": f"{target['ra']:.5f},{target['dec']:.5f}",
        "places": {f: [find_target(f)["ra"], find_target(f)["dec"]] for f in fields(name)},
        # restack.py's stacks are 2x2 blocks (config.scale)
        "optics": f"-focal={config.focal_length(rig):.0f} -pixelsize={rig['camera']['pixel_size_um'] * 2:g}"}),
        encoding="utf-8")


def siril(work, step, lines):
    words = software.siril()
    if not words:
        raise interface.Refusal("INVALID_REQUEST", "Joining nights' pictures needs Siril 1.3 or later, which this computer does not have.")
    script, settings = work / f"{step}.ssf", work / "siril.ini"
    # Siril keeps what a script sets: picture.py leaves 16 bits, and these stacks are 32. A copy of its settings here, so neither changes the other's.
    usual = sorted((Path.home() / ".config" / "siril").glob("config.*.ini"))
    if usual and not settings.exists():
        shutil.copy(usual[-1], settings)
    script.write_text("\n".join(["requires 1.3.0", "setmem 0.4", "setext fits", "set32bits", f"cd {work}", *lines]) + "\n", encoding="utf-8")
    done = subprocess.run([*words, *(["-i", str(settings)] if usual else []), "-d", str(work), "-s", str(script)],
                          capture_output=True, text=True, errors="replace")
    script.with_suffix(".log").write_text(done.stdout + done.stderr, encoding="utf-8")
    if done.returncode:
        raise SystemExit(f"Siril failed at {step}:\n" + "\n".join(
            [ln for ln in done.stdout.splitlines() if ln.startswith("log:")][-12:]))


def spanned(mask):
    """A mask with its small enclosed gaps taken as covered: 78 pixels square that no session reached kept two
    of M31's panels out of its picture (20 December 2026). They stay dark in it, and its record counts them."""
    from scipy.ndimage import label
    parts, _ = label(~mask)
    size = np.bincount(parts.ravel())
    size[0] = 0
    edge = np.unique(np.concatenate([parts[0], parts[-1], parts[:, 0], parts[:, -1]]))
    small = size < GAP * mask.sum()
    small[edge] = small[0] = False
    return mask | small[parts]


def held(crop, points):
    """How many of `points` a crop holds."""
    r, c, h, w = crop
    return sum(c <= x < c + w and r <= y < r + h for x, y in points)


def box(masks, step=8, points=()):
    """(row, column, rows, columns) of the rectangle every mask covers that holds the most of `points` ((x, y):
    the panels' middles), and of those the largest: a mosaic's edge is a zigzag, and Siril has only the
    hand-drawn crop for it. By size alone M31's lost two good panels and kept the thin end (20 December 2026)."""
    rows, cols = (n // step for n in masks[0].shape)
    ok = np.ones((rows, cols), bool)
    for mask in masks:
        ok &= mask[:rows * step, :cols * step].reshape(rows, step, cols, step).mean(axis=(1, 3)) > 0.95
    best, height = (0, 0, 0, 0, 0, 0), np.zeros(cols + 1, int)
    points = [(x // step, y // step) for x, y in points]
    for r in range(rows):
        height[:cols] = np.where(ok[r], height[:cols] + 1, 0)
        stack = []
        for c in range(cols + 1):
            start = c
            while stack and stack[-1][1] >= height[c]:
                start, h = stack.pop()
                inside = held((r - h + 1, start, h, c - start), points)
                if (inside, h * (c - start)) > best[:2]:
                    best = (inside, h * (c - start), r - h + 1, start, h, c - start)
            stack.append((start, height[c]))
    if not best[1]:
        raise SystemExit("the sessions share no area to make a picture of")
    return tuple(int(v) * step for v in best[2:])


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
        given = sorted((work / band).glob("s_*.fits"))
        if len(given) == 1:         # already a stack: Siril has no sequence to join
            siril(work, f"join-{band}", [f"cd {band}", f"load {given[0].name}", "subsky 1", f"save {work / band}"])
            # The range -output_norm gives a joined one, or L and the colour under it are on different scales.
            with fits.open(work / f"{band}.fits", mode="update") as f:
                f[0].data = (f[0].data - f[0].data.min()) / np.ptp(f[0].data)
            joined = [1]
        else:
            siril(work, f"join-{band}", [
                f"cd {band}", "seqsubsky s_ 1", place, "seqapplyreg bkg_s_ -framing=max",
                f"stack r_bkg_s_ rej 3 3 -norm=addscale -maximize -overlap_norm -feather={FEATHER} -weight=nbstack "
                f"-output_norm -32b -out={work / band}"])
            joined = sorted(int(f.stem.rsplit("_", 1)[1]) for f in (work / band).glob("r_bkg_s_*.fit*"))
        (work / f"joined-{band}.json").write_text(json.dumps(joined), encoding="utf-8")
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
    points = []
    if job["mosaic"]:
        sky = WCS(fits.getheader(work / f"{layers[0]}.fits"), naxis=2)
        points = [sky.world_to_pixel_values(ra, dec) for ra, dec in job["places"].values()]
    masks = [(p if p.ndim == 2 else p.min(axis=0)) > 0 for p in planes]
    r, c, h, w = box(masks, points=points)
    wider = box([spanned(m) for m in masks], points=points) if points else None
    if wider and held(wider, points) > held((r, c, h, w), points):      # a gap is spanned only for a panel
        r, c, h, w = wider
    seen = np.logical_and.reduce(masks)[r:r + h, c:c + w]
    for n, p in enumerate(planes):
        head = fits.getheader(work / f"{layers[n]}.fits")
        if "CRPIX1" in head:        # a mosaic's sky position, kept through the crop
            head["CRPIX1"], head["CRPIX2"] = head["CRPIX1"] - c, head["CRPIX2"] - r
        fits.writeto(work / f"cut_{n}.fits", p[..., r:r + h, c:c + w], head, overwrite=True)
    # -noflip: the solver otherwise turns the colour over and leaves L as it was. A mosaic is already
    # placed, and solved again whole M31 found no solution.
    solve = [] if job["mosaic"] else [f"platesolve {job['centre']} {job['optics']} -noflip -catalog=localgaia", "save solved"]
    colour = name != "L"
    siril(work, f"finish-{name}", [
        *(["load cut_1", "subsky -rbf", "save lum"] if len(planes) == 2 else []),
        "load cut_0", "subsky -rbf", *solve, "pcc -catalog=localgaia" if colour else "",
        *(["save colour", "rgbcomp -lum=lum colour -out=lrgb", "load lrgb"] if len(planes) == 2 else []),
        "denoise", "autostretch" + (" -linked" if colour else ""), f"savejpg picture-{name} 95"])
    sky = fits.getheader(work / ("cut_0.fits" if job["mosaic"] else "solved.fits"))
    (work / f"covers-{name}.json").write_text(json.dumps(
        {"covers": covered(sky, seen, job["places"]), "uncovered_px": int((~seen).sum())}), encoding="utf-8")


def covered(header, seen, places):
    """Which fields' middles ({field: [ra, dec]}) a picture with this header has light on: `seen` is its mask
    of pixels some session reached."""
    wcs, inside = WCS(header, naxis=2), []
    for field, (ra, dec) in places.items():
        x, y = wcs.world_to_pixel_values(ra, dec)
        x, y = round(float(x)), round(float(y))
        if 0 <= x < seen.shape[1] and 0 <= y < seen.shape[0] and seen[y, x]:
            inside.append(field)
    return inside


def run(name, host=None, dry_run=False, again=False, say=print):
    if dry_run:
        used, left = choose(name, solve=False, say=say)
        return {"name": name, "used": used, "left_out": left, "dry_run": True}
    # One join of an object at a time: they share its work folders, here and on the host.
    with records.locked(config.DATA / "mosaics" / f"{name}-stitch"):
        return _run(name, host or config.load().get("pictures", {}).get("host"), again, say)


def _run(name, host, again, say):
    used, left = choose(name, say=say)
    if len(used) < 2:
        raise interface.Refusal("NO_SESSION", f"No two sessions of {name} can be joined.")
    folder, web = config.DATA / "mosaics", config.DATA / "web"
    last = records.read(web / f"{name}-mosaic.json", {})
    given = sorted([u["session"], u["made"]] for u in used)
    if not again and given == last.get("given"):
        say(f"{name}: no session is new since the last join" + "".join(
            f"; its {kind} was kept back ({why})" for kind, why in last["kept_back"].items()))
        return dict(last, unchanged=True)
    work = folder / f"work-{config.RIG + '-' if config.RIG else ''}{name}"
    web.mkdir(parents=True, exist_ok=True)
    prepare(name, used, work)
    bands = [b for b in BANDS if any(u["band"] == b for u in used)]
    logs = folder / f"{name}-siril"         # Siril's own account of the last join, whether it worked or not
    shutil.rmtree(logs, ignore_errors=True)
    logs.mkdir()
    if host:
        import picture
        import remote
        base = f"{picture.HOST_FOLDER}/stitch"
        # A job stopped here leaves its join running there: the folder is that one's until it ends.
        lock = f"{base}/{work.name}.lock"
        if remote.ssh(host, f"mkdir -p {base}/{work.name} && flock -n {lock} true").returncode:
            raise interface.Refusal("REMOTE_FAILED", f"{host} is out of reach, or still joining {name} for an earlier run; "
                                                     "the last picture stays.")
        remote.rsync([config.SRC / f for f in ("stitch.py", "config.py", "interface.py", "records.py", "host.py")], f"{host}:{base}/")
        remote.rsync([f"{work}/"], f"{host}:{base}/{work.name}/", "--delete")
        say(f"{name}: joining {len(used)} sessions on {host}")
        done = remote.ssh(host, f"cd {base} && TY_SIRIL=$PWD/../{SIRIL} flock -n {work.name}.lock nice -n 10 ../../venv/bin/python stitch.py "
                                f"--join {work.name}", stdin=subprocess.DEVNULL, capture_output=True, text=True)
        if done.returncode:
            subprocess.run(["rsync", "-a", f"{host}:{base}/{work.name}/*.log", f"{logs}/"], capture_output=True)
            raise interface.Refusal("REMOTE_FAILED", f"Joining {name} on {host} failed: {(done.stderr or done.stdout)[-1500:]}")
        remote.rsync([f"{host}:{base}/{work.name}/{f}" for f in [*(f"{b}.fits" for b in bands), "picture-*.jpg", "finish-*.ssf",
                                                                 "joined-*.json", "covers-*.json", "*.log"]], f"{work}/")
        remote.ssh(host, f"rm -rf {base}/{work.name}")
    else:
        join(work)
    for log in work.glob("*.log"):
        shutil.copy(log, logs)
    # What Siril put in, by the files it wrote, not by what it was given.
    for band in bands:
        joined = set(json.loads((work / f"joined-{band}.json").read_text(encoding="utf-8")))
        for n, item in enumerate([u for u in used if u["band"] == band], 1):
            if n not in joined:
                used.remove(item)
                left.append({"session": item["session"], "why": "given to Siril, which could not place it", "given": True})
                say(f"  left out by Siril: {item['session']}")
    answer = publish(name, work, used, left, given, say)
    shutil.rmtree(work)
    say("saved " + (" and ".join(answer["pictures"].values()) or "nothing"))
    tell(answer)
    return answer


def publish(name, work, used, left, given, say=print):
    """Put a join's pictures in place, each on its own merits, with the linear stack of its own band (OSC's with
    the OSC picture, L's with the LRGB). Each picture's record and each stack's header carry the join they came
    from (TY_JOIN), so files of two joins can be told apart when one picture was kept back. web/NAME-mosaic.json
    is this join, whatever came of it; "published" in it is what is in place now."""
    folder, web, now = config.DATA / "mosaics", config.DATA / "web", round(time.time())
    answer = {"name": name, "join": now, "given": given,
              "used": [{k: u[k] for k in ("session", "band", "minutes", "frames", "calibration", "made")} for u in used],
              "left_out": left, "pictures": {}, "kept_back": {}, "covers": {}, "missing": {}, "uncovered_px": {},
              "finish": {}, "linear": {}, "saved": time.time()}
    for made in sorted(work.glob("picture-*.jpg")):
        kind = made.stem.split("-", 1)[1]
        place = web / f"{name}-mosaic-{kind}.jpg"
        cut = json.loads((work / f"covers-{kind}.json").read_text(encoding="utf-8"))
        covers = cut["covers"]
        before = records.read(place.with_suffix(".json"), {}).get("covers", []) if place.exists() else []
        if name not in covers or set(before) - set(covers):
            shutil.move(made, folder / f"{name}-{kind}-kept-back.jpg")
            answer["kept_back"][kind] = (f"the middle of {name} is not in it" if name not in covers else
                                         f"it lost {', '.join(sorted(set(before) - set(covers)))}, which the last one has")
            say(f"{name} {kind}: the last picture stays, as of this one {answer['kept_back'][kind]}")
            continue
        band = "OSC" if kind == "OSC" else "L"
        own = [u for u in used if u["band"] == band]
        with fits.open(work / f"{band}.fits", mode="update") as f:      # Siril's count was the weights: seconds
            f[0].header["STACKCNT"] = (sum(u["frames"] for u in own), "frames")
            f[0].header["LIVETIME"] = (round(sum(u["minutes"] for u in own) * 60), "seconds")
            f[0].header["TY_JOIN"] = (now, f"join in {name}-mosaic-{kind}.json")
        answer["linear"][kind] = str(shutil.move(work / f"{band}.fits", folder / f"{name}-{band}.fits"))
        answer["pictures"][kind] = str(shutil.move(made, place))
        answer["covers"][kind], answer["missing"][kind] = covers, [f for f in fields(name) if f not in covers]
        answer["uncovered_px"][kind] = cut["uncovered_px"]
        answer["finish"][kind] = (work / f"finish-{kind}.ssf").read_text(encoding="utf-8")
    record_each(answer)
    answer["published"] = {kind: records.read(web / f"{name}-mosaic-{kind}.json", {}).get("join")
                           for kind in (*BANDS, "LRGB") if (web / f"{name}-mosaic-{kind}.jpg").exists()}
    records.write(web / f"{name}-mosaic.json", answer, stamp=True)
    return answer


def record_each(answer):
    """Each picture's own record beside it, as picture.py keeps: notify.py sends no colour picture without
    one. Siril failing at any step stops the run before this, so a picture that is here was finished."""
    for kind, path in answer["pictures"].items():
        bands = (kind,) if kind in BANDS else BANDS
        own = {b: [u for u in answer["used"] if u["band"] == b] for b in bands}
        records.write(Path(path).with_suffix(".json"), {
            "name": answer["name"], "palette": kind, "picture": path, "join": answer["join"],
            "linear": answer["linear"][kind], "finish": answer["finish"][kind], "filters": own,
            "calibration": {b: {c: sum(u["calibration"] == c for u in us) for c in ("full", "not recorded")}
                            for b, us in own.items()},
            "covers": answer["covers"][kind], "missing": answer["missing"][kind],
            "uncovered_px": answer["uncovered_px"][kind],      # gaps and ragged edges left inside the crop
            "made_by": "stitch.py", "finished": True}, stamp=True)


def tell(answer):
    """The pictures to the person's phone, as every stack goes: a smaller copy to look at when one is over
    Telegram's limit for a photo (10 MB, width and height 10,000 together), the whole as the file."""
    import notify
    from PIL import Image
    for kind, path in answer["pictures"].items():
        minutes = sum(u["minutes"] for u in answer["used"] if u["band"] in ((kind,) if kind in BANDS else BANDS))
        look = Path(path)
        with Image.open(path) as picture:
            if sum(picture.size) > 9900 or look.stat().st_size > 9.5e6:
                look = config.DATA / "mosaics" / f"{answer['name']}-{kind}-phone.jpg"
                picture.thumbnail((2560, 2560))        # what Telegram shows
                picture.save(look, quality=92)
        short = f", without {', '.join(answer['missing'][kind])}" if answer["missing"][kind] else ""
        notify.stack_ready(f"{answer['name']}, every night ({kind}){short}, {notify.light(minutes * 60)} of light", look, full=Path(path))


def later(name, after=()):
    """Join as a job of its own (./ty jobs), once the jobs in `after` have ended, well or not, and after any
    join of NAME already going or queued: that one may have read the nights before this one's was made. A join
    that finds nothing new makes nothing. Returns the job's ID."""
    import jobs
    going = [j["id"] for j in jobs.look_all() if j["name"] == f"stitch-{name}"
             and j["phase"] in ("queued", "running", "waiting", "stalled")]
    command = [sys.executable, str(config.SRC / "stitch.py"), name]
    return jobs.launch(f"stitch-{name}", command if os.name == "nt" else ["nice", "-n", "19", *command],
                       after=[f"{j}:ended" for j in [*after, *going]], why="every night's frames as one picture", cwd=ROOT)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", nargs="?", help="the object or mosaic (M31, M33)")
    ap.add_argument("--on", metavar="HOST", help="the computer with Siril, named in ~/.ssh/config")
    ap.add_argument("--dry-run", action="store_true", help="say what would go in and what would not; do nothing")
    ap.add_argument("--again", action="store_true", help="join even when no session is new since the last picture")
    ap.add_argument("--join", metavar="WORK", help=argparse.SUPPRESS)      # the half that runs where Siril is
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    if args.join:
        return join(args.join)
    if not args.name:
        ap.error("name an object")
    return interface.main("stitch", lambda: run(args.name, args.on, args.dry_run, args.again), args.json)


if __name__ == "__main__":
    main()
