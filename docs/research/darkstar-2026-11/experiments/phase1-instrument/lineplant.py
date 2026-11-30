"""Phase 1: frozen copies of inputs with the stars.py filaments planted, for Dark Star's filament test.

`python lineplant.py STEM...` (desktop, research venv). For each Phase 0 frozen input u, writes
u + 5 x (u's robust noise) x stars.py's line plant (seed 11), clipped to 0..1, read-only, to
phase1-frozen-line/, with hashes in its inputs.json. With TY_LINE="WIDTH,HEIGHT" (sigma across in
px, height in noise units) the same six lines at that width and height go to
phase1-frozen-line-wWIDTH-hHEIGHT/. Planted in Dark Star's input domain (after
our stretch), not before the denoise as the kept scores were: this tests Dark Star and the
measure, not the chain. `TY_DS_INPUTS=line python dsresearch.py run v1248 STEM...` then runs them.
"""
import json, sys, time
from pathlib import Path
import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
ns = {"__file__": str(R.CONFIG["stars_py"])}; R.scorer(); exec(R.CONFIG["stars_py"].read_text().split("results = {}")[0], ns)
import os  # noqa: E402
WIDTH, HEIGHT = (float(v) for v in os.environ.get("TY_LINE", "2.5,5").split(","))
OUT = R.HOME / ("freetools/stars/phase1-frozen-line" + ("" if (WIDTH, HEIGHT) == (2.5, 5) else f"-w{WIDTH:g}-h{HEIGHT:g}"))
OUT.mkdir(parents=True, exist_ok=True)


def lines(shape):
    """stars.py's six lines (same seed, places and angles), at WIDTH across."""
    rows, cols = shape; y, x = np.mgrid[0:rows, 0:cols].astype(np.float32); r = np.random.default_rng(11); r.uniform(.15, .85, (4, 2))
    out = np.zeros_like(x)
    for cy, cx, t in zip(*(r.uniform(.2, .8, (2, 6)) * [[rows], [cols]]), r.uniform(0, np.pi, 6)):
        along = (x - cx) * np.cos(t) + (y - cy) * np.sin(t); across = -(x - cx) * np.sin(t) + (y - cy) * np.cos(t)
        out += np.exp(-across ** 2 / (2 * WIDTH ** 2)) * np.exp(-along ** 2 / (2 * 120. ** 2))
    return out / out.max()
book = json.loads((OUT / "inputs.json").read_text()) if (OUT / "inputs.json").exists() else {}
for stem in sys.argv[1:]:
    path = OUT / f"{stem}.fits"
    if path.exists():
        continue
    u = np.squeeze(fits.getdata(R.CONFIG["frozen"] / f"{stem}.fits")).astype(np.float32)
    line = lines(u.shape) if (WIDTH, HEIGHT) != (2.5, 5) else ns["plants"](u.shape)[1]; noise = 1.4826 * float(np.median(np.abs(u - np.median(u))))
    v = np.clip(u + HEIGHT * noise * line, 0, 1).astype(np.float32); fits.PrimaryHDU(v).writeto(path); path.chmod(0o444)
    book[stem] = {"file_sha256": R.sha(path), "array_sha256": R.array_sha(v), "from": R.sha(R.CONFIG["frozen"] / f"{stem}.fits"),
                  "noise": noise, "width": WIDTH, "height": HEIGHT, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}
    (OUT / "inputs.json").write_text(json.dumps(book, indent=1)); print(stem, book[stem]["file_sha256"])
