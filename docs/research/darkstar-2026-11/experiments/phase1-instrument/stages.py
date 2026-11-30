"""Phase 1: where the stars survive, star by star, through each captured stage.

`python stages.py RUN_ID...` (desktop, research venv, beside dsresearch.py). For each instrumented
run, finds the stars once, in the frozen input, and measures each at the same place in every
stage, so the same stars are followed throughout (never found again in an output). A star's
"left" is star_scores' measure: mean of the core (radius 3) minus the median of a ring (16 to 22
px), in the stage's output over the same in that stage's own input:

  model_mono    stretched input -> the mono model's starless (luminance lane)
  model_colour  stretched input -> the colour model's starless
  recombined    stretched input -> the two recombined
  inverse       engine input    -> after the inverse stretch (or the recombined, if not stretched)
  final         frozen input    -> the output FITS (must equal star_scores; checked)

Writes catalogues/<stem>.csv (one row per star: position, input flux, height, local sky and its
spread, peak, saturation, width, roundness, nearest neighbour, tile and distance to the nearest
tile edge, uncertainty, validity, and "left" at each stage) and stages-<first run>.json (each
stage's median, 90th percentile and the share of stars over 0.5 left, per run).
"""
import csv, json, sys
from pathlib import Path
import numpy as np
from astropy.io import fits
import scipy.ndimage as N

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE)); import dsresearch as R  # noqa: E402
star_scores = R.scorer(); import stacking  # noqa: E402  (on the path from scorer())

PAD, BORDER = 64, 5
yy, xx = np.ogrid[-22:23, -22:23]; D2 = yy ** 2 + xx ** 2; CORE = D2 <= 9; RING = (D2 >= 256) & (D2 <= 484)


def heights(a, pts):
    return np.array([np.mean(a[r - 22:r + 23, c - 22:c + 23][CORE]) - np.median(a[r - 22:r + 23, c - 22:c + 23][RING])
                     for r, c in pts])


def crop(a, shape):
    """An engine-sized plane (input plus the 64 px reflect pad) back to the input's pixels."""
    return a[PAD:PAD + shape[0], PAD:PAD + shape[1]]


def analyse(rid):
    rec = json.loads((R.RECORDS / f"{rid}.json").read_text()); d = R.CONFIG["runs"] / rid
    u = np.squeeze(fits.getdata(R.CONFIG["frozen"] / f"{rec['stem']}.fits")).astype(np.float32)
    out = np.squeeze(fits.getdata(d / "out.fits")).astype(np.float32); S = np.load(d / "stages.npz")
    st = rec["stages"]; step = st["stitch"][0]["chunk_size"] - st["stitch"][0]["overlap"]
    # The stars and the noise exactly as star_scores finds them.
    bg = N.median_filter(u[::2, ::2], 15); bg = N.zoom(bg, (u.shape[0] / bg.shape[0], u.shape[1] / bg.shape[1]), order=1)
    noise = 1.4826 * float(np.median(np.abs((u - bg) - np.median(u - bg))))
    found = stacking.find_stars(u)
    inb = [(i, int(round(p[1])), int(round(p[0]))) for i, p in enumerate(found)]
    inb = [(i, r, c) for i, r, c in inb if 24 < r < u.shape[0] - 24 and 24 < c < u.shape[1] - 24]
    pts = np.array([(r, c) for _, r, c in inb]); h = heights(u, pts); ok = h > 5 * noise
    stretched = crop(S["stretched_0"], u.shape) if "stretched_0" in S else crop(S["engine_input_0"], u.shape)
    stages = {"model_mono": (stretched, crop(S["lane_mono_0"], u.shape)),
              "model_colour": (stretched, crop(S["lane_colour_0"], u.shape)),
              "recombined": (stretched, crop(S["recombined_0"], u.shape)),
              "inverse": (crop(S["engine_input_0"], u.shape),
                          crop(S["after_inverse_0"] if "after_inverse_0" in S else S["recombined_0"], u.shape)),
              "final": (u, out)}
    left = {k: heights(b, pts) / np.where(np.abs(hi := heights(a, pts)) > 0, hi, np.nan) for k, (a, b) in stages.items()}
    check = star_scores(u, out); mine = round(float(np.median(left["final"][ok])), 3)
    if mine != check["star_left"] or int(ok.sum()) != check["stars"]:
        sys.exit(f"{rid}: final stage {mine}, {int(ok.sum())} stars; star_scores {check}")
    tree = np.hypot(pts[:, None, 0] - pts[None, :, 0], pts[:, None, 1] - pts[None, :, 1]); np.fill_diagonal(tree, np.inf)
    rows = []
    for n, (i, r, c) in enumerate(inb):
        win = u[r - 22:r + 23, c - 22:c + 23]; ring = win[RING]
        er, ec = r + PAD + BORDER, c + PAD + BORDER            # in the bordered frame the tiles were cut from
        edge = min(er % step, step - er % step, ec % step, step - ec % step)
        rows.append({"id": i, "x": c, "y": r, "flux": float(found[i][2]), "fwhm": float(found[i][3]),
                     "roundness": float(found[i][4]), "height": float(h[n]), "local_sky": float(np.median(ring)),
                     "local_sky_spread": float(1.4826 * np.median(np.abs(ring - np.median(ring)))),
                     "peak": float(win[CORE].max()), "saturated": bool(win[CORE].max() >= 0.98),
                     "nearest_star_px": float(tree[n].min()), "tile": f"{er // step},{ec // step}",
                     "tile_edge_px": int(edge), "uncertainty": float(noise * np.sqrt(2 / CORE.sum() + 1.0 / RING.sum()) / h[n]),
                     "valid": bool(ok[n]), **{f"left_{k}": float(v[n]) for k, v in left.items()}})
    (HERE / "catalogues").mkdir(exist_ok=True)
    with open(HERE / "catalogues" / f"{rec['stem']}.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    summary = {k: {"median": round(float(np.nanmedian(v[ok])), 3), "p90": round(float(np.nanpercentile(v[ok], 90)), 3),
                   "share_over_half": round(float(np.mean(v[ok] > 0.5)), 3)} for k, v in left.items()}
    return {"stem": rec["stem"], "stars": int(ok.sum()), "stretched": st["decision"]["stretched"],
            "inverse": st.get("inverse"), "stages": summary}


if __name__ == "__main__":
    res = {rid: analyse(rid) for rid in sys.argv[1:]}
    (HERE / f"stages-{sys.argv[1]}.json").write_text(json.dumps(res, indent=1))
    for r in res.values():
        print(r["stem"], r["stars"], {k: (v["median"], v["p90"]) for k, v in r["stages"].items()}, flush=True)
