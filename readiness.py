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
import re
import subprocess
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
    if st == "out" and since >= _since_noon(now) - 6 * 3600:
        return _ok("outside", "ok", f"recorded out since {time.strftime('%H:%M', time.localtime(since))}")
    if st == "out":
        return _ok("outside", "unknown", "recorded out, but from an earlier day: ./kitwatch.py --out when set up")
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
    if t and t >= _since_noon(now):
        return _ok("polar", "ok", f"{p.get('total_deg', float('nan')):.2f}° from the pole, measured tonight")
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
    frames = config.DATA / "frames"
    best = 0.0
    for p in frames.glob("*/*/*.fits") if frames.exists() else []:
        try:
            best = max(best, p.stat().st_mtime)
        except OSError:
            pass
    return best


def check_imaging(now, newest=None):
    t = newest if newest is not None else newest_frame(now)
    if t and now - t < 15 * 60:
        return _ok("imaging", "ok", f"last frame {int((now - t) / 60)} min ago")
    return _ok("imaging", "NOT", "no frame kept in the last 15 minutes")


def check_streams(imaging_ok, run=subprocess.run):
    """Last, and only once frames come: the streams follow observing."""
    if not imaging_ok:
        return _ok("streams", "unknown", "not checked: the streams come after frames are coming")
    try:
        out = run(["systemctl", "--user", "is-active", "ty-stream", "ryanclinton-live"],
                  capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.SubprocessError):
        out = []
    if out and all(s == "active" for s in out):
        return _ok("streams", "ok", "the stream services run (whether viewers see it live: the stream's own page)")
    return _ok("streams", "NOT", f"stream services: {', '.join(out) or 'not known'}")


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
