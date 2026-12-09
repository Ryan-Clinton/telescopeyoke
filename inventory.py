#!/usr/bin/env python3
"""Every deep-sky session's light, from capture to the stack: one row per
session and setting, as CSV.

    ./inventory.py                  every target -> stdout
    ./inventory.py IC405 NGC2174    those targets
    ./inventory.py --out FILE.csv

For each session (filter, exposure, gain): the frames captured and their
minutes; how many the session's own quality pass kept (its restack.json);
how many went into the filter's combined stack (combined-FILTER/restack.json)
and their minutes; whether the session's stack is calibrated; the median
FWHM, noise and registration residual; and why a session is not in the
combined stack, when it is not. Reads only: headers and records, no pixels.
Made 9 December 2026, when the minutes said for IC 405's OIII (94, 78)
could not be told apart from what was captured and what was stacked."""
import argparse
import csv
import json
import statistics
import sys
from pathlib import Path

from astropy.io import fits

import config

COLUMNS = ["target", "session", "filter", "exposure_s", "gain", "captured", "captured_min",
           "session_kept", "in_combined", "combined_min", "calibrated", "fwhm_px", "noise",
           "residual_px", "not_combined_because"]


def _json(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None


def _median(values):
    values = [v for v in values if isinstance(v, (int, float))]
    return round(statistics.median(values), 2) if values else ""


def combined(target_dir):
    """{filter: (set of 'session/light' stacked, {session: (exposure,)})} from combined-*/restack.json."""
    out = {}
    for folder in target_dir.glob("combined-*"):
        record = _json(folder / "restack.json") or {}
        kept = set(record.get("kept", []))
        sessions = {Path(s).name for s in (record.get("summary") or {}).get("sessions", [])}
        out[folder.name[len("combined-"):]] = (kept, sessions)
    return out


def rows(target_dir):
    stacks = combined(target_dir)
    for session in sorted(p for p in target_dir.iterdir() if p.is_dir() and p.name[:8].isdigit()):
        groups = {}
        for light in sorted(session.glob("light-*.fits")):
            try:
                head = fits.getheader(light, 1)   # the frame is in the first extension (stacking.load_light)
            except OSError:
                continue
            key = (str(head.get("FILTER") or ""), float(head.get("EXPTIME") or 0), head.get("GAIN"))
            groups.setdefault(key, []).append(light.name)
        if not groups:
            continue
        own = _json(session / "restack.json") or {}
        own_kept = {Path(k).name for k in own.get("kept", [])}
        measured = {f.get("file"): f for f in own.get("frames", [])}
        calibrated = ""
        if (session / "final.fits").exists():
            calibrated = fits.getheader(session / "final.fits").get("TY_CALIB") is True
        for (band, exposure, gain), lights in groups.items():
            kept, sessions = stacks.get(band, (set(), set()))
            in_combined = sum(f"{session.name}/{n}" in kept for n in lights)
            if not stacks.get(band):
                why = "no combined stack of this filter"
            elif session.name not in sessions:
                why = "session not given to the combined stack"
            elif in_combined == 0:
                why = "given, but no frame kept"
            else:
                why = ""
            mine = [measured[n] for n in lights if n in measured]
            yield {"target": target_dir.name, "session": session.name, "filter": band, "exposure_s": exposure,
                   "gain": gain, "captured": len(lights), "captured_min": round(len(lights) * exposure / 60, 1),
                   "session_kept": sum(n in own_kept for n in lights) if own else "",
                   "in_combined": in_combined, "combined_min": round(in_combined * exposure / 60, 1),
                   "calibrated": calibrated, "fwhm_px": _median(f.get("fwhm") for f in mine),
                   "noise": _median(f.get("noise") for f in mine),
                   "residual_px": _median(f.get("residual") for f in mine), "not_combined_because": why}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("targets", nargs="*", help="folder names under frames/ (default: all)")
    ap.add_argument("--out", help="write the CSV here instead of stdout")
    args = ap.parse_args(argv)
    base = config.DATA / "frames"
    dirs = [base / t for t in args.targets] if args.targets else sorted(p for p in base.iterdir() if p.is_dir())
    out = open(args.out, "w", newline="") if args.out else sys.stdout
    writer = csv.DictWriter(out, COLUMNS)
    writer.writeheader()
    for d in dirs:
        for row in rows(d):
            writer.writerow(row)
    if args.out:
        out.close()


if __name__ == "__main__":
    main()
