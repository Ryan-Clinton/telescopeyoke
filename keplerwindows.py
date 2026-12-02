#!/usr/bin/env python3
"""Which orbital periods Kepler leaves open for the proposed companion of
Tabby's star (Madurga-Favieres et al. 2026, MNRAS 550, stag1273): rebuilds
their Table 1 from Kepler's own light curves, so the windows we watch are
our own calculation and anyone can check it.

The rule is the paper's: one 21 h, 1.1% transit was seen by TESS at
2458730.164 BJD; a period is open when every earlier pass falls where
Kepler covers under half the transit, or (marked "dip") where Kepler's
own flux is significantly down already, the paper's other assumption. A
pass is "seen" only when Kepler's depth there, against its local baseline,
rules the transit's depth out at three sigma (red noise counted).

  ./keplerwindows.py fetch            # Kepler long cadence from MAST, once (18 files)
  ./keplerwindows.py windows [--json] # the open periods, 776-2000 d, and next transits
  ./keplerwindows.py at PERIOD        # Kepler's flux round each earlier pass

Reads and writes only cache/kepler/ and the answer; no hardware.
"""
import argparse
import json
import sys
from pathlib import Path
from urllib.request import urlopen

import numpy as np

import config

T0 = 2458730.164            # TESS sector 15 mid-transit, BJD_TDB (paper Table 4)
DURATION = 21 / 24          # days
DEPTH = 0.011
BKJD = 2454833.0
KIC = "008462852"
MAST = f"https://archive.stsci.edu/missions/kepler/lightcurves/0084/{KIC}/"
STEP = 0.01                 # days between trial periods


def folder():
    return Path(config.DATA) / "cache" / "kepler"


def fetch():
    import re
    folder().mkdir(parents=True, exist_ok=True)
    names = sorted(set(re.findall(r"kplr[0-9-]+_llc\.fits", urlopen(MAST).read().decode())))
    for n in names:
        p = folder() / n
        if not p.exists():
            p.write_bytes(urlopen(MAST + n).read())
        print(n, file=sys.stderr)
    return names


def light_curve(flux="PDCSAP_FLUX", quality="strict"):
    """Kepler flux, each quarter divided by its median, with its errors.
    quality "strict" keeps SAP_QUALITY 0 only, "any" every finite point."""
    from astropy.io import fits
    t, f, e = [], [], []
    files = sorted(folder().glob("*_llc.fits"))
    if not files:
        sys.exit("no Kepler files: run ./keplerwindows.py fetch")
    for p in files:
        d = fits.getdata(p, 1)
        ok = np.isfinite(d[flux]) & np.isfinite(d["TIME"])
        if quality == "strict":
            ok &= d["SAP_QUALITY"] == 0
        m = np.median(d[flux][ok])
        t.append(d["TIME"][ok])
        f.append(d[flux][ok] / m)
        e.append(d[flux + "_ERR"][ok] / m)
    t, f, e = np.concatenate(t), np.concatenate(f), np.concatenate(e)
    o = np.argsort(t)
    return t[o], f[o], e[o]


def checksums():
    import hashlib
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder().glob("*_llc.fits"))}


CADENCE = 0.02043           # Kepler long cadence, days
BASE = (0.6, 2.0)           # local baseline: this far either side of the centre, days
SIGMA = 3.0


def measure(t, f, e, centre, duration=DURATION):
    """Kepler at one predicted pass: the share of the transit with data,
    the depth there against a straight line fitted to the flux either side
    (so a slow wander is not read as a transit), and its error, inflated
    by how much the baseline's own scatter fails to bin down (red noise)."""
    half = duration / 2
    i0, i1 = np.searchsorted(t, [centre - half - BASE[1], centre + half + BASE[1]])
    tt, ff, ee = t[i0:i1], f[i0:i1], e[i0:i1]
    dt = tt - centre
    inside = np.abs(dt) < half
    near = (np.abs(dt) > half + BASE[0]) & (np.abs(dt) < half + BASE[1])
    coverage = min(1.0, inside.sum() * CADENCE / duration)
    if inside.sum() < 3:
        return {"coverage": round(coverage, 2), "depth": None, "error": None}
    if near.sum() < 10:
        return {"coverage": round(coverage, 2), "depth": None, "error": None}
    line = np.polyfit(dt[near], ff[near], 1)
    resid = ff[near] - np.polyval(line, dt[near])
    n = int(inside.sum())
    white = max(np.std(resid), np.median(ee[near])) / np.sqrt(n)
    # Red noise: the scatter of baseline means over n points against white.
    bins = len(resid) // n
    if bins >= 3:
        means = resid[: bins * n].reshape(bins, n).mean(axis=1)
        white = max(white, np.std(means))
    depth = 1 - np.mean(ff[inside] / np.polyval(line, dt[inside]))
    return {"coverage": round(coverage, 2), "depth": round(float(depth), 5),
            "error": round(float(white), 5)}


def pass_state(t, f, e, centre, depth=DEPTH, duration=DURATION):
    """'dip': Kepler is significantly down there already, though shallower
    than `depth` (open only under the paper's "inside a dip" assumption);
    'seen': otherwise Kepler covers at least half the transit and rules
    `depth` out at SIGMA; 'gap': less than half covered, no baseline, or
    not ruled out."""
    m = measure(t, f, e, centre, duration)
    if m["depth"] is None or m["coverage"] < 0.5:
        return "gap", m
    if m["depth"] > SIGMA * m["error"] and m["depth"] < depth - SIGMA * m["error"]:
        return "dip", m          # down already, but shallower: the paper's assumption
    if m["depth"] < depth - SIGMA * m["error"]:
        return "seen", m
    return "gap", m              # deep enough to hide it, or too noisy to say


def scan(lo=776.0, hi=2000.0, depth=DEPTH, duration=DURATION, **lc):
    t, f, e = light_curve(**lc)
    t0 = T0 - BKJD
    rows = []
    for p in np.arange(lo, hi, STEP):
        states = [pass_state(t, f, e, t0 - k * p, depth, duration)[0] for k in range(1, 20)
                  if t[0] - DURATION < t0 - k * p < t[-1] + DURATION]
        if "seen" not in states:
            rows.append((round(p, 2), "dip" if "dip" in states else "gap"))
    windows = []
    for p, how in rows:
        if windows and p - windows[-1]["to"] <= STEP * 1.5 and windows[-1]["how"] == how:
            windows[-1]["to"] = p
        else:
            windows.append({"from": p, "to": p, "how": how})
    for w in windows:
        w["next_bjd"] = next_transits(w["from"], w["to"])
        w["next_utc"] = [utc(j) for j in w["next_bjd"]]
    return windows


def utc(bjd):
    """BJD_TDB to UTC, to the minute (the light-time to the Sun's centre is
    under 8.5 min and left in: a window is days wide)."""
    from astropy.time import Time
    return Time(bjd, format="jd", scale="tdb").utc.iso[:16]


def next_transits(p_lo, p_hi, after=2461376.5):
    """The first passes after `after` (1 December 2026) for both ends."""
    out = []
    for p in (p_lo, p_hi):
        k = int(np.ceil((after - T0) / p))
        out.append(round(float(T0 + k * p), 2))
    return out


def at(period, **lc):
    t, f, e = light_curve(**lc)
    for k in range(1, 20):
        c = T0 - BKJD - k * period
        if not (t[0] - 2 < c < t[-1] + 2):
            continue
        near = np.abs(t - c) < 1.5
        print(f"pass -{k}: BKJD {c:.3f}  {pass_state(t, f, e, c)}")
        for tt, ff in zip(t[near][::3], f[near][::3]):
            print(f"  {tt:9.3f} {ff:.4f}{'  <' if abs(tt - c) < DURATION / 2 else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["fetch", "windows", "at"])
    ap.add_argument("period", nargs="?", type=float)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--flux", choices=["pdc", "sap"], default="pdc",
                    help="Kepler's detrended PDCSAP (the paper's) or raw SAP")
    ap.add_argument("--quality", choices=["strict", "any"], default="strict")
    ap.add_argument("--depth", type=float, default=DEPTH, help="transit depth to rule out")
    ap.add_argument("--hours", type=float, default=DURATION * 24, help="transit duration")
    ap.add_argument("--from", dest="lo", type=float, default=776.0)
    ap.add_argument("--to", dest="hi", type=float, default=2000.0)
    a = ap.parse_args()
    lc = {"flux": "PDCSAP_FLUX" if a.flux == "pdc" else "SAP_FLUX", "quality": a.quality}
    if a.what == "fetch":
        fetch()
    elif a.what == "at":
        at(a.period, **lc)
    else:
        w = scan(a.lo, a.hi, a.depth, a.hours / 24, **lc)
        if a.json:
            print(json.dumps({"ok": True, "data": {
                "t0": T0, "depth": a.depth, "hours": a.hours, "flux": a.flux,
                "quality": a.quality, "inputs_sha256": checksums(), "windows": w}}))
        else:
            for x in w:
                print(f"{x['from']:8.2f}-{x['to']:8.2f} d  {x['how']:4}  "
                      f"next {x['next_utc'][0]} to {x['next_utc'][1]} UTC")


if __name__ == "__main__":
    main()
