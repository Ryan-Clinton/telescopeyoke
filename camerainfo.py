"""What the settings say of the camera in use: what each purpose's frames ask
of it, and the names it writes into a frame's header.

For the routes to a camera, which camera.py chooses between; it offers these
names too.
"""
import json
import time
from pathlib import Path

import config
from tylib.cameraport import usb_state

SETTINGS = config.hardware()

# What a caller wants its frames for, and the binning that asks of the
# camera. A caller names the purpose with cam.use(); only this layer and the
# routes under it know a camera's own settings. Focusing judges brightness
# alone, so its quick frames may be binned whatever that does to the colour
# pattern. Imaging is never binned: the darks, the colour and the plate
# scale all assume the full sensor. Plate-solve frames (mount.where_really)
# are binned on a mono camera that says it is one (Altair's library and the
# keeper do; through INDI they stay unbinned, as before): a quarter of the data down the lead (a 1 s
# frame 1.12 s where the full sensor took 1.54 s, 6 October 2026), and the
# solver is given the field's size, not the pixel scale (1.46"/px on the
# 183M's 2x2 frames, solved). Off unless [camera] solve_binning = 2: on the
# sky through the keeper, 19 November 2026, switching the binning on and
# back cost 2.8-3.0 s a picture and made each solve's frame 4.6 s, slower
# than the full sensor's 1.5-3.6 s.
PROFILES = {"imaging": 1, "focus_fine": 1, "focus_fast": 2,
            "solve": int(SETTINGS["camera"].get("solve_binning", 1))}


def identify(header, cfg=None, model=None):
    """Write into a frame's header which camera took it and through which
    light path: INSTRUME the camera's profile (183c, 183m), TELESCOP the
    train, FOCALLEN its effective focal length in mm, and TY_MODEL the name
    the camera itself gives. A stack never mixes cameras or trains by
    accident (stacking.same_camera)."""
    cfg = cfg or SETTINGS
    if "scope" not in cfg:              # settings made by hand: the rest as configured
        cfg = dict(config.hardware(), camera=cfg.get("camera", {}))
    header["INSTRUME"] = (cfg["camera"].get("name", config.LEGACY_CAMERA), "camera profile")
    train = cfg.get("train") or {"name": header["INSTRUME"]}
    header["TELESCOP"] = (str(train["name"]), "light path (train)")
    header["FOCALLEN"] = (round(config.focal_length(cfg), 1), "effective focal length, mm")
    if model:
        header["TY_MODEL"] = (str(model), "the camera's own name for itself")
    return header

GUIDE_CAMERA = "GPCAMMT9M034M"     # the one guide camera guidecam.py drives

FAULT_LOG = config.camera_folder() / "cache" / "camera-fault.jsonl"   # each camera its own


def keep_fault(result, note="", log=None):
    """One line in the camera-fault log for a speed test, with where the
    camera was on USB: docs/camera-fault.md is written from these."""
    log = Path(log or FAULT_LOG)
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note, "usb": usb_state(),
                            **result}) + "\n")
    return log
