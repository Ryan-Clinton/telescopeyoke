"""Phase 1: the planted stars (second version's runs) measured again by projection, per source. Writes starplant3.json and .csv.

R_psf = <(with - without), s> / <s, s> over 31 px, s the exact clipped injection, after the rim's median is
taken off; with the signed sum, the absolute error, the core ratio, the change outside every injection,
the nearest injection (their patches overlap under 45 px) and a flag for a vanishing denominator.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
import starplant as P  # noqa: E402

HERE = Path(__file__).parent; book = json.loads((P.OUT / "inputs.json").read_text()); get = lambda p: np.squeeze(fits.getdata(p)).astype(np.float32)
yy, xx = np.mgrid[-15:16, -15:16]; RIM = (np.hypot(yy, xx) > 12); rows, res = [], {}
for stem, b in book.items():
    u, v = get(P.PLAIN / f"{stem}.fits"), get(P.OUT / f"{stem}.fits"); o, q = (get(R.CONFIG["runs"] / P.newest(p, stem) / "out.fits") for p in ("v1248-inst", "v1248-starplant2"))
    s, d = v - u, q - o; pts = np.array([(r, c) for r, c, *_ in b["stars"]]); L = []
    for (r, c, a, sky) in b["stars"]:
        sl = np.s_[r - 15:r + 16, c - 15:c + 16]; t, e = s[sl], d[sl] - np.median(d[sl][RIM]); ss = float((t * t).sum()); near = np.hypot(*(pts - (r, c)).T); near = float(near[near > 0].min())
        L.append({"stack": stem, "y": r, "x": c, "height": a, "local_sky": sky, "nearest_injection_px": near, "unreliable": ss < 1e-6,
                  "clipped": bool((v[sl] >= .999).any()), "psf_left": float((e * t).sum() / ss) if ss > 1e-6 else np.nan,
                  "signed_sum": float(e.sum() / t.sum()) if ss > 1e-6 else np.nan, "abs_error": float(np.abs(e).sum() / t.sum()) if ss > 1e-6 else np.nan})
    rows += L; away = np.abs(s) < 1e-6
    t3 = np.percentile([x["local_sky"] for x in L], [33.3, 66.7]); g = {"n": len(L), "unreliable": sum(x["unreliable"] for x in L), "overlapping_under_45px": sum(x["nearest_injection_px"] < 45 for x in L),
         "clipped": sum(x["clipped"] for x in L), "change_outside_mean_abs": float(np.abs(d[away]).mean())}
    for a in P.HEIGHTS:
        z = [x for x in L if x["height"] == a and not x["unreliable"]]; f = np.array([x["psf_left"] for x in z]); k = np.digitize([x["local_sky"] for x in z], t3); iso = np.array([x["nearest_injection_px"] >= 45 for x in z])
        g[str(a)] = {"n": len(z), "median": round(float(np.median(f)), 3), "over_half": round(float(np.mean(f > .5)), 3), "over_half_by_sky_third": [round(float(np.mean(f[k == i] > .5)), 3) for i in range(3)],
                     "over_half_isolated_45px": [int(iso.sum()), round(float(np.mean(f[iso] > .5)), 3) if iso.any() else None], "abs_error_median": round(float(np.median([x["abs_error"] for x in z])), 3)}
    g["height_0.25_rule_met"] = g["0.25"]["median"] <= .1; res[stem] = g
res["AM157-Ha-am"] = {"problem": "missing: too few isolated reference stars; not a pass"}
(HERE / "starplant3.json").write_text(json.dumps(res, indent=1))
with open(HERE / "starplant3.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in x.items()} for x in rows)
ok = [r for r in res.values() if "n" in r]
for a in map(str, P.HEIGHTS):
    print(a, "over half, median of fields", np.median([r[a]["over_half"] for r in ok]), "by sky", [round(float(np.median([r[a]["over_half_by_sky_third"][i] for r in ok])), 3) for i in range(3)], "isolated", np.median([r[a]["over_half_isolated_45px"][1] for r in ok if r[a]["over_half_isolated_45px"][1] is not None]))
print("overlapping", [r["overlapping_under_45px"] for r in ok], "outside change", [round(r["change_outside_mean_abs"], 5) for r in ok])
