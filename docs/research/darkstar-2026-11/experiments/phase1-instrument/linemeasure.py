"""Phase 1: how much of a planted filament Dark Star keeps, read by the old and the calibrated measure.

`python linemeasure.py STEM...` (desktop, research venv). For each stack, Dark Star's output on
the frozen input (the instrumented Phase 1 run) and on the filament-planted copy (lineplant.py,
run with TY_DS_INPUTS=line) are compared over the plant: the old line_kept (stars.py's formula),
the same with the change beside the line taken off (line_kept_local, calibrated in
controls.json), the absolute error, false structure away from the lines, and the level shift of
the whole output between the two runs. Writes linemeasure.json beside this file.
"""
import json, sys
from pathlib import Path
import numpy as np
from astropy.io import fits
import scipy.ndimage as N

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE)); import dsresearch as R  # noqa: E402
ns = {"__file__": str(R.CONFIG["stars_py"])}; R.scorer(); exec(R.CONFIG["stars_py"].read_text().split("results = {}")[0], ns)
import os  # noqa: E402
SET = os.environ.get("TY_DS_INPUTS", "line"); PLAIN = R.HOME / "freetools/stars/phase0-frozen/inputs"
LINE = R.HOME / f"freetools/stars/phase1-frozen-{SET}"


def out_of(rid):
    return np.squeeze(fits.getdata(R.CONFIG["runs"] / rid / "out.fits")).astype(np.float32)


def run_id(prefix, stem):
    hits = sorted(p.stem for p in R.RECORDS.glob(f"{prefix}-{stem}-*.json") if json.loads(p.read_text())["valid"])
    return hits[-1]


res = {}
for stem in sys.argv[1:]:
    u = np.squeeze(fits.getdata(PLAIN / f"{stem}.fits")).astype(np.float32)
    v = np.squeeze(fits.getdata(LINE / f"{stem}.fits")).astype(np.float32)
    line = np.clip((v - u) / max(float((v - u).max()), 1e-9), 0, 1); w = line > .3   # the plant itself, from the two inputs
    near = N.binary_dilation(w, iterations=12) & ~N.binary_dilation(w, iterations=4)
    far = (line < 0.005) & ~N.binary_dilation(w, iterations=12)
    try:
        a, b = run_id("v1248-inst", stem), run_id(f"v1248-{SET}", stem)
    except IndexError:                                   # no valid run: said, never skipped silently
        res[stem] = {"problem": "no valid run"}; print(stem, res[stem], flush=True); continue
    d = N.gaussian_filter(out_of(b) - out_of(a), 1.5); c = N.gaussian_filter(v - u, 1.5)   # the plant as it went in (clipped)
    dl = d - float(np.median(d[near]))
    res[stem] = {"base_run": a, "line_run": b,
                 "line_kept": round(float((d[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
                 "line_kept_local": round(float((dl[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
                 "abs_error_local": round(float(np.abs(dl[w] - c[w]).sum() / np.abs(c[w]).sum()), 3),
                 "false_structure": round(float(np.abs(d[far] - np.median(d[far])).sum() / np.abs(c[w]).sum()), 3),
                 "level_shift_far": float(np.median(d[far])), "level_shift_near": float(np.median(d[near])),
                 "plant_peak": float(c[w].max())}
    print(stem, res[stem], flush=True)
(HERE / f"linemeasure-{SET}.json").write_text(json.dumps(res, indent=1))
