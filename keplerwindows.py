#!/usr/bin/env python3
"""Which orbital periods Kepler leaves open for the proposed companion of
Tabby's star (Madurga-Favieres et al. 2026, MNRAS 550, stag1273): rebuilds
their Table 1 from Kepler's own light curves, so the windows we watch are
our own calculation and anyone can check it.

The rule is the paper's: one 21 h, 1.1% transit was seen by TESS at
2458730.164 BJD; a period is open when every earlier pass falls where
Kepler has no good data, or (marked "dip") where Kepler's own flux is
already down by at least DIP_SEEN, the paper's other assumption.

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
DIP_SEEN = 0.002            # Kepler already this far down: the paper's "inside a dip"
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


def light_curve():
    """Kepler PDCSAP flux, each quarter divided by its median; quality 0 only."""
    from astropy.io import fits
    t, f = [], []
    files = sorted(folder().glob("*_llc.fits"))
    if not files:
        sys.exit("no Kepler files: run ./keplerwindows.py fetch")
    for p in files:
        d = fits.getdata(p, 1)
        ok = np.isfinite(d["PDCSAP_FLUX"]) & np.isfinite(d["TIME"]) & (d["SAP_QUALITY"] == 0)
        t.append(d["TIME"][ok])
        f.append(d["PDCSAP_FLUX"][ok] / np.median(d["PDCSAP_FLUX"][ok]))
    t, f = np.concatenate(t), np.concatenate(f)
    o = np.argsort(t)
    return t[o], f[o]


def pass_state(t, f, centre):
    """'gap' with no good data in the transit, 'dip' with Kepler already down
    DIP_SEEN or more there, 'seen' when Kepler would have caught it."""
    inside = np.abs(t - centre) < DURATION / 2
    if not inside.any():
        return "gap"
    if 1 - np.median(f[inside]) >= DIP_SEEN:
        return "dip"
    return "seen"


def scan(lo=776.0, hi=2000.0):
    t, f = light_curve()
    t0 = T0 - BKJD
    rows = []
    for p in np.arange(lo, hi, STEP):
        states = [pass_state(t, f, t0 - k * p) for k in range(1, 20)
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
    return windows


def next_transits(p_lo, p_hi, after=2461376.5):
    """The first passes after `after` (1 December 2026) for both ends."""
    out = []
    for p in (p_lo, p_hi):
        k = int(np.ceil((after - T0) / p))
        out.append(round(T0 + k * p, 2))
    return out


def at(period):
    t, f = light_curve()
    for k in range(1, 20):
        c = T0 - BKJD - k * period
        if not (t[0] - 2 < c < t[-1] + 2):
            continue
        near = np.abs(t - c) < 1.5
        print(f"pass -{k}: BKJD {c:.3f}  {pass_state(t, f, c)}")
        for tt, ff in zip(t[near][::3], f[near][::3]):
            print(f"  {tt:9.3f} {ff:.4f}{'  <' if abs(tt - c) < DURATION / 2 else ''}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=["fetch", "windows", "at"])
    ap.add_argument("period", nargs="?", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.what == "fetch":
        fetch()
    elif a.what == "at":
        at(a.period)
    else:
        w = scan()
        if a.json:
            print(json.dumps({"ok": True, "data": {"t0": T0, "windows": w}}))
        else:
            for x in w:
                print(f"{x['from']:8.2f}-{x['to']:8.2f} d  {x['how']:4}  next {x['next_bjd']}")


if __name__ == "__main__":
    main()
