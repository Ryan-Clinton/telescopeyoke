"""Phase 2 experiment 7: which preparation leaves faint stars. `python prep.py make STEM...`, runner.py, `python prep.py measure STEM...`.

Stars in the field's own shape are planted in the LINEAR stack (heights 10, 30, 100, 300 x its noise, 240 a field, seed 61), then four preparations are
made with and without them: A linear scaled, B our stretch, C denoised linear scaled, D denoised and stretched. The stretch constants are
the plain stack's for both. left = projection of (Dark Star with - without) on the planted difference as it went in, in that domain.
Writes prep.json.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent)); import causal as C  # noqa: E402
import dsresearch as R  # noqa: E402
import starplant as P  # noqa: E402

ns = {"__file__": str(R.CONFIG["stars_py"])}; exec(R.CONFIG["stars_py"].read_text().split("results = {}")[0], ns)
HE = (10, 30, 100, 300)


def psf_of(stem):
    """The second planted version's shape (PROTOCOL of phase 1), recovered from its frozen plant of height 0.25 (its brightest)."""
    from astropy.io import fits
    u, v = (np.squeeze(fits.getdata(p / f"{stem}.fits")).astype(np.float32) for p in (P.PLAIN, P.OUT)); b = json.loads((P.OUT / "inputs.json").read_text())[stem]["stars"]
    cut = [(v - u)[r - 15:r + 16, c - 15:c + 16] / .25 for r, c, a, _ in b if a == .25 and (v[r - 15:r + 16, c - 15:c + 16] < .99).all()]
    return np.median(cut, axis=0)


def constants(x):
    sky = float(np.median(x)); noise = 1.4826 * float(np.median(np.abs(x - sky))) + 1e-6; return sky, 3 * noise, noise


def make(stem):
    import freetools
    x = ns["load"](stem); sky, soft, noise = constants(x); s = ns["stretcher"](x); psf = psf_of(stem); rng = np.random.default_rng(61); pts = []
    # High-pass noise, so nebula counts little
    import scipy.ndimage as N
    hp = x - N.gaussian_filter(x, 2); sg = 1.4826 * float(np.median(np.abs(hp - np.median(hp)))); rows = [q for q in csv.DictReader(open(P.HERE / "catalogues" / f"{stem}.csv"))]
    occ = np.array([(float(q["y"]), float(q["x"])) for q in rows]); y = x.copy()
    for _ in range(200000):
        r, c = int(rng.integers(60, x.shape[0] - 60)), int(rng.integers(60, x.shape[1] - 60))
        if np.min(np.hypot(occ[:, 0] - r, occ[:, 1] - c)) < 20 or (pts and min(np.hypot(p[0] - r, p[1] - c) for p in pts) < 50):
            continue
        pts.append([r, c, HE[len(pts) % 4]]); y[r - 15:r + 16, c - 15:c + 16] += HE[(len(pts) - 1) % 4] * sg * psf
        if len(pts) == 240:
            break
    lo, hi = float(np.percentile(x, .05)), float(np.percentile(x, 99.99)); sc = lambda a: np.clip((a - lo) / (hi - lo), 0, 1).astype(np.float32); cases = []
    for tag, a in (("w0", x), ("w1", y)):
        dn = freetools.denoise(a)
        for prep, v in (("A", sc(a)), ("B", s(a)), ("C", sc(dn)), ("D", s(dn))):
            n = f"prep-{stem}-{prep}-{tag}"; np.save(C.INP / f"{n}.npy", v); cases.append({"id": n, "input": str(C.INP / f"{n}.npy"), "branch": "auto"})
    (C.INP / f"prep-{stem}.json").write_text(json.dumps({"stars": pts, "noise_hp": sg, "sky": sky, "soft": soft, "noise": noise})); p = C.INP / "casesprep.json"; old = json.loads(p.read_text()) if p.exists() else []
    p.write_text(json.dumps(old + cases)); print(stem, "made", len(pts), flush=True)


def measure(stem):
    b = json.loads((C.INP / f"prep-{stem}.json").read_text()); out = {}
    for prep in "ABCD":
        i0, i1 = (np.load(C.INP / f"prep-{stem}-{prep}-{t}.npy") for t in ("w0", "w1")); o0, o1 = (C.get(f"prep-{stem}-{prep}-{t}")[0]["final"] for t in ("w0", "w1")); m = C.get(f"prep-{stem}-{prep}-w0")[1]
        g = {}
        for h in HE:
            f = []
            for r, c, k in b["stars"]:
                if k != h:
                    continue
                sl = np.s_[r - 20:r + 21, c - 20:c + 21]; rim = np.hypot(*np.mgrid[-20:21, -20:21]) > 15; t, d = (i1 - i0)[sl], (o1 - o0)[sl]; ss = float((t * t).sum())
                if ss > 1e-9 and not (i1[sl] >= .999).any():
                    f.append(float(((d - np.median(d[rim])) * t).sum() / ss))
            f = np.array(f); g[str(h)] = {"n": len(f), "median_left": round(float(np.median(f)), 3) if len(f) else None, "over_half": round(float(np.mean(f > .5)), 3) if len(f) else None}
        out[prep] = {"stretched_by_darkstar": m["stretched"], **g}
    print(stem, {p: {h: out[p][h]["over_half"] for h in map(str, HE)} for p in "ABCD"}, {p: out[p]["stretched_by_darkstar"] for p in "ABCD"}, flush=True); return out


if __name__ == "__main__":
    if sys.argv[1] == "make":
        for s in sys.argv[2:]:
            make(s)
    else:
        (C.HERE / "prep.json").write_text(json.dumps({s: measure(s) for s in sys.argv[2:]}, indent=1, allow_nan=False))
