"""How deep a stack should reach: the kept depth measurements and the model fitted to them."""
import json
import math

import numpy as np

import config
import interface

DARKEST_SKY = 23.0   # mag per square arcsecond: fainter than any real night sky


PATROL_BANDS = ("L", "")   # the patrols' band; "" the 183C's unfiltered frames


def broadband_here(session):
    """Whether a session's frames were taken by the camera in use, through
    its present light path, in the patrols' band (L): the only depths
    that say anything about this rig's patrols (G against Gaia). The 183C's
    and the 183M's, L, R, G, B and Ha, were pooled until 2 December 2026. A session
    with no frame left to read cannot say and is passed over."""
    from astropy.io import fits
    import stacking
    frame = next(iter(sorted(session.glob("light-*.fits"))), None)
    if frame is None:
        return False
    try:
        header = fits.getheader(frame, 1)
    except (OSError, IndexError):
        try:
            header = fits.getheader(frame)
        except OSError:
            return False
    camera, focal = config.light_path()
    took, at = stacking.camera_of(header)
    return (took == camera and (at is None or at == focal)
            and str(header.get("FILTER") or "").strip() in PATROL_BANDS)


def measurements(folder=None):
    """Every kept measurement of a stack's depth, as rows of (seconds, star
    width in arcseconds, sky in mag per square arcsecond, magnitude at which
    half the planted stars were found), from each depth.json under frames/:
    the whole stack and each step of a sweep."""
    rows = []
    for path in sorted((folder or config.DATA / "frames").glob("**/*depth.json")):
        if not broadband_here(path.parent):
            continue
        r = json.loads(path.read_text(encoding="utf-8"))
        width, sky = r.get("fwhm_arcsec"), r.get("sky_mag_per_arcsec2")
        whole = r.get("completeness", {}).get("all", {}).get("mag_50")
        # A sky no real sky gives is a calibration fault, not a measurement:
        # 1 November 2026's 46.13 came from a negative stack.
        if width and sky is not None and sky <= DARKEST_SKY and whole is not None and r.get("exposure_s"):
            rows.append({"stack": r.get("stack", str(path.parent)), "session": str(path.parent),
                         "seconds": float(r["exposure_s"]),
                         "fwhm_arcsec": width, "sky": sky, "mag_50": whole})
        for step in r.get("sweep", []):
            if width and sky is not None and step.get("mag_50", {}).get("all") is not None:
                rows.append({"stack": f"{r.get('stack', path.parent)} first {step['exposure_s']:g} s",
                             "session": str(path.parent),
                             "seconds": float(step["exposure_s"]), "fwhm_arcsec": width, "sky": sky,
                             "mag_50": step["mag_50"]["all"]})
    return rows


TIME_AFTER = 5       # independent stacks needed before the time term is fitted
SKY_LIMITED = 1.25   # mag per decade of time when only the sky's noise matters
FREE_AFTER = 20      # independent stacks needed before the width and sky terms are fitted too


def fit(rows, free=False):
    """The model mag_50 = constant + time x log10(seconds) + fwhm x log10(FWHM")
    + sky x sky, with how far each measurement sits from it. Normally only
    the constant and the time term are fitted, and the width and sky terms
    are held at what a perfect detector against the sky would give (-2.5
    and 0.5). With `free`, all four are fitted, which needs FREE_AFTER
    independent stacks: the steps of one sweep share their night's star
    width and sky, so they count as one."""
    if not rows:
        raise interface.Refusal("INVALID_REQUEST", "Too few depth measurements to fit: run "
                                "depth.py --plant on a few stacks, or --sweep on one.")
    independent = len({r.get("session", r["stack"]) for r in rows})
    t = np.log10([r["seconds"] for r in rows])
    w = np.log10([r["fwhm_arcsec"] for r in rows])
    sky = np.array([r["sky"] for r in rows])
    m = np.array([r["mag_50"] for r in rows])
    if free:
        if independent < FREE_AFTER:
            raise interface.Refusal("INVALID_REQUEST", f"Fitting every term needs {FREE_AFTER} independent "
                                    f"stacks, nights of different focus and sky; there are {independent}.")
        terms, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(m)), t, w, sky]), m, rcond=None)
        constant, slope, width, darkness = (float(v) for v in terms)
    elif independent < TIME_AFTER:
        # Too few stacks to say how depth grows with time (2 December 2026:
        # three L stacks of different fields fitted -0.62 mag a doubling):
        # held at the sky-limited 1.25, only the constant fitted.
        slope, width, darkness = SKY_LIMITED, -2.5, 0.5
        constant = float(np.mean(m - slope * t + 2.5 * w - 0.5 * sky))
    else:
        slope, constant = np.polyfit(t, m + 2.5 * w - 0.5 * sky, 1)
        width, darkness = -2.5, 0.5
    model = {"constant": round(float(constant), 3), "time": round(float(slope), 3),
             "fwhm": round(width, 3), "sky": round(darkness, 3), "measurements": len(rows),
             "independent": independent, "free": bool(free)}
    for r in rows:
        r["predicted"] = round(predict(model, r["fwhm_arcsec"], r["sky"], r["seconds"]), 2)
        r["off_by"] = round(r["mag_50"] - r["predicted"], 2)
    model["scatter"] = round(float(np.std([r["off_by"] for r in rows])), 3)
    return model, rows


def predict(model, fwhm_arcsec, sky, seconds):
    """The magnitude at which half of faint stars would be found."""
    return (model["constant"] + model["time"] * math.log10(seconds)
            + model["fwhm"] * math.log10(fwhm_arcsec) + model["sky"] * sky)
