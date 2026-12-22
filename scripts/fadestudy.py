#!/usr/bin/env python3
"""How deep a fade photometry.py finds: fades planted in real recorded runs.

For each kept run (frames/*/*/photometry.json, its good points as measured),
a fade of each DEPTH is planted over a third of the run at several places
in it, and the run is told() as photometry.py tells it: the share found,
the false calls with nothing planted, and the depth recovered. Stars with
other good runs are told against those runs' levels (the night-to-night
path); the others only within the run. Asked for on 21 December 2026 to set
FADE and BEYOND_NOISE from what was measured, not chosen.

    ./ty fadestudy              # every kept run; the table, and kept in cache/fadestudy.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

import config
import photometry
import records

DEPTHS = (0.0, 0.01, 0.03, 0.10, 0.30, 0.60)
DRIFTS = (0.0, 0.01, 0.02, 0.05, 0.10)     # mag, a slow drift planted in one check star across the run
PLACES = 5          # where in the run the fade is put: the "draws"
SHARE = 1 / 3       # of the run's good points the fade covers


def runs():
    for f in sorted(Path(config.DATA, "frames").glob("*/*/photometry.json")):
        d = json.loads(f.read_text())
        good = [p for p in d.get("points", []) if p.get("quality") == "good" and p.get("mag") is not None]
        if len(good) >= 2 * photometry.GROUP:
            yield f.parent, d, np.array([p["mag"] for p in good], float), np.array([p["error"] for p in good], float)


def tell(mag, noise, d, usual):
    good = np.ones(len(mag), bool)
    figures = {k: d.get(k) for k in ("check_scatter", "check_moved", "check_spread")}
    return photometry.told(mag, noise, good, figures, usual, d["quality"])


def study(say=print):
    every = list(runs())
    levels = {}
    for _, d, mag, _ in every:
        if d["quality"] == "good":
            levels.setdefault(d["star"], []).append(float(np.median(mag)))
    rows = []
    for folder, d, mag, noise in every:
        usual = [v for v in levels.get(d["star"], []) if abs(v - float(np.median(mag))) > 1e-9]
        n = len(mag)
        width = max(2 * photometry.GROUP, int(n * SHARE))
        starts = np.linspace(0, n - width, PLACES).astype(int)
        for depth in DEPTHS:
            calls, got = [], []
            for s in starts:
                m = mag.copy()
                m[s:s + width] += depth
                shows, words, _ = tell(m, noise, d, usual)
                calls.append(shows in ("fade", "change"))
                # Against the unplanted run's own level: a fade over most of a short run moves its median too.
                steps = photometry.groups(m)
                got.append(float(steps.max() - np.median(photometry.groups(mag))) if len(steps) else float("nan"))
            row = {"run": f"{folder.parent.name}/{folder.name}", "quality": d["quality"], "frames": n,
                   "exposure_s": d["exposure_s"], "path": "night to night" if len(usual) >= 2 else "within the run",
                   "check_scatter": d.get("check_scatter"), "depth": depth,
                   "found": round(sum(calls) / len(calls), 2), "recovered": round(float(np.nanmedian(got)), 3)}
            rows.append(row)
            say(f"{row['run'][:34]:34} {row['path']:14} {d['quality']:9} depth {depth:4.2f}: "
                f"{'false calls' if depth == 0 else 'found'} {row['found']:.0%}, recovered {row['recovered']:.3f}")
    return rows


def checked():
    """The kept runs whose points carry their check stars (photometry.py since 21 December 2026)."""
    for f in sorted(Path(config.DATA, "frames").glob("*/*/photometry.json")):
        d = json.loads(f.read_text())
        good = [p for p in d.get("points", []) if p.get("quality") == "good" and p.get("checks")]
        if len(good) >= 2 * photometry.GROUP:
            as_array = lambda key: np.array([[np.nan if v is None else v for v in p[key]] for p in good], float)  # noqa: E731
            yield f.parent, d, as_array("checks"), as_array("check_errors")


def drift_study(say=print):
    """BEYOND_NOISE: a drift of each size planted in each check star in turn,
    the run judged as photometry.py judges it: how often the checks are said
    to wander beyond their noise, with nothing planted and with each drift."""
    rows = []
    for folder, d, checks, errors in checked():
        n, good = len(checks), np.ones(len(checks), bool)
        mag = np.zeros(n)
        for size in DRIFTS:
            flags = []
            for k in range(checks.shape[1]):
                c = checks.copy()
                c[:, k] += np.linspace(0, size, n)
                _, why, figures = photometry.judge(mag, good, c, [], [], check_noise=errors)
                flags.append(bool(why and "more than their noise" in why))
            c = checks + np.linspace(0, size, n)[:, None]        # every check star at once: the comparison moved
            _, why_all, _ = photometry.judge(mag, good, c, [], [], check_noise=errors)
            row = {"run": f"{folder.parent.name}/{folder.name}", "checks": int(checks.shape[1]), "drift": size,
                   "flagged_one": round(sum(flags) / len(flags), 2),
                   "flagged_all": bool(why_all and "more than their noise" in why_all),
                   "check_scatter": figures.get("check_scatter"), "check_expected": figures.get("check_expected")}
            rows.append(row)
            say(f"{row['run'][:34]:34} drift {size:4.2f}: one check star flagged {row['flagged_one']:.0%}, "
                f"all of them {'flagged' if row['flagged_all'] else 'not flagged'}")
    return rows


def main(argv=None):
    argparse.ArgumentParser(description=__doc__.splitlines()[0]).parse_args(argv)
    rows = study()
    drifts = drift_study()
    out = Path(config.DATA, "cache", "fadestudy.json")
    records.write(out, {"made_with": {"FADE": photometry.FADE, "BEYOND_NOISE": photometry.BEYOND_NOISE,
                                             "GROUP": photometry.GROUP, "places": PLACES, "share": SHARE},
                        "rows": rows, "drifts": drifts})
    print(f"kept in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
