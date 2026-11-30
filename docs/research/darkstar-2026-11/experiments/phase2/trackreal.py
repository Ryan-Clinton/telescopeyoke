"""Phase 2, tracking on real stacks: planted stars (prep.py's D) left in the network's own domain against the final image. Writes trackreal.json."""
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import causal as C  # noqa: E402

rim = np.hypot(*np.mgrid[-20:21, -20:21]) > 15; res = {}
for stem in sys.argv[1:]:
    b = json.loads((C.INP / f"prep-{stem}.json").read_text()); (a, ma), (z, mz) = C.get(f"prep-{stem}-D-w0"), C.get(f"prep-{stem}-D-w1"); i0, i1 = (np.load(C.INP / f"prep-{stem}-D-{t}.npy") for t in ("w0", "w1")); g = {}
    if ma["stretched"] != mz["stretched"]:
        res[stem] = {"problem": "branch differs between the pair"}; continue
    for h in (10, 30, 100):
        N_, F = [], []
        for r, c, k in b["stars"]:
            sl = np.s_[r - 20:r + 21, c - 20:c + 21]
            if k != h or (i1[sl] >= .999).any():
                continue
            dn, tn = (z["net"] - a["net"])[sl], (z["net_in"] - a["net_in"])[sl]
            for L, t, d in ((N_, tn, dn), (F, (i1 - i0)[sl], (z["final"] - a["final"])[sl])):
                L.append(float(((d - np.median(d[rim])) * t).sum() / (t * t).sum()))
        g[str(h)] = {"n": len(F), "network_over_half": round(float(np.mean(np.array(N_) > .5)), 3), "final_over_half": round(float(np.mean(np.array(F) > .5)), 3), "median_abs_difference": round(float(np.median(np.abs(np.array(N_) - np.array(F)))), 4)}
    res[stem] = g; print(stem, ma["stretched"], g, flush=True)
(C.HERE / "trackreal.json").write_text(json.dumps(res, indent=1, allow_nan=False))
