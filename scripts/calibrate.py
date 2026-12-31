#!/usr/bin/env python3
"""Make the calibration frames that clean up every picture.

    ./ty calibrate dark --exposure 2 --gain 800     cap ON the telescope
    ./ty calibrate bias --gain 800                  cap ON
    ./ty calibrate flat --gain 300                  cap OFF, evenly lit view
    ./ty calibrate flat --filters B G R L --twilight    dawn sky flats, nothing over
                       the tube: waits for the twilight, one filter after another

A dark is what the camera records with no light: its hot pixels, glow and
fixed pattern. Subtracting it removes them from every frame. Darks must match
the exposure and gain you shoot at, and should be taken at a similar
temperature, so make them on the night.

A bias is the camera's zero level, used when there is no matching dark.

A flat is a picture of an evenly lit surface. It records the darkening
towards the corners and the dust shadows, so dividing by it removes them.
Point at the twilight sky with a white T-shirt stretched over the tube, or at
an evenly lit wall. A flat stays valid until the camera is turned or removed,
so each is filed under the 'setup' name in config.toml; change that name when
the arrangement changes and take a new flat.

A bias taken at the same gain as the dark also lets the dark adapt to the
sensor's temperature, which this camera cannot report: the dark is scaled to
match each frame's own hot pixels.

Masters are saved in calibration/ and picked up automatically by shoot.py
and restack.py.

A camera whose darks are matched, never scaled (the cooled 183M, with amp
glow): it waits for its cooler first, and each master is kept as a new
version, never overwriting one, filed by everything it is matched on:
darks by exposure, gain, offset, binning, readout speed and set
temperature (made with the cap on, indoors or on a cloudy night: the
cooler holds the temperature, so no clear window is spent on them); flats
by train and filter, kept raw, with a flat-dark (a dark at the flat's
exposure) taken off when used; and a bad-pixel map from the longest dark:

    ./ty calibrate badpixels                        from the darks kept; no camera
    ./ty calibrate index                            what is kept, in calibration/INDEX.md

It takes no bias. Science (difference images, photometry, transits, depth)
refuses its frames until every master matches (docs/calibration.md).
"""
import argparse
import shutil
import time
from pathlib import Path

import numpy as np
from astropy.io import fits

import config
import interface
import jobs
import stacking
import testmode
from camera import WHITE, Camera


def capture(cam, exposure, count, label):
    frames = []
    for i in range(count):
        mosaic, _ = cam.frame(exposure)
        frames.append(mosaic)
        print(f"  {label} {i + 1} of {count}  (median {np.median(mosaic[::8, ::8]):.0f})", flush=True)
    return frames


def master(frames, clip=3.0):
    """Per-pixel average with outliers left out (astropy's sigma_clip: median centre,
    MAD-based spread), a strip at a time so memory stays modest. A cosmic ray or a
    passing light is ignored; averaging the rest is less grainy than the median alone.
    A pixel whose every value was clipped keeps its median."""
    from astropy.stats import sigma_clip
    rows = frames[0].shape[0]
    out = np.empty(frames[0].shape, np.float32)
    for start in range(0, rows, 256):
        strip = np.array([f[start:start + 256] for f in frames], dtype=np.float32)
        kept = sigma_clip(strip, sigma=clip, maxiters=1, cenfunc="median", stdfunc="mad_std", axis=0)
        out[start:start + 256] = kept.mean(axis=0).filled(np.nan)
        empty = np.isnan(out[start:start + 256])
        if empty.any():
            out[start:start + 256][empty] = np.median(strip, axis=0)[empty]
    return out


def normalise_flat(flat):
    """Scale each of the four Bayer colours to average 1, so dividing by the
    flat evens out the illumination without changing the colour balance."""
    out = np.empty_like(flat, dtype=np.float32)
    for dy in (0, 1):
        for dx in (0, 1):
            plane = flat[dy::2, dx::2]
            out[dy::2, dx::2] = plane / np.median(plane)
    # A dead or unlit pixel would otherwise blow up the division.
    return np.clip(out, 0.2, None)


SHORTEST, LONGEST = 0.0005, 5.0   # seconds a flat may take
TWILIGHT_SUN = -12.0     # degrees: dawn flats wait for the Sun to be this high before the camera opens
TWILIGHT_WAIT = 3600     # seconds the twilight is waited for, at most, once the camera is open


class TooBright(Exception):
    """The shortest exposure still fills the sensor: the sky is too bright for flats."""


def flat_exposure(cam, target=0.4, twilight=False, sleep=time.sleep, most=TWILIGHT_WAIT):
    """An exposure that fills the sensor to about `target` of full scale.
    With `twilight`, a sky still too dark is waited for (a minute at a time,
    up to `most` seconds) instead of refused, and one already too bright for
    the shortest exposure raises TooBright."""
    seconds, waited = 0.01, 0.0
    for _ in range(200 if twilight else 8):
        mosaic, _ = cam.frame(seconds)
        level = float(np.median(mosaic[::8, ::8])) / WHITE
        print(f"  {seconds:.4f} s gives {level:.0%} of full scale", flush=True)
        if 0.3 <= level <= 0.5:
            return seconds
        if twilight and level > 0.5 and seconds <= SHORTEST:
            raise TooBright(f"{SHORTEST} s already fills {level:.0%} of the sensor")
        wanted = seconds * target / max(level, 1e-6)
        if twilight and (level < 0.005 or wanted > LONGEST):
            if waited >= most:
                raise interface.Refusal(
                    "NO_SKY",
                    f"The sky never grew bright enough for flats in {most / 60:.0f} minutes.")
            print("  the sky is still too dark for flats; waiting a minute", flush=True)
            sleep(60)
            waited += 60
            seconds = LONGEST if level >= 0.005 else 0.01
            continue
        if level < 0.005:
            raise interface.Refusal("NO_SKY", "Hardly any light is reaching the camera. Is the cap off?")
        seconds = float(np.clip(wanted, SHORTEST, LONGEST))
    return seconds


def sun_altitude(when=None):
    """The Sun's altitude at the site now, in degrees."""
    import sky
    return sky.sun_now(config.load()["site"], when)[0]


def _rain_due():
    import schedule
    return schedule.rain_due()


def wait_for_twilight(sleep=time.sleep, altitude=sun_altitude, wet=_rain_due):
    """Before dawn sky flats: wait, with the camera closed, for the Sun to
    reach TWILIGHT_SUN, so the cooler has settled by the time the sky is
    bright enough. Refuses once the Sun is up, and whenever rain is due
    while it waits, and again at the end (17 December 2026: the rain check
    was only made when the flats were queued, hours before)."""
    while True:
        why = wet()
        if why:
            raise interface.Refusal("CALIBRATION_REFUSED", f"No dawn flats: {why}. Cover the scope or bring it in.")
        sun = altitude()
        if sun > 0:
            raise interface.Refusal("CALIBRATION_REFUSED", f"The Sun is {sun:.0f}° up: too late for sky flats.")
        if sun >= TWILIGHT_SUN:
            return
        print(f"  the Sun is {-sun:.0f}° below the horizon; waiting for {-TWILIGHT_SUN:.0f}°", flush=True)
        sleep(300)


def save(path, data, **cards):
    path.parent.mkdir(exist_ok=True)
    fits.PrimaryHDU(data.astype(np.float32), fits.Header(cards)).writeto(path, overwrite=True)
    print(f"saved {path}")


LOWEST_BIAS = 10        # a bias reading under this, of 4095, is the black level at zero


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("kind", choices=["dark", "bias", "flat", "badpixels", "index"])
    ap.add_argument("--exposure", type=float, nargs="+", default=[2.0],
                    help="seconds, for darks; a cooled camera takes several in one cold session "
                         "(--exposure 4 16), then warms up gently")
    ap.add_argument("--gain", type=int, default=int(config.hardware().get("imaging", {}).get("gain") or 1500),
                    help="default [imaging] gain, the gain pictures are taken at; patrols name their own")
    ap.add_argument("--frames", type=int, default=20)
    ap.add_argument("--filters", nargs="+", metavar="F",
                    help="flats: one after another in these filters (at dawn the sky brightens, so B G R L)")
    ap.add_argument("--twilight", action="store_true",
                    help="flats: dawn sky flats with nothing over the tube; waits for the twilight")
    ap.add_argument("--tell", action="store_true",
                    help="send the outcome to the person's phone when done, kept or failed (the dawn flats)")
    ap.add_argument("--json", action="store_true", help="answer in JSON at the end")
    ap.add_argument("--for-flats", nargs="+", metavar="F",
                    help="darks: the flat-darks still missing for the flats the science would use in these filters, at each "
                         "flat's own settings, whatever config.toml says now")
    ap.add_argument("--for-frames", nargs="+", metavar="PATH",
                    help="darks: every dark these frames (files or folders) still need, their flats' darks too")
    args = ap.parse_args()
    if (args.for_flats or args.for_frames) and args.kind != "dark":
        ap.error("--for-flats and --for-frames go with dark")
    if args.kind == "index":
        return interface.main("calibrate", lambda: write_index(show=not args.json), args.json)
    return interface.main("calibrate", lambda: off_air(args), args.json)


def wanted(args):
    """The frames' headers whose darks are asked for, and which kinds: the
    frames themselves (--for-frames), or a frame through each filter with the
    light path in use (--for-flats)."""
    if args.for_frames:
        files = [f for p in map(Path, args.for_frames) for f in (sorted(p.rglob("*.fit*")) if p.is_dir() else [p])]
        heads = {}
        for f in files:
            with fits.open(f) as hdul:
                head = next((h.header for h in hdul if h.header.get("NAXIS")), {})
            if head.get("SET-TEMP") is not None:
                heads.setdefault(stacking.calibration_cards(head), head)
        if not heads:
            raise interface.Refusal("CALIBRATION_REFUSED", "No frame there says what temperature it was cooled to.")
        return list(heads.values()), ("dark", "flat-dark")
    train = config.hardware()["train"]["name"]
    return [{"INSTRUME": stacking.camera_from(), "TELESCOP": train, "FILTER": f} for f in args.for_flats], ("flat-dark",)


def owed(args):
    """The settings of each dark stacking.MatchedCalibration misses for them:
    what the science will look for is what is taken."""
    heads, kinds = wanted(args)
    out = {}
    for head in heads:
        found = stacking.MatchedCalibration(head.get("EXPTIME", 0), head.get("GAIN"), header=head)
        if "flat" not in found.masters:
            no_flat = f"No flat in {head.get('FILTER')} is kept for the {head.get('INSTRUME')} on {head.get('TELESCOP')}."
            if "dark" not in kinds:
                raise interface.Refusal("CALIBRATION_REFUSED", no_flat)
            print(no_flat, flush=True)
        for kind in kinds:
            if kind in found.needs:
                cards = found.needs[kind]
                out[tuple(sorted(cards.items()))] = cards
    return list(out.values())


def like_owed(args, settings):
    """The exposures and gain of the darks owed, and `settings` (the camera's,
    in this process only) made theirs; False when none is. 20 December 2026:
    the flats of 6 December were at offset 80 and -5 °C, config.toml since at
    50 and 0 °C, so darks taken by it would have matched none."""
    need = owed(args)
    if not need:
        print("Nothing is owed: every dark they need is kept.", flush=True)
        return False
    shared = {tuple(c.get(k) for k in ("GAIN", "OFFSET", "READSPD", "SET-TEMP")) for c in need}
    if len(shared) != 1 or None in next(iter(shared)):
        raise interface.Refusal("CALIBRATION_REFUSED", "Those darks do not share one set of settings (gain, offset, "
                                f"speed, temperature: {sorted(shared, key=str)}): ask for one set at a time.")
    gain, offset, speed, target = next(iter(shared))
    args.need = need
    args.gain, args.exposure = int(gain), [float(c["EXPTIME"]) for c in need]
    args.asked = {"offset": int(offset), "readout_speed": int(speed), "tec_target": float(target)}
    settings.update(args.asked)         # where no keeper can hold the camera, this process opens it at them
    print(f"darks owed: {args.exposure} s, gain {gain}, offset {offset}, speed {speed}, {target:g} °C", flush=True)
    return True


def plain(header):
    return {k: (v[0] if isinstance(v, tuple) else v) for k, v in header.items()}


def unfit(header, shape, like):
    """Why a frame may not go into a master, or None: every one is read out
    as `like` (the dark owed, else the run's first frame), and a cooled
    camera's is at its target."""
    import altair
    for key in stacking.DARK_CARDS + stacking.READ_CARDS:
        if like.get(key) is not None and not stacking.matches(header, like, (key,)):
            return f"{key} {header.get(key)}, not {like[key]}"
    size = (like.get("NAXIS2"), like.get("NAXIS1"))
    if None not in size and tuple(shape) != size:
        return f"{shape[1]}x{shape[0]} pixels, not {size[1]}x{size[0]}"
    target = header.get("SET-TEMP")
    if target is not None:
        at = header.get("CCD-TEMP")
        if at is None:
            return "the sensor's temperature was not read"
        if abs(float(at) - float(target)) > altair.TEC_READY:
            return f"the sensor at {at:g} °C, not {target:g}"
    return None


SHAPE_APART = 1.0      # counts: a dark whose 4 by 4 blocks differ from its run's by more than this, level apart, had light in it
LEVEL_JUMP = 12.0      # counts: the 183M's whole level jumps by 3 to 10 between long darks with the cap on (21 November
                       # 2026, docs/image-processing-spec.md), which changes no stack; further than this is not that


def apart(blocks):
    """Which of a run's darks do not belong with the rest, by the means of
    their 4 by 4 blocks (block_means). 20 December 2026: judged by level
    alone, 4 good 180 s darks of 12 were called lit, and two runs stopped for it."""
    blocks = np.array(blocks)
    levels = np.median(blocks, axis=1)
    shapes = blocks - levels[:, None]
    off = np.ptp(shapes - np.median(shapes, axis=0), axis=1)
    return [i for i in range(len(blocks)) if off[i] > SHAPE_APART or abs(levels[i] - np.median(levels)) > LEVEL_JUMP]


PARTIAL = "partial"     # each dark as it is taken, until its master is made
PARTIAL_S = 24 * 3600   # a run begun again within this takes them up
REJECTED = "rejected"   # the darks left out for their level, kept as evidence; no run reads them


def reject(paths, keep):
    """Saved darks moved out of any later run's reach."""
    where = keep.parent.parent / REJECTED / keep.name
    where.mkdir(parents=True, exist_ok=True)
    for path in paths:
        if path.exists():
            path.replace(where / path.name)


def level_of(mosaic):
    middle = float(np.median(mosaic[::8, ::8]))
    return float(np.mean(np.minimum(mosaic[::8, ::8], middle + 30)))


def taken_before(folder, like, now=None):
    """The darks a stopped run left in `folder`, (frame, header) each: whole
    (their checksum), recent, and fit beside `like`, this run's first frame.
    20 December 2026: five 180 s darks went with a stopped run."""
    out = []
    for path in sorted(folder.glob("*.fits")):
        try:
            if (now or time.time()) - path.stat().st_mtime > PARTIAL_S:
                continue
            with fits.open(path) as hdul:
                whole = hdul[0].verify_datasum() == 1 and hdul[0].verify_checksum() == 1
                data, header = np.array(hdul[0].data), dict(hdul[0].header)
        except (OSError, TypeError, ValueError):
            continue
        if whole and not unfit(header, data.shape, like):
            out.append((data, header, path))
    return out


def gather(cam, seconds, args, like=None, dark=True, say=print, keep=None):
    """`args.frames` frames, each fit to go in, the cards they share, and what
    was let in and what was not. A few unfit ones are taken again; more, or a
    dark that is lit, and no master is made. `keep`: where each dark is kept
    as it is taken, and a stopped run's are taken up from (taken_before)."""
    frames, levels, blocks, temps, refused, saved = [], [], [], [], [], []
    spare, header, reused = max(3, args.frames // 4), None, 0
    while len(frames) < args.frames:
        n = len(frames) + 1
        jobs.current().expect(seconds * 1.5 + 60, f"{seconds:g} s frame {n} of {args.frames}")
        mosaic, cards = cam.frame(seconds)
        cards = plain(cards)
        level = float(np.median(mosaic[::8, ::8]))
        if dark and level > 0.2 * WHITE:
            raise interface.Refusal("CALIBRATION_REFUSED", "Those frames are bright. Darks need the cap on.")
        why = unfit(cards, mosaic.shape, like or {})
        if why:
            refused.append(why)
            say(f"  {seconds:g} s frame left out: {why}", flush=True)
            if len(refused) > spare:
                raise interface.Refusal("CALIBRATION_REFUSED", f"{len(refused)} frames were not fit for a master "
                                        f"(the last: {why}), so none is made.")
            continue
        if header is None:
            header = cards
            like = like or {**cards, "NAXIS2": mosaic.shape[0], "NAXIS1": mosaic.shape[1]}
            if keep is not None:
                keep = keep / stacking.dark_stem(cards)
                for old, its, path in taken_before(keep, {**cards, **like})[:args.frames - 1]:
                    frames.append(old)
                    saved.append(path)
                    levels.append(level_of(old))
                    blocks.append(block_means(old))
                    if its.get("CCD-TEMP") is not None:
                        temps.append(float(its["CCD-TEMP"]))
                reused = len(frames)
                if reused:
                    say(f"  {reused} {seconds:g} s darks taken up from a run that stopped", flush=True)
        frames.append(mosaic)
        levels.append(level_of(mosaic))
        blocks.append(block_means(mosaic))
        if keep is not None:
            keep.mkdir(parents=True, exist_ok=True)
            saved.append(keep / f"{time.time_ns()}.fits")
            fits.PrimaryHDU(mosaic, fits.Header(cards)).writeto(saved[-1], checksum=True)
        if cards.get("CCD-TEMP") is not None:
            temps.append(float(cards["CCD-TEMP"]))
        say(f"  {seconds:g} s frame {len(frames)} of {args.frames}  (level {levels[-1]:.2f}"
            + (f", {temps[-1]:g} °C)" if temps else ")"), flush=True)
        if dark and len(frames) == args.frames:
            for i in reversed(apart(blocks)):
                why = f"its background is not the run's (level {levels[i]:.2f}, the run's {np.median(levels):.2f})"
                refused.append(why)
                say(f"  {seconds:g} s frame left out: {why}; taken again", flush=True)
                del frames[i], levels[i], blocks[i]
                if keep is not None:
                    reject([saved.pop(i)], keep)
            if len(refused) > spare:
                if keep is not None:
                    reject(saved, keep)     # a set that does not agree is no store of good darks
                raise interface.Refusal("CALIBRATION_REFUSED", f"{len(refused)} frames were not fit for a master "
                                        f"(the last: {refused[-1]}), so none is made.")
    kept = {"NFRAMES": len(frames), "NREFUSED": len(refused), "NREUSED": reused, "LEVMIN": round(min(levels), 2),
            "LEVMAX": round(max(levels), 2)}
    if temps:
        kept.update(TEMPMIN=min(temps), TEMPMAX=max(temps))
    return frames, header, kept


def evenness(dark):
    """How much a dark's background differs across it: the range of its 4 by 4
    blocks' means, hot pixels held down. Light getting in shows here first."""
    means = block_means(dark)
    return round(max(means) - min(means), 3)


def block_means(dark):
    """The means of a dark's 4 by 4 blocks, hot pixels held down."""
    top = float(np.median(dark)) + 30
    rows, cols = dark.shape
    return [float(np.mean(np.minimum(dark[i * rows // 4:(i + 1) * rows // 4, k * cols // 4:(k + 1) * cols // 4], top)))
            for i in range(4) for k in range(4)]


def off_air(args):
    """Calibration frames are never streamed (testmode.py)."""
    import activity
    asked = getattr(args, "for_flats", None) or getattr(args, "for_frames", None)
    if asked:
        import altair
        import camera
        import camerainfo
        if not like_owed(args, (camerainfo if camera.BACKEND == "ekos" else altair).SETTINGS["camera"]):
            return {"kind": "dark", "files": []}
    steps = ([f"{e:g} s darks" for e in args.exposure] if args.kind == "dark"
             else list(args.filters or []) if args.kind == "flat" else None)
    if args.kind == "flat":
        # Flats at star focus, or their dust rings miss the frames': on 17
        # December 2026 the night ended at the LED's focus and the dawn flats
        # would have been taken there. Only the focuser moves.
        import focus
        focus.ready_for_stars()
    with testmode.during(f"{args.kind} frames"), activity.job(f"calibrate-{args.kind}", steps=steps):
        result = indexed(args)
    if asked:
        # The proof is the matcher finding them, not the files being there.
        left = owed(args)
        if left:
            raise interface.Refusal("CALIBRATION_REFUSED", f"The darks were taken and these are still not matched: {left}")
        print("Every dark they need is now kept and matched.", flush=True)
    return result


def indexed(args):
    """Make masters, then bring the index up to date, even after a run that
    stopped part way with some kept. A failed index never fails the run."""
    try:
        return told(args) if args.tell else run(args)
    finally:
        try:
            write_index()
        except Exception as problem:
            print(f"calibration index not updated: {problem}")


def _kept(folder):
    """The newest version of each master in a folder: (path, header, versions)."""
    groups = {}
    for path in folder.glob("*.fits"):
        stem, _, tail = path.stem.rpartition("-v")
        key, number = (stem, int(tail)) if stem and tail.isdigit() else (path.stem, 0)
        groups.setdefault(key, []).append((number, path))
    return [(max(found)[1], fits.getheader(max(found)[1]), len(found)) for _, found in sorted(groups.items())]


def _day(path):
    return time.strftime("%d %b %Y", time.gmtime(path.stat().st_mtime))


OWED = "calibration/owed.json"


def unmatched(header):
    """The settings of the dark a kept flat still needs, or None: asked of the
    matcher the science uses, the flat taken as the frame."""
    found = stacking.MatchedCalibration(header.get("EXPTIME", 0), header.get("GAIN"), header=header)
    need = found.needs.get("dark")
    if need and float(header.get("EXPTIME") or 99) < stacking.SHORT_FLAT_S:
        folder = next((stacking.config.DATA / c / "calibration" for c in (header.get("INSTRUME"),) if c), None)
        if folder and folder.is_dir() and found._offset_dark(folder, dict(header)) is not None:
            return None            # a short dark at its settings stands in as its bias (stacking._offset_dark)
    return need


def _index_section(name, folder, owing=None):
    kept = _kept(folder)
    darks = sorted((k for k in kept if k[0].name.startswith("dark")), key=lambda k: float(k[1].get("EXPTIME", 0)))
    flats = sorted((k for k in kept if k[0].name.startswith("flat")),
                   key=lambda k: (str(k[1].get("TELESCOP")), str(k[1].get("FILTER"))))
    lines = [f"## {name}", "", f"{len(darks)} darks and {len(flats)} flats, in `{folder.name}/` of `{folder.parent.name}`.",
             "", "### Darks", "", "| Exposure | Gain | Offset | Speed | Set temp | Frames | Made | Versions |",
             "|---:|---:|---:|---:|---:|---:|---|---:|"]
    for path, h, count in darks:
        lines.append(f"| {float(h.get('EXPTIME', 0)):g} s | {h.get('GAIN', '?')} | {h.get('OFFSET', '?')} | "
                     f"{h.get('READSPD', '?')} | {h.get('SET-TEMP', '?')} | {h.get('NFRAMES', '?')} | {_day(path)} | {count} |")
    lines += ["", "### Flats", "", "| Filter | Light path | Exposure | Frames | Made | Versions | Its flat-dark |",
              "|---|---|---:|---:|---|---:|---|"]
    for path, h, count in flats:
        need = unmatched(h) if "SET-TEMP" in h else None
        if need and owing is not None:
            owing.append({"camera": name, "train": h.get("TELESCOP"), "filter": h.get("FILTER"), "dark": need})
        lines.append(f"| {h.get('FILTER', 'any')} | {h.get('TELESCOP', '?')} | {float(h.get('EXPTIME', 0)):g} s | "
                     f"{h.get('NFRAMES', '?')} | {_day(path)} | {count} | "
                     f"{('MISSING' if need else 'yes') if 'SET-TEMP' in h else 'not used'} |")
    bad = [k for k in kept if k[0].name.startswith("badpixels")]
    if bad:
        lines += ["", f"Bad-pixel map: {bad[0][1].get('NBAD', '?')} pixels, made {_day(bad[0][0])}."]
    return lines + [""]


def write_index(show=False):
    """calibration/INDEX.md: every camera's newest masters, to read before
    asking for more. Uses no camera."""
    root = config.DATA / "calibration"
    root.mkdir(parents=True, exist_ok=True)
    folders = sorted(p for p in config.DATA.glob("*/calibration") if p.is_dir() and p != root)
    lines = ["# Darks and flats kept", "", f"Written {time.strftime('%d %b %Y %H:%M', time.gmtime())} UT by "
             "`./ty calibrate index`, and after every calibration run. The newest version of each is the one used.",
             "Individual frames are not kept. Each dark's level is in the run's log (`cache/schedule-darks-*.log`).", ""]
    darks = flats = 0
    began, owing = time.time(), []
    for folder in folders:
        lines += _index_section(folder.parent.name, folder, owing)
    if any(root.glob("*.fits")):
        lines += _index_section("183C (the original calibration folder)", root)
    for folder in [*folders, root]:
        for path, _, _ in _kept(folder):
            darks += path.name.startswith("dark")
            flats += path.name.startswith("flat")
    path = root / "INDEX.md"
    path.write_text("\n".join(lines))
    import records
    records.write(config.DATA / OWED, {"at": began, "owed": owing})      # what jobs.calibration_owed says
    if show:
        print("\n".join(lines))
    return {"kind": "index", "file": str(path), "darks": darks, "flats": flats}


def told(args, send=None):
    """run(), with its outcome sent to the person's phone: the dawn flats run
    with nobody watching, and a start is not a result."""
    import notify
    send = send or notify.send
    try:
        result = run(args)
    except BaseException as problem:
        send(f"Dawn flats: none kept. {problem or problem.__class__.__name__}")
        raise
    if args.kind == "flat":
        bands = result.get("filters", [])
        missing = [b for b in (args.filters or []) if b not in bands]
        # In full: a flat-dark is matched on the flat's exact exposure, and the
        # rounded 1.77677 for 1.776766... was refused (21 November 2026).
        exposures = " ".join(repr(float(s)) for s in sorted(set(result.get("exposures", []))))
        send(f"Dawn flats kept in {', '.join(bands)}"
             + (f"; none in {', '.join(missing)} (the sky grew too bright)" if missing else "")
             + ". They are used once their flat-darks exist: "
             f"cap on, ./ty calibrate dark --exposure {exposures} --gain {args.gain}")
    return result


MATCHED_HOT = 8.0      # a pixel this many robust spreads above a dark's median is a bad (hot) pixel


def matched_cards(header, camera):
    """What a matched master is filed and chosen by, from a frame it was made of."""
    cards = {k: header[k] for k in stacking.DARK_CARDS + stacking.READ_CARDS if k in header}
    cards.update(INSTRUME=camera, **{k: header[k] for k in ("TELESCOP", "FILTER", "FILTPOS", "CCD-TEMP")
                                      if k in header})
    return {k: (v[0] if isinstance(v, tuple) else v) for k, v in cards.items()}


def bad_pixels(dark, hot=MATCHED_HOT):
    """A bad-pixel map from a dark: the pixels far above the rest."""
    middle = float(np.median(dark))
    spread = 1.4826 * float(np.median(np.abs(dark - middle))) + 1e-6
    return (dark > middle + hot * spread).astype(np.uint8)


def run_matched(args, camera):
    """Masters for a camera whose darks are matched, never scaled (the cooled
    183M): each kept as a new version (never overwriting one), filed by
    everything it is matched on. A cooled camera's darks need no sky: make
    them with the cap on, indoors or on a cloudy night, never in a clear
    window. A flat is kept raw; its flat-dark is a dark at the flat's
    exposure (./ty calibrate dark --exposure S), taken off when it is used."""
    folder = stacking.library(camera)
    if args.kind == "bias":
        raise interface.Refusal(
            "CALIBRATION_REFUSED",
            f"The {camera}'s darks are matched to each exposure and carry the offset with them: "
            "it takes no bias. Make darks (and flat-darks) instead.")
    if args.kind == "badpixels":
        darks = [p for p in folder.glob("dark-*-v*.fits")]
        if not darks:
            raise interface.Refusal(
                "CALIBRATION_REFUSED",
                f"No darks for the {camera} yet: ./ty calibrate dark --exposure S --gain G first.")
        longest = max(darks, key=lambda p: (float(fits.getheader(p).get("EXPTIME", 0)), p.stat().st_mtime))
        mask = bad_pixels(fits.getdata(longest).astype(np.float32))
        path = stacking.keep_master(folder, "badpixels", mask, {"INSTRUME": camera, "SOURCE": longest.name,
                                                                "NBAD": int(mask.sum())})
        print(f"saved {path}: {int(mask.sum())} bad pixels, from {longest.name}")
        return {"kind": "badpixels", "file": str(path), "bad": int(mask.sum())}
    if args.kind == "flat" and getattr(args, "twilight", False):
        jobs.current().expect(12 * 3600, "waiting for the Sun to reach the flats' twilight")
        wait_for_twilight()
    import keeper
    import shoot
    with keeper.session(**(getattr(args, "asked", None) or {})), Camera(gain=args.gain) as cam:
        settle = getattr(cam, "settle", None)
        if settle:
            settle(say=print)            # at the cooler's target, as the lights will be
        if args.kind == "dark":
            # 4 November 2026: one exposure a run meant closing the camera
            # between the 4 s and 16 s darks, which turns the cooler off with
            # no warm-up. Every exposure is taken in the one cold session.
            try:
                paths = []
                job = jobs.current()
                for k, seconds in enumerate(args.exposure, 1):
                    job.step(k, f"{seconds:g} s darks")
                    like = next((c for c in getattr(args, "need", None) or []
                                 if abs(float(c["EXPTIME"]) - seconds) <= 1e-6), None)
                    frames, header, kept = gather(cam, seconds, args, like, keep=folder / PARTIAL)
                    cards = matched_cards(header, camera)
                    made = master(frames)
                    kept["EVENNESS"] = evenness(made)
                    path = stacking.keep_master(folder, stacking.dark_stem(cards), made, dict(cards, **kept))
                    print(f"  {kept}", flush=True)
                    print(f"saved {path}", flush=True)
                    shutil.rmtree(folder / PARTIAL / stacking.dark_stem(cards), ignore_errors=True)     # in the master now
                    paths.append(str(path))
            finally:
                shoot.warm(cam)     # only where no keeper can hold it: a session is left cold
            return {"kind": "dark", "frames": args.frames, "gain": args.gain, "exposures": args.exposure,
                    "files": paths}
        else:
            # 5 November 2026: no dawn flats were taken after the 183M's
            # first night, and the camera was packed away before any could
            # be. Every filter in one cold session, then the warm-up (a flat
            # used to close the camera cold, which stops the cooler at once).
            kept, exposures, bands = [], [], []
            try:
                for k, band in enumerate(getattr(args, "filters", None) or [None], 1):
                    jobs.current().step(k, band or "the filter in place")
                    jobs.current().expect(10 * 60, f"flats in {band or 'the filter in place'}")
                    try:
                        found = flat_in(cam, camera, folder, args, band)
                    except TooBright as problem:
                        print(f"  no flat in {band}: {problem}; the sky is too bright now", flush=True)
                        break
                    kept.append(found["file"])
                    exposures.append(found["exposure"])
                    bands.append(band or "the filter in place")
            finally:
                shoot.warm(cam)     # only where no keeper can hold it: a session is left cold
            if not kept:
                raise interface.Refusal("NO_USABLE_FRAMES", "No flat was kept.")
            print("Their flat-darks: with the cap on, ./ty calibrate dark --exposure "
                  + " ".join(repr(float(s)) for s in sorted(set(exposures))) + f" --gain {args.gain}")
            return {"kind": "flat", "frames": args.frames, "gain": args.gain, "files": kept,
                    "exposures": exposures, "filters": bands}
    print(f"saved {path}")
    return {"kind": args.kind, "frames": args.frames, "gain": args.gain, "file": str(path)}


def flat_in(cam, camera, folder, args, band=None):
    """One matched flat in filter `band` (None: whatever is in the light path)."""
    import sxwheel
    if band:
        import filters
        # As the lights were taken: LRGB are parfocal and the focus is left as it is.
        filters.change(band, say=lambda line: print(f"  {line}", flush=True), as_is=True)
    seconds = flat_exposure(cam, twilight=getattr(args, "twilight", False))
    frames, header, kept = gather(cam, seconds, args, dark=False)
    if config.hardware()["train"].get("filterwheel"):
        found = sxwheel.confirmed()
        if found is None:
            raise interface.Refusal(
                "CALIBRATION_REFUSED",
                "The filter wheel confirmed no position: no flat is kept without its filter.")
        sxwheel.cards(header, found)
    cards = matched_cards(header, camera)
    cards.setdefault("TELESCOP", config.hardware()["train"]["name"])
    cards["EXPTIME"] = seconds
    path = stacking.keep_master(folder, stacking.flat_stem(cards), master(frames), dict(cards, **kept))
    print(f"saved {path} ({band or 'the filter in place'}, {seconds:g} s)", flush=True)
    return {"file": str(path), "exposure": seconds}


def run(args):
    if not config.DEMO:
        return taken(args)
    # The pretend camera's cap goes on for darks and bias, and an even light over it for flats, and comes off after.
    import simulator
    simulator.set_sky(cap=args.kind in ("dark", "bias"), panel=args.kind == "flat")
    try:
        return taken(args)
    finally:
        simulator.set_sky(cap=False, panel=False)


def taken(args):
    camera = config.camera_name()
    if stacking.dark_method(camera) == "matched":
        return run_matched(args, camera)
    if args.kind == "badpixels":
        raise interface.Refusal(
            "CALIBRATION_REFUSED",
            "The 183C's hot pixels are taken out by its scaled dark and the stack's own cleaning: "
            "a bad-pixel map is for a camera with matched darks.")
    if len(args.exposure) > 1:
        raise interface.Refusal(
            "CALIBRATION_REFUSED",
            "Several exposures in one run are for a cooled camera's matched darks: "
            "take this camera's darks one exposure at a time.")
    args.exposure = args.exposure[0]
    with Camera(gain=args.gain) as cam:
        if args.kind == "dark":
            frames = capture(cam, args.exposure, args.frames, "dark")
            if np.median(frames[0][::8, ::8]) > 0.2 * WHITE:
                raise interface.Refusal("CALIBRATION_REFUSED", "Those frames are bright. Darks need the cap on.")
            save(stacking.master_path("dark", args.exposure, args.gain), master(frames),
                 EXPTIME=args.exposure, GAIN=args.gain, NFRAMES=args.frames)
        elif args.kind == "bias":
            frames = capture(cam, 0.001, args.frames, "bias")
            level = float(np.median(frames[0][::8, ::8]))
            if level < LOWEST_BIAS:
                # 18 October 2026: the offset was 0 and a bias read 1, so the
                # sky's grain was cut off at zero and the sky measured negative.
                raise interface.Refusal(
                    "CALIBRATION_REFUSED",
                    f"That bias reads {level:.0f} with the cap on: the black level is at zero and "
                    "faint signal is cut off. Raise the camera's offset in the settings (46 on the "
                    "Altair 183C) and take the bias again.")
            save(stacking.master_path("bias", gain=args.gain), master(frames),
                 GAIN=args.gain, NFRAMES=args.frames)
        else:
            seconds = flat_exposure(cam)
            flat = master(capture(cam, seconds, args.frames, "flat"))
            bias_path = stacking.master_path("bias", gain=args.gain)
            if bias_path.exists():
                flat -= fits.getdata(bias_path)
            else:
                print("No bias for this gain; the flat will be slightly weak. "
                      f"Run: ./ty calibrate bias --gain {args.gain}")
            save(stacking.master_path("flat"), normalise_flat(flat),
                 EXPTIME=seconds, GAIN=args.gain, NFRAMES=args.frames, SETUP=stacking.setup_name())
            print(f"This flat is filed under the camera setup \"{stacking.setup_name()}\". If "
                  "you rotate or remove the camera, change 'setup' under [camera] in "
                  "config.toml and take a new one.")
    return {"kind": args.kind, "frames": args.frames, "gain": args.gain}


if __name__ == "__main__":
    main()
