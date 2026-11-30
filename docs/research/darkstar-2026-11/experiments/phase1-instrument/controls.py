"""Phase 1: the measures checked against outputs of known size, before any is trusted.

`python controls.py RUN_ID` (desktop, research venv). Needs no GPU and runs no remover: every
"output" here is made by hand, so what each measure should read is known.

Star measures, on a synthetic field: the background is the run's own starless output (a real
nebula, knots included, so the field's knots are known not to be stars), with 250 Gaussian stars
planted at known places and heights (seed 1). Each control output is measured three ways:
star_scores as the kept scores were made (it finds its own "stars" in the input); the same
measure at the planted positions only (the truth); and star_scores' objects filtered by the
fixed star test (PROTOCOL.md).

Filament measure (line_kept), on the run's frozen input: the stars.py plants (seed 11) and its
formula, with outputs of known filament kept, an offset, a rescale, an added copy and mixed
signs; beside it an absolute measure (the error's size, which signs cannot cancel).
Writes controls.json beside this file.
"""
import json, sys
from pathlib import Path
import numpy as np
from astropy.io import fits
import scipy.ndimage as N

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE)); import dsresearch as R  # noqa: E402
star_scores = R.scorer(); import stacking  # noqa: E402
ns = {"__file__": str(R.CONFIG["stars_py"])}; exec(R.CONFIG["stars_py"].read_text().split("results = {}")[0], ns)
plants = ns["plants"]
yy, xx = np.ogrid[-22:23, -22:23]; D2 = yy ** 2 + xx ** 2; CORE = D2 <= 9; RING = (D2 >= 256) & (D2 <= 484)


def heights(a, pts):
    return np.array([np.mean(a[r - 22:r + 23, c - 22:c + 23][CORE]) - np.median(a[r - 22:r + 23, c - 22:c + 23][RING])
                     for r, c in pts])


def q(v):
    v = np.asarray(v, float)
    return {"median": round(float(np.median(v)), 3), "p10": round(float(np.percentile(v, 10)), 3),
            "p90": round(float(np.percentile(v, 90)), 3)}


def seam_score(o, step=448):
    """How far the rows and columns on the tile grid stand off their neighbours, in the image's own
    row-to-row scatter: about 1 for no seams."""
    def one(a):
        prof = np.median(a, axis=1); jump = np.abs(prof - 0.5 * (np.roll(prof, 1) + np.roll(prof, -1)))[2:-2]
        idx = np.arange(2, len(prof) - 2); on = (idx % step) < 2
        return float(np.mean(jump[on]) / (np.median(jump[~on]) + 1e-9))
    return round(max(one(o), one(o.T)), 2)


def knots_flat(neb, img):
    """A remover that takes the knots with the stars: every compact object the finder sees in
    the starless background is replaced by its surroundings' median."""
    out = neb.copy()
    for x, y, *_ in stacking.find_stars(neb):
        r, c = int(round(y)), int(round(x))
        if 24 < r < neb.shape[0] - 24 and 24 < c < neb.shape[1] - 24:
            win = out[r - 22:r + 23, c - 22:c + 23]; win[D2 <= 49] = np.median(win[RING])
    return out


def star_controls(neb):
    rng = np.random.default_rng(1); rows, cols = neb.shape
    pts = np.column_stack([rng.integers(40, rows - 40, 250), rng.integers(40, cols - 40, 250)])
    amp = np.exp(rng.uniform(np.log(0.05), np.log(0.7), 250)); sig = 2.2
    stars = np.zeros_like(neb)
    for (r, c), a in zip(pts, amp):
        y, x = np.ogrid[r - 15:r + 16, c - 15:c + 16]
        stars[r - 15:r + 16, c - 15:c + 16] += a * np.exp(-((y - r) ** 2 + (x - c) ** 2) / (2 * sig ** 2))
    img = np.clip(neb + stars, 0, 1).astype(np.float32); truth_h = heights(img, pts)
    half = np.arange(250) % 2 == 0; signs = np.zeros_like(neb)
    for (r, c), a, s in zip(pts, amp, np.where(half, 0.3, -0.3)):
        y, x = np.ogrid[r - 15:r + 16, c - 15:c + 16]
        signs[r - 15:r + 16, c - 15:c + 16] += s * a * np.exp(-((y - r) ** 2 + (x - c) ** 2) / (2 * sig ** 2))
    seam = neb.copy(); seam[::448, :] += 0.05; seam[:, ::448] += 0.05
    outs = {"truth (all stars removed)": neb, "1% left": neb + .01 * stars, "5% left": neb + .05 * stars,
            "20% left": neb + .2 * stars, "unchanged": img, "black": np.zeros_like(neb),
            "heavy blur": N.gaussian_filter(img, 6), "+30% and -30% (holes)": neb + signs,
            "seams, stars removed": seam, "stars removed, knots flattened": knots_flat(neb, img)}
    found = stacking.find_stars(img)
    w = np.array([f[3] for f in found]); inb = [(int(round(f[1])), int(round(f[0]))) for f in found]
    h_found = heights(img, [p for p in inb if 24 < p[0] < rows - 24 and 24 < p[1] < cols - 24])
    keepi = [i for i, p in enumerate(inb) if 24 < p[0] < rows - 24 and 24 < p[1] < cols - 24]
    ref = float(np.median(w[keepi][np.argsort(-h_found)[:50]])); starlike = np.array([w[i] <= 1.5 * ref for i in keepi])
    planted = np.zeros(len(keepi), bool)
    for n, i in enumerate(keepi):
        planted[n] = np.min(np.hypot(pts[:, 0] - inb[i][0], pts[:, 1] - inb[i][1])) <= 3
    found_pts = [inb[i] for i in keepi]; h_in = heights(img, found_pts)
    clear = np.ones_like(neb, bool)                      # away from every planted star, for fine detail
    for r, c in pts:
        clear[r - 12:r + 13, c - 12:c + 13] = False

    def fine(o):
        """Fine detail kept: the high-frequency power (a Laplacian's variance) away from the stars,
        output over input. 1 when untouched, lower for a blur, higher for invented texture."""
        lo, li = N.laplace(N.gaussian_filter(o, .7)), N.laplace(N.gaussian_filter(img, .7))
        return round(float(np.var(lo[clear]) / np.var(li[clear])), 3)
    knot = ~planted
    res = {"finder": {"objects": len(keepi), "of_them_planted_stars": int(planted.sum()), "star_like": int(starlike.sum()),
                      "star_like_and_planted": int((starlike & planted).sum()), "field_width_px": round(ref, 2)}}
    for name, o in outs.items():
        o = np.asarray(o, np.float32); left_found = heights(o, found_pts) / h_in
        res[name] = {"star_scores": star_scores(img, o), "planted_truth": q(heights(o, pts) / truth_h),
                     "planted_abs_median": round(float(np.median(np.abs(heights(o, pts) / truth_h))), 3),
                     "seam": seam_score(o), "fine_detail": fine(o),
                     "knots_kept": round(float(np.median(left_found[knot]))if knot.any() else float("nan"), 3),
                     "star_test": q(left_found[starlike]) if starlike.any() else None,
                     "dark_patch": star_scores(img, o)["dark_patch"]}
    return res


def line_controls(u):
    _, line = plants(u.shape); noise = 1.4826 * float(np.median(np.abs(u - np.median(u))))
    c_raw = 5 * noise * line; w = line > .3                       # the plant, in the stretched input's own units
    base = u.copy()

    near = N.binary_dilation(w, iterations=12) & ~N.binary_dilation(w, iterations=4)   # a band beside each line
    far = (line < 0.005) & ~N.binary_dilation(w, iterations=12)     # clear of every line and its tails

    def measure(out_base, out_line):
        d = N.gaussian_filter(out_line - out_base, 1.5); c = N.gaussian_filter(c_raw, 1.5)
        dl = d - float(np.median(d[near]))              # the change beside the line taken off: level shifts cancel
        return {"line_kept": round(float((d[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
                "abs_error": round(float(np.abs(d[w] - c[w]).sum() / np.abs(c[w]).sum()), 3),
                "line_kept_local": round(float((dl[w] * c[w]).sum() / (c[w] ** 2).sum()), 3),
                "abs_error_local": round(float(np.abs(dl[w] - c[w]).sum() / np.abs(c[w]).sum()), 3),
                "false_structure": round(float(np.abs(d[far] - np.median(d[far])).sum() / np.abs(c[w]).sum()), 3)}
    shift = np.roll(c_raw, 200, axis=1)
    mixed = c_raw * np.where((np.arange(u.shape[1]) // 40) % 2 == 0, 1.5, -0.5)[None, :]
    outs = {"100% kept": (base, base + c_raw), "75%": (base, base + .75 * c_raw), "50%": (base, base + .5 * c_raw),
            "10%": (base, base + .1 * c_raw), "removed": (base, base), "kept, offset 0.01 on the line image": (base, base + c_raw + .01),
            "kept, both rescaled x0.8": (.8 * base, .8 * (base + c_raw)), "kept plus a copy elsewhere": (base, base + c_raw + shift),
            "mixed signs, mean 50%": (base, base + mixed)}
    return {k: measure(a, b) for k, (a, b) in outs.items()}


if __name__ == "__main__":
    rid = sys.argv[1]; rec = json.loads((R.RECORDS / f"{rid}.json").read_text())
    neb = np.squeeze(fits.getdata(R.CONFIG["runs"] / rid / "out.fits")).astype(np.float32)
    u = np.squeeze(fits.getdata(R.CONFIG["frozen"] / f"{rec['stem']}.fits")).astype(np.float32)
    res = {"run": rid, "stars": star_controls(neb), "line": line_controls(u)}
    (HERE / "controls.json").write_text(json.dumps(res, indent=1)); print(json.dumps(res, indent=1))
