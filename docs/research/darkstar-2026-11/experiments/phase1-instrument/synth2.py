"""Phase 1, second version: synthetic scenes with every part kept, measured against the exact truth.

`python synth2.py make`, then runs, then `python synth2.py measure TAG` (PROTOCOL.md, "Second
synthetic scenes"). Nothing is read from disk: publishable. Each scene is
sky + nebula + knots + filaments + noise (B, the starless truth, noise included) + stars (S, the
exact clipped contribution). Every part is saved (parts/SCENE.npz), so a star's or a knot's
residue is a projection of (output - its known reference) onto the part itself, not an aperture.
"""
import csv, json, sys, time
from pathlib import Path
import numpy as np
from astropy.io import fits
import scipy.ndimage as N

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
OUT = R.HOME / "freetools/stars/phase1-frozen-synth2"; PARTS = R.HOME / "freetools/stars/phase1-synth2-parts"; HERE = Path(__file__).parent
SIZE, SKY, NOISE, HALF = 2048, 0.08, 0.01, 20
# name: (seed, nebula level, star FWHM px, correlated noise sigma px). Each scene pair shares only the seed.
SCENES = {f"s{s}-n{lv:g}-w{w:g}{'-cn' if cn else ''}": (s, lv, w, cn) for s, lv, w, cn in
          [(s, lv, 5., 0) for s in (31, 32) for lv in (.03, .1, .25)] + [(31, .1, 3.5, 0), (31, .1, 8., 0), (31, .1, 5., 1.2)]}


def moffat(dy, dx, fwhm, q=1., t=0.):
    a = fwhm / (2 * np.sqrt(2 ** (1 / 3) - 1)); u, v = dx * np.cos(t) + dy * np.sin(t), -dx * np.sin(t) + dy * np.cos(t)
    return (1 + (u ** 2 + (v / q) ** 2) / a ** 2) ** -3


def gauss(dy, dx, fwhm):
    return np.exp(-(dy ** 2 + dx ** 2) / (2 * (fwhm / 2.355) ** 2))


def places(rng, n, taken, gap):
    out = []
    for _ in range(400000):
        p = rng.uniform(45, SIZE - 45, 2)
        if all((p[0] - t[0]) ** 2 + (p[1] - t[1]) ** 2 >= gap ** 2 for t in taken):
            taken.append(p); out.append(p)
            if len(out) == n:
                break
    return out


def stamp(img, y, x, f):
    r, c = int(round(y)), int(round(x)); yy, xx = np.ogrid[r - HALF:r + HALF + 1, c - HALF:c + HALF + 1]
    img[r - HALF:r + HALF + 1, c - HALF:c + HALF + 1] += f(yy - y, xx - x)


def build(name):
    seed, level, fwhm, cn = SCENES[name]; r = np.random.default_rng(seed)
    ky = np.fft.fftfreq(SIZE)[:, None]; kx = np.fft.rfftfreq(SIZE)[None, :]; k = np.hypot(ky, kx); k[0, 0] = 1
    spec = (r.normal(size=k.shape) + 1j * r.normal(size=k.shape)) * k ** -1.5; spec[0, 0] = 0
    f = np.fft.irfft2(spec, s=(SIZE, SIZE)); neb = np.clip(level + .5 * level * (f - f.mean()) / f.std(), 0, None).astype(np.float32)
    noise = r.normal(0, 1, (SIZE, SIZE))
    if cn:
        noise = N.gaussian_filter(noise, cn); noise /= noise.std()
    noise = (NOISE * noise).astype(np.float32); taken = []
    heights = np.exp(r.uniform(np.log(.02), np.log(.9), 420)); src = []
    S, K, L = (np.zeros((SIZE, SIZE), np.float32) for _ in range(3))
    for (y, x), h in zip(places(r, 420, taken, 42), heights):
        q, t = (float(r.uniform(.75, 1)), float(r.uniform(0, np.pi))) if r.random() < .25 else (1., 0.)
        stamp(S, y, x, lambda a, b, h=h, q=q, t=t: (h * moffat(a, b, fwhm, q, t)).astype(np.float32)); src.append(("star", y, x, h, q))
    for (y, x), w, h in zip(places(r, 160, taken, 42), r.choice([fwhm, 1.6 * fwhm], 160), np.exp(r.uniform(np.log(.02), np.log(.3), 160))):
        stamp(K, y, x, lambda a, b, w=w, h=h: (h * gauss(a, b, w)).astype(np.float32)); src.append(("knot", y, x, h, float(w / fwhm)))
    yy, xx = np.mgrid[0:SIZE, 0:SIZE].astype(np.float32); line_meta = []
    for i, (w, h) in enumerate([(w, h) for w in (1.5, 2.5, 5.) for h in (.03, .06, .15)]):
        cy, cx = r.uniform(.15, .85, 2) * SIZE; t = float(r.uniform(0, np.pi))
        along = (xx - cx) * np.cos(t) + (yy - cy) * np.sin(t); across = -(xx - cx) * np.sin(t) + (yy - cy) * np.cos(t)
        L += (h * np.exp(-across ** 2 / (2 * w ** 2) - along ** 2 / (2 * 110. ** 2))).astype(np.float32)
        line_meta.append({"sigma_px": w, "fwhm_px": round(2.355 * w, 2), "height": h, "angle_deg": round(np.degrees(t), 1), "y": float(cy), "x": float(cx)})
    B = np.clip(SKY + neb + K + L + noise, 0, 1).astype(np.float32); full = np.clip(SKY + neb + K + L + noise + S, 0, 1).astype(np.float32)
    return {"neb": neb, "noise": noise, "K": K, "L": L, "B": B, "full": full, "Sc": full - B, "S": S}, src, line_meta


def make():
    OUT.mkdir(parents=True, exist_ok=True); PARTS.mkdir(exist_ok=True); b = OUT / "inputs.json"
    book = json.loads(b.read_text()) if b.exists() else {}
    for name in SCENES:
        if (OUT / f"{name}.fits").exists():
            continue
        p, src, lm = build(name); path = OUT / f"{name}.fits"; fits.PrimaryHDU(p["full"]).writeto(path); path.chmod(0o444)
        np.savez_compressed(PARTS / f"{name}.npz", **{k: v for k, v in p.items()})
        m = p["full"] - p["full"].min(); dec = float(np.median(m))
        book[name] = {"file_sha256": R.sha(path), "array_sha256": R.array_sha(p["full"]), "scene": SCENES[name], "median_minus_min": dec,
                      "stretched_by_rule": dec < .125, "clipped_share": float(np.mean(p["S"] + p["B"] > 1)),
                      "parts_sha256": {k: R.array_sha(v) for k, v in p.items()}, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}
        (PARTS / f"{name}.json").write_text(json.dumps({"sources": [list(map(lambda z: z if isinstance(z, str) else float(z), s)) for s in src], "lines": lm}))
        b.write_text(json.dumps(book, indent=1)); print(name, round(dec, 3), flush=True)


def gain(O, B, clear):
    """Output over reference as one straight line on clean pixels: a slope other than 1 is a rescale."""
    o, b = N.gaussian_filter(O, 3)[clear][::7], N.gaussian_filter(B, 3)[clear][::7]
    g, c = np.polyfit(b.astype(np.float64), o.astype(np.float64), 1)  # float32 gave 0.505 for a slope of 1.05
    return float(g), float(c)


def score(O, p, src, lm, name, rows=None):
    """Every source against its own exact reference. raw: projection on the truth; local: the same
    after the change in the patch's clean rim is taken off."""
    B, Sc = p["B"], p["Sc"]; clear = (p["S"] < 5e-4) & (p["K"] < 5e-4) & (p["L"] < 5e-4); g, c0 = gain(O, B, clear)
    dy, dx = np.mgrid[-HALF:HALF + 1, -HALF:HALF + 1]; rim = np.hypot(dy, dx) > 15; st, kn = [], []
    for i, (kind, y, x, h, q) in enumerate(src):
        r, c = int(round(y)), int(round(x)); sl = np.s_[r - HALF:r + HALF + 1, c - HALF:c + HALF + 1]
        t = Sc[sl] if kind == "star" else p["K"][sl]; ref = B[sl] if kind == "star" else (B[sl] - p["K"][sl])
        d = O[sl] - ref; off = float(np.median(d[rim])); ss = float((t ** 2).sum())
        if kind == "star" and t.max() < .3 * h:
            sat = True
        else:
            sat = bool((p["full"][sl] >= .999).any()) if kind == "star" else False
        near = float(ss) < 1e-6
        v = {"scene": name, "id": i, "kind": kind, "y": y, "x": x, "height": h, "q_or_width": q, "saturated": sat, "unreliable": near,
             "local_level": float(np.median(B[sl][rim])), "psf_raw": float((d * t).sum() / ss) if not near else np.nan,
             "psf_local": float(((d - off) * t).sum() / ss) if not near else np.nan,
             "signed_sum": float((d - off).sum() / t.sum()) if not near else np.nan,
             "abs_error": float(np.abs(d - off).sum() / t.sum()) if not near else np.nan, "rim_shift": off}
        # the same patch's noise-only absolute error is in the reference (B holds the noise), so any denoise shows here
        (st if kind == "star" else kn).append(v)
        if rows is not None:
            rows.append(v)
    lines = []
    for m in lm:
        yy, xx = np.ogrid[0:SIZE, 0:SIZE]; t = np.radians(m["angle_deg"])
        along = (xx - m["x"]) * np.cos(t) + (yy - m["y"]) * np.sin(t); across = -(xx - m["x"]) * np.sin(t) + (yy - m["y"]) * np.cos(t)
        own = m["height"] * np.exp(-across ** 2 / (2 * m["sigma_px"] ** 2) - along ** 2 / (2 * 110. ** 2)).astype(np.float32)
        w = (own > .3 * m["height"]) & (p["S"] < 5e-4) & (p["K"] < 5e-4)
        band = (np.abs(across) > 5 * m["sigma_px"] + 6) & (np.abs(across) < 5 * m["sigma_px"] + 26) & (np.abs(along) < 110) & clear
        d = O - (B - own); d = d - np.median(d[band]) if band.any() else d
        lines.append({**m, "kept": float((d[w] * own[w]).sum() / (own[w] ** 2).sum()), "pixels": int(w.sum()),
                      "kept_over_gain": float((d[w] * own[w]).sum() / (own[w] ** 2).sum() / g)})
    return {"gain": g, "offset": c0, "stars": st, "knots": kn, "lines": lines,
            "fine_detail": float(np.var(N.laplace(N.gaussian_filter(O, .7))[clear]) / np.var(N.laplace(N.gaussian_filter(B, .7))[clear]))}


def tidy(res):
    ok = [s for s in res["stars"] if not s["saturated"] and not s["unreliable"]]; out = {"gain": round(res["gain"], 3), "offset": round(res["offset"], 4),
        "fine_detail": round(res["fine_detail"], 3), "excluded": {"saturated": sum(s["saturated"] for s in res["stars"]), "unreliable": sum(s["unreliable"] for s in res["stars"] + res["knots"])}}
    for lo, hi in ((.02, .05), (.05, .1), (.1, .2), (.2, .9)):
        g = [s for s in ok if lo <= s["height"] < hi]; k = [s for s in res["knots"] if lo <= s["height"] < hi]
        if g:
            x = np.array([s["psf_local"] for s in g]); out[f"stars {lo}-{hi}"] = {"n": len(g), "left_median": round(float(np.median(x)), 3), "p10": round(float(np.percentile(x, 10)), 3), "p90": round(float(np.percentile(x, 90)), 3), "over_half": round(float(np.mean(x > .5)), 3), "abs_error_median": round(float(np.median([s["abs_error"] for s in g])), 3)}
        if k:
            x = np.array([s["psf_local"] for s in k]); out[f"knots {lo}-{hi}"] = {"n": len(k), "kept_median": round(float(np.median(x)), 3), "under_half": round(float(np.mean(x < .5)), 3), "fwhm_like_star_kept_median": round(float(np.median([s["psf_local"] for s in k if s["q_or_width"] < 1.3] or [np.nan])), 3)}
    out["lines"] = [{a: (round(b, 3) if isinstance(b, float) else b) for a, b in L.items() if a not in ("y", "x")} for L in res["lines"]]
    return out


def controls():
    name = "s31-n0.1-w5"; z = dict(np.load(PARTS / f"{name}.npz")); meta = json.loads((PARTS / f"{name}.json").read_text()); src, lm = meta["sources"], meta["lines"]
    B, Sc = z["B"], z["Sc"]; blur = N.gaussian_filter(z["full"], 3); sgn = np.where((np.indices(B.shape)[1] // 64) % 2 == 0, .3, -.3).astype(np.float32)
    outs = {"truth": B, "5% left": B + .05 * Sc, "20% left": B + .2 * Sc, "unchanged": z["full"], "black": 0 * B, "blur": blur, "+-30%": B + sgn * Sc,
            "stars removed, knots erased": B - z["K"], "stars removed, knots half": B - .5 * z["K"], "lines half": B - .5 * z["L"],
            "truth x0.8": .8 * B, "truth +0.01": B + .01, "denoised truth": N.gaussian_filter(B, .8)}
    res = {k: tidy(score(v.astype(np.float32), z, src, lm, name)) for k, v in outs.items()}
    (HERE / "synth2-controls.json").write_text(json.dumps(res, indent=1))
    for k, v in res.items():
        print(k, "gain", v["gain"], "| stars .1-.2", v.get("stars 0.1-0.2", {}).get("left_median"), "| stars .02-.05", v.get("stars 0.02-0.05", {}).get("left_median"), "| knots .1-.2", v.get("knots 0.1-0.2", {}).get("kept_median"), "| line w2.5 h.15", [L["kept"] for L in v["lines"] if L["sigma_px"] == 2.5 and L["height"] == .15], "gain-corrected", [L["kept_over_gain"] for L in v["lines"] if L["sigma_px"] == 2.5 and L["height"] == .15], "fine", v["fine_detail"], flush=True)


def newest(prefix, name):
    g = [json.loads(q.read_text()) for q in R.RECORDS.glob(f"{prefix}-{name}-*.json")]
    g = [x for x in g if x["valid"] and x["stem"] == name]
    return max(g, key=lambda x: x["started"])["run_id"] if g else None


def measure(prefix, label):
    res, rows = {}, []
    for name in SCENES:
        rid = newest(prefix, name)
        if not rid:
            res[name] = {"problem": "no valid run"}; continue
        O = np.squeeze(fits.getdata(R.CONFIG["runs"] / rid / "out.fits")).astype(np.float32); z = dict(np.load(PARTS / f"{name}.npz")); meta = json.loads((PARTS / f"{name}.json").read_text())
        res[name] = {"run": rid, **tidy(score(O, z, meta["sources"], meta["lines"], name, rows))}
    (HERE / f"synth2-{label}.json").write_text(json.dumps(res, indent=1))
    if rows:
        with open(HERE / f"synth2-{label}-sources.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n"); w.writeheader(); w.writerows({k: (round(v, 5) if isinstance(v, float) else v) for k, v in q.items()} for q in rows)
    for n, v in res.items():
        if "run" in v:
            print(label, n, "gain", v["gain"], {k: (v[k]["left_median"], v[k]["over_half"]) for k in v if k.startswith("stars")}, {k: v[k]["kept_median"] for k in v if k.startswith("knots")}, flush=True)


if __name__ == "__main__":
    {"make": make, "controls": controls}[sys.argv[1]]() if sys.argv[1] != "measure" else measure(sys.argv[2], sys.argv[3])
