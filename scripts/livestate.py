#!/usr/bin/env python3
"""The sky and the guiding as they are now, each reading with its time.

    ./ty livestate sky         satellite, airports, radar, security camera, telescope
    ./ty livestate guiding     what PHD2 is doing, and its last session ten minutes at a time
    ./ty livestate sky --json

For someone asking from far away (the MCP server, chatlink.py), who cannot
look out of the window. Every reading says which it is:

- live: taken recently enough to be the sky, or the guiding, now;
- stale: the last there is, too old to say what it is like now;
- unavailable: there is none, and why.

Only reads. The satellite, airports and radar are looked at again when the
kept look is old, as ./ty clouds and ./ty rain do.
"""
import argparse
import concurrent.futures
import math
import threading
import time
from datetime import datetime, timezone

import interface

SATELLITE_S = 40 * 60       # clouds.evidence's own rule: an older picture is no verdict
AIRPORT_S = 75 * 60
RADAR_S = 30 * 60
TELESCOPE_S = 15 * 60       # the telescope's own star count: cloud moves in minutes
ANSWER_S = 45               # a source slower than this is unavailable, and never holds up the others
RAIN_AGAIN_S = 5 * 60       # the radar is a picture every 15 minutes
LOG_S = 60                  # PHD2 writes its log at every step
BLOCK_S = 600
SESSIONS = 12               # the newest told: a night of many short ones is not all sent
_rain, _lock = {}, threading.Lock()


def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def reading(t, good_for, says, now=None, **more):
    """One source's answer with its time: live while it is under `good_for` seconds old."""
    age = max(0, round((now or time.time()) - t))
    return {"state": "live" if age <= good_for else "stale", "observed_at": iso(t), "age_s": age, "says": says, **more}


def none(why):
    return {"state": "unavailable", "why": str(why)}


def _safe(work):
    """A source that fails is unavailable and says why; it never loses the others."""
    try:
        return work()
    except (Exception, SystemExit) as problem:     # an older-style refusal is a SystemExit
        return none(f"{type(problem).__name__}: {problem}")


def satellite(found, now=None):
    if not found.get("satellite") or not found.get("satellite_time"):
        return none(found.get("satellite_why") or "no picture")
    return reading(datetime.fromisoformat(found["satellite_time"]).timestamp(), SATELLITE_S,
                   f"{found['satellite']} over the telescope", now, source=found.get("satellite_source"))


def airports(found, now=None):
    if found.get("airports") is None:           # not asked successfully: says nothing of what the airports see
        return [none(found.get("why") or "the airports' weather service did not answer in time")]
    now = now or time.time()
    taken = found.get("at", now)
    out = [reading(taken - 60 * a["age_min"], AIRPORT_S, a["says"], now, name=a["name"], km=a["km"], direction=a["from"])
           for a in found.get("airports") or [] if a.get("age_min") is not None]
    return out or [none("no airport nearby has reported")]


def radar(look, now=None):
    if look.get("error") or not look.get("picture_at"):
        return none(look.get("error") or "no radar picture")
    here = look.get("rain_here")
    return reading(datetime.fromisoformat(look["picture_at"]).timestamp(), RADAR_S,
                   "the site was not measured" if here is None else "rain over the site" if here else "no rain over the site",
                   now, rain_here=here, detail=look.get("lines", []))


def _rain_look():
    import rain
    with _lock:
        if not _rain or time.time() - _rain["t"] > RAIN_AGAIN_S:
            _rain.update(look=rain.look(), t=time.time())
        return _rain["look"]


def security_camera(now=None):
    import skycam
    now = now or time.time()
    last = skycam.newest(now) or next(iter(reversed(skycam.answers())), None)
    if not last:
        return none("no security camera has looked at the sky")
    good = last.get("good_until", last["t"] + 600) - last["t"]
    return reading(last["t"], good, last["words"], now, sky=last["state"])


def telescope(now=None):
    """The telescope's own newest star count (skywatch.py's look, or an imaging frame)."""
    import clouds
    rows = [r for r in clouds._looks((now or time.time()) - 7 * 86400)
            if r.get("source") != "radar" and r.get("kind", "clear") == "clear"]
    if not rows:
        return none("the telescope's camera has not looked at the sky this week")
    last = max(rows, key=lambda r: r["t"])
    sky = {True: "clear", False: "cloud", None: "unknown"}[last.get("yes")]
    return reading(last["t"], TELESCOPE_S, f"{sky} ({last.get('detail') or 'no star count'})", now, sky=sky)


def kit():
    """Where the telescope is, on its owner's word (kitwatch.py)."""
    import kitwatch
    kept = kitwatch.status()
    if not kept.get("state"):
        return {"where": "not recorded", "since": None}
    return {"where": {"in": "indoors", "out": "outside", "bagged": "outside, covered"}.get(kept["state"], kept["state"]),
            "since": iso(kept["since"]) if kept.get("since") else None}


def sky():
    """Is it clouded out now? Every source's own answer, never one verdict made of them."""
    import clouds
    pool = concurrent.futures.ThreadPoolExecutor(2)
    asked = [pool.submit(_safe, clouds.evidence), pool.submit(_safe, _rain_look)]
    concurrent.futures.wait(asked, timeout=ANSWER_S)
    pool.shutdown(wait=False)
    # It goes on being read, so the next question has it (a small computer's first look at the radar took longer than this).
    found, look = (a.result() if a.done() else none(f"still being read after {ANSWER_S} s: ask again in a minute") for a in asked)
    lost = found.get("state") == "unavailable"
    near = [found] if lost else _safe(lambda: airports(found))
    return {"asked_at": iso(time.time()), "telescope_is": _safe(kit),
            "satellite": found if lost else _safe(lambda: satellite(found)),
            "airports": near if isinstance(near, list) else [near],
            "radar": look if look.get("state") == "unavailable" else _safe(lambda: radar(look)),
            "security_camera": _safe(security_camera), "telescope_camera": _safe(telescope),
            "note": "Observed, not forecast: get_observing_state and get_night_plan have the forecast. Where sources "
                    "disagree, say so, and go by the cameras and the airports. A stale reading says nothing about now."}


def _rms(errors):
    return round(math.sqrt(sum(e * e for e in errors) / len(errors)), 2) if errors else None


def blocks(log, start, end):
    """A guiding session ten minutes at a time: [{from, rms, max, steps, star_lost}], in arcseconds (or pixels)."""
    out, scale = [], log.at(start)[0]
    t = start
    while t < end:
        steps = [d for when, d in log.steps if t <= when < min(t + BLOCK_S, end + 1)]
        good = [d * (scale or 1.0) for d in steps if d is not None]
        out.append({"from": iso(t), "rms": _rms(good), "max": round(max(good), 2) if good else None,
                    "steps": len(steps), "star_lost": len(steps) - len(good)})
        t += BLOCK_S
    return out


def last_session(now=None):
    """PHD2's newest guide log with guiding in it, its sessions in ten-minute blocks."""
    import companion
    import phd2
    logs = phd2.own_logs()
    for path in reversed(logs):
        log = companion.GuideLog([path])
        if not log.steps:
            continue
        ended = log.steps[-1][0]
        spans = [(a, b if b is not None else ended) for a, b in log.sessions]
        spans = [(a, b) for a, b in spans if any(a <= t <= b for t, _ in log.steps)]
        if not spans:
            continue
        told = spans[-SESSIONS:]
        return reading(ended, LOG_S, f"{len(spans)} session(s), {sum(b - a for a, b in spans) / 60:.0f} min guided in all"
                       + (f"; the newest {len(told)} here" if len(told) < len(spans) else ""), now,
                       unit="arcsec" if log.at(told[-1][0])[0] else "px",
                       sessions=[{"start": iso(a), "end": iso(b), "minutes": round((b - a) / 60, 1),
                                  "blocks": blocks(log, a, b)} for a, b in told])
    return none("PHD2 has no guide log here")


def guiding():
    """What PHD2 says it is doing now, and how its newest session went."""
    def asked():
        import phd2
        try:
            said = phd2.status()
        except interface.Refusal:
            return none("PHD2 is not running")
        return reading(time.time(), LOG_S, f"PHD2 says {said['state']}", phd2_state=said["state"],
                       equipment_connected=said["equipment_connected"])
    return {"asked_at": iso(time.time()), "now": _safe(asked), "last_session": _safe(last_session),
            "note": "rms is the whole error, RA and Dec together. A session that is stale is over: it says how "
                    "guiding went then, not how it is now."}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", choices=("sky", "guiding"))
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    def work():
        got = {"sky": sky, "guiding": guiding}[args.what]()
        if not args.json:
            for name, r in got.items():
                for one in r if isinstance(r, list) else [r]:
                    if isinstance(one, dict) and "state" in one:
                        print(f"{one.get('name', name)}: {one['state']}, {one.get('says') or one.get('why')}"
                              + (f" ({one['age_s'] // 60} min ago)" if "age_s" in one else ""))
        return got

    interface.main(f"livestate {args.what}", work, args.json)


if __name__ == "__main__":
    main()
