"""Phase 1: filaments by noise. `python linesnr.py make STEM...`, runs with TY_DS_INPUTS=linesnr, then `measure STEM...`.

Noise: 1.4826 x MAD of (u - u smoothed by 2 px), so nebula counts little. Nine lines a field (sigma 2.5 px, FWHM 5.89 px,
random places, nine evenly spaced angles), height 3, 10, 30 of the noise cycling. Per line: peak, SNR, clipping, angle,
kept (projection, local level off), kept over the base run's local gain (output against input). Writes linesnr.json.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from astropy.io import fits
import scipy.ndimage as N

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
PLAIN = R.HOME / "freetools/stars/phase0-frozen/inputs"; OUT = R.HOME / "freetools/stars/phase1-frozen-linesnr"; OUT.mkdir(parents=True, exist_ok=True); HERE = Path(__file__).parent
SIGMA = 2.5


def own(shape, m):
    y, x = np.ogrid[0:shape[0], 0:shape[1]]; t = np.radians(m["angle_deg"]); al = (x - m["x"]) * np.cos(t) + (y - m["y"]) * np.sin(t); ac = -(x - m["x"]) * np.sin(t) + (y - m["y"]) * np.cos(t)
    return (m["height"] * np.exp(-ac ** 2 / (2 * SIGMA ** 2) - al ** 2 / (2 * 100. ** 2))).astype(np.float32), al, ac


def make(stem):
    u = np.squeeze(fits.getdata(PLAIN / f"{stem}.fits")).astype(np.float32); hp = u - N.gaussian_filter(u, 2); noise = 1.4826 * float(np.median(np.abs(hp - np.median(hp)))); r = np.random.default_rng(41); ms, v = [], u.copy()
    for i in range(9):
        ms.append({"y": float(r.uniform(.2, .8) * u.shape[0]), "x": float(r.uniform(.2, .8) * u.shape[1]), "angle_deg": i * 20.0, "snr": (3, 10, 30)[i % 3], "height": (3, 10, 30)[i % 3] * noise}); v += own(u.shape, ms[-1])[0]
    v = np.clip(v, 0, 1); path = OUT / f"{stem}.fits"; fits.PrimaryHDU(v).writeto(path); path.chmod(0o444); b = OUT / "inputs.json"; book = json.loads(b.read_text()) if b.exists() else {}
    book[stem] = {"file_sha256": R.sha(path), "noise_highpass": noise, "noise_old": 1.4826 * float(np.median(np.abs(u - np.median(u)))), "lines": ms, "made": time.strftime("%H:%M:%S")}; b.write_text(json.dumps(book)); print(stem, book[stem]["noise_highpass"], book[stem]["noise_old"], flush=True)


def newest(prefix, stem):
    g = [json.loads(p.read_text()) for p in R.RECORDS.glob(f"{prefix}-{stem}-*.json")]
    return max((x for x in g if x["valid"] and x["stem"] == stem), key=lambda x: x["started"])["run_id"]


def measure(stem, book):
    get = lambda p: np.squeeze(fits.getdata(p)).astype(np.float32); u, v = get(PLAIN / f"{stem}.fits"), get(OUT / f"{stem}.fits"); o, q = (get(R.CONFIG["runs"] / newest(p, stem) / "out.fits") for p in ("v1248-inst", "v1248-linesnr")); L = []
    for m in book[stem]["lines"]:
        w0, al, ac = own(u.shape, m); w = w0 > .3 * m["height"]; band = (np.abs(ac) > 16) & (np.abs(ac) < 40) & (np.abs(al) < 100); d, c = q - o, v - u; d = d - np.median(d[band]); us, os_ = N.gaussian_filter(u, 4)[band], N.gaussian_filter(o, 4)[band]
        g = float(np.polyfit(us[::5].astype(np.float64), os_[::5].astype(np.float64), 1)[0]); L.append({k: m[k] for k in ("angle_deg", "snr", "height")} | {"clipped_share": float(np.mean(v[w] >= .999)), "kept": round(float((d[w] * c[w]).sum() / (c[w] ** 2).sum()), 3), "local_gain": round(g, 3), "noise_floor_of_kept": round(float(book[stem]["noise_highpass"] / m["height"] / np.sqrt(w.sum())), 4)})
    return L


if __name__ == "__main__":
    if sys.argv[1] == "make":
        for s in sys.argv[2:]:
            make(s)
    else:
        book = json.loads((OUT / "inputs.json").read_text()); res = {s: {"noise": book[s]["noise_highpass"], "noise_old": book[s]["noise_old"], "lines": measure(s, book)} for s in sys.argv[2:]}; (HERE / "linesnr.json").write_text(json.dumps(res, indent=1))
        for s, r in res.items():
            print(s, {n: [x["kept"] for x in r["lines"] if x["snr"] == n] for n in (3, 10, 30)}, "gain", [x["local_gain"] for x in r["lines"]], flush=True)
