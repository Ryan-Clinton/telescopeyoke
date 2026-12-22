"""The discovery programmes' fields tonight: when each is up in darkness, what
last imaged it and which of its dated events fall tonight.

For the night's runner (schedule.py) and for agent.py's answers alike.
Reads only.
"""
import re

import config
import interface
from planning import targets
import stacking

PROGRAMMES = config.ROOT / "programmes"


def discovery_tonight(demo=False):
    """When each discovery programme's field is up in darkness tonight, in
    the order they come best: what the night is for, before any pretty
    picture. The command is the one each programme's own header names."""
    import tomllib
    import numpy as np
    import sky
    from tylib import watchedstars
    cfg = config.example() if demo or not config.FILE.exists() else config.load()
    night = sky.Night(cfg)
    n = len(night.unix)
    plan = []
    for path in sorted(PROGRAMMES.glob("*.toml")):
        text = path.read_text(encoding="utf-8")
        p = tomllib.loads(text)
        field = p.get("target") or p.get("mosaic")
        # A watched star is placed by its watch (Tabby is in no catalogue).
        found = next((s for s in watchedstars.STARS.values() if s["name"] == field), None)
        try:
            found = found or targets.find_target(field)
        except (interface.Refusal, Exception):
            continue
        alt, az = night.altaz_fixed([found["ra"]], [found["dec"]])
        seen = night.assess({"id": field, "kind": "star"}, np.full(n, found["ra"]),
                            np.full(n, found["dec"]), alt[0], az[0])
        command = re.search(r"then (\./\S+ \S+)", text)
        grid = [int(n) for n in p["grid"].split("x")] if "mosaic" in p and p.get("grid") else [1, 1]
        plan.append({"programme": path.stem, "field": field,
                     "minutes": p.get("minutes"), "mosaic": "mosaic" in p, "panels": grid[0] * grid[1],
                     "command": command.group(1) if command else None,
                     "window": [seen["start"], seen["end"]] if seen else None,
                     "best_time": seen["best"] if seen else None,
                     "best_altitude_deg": seen["best_alt"] if seen else None,
                     "direction": seen["direction"] if seen else None,
                     "last_run": last_run(programme_fields(path.stem, p)),
                     "watch": watches(p, night.times.jd[0], night.times.jd[-1])})
    if not demo:
        # Stars other projects ask for (askedfor.py): candidates, placed by nothing until agreed.
        import askedfor
        plan += askedfor.rows(night, cfg)
    plan.sort(key=lambda r: (r["best_time"] is None, r["best_time"] or 0))
    return plan


def watches(p, start_jd, end_jd):
    """A programme's dated events ([[watch]] in its file, each with its
    source): whether tonight falls inside one of its windows, and the next
    window after tonight. Tabby's proposed companion (2026) is the first."""
    from astropy.time import Time
    day = lambda jd: Time(jd, format="jd").datetime.strftime("%Y-%m-%d")
    out = []
    for w in p.get("watch", []):
        spans = sorted(w.get("windows", []))
        inside = next((s for s in spans if s[0] <= end_jd and s[1] >= start_jd), None)
        later = next((s for s in spans if s[0] > end_jd), None)
        out.append({"what": w["what"], "source": w["source"], "tonight": inside is not None,
                    "window": [day(inside[0]), day(inside[1])] if inside else None,
                    "next": [day(later[0]), day(later[1])] if later else None})
    return out


def programme_fields(name, p):
    """The fields a programme images: its target, or its mosaic's panels."""
    if not p.get("mosaic"):
        return [p.get("target")]
    import patrol
    try:
        return patrol.fields(dict(p, name=name), keep=False)
    except (Exception, interface.Refusal):      # no such object, or no plan: the one name
        return [p["mosaic"]]


def last_run(fields, data=None):
    """When a programme last imaged any of its fields (UTC), from the newest
    session folder holding a picture or frames; None if never. The folder
    names are the local time each session started."""
    from datetime import datetime, timezone
    base = (data or config.DATA) / "frames"
    names = [s.name for f in fields if f for s in (base / stacking.folder_name(f)).glob("*/")
             if re.fullmatch(r"\d{8}-\d{6}", s.name)
             and ((s / "final.fits").is_file() or any(s.glob("light-*.fits")))]
    if not names:
        return None
    return datetime.strptime(max(names), "%Y%m%d-%H%M%S").astimezone(timezone.utc)
