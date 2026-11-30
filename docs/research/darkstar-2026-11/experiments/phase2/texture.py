"""Phase 2 experiment 8: nebula brightness against texture. `python texture.py make`, runner.py, `python texture.py measure`. Writes texture.json."""
import json
import sys
from pathlib import Path

import numpy as np
import scipy.ndimage as N

sys.path.insert(0, str(Path(__file__).parent)); import causal as C  # noqa: E402
import synth2 as S  # noqa: E402

VAR = {f"s{s}-m{m:g}-t{t:g}{x}": (s, m, t, x) for s in (31, 32) for m, t, x in
       [(m, t, "") for m in (.03, .25) for t in (.015, .125)] + [(.25, .125, "-smooth8"), (.25, .125, "-only8")]}


def build(name):
    s, m, t, x = VAR[name]; z, src = C.load(f"s{s}-n0.1-w5")                       # same noise, stars, knots, lines
    f = z["neb"].astype(np.float64); f = (f - f.mean()) / f.std(); sm = N.gaussian_filter(f, 8)
    f = sm if x == "-smooth8" else (f - sm) if x == "-only8" else f; f = (f - f.mean()) / f.std() if x else f
    neb = np.clip(m + t * f, 0, None).astype(np.float32); B = np.clip(S.SKY + neb + z["K"] + z["L"] + z["noise"], 0, 1); full = np.clip(S.SKY + neb + z["K"] + z["L"] + z["noise"] + z["S"], 0, 1)
    return B, full, z["K"], src


def make():
    cases = []
    for n in VAR:
        B, full, _, _ = build(n); np.save(C.INP / f"{n}.npy", full.astype(np.float32))
        for br in ("on", "off"):
            cases.append({"id": f"{n}__{br}", "input": str(C.INP / f"{n}.npy"), "branch": br})
    (C.INP / "cases8.json").write_text(json.dumps(cases)); print(len(cases))


def measure():
    res = {}
    for n in VAR:
        B, full, K, src = build(n); res[n] = {"clipped_floor_share": float(np.mean(full <= 0))}
        for br in ("on", "off"):
            d = C.get(f"{n}__{br}")[0]["final"]; R_ = []
            for kind, y, x, h, q in src:
                r, c = int(round(y)), int(round(x)); sl = np.s_[r - C.H:r + C.H + 1, c - C.H:c + C.H + 1]; star = kind == "star"
                R_.append({"height": h, "kind": kind, "sat": bool((full[sl] >= .999).any()), "final": C.patch(d - (B if star else B - K), (full - B) if star else K, sl)[0]})
            res[n][br] = C.summary(R_, "final")
        print(n, {b: {h: (res[n][b][h]["stars_over_half"], res[n][b][h]["knots_median"]) for h in ("0.02-0.05", "0.05-0.1")} for b in ("on", "off")}, flush=True)
    (C.HERE / "texture.json").write_text(json.dumps(res, indent=1, allow_nan=False))


if __name__ == "__main__":
    {"make": make, "measure": measure}[sys.argv[1]]()
