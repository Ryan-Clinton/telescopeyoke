"""Phase 0 corrections: Dark Star on frozen inputs, with a harness that cannot score a stale output.

`python frozen.py freeze STEM...` makes each stack's Dark Star input once (GraXpert's denoise, then
stars.py's asinh stretch, exactly as stars_chain.py did) and keeps it in phase0-frozen/inputs/;
an input already there is never made again, so every later run reads the same bytes.
`python frozen.py run TAG CC STEM...` runs the suite's command line CC on each frozen input on the
GPU, each run in a new folder of its own (phase0-frozen/runs/TAG-STEM-TIME/), and keeps the
command, the environment's relevant parts, the full log, the return code and the scores. A run
counts only if the command returned 0, the output is new (made after the run started), has the
input's shape, is float and every pixel is finite; otherwise it is recorded as failed, not scored.
Writes frozen-<TAG>.json beside this file. Imports stars.py (committed at
docs/research/free-tools-2026-11-23/, its SHA-256 recorded) for load, stretcher and star_scores.
"""
import hashlib, json, os, subprocess, sys, time
from pathlib import Path
import numpy as np
from astropy.io import fits

HERE = Path(__file__).parent
CODE = Path.home() / "telescopeyoke-laptop/remote/code"; sys.path.insert(0, str(CODE))
STARS = CODE / "docs/research/free-tools-2026-11-23/stars.py"
cmd, args = sys.argv[1], sys.argv[2:]; sys.argv = sys.argv[:1]
ns = {"__file__": str(STARS)}; exec(STARS.read_text().split("results = {}")[0], ns)
W, load, stretcher, star_scores = (ns[k] for k in ("W", "load", "stretcher", "star_scores"))
ROOT = W / "phase0-frozen"; INPUTS = ROOT / "inputs"; INPUTS.mkdir(parents=True, exist_ok=True)


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def describe(a):
    return {"shape": list(a.shape), "dtype": str(a.dtype), "min": float(a.min()), "max": float(a.max()),
            "median": float(np.median(a)), "array_sha256": hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()}


def freeze(stems):
    import freetools
    book = json.loads((INPUTS / "inputs.json").read_text()) if (INPUTS / "inputs.json").exists() else {}
    for stem in stems:
        path = INPUTS / f"{stem}.fits"
        if path.exists():
            print(stem, "already frozen", flush=True); continue
        x = load(stem); u = stretcher(x)(freetools.denoise(x))
        fits.PrimaryHDU(u).writeto(path); path.chmod(0o444)
        book[stem] = {"file_sha256": sha(path), **describe(u), "made": time.strftime("%Y-%m-%dT%H:%M:%S"),
                      "code": {"stars.py": sha(STARS), "freetools.py": sha(CODE / "freetools.py")}}
        (INPUTS / "inputs.json").write_text(json.dumps(book, indent=1)); print(stem, book[stem]["file_sha256"], flush=True)


def run(tag, cc, stems):
    book = json.loads((INPUTS / "inputs.json").read_text()); out_json = HERE / f"frozen-{tag}.json"
    results = json.loads(out_json.read_text()) if out_json.exists() else {}
    for stem in stems:
        src = INPUTS / f"{stem}.fits"
        if sha(src) != book[stem]["file_sha256"]:
            sys.exit(f"{stem}: frozen input changed")
        d = ROOT / "runs" / f"{tag}-{stem}-{time.strftime('%Y%m%dT%H%M%S')}"; d.mkdir(parents=True)
        dst = d / "out.fits"; command = [cc, "darkstar", "-i", str(src), "-o", str(dst), "--gpu"]
        t = time.time()
        r = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL,
                           env=dict(os.environ, QT_QPA_PLATFORM="offscreen"))
        (d / "log.txt").write_text(r.stdout + "\n--- stderr ---\n" + r.stderr)
        row = {"input_file_sha256": book[stem]["file_sha256"], "command": command, "returncode": r.returncode,
               "seconds": round(time.time() - t, 1), "run_dir": str(d), "log_sha256": sha(d / "log.txt"),
               "env": {k: os.environ.get(k) for k in ("CUDA_VISIBLE_DEVICES", "QT_QPA_PLATFORM")}}
        u = np.squeeze(fits.getdata(src)).astype(np.float32); problem = None
        if r.returncode != 0:
            problem = f"returned {r.returncode}"
        elif not dst.exists() or dst.stat().st_mtime < t:
            problem = "no new output"
        else:
            out = np.squeeze(fits.getdata(dst))
            if out.shape != u.shape: problem = f"shape {out.shape}"
            elif out.dtype.kind != "f": problem = f"dtype {out.dtype}"
            elif not np.isfinite(out).all(): problem = "non-finite pixels"
        row["valid"] = problem is None
        if problem:
            row["problem"] = problem
        else:
            out = out.astype(np.float32); row["output_file_sha256"] = sha(dst); row["output"] = describe(out)
            row["scores"] = star_scores(u, out)
        results[stem] = row; print(stem, json.dumps({k: row.get(k) for k in ("valid", "problem", "scores")}), flush=True)
        out_json.write_text(json.dumps(results, indent=1))


freeze(args) if cmd == "freeze" else run(args[0], args[1], args[2:])
