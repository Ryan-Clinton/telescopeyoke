"""Phase 0, item "first coverage and normalisation checks": for every scored stack, what Dark Star's
stretch decision saw, without running Dark Star.

Rebuilds the exact input `stars_chain.py` gave Dark Star (GraXpert's denoise, then stars.py's
asinh stretch) and records, for that input: its minimum, median, median minus minimum (the figure
Seti Astro Suite Pro 1.24.8 compares with 0.125 for a 2-D mono image), the branch that implies,
the share of pixels at exactly 0 after the stretch's clip, and, in the linear stack, the share of
pixels that were not finite or exactly 0 (uncovered edges). Run on the desktop beside
stars_chain.py: `python branch.py STEM...`; writes branch-<first stem>.json there.
"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path.home() / "telescopeyoke-laptop/remote/code"))
import numpy as np
from astropy.io import fits
import freetools

HERE = Path(__file__).parent; stems = sys.argv[1:]; sys.argv = sys.argv[:1]
ns = {"__file__": str(HERE / "stars.py")}; exec((HERE / "stars.py").read_text().split("results = {}")[0], ns)
F, load, stretcher = ns["F"], ns["load"], ns["stretcher"]

out = {}
for stem in stems:
    with fits.open(F / "real" / f"{stem}.fits") as f:
        raw = f[0].data.astype(np.float32)
    raw = raw[0] if raw.ndim == 3 else raw
    uncovered = float(np.mean(~np.isfinite(raw) | (raw == 0)))
    x = load(stem); s = stretcher(x)
    for name, plane in (("denoised", freetools.denoise(x)), ("plain", x)):
        u = s(plane)
        lo, med = float(u.min()), float(np.median(u))
        out.setdefault(stem, {"uncovered_linear": uncovered})[name] = {
            "min": lo, "median": med, "median_minus_min": med - lo, "stretched_by_darkstar": (med - lo) < 0.125,
            "zero_share": float(np.mean(u == 0)), "one_share": float(np.mean(u == 1))}
    print(stem, json.dumps(out[stem]), flush=True)
    (HERE / f"branch-{stems[0]}.json").write_text(json.dumps(out, indent=1))
