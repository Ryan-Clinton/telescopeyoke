#!/usr/bin/env python3
"""What is wrong, from everything software can see, in seconds; and every
trip out to the telescope, kept with what was found there.

  ./ty diagnose                  USB, the mount, the focuser, the jobs and both
                                 cameras at once (a fresh frame from a camera
                                 nobody holds; the newest saved one otherwise),
                                 the cooler's last figures, the security camera and
                                 what it says of the sky,
                                 then the past trips out that match
  ./ty diagnose --no-frames      the same without opening either camera
  ./ty diagnose trip "why" --checked "what the diagnosis showed"
                                 kept BEFORE the person is asked to go out;
                                 prints the trip's number
  ./ty diagnose found N "what they found" --cause "..." --helped yes|no|unknown
                                 --avoidable yes|no|unknown --lesson "..."
  ./ty diagnose trips [--open]   the trips kept

Moves nothing, never takes a camera another command has, refocuses and
restarts nothing (7 December 2026: the person was sent out to look for dew
while the LED had walked out of the frame, which the run's own frames
showed). The trips are under config.DATA (cache/trips.jsonl), each outcome
a line of its own beside its trip, so nothing is rewritten.
"""
import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config

ROOT = config.ROOT
TRIPS = config.DATA / "cache" / "trips.jsonl"
FRAMES = config.DATA / "frames"
LASH = config.DATA / "cache" / "dec-lash"
WAIT_S = 25          # the most any one check is given: a hung device never holds up the rest


def _run(words, timeout=WAIT_S):
    """A project command's output, or why there is none."""
    try:
        done = subprocess.run(words, cwd=config.SRC, capture_output=True, text=True, timeout=timeout)
        text = (done.stdout + done.stderr).strip()
        return text if done.returncode == 0 else f"(exit {done.returncode}) {text}"
    except subprocess.TimeoutExpired:
        return f"no answer in {timeout} s"
    except OSError as e:
        return f"could not run: {e}"


def usb():
    found = _run(["lsusb"], 5)
    lines = [ln for ln in found.splitlines() if "hub" not in ln.lower()]
    dropped = _run(["journalctl", "-k", "--since", "-30min", "--no-pager", "-q"], 5)
    gone = [ln for ln in dropped.splitlines() if "disconnect" in ln.lower()]
    return "\n".join(lines + [f"{len(gone)} USB disconnects in the last 30 min" + (f"; last: {gone[-1]}" if gone else "")])


def mount_state():
    import mount
    held = mount.owner()
    if held and held.get("pid") != __import__("os").getpid():
        return f"held by process {held.get('pid')}: {' '.join(held.get('argv') or [])[:100]} (not asked, to keep off its link)"
    return _run([sys.executable, "mount.py", "status"], 20)


def focuser_state():
    import focuser
    kept = focuser.position()
    if not kept:
        return "no position kept (never zeroed)"
    age = (time.time() - kept.get("updated", 0)) / 3600
    return f"at {kept['position']:+d} (zero: {kept.get('zero')}); last moved {age:.1f} h ago"


def jobs():
    return _run([sys.executable, "jobs.py"], 10)


def measure(image):
    """Level, spread, saturation, sharpness, and the brightest spot's place
    and distance from the nearest edge: enough to tell blank from soft from
    a light leaving the picture."""
    import numpy as np
    from landmark import sharpness
    from scipy.ndimage import uniform_filter
    a = np.asarray(image, dtype=np.float64)
    if a.ndim == 3:
        a = a.mean(axis=2)
    h, w = a.shape
    top = float(np.percentile(a, 99.99))
    smooth = uniform_filter(a, 9)
    y, x = np.unravel_index(int(np.argmax(smooth)), a.shape)
    median, spread = float(np.median(a)), float(np.std(a))
    return {"size": f"{w}x{h}", "median": round(median, 1), "spread": round(spread, 1),
            "top": round(top, 1), "saturated_pct": round(float((a >= a.max()).mean() * 100), 3),
            "sharpness": round(sharpness(a), 2), "brightest": [int(x), int(y)],
            "brightest_above_median": round(float(smooth[y, x]) - median, 1),
            "brightest_edge_px": int(min(x, y, w - 1 - x, h - 1 - y))}


def _newest(paths):
    paths = [p for p in paths if p.is_file()]
    return max(paths, key=lambda p: p.stat().st_mtime) if paths else None


def _load(path):
    import numpy as np
    if path.suffix == ".npy":
        return np.load(path)
    from astropy.io import fits
    return fits.getdata(path)


def _same(a, b):
    import numpy as np
    return a is not None and b is not None and a.shape == b.shape and np.array_equal(a, b)


def camera(which, fresh, exposure):
    """One camera's latest picture, measured. Fresh only when no command has
    the camera; otherwise the newest frame something else kept."""
    if which == "main":
        import cameralock
        held = cameralock.holder()
        alive = held and Path(f"/proc/{held[0]}").exists()
        run = max(FRAMES.glob("*/202*-*"), key=lambda p: p.name, default=None)        # an imaging run's frames are in its own folder
        kept = list(FRAMES.glob("*.fits")) + list(LASH.glob("frames-*/*.npy")) + (list(run.glob("light-*.fits")) if run else [])
        words = [sys.executable, "snap.py", "--camera-test", "--exposure", str(exposure)]
    else:
        import guider
        g = guider.owner()
        alive, held = bool(g), (g.get("pid"), g.get("role")) if g else None
        kept = list((FRAMES / "guide").glob("*.fits"))
        words = [sys.executable, "guidecam.py", "snap", "--exposure", str(exposure)]
    said = ""
    if fresh and not alive:
        before = _newest(kept)
        said = _run(words, 30)
        kept = list(FRAMES.glob("*.fits")) if which == "main" else list((FRAMES / "guide").glob("*.fits"))
        path = _newest(kept)
        if path == before:
            return {"state": "no fresh frame", "said": said[-400:]}
    else:
        path = _newest(kept)
        if alive:
            said = f"held by process {held[0]} ({str(held[1])[:80]}): its newest saved frame used"
    if not path:
        return {"state": "no frame at all", "said": said}
    out = {"state": "fresh" if fresh and not alive else "saved", "said": said, "file": str(path),
           "age_s": round(time.time() - path.stat().st_mtime)}
    try:
        image = _load(path)
        out.update(measure(image))
        older = sorted((p for p in path.parent.glob("*" + path.suffix) if p != path and "later" not in p.name),
                       key=lambda p: p.stat().st_mtime)
        if older and _same(image, _load(older[-1])):
            out["duplicate_of_previous"] = True
    except Exception as e:       # a damaged file says so, and the rest goes on
        out["error"] = f"could not read it: {e}"
    return out


def security_camera():
    """The Reolink's picture, where the rig has one: how lit the place is, and
    the file to look at. Its lights are read, never switched."""
    import gearcam
    import reolink
    if config.DEMO:              # the real one is not the pretend telescope's to look through
        return "not looked through on the pretend telescope"
    if not reolink.ENV.exists() or "REOLINK_HOST" not in reolink.ENV.read_text():
        return "none set up"
    jpg, _, lights = gearcam.reolink_still(gearcam.folder() / "stills")
    return {"look at": str(jpg), **gearcam.look(jpg), "lights": lights}


def sky_seen(pointing=""):
    """What the security camera's watch says of the sky now, and of the part the telescope points at (its map only),
    by the mount's status already read: `pointing`, its words. A held or silent mount leaves that part unknown."""
    import re
    import skycam
    said = skycam.newest()
    if not said:
        return "no look at the sky in the last few minutes (./ty skycam watch)"
    at = re.search(r"RA ([\d.]+) h, Dec ([+-]?[\d.]+)", str(pointing))
    towards = skycam.over(float(at[1]) * 15, float(at[2]), config.load()["site"]) if at else "unknown"
    return {"says": said["words"], "state": said["state"], "by": said["method"], "where the telescope points": towards}


def cooler():
    """The cooler's kept fault and the keeper's last figures, as written down."""
    import altair
    import filepaths
    import records
    kept = records.read(filepaths.KEEPER, empty=None) or {}
    said = {"keeper's last": {k: kept[k] for k in ("sensor_c", "target_c", "ready", "updated") if k in kept} or "none"}
    fault = altair.fault_latched()
    if fault:
        said["fault"] = fault
        if fault.get("kind") == altair.RUNAWAY:
            said["which means"] = "it cooled without obeying, so it had power: the driver or the controller, not a lead"
        elif fault.get("kind") == altair.NO_POWER:
            said["which means"] = "it drew nothing: the 12 V, or a driver that never switched it on"
    return said


def last_good():
    """The start frame of the newest lash run that finished, measured: what
    the main camera's background looked like when the target was in view
    (8 December 2026: a blank frame was put down to dew while its background
    matched the night before's good frames to within 10%)."""
    runs = sorted((p for p in LASH.glob("2*.json") if "-" in p.stem and p.stem.count("-") == 1),
                  key=lambda p: p.stat().st_mtime)
    import sky
    site = config.load()["site"]
    dark = sky.sun_now(site)[0] < -6
    for run in reversed(runs):
        # Night against night, day against day: a lit wall is no reference
        # for a dark garden.
        from datetime import datetime, timezone
        from astropy.time import Time
        when = Time(datetime.fromtimestamp(run.stat().st_mtime, timezone.utc))
        if (sky.sun_now(site, when)[0] < -6) != dark:
            continue
        frames = sorted(LASH.glob("frames-*"), key=lambda p: abs(p.stat().st_mtime - run.stat().st_mtime))
        start = frames[0] / "0000-start.npy" if frames else None
        if start and start.is_file():
            got = measure(_load(start))
            return {"file": str(start), "median": got["median"], "spread": got["spread"],
                    "brightest_above_median": got["brightest_above_median"]}
    return None


def leads(main, guide, good=None, sky=None, fresh=True):
    """Where to look first, from the two cameras together: leads, not causes. `fresh` False: neither was opened,
    so a missing frame says nothing."""
    said = []
    if not fresh:
        pass
    elif "median" not in main and "median" in guide:
        said.append("the main camera gave nothing and the guide camera did: the main camera, its driver or its lead")
    elif "median" in main and "median" not in guide:
        said.append("the guide camera gave nothing and the main camera did: the guide camera or its lead")
    elif "median" not in main and "median" not in guide:
        said.append("neither camera gave a frame: the shared hub or its power (the SV241) before either camera")
    if main.get("duplicate_of_previous"):
        said.append("the main camera's newest frame is the same as the one before: stale frames, a camera jam")
    edge = main.get("brightest_edge_px")
    if edge is not None and edge < 150 and main.get("brightest_above_median", 0) > 5 * max(main.get("spread", 1), 1):
        said.append(f"the brightest thing in the main picture is {edge} px from the edge: a light or target leaving "
                    "the field, not the optics (look at the run's frames in order)")
    # Sharpness is not compared across the two cameras: their scales, pixels
    # and noise differ (tried 7 December 2026: a dark guide frame "out-sharped"
    # a lit main one). Each camera is judged on its own picture.
    flat = {n: c.get("brightest_above_median", 0) < 5 * max(c.get("spread", 1), 1)
            for n, c in (("main", main), ("guide", guide)) if "median" in c}
    # One camera's picture says something about the other's only when both are
    # of now: on 8 December 2026 a 67-minute-old main frame set against a fresh
    # guide frame sent the agent after the guide scope.
    if max(main.get("age_s", 0) or 0, guide.get("age_s", 0) or 0) > 300:
        flat = {}
    if flat.get("main") and flat.get("guide") is False:
        said.append("the main camera sees nothing while the guide camera sees something: the main light path "
                    "(pointing, focus far out, the cap, the filter) before the sky")
    if flat.get("guide") and flat.get("main") is False:
        said.append("the guide camera sees nothing while the main camera sees something: the guide scope's "
                    "pointing or its exposure, or nothing: it is focused for stars and has no record of seeing a near "
                    "light (8 December 2026), so its blank frame is not by itself a fault")
    if flat.get("main") and good and good.get("median") \
            and abs(main["median"] - good["median"]) <= 0.25 * good["median"] \
            and main.get("spread", 0) >= 0.2 * good.get("spread", 0):
        said.append(f"the main picture's background ({main['median']:.0f}) is like the last good run's "
                    f"({good['median']:.0f}, {Path(good['file']).parent.name}): a normal scene with the target "
                    "not in it. Where the tube points, by 'landmark.py scan', before the optics or the sky")
    elif flat.get("main") and good and main.get("spread", 0) < 0.2 * good.get("spread", 0):
        # The 183M's night background is close to its dark level (4 x offset 80 = 320
        # in a 2x2 sum), so a matching median says nothing: on 8 December 2026 357
        # against 347 was read as "a normal scene" while the frame had no structure
        # (spread 9.5 against 211) and the filter wheel answered 0, 0.
        said.append(f"the main picture has no scene in it (spread {main.get('spread', 0):.1f} against the last "
                    f"good run's {good.get('spread', 0):.1f}), only its dark level: the light path closed "
                    "(the filter wheel's own answer, './ty sxwheel status'), focus far out, or pointing")
    elif flat.get("main") and flat.get("guide"):
        said.append("neither camera sees anything above its noise: the sky, the hour or both caps, "
                    "before either camera")
    # The security camera beside them (docs/skycam-spec.md, "The sky or the kit?"). Only its map can clear or
    # blame the telescope's own part of the sky; a star count is of another view.
    towards = (sky or {}).get("where the telescope points")
    if towards == "cloud" and (flat.get("main") or flat.get("guide")):
        said.append("the security camera has cloud where the telescope points: wait for it to pass before focus, guiding or the optics")
    elif towards == "clear" and flat.get("main"):
        said.append("the security camera has clear sky where the telescope points: the kit before the sky (focus, pointing, "
                    "the filter, dew" + (", the camera itself" if flat.get("guide") is False else "") + ")")
    elif towards == "clear" and flat.get("guide"):
        said.append("the security camera has clear sky where the telescope points: the guide camera or its focus before the sky")
    elif sky and sky.get("by") == "count" and sky["state"] == "cloud" and flat.get("main") and flat.get("guide"):
        said.append("the security camera counts no stars in its own view either: likely cloud, not proven where the telescope points")
    for name, c in (("main", main), ("guide", guide)):
        if c.get("age_s", 0) > 3600 and c.get("state") == "saved":
            said.append(f"the {name} camera's newest frame is {c['age_s'] // 60} min old: not the scene now")
    return said


def past(words=None, last=8):
    """The trips kept, newest last, each with its outcome when there is one;
    with `words`, those whose reason or finding share one of them."""
    import records
    entries = records.lines(TRIPS)
    trips = {e["id"]: dict(e) for e in entries if e.get("kind") == "trip"}
    for e in entries:
        if e.get("kind") == "found" and e.get("id") in trips:
            trips[e["id"]]["outcome"] = e
    found = list(trips.values())
    if words:
        keys = {w.lower() for w in words if len(w) >= 3}
        found = [t for t in found if keys & set(json.dumps(t).lower().replace('"', " ").split())]
    return found[-last:] if last else found


def diagnose(fresh=True, exposure=0.5):
    began = time.monotonic()
    checks = {"usb": usb, "mount": mount_state, "focuser": focuser_state, "jobs": jobs,
              "cooler": cooler, "security camera": security_camera,
              "main camera": lambda: camera("main", fresh, exposure),
              "guide camera": lambda: camera("guide", fresh, exposure)}
    with ThreadPoolExecutor(len(checks)) as pool:
        running = {k: pool.submit(f) for k, f in checks.items()}
        got = {}
        for k, f in running.items():
            try:
                got[k] = f.result(timeout=WAIT_S + 35)
            except Exception as e:
                got[k] = f"failed: {e}"
    try:
        got["last good"] = last_good()
    except Exception as e:            # an unreadable old run never stops the diagnosis
        got["last good"] = f"failed: {e}"
    try:
        got["sky"] = sky_seen(got["mount"])
    except Exception as e:            # extra evidence: never stops the diagnosis
        got["sky"] = f"failed: {e}"
    got["leads"] = leads(got["main camera"] if isinstance(got["main camera"], dict) else {},
                         got["guide camera"] if isinstance(got["guide camera"], dict) else {},
                         got["last good"] if isinstance(got["last good"], dict) else None,
                         got["sky"] if isinstance(got["sky"], dict) else None, fresh)
    got["past trips"] = past()
    got["seconds"] = round(time.monotonic() - began, 1)
    return got


def trip(why, checked):
    import records
    n = max([e.get("id", 0) for e in records.lines(TRIPS)] + [0]) + 1
    TRIPS.parent.mkdir(parents=True, exist_ok=True)
    entry = {"kind": "trip", "id": n, "when": time.strftime("%Y-%m-%d %H:%M"), "why": why, "checked": checked,
             "rig": config.RIG or "owner", "commit": records.commit()}
    with open(TRIPS, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def found(n, what, cause, helped, avoidable, lesson):
    entry = {"kind": "found", "id": n, "when": time.strftime("%Y-%m-%d %H:%M"), "found": what, "cause": cause,
             "helped": helped, "avoidable": avoidable, "lesson": lesson}
    with open(TRIPS, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return entry


def show(got):
    for k, v in got.items():
        if k in ("leads", "past trips", "seconds"):
            continue
        print(f"== {k}")
        print("\n".join(f"  {a}: {b}" for a, b in v.items()) if isinstance(v, dict) else "  " + str(v).replace("\n", "\n  "))
    print("== leads (where to look first; not causes)")
    print("\n".join("  - " + s for s in got["leads"]) or "  none from the cameras")
    print("== past trips out")
    for t in got["past trips"]:
        o = t.get("outcome")
        print(f"  #{t['id']} {t['when']}: {t['why']} -> "
              + (f"found {o['found']}; cause {o['cause']}; helped {o['helped']}; avoidable {o['avoidable']}; "
                 f"lesson: {o['lesson']}" if o else "OPEN: no outcome recorded yet"))
    print(f"({got['seconds']} s)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", nargs="?", default="look", choices=["look", "trip", "found", "trips"])
    ap.add_argument("words", nargs="*")
    ap.add_argument("--no-frames", action="store_true", help="open neither camera; saved frames only")
    ap.add_argument("--exposure", type=float, default=0.5, help="seconds, for a fresh frame")
    ap.add_argument("--checked", default="", help="for trip: what the diagnosis showed before asking")
    ap.add_argument("--cause", default="unknown")
    ap.add_argument("--helped", default="unknown", choices=["yes", "no", "unknown"])
    ap.add_argument("--avoidable", default="unknown", choices=["yes", "no", "unknown"])
    ap.add_argument("--lesson", default="")
    ap.add_argument("--open", action="store_true", help="for trips: only those with no outcome")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    if args.action == "trip":
        if not args.words or not args.checked:
            ap.error('trip needs why, and --checked "what the diagnosis showed"')
        got = trip(" ".join(args.words), args.checked)
        print(json.dumps(got) if args.json else f"trip #{got['id']} kept: {got['why']}")
    elif args.action == "found":
        if len(args.words) < 2 or not args.words[0].isdigit():
            ap.error('found needs the trip number and what was found')
        got = found(int(args.words[0]), " ".join(args.words[1:]), args.cause, args.helped, args.avoidable, args.lesson)
        print(json.dumps(got) if args.json else f"trip #{got['id']}: outcome kept")
    elif args.action == "trips":
        got = [t for t in past(last=None) if not (args.open and t.get("outcome"))]
        print(json.dumps(got, indent=1) if args.json else
              "\n".join(f"#{t['id']} {t['when']} {t['why']} -> {(t.get('outcome') or {}).get('found', 'OPEN')}"
                        for t in got) or "no trips kept")
    else:
        got = diagnose(fresh=not args.no_frames, exposure=args.exposure)
        if args.words:
            got["past trips"] = past(args.words)
        print(json.dumps(got, indent=1, default=str) if args.json else "", end="")
        if not args.json:
            show(got)


if __name__ == "__main__":
    main()
