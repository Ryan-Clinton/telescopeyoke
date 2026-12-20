#!/usr/bin/env python3
"""Is the observatory ready to be left? Each check read from what is
running and what the steps kept tonight, never from an agent's memory.

    ./readiness.py            the report, one line a check: ok / NOT / unknown
    ./readiness.py --json     the same as the envelope

Why (17 December 2026): setup was run from memory in 18 of 22 observing
nights, and that night no rain watch ran at all; "setup finished" meant the
first target centred. This says what is true now, so a fresh session, a
session after a summary, or the person, sees the same thing. The streams
are checked last and only once frames are coming: they follow observing,
never lead it. It reads only: nothing here moves or starts anything.
"""
import argparse
import math
import re
import sys
import time
from pathlib import Path

import config

ORDER = ("outside", "rain watch", "clock", "camera", "focus", "polar", "calibration", "schedule", "imaging",
         "streams")


def _ok(name, state, detail):
    return {"check": name, "state": state, "detail": detail}


def _since_noon(now):
    import stream
    return stream.night_began(now)


def check_outside(now, kit=None):
    import kitwatch
    rec = kit if kit is not None else kitwatch.status()
    st, since = rec.get("state"), rec.get("since") or 0
    if st == "out":      # the owner's word, kept until they say otherwise: it does not age (18 December 2026)
        return _ok("outside", "ok", f"recorded out since {time.strftime('%d %b %H:%M', time.localtime(since))}")
    return _ok("outside", "NOT", f"not recorded out ({st or 'nothing recorded'}): ./kitwatch.py --out")


def check_rain(processes=None, beat=None, now=None):
    import host
    for _pid, line in (processes or host.processes)():
        if any(Path(w.strip('"')).name == "rain.py" for w in line) and "--wake" in line:
            # Running is not working: its last look must be recent and read the radar.
            import records
            import rain
            beat = beat if beat is not None else (records.read(rain.WATCH_BEAT, {}) or {})
            age = (now or time.time()) - beat["t"] if beat.get("t") else None
            if age is None or age > 30 * 60:
                return _ok("rain watch", "NOT", "running but no look in the last 30 min (hung?)")
            if not beat.get("radar_ok"):
                return _ok("rain watch", "NOT", f"running but the radar failed its last {beat.get('failed_looks')} look(s)")
            if beat.get("state") == "unknown":
                return _ok("rain watch", "NOT", f"running and the radar read, but rain due is not known: {beat.get('why')}")
            if beat.get("state") not in ("here", "due", "dry"):     # a watch from before the decision was kept
                return _ok("rain watch", "NOT", "running, but its heartbeat does not say whether rain is due: start it again")
            return _ok("rain watch", "ok", f"running, radar read {age / 60:.0f} min ago, wakes the person")
    return _ok("rain watch", "NOT", "no rain watch running: ./kitwatch.py --out, then the setup's rain watch "
               "(schedule.py's guard starts one within 10 minutes once the kit is recorded out)")


def _record(name, key, folder=None):
    import stream
    return stream._record(name, key, folder)


def check_clock(now):
    t, _ = _record("handset_clock.json", "saved")
    return (_ok("clock", "ok", "set tonight") if t and t >= _since_noon(now)
            else _ok("clock", "NOT", "not set tonight: ./mount.py settime"))


def check_camera(status=None):
    try:
        import keeper
        s = status if status is not None else (keeper.ask(("status",), quiet=True) if keeper.running() else None)
    except Exception:       # noqa: BLE001 - not known
        s = None
    if not s:
        return _ok("camera", "NOT", "no camera keeper: the cooled camera is not being held cold")
    if isinstance(s, dict) and not s.get("ready"):
        return _ok("camera", "NOT", f"kept but not at temperature: sensor {s.get('sensor_c')} °C, "
                   f"aim {s.get('target_c')} °C")
    return _ok("camera", "ok", f"at temperature: sensor {s.get('sensor_c')} °C" if isinstance(s, dict)
               else f"kept: {s}")


def check_focus(now):
    t, f = _record("focus_runs.jsonl", "saved", config.camera_folder())
    if not (t and t >= _since_noon(now)):
        return _ok("focus", "NOT", "no focus check tonight: ./focus.py --check")
    hfr = f.get("checked_hfr") or f.get("hfr") or f.get("best_hfr")
    return _ok("focus", "ok", f"checked tonight{f', star size {hfr:.2f}' if hfr else ''}")


def check_polar(now):
    t, p = _record("polar.json", "measured")
    tried, _ = _record("polar_tried.json", "measured")
    if tried and tried >= _since_noon(now) and tried > (t or 0):
        return _ok("polar", "unknown", "tonight's last measurement was only rough: ./polaralign.py --step 20 again")
    if t and t >= _since_noon(now):
        out = p.get("total_deg", float("nan"))
        import polaralign
        if out * 60 <= polaralign.TARGET_ARCMIN * math.sqrt(2):     # the target is for each axis
            return _ok("polar", "ok", f"{out:.2f}° from the pole, measured tonight")
        return _ok("polar", "unknown", f"{out:.2f}° from the pole, measured tonight: over the "
                   f"{polaralign.TARGET_ARCMIN:g}' an axis that guided frames need; imaging can go on")
    return _ok("polar", "unknown", "not measured tonight: needed only if the tripod moved (the setup's rule)")


def check_calibration(index=None, gain=None, temp=None):
    """Darks at tonight's gain and the keeper's set temperature, from
    calibration/INDEX.md (./calibrate.py index), for the camera in use."""
    gain = gain if gain is not None else config.hardware().get("imaging", {}).get("gain")
    try:
        text = index if index is not None else (config.DATA / "calibration" / "INDEX.md").read_text(encoding="utf-8")
    except OSError:
        return _ok("calibration", "unknown", "no calibration/INDEX.md: ./calibrate.py index")
    rows = re.findall(r"^\|\s*([\d.]+) s\s*\|\s*(\d+)\s*\|\s*\d+\s*\|\s*\d+\s*\|\s*(-?[\d.]+)\s*\|", text, re.M)
    match = [r for r in rows if gain is None or int(r[1]) == int(gain)]
    if temp is not None:
        match = [r for r in match if abs(float(r[2]) - float(temp)) < 0.6]
    flats = len(re.findall(r"^\|\s*\w+\s*\|.*flat", text, re.M | re.I))
    if not match:
        return _ok("calibration", "NOT", f"no darks at gain {gain}{f' and {temp} °C' if temp is not None else ''}: "
                   "take them before or after the night (./calibrate.py dark)")
    return _ok("calibration", "ok", f"{len(match)} darks at gain {gain}{f', {temp} °C' if temp is not None else ''}"
               f"{'; flats listed' if flats else ''}")


def check_schedule(plan=None, runner=None):
    import schedule
    steps = (plan or schedule.load()).get("steps", [])
    left = [s for s in steps if s.get("status") in (None, "queued", "waiting", "running")]
    if not left:
        return _ok("schedule", "NOT", "nothing queued for tonight: plan it (./ty night, ./schedule.py add)")
    try:
        running = runner if runner is not None else schedule.alive(schedule.RUNNER.read_text(encoding="utf-8").strip())
    except OSError:
        running = False
    if not running:
        return _ok("schedule", "NOT", f"{len(left)} step(s) queued but no runner: ./ty bg schedule -- ./schedule.py run")
    return _ok("schedule", "ok", f"runner going, {len(left)} step(s) left, next: {left[0].get('label', '?')}")


def newest_frame(now):
    """When the newest frame a run kept was taken, from the runs' own logs:
    a picture stacked from old frames is a new file and no imaging."""
    import stacking
    best = 0.0
    for log in (config.DATA / "frames").glob("*/*/frames.jsonl"):
        try:
            if now - log.stat().st_mtime > 3600:
                continue
            best = max([best, *(f["taken"] for f in stacking.read_log(log.parent) if f.get("accepted") and f.get("taken"))])
        except (OSError, ValueError, TypeError):
            pass
    return best


def check_imaging(now, newest=None):
    t = newest if newest is not None else newest_frame(now)
    if t and now - t < 15 * 60:
        return _ok("imaging", "ok", f"last kept frame {int((now - t) / 60)} min ago")
    return _ok("imaging", "NOT", "no frame kept in the last 15 minutes")


def check_streams(imaging_ok, processes=None):
    """Reported, never blocking: the stream is the owner's choice each night,
    started by the nightly setup (`./stream.py watch --tonight`)."""
    import host
    for _pid, line in (processes or host.processes)():
        if any(Path(w.strip('"')).name == "stream.py" for w in line) and "watch" in line:
            return _ok("streams", "ok", "the stream's watcher runs (whether viewers see it live: the stream's own page)")
    return _ok("streams", "unknown", "no stream tonight (the nightly setup starts one if the owner wants it)")


def stage(now=None, cooled=None):
    """How far the kit is from observing: "indoors", "setting up" (outside,
    with what is left in `left`), "ready" (to begin) or "observing". Apart
    from ready_to_leave, which needs the schedule running and frames coming
    and so is never true before the first target. Polar alignment, missing
    darks, the rain watch and the schedule do not hold up a start."""
    now = now or time.time()
    outside = check_outside(now)
    if outside["state"] != "ok":
        return {"stage": "indoors", "ready": False, "left": [outside]}
    checks = [check_clock(now), check_focus(now)]
    if config.hardware()["camera"].get("cooled") if cooled is None else cooled:
        checks.insert(1, check_camera())
    left = [c for c in checks if c["state"] != "ok"]
    if left:
        return {"stage": "setting up", "ready": False, "left": left}
    observing = check_imaging(now)["state"] == "ok"
    return {"stage": "observing" if observing else "ready", "ready": True, "left": []}


def report(now=None):
    now = now or time.time()
    out = [check_outside(now), check_rain(), check_clock(now), check_camera(), check_focus(now), check_polar(now),
           check_calibration(), check_schedule()]
    img = check_imaging(now)
    out += [img, check_streams(img["state"] == "ok")]
    # Every check but the streams counts: a NOT anywhere else stops "ready";
    # polar and calibration may be unknown (polar only after the tripod moved;
    # darks can follow). The streams are reported, never block imaging.
    ready = all(c["state"] == "ok" or (c["state"] == "unknown" and c["check"] in ("polar", "calibration"))
                for c in out if c["check"] != "streams")
    return {"ready_to_leave": ready, "checks": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    r = report()
    if args.json:
        import interface
        interface.emit(interface.envelope("readiness", r))
    else:
        for c in r["checks"]:
            print(f"{c['state']:>7}  {c['check']}: {c['detail']}")
        print("Ready to leave unattended." if r["ready_to_leave"] else
              "NOT ready to leave unattended: the NOT lines above first.")
    return 0 if r["ready_to_leave"] else 1


if __name__ == "__main__":
    sys.exit(main())
