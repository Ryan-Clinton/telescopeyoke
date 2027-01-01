#!/usr/bin/env python3
"""Make the best picture possible from a session's saved raw frames.

    ./ty restack M27                    the newest M27 session
    ./ty restack frames/M27/20261003-231500
    ./ty restack M27 --keep 0.8         use only the best 80% of the good frames
    ./ty restack M27 --profile          also report where the time went
    ./ty restack M27 --all              every M27 session as one picture
    ./ty restack frames/M27/A frames/M27/B    these sessions as one picture
    ./ty restack M31 --all --on desktop do the work on the desktop and bring the picture back

shoot.py stacks as it goes so there is something to watch. This goes back
over every raw frame with the whole session known: it measures them all
quickly, drops the poor ones, prepares the rest in full and lines them up on
the sharpest frame, weights the better frames more, and averages with
outliers (satellites, aircraft, cosmic rays) clipped out. Then it removes the
sky gradient and writes a finished picture. A picture of one star among many
(Tabby's star, an exoplanet's host, a followed transient) has that star
marked and named, placed by plate solving the stack; a galaxy, nebula or
cluster is left as it is. The frame-by-frame work is shared between the
processor's cores.

Several sessions, from one night or many, can go into one picture, written
to frames/NAME/combined/. They may differ in exposure length but not in
gain, and the camera must not have been turned in the focuser between
them: frames that will not line up on the reference are left out. Frames
taken after the mount has swung to the other side of the meridian come out
upside down and are turned back automatically.
"""
import argparse
import json
import time
from pathlib import Path

import activity
import config

import numpy as np
from PIL import Image

import interface
import jobs
import records
import process
import stacking

ROOT = config.ROOT
SHORT_STACK = (5, 40)   # frames: a stack this short is clipped about its median
COMBINED = "combined"   # folder under frames/NAME/ for a picture made from several sessions
MIN_MATCHED = stacking.LINED_UP   # stars a frame must share with the reference to count as lined up


def find_session(name):
    path = Path(name)
    if path.is_dir():
        return path
    if len(path.parts) == 2 and not path.is_absolute() and (inside := config.DATA / "frames" / path).is_dir():
        return inside               # "M31/20261231-015238", as a night's results name it
    sessions = all_sessions(name)
    if not sessions:
        raise interface.Refusal("NO_SESSION", f"No saved session for {name}. shoot.py keeps "
                                f"raw frames in frames/{name}/<date-time>/.")
    return sessions[-1]


def all_sessions(name):
    """Every saved session of an object, oldest first."""
    folder = config.DATA / "frames" / stacking.folder_name(name)
    return sorted(p for p in folder.glob("*/") if not p.name.startswith(COMBINED) and any(p.glob("light-*.fits")))


def select(frames, keep=0.85):
    """Frames worth stacking, best first: the ones that pass the checks
    against the session as a whole, then the best `keep` fraction of those."""
    usable = [f for f in frames if f["stars"] >= 8]
    if not usable:
        return []
    # Judge against the better half of the session, not its average: a
    # session that was half cloud should not set a cloudy standard.
    standard = stacking.baseline(usable)
    passed = [f for f in usable if stacking.judge(f, standard)[0]]
    # Sharp, round, with plenty of stars.
    passed.sort(key=lambda f: f["fwhm"] / max(f["roundness"], 0.1))
    return passed[:max(1, round(len(passed) * keep))]


def _field(session):
    """The field a session or sessions are of, for saying what is happening."""
    first = session[0] if isinstance(session, (list, tuple)) else session
    return Path(first).parent.name


def collect(sessions, say):
    """(raw frames, each one's exposure, the gain, each session's calibration
    and header) of the sessions, refused if they cannot go into one picture."""
    lights, exposures, gains, calibrations = [], [], set(), []
    for one in sessions:
        taken = sorted(one.glob("light-*.fits"))
        found = stacking.one_setting(stacking.on_target(taken, say), say)
        if taken and not found:
            raise interface.Refusal("NO_SESSION", f"None of the {len(taken)} frames in {one} can be stacked: the cooled sensor was off "
                                    "its target, or its temperature could not be read, so no dark fits them. Nothing is wrong with the stacking.")
        if not found:
            raise interface.Refusal("NO_SESSION", f"No raw frames in {one}.")
        _, header = stacking.load_light(found[0])
        seconds, gain = float(header.get("EXPTIME", 0)), int(float(header.get("GAIN", 0)))
        calibration = stacking.Calibration(seconds, gain, header)
        calibrations.append((calibration, header))
        say(f"{one}: {len(found)} raw frames, {seconds:g} s at gain {gain}; "
            f"calibration: {calibration.describe()}")
        lights += found
        exposures += [seconds] * len(found)
        gains.add(gain)
    stacking.same_camera(lights)
    if len(gains) > 1:
        raise interface.Refusal("INVALID_REQUEST", "These sessions were taken at different gains "
                                f"({sorted(gains)}); they cannot go into one picture.")
    return lights, exposures, gain, calibrations


def measure(pool, lights, exposures, gain, scales, several, timings):
    """Every frame's quality, measured cheaply: is it worth stacking?"""
    frames = []
    measured = pool.map(stacking.measure_file, [str(p) for p in lights],
                        exposures, [gain] * len(lights))
    for (q, spent), path, seconds, scale in zip(measured, lights, exposures, scales):
        for key in ("flux", "background", "noise"):
            if q.get(key) is not None:
                q[key] *= scale
        q.update(path=str(path), exposure=seconds, scale=scale)
        if several:
            q["file"] = f"{path.parent.name}/{path.name}"
        frames.append(q)
        timings.add(spent)
    return frames


def choose(frames, keep, say):
    """The frames to stack, best first, or a refusal when none will do."""
    chosen = select(frames, keep)
    if not chosen:
        raise interface.Refusal("NO_USABLE_FRAMES", "No frame had enough stars to stack.")
    best = chosen[0]
    say(f"{len(chosen)} of {len(frames)} frames kept; best FWHM {best['fwhm']:.1f}, "
        f"typical {np.median([f['fwhm'] for f in chosen]):.1f}")
    return chosen


def map_defects(pool, chosen, gain, session, say):
    """(the sensor's defects found from the frames, the file they are kept in
    while the workers need it), or (None, None)."""
    # Defects the dark missed, from the frames themselves: cleaning
    # them frame by frame cut star cores (24 November 2026).
    found = stacking.defect_map(pool, [f["path"] for f in chosen], [f["exposure"] for f in chosen], gain)
    defects = None
    if found is not None:
        defects = str(session / "defects.npy")
        np.save(defects, found)
        say(f"{int(found[..., 0].sum())} sensor defects mapped from the frames")
    return found, defects


def prepare_best(best, gain, found):
    """(the sharpest frame in full, its brightness, its header)."""
    mosaic, header = stacking.load_light(Path(best["path"]))
    rgb = stacking.prepare(mosaic, stacking.Calibration(best["exposure"], gain, header),
                           mono=stacking.is_mono(header), defects=found)
    lum = rgb.sum(axis=2)
    return rgb, lum, header


def make_reference(lum, chosen, say):
    """What every frame is lined up on: the sharpest, framed where most sat."""
    best = chosen[0]
    reference = {"square": stacking.centre_square(lum), "stars": stacking.find_stars(lum)}
    # Line up on the sharpest frame, but frame the picture where most of
    # the frames sat: the sharpest may be one that had drifted.
    moved = stacking.framing([f.get("spots", []) for f in chosen], best.get("spots", []))
    if moved is not None:
        reference["stars"] = reference["stars"].copy()
        reference["stars"][:, :2] += moved
        reference["moved"] = (float(moved[0]), float(moved[1]))
        say(f"framed where most frames sat, {np.hypot(*moved):.0f} pixels from the sharpest")
    return reference


def register(pool, chosen, gain, reference, work, shape, defects, workers, timings, job):
    """Line the frames up into the shared file. How each lined up is written
    into it; returns the star residuals."""
    n = len(chosen)
    job.step(2, f"registering {n} frames")
    job.expect(n * 30 / max(workers, 1) + 300, f"registering {n} frames")
    results = pool.map(stacking.register_file, [f["path"] for f in chosen],
                       [f["exposure"] for f in chosen], [gain] * n, [reference] * n,
                       [str(work)] * n, range(n), [shape] * n, [f["scale"] for f in chosen],
                       [defects] * n)
    residuals = []
    for f, (info, spent) in zip(chosen, results):
        f.update(info)
        timings.add(spent)
        if info["residual"] is not None:
            residuals.append(info["residual"])
    return residuals


def weigh(chosen, several, say):
    """(each frame's weight, 0 if it did not line up; which those were)."""
    best, n = chosen[0], len(chosen)
    weights = [stacking.weight(f, best) for f in chosen]
    # A frame that found too few of the reference's stars has not lined
    # up (it drifted out of the field, cloud took its stars, the camera
    # was turned, or it is a different field), in one session or
    # several: its place is a guess and it would only smear the picture.
    turned = sum(f["flipped"] for f in chosen)
    if turned:
        say(f"{turned} frames were taken on the other side of the meridian and "
            "were turned the right way up")
    # Or matched enough stars but left them far from where they should be, which
    # chance can do, or whose fit was never measured: as colour.py's fits_well.
    lost = [i for i, f in enumerate(chosen) if not stacking.lined_up(f["matched"])
            or f.get("residual") is None or f["residual"] > stacking.FLIP_RESIDUAL]
    for i in lost:
        weights[i] = 0.0
        chosen[i]["left_out"] = (f"would not line up on the reference ({chosen[i]['matched']} stars matched, "
                                 f"residual {chosen[i].get('residual')})")
    if lost:
        say(f"{len(lost)} frames would not line up on the reference and were left out "
            "(their raw files are kept)")
    if several and len(lost) == n - 1 and n > 1:
        say("Nothing from the other sessions lined up: was the camera turned?")
    return weights, lost


def average(work, dtype, shape, weights, timings, job):
    """The weighted average, in two passes: the second leaves out what strays."""
    n, plane = shape[0], shape[1:]
    registered = np.memmap(work, dtype=dtype, mode="r", shape=shape)
    with timings.phase("stack"):
        job.step(3, f"stacking {sum(1 for w in weights if w)} frames, two passes")
        job.expect(n * 10 + 300, f"stacking {n} frames")
        first = stacking.Stack(plane, after=10 ** 9)   # no clipping yet
        for i in range(n):
            if weights[i]:
                first.add(registered[i].astype(np.float32), weights[i])
            if i % 25 == 24:
                job.reading(f"first pass: {i + 1} of {n} frames")
        # Now that the average and its spread are known, leave out
        # whatever strays too far from them.
        final = stacking.Stack(plane)
        used = [bool(w) for w in weights]
        final.reference = (stacking.robust_reference(registered, n, used)
                           if SHORT_STACK[0] <= sum(used) <= SHORT_STACK[1] else (first.mean(), first.spread()))
        for i in range(n):
            if weights[i]:
                final.add(registered[i].astype(np.float32), weights[i])
            if i % 25 == 24:
                job.reading(f"second pass, clipping: {i + 1} of {n} frames")
    return final


def trim(final):
    """(the stack without the edges only some frames reached, how much went)."""
    stacked = final.result()
    # Trim the edges that only some of the frames reached.
    rows, cols = final.covered()
    trimmed = stacked.shape[0] - (rows.stop - rows.start), stacked.shape[1] - (cols.stop - cols.start)
    stacked = stacked[rows, cols]
    if stacked.shape[2] == 1:
        stacked = np.repeat(stacked, 3, axis=2)   # written as a mono stack always is: three equal planes
    return stacked, trimmed


def calibration_of(chosen, calibrations, say):
    """(header cards, whether calibrated, masters missing, the calibrations
    used) for the stack of these frames."""
    # Which masters went in, and whether the stack is calibrated: a matched
    # camera's (the 183M's) stack with any master missing is labelled
    # uncalibrated, a quick look that never enters science or a search.
    # Judged from every set of settings among the frames that went into the
    # stack, as the workers calibrated them, not each session's first frame.
    used = {}
    for f in chosen:
        head = stacking.fits.getheader(f["path"], 1)
        key = stacking.worker_cards(head)
        if key not in used:
            used[key] = (stacking._calibration(float(head.get("EXPTIME", 0)), int(float(head.get("GAIN", 0))), key),
                         head)
    calibrations = list(used.values()) or calibrations
    missing = [m for c, _ in calibrations for m in getattr(c, "missing", ())]
    calibrated = not missing
    cards = stacking.stack_cards(calibrations[0][0], calibrations[0][1])
    cards["TY_CALIB"] = calibrated
    if missing:
        cards["TY_MISS"] = "; ".join(dict.fromkeys(missing))[:68]
        say(f"UNCALIBRATED stack, for a quick look only (missing {'; '.join(dict.fromkeys(missing))}): "
            "it never enters a search, photometry or a depth measurement")
    return cards, calibrated, missing, calibrations


@activity.during("Quality pass", lambda a: f"{_field(a['session'])}: restacking every frame, keeping the best")
def run(session, keep=0.85, say=print, workers=None, profile=False):
    """Stack one session, or a list of sessions into one picture. One at a time for a folder: a run is stacked by itself as it ends, and two at once
    share registered.dat, so that one stopped and the other kept a black picture as its stack (31 December 2026, asked for from a chat)."""
    first = Path(session[0] if isinstance(session, (list, tuple)) else session)
    several = isinstance(session, (list, tuple)) and len(session) > 1
    if not several and (first / "registered.dat").exists():
        say("Another stack of this run is going: this one waits for it.")
    with records.locked(first.parent / COMBINED if several else first / "restack"):
        return stack(session, keep, say, workers, profile)


def stack(session, keep, say, workers, profile):
    """run()'s work, with the folder to itself."""
    sessions = [Path(s) for s in session] if isinstance(session, (list, tuple)) else [Path(session)]
    several = len(sessions) > 1
    began = time.perf_counter()
    timings = stacking.Timings()
    workers = workers or stacking.cores()
    lights, exposures, gain, calibrations = collect(sessions, say)
    # Frames of other lengths are scaled to the first session's, so a 4 s
    # frame and a 2 s frame of the same star agree before they are averaged.
    exposure = exposures[0]
    scales = [exposure / e if e else 1.0 for e in exposures]
    # One filter's sessions combined go to combined-FILTER (5 November 2026: a
    # mono camera's L and R combinations in the one folder overwrote each other).
    bands = {str(h.get("FILTER")) for _, h in calibrations if h.get("FILTER")}
    folder = COMBINED + (f"-{bands.pop()}" if len(bands) == 1 else "")
    session = sessions[0].parent / folder if several else sessions[0]
    session.mkdir(exist_ok=True)
    say(f"{len(lights)} frames in all; {workers} workers")
    job = jobs.current()
    job.progress["steps"], job.progress["of"] = ["measuring", "registering", "stacking", "saving"], 4
    job.step(1, f"measuring {len(lights)} frames")
    job.expect(len(lights) * 20 / max(workers, 1) + 300, f"measuring {len(lights)} frames")

    work = session / "registered.dat"
    with stacking.worker_pool(workers) as pool:
        frames = measure(pool, lights, exposures, gain, scales, several, timings)
        chosen = choose(frames, keep, say)
        # Second pass, the kept frames only, in full: line everything up on
        # the sharpest frame. The results go into one file shared between the
        # workers, so memory holds a frame per worker and not the whole run.
        with timings.phase("map the sensor's defects"):
            found, defects = map_defects(pool, chosen, gain, session, say)
        with timings.phase("calibrate and clean"):
            rgb, lum, header = prepare_best(chosen[0], gain, found)
        reference = make_reference(lum, chosen, say)
        for f in frames:
            f.pop("spots", None)    # not worth keeping in the session's record
        # A mono frame's three planes are the same: one is kept, at float32.
        mono = stacking.is_mono(header)
        plane = (*rgb.shape[:2], 1 if mono else rgb.shape[2])
        shape = (len(chosen), *plane)
        dtype = stacking.store_dtype(shape)
        np.memmap(work, dtype=dtype, mode="w+", shape=shape).flush()
        try:
            residuals = register(pool, chosen, gain, reference, work, shape, defects, workers, timings, job)
            weights, lost = weigh(chosen, several, say)
            final = average(work, dtype, shape, weights, timings, job)
        finally:
            work.unlink(missing_ok=True)
            if defects:
                Path(defects).unlink(missing_ok=True)   # 15 MB a session; its count is in the log

    if not np.any(final):
        raise interface.Refusal("INTERNAL_ERROR", "The stack came out empty, so it was not kept. The frames are as they were: stack them again.")
    job.step(4, "saving the stack and its picture")
    job.expect(600, "saving the stack and its picture")
    chosen = [f for f, w in zip(chosen, weights) if w]
    total = sum(f["exposure"] for f in chosen)
    stacked, trimmed = trim(final)
    stack_file = session / "final.fits"
    cards, calibrated, missing, calibrations = calibration_of(chosen, calibrations, say)
    with timings.phase("finish the picture"):
        stacking.write_stack(stack_file, stacked,
                             {"EXPTIME": total, "NFRAMES": len(chosen), "GAIN": gain, **cards})
        name = session.parent.name
        image = Image.fromarray(process.process(stacked, background=process.sky_for(name)))
        image = process.mark(image, stacked, name, say)
        (config.DATA / "web").mkdir(exist_ok=True)
        image.save(session / "final.jpg", quality=93)
        image.save(config.DATA / "web" / f"{name}-final.jpg", quality=93)
    records.write(session / "restack.json",
        {"kept": [f["file"] for f in chosen], "frames": frames,
         "summary": {"captured": len(frames), "stacked": len(chosen),
                     "left_out": len(frames) - len(chosen), "unaligned": len(lost),
                     "total_exposure_s": total,
                     "sessions": [str(s) for s in sessions],
                     "median_residual_px": round(float(np.median(residuals)), 3) if residuals else None,
                     "seconds": round(time.perf_counter() - began, 1),
                     "picture": str(session / "final.jpg"),
                     "stack": str(stack_file)},
         "calibration": {"calibrated": calibrated, "missing": list(dict.fromkeys(missing)),
                         "masters": [dict(getattr(c, "masters", {})) for c, _ in calibrations]}},
        stamp=True)
    say(f"{len(frames)} captured, {len(chosen)} stacked, {len(frames) - len(chosen)} left out; "
        f"total exposure {total:.0f} s")
    if residuals:
        # If this creeps up towards a pixel, rotation and shift are no longer
        # enough and the alignment needs to allow for scale or distortion.
        say(f"alignment: stars matched to {np.median(residuals):.2f} pixel (worst frame "
            f"{max(residuals):.2f})")
    if any(trimmed):
        say(f"edges only some frames reached were trimmed off: {trimmed[0]} rows and {trimmed[1]} columns")
    say(f"saved {session / 'final.fits'}, final.jpg and web/{name}-final.jpg")
    if profile:
        say("Where the time went (work is summed over the workers):")
        say(timings.report(time.perf_counter() - began))
    return session / "final.jpg"


def tell(session, summary):
    """The finished picture to the person's phone, with what went into it."""
    import notify
    notify.stack_ready(f"{Path(session).parent.name}, {summary['stacked']} frames, "
                       f"{notify.light(summary['total_exposure_s'])} of light", Path(session) / "final.jpg")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", nargs="+",
                    help="object name (newest session), or one or more session folders")
    ap.add_argument("--all", action="store_true",
                    help="with an object name: every saved session of it, as one picture")
    ap.add_argument("--keep", type=float, default=0.85,
                    help="fraction of the good frames to stack, best first")
    ap.add_argument("--workers", type=int,
                    help="worker processes (default: one per processor core)")
    ap.add_argument("--profile", action="store_true", help="report where the time went")
    ap.add_argument("--on", metavar="HOST",
                    help="do the work on another computer, named in ~/.ssh/config (remote.py), and bring the "
                         "picture back here")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()

    def work():
        if args.all:
            sessions = all_sessions(args.session[0])
            if not sessions:
                raise interface.Refusal("NO_SESSION", f"No saved session for {args.session[0]}.")
        else:
            sessions = [find_session(name) for name in args.session]
        if args.on:
            import remote
            options = [f"--keep={args.keep}"] + (["--profile"] if args.profile else [])
            folder = remote.restack(args.on, sessions, options)
            summary = json.loads((folder / "restack.json").read_text(encoding="utf-8"))["summary"]
            tell(folder, summary)
            return summary
        picture = run(sessions if len(sessions) > 1 else sessions[0], args.keep,
                      workers=args.workers, profile=args.profile)
        if len(sessions) == 1:
            import patrol
            patrol.search_later(sessions[0])
        summary = json.loads((picture.parent / "restack.json").read_text(encoding="utf-8"))["summary"]
        tell(picture.parent, summary)
        return summary

    interface.main("restack", lambda: jobs.run_as("restack", work), args.json)


if __name__ == "__main__":
    main()
