"""Main camera vs guide camera drift, night of 1-2 Dec 2026, per NGC 2403 run.
Main: plate-solved RA/Dec of every frame. Guide: the star's dec_err/ra_err in
arcsec over the same span. Fits a straight line to each."""
import glob, json, subprocess, sys
from datetime import datetime
import numpy as np
from astropy.io import fits

ROOT = "/home/facepipe/telescopeyoke"
runs = sorted(glob.glob(f"{ROOT}/frames/NGC2403/20261202-0[0-5]*"))
guide = []
for f in ("guide-20261201.jsonl", "guide-20261202.jsonl"):
    for line in open(f"{ROOT}/frames/guide/{f}"):
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if r.get("state") == "guiding" and r.get("dec_err") is not None and r.get("star"):
            guide.append((r["time"]["mid"], r["ra_err"], r["dec_err"], r["star"]["x"], r["star"]["y"], r.get("run")))

out = []
for run in runs:
    rows = []
    for p in sorted(glob.glob(f"{run}/light-*.fits")):
        h = None
        for hdu in fits.open(p):
            if "DATE-OBS" in hdu.header:
                h = hdu.header
        t = datetime.fromisoformat(h["DATE-OBS"] + "+00:00").timestamp() + h["EXPTIME"] / 2
        s = subprocess.run([f"{ROOT}/solve.py", "--file", p, "--near", "NGC 2403", "--json"],
                           capture_output=True, text=True, cwd=ROOT)
        try:
            d = json.loads(s.stdout)["data"]
            rows.append((t, d["ra_deg"], d["dec_deg"], d["rotation_deg"], p.rsplit("/", 1)[1]))
        except (ValueError, KeyError, TypeError):
            print("  unsolved", p, file=sys.stderr)
    if len(rows) < 3:
        continue
    t = np.array([r[0] for r in rows]); t0 = t[0]
    dec = np.array([r[2] for r in rows]) * 3600
    ra = np.array([r[1] for r in rows]) * 3600 * np.cos(np.radians(65.6))
    md = np.polyfit(t - t0, dec, 1)[0]; mr = np.polyfit(t - t0, ra, 1)[0]
    g = [x for x in guide if t[0] - 90 <= x[0] <= t[-1] + 90]
    gt = np.array([x[0] for x in g]) - t0
    gd = np.polyfit(gt, [x[2] for x in g], 1)[0] if len(g) > 10 else float("nan")
    gr = np.polyfit(gt, [x[1] for x in g], 1)[0] if len(g) > 10 else float("nan")
    rot = np.median([r[3] for r in rows])
    line = (f"{run.rsplit('/', 1)[1]}: {len(rows)} solved over {(t[-1]-t0)/60:.0f} min, rotation {rot:.0f} deg | "
            f"MAIN sky drift RA {mr:+.4f} Dec {md:+.4f} \"/s | GUIDE error drift RA {gr:+.4f} Dec {gd:+.4f} \"/s "
            f"({len(g)} guide frames) | main moved {np.hypot(ra[-1]-ra[0], dec[-1]-dec[0]):.0f}\" in all")
    print(line, flush=True)
    out.append({"run": run, "frames": rows, "main_ra": mr, "main_dec": md, "guide_ra": gr, "guide_dec": gd})
json.dump(out, open(f"{ROOT}/docs/nights/2026-12-01/drift-main-vs-guide.json", "w"), indent=1)
