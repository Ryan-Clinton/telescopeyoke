#!/usr/bin/env python3
"""Is the observatory ready to be left? Each check read from what is
running and what the steps kept tonight, never from an agent's memory.

    ./ty readiness            the report, one line a check: ok / NOT / unknown
    ./ty readiness --json     the same as the envelope

Why (17 December 2026): setup was run from memory in 18 of 22 observing
nights, and that night no rain watch ran at all; "setup finished" meant the
first target centred. This says what is true now, so a fresh session, a
session after a summary, or the person, sees the same thing. The streams
are checked last and only once frames are coming: they follow observing,
never lead it. It reads only: nothing here moves or starts anything.
"""
import argparse
import re
import sys
import time
from pathlib import Path

import config

ORDER = ("outside", "rain watch", "clock", "camera", "focus", "polar", "home", "calibration", "schedule", "storage",
         "imaging", "streams")

# What must be done since the kit last went out before science imaging may
# start (21 December 2026: the night began with the polar axis and home taken
# on trust after a day of skyline work, and the schedule started regardless).
# Each is waived only on the owner's word, for this deployment (--waive).
SETUP = ("clock", "camera", "focus", "polar", "home")
WAIVERS = "setup-waivers.json"
HOME_GOOD_DEG = 0.3     # a measured home this close needs no truehome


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
    return _ok("outside", "NOT", f"not recorded out ({st or 'nothing recorded'}): ./ty kitwatch --out")


def check_rain(processes=None, beat=None, now=None):
    import host
    for _pid, line in (processes or host.ours)():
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
    return _ok("rain watch", "NOT", "no rain watch running: ./ty kitwatch --out, then the setup's rain watch "
               "(schedule.py's guard starts one within 10 minutes once the kit is recorded out)")


def _record(name, key, folder=None):
    import stream
    return stream._record(name, key, folder)


def check_clock(now):
    t, _ = _record("handset_clock.json", "saved")
    return (_ok("clock", "ok", "set tonight") if t and t >= _since_noon(now)
            else _ok("clock", "NOT", "not set tonight: ./ty mount settime"))


def check_camera(status=None):
    try:
        import keeper
        s = status if status is not None else (keeper.ask(("status",), quiet=True) if keeper.running() else None)
        if status is None and not s:
            import indicam
            held = indicam.night_now()          # the night's hold on Ekos's frames
            s = held and dict(held, ready=held["state"] == "ready")
    except Exception:       # noqa: BLE001 - not known
        s = None
    if not s:
        return _ok("camera", "NOT", "no camera keeper: the cooled camera is not being held cold")
    if isinstance(s, dict) and not s.get("ready"):
        return _ok("camera", "NOT", f"kept but not at temperature: sensor {s.get('sensor_c')} °C, "
                   f"aim {s.get('target_c')} °C")
    return _ok("camera", "ok", f"at temperature: sensor {s.get('sensor_c')} °C" if isinstance(s, dict)
               else f"kept: {s}")


def check_focus(now, kit=None):
    """Focus set or measured good since the kit went out, and no later
    check that found it soft (21 December 2026: a focus from before the
    kit was carried, and one that was never right, both read "ok")."""
    t, f = _record("focus_runs.jsonl", "saved", config.camera_folder())
    if not (t and t >= deployed(now, kit)):
        return _ok("focus", "NOT", "not checked since the kit went out: ./ty focus --check")
    soft, s = _record("focus_soft.json", "saved", config.camera_folder())
    if soft and soft > t:
        seen = f"HFR {s['hfr']}" if s.get("hfr") else (f"doughnuts {s['doughnut_px']} px" if s.get("doughnut_px")
                                                      else "no stars measured")
        return _ok("focus", "NOT", f"the last check found it soft ({seen}): ./ty focus --auto")
    hfr = f.get("checked_hfr") or f.get("hfr") or f.get("best_hfr")
    return _ok("focus", "ok", f"checked tonight{f', star size {hfr:.2f}' if hfr else ''}")


def deployed(now, kit=None):
    """When this deployment began: the later of the night's start and the
    owner's word that the kit is out. Setup done before it does not count:
    the tripod has been carried since."""
    import kitwatch
    rec = kit if kit is not None else kitwatch.status()
    since = float(rec.get("deployed") or rec.get("since") or 0) if rec.get("state") == "out" else 0.0      # not a bagging
    return max(_since_noon(now), since)


DISTURBED = "setup-disturbed.json"


def disturb(steps, why, now=None):
    """What was measured before now no longer holds for `steps` ("polar", "home"): the mount switched off and on, or knocked."""
    import records
    path = config.DATA / "cache" / DISTURBED
    kept = records.read(path, empty=None) or {}
    kept.update({step: {"saved": now or time.time(), "why": why} for step in steps})
    records.write(path, kept)


def since(step, now, kit=None):
    """From when a measurement of `step` counts: the kit going out, or what has disturbed it since. (when, why or None)."""
    import records
    began = deployed(now, kit)
    try:
        last = (records.read(config.DATA / "cache" / DISTURBED, empty=None) or {}).get(step) or {}
    except ValueError:
        last = {}
    return (last["saved"], last["why"]) if last.get("saved", 0) > began else (began, None)


def waivers(now, kit=None):
    """{step: {"words", "at"}} the owner waived for this deployment."""
    import records
    kept = records.read(config.DATA / "cache" / WAIVERS, empty=None) or {}
    if float(kept.get("deployed") or 0) != deployed(now, kit):
        return {}
    return kept.get("waived") or {}


def waive(step, words, now=None, kit=None):
    """Record the owner's own words waiving one setup step for this deployment."""
    import records
    if step not in SETUP:
        raise SystemExit(f"--waive: one of {', '.join(SETUP)}")
    if not words.strip():
        raise SystemExit("--waive needs the owner's own words")
    now = now or time.time()
    path = config.DATA / "cache" / WAIVERS
    kept = records.read(path, empty=None) or {}
    began = deployed(now, kit)
    if float(kept.get("deployed") or 0) != began:
        kept = {"deployed": began, "waived": {}}
    kept["waived"][step] = {"words": words.strip(), "at": now}
    records.write(path, kept)
    return kept["waived"][step]


def _polar_command():
    """Ekos's, where our own KStars is installed (28 December 2026); else ours."""
    import kstarsdev
    if config.DEMO:         # Ekos has the real mount and camera
        return "./ty polaralign --step 20"
    return "./ty ekosmount bolts --hands-off" if (kstarsdev.APP / "files/bin/kstars").exists() else "./ty polaralign --step 20"


def check_polar(now, kit=None):
    began, moved = since("polar", now, kit)
    t, p = _record("polar.json", "measured")
    tried, _ = _record("polar_tried.json", "measured")
    if tried and tried >= began and tried > (t or 0):
        return _ok("polar", "NOT", f"this deployment's last measurement was only rough: {_polar_command()}")
    if t and t >= began:
        import polaralign
        sizes = polaralign.out_by(p.get("azimuth_deg", float("nan")), p.get("altitude_deg", float("nan")),
                                  config.load()["site"]["latitude"])
        (az, az_over), (alt, alt_over) = sizes["azimuth"], sizes["altitude"]
        if not (az_over or alt_over) and az == az and alt == alt:    # each axis on its own (nan is never ok)
            return _ok("polar", "ok", f"azimuth {az:.0f}', altitude {alt:.0f}', measured since the kit went out")
        return _ok("polar", "NOT", f"azimuth {az:.0f}', altitude {alt:.0f}' measured since the kit went out: over "
                   f"{polaralign.TARGET_ARCMIN:g}' on an axis: the bolts (the polar-align skill)")
    return _ok("polar", "NOT", f"not measured since {moved or 'the kit went out'}: {_polar_command()}")


def last_home_fit():
    """(when, fit) of the newest accepted findhome, from its own run folder:
    cache/home_fit.json is set aside by truehome's sethome, so after
    truehome it no longer said a home was measured (21 December 2026)."""
    import json
    for fit in sorted((config.DATA / "cache" / "findhome").glob("*/fit.json"), reverse=True):
        try:
            f = json.loads(fit.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if f.get("fits"):
            return float(f.get("saved") or 0), f
    return None, {}


def check_home(now, kit=None):
    """Home measured against the sky since the kit went out (findhome), after
    the polar measurement, and either close or recorded (truehome)."""
    began, moved = since("home", now, kit)
    t, f = last_home_fit()
    # True home in our own KStars sets home and then measures it again at places on both sides: that check is a measurement too.
    ekos, done = _record("ekosmount/last-home.json", "ended")
    if ekos and done.get("passed") and not done.get("measure_only") and ekos >= max(began, t or 0, _record("polar.json", "measured")[0] or 0):
        return _ok("home", "ok", "set and checked by True home since the kit went out")
    if not (t and t >= began and f.get("fits")):
        return _ok("home", "NOT", f"not measured since {moved or 'the kit went out'}: ./ty mount findhome (after polar alignment)")
    polar, _ = _record("polar.json", "measured")
    if polar and polar > t:
        return _ok("home", "NOT", "measured before tonight's polar alignment: ./ty mount findhome again")
    ra, dec = abs(f.get("ra_home_error_deg") or 0), abs(f.get("dec_home_error_deg") or 0)
    trued, _ = _record("direct_mount.json", "home_saved")
    if max(ra, dec) <= HOME_GOOD_DEG or (trued and trued > t):
        return _ok("home", "ok", f"measured since the kit went out (RA {ra:.2f}°, Dec {dec:.2f}°"
                   + (", then recorded by truehome)" if trued and trued > t else ")"))
    return _ok("home", "NOT", f"out by RA {ra:.2f}°, Dec {dec:.2f}°: ./ty mount truehome")


def check_calibration(index=None, gain=None, temp=None):
    """Darks at tonight's gain and the keeper's set temperature, from
    calibration/INDEX.md (./ty calibrate index), for the camera in use."""
    gain = gain if gain is not None else config.hardware().get("imaging", {}).get("gain")
    try:
        text = index if index is not None else (config.DATA / "calibration" / "INDEX.md").read_text(encoding="utf-8")
    except OSError:
        return _ok("calibration", "unknown", "no calibration/INDEX.md: ./ty calibrate index")
    rows = re.findall(r"^\|\s*([\d.]+) s\s*\|\s*(\d+)\s*\|\s*[\d?]+\s*\|\s*[\d?]+\s*\|\s*(-?[\d.]+|\?)\s*\|", text, re.M)    # ?: not recorded
    match = [r for r in rows if gain is None or int(r[1]) == int(gain)]
    if temp is not None:
        match = [r for r in match if r[2] != "?" and abs(float(r[2]) - float(temp)) < 0.6]
    flats = len(re.findall(r"^\|\s*\w+\s*\|.*flat", text, re.M | re.I))
    if not match:
        return _ok("calibration", "NOT", f"no darks at gain {gain}{f' and {temp} °C' if temp is not None else ''}: "
                   "take them before or after the night (./ty calibrate dark)")
    return _ok("calibration", "ok", f"{len(match)} darks at gain {gain}{f', {temp} °C' if temp is not None else ''}"
               f"{'; flats listed' if flats else ''}")


def check_schedule(plan=None, runner=None):
    import schedule
    steps = (plan or schedule.load()).get("steps", [])
    left = [s for s in steps if s.get("status") in (None, "queued", "waiting", "running")]
    if not left:
        return _ok("schedule", "NOT", "nothing queued for tonight: plan it (./ty night, ./ty schedule add)")
    running = runner if runner is not None else schedule.runner() is not None
    if not running:
        return _ok("schedule", "NOT", f"{len(left)} step(s) queued but no runner: ./ty bg schedule -- ./ty schedule run")
    return _ok("schedule", "ok", f"runner going, {len(left)} step(s) left, next: {left[0].get('label', '?')}")


def check_storage(problems=None):
    """Room for the night. Only what would stop imaging is a NOT; the rest is said, and the hourly mover works on it."""
    import storage
    problems = storage.ready() if problems is None else problems
    if any(urgent for urgent, _ in problems):
        return _ok("storage", "NOT", "; ".join(w for _, w in problems))
    return _ok("storage", "ok", "; ".join(w for _, w in problems) or "room for a long night, and the desktop's copy is made")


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
    started only on their word (`./ty stream watch --tonight`)."""
    import host
    for _pid, line in (processes or host.ours)():
        if any(Path(w.strip('"')).name == "stream.py" for w in line) and "watch" in line:
            return _ok("streams", "ok", "the stream's watcher runs (whether viewers see it live: the stream's own page)")
    return _ok("streams", "unknown", "no stream tonight (it starts only when the owner says so)")


def stage(now=None, cooled=None):
    """How far the kit is from observing: "indoors", "setting up" (outside,
    with what is left in `left`), "ready" (to begin) or "observing". Apart
    from ready_to_leave, which needs the schedule running and frames coming
    and so is never true before the first target. Every SETUP step since the
    kit went out holds up a start unless the owner waived it; missing darks,
    the rain watch and the schedule do not."""
    now = now or time.time()
    outside = check_outside(now)
    if outside["state"] != "ok":
        return {"stage": "indoors", "ready": False, "left": [outside]}
    checks = [check_clock(now), check_focus(now), check_polar(now), check_home(now)]
    camera = config.hardware()["camera"]
    # One with no temperature set here is not cooled by anything here (another make's, through INDI): its cold is its own program's, and
    # waiting for it held every night for ever.
    if camera.get("cooled") and camera.get("tec_target") is not None if cooled is None else cooled:
        checks.insert(1, check_camera())
    waived = waivers(now)
    left = [c for c in checks if c["state"] != "ok" and c["check"] not in waived]
    if left:
        return {"stage": "setting up", "ready": False, "left": left}
    observing = check_imaging(now)["state"] == "ok"
    return {"stage": "observing" if observing else "ready", "ready": True, "left": []}


def check_guider():
    """Which guider guided runs use, from the settings, not a document
    (22 December 2026: the docs said PHD2 for days while runs used the
    project's own). PHD2 needs EQMod's link to send its pulses."""
    link = config.hardware().get("mount", {}).get("link")
    if link != "indi":
        return _ok("guider", "NOT", f"PHD2 guides through EQMod, but [mount] link is {link!r}: set link = \"indi\"")
    return _ok("guider", "ok", "PHD2 through EQMod")


SERVICES = ("myfp2", "eqmod", "keeper")


def check_services(look=None, ended=None, focuser=None, mount_link=None):
    """Each night service running for a session that is still there, and its
    device answering a read, not only a process up (21 December 2026: a
    focuser server left by a closed session held the port while every move
    failed with "Focuser error"). `look`, `ended`, `focuser` and
    `mount_link` are for tests."""
    import jobs
    look = look or (lambda name: (lambda j: jobs.look(j) if j else None)(jobs.find(name)))
    ended = ended or (lambda sid: jobs.session_ended(jobs.handed(sid)))
    problems = []
    for name in SERVICES:
        j = look(name)
        if j and j.get("phase") == "running" and j.get("session") and ended(j["session"]):
            problems.append(f"{name} belongs to a session that has ended: ./ty jobs --adopt {j['session'][:8]}")
    if focuser is None:
        try:
            import ekos
            focuser = (ekos.indi_count(), ekos.indi_state())
        except Exception:       # noqa: BLE001 - no server: not answering
            focuser = (None, "")
    count, state = focuser
    if count is None:
        problems.append("the focuser does not answer on INDI: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    elif state == "Alert":
        problems.append(f"the focuser answers ({count}) but its last move failed (Alert): restart its server")
    if config.hardware().get("mount", {}).get("link") == "indi":
        if mount_link is None:
            import subprocess
            try:
                mount_link = subprocess.run(["indi_getprop", "-p", "7624", "-1", "EQMod Mount.CONNECTION.CONNECT"],
                                            capture_output=True, text=True, timeout=10).stdout.strip() == "On"
            except (OSError, subprocess.SubprocessError):
                mount_link = False
        if not mount_link:
            problems.append("EQMod is not connected to the mount: ./ty bg eqmod --kind service -- ./ty indimount serve")
    if problems:
        return _ok("services", "NOT", "; ".join(problems))
    return _ok("services", "ok", f"focuser answers at {count}" + (", EQMod connected" if mount_link else ""))


def report(now=None):
    now = now or time.time()
    out = [check_outside(now), check_rain(), check_clock(now), check_camera(), check_focus(now), check_polar(now),
           check_home(now), check_calibration(), check_schedule(), check_storage(), check_guider(), check_services()]
    for c in out:
        w = waivers(now).get(c["check"])
        if w and c["state"] != "ok":
            c.update(state="ok", detail=f"waived by the owner: \"{w['words']}\" ({c['detail']})")
    img = check_imaging(now)
    out += [img, check_streams(img["state"] == "ok")]
    # Every check but the streams counts: a NOT anywhere else stops "ready";
    # calibration may be unknown (darks can follow). The streams are reported,
    # never block imaging.
    ready = all(c["state"] == "ok" or (c["state"] == "unknown" and c["check"] == "calibration")
                for c in out if c["check"] != "streams")
    return {"ready_to_leave": ready, "checks": out}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--waive", nargs=2, metavar=("STEP", "WORDS"),
                    help="the owner's own words waiving one setup step for this deployment only")
    args = ap.parse_args(argv)
    if args.waive:
        w = waive(*args.waive)
        print(f"{args.waive[0]}: waived for this deployment: \"{w['words']}\"")
        return 0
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
