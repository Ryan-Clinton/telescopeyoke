"""Phase 1: synthetic fields, light left by true star height, with the unclipped, isolated stars only.

Run beside synthmeasure.py. Also the returned-unchanged and perfect controls on the same stars,
and the stretch decision each input takes. Writes synthsplit.json.
"""
import json
import numpy as np
from synthmeasure import SYN, HERE, R, fits, heights, latest

truth = np.array(json.loads((SYN / "stars.json").read_text()))
sep = np.hypot(truth[:, None, 0] - truth[None, :, 0], truth[:, None, 1] - truth[None, :, 1]); np.fill_diagonal(sep, 9e9)
inside = (truth[:, :2] > 30).all(1) & (truth[:, :2] < 2970).all(1); alone = inside & (sep.min(1) > 30)
res = {}
for level in ("0.03", "0.1", "0.25"):
    u = fits.getdata(SYN / f"synth-n{level}.fits").astype(np.float32)
    o = np.squeeze(fits.getdata(R.CONFIG["runs"] / latest(f"synth-n{level}") / "out.fits")).astype(np.float32)
    ok = alone & np.array([u[int(r), int(c)] < 0.98 for r, c, _ in truth])
    pts = truth[ok, :2].astype(int); h = truth[ok, 2]; expect = heights(u, pts)
    left = heights(o, pts) / np.where(np.abs(expect) > 0, expect, np.nan)
    res[level] = {"median_minus_min": float(np.median(u - u.min())), "stretched": bool(np.median(u - u.min()) < .125), "by_height": {}}
    for lo, hi in ((.02, .05), (.05, .1), (.1, .2), (.2, .4), (.4, .9)):
        s = (h >= lo) & (h < hi); x = left[s]
        res[level]["by_height"][f"{lo}-{hi}"] = {"n": int(s.sum()), "median": round(float(np.median(x)), 3), "p90": round(float(np.percentile(x, 90)), 3),
                                               "share_over_half": round(float(np.mean(x > .5)), 3)}
    print(level, json.dumps(res[level]), flush=True)
(HERE / "synthsplit.json").write_text(json.dumps(res, indent=1))
