"""Reading a measured skyline, and how high it blocks the view.

Points round the compass, {"az", "alt"}, as horizon.py describes them, which
measures and keeps them. Nothing here imports the rest of the program or
touches the telescope: the caller says which file.
"""
import json

import numpy as np


def measured(path):
    """What the last survey or panorama kept in this file: {"skyline": [...], "source",
    "saved", ...}, or {} if nothing has been measured."""
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved.get("skyline"), list) and saved["skyline"] \
        and "alt" in saved["skyline"][0] else {}


def limit(skyline, az, margin=0.0):
    """How high the view is blocked at each bearing in `az` (an array), with
    the margin and each point's own doubt added. Nothing is added to a point
    where the sky was open as low as was looked."""
    az = np.asarray(az, dtype=float)
    if not skyline:
        return np.zeros_like(az)
    points = sorted(skyline, key=lambda p: p["az"])
    tops = [p["alt"] if p.get("open") else min(p["alt"] + p.get("extra", 0) + margin, 90) for p in points]
    return np.interp(az % 360, [p["az"] for p in points], tops, period=360)


def in_the_way(settings, az, margin=None):
    """How high the view is blocked at one bearing, in degrees, from the
    settings' [horizon]: the blocked list and the measured skyline together.
    0 where nothing is known to be in the way."""
    top = 0.0
    for block in settings.get("blocked", []):
        lo, hi = block["from"] % 360, block["to"] % 360
        if (lo <= az % 360 <= hi) if lo <= hi else (az % 360 >= lo or az % 360 <= hi):
            top = max(top, float(block["altitude"]))
    if settings.get("skyline"):
        margin = settings.get("margin", 0) if margin is None else margin
        top = max(top, float(limit(settings["skyline"], np.array([az]), margin)[0]))
    return top
