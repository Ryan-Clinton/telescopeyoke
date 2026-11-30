"""Superseded by frozen.py for every later run (it regenerated inputs and did not check the return code).

Phase 0: reproduce Dark Star's kept scores, and run it outside TelescopeYoke's wrapper.

For each stack, rebuild the exact input `stars_chain.py` gave Dark Star (GraXpert's denoise, then
stars.py's asinh stretch), save it, and run the suite's own command line on it directly
(`cosmicclarity darkstar -i IN -o OUT`), with nothing of TelescopeYoke between: once on the GPU
and once with `--no-gpu` (full precision on the CPU). Each output is scored with stars.py's
star_scores against the same input, as the kept scores were, and the suite's own messages
(device, tile size) are kept. Run on the desktop beside stars_chain.py: `python repro.py STEM...`;
writes repro-<first stem>.json there. TY_DS_CC names another
suite's command line, TY_DS_TAG marks its files, TY_DS_GPU_ONLY skips the CPU run. Nothing of the inputs is changed.
"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
sys.path.insert(0, str(Path.home() / "telescopeyoke-laptop/remote/code"))
import numpy as np
from astropy.io import fits
import freetools

HERE = Path(__file__).parent; stems = sys.argv[1:]; sys.argv = sys.argv[:1]
ns = {"__file__": str(HERE / "stars.py")}; exec((HERE / "stars.py").read_text().split("results = {}")[0], ns)
F, W, CC, load, stretcher, star_scores = (ns[k] for k in ("F", "W", "CC", "load", "stretcher", "star_scores"))
CC = Path(os.environ.get("TY_DS_CC", CC))                 # another suite's command line (V2.1.1)
TAG = os.environ.get("TY_DS_TAG", "")                      # kept apart in file names
MODES = (("gpu", True),) if os.environ.get("TY_DS_GPU_ONLY") else (("gpu", True), ("cpu", False))
OUT = W / "phase0"; OUT.mkdir(exist_ok=True)


def run(src, dst, gpu):
    t = time.time()
    r = subprocess.run([str(CC), "darkstar", "-i", str(src), "-o", str(dst), "--gpu" if gpu else "--no-gpu"],
                       capture_output=True, text=True, stdin=subprocess.DEVNULL,
                       env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
    log = [line for line in (r.stdout + r.stderr).splitlines() if line.strip()]
    if not dst.exists():
        return None, log, time.time() - t
    return np.squeeze(fits.getdata(dst)).astype(np.float32), log, time.time() - t


results = {}
for stem in stems:
    x = load(stem); s = stretcher(x); u = s(freetools.denoise(x))
    src = OUT / f"{stem}-in.fits"; fits.PrimaryHDU(u).writeto(src, overwrite=True)
    row = {"input_sha256": hashlib.sha256(u.tobytes()).hexdigest(), "input_min": float(u.min()),
           "input_median": float(np.median(u))}
    outs = {}
    for name, gpu in MODES:
        out, log, secs = run(src, OUT / f"{stem}{TAG}-{name}.fits", gpu)
        outs[name] = out
        row[name] = {"seconds": round(secs, 1), "log": [l for l in log if not l.startswith("Traceback")][-12:]}
        if out is not None:
            row[name]["scores"] = star_scores(u, out)
            row[name]["output_sha256"] = hashlib.sha256(out.tobytes()).hexdigest()
    if outs.get("gpu") is not None and outs.get("cpu") is not None:
        d = np.abs(outs["gpu"] - outs["cpu"])
        row["gpu_minus_cpu"] = {"max": float(d.max()), "mean": float(d.mean())}
    results[stem] = row
    print(stem, json.dumps({k: v for k, v in row.items() if k in ("gpu", "cpu", "gpu_minus_cpu")})[:1500], flush=True)
    (HERE / f"repro{TAG}-{stems[0]}.json").write_text(json.dumps(results, indent=1))
