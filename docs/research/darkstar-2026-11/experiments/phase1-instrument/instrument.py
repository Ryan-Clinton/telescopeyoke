"""Phase 1: Dark Star's own command line, with every stage of the mono path captured.

Run with the suite's own Python: `PYTHON instrument.py IN.fits OUT.fits RUN_DIR [ARGS...]`
(extra ARGS go to the command line, e.g. `--darkstar-processing-path mono_per_channel`). Wraps the
engine's functions (see PROTOCOL.md): each wrapper calls the original with the same arguments and
returns its result untouched, keeping a copy of what passed through in RUN_DIR/stages.npz and a
summary in RUN_DIR/stages.json. Then runs `cli.main(["darkstar", "-i", IN, "-o", OUT, "--gpu"])`
exactly as the `cosmicclarity` command does. Nothing in the computation is changed.
"""
import json, sys, time
from pathlib import Path
import numpy as np

src, dst, run_dir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
from setiastro.saspro.cosmicclarity_engines import darkstar_engine as E  # noqa: E402
from setiastro.saspro import cli  # noqa: E402

keep, info = {}, {"batches": [], "tiles": [], "autocast_entered": [], "calls": []}


def stats(a):
    a = np.asarray(a, np.float32)
    s = {"shape": list(a.shape), "min": float(a.min()), "max": float(a.max()), "median": float(np.median(a))}
    if a.ndim == 3 and a.shape[2] == 3:        # how far the channels differ (identical for mono data)
        s["channel_spread_max"] = float(np.abs(a - a[..., :1]).max())
    return s


def plane(a):
    a = np.asarray(a, np.float32)
    return (a[..., 0] if a.ndim == 3 else a).copy()


def put(name, a):
    """Each capture is kept under its name and the call's number (the hybrid path tiles twice)."""
    n = sum(k.startswith(name + "_") for k in keep); keep[f"{name}_{n}"] = a; return n


def wrap(name, before=None, after=None):
    orig = getattr(E, name)

    def inner(*a, **k):
        info["calls"].append(name)
        if before:
            before(*a, **k)
        r = orig(*a, **k)
        if after:
            after(r, *a, **k)
        return r
    setattr(E, name, inner)


def impl_in(img, *, models, params, **_):
    x = np.asarray(img, np.float32); put("engine_input", plane(x))
    info["engine_input"] = stats(x); info["params"] = {k: getattr(params, k) for k in params.__dataclass_fields__}
    info["device"] = str(models.device); info["is_onnx"] = bool(models.is_onnx)
    m = np.clip(x, 0, 1); mm = float(np.median(m - float(np.min(m))))
    info["decision"] = {"min": float(m.min()), "median_minus_min": mm, "stretched": mm < 0.125}


def stretch_out(r, img, *a, **k):
    put("stretched", plane(r[0]))
    info.setdefault("stretch", []).append({"orig_min": np.ravel(r[1]).tolist(), "orig_med": np.ravel(r[2]).tolist(), **stats(r[0])})


def tiles_in(tiles_rgb, *, model, models, padded_h, padded_w, batch_size, **_):
    n = put("tiles_in", np.stack([np.pad(t[..., 0], ((0, padded_h - t.shape[0]), (0, padded_w - t.shape[1])))
                                  for t in tiles_rgb]).astype(np.float32))
    info["tiles"].append({"call": n, "model": "mono" if model is models.mono_model else "colour", "n": len(tiles_rgb),
                          "padded": [padded_h, padded_w], "batch_size_asked": batch_size,
                          "shapes": [list(t.shape[:2]) for t in tiles_rgb]})


def tiles_out(r, *a, **k):
    outs = r[0]; ph, pw = k["padded_h"], k["padded_w"]
    put("tiles_out", np.stack([np.pad(o[..., 0], ((0, ph - o.shape[0]), (0, pw - o.shape[1]))) for o in outs]).astype(np.float32))
    info.setdefault("tiles_out_channel_spread_max", []).append(float(max(np.abs(o - o[..., :1]).max() for o in outs)))


def stitch_out(r, chunks, out_shape, **k):
    n = put("stitched", plane(r)); keep[f"tile_origin_{n}"] = np.array([(i, j) for _, i, j in chunks])
    info.setdefault("stitch", []).append({**stats(r), "chunk_size": k.get("chunk_size"), "overlap": k.get("overlap")})


def lane_out(name):
    def f(r, *a, **k):
        put(name, plane(r[0])); info.setdefault(name, []).append(stats(r[0]))
    return f


def recombine_out(r, target_rgb, new_luma, *a, **k):
    put("recombined", plane(r)); info["recombined"] = stats(r)


def unstretch_in(img, orig_meds, orig_min):
    x = np.asarray(img, np.float32); put("before_inverse", plane(x))
    info["inverse"] = {"median_now": np.ravel(np.median(x, axis=(0, 1)) if x.ndim == 3 else np.median(x)).tolist(),
                       "orig_med": np.ravel(orig_meds).tolist(), "orig_min": np.ravel(orig_min).tolist()}


def unstretch_out(r, *a, **k):
    put("after_inverse", plane(r)); info["inverse"].update(stats(r))


wrap("_darkstar_impl", before=impl_in)
for s in ("stretch_image_mono", "stretch_image_unlinked_rgb"):
    wrap(s, after=stretch_out)
for s in ("unstretch_image_mono", "unstretch_image_unlinked_rgb"):
    wrap(s, before=unstretch_in, after=unstretch_out)
wrap("_infer_tiles_rgb_batched", before=tiles_in, after=tiles_out)
wrap("stitch_chunks_soft_blend", after=stitch_out)
wrap("_run_channel_chunked", after=lane_out("lane_mono"))
wrap("_run_rgb_chunked_with_model", after=lane_out("lane_colour"))
wrap("_recombine_luminance_linear_scale", after=recombine_out)

# The inference path actually taken: the batch sizes tried and whether autocast was entered.
_iter = E._iter_batch_sizes
E._iter_batch_sizes = lambda bs: (info["batches"].append(b) or b for b in _iter(bs))
_ac = E._autocast_context


def autocast(torch, device):
    c = _ac(torch, device); name = type(c).__module__ + "." + type(c).__qualname__
    info["autocast_entered"].append("autocast" in name.lower()); info["autocast_type"] = name
    return c


E._autocast_context = autocast
_np_to_torch = E.np_to_torch


def to_torch(arr, *a, **k):
    t = _np_to_torch(arr, *a, **k); info["tensor_dtype_from_numpy"] = str(t.dtype); return t


E.np_to_torch = to_torch

if __import__("os").environ.get("TY_FULL"):                     # the model's own boundary, every channel
    import hashlib
    _load = E.load_darkstar_models

    def load_models(**k):
        m = _load(**k)
        for nm in ("mono_model", "color_model"):
            mod = getattr(m, nm, None)
            if mod is None or not hasattr(mod, "register_forward_hook") or getattr(mod, "_ty", None):
                continue
            mod._ty = True
            w = hashlib.sha256()
            for _, v in sorted(mod.state_dict().items()):
                w.update(v.detach().cpu().float().contiguous().numpy().tobytes())
            info.setdefault("weights_sha256", {})[nm] = w.hexdigest()

            def hook(_m, args, out, nm=nm):
                dig = lambda x: hashlib.sha256(x.detach().cpu().contiguous().numpy().tobytes()).hexdigest()
                info.setdefault("forward", []).append({"model": nm, "in_shape": list(args[0].shape), "in_dtype": str(args[0].dtype),
                    "in_device": str(args[0].device), "out_shape": list(out.shape), "out_dtype": str(out.dtype),
                    "in_sha256": dig(args[0]), "out_sha256": dig(out), "in_channel_spread": float((args[0] - args[0][:, :1]).abs().max()),
                    "out_channel_spread": float((out - out[:, :1]).abs().max())})
            mod.register_forward_hook(hook)
        return m
    E.load_darkstar_models = load_models

t0 = time.time()
code = cli.main(["darkstar", "-i", src, "-o", dst, "--gpu", *sys.argv[4:]])
info["seconds"] = round(time.time() - t0, 1); info["returncode"] = code
try:
    import torch
    if torch.cuda.is_available():
        info["peak_gpu_bytes"] = int(torch.cuda.max_memory_allocated()); info["gpu"] = torch.cuda.get_device_name(0)
        info["capability"] = list(torch.cuda.get_device_capability())
except Exception as e:  # recorded, not hidden
    info["torch_error"] = repr(e)
info["calls"] = sorted(set(info["calls"]))
np.savez(run_dir / "stages.npz", **keep)
(run_dir / "stages.json").write_text(json.dumps(info, indent=1, default=str))
sys.exit(code)
