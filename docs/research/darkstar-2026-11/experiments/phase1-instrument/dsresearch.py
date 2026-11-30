"""The Dark Star research's one entry point and harness, from Phase 1 on (PROTOCOL.md).

Run on the desktop in the research venv, beside instrument.py:
  python dsresearch.py run SUITE STEM... [--instrument]   SUITE is v1248 or v211
Each run reads a Phase 0 frozen input (phase0-frozen/inputs/, never remade), runs the suite's
command line (or instrument.py in the suite's own Python) in a new folder named by a UUID, under
a time limit, and writes one record, once, to records/<run id>.json beside this file, with the
full log beside it. A run that fails in any way is recorded as failed with its reason, never
dropped. Paths are in CONFIG; the scoring is stars.py's star_scores, loaded by explicit hash.
"""
import hashlib, json, os, subprocess, sys, time, uuid
from pathlib import Path
import numpy as np
from astropy.io import fits

HOME = Path.home() / "telescopeyoke-laptop"
CONFIG = {
    "suites": {"v1248": HOME / "freetools/sas", "v211": HOME / "freetools/sas211"},
    "frozen": HOME / "freetools/stars/phase0-frozen/inputs",       # TY_DS_INPUTS=line: the filament-planted copies
    "runs": HOME / "freetools/stars/phase1-runs",
    "stars_py": HOME / "remote/code/docs/research/free-tools-2026-11-23/stars.py",
    "stars_py_sha256": "b1c0fa8d7c3561a73a0e5427dee7343ca51e62996e7822b317acbbc5648214ea",
    "timeout_s": 1800,
}
if os.environ.get("TY_DS_INPUTS"):
    CONFIG["frozen"] = HOME / f"freetools/stars/phase1-frozen-{os.environ['TY_DS_INPUTS']}"
HERE = Path(__file__).parent; RECORDS = HERE / "records"


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def array_sha(a):
    return hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()


def scorer():
    """star_scores from the committed stars.py, refused if the file is not the one recorded."""
    p = CONFIG["stars_py"]
    if sha(p) != CONFIG["stars_py_sha256"]:
        sys.exit(f"{p} is not the recorded stars.py")
    sys.path.insert(0, str(HOME / "remote/code"))
    ns = {"__file__": str(p)}; exec(p.read_text().split("results = {}")[0], ns)
    return ns["star_scores"]


def run(suite, stem, instrument, star_scores):
    book = json.loads((CONFIG["frozen"] / "inputs.json").read_text())
    src = CONFIG["frozen"] / f"{stem}.fits"; want = book[stem]["file_sha256"]
    extra = os.environ.get("TY_DS_ARGS", "").split()             # more words for the suite's command line
    tag = "-".join(x for x in (os.environ.get("TY_DS_INPUTS", ""), os.environ.get("TY_DS_VARIANT", "")) if x)
    rid = f"{suite}{'-inst' if instrument else ''}{'-' + tag if tag else ''}-{stem}-{uuid.uuid4().hex[:12]}"
    d = CONFIG["runs"] / rid; d.mkdir(parents=True); dst = d / "out.fits"
    py = CONFIG["suites"][suite] / "bin/python"
    command = ([str(py), str(HERE / "instrument.py"), str(src), str(dst), str(d)] if instrument else
               [str(CONFIG["suites"][suite] / "bin/cosmicclarity"), "darkstar", "-i", str(src), "-o", str(dst), "--gpu", *extra])
    if os.environ.get("TY_DS_DIRECT"):                          # the engine on a true 2-D array (direct2d.py)
        command = [str(py), str(HERE / "direct2d.py"), str(src), str(dst)]
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    rec = {"run_id": rid, "suite": suite, "stem": stem, "input_set": tag or "phase0", "instrumented": instrument, "command": command,
           "child_env": {k: env.get(k) for k in ("QT_QPA_PLATFORM", "CUDA_VISIBLE_DEVICES", "PYTHONPATH", "PATH")},
           "input_file_sha256": want, "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "valid": False}
    t = time.time()
    try:
        if sha(src) != want:
            raise RuntimeError("frozen input changed before the run")
        r = subprocess.run(command, capture_output=True, text=True, stdin=subprocess.DEVNULL, env=env,
                           timeout=CONFIG["timeout_s"])
        log = r.stdout + "\n--- stderr ---\n" + r.stderr; rec["returncode"] = r.returncode
    except subprocess.TimeoutExpired as e:
        log = f"timed out after {CONFIG['timeout_s']} s\n{e.stdout or ''}\n{e.stderr or ''}"; rec["problem"] = "timeout"
    except Exception as e:
        log = repr(e); rec["problem"] = repr(e)
    rec["seconds"] = round(time.time() - t, 1)
    (d / "log.txt").write_text(log); RECORDS.mkdir(exist_ok=True); (RECORDS / f"{rid}.log").write_text(log)
    try:
        if "problem" in rec:
            pass
        elif sha(src) != want:
            rec["problem"] = "frozen input changed during the run"
        elif rec["returncode"] != 0:
            rec["problem"] = f"returned {rec['returncode']}"
        elif not dst.exists() or dst.stat().st_mtime < t:
            rec["problem"] = "no new output"
        else:
            u = np.squeeze(fits.getdata(src)).astype(np.float32); out = np.squeeze(fits.getdata(dst))
            if not np.isfinite(u).all():
                rec["problem"] = "frozen input has non-finite pixels"
            elif out.shape != u.shape or out.dtype.kind != "f" or not np.isfinite(out).all():
                rec["problem"] = f"bad output: {out.shape} {out.dtype} finite={bool(np.isfinite(out).all())}"
            else:
                out = out.astype(np.float32); rec["output_file_sha256"] = sha(dst); rec["output_array_sha256"] = array_sha(out)
                rec["scores"] = star_scores(u, out); rec["valid"] = True
        if instrument and (d / "stages.json").exists():
            rec["stages"] = json.loads((d / "stages.json").read_text())
    except Exception as e:
        rec["problem"] = f"reading or scoring: {e!r}"; rec["valid"] = False
    path = RECORDS / f"{rid}.json"
    if path.exists():
        sys.exit(f"{path} exists: records are never overwritten")
    path.write_text(json.dumps(rec, indent=1, default=str))
    print(rid, rec["valid"], rec.get("problem", ""), rec.get("scores", ""), flush=True)
    return rec


if __name__ == "__main__":
    if sys.argv[1] != "run":
        sys.exit(__doc__)
    inst = "--instrument" in sys.argv; args = [a for a in sys.argv[2:] if a != "--instrument"]
    s = scorer()
    for stem in args[1:]:
        run(args[0], stem, inst, s)
