"""Phase 1: stars of known place and height planted in the 17 real frozen inputs.

`python starplant.py make STEM...`, then `TY_DS_INPUTS=starplant2 python dsresearch.py run v1248 STEM...`,
then `python starplant.py measure STEM...` (desktop, research venv).
400 stars a field (seed 21) in the field's own star shape (PROTOCOL.md, second version; the first
used Gaussians and was rejected by its controls), heights 0.03 / 0.06 / 0.12 / 0.25 in Dark Star's input domain, at
least 30 px apart, 60 px from the edge, the local level under 0.7, and 20 px from any object the
finder sees. Measured against the run WITHOUT them, at the same places: left = the planted core's
height in (with - without) over the plant as it went in, so neither real stars nor knots count.
Reported by height and by local sky third. Writes starplant2.json.
"""
import csv, json, sys, time
from pathlib import Path
import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
R.scorer(); import stacking  # noqa: E402
PLAIN = R.HOME / "freetools/stars/phase0-frozen/inputs"; OUT = R.HOME / "freetools/stars/phase1-frozen-starplant2"
OUT.mkdir(parents=True, exist_ok=True); HERE = Path(__file__).parent
HEIGHTS = (.03, .06, .12, .25)
yy, xx = np.ogrid[-22:23, -22:23]; D2 = yy ** 2 + xx ** 2; CORE = D2 <= 9; RING = (D2 >= 256) & (D2 <= 484)


def height(a, r, c):
    w = a[r - 22:r + 23, c - 22:c + 23]
    return float(w[CORE].mean() - np.median(w[RING]))


def make(stem):
    u = np.squeeze(fits.getdata(PLAIN / f"{stem}.fits")).astype(np.float32)
    rows = [x for x in csv.DictReader(open(HERE / "catalogues" / f"{stem}.csv")) if x["valid"] == "True"]
    h, w = (np.array([float(x[k]) for x in rows]) for k in ("height", "fwhm"))
    tall = float(np.median(w[np.argsort(-h)[:50]])); cut = []
    for x in sorted(rows, key=lambda x: -float(x["height"])):
        r, c = int(x["y"]), int(x["x"])
        if float(x["fwhm"]) > 1.5 * tall or float(x["nearest_star_px"]) < 35 or x["saturated"] == "True" or float(x["peak"]) > .85:
            continue
        s = u[r - 15:r + 16, c - 15:c + 16]
        if s.shape != (31, 31):
            continue
        s = s - np.median(u[r - 22:r + 23, c - 22:c + 23][RING]); i = np.unravel_index(s[11:20, 11:20].argmax(), (9, 9))
        s = u[r - 15 + i[0] - 4:r + 16 + i[0] - 4, c - 15 + i[1] - 4:c + 16 + i[1] - 4] - np.median(u[r - 22:r + 23, c - 22:c + 23][RING])
        if s.shape == (31, 31):
            cut.append(s / s[15, 15])
        if len(cut) == 40:
            break
    if len(cut) < 10:
        print(stem, "only", len(cut), "isolated stars: not made", flush=True); return
    psf = np.clip(np.median(cut, axis=0), 0, 1).astype(np.float32); psf[~(np.hypot(*np.mgrid[-15:16, -15:16]) <= 15)] = 0
    found = np.array([(p[1], p[0]) for p in stacking.find_stars(u, limit=4000)])
    rng = np.random.default_rng(21); pts = []; v = u.copy()
    for _ in range(200000):
        r, c = int(rng.integers(60, u.shape[0] - 60)), int(rng.integers(60, u.shape[1] - 60))
        if len(found) and np.min(np.hypot(found[:, 0] - r, found[:, 1] - c)) < 20:
            continue
        if pts and min(np.hypot(p[0] - r, p[1] - c) for p in pts) < 30:
            continue
        sky = float(np.median(u[r - 22:r + 23, c - 22:c + 23][RING]))
        if sky > .7:
            continue
        pts.append((r, c, HEIGHTS[len(pts) % 4], sky))
        if len(pts) == 400:
            break
    for r, c, a, _ in pts:
        v[r - 15:r + 16, c - 15:c + 16] += a * psf
    v = np.clip(v, 0, 1).astype(np.float32); path = OUT / f"{stem}.fits"
    if path.exists():
        sys.exit(f"{path} exists")
    fits.PrimaryHDU(v).writeto(path); path.chmod(0o444)
    b = OUT / "inputs.json"; book = json.loads(b.read_text()) if b.exists() else {}
    book[stem] = {"file_sha256": R.sha(path), "psf_stars": len(cut), "psf_half_width_px": float(np.sqrt((psf > .5).sum() / np.pi) * 2), "stars": pts, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}
    b.write_text(json.dumps(book)); print(stem, len(pts), "planted, shape from", len(cut), "stars, FWHM", round(book[stem]["psf_half_width_px"], 1), flush=True)


def newest(prefix, stem):
    g = [json.loads(p.read_text()) for p in R.RECORDS.glob(f"{prefix}-{stem}-*.json")]
    return max((x for x in g if x["valid"] and x["stem"] == stem), key=lambda x: x["started"])["run_id"]


def measure(stem, book):
    get = lambda p: np.squeeze(fits.getdata(p)).astype(np.float32)
    u, v = get(PLAIN / f"{stem}.fits"), get(OUT / f"{stem}.fits")
    o, q = (get(R.CONFIG["runs"] / newest(p, stem) / "out.fits") for p in ("v1248-inst", "v1248-starplant2"))
    star, outp = v - u, q - o; L = []
    for r, c, a, sky in book[stem]["stars"]:
        e = height(star, r, c); L.append((a, sky, height(outp, r, c) / e))
    L = np.array(L); t = np.percentile(L[:, 1], [33.3, 66.7]); s = {}
    for a in HEIGHTS:
        x = L[np.isclose(L[:, 0], a)]
        s[str(a)] = {"median": round(float(np.median(x[:, 2])), 3), "p90": round(float(np.percentile(x[:, 2], 90)), 3),
                     "share_over_half": round(float(np.mean(x[:, 2] > .5)), 3), "n": len(x),
                     "share_over_half_by_sky_third": [round(float(np.mean(x[np.digitize(x[:, 1], t) == i, 2] > .5)), 3) for i in range(3)]}
    return s


if __name__ == "__main__":
    if sys.argv[1] == "make":
        for s in sys.argv[2:]:
            make(s)
    else:
        book = json.loads((OUT / "inputs.json").read_text()); res = {s: measure(s, book) for s in sys.argv[2:]}
        (HERE / "starplant2.json").write_text(json.dumps(res, indent=1))
        for s, r in res.items():
            print(s, {k: (v["median"], v["p90"], v["share_over_half"]) for k, v in r.items()})
