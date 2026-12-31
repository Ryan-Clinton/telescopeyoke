"""The pictures being built up (the file FILE names) and how far each filter has
got. Reads only."""
import json
import tomllib
from datetime import datetime
from pathlib import Path

import config

# In a folder of its own: every programmes/*.toml is a discovery programme.
# That file is the author's own list: a rig whose data is kept apart (a fresh install, a named rig, the demo) has its own,
# in the same form, and none until its owner has said what they want (31 December 2026: a new owner was told that the
# author's nebulae were their pictures in progress).
FILE = config.ROOT / "programmes" / "pictures" / "aims.toml" if config.DATA == config.ROOT else config.DATA / "pictures.toml"
WHERE = "programmes/pictures/aims.toml" if config.DATA == config.ROOT else str(FILE)      # as it is said
RGB = ("R", "G", "B")


def aims(path=None):
    """Every picture in the file that is not finished."""
    try:
        found = tomllib.loads(Path(path or FILE).read_text(encoding="utf-8")).get("picture", [])
    except FileNotFoundError:
        return []
    return [p for p in found if p.get("status", "active") != "finished"]


def sky_of(target):
    """Siril's background model for this picture (`sky` in its aim), or its usual one."""
    import stacking
    return next((str(p["sky"]) for p in aims() if "sky" in p
                 and stacking.folder_name(p["target"]) == stacking.folder_name(target)), "rbf")


def _band(session):
    """The filter a session was taken in, from its first frame's header."""
    from astropy.io import fits
    first = next(iter(sorted(session.glob("light-*.fits"))), None)
    if first is None:
        return None
    try:
        with fits.open(first) as f:
            return f[-1].header.get("FILTER")      # a compressed frame's cards are in its last part
    except OSError:
        return None


def kept_since(target, since, data=None):
    """Minutes of light kept in each filter by the sessions after `since` (a
    date): the quality pass's count, or the run's own where there has been
    no pass."""
    import outcome
    import stacking
    minutes = {}
    for s in sorted(((data or config.DATA) / "frames" / stacking.folder_name(target)).glob("*/")):
        try:
            began = datetime.strptime(s.name, "%Y%m%d-%H%M%S")
        except ValueError:
            continue
        if (since and began.date() <= since) or (s / "not-for-pictures").exists():
            continue
        stack = (outcome._json(s / "restack.json") or {}).get("summary") or {}
        seconds = stack.get("total_exposure_s")
        if seconds is None:
            each = (outcome._json(s / "session.json") or {}).get("exposure") or 0
            seconds = each * sum(1 for f in outcome.frames_log(s) if f.get("accepted"))
        band = _band(s)
        if seconds and band:
            minutes[band] = minutes.get(band, 0) + seconds / 60
    return {k: round(v) for k, v in minutes.items()}


def stacked(target, data=None):
    """Minutes in each filter's best stack (frames/NAME/combined-FILTER)."""
    import stacking
    out = {}
    for c in ((data or config.DATA) / "frames" / stacking.folder_name(target)).glob("combined-*/restack.json"):
        try:
            seconds = json.loads(c.read_text(encoding="utf-8"))["summary"]["total_exposure_s"]
        except (OSError, ValueError, KeyError, TypeError):
            continue
        out[c.parent.name.removeprefix("combined-")] = round(seconds / 60)
    return out


def wanted(aim):
    """What a filter's aim asks for, in words, as it was said."""
    if aim.get("enough"):
        return "enough"
    amount = aim.get("add_minutes")
    if isinstance(amount, list):
        low, high = (f"{m / 60:g}" for m in amount)
        return f"{low} to {high} hours more"
    return f"{amount:g} min more" if amount else "more, no amount set"


def progress(picture, data=None):
    """Each filter's row: {"filter", "wanted", "least", "most", "added" since
    the aim was said, "stacked", "state": "enough", "reached" or "wanted",
    "moon", "first"}. A range is reached at its lower end."""
    added = kept_since(picture["target"], picture.get("since"), data)
    have = stacked(picture["target"], data)
    rows = []
    for name, aim in picture.get("filters", {}).items():
        got = round(sum(added.get(b, 0) for b in RGB)) if name == "RGB" else added.get(name, 0)
        amount = aim.get("add_minutes")
        least, most = amount if isinstance(amount, list) else (amount, amount)
        rows.append({"filter": name, "wanted": wanted(aim), "least": least, "most": most, "added": got,
                     "stacked": sum(have.get(b, 0) for b in RGB) if name == "RGB" else have.get(name, 0),
                     "state": "enough" if aim.get("enough") else "reached" if least and got >= least else "wanted",
                     "moon": aim.get("moon"), "first": bool(aim.get("first"))})
    return sorted(rows, key=lambda r: (r["state"] != "wanted", not r["first"]))
