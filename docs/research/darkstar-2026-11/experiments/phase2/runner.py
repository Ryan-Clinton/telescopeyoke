"""Phase 2: the engine's own mono path with one thing changed at a time (run with the suite's Python).

`python runner.py CASES.json OUTDIR`: CASES is a list of {"id", "input" (2-D npy), "branch": auto|on|off,
"inverse": suite|exact, "target": 0.25}. Writes OUTDIR/ID.npz (final, network output cropped, the network's own
input cropped, the stretch constants) and OUTDIR/ID.json. The stretch, tiling, model, stitching and inverse are the engine's
own functions; the steps between are `_darkstar_impl`'s mono branch written out.
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from setiastro.saspro.cosmicclarity_engines import darkstar_engine as E
from setiastro.saspro.remove_stars import _pad_reflect

cases, out = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
models = E.load_darkstar_models(use_gpu=True, status_cb=lambda m: None); P = E.DarkStarParams()
for c in cases:
    if (out / f"{c['id']}.json").exists():
        continue
    try:
        x = np.clip(np.load(c["input"]).astype(np.float32), 0, 1); h, w = x.shape; m = _pad_reflect(x, 64); t0 = time.time()
        auto = float(np.median(m - float(np.min(m)))) < .125; on = {"auto": auto, "on": True, "off": False}[c["branch"]]; kw = {"target_median": c.get("target", .25)}
        s, mn, md = E.stretch_image_mono(m, **kw) if on else (m, None, None)
        net, _ = E._run_channel_chunked(s, models=models, params=P, progress_cb=lambda *a: None, progress_start=0, progress_total=1, stage_name="x")
        if not on:
            fin = net
        elif c.get("inverse", "suite") == "suite":
            fin = E.unstretch_image_mono(net, md, mn)
        else:                                                # the forward transform undone with its own constants
            tm, o = kw["target_median"], np.float64(md); y = net.astype(np.float64)
            # solve y = (o-1) t x / (o (t + x - 1) - t x) for x
            fin = np.clip(y * o * (tm - 1) / ((o - 1) * tm - y * (o - tm)) + float(mn), 0, 1).astype(np.float32)
        fin = np.clip(fin, 0, 1).astype(np.float32); cr = np.s_[64:64 + h, 64:64 + w]
        np.savez(out / f"{c['id']}.npz", final=fin[cr], net=net[cr], net_in=s[cr])
        (out / f"{c['id']}.json").write_text(json.dumps({**c, "stretched": on, "auto_would": auto, "min": None if mn is None else float(mn), "median": None if md is None else float(md),
            "net_median": float(np.median(net)), "seconds": round(time.time() - t0, 1), "device": str(models.device)})); print(c["id"], round(time.time() - t0, 1), flush=True)
    except Exception as e:
        (out / f"{c['id']}.failed.json").write_text(json.dumps({**c, "problem": repr(e)})); print(c["id"], "FAILED", e, flush=True)
