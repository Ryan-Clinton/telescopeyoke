#!/usr/bin/env python3
"""The picture each field's new nights are compared with.

    ./ty reference M31                  what is kept for M31, and what could be
    ./ty reference M31 --make           keep the best measured M31 stack as its reference
    ./ty reference M31 --trial          which it would be, and why, keeping nothing
    ./ty reference M31 --make --deepest the deepest, without the trial
    ./ty reference M31 --make --from frames/M31/20261013-232632
    ./ty reference M31 --locate         keep where the reference's frame lies on the sky
    ./ty reference --list

A reference is a stack whose depth.py measurement is kept beside it. Of
the deepest few (TRIAL_MOST, within TRIAL_WITHIN mag of the deepest, by
where half the planted stars were found), the one chosen is the one whose
subtractions from the field's other nights leave the fewest candidates:
depth alone chose M31-P8's v2, which left 22 against 2 on a cloudy night
and was withdrawn (docs/nights/2026-11-04/p8-false-candidates.md). It is
copied to reference/NAME/vN.fits with a record of where it came from, how
deep it reaches and how sharp its stars are, so a candidate found against it
can always say which reference it was. A new version never replaces an old
one: candidates found against v1 stay explained by v1.

difference.py uses the newest version when it is not told a reference. A
night is never its own reference: a session already used to make one is
refused as the new night.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import config
import depth
import interface
from planning.keptrefs import CURRENT, VERSION_SHAPE, default_band, folder, kept  # noqa: F401
import records
import stacking


def newest(name, band=CURRENT):
    """The newest reference's FITS path, or None."""
    versions = kept(name, band)
    return Path(versions[-1]["file"]) if versions else None


def for_field(name, band=CURRENT):
    """(the reference to compare a field with, whose it is): the field's own
    newest, or for a mosaic panel with none yet (M31-P3) the whole object's,
    which difference.py uses where the two overlap. (None, None) if neither."""
    own = newest(name, band)
    if own is not None:
        return own, name
    whole = name.rsplit("-P", 1)[0] if "-P" in name else None
    if whole and newest(whole, band) is not None:
        return newest(whole, band), whole
    return None, None


def measured_stacks(name):
    """Every stack of a field whose depth has been measured with planted
    stars, deepest first."""
    out = []
    for record in sorted((config.DATA / "frames" / stacking.folder_name(name)).glob("*/*depth.json")):
        r = json.loads(record.read_text(encoding="utf-8"))
        half = r.get("completeness", {}).get("all", {}).get("mag_50")
        # The stack is beside its record; the path inside may be relative to
        # wherever depth.py was run.
        stack = record.parent / Path(r.get("stack", "final.fits")).name
        if half is None or not stack.is_file():
            continue
        out.append({"stack": str(stack), "mag_50": half, "fwhm_arcsec": r.get("fwhm_arcsec"),
                    "sky": r.get("sky_mag_per_arcsec2"), "zeropoint": r.get("zeropoint"),
                    "exposure_s": r.get("exposure_s"), "frames": r.get("frames"), "record": str(record)})
    return sorted(out, key=lambda r: -r["mag_50"])


TRIAL_MOST = 3        # the deepest stacks tried as the reference
TRIAL_WITHIN = 0.3    # mag of the deepest: shallower ones are not tried
TRIAL_NIGHTS = 4      # the field's other nights each is tried against, newest first


def trial(name, candidates=None, say=print):
    """Which measured stack to keep as the reference: of the deepest few,
    the one whose subtractions from the field's other nights (the same
    nights for each, made with none of them) leave the fewest candidates in
    all; ties to the deeper. Candidates there are, nearly all, what the
    subtraction leaves: on M31-P8's three other nights, v1 left 2, 4 and 2
    and the deeper v2 3, 1 and 22 (measured 20 November 2026). Returns
    (the chosen stack's row, the trial), the trial None when fewer than two
    stacks or no night could be tried."""
    from astropy.io import fits

    import difference
    candidates = measured_stacks(name) if candidates is None else candidates
    if not candidates:
        return None, None
    band = stack_band(candidates[0]["stack"])
    pool = [c for c in candidates if c["mag_50"] >= candidates[0]["mag_50"] - TRIAL_WITHIN
            and stack_band(c["stack"]) == band][:TRIAL_MOST]
    if len(pool) < 2:
        return candidates[0], None
    used = {Path(s).resolve() for c in pool for s in made_from(Path(c["stack"]))}
    folder_of = config.DATA / "frames" / stacking.folder_name(name)
    nights = [p for p in sorted(folder_of.glob("*/final.fits"), reverse=True)
              if not used & {Path(s).resolve() for s in made_from(p)} and stack_band(str(p)) == band]
    planes = {}

    def plane(path):
        if path not in planes:
            data = depth.brightness(fits.getdata(path))
            planes[path] = (data, depth.plate(data, name))
        return planes[path]
    tried = []
    for night in nights:
        if len(tried) == TRIAL_NIGHTS:
            break
        counts = []
        try:
            new, new_wcs = plane(night)
            for c in pool:
                ref, ref_wcs = plane(c["stack"])
                counts.append(len(difference.subtract(new, ref, new_wcs, ref_wcs)[0]["candidates"]))
        except (SystemExit, OSError, ValueError) as why:
            # A night one reference cannot be subtracted from is left out for
            # them all: each is judged on the same nights.
            say(f"  {night.parent.name}: left out ({why})")
            continue
        say(f"  {night.parent.name}: " + ", ".join(f"{n} against {Path(c['stack']).parent.name}"
                                                  for n, c in zip(counts, pool)))
        tried.append({"night": str(night.parent), "candidates": counts})
    if not tried:
        return candidates[0], None
    totals = [sum(t["candidates"][i] for t in tried) for i in range(len(pool))]
    best = min(range(len(pool)), key=lambda i: (totals[i], -pool[i]["mag_50"]))
    return pool[best], {"rule": "fewest candidates left on the field's other nights, of the deepest few",
                        "nights": tried, "stacks": [{"stack": c["stack"], "mag_50": c["mag_50"],
                                                     "candidates": t} for c, t in zip(pool, totals)]}


def made_from(stack):
    """The sessions a stack was made from: its own folder, or for a stack of
    several sessions (frames/NAME/combined/) the ones its restack.json names."""
    log = stack.parent / "restack.json"
    if log.exists():
        named = json.loads(log.read_text(encoding="utf-8")).get("summary", {}).get("sessions")
        if named:
            return [str(Path(s) if Path(s).is_absolute() else config.DATA / s) for s in named]
    return [str(stack.parent)]


FIELD_REACH = 0.6    # degrees from a field's centre that its stack covers, about half the frame's diagonal
EDGE_MARGIN = 0.02   # degrees: a candidate this close outside the stack's frame still counts as inside


def stack_footprint(stack, record=None, name=None, solver=None):
    """Where a stack's frame lies on the sky (footprint.py's form): the
    plate solve kept in its depth record, or a solve made now and kept in
    the record for next time; None if it cannot be placed."""
    from tylib import skyframe
    record = Path(record) if record else None
    kept = json.loads(record.read_text(encoding="utf-8")) if record and record.is_file() else {}
    solve = kept.get("footprint")
    if not solve:
        try:
            from astropy.io import fits
            lum = depth.brightness(fits.getdata(stack))
            wcs = (solver or depth.plate)(lum, name or Path(stack).parent.parent.name)
            solve = depth.footprint_of(wcs, lum.shape)
        except Exception:        # no solver, no stars, no file: the caller stays cautious
            return None
        if record and record.is_file():
            import records
            # Under the record's lock and whole: a depth record is a result.
            records.change(record, lambda r: r.__setitem__("footprint", solve), empty={})
    return skyframe.from_solve(solve, f"plate solve of {stack}")


def contaminated(name, sessions, frame=None):
    """Open candidates in the field that a reference made from these
    sessions could contain: first seen on or before the last of its nights
    and inside the stack's own frame (`frame`, footprint.py's form), or
    within FIELD_REACH of the field's centre when the frame is not known.
    A reference with a real, lasting nova in it would subtract the nova away
    from every night after. The frame, not a circle: on 4 November 2026 the
    circle held back M31-P8's clean 20 October stack for a candidate that
    lies outside that stack's frame."""
    import candidates
    from tylib import skyframe
    import mount
    import vet
    try:
        centre = mount.find_target(name)
    except interface.Refusal:
        return []
    last = max(Path(s).name for s in sessions)
    out = []
    for book_name in dict.fromkeys((name, name.rsplit("-P", 1)[0] if "-P" in name else name)):
        for k in candidates.load(book_name)["candidates"]:
            if frame is not None:
                near = skyframe.contains(frame, k["ra"], k["dec"], margin=EDGE_MARGIN)
            else:
                near = vet.separation(centre["ra"], centre["dec"], k["ra"], k["dec"]) <= FIELD_REACH * 3600
            if k["open"] and near and k["first"] <= last:
                out.append(k["id"])
    return out


def stack_band(stack):
    """The filter a stack was taken through (its FILTER card), None for an
    unfiltered one (the 183C's); the light path's band when it cannot be read."""
    from astropy.io import fits
    try:
        return fits.getheader(stack).get("FILTER") or None
    except (OSError, ValueError):
        return CURRENT


def make(name, source=None, force=False, solver=None, deepest=False, say=print):
    """Keep a stack as the field's next reference version: the trial's
    choice, or the deepest with `deepest`, or `source`."""
    candidates = measured_stacks(name)
    chosen_by = None
    if source:
        stack = depth.find_stack(source)
        def measured():
            return next((c for c in candidates if Path(c["stack"]).resolve() == stack.resolve()), None)
        chosen = measured()
        if chosen is None:
            say(f"measuring how deep {stack} reaches first, with planted stars")
            subprocess.run([sys.executable, str(config.SRC / "depth.py"), str(stack), "--plant"], stdout=sys.stderr, check=False)
            candidates = measured_stacks(name)
            chosen = measured()
        if chosen is None:
            raise interface.Refusal("INVALID_REQUEST", f"{stack} has no depth measurement with planted stars: "
                                    f"run ./ty depth {stack} --plant first.")
    elif not candidates:
        raise interface.Refusal("NO_SESSION", f"No measured stack of {name}: run ./ty depth {name} --plant "
                                "on its best session first.")
    elif deepest:
        chosen = candidates[0]
    else:
        chosen, chosen_by = trial(name, candidates, say)
    sessions = made_from(Path(chosen["stack"]))
    # The stack's own frame decides which candidates it could hold: a frame
    # sits off the catalogue's centre, and its corners reach past any circle.
    # The circle is only for a stack that cannot be placed.
    frame = stack_footprint(chosen["stack"], chosen["record"], name, solver=solver)
    held = contaminated(name, sessions, frame)
    if held and not force:
        raise interface.Refusal("INVALID_REQUEST", f"{chosen['stack']} could contain open candidates "
                                f"({', '.join(held[:3])}{f' and {len(held) - 3} more' if len(held) > 3 else ''}); a reference must not hold what it is looking for. "
                                "Settle them first (candidates.py), choose another stack (--from), or --force.")
    band = stack_band(chosen["stack"])
    where = folder(name, band)
    where.mkdir(parents=True, exist_ok=True)
    # The version's number taken and its files published under the field's
    # lock (two makes never take one number), and its record, which is what
    # makes it a kept version (kept()), written last: the stack and its depth
    # are whole and in place before anything reads it as a reference.
    with records.locked(where / "versions"):
        number = len(kept(name, band)) + 1
        target = where / f"v{number}.fits"
        partial = where / f".v{number}.fits.partial"
        shutil.copyfile(chosen["stack"], partial)
        partial.replace(target)
        depth_partial = where / f".v{number}-depth.partial"
        shutil.copyfile(chosen["record"], depth_partial)     # its depth, so difference.py finds the zero point
        depth_partial.replace(depth.record_path(target))
        record = dict(chosen, version=number, file=str(target), source=chosen["stack"],
                      sessions=sessions, made=time.time(), held_back=held)
        if chosen_by:
            record["chosen_by"] = chosen_by
        if band not in (None, CURRENT):
            record["band"] = band
        records.write(where / f"v{number}.json", record, schema="reference#/$defs/version", stamp=True,
                      record_version=VERSION_SHAPE)
    return record


def locate(name, solver=None):
    """Plate-solve the newest reference and keep the solve in its depth
    record, so footprint.py knows where its frame lies and how it is turned.
    For references made before depth.py kept its solve (2 November 2026)."""
    from astropy.io import fits
    path = newest(name)
    if path is None or not path.is_file():
        raise interface.Refusal("NO_SESSION", f"No reference kept for {name}: ./ty reference {name} --make")
    record_file = depth.record_path(path)
    record = json.loads(record_file.read_text(encoding="utf-8")) if record_file.is_file() else {}
    lum = depth.brightness(fits.getdata(path))
    wcs = (solver or depth.plate)(lum, name)
    record["footprint"] = depth.footprint_of(wcs, lum.shape)
    records.write(record_file, record)
    return record["footprint"]


def sessions_used(name, band=CURRENT):
    """Every session folder a kept reference of this field was made from."""
    used = set()
    for v in kept(name, band):
        used.update(Path(s).resolve() for s in v.get("sessions", []))
    return used


def run(args, say=print):
    if args.list:
        root = config.camera_folder() / "reference"
        fields = sorted(p.name for p in root.glob("*/") if kept(p.name)) if root.exists() else []
        answer = {"fields": [{"name": f, "versions": len(kept(f)), "newest": kept(f)[-1]} for f in fields]}
        for f in answer["fields"]:
            say(f"{f['name']}: v{f['versions']}, half found at G {f['newest']['mag_50']}, from {f['newest']['source']}")
        if not fields:
            say("No references kept yet: ./ty reference NAME --make")
        return answer
    if not args.name:
        raise interface.Refusal("INVALID_REQUEST", "Name a field, or use --list.")
    if getattr(args, "locate", False):
        where = locate(args.name)
        say(f"{args.name}: centre RA {where['ra']:.4f}, Dec {where['dec']:+.4f}, "
            f"{where['width_px']} x {where['height_px']} px; kept with its depth record")
        return {"name": args.name, "versions": kept(args.name), "footprint": where}
    if getattr(args, "trial", False):
        chosen, tried = trial(args.name, say=say)
        if chosen is None:
            raise interface.Refusal("NO_SESSION", f"No measured stack of {args.name}.")
        say(f"would keep {chosen['stack']} (G {chosen['mag_50']})"
            + ("" if tried else ": the only one deep enough, or no other night to try it on"))
        return {"name": args.name, "would_keep": chosen, "trial": tried}
    if args.make:
        record = make(args.name, args.source, args.force, deepest=args.deepest, say=say)
        say(f"{args.name} v{record['version']}: {record['source']}, half of planted stars found at "
            f"G {record['mag_50']}, stars {record['fwhm_arcsec']}\"; kept as {record['file']}")
        return {"name": args.name, "made": record, "versions": kept(args.name)}
    versions, candidates = kept(args.name), measured_stacks(args.name)
    for v in versions:
        say(f"v{v['version']}: G {v['mag_50']}, stars {v['fwhm_arcsec']}\", from {v['source']}")
    if not versions:
        say(f"No reference kept for {args.name}.")
    for c in candidates[:5]:
        say(f"  could be: G {c['mag_50']}, stars {c['fwhm_arcsec']}\", {c['stack']}")
    return {"name": args.name, "versions": versions, "measured": candidates}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", nargs="?", help="the field: an object or a mosaic panel (M31-P3)")
    ap.add_argument("--make", action="store_true",
                    help="keep the best measured stack as the next version (see --trial)")
    ap.add_argument("--trial", action="store_true",
                    help="which stack --make would keep, from its subtractions from the field's other nights")
    ap.add_argument("--deepest", action="store_true", help="with --make: the deepest, without the trial")
    ap.add_argument("--from", dest="source", help="with --make: this stack instead")
    ap.add_argument("--force", action="store_true",
                    help="with --make: even if the stack could contain an open candidate")
    ap.add_argument("--locate", action="store_true",
                    help="plate-solve the newest reference and keep where its frame lies (footprint.py)")
    ap.add_argument("--list", action="store_true", help="every field with a reference")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("reference", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
