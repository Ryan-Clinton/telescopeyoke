"""Phase 1: Dark Star on the fully synthetic fields (synthfield.py): stars left and filament kept.

`python synthmeasure.py` (desktop, research venv), after
`TY_DS_INPUTS=synth python dsresearch.py run v1248 synth-n0.03 synth-n0.03-line ...`.
Stars: left at the 600 planted positions (the truth, no finder). Filament: the calibrated local
measure (MEASURES.md) between the runs with and without the plant. Writes synthmeasure.json.
"""
import json, sys
from pathlib import Path
import numpy as np
from astropy.io import fits
import scipy.ndimage as N

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE)); import dsresearch as R  # noqa: E402
SYN = R.HOME / "freetools/stars/phase1-frozen-synth"
yy, xx = np.ogrid[-22:23, -22:23]; D2 = yy ** 2 + xx ** 2; CORE = D2 <= 9; RING = (D2 >= 256) & (D2 <= 484)


def heights(a, pts):
    return np.array([np.mean(a[r - 22:r + 23, c - 22:c + 23][CORE]) - np.median(a[r - 22:r + 23, c - 22:c + 23][RING])
                     for r, c in pts])


def latest(stem):
    hits = sorted((json.loads(p.read_text()) for p in R.RECORDS.glob(f"v1248-synth-{stem}-*.json")), key=lambda r: r["started"])
    hits = [h for h in hits if h["stem"] == stem and h["valid"]]
    return hits[-1]["run_id"] if hits else None


truth = json.loads((SYN / "stars.json").read_text()); pts = [(r, c) for r, c, _ in truth if 24 < r < 2976 and 24 < c < 2976]
res = {}
for level in ("0.03", "0.1", "0.25"):
    a, b = latest(f"synth-n{level}"), latest(f"synth-n{level}-line")
    if not (a and b):
        res[level] = {"problem": "no valid run"}; continue
    u = fits.getdata(SYN / f"synth-n{level}.fits").astype(np.float32); v = fits.getdata(SYN / f"synth-n{level}-line.fits").astype(np.float32)
    oa = np.squeeze(fits.getdata(R.CONFIG["runs"] / a / "out.fits")).astype(np.float32)
    ob = np.squeeze(fits.getdata(R.CONFIG["runs"] / b / "out.fits")).astype(np.float32)
    left = heights(oa, pts) / heights(u, pts)
    plant = v - u; w = plant > .3 * plant.max(); near = N.binary_dilation(w, iterations=12) & ~N.binary_dilation(w, iterations=4)
    d = N.gaussian_filter(ob - oa, 1.5); c = N.gaussian_filter(plant, 1.5); dl = d - float(np.median(d[near]))
    res[level] = {"runs": [a, b], "stars_left": {"median": round(float(np.median(left)), 3), "p90": round(float(np.percentile(left, 90)), 3),
                                                 "p10": round(float(np.percentile(left, 10)), 3)},
                  "line_kept_local": round(float((dl[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
                  "abs_error_local": round(float(np.abs(dl[w] - c[w]).sum() / np.abs(c[w]).sum()), 3)}
    print(level, res[level], flush=True)
(HERE / "synthmeasure.json").write_text(json.dumps(res, indent=1))
