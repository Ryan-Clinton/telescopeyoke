"""Phase 2 experiments 1 to 6 on exact-truth scenes: `python causal.py make`, runner.py, `python causal.py measure`.

Uses phase1-instrument/synth2.py (beside it on the desktop). Every input is written as .npy with its SHA-256 in
cases.json. Measures: projection of (output - starless reference) on the exact part, the patch rim's median taken
off; in the final image, and in the network's domain with the same stretch applied to the truth. Writes causal.json, causal.csv.
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import scipy.ndimage as N

sys.path.insert(0, str(Path(__file__).parent)); import synth2 as S  # noqa: E402

ROOT = S.R.HOME / "freetools/stars/phase2"; INP = ROOT / "in"; OUT = ROOT / "out"; HERE = Path(__file__).parent
H = S.HALF; DY, DX = np.mgrid[-H:H + 1, -H:H + 1]; RIM = np.hypot(DY, DX) > 15


def mtf(x, mn, md, tm=.25):
    """The engine's forward stretch with given constants, for the truth."""
    x = x - mn
    return np.clip(((md - 1) * tm * x) / (md * (tm + x - 1) - tm * x), 0, 1)


def load(name):
    z = dict(np.load(S.PARTS / f"{name}.npz")); return z, json.loads((S.PARTS / f"{name}.json").read_text())["sources"]


def morph():
    """Elongated Gaussians, 3 of each: shape 1..20, height .05...4, FWHM 5.9 and 11.8 px across, on nebula 0.1."""
    z, _ = load("s31-n0.1-w5"); base = np.clip(S.SKY + z["neb"] + z["noise"], 0, 1); r = np.random.default_rng(51); L = []; tot = np.zeros_like(base)
    boxes = []
    todo = [(fw, a, h) for fw in (5.9, 11.8) for a in (20, 8, 4, 2, 1) for h in (.05, .1, .2, .4) for _ in range(3)]
    for fw, a, h in todo:
        R_ = int(min(1.3 * fw * a / 2 + 2 * fw, 150)) + 8
        for _t in range(4000):
            y, x = r.uniform(R_ + 10, S.SIZE - R_ - 10, 2)
            if all(np.hypot(y - b[0], x - b[1]) > .75 * (R_ + b[2]) for b in boxes):
                boxes.append((y, x, R_)); t = r.uniform(0, np.pi); rr, cc = int(y), int(x); yy, xx = np.ogrid[rr - R_:rr + R_ + 1, cc - R_:cc + R_ + 1]
                al = (xx - x) * np.cos(t) + (yy - y) * np.sin(t); ac = -(xx - x) * np.sin(t) + (yy - y) * np.cos(t); sg = fw / 2.355
                tot[rr - R_:rr + R_ + 1, cc - R_:cc + R_ + 1] += (h * np.exp(-ac ** 2 / (2 * sg ** 2) - al ** 2 / (2 * (sg * a) ** 2))).astype(np.float32)
                L.append({"y": float(y), "x": float(x), "t": float(t), "fwhm": fw, "aspect": a, "height": h, "R": R_}); break
    return base.astype(np.float32), np.clip(base + tot, 0, 1).astype(np.float32), L


def make():
    INP.mkdir(parents=True, exist_ok=True); cases = []

    def put(name, arr):
        p = INP / f"{name}.npy"; np.save(p, arr.astype(np.float32)); return str(p), hashlib.sha256(arr.astype(np.float32).tobytes()).hexdigest()

    def add(i, name, **k):
        p = str(INP / f"{name}.npy"); cases.append({"id": i, "input": p, "branch": "auto", **k})
    sha = {}
    for n in S.SCENES:
        z, _ = load(n); p, sha[n] = put(n, z["full"]); put(f"{n}-starless", z["B"])
        for br in ("on", "off"):
            add(f"{n}__{br}", n, branch=br)
        add(f"{n}__on-exact", n, branch="on", inverse="exact")
        add(f"{n}__auto", n, branch="auto")
    z, _ = load("s31-n0.03-w5")
    for pd in (.1, .2):
        f = np.clip(S.SKY + z["neb"] + z["K"] + z["L"] + z["noise"] + pd, 0, 1); _, sha[f"ped{pd}"] = put(f"ped{pd}", np.clip(f + z["S"], 0, 1)); put(f"ped{pd}-starless", f)
        for br in ("on", "off"):
            add(f"ped{pd}__{br}", f"ped{pd}", branch=br)
    b, f, L = morph(); (INP / "morph.json").write_text(json.dumps(L)); put("morph-base", b); put("morph", f)
    for br in ("on", "off"):
        add(f"morph__{br}", "morph", branch=br); add(f"morph-base__{br}", "morph-base", branch=br)
    z, _ = load("s31-n0.1-w5"); c = np.s_[824:1224, 824:1224]
    for lv in ("0.03", "0.25"):
        z2, _ = load(f"s31-n{lv}-w5"); a = z2["full"].copy(); a[c] = z["full"][c]; put(f"ctx{lv}", a); add(f"ctx{lv}__off", f"ctx{lv}", branch="off")
    put("shift37", np.roll(z["full"], (37, 37), (0, 1))); add("shift37__off", "shift37", branch="off")
    # the engine's own direct output for the auto case, for the identity check
    (INP / "cases.json").write_text(json.dumps(cases, indent=1)); (INP / "sha.json").write_text(json.dumps(sha, indent=1)); print(len(cases), "cases", len(L), "shapes")


def patch(d, t, sl):
    e = d[sl] - np.median(d[sl][RIM]); s = t[sl]; ss = float((s * s).sum())
    return (float((e * s).sum() / ss), float(np.abs(e).sum() / s.sum())) if ss > 1e-9 else (np.nan, np.nan)


def get(i):
    z = np.load(OUT / f"{i}.npz"); return z, json.loads((OUT / f"{i}.json").read_text())


def summary(rows, key):
    out = {}
    for lo, hi in ((.02, .05), (.05, .1), (.1, .2), (.2, .9)):
        x = np.array([r[key] for r in rows if lo <= r["height"] < hi and r["kind"] == "star" and not r["sat"]])
        k = np.array([r[key] for r in rows if lo <= r["height"] < hi and r["kind"] == "knot"])
        out[f"{lo}-{hi}"] = {"stars_over_half": round(float(np.mean(x > .5)), 3), "stars_median": round(float(np.median(x)), 3), "n": len(x), "knots_median": round(float(np.median(k)), 3) if len(k) else None}
    return out


def measure():
    res, rows = {"identity": {}}, []
    for n in S.SCENES:                                            # identity with the engine's direct output (Phase 1 variant D)
        d = S.newest("v1248-synth2-direct", n)
        if d:
            o = np.squeeze(S.fits.getdata(S.R.CONFIG["runs"] / d / "out.fits")).astype(np.float32); res["identity"][n] = float(np.abs(o - get(f"{n}__auto")[0]["final"]).max())
    for n in S.SCENES:
        z, src = load(n); res[n] = {}
        for br in ("on", "off", "on-exact"):
            r, m = get(f"{n}__{br}"); fin, net, stretch = r["final"], r["net"], m["stretched"]; R_ = []
            tn, tb = (mtf(z["full"], m["min"], m["median"]), mtf(z["B"], m["min"], m["median"])) if stretch else (z["full"], z["B"])
            for i, (kind, y, x, h, q) in enumerate(src):
                rr, cc = int(round(y)), int(round(x)); sl = np.s_[rr - H:rr + H + 1, cc - H:cc + H + 1]; star = kind == "star"
                t = z["Sc"] if star else z["K"]; ref = z["B"] if star else z["B"] - z["K"]; tt = tn - tb if star else tb - (mtf(np.clip(z["B"] - z["K"], 0, 1), m["min"], m["median"]) if stretch else z["B"] - z["K"])
                refn = tb if star else (mtf(np.clip(z["B"] - z["K"], 0, 1), m["min"], m["median"]) if stretch else ref)
                f, ab = patch(fin - ref, t, sl); nn, _ = patch(net - refn, tt, sl)
                R_.append({"scene": n, "branch": br, "id": i, "kind": kind, "height": h, "level": float(np.median(z["B"][sl][RIM])), "sat": bool((z["full"][sl] >= .999).any()), "final": f, "network": nn, "abs": ab})
            res[n][br] = {"stretched": stretch, "final": summary(R_, "final"), "network": summary(R_, "network")}; rows += R_
    for pd in (.1, .2):
        z, src = load("s31-n0.03-w5"); full, B = np.load(INP / f"ped{pd}.npy"), np.load(INP / f"ped{pd}-starless.npy"); res[f"ped{pd}"] = {}
        for br in ("on", "off"):
            r, m = get(f"ped{pd}__{br}"); R_ = []
            for kind, y, x, h, q in src:
                if kind == "star":
                    rr, cc = int(round(y)), int(round(x)); sl = np.s_[rr - H:rr + H + 1, cc - H:cc + H + 1]; R_.append({"height": h, "kind": "star", "sat": bool((full[sl] >= .999).any()), "final": patch(r["final"] - B, full - B, sl)[0]})
            res[f"ped{pd}"][br] = summary(R_, "final")
        a, b = get(f"ped{pd}__on")[0]["net_in"], get("s31-n0.03-w5__on")[0]["net_in"]; res[f"ped{pd}"]["network_input_vs_no_pedestal_on_max"] = float(np.abs(a - b).max())
    L = json.loads((INP / "morph.json").read_text()); tot = np.load(INP / "morph.npy"); base = np.load(INP / "morph-base.npy"); res["morph"] = {}
    for br in ("on", "off"):
        o, b = get(f"morph__{br}")[0]["final"], get(f"morph-base__{br}")[0]["final"]; T = []
        for m in L:
            rr, cc, R_ = int(m["y"]), int(m["x"]), m["R"]; yy, xx = np.ogrid[rr - R_:rr + R_ + 1, cc - R_:cc + R_ + 1]; sl = np.s_[rr - R_:rr + R_ + 1, cc - R_:cc + R_ + 1]
            al = (xx - m["x"]) * np.cos(m["t"]) + (yy - m["y"]) * np.sin(m["t"]); ac = -(xx - m["x"]) * np.sin(m["t"]) + (yy - m["y"]) * np.cos(m["t"]); sg = m["fwhm"] / 2.355
            own = m["height"] * np.exp(-ac ** 2 / (2 * sg ** 2) - al ** 2 / (2 * (sg * m["aspect"]) ** 2)); w = own > .2 * m["height"]; band = (own < .02 * m["height"]) & (tot[sl] - base[sl] < .02 * m["height"]); d = (o - b)[sl]; d = d - np.median(d[band]) if band.any() else d
            T.append({**m, "kept": float((d[w] * own[w]).sum() / (own[w] ** 2).sum())})
        g = {}
        for fw in (5.9, 11.8):
            for a in (1, 2, 4, 8, 20):
                for h in (.05, .1, .2, .4):
                    k = [t["kept"] for t in T if t["fwhm"] == fw and t["aspect"] == a and t["height"] == h]
                    if k:
                        g[f"fwhm{fw} aspect{a} h{h}"] = {"kept": round(float(np.median(k)), 3), "n": len(k)}
        res["morph"][br] = g
    z, src = load("s31-n0.1-w5"); base_r = get("s31-n0.1-w5__off")[0]["final"]; res["context"] = {}
    for tag in ("ctx0.03", "ctx0.25", "shift37"):
        r = get(f"{tag}__off")[0]["final"]
        if tag == "shift37":
            r = np.roll(r, (-37, -37), (0, 1))
        D = []
        for kind, y, x, h, q in src:
            inner = 844 < y < 1204 and 844 < x < 1204
            if kind == "star" and h < .2 and (inner if tag != "shift37" else 80 < y < 1950 and 80 < x < 1950):
                rr, cc = int(round(y)), int(round(x)); sl = np.s_[rr - H:rr + H + 1, cc - H:cc + H + 1]; D.append((patch(r - z["B"], z["Sc"], sl)[0], patch(base_r - z["B"], z["Sc"], sl)[0]))
        D = np.array(D); res["context"][tag] = {"n": len(D), "median_left": [round(float(np.median(D[:, i])), 3) for i in (0, 1)], "over_half": [round(float(np.mean(D[:, i] > .5)), 3) for i in (0, 1)], "median_abs_change_per_star": round(float(np.median(np.abs(D[:, 0] - D[:, 1]))), 3)}
    (HERE / "causal.json").write_text(json.dumps(res, indent=1, allow_nan=False))
    with open(HERE / "causal.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()} for r in rows)
    print("identity", max(res["identity"].values()))
    for n in S.SCENES:
        print(n, {b: ({h: res[n][b]["final"][h]["stars_over_half"] for h in ("0.02-0.05", "0.05-0.1")}, "net", {h: res[n][b]["network"][h]["stars_over_half"] for h in ("0.02-0.05", "0.05-0.1")}, "knot.05-.1", res[n][b]["final"]["0.05-0.1"]["knots_median"]) for b in ("on", "off", "on-exact")}, flush=True)
    for k in ("ped0.1", "ped0.2", "context"):
        print(k, json.dumps(res[k]))
    for br in ("on", "off"):
        print("morph", br, {k: v["kept"] for k, v in res["morph"][br].items()})


if __name__ == "__main__":
    {"make": make, "measure": measure}[sys.argv[1]]()
