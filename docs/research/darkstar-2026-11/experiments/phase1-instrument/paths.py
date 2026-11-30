"""Phase 1: the four mono paths compared on the real frozen inputs. `python paths.py STEM...` after the runs.

A: the instrumented default; B, C, D: variants mpc, colour, direct. Reports run time, largest and mean difference from A,
the largest B-D difference, and the star measure on the same catalogue objects. Writes paths.json.
"""
import json
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
HERE = Path(__file__).parent


def newest(prefix, stem):
    g = [json.loads(p.read_text()) for p in R.RECORDS.glob(f"{prefix}-{stem}-*.json")]
    g = [x for x in g if x["valid"] and x["stem"] == stem]
    return max(g, key=lambda x: x["started"]) if g else None


res = {}
for stem in sys.argv[1:]:
    recs = {k: newest(p, stem) for k, p in (("A", "v1248-inst"), ("B", "v1248-mpc"), ("C", "v1248-colour"), ("D", "v1248-direct"))}
    if not all(recs.values()):
        res[stem] = {"problem": [k for k, v in recs.items() if not v]}; print(stem, res[stem]); continue
    o = {k: np.squeeze(fits.getdata(R.CONFIG["runs"] / v["run_id"] / "out.fits")).astype(np.float32) for k, v in recs.items()}
    res[stem] = {"seconds": {k: v["seconds"] for k, v in recs.items()}, "runs": {k: v["run_id"] for k, v in recs.items()},
                 "max_diff_from_A": {k: float(np.abs(o[k] - o["A"]).max()) for k in "BCD"},
                 "mean_diff_from_A": {k: float(np.abs(o[k] - o["A"]).mean()) for k in "BCD"},
                 "B_vs_D_max": float(np.abs(o["B"] - o["D"]).max()), "B_D_identical": recs["B"].get("output_array_sha256") == recs["D"].get("output_array_sha256"),
                 "star_scores": {k: v["scores"] for k, v in recs.items()}}
    print(stem, res[stem]["B_vs_D_max"], res[stem]["max_diff_from_A"], res[stem]["seconds"], flush=True)
(HERE / "paths.json").write_text(json.dumps(res, indent=1))
