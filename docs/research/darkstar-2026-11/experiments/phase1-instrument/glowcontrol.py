"""Phase 1: the glow measure (glow_kept, stars.py's projection on four wide blobs) on known answers. Writes glowcontrol.json."""
import json
from pathlib import Path
import numpy as np
import scipy.ndimage as N

rows = cols = 1500; y, x = np.mgrid[0:rows, 0:cols].astype(np.float32); r = np.random.default_rng(11); glow = np.zeros((rows, cols))
for cy, cx in r.uniform(.15, .85, (4, 2)) * (rows, cols):
    glow += np.exp(-((y - cy) ** 2 + (x - cx) ** 2) / (2 * 60. ** 2))
glow /= glow.max(); c0 = .06 * glow; w = glow > .3; base = .1 + np.random.default_rng(3).normal(0, .01, glow.shape)


def m(d):
    d, c = N.gaussian_filter(d, 1.5), N.gaussian_filter(c0, 1.5)
    return {"glow_kept": round(float((d[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
            "abs_error": round(float(np.abs(d[w] - c[w]).sum() / c[w].sum()), 3),
            "far_level": round(float(np.median(d[glow < .01])), 4)}


res = {k: m(v) for k, v in {"100%": c0, "75%": .75 * c0, "50%": .5 * c0, "10%": .1 * c0, "removed": 0 * c0, "kept, offset 0.01": c0 + .01,
                            "both rescaled x0.8 (base too)": .8 * (base + c0) - .8 * base,
                            "mixed signs, mean 50%": c0 * np.where((np.arange(cols) // 40) % 2 == 0, 1.5, -.5)}.items()}
(Path(__file__).parent / "glowcontrol.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
