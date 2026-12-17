#!/usr/bin/env python3
"""Ekos's own autofocus on the owner's rig: the 183M and the myFocuserPro2
focuser through INDI (./ty bg myfp2 --kind service -- ./myfp2.py serve --camera),
driven over KStars's D-Bus. TelescopeYoke only starts it, sets it up from our
own focus history, follows it, and puts the focuser back where it began when
a run fails (Ekos restarts a failed run by itself and has been seen to stop
elsewhere: docs/development/focuser-myfp2.md).

    ./ekos.py focus             one autofocus run on whatever is in the field
    ./ekos.py frame             one frame through Ekos (tests the link; HFR -1 is no stars)
    ./ekos.py watch             frames until stars show, then the run (waiting for a gap)
    ./ekos.py stop              close KStars (the camera stays INDI's until serve stops)

Each run is kept in cache/ekos/last-focus.json.
"""
import argparse
import json
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import config

PROFILE = "TY focus"
USERDB = Path.home() / ".local/share/kstars/userdb.sqlite"
BUS = ["gdbus", "call", "--session", "-d", "org.kde.kstars"]
FOCUS = "/KStars/Ekos/Focus"
INDI_PORT = 7625
FOCUSER = "MyFocuserPro2"

# From our own focus runs, in the controller's counts (3.125 to our half-step):
# 1 s at gain 1500; sweep positions 64 half-steps apart (200), four each side;
# 32 half-steps of slack taken up (100), Ekos's one layer of backlash.
SETTINGS = {"focusAlgorithm": "Linear 1 Pass", "focusBinning": "1x1", "focusExposure": 1, "focusGain": 1500,
            "focusTicks": 200, "focusOutSteps": 4, "focusBacklash": "100",
            "focusMaxTravel": 3000, "focusMaxSingleStep": 1000, "focusUseFullField": True,
            "focusAutoStarEnabled": False, "focusFramesCount": 1, "focusTolerance": 1,
            # Ekos's own check on the curve: on 17 Dec a run "focused" on noise, its
            # HFR flat 1.36-1.47 over 3,500 counts; a curve fitting this badly fails.
            "focusR2Limit": 0.8}

# Ekos::FocusState in KStars 3.6.2.
COMPLETE, FAILED, ABORTED, WAITING = 1, 2, 3, 4


def here():
    return config.DATA / "cache" / "ekos"


def call(path, method, *args):
    done = subprocess.run(BUS + ["-o", path, "-m", method, *map(str, args)],
                          capture_output=True, text=True, timeout=20)
    if done.returncode:
        raise RuntimeError(done.stderr.strip())
    return done.stdout.strip()


def focus_call(method, *args):
    return call(FOCUS, "org.kde.kstars.Ekos.Focus." + method, *args)


def prop(name):
    return call(FOCUS, "org.freedesktop.DBus.Properties.Get", "org.kde.kstars.Ekos.Focus", name)


def indi_count():
    out = subprocess.run(["indi_getprop", "-p", str(INDI_PORT), "-1",
                          f"{FOCUSER}.ABS_FOCUS_POSITION.FOCUS_ABSOLUTE_POSITION"],
                         capture_output=True, text=True, timeout=10).stdout.strip()
    return int(float(out)) if out else None


def indi_go(place, timeout=120):
    """Back to `place`, done only on a fresh count equal to it."""
    subprocess.run(["indi_setprop", "-p", str(INDI_PORT),
                    f"{FOCUSER}.ABS_FOCUS_POSITION.FOCUS_ABSOLUTE_POSITION={place}"], timeout=10)
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        time.sleep(2)
        if indi_count() == place:
            return True
    return False


def write_settings():
    """Our settings into the profile's optical train (KStars closed: it keeps its own copy)."""
    db = sqlite3.connect(USERDB)
    try:
        (profile,) = db.execute("select id from profile where name=?", (PROFILE,)).fetchone()
        row = db.execute("select id, settings from opticaltrainsettings where opticaltrain="
                         "(select id from opticaltrains where profile=?)", (profile,)).fetchone()
        if row is None:
            sys.exit(f"Ekos has no optical train for '{PROFILE}' yet: open Ekos on that profile once")
        settings = json.loads(row[1])
        settings.setdefault("1", {}).update(SETTINGS)
        db.execute("update opticaltrainsettings set settings=? where id=?", (json.dumps(settings).encode(), row[0]))
        db.commit()
    finally:
        db.close()


def running():
    return subprocess.run(["pgrep", "-x", "kstars"], capture_output=True).returncode == 0


def stop():
    pid_file = here() / "kstars.pid"
    if pid_file.exists():
        subprocess.run(["kill", pid_file.read_text().strip()])
        pid_file.unlink()
        for _ in range(30):
            if not running():
                return
            time.sleep(1)
    if running():
        sys.exit("KStars is open and was not started by this command: close it first")


def start():
    """KStars with our settings, Ekos on our profile, the camera and focuser online."""
    if indi_count() is None:
        sys.exit("No focuser on INDI port 7625: ./ty bg myfp2 --kind service -- ./myfp2.py serve --camera")
    kept = here() / "settings.json"
    if (here() / "kstars.pid").exists() and running() and kept.exists() and json.loads(kept.read_text()) == SETTINGS:
        try:
            if "true" in focus_call("canAutoFocus"):
                return              # ours, up, with these settings: no restart
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
    stop()
    write_settings()
    here().mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(SETTINGS))
    here().mkdir(parents=True, exist_ok=True)
    log = open(here() / "kstars.log", "w")
    # No windows on the desktop: Qt draws offscreen, D-Bus works the same.
    env = dict(__import__("os").environ, QT_QPA_PLATFORM="offscreen")
    kstars = subprocess.Popen(["kstars"], stdout=log, stderr=log, start_new_session=True, env=env)
    (here() / "kstars.pid").write_text(str(kstars.pid))
    for _ in range(60):
        time.sleep(2)
        try:
            call("/KStars", "org.kde.KMainWindow.activateAction", "show_ekos")
            call("/KStars/Ekos", "org.kde.kstars.Ekos.setProfile", PROFILE)
            call("/KStars/Ekos", "org.kde.kstars.Ekos.start")
            break
        except (RuntimeError, subprocess.TimeoutExpired):
            continue
    else:
        sys.exit("KStars did not come up on D-Bus in 2 minutes")
    for _ in range(45):
        time.sleep(2)
        try:
            if "Altair" in prop("camera") and FOCUSER in prop("focuser") and "true" in focus_call("canAutoFocus"):
                return
        except (RuntimeError, subprocess.TimeoutExpired):
            pass
    sys.exit("Ekos did not bring the camera and focuser online in 90 s")


def follow(begin, timeout, say=print, final=(COMPLETE, FAILED, ABORTED, WAITING)):
    """Start Ekos (begin), follow its signals until a final state; (state, [(hfr, count)], log)."""
    monitor = subprocess.Popen(["gdbus", "monitor", "--session", "-d", "org.kde.kstars", "-o", FOCUS],
                               stdout=subprocess.PIPE, text=True)
    points, lines, state = [], [], None
    end = time.monotonic() + timeout
    try:
        time.sleep(1)
        begin()
        for line in monitor.stdout:
            if "newHFR" in line:
                hfr, count = line.split("(")[-1].rstrip(")\n").split(",")
                points.append((float(hfr), int(count)))
                say(f"HFR {float(hfr):.2f} at {int(count)}")
            elif "newLog" in line:
                text = line.split("('", 1)[-1].rsplit("',)", 1)[0]
                lines.append(text)
                say(text)
            elif "newStatus" in line:
                state = int(line.split("((")[-1].split(",")[0])
                if state in final:
                    return state, points, lines
            if time.monotonic() > end:
                return None, points, lines
    finally:
        monitor.terminate()
    return state, points, lines


def focus(timeout=900, say=print):
    import records
    start()
    began = indi_count()
    say(f"Ekos autofocus from {began}")
    result = {"start": began, "began_at": time.time(), "settings": SETTINGS}

    def interrupted(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    try:
        state, points, lines = follow(lambda: focus_call("start"), timeout, say)
    except KeyboardInterrupt:
        state, points, lines = ABORTED, [], ["stopped by hand"]
    result.update(state=state, points=points, log=lines[-20:], hfr=points[-1][0] if points else None)
    if state != COMPLETE:
        focus_call("abort")
        time.sleep(3)
        back = indi_go(began)
        result["returned"] = back
        say(f"Ekos did not finish (state {state}); the focuser {'back at' if back else 'NOT back at'} {began}")
    result["end"] = indi_count()
    records.write(here() / "last-focus.json", result)
    if state == COMPLETE:
        say(f"Ekos focused: at {result['end']}, HFR {result['hfr']}")
    return result


def doughnuts():
    """skywatch's count of blurred stars in the frame the driver last saved, or None."""
    from astropy.io import fits

    import skywatch
    saved = sorted(here().glob("look_*.fits"), key=lambda f: f.stat().st_mtime)
    if not saved or time.time() - saved[-1].stat().st_mtime > 60:
        return None
    return skywatch.blurred_stars(fits.getdata(saved[-1]).astype(float))


def save_frames():
    """The driver keeps a copy of each frame Ekos takes, for doughnuts()."""
    camera = "Altair AA183MPROTEC"
    subprocess.run(["indi_setprop", "-p", str(INDI_PORT),
                    f"{camera}.UPLOAD_SETTINGS.UPLOAD_DIR={here()}", f"{camera}.UPLOAD_SETTINGS.UPLOAD_PREFIX=look_XXX"])
    subprocess.run(["indi_setprop", "-p", str(INDI_PORT), f"{camera}.UPLOAD_MODE.UPLOAD_BOTH=On"])


def ring(say=print):
    """One frame through Ekos; the brightest star's diameter (focus.measure:
    a doughnut's too, which Ekos 3.6.2 cannot measure), or None."""
    from astropy.io import fits

    import focus as ours
    follow(lambda: focus_call("capture"), 120, lambda line: None, final=(0, FAILED, ABORTED))
    saved = sorted(here().glob("look_*.fits"), key=lambda f: f.stat().st_mtime)
    if not saved:
        return None
    found = ours.measure(fits.getdata(saved[-1]).astype(float))
    return found[2] if found else None


def rough(step=2000, most=6, say=print):
    """Near focus before Ekos's run, as one does by eye: frames a `step` apart,
    the way the doughnuts shrink, to the smallest; left there."""
    start()
    save_frames()
    here_ = indi_count()
    size = ring()
    say(f"rough: {here_} doughnut {size}")
    best = (size or 1e9, here_)
    for way in (-1, 1):
        at, last = here_, size or 1e9
        for _ in range(most):
            at += way * step
            if not indi_go(at):
                break
            now = ring()
            say(f"rough: {at} doughnut {now}")
            if now is None or now > last:
                break
            last = now
            best = min(best, (now, at))
        if best[1] != here_:
            break
    indi_go(best[1])
    say(f"rough: left at {best[1]} (doughnut {best[0]:.0f} px)")
    return best[1]


def watch(say=print, every=5):
    """Frames until one shows stars, then the run: for a gap that has not come yet."""
    while True:
        start()
        save_frames()
        _, points, _ = follow(lambda: focus_call("capture"), 120, lambda line: None, final=(0, FAILED, ABORTED))
        hfr = points[-1][0] if points else -1
        blurred = doughnuts()
        say(f"{time.strftime('%H:%M:%S')} frame: HFR {hfr}, doughnuts {blurred}")
        # Noise reads HFR 1.2-1.5 on this camera (17 Dec); far out of focus Ekos
        # finds nothing, so skywatch's count of blurred stars says sky or cloud.
        if hfr > 3 or (blurred or 0) >= 3:
            say("stars: starting the run")
            return focus(say=say)
        time.sleep(every)


def frame(say=print):
    start()
    state, points, _ = follow(lambda: focus_call("capture"), 120, say, final=(0, FAILED, ABORTED))
    say(f"frame: HFR {points[-1][0] if points else 'none'} at {indi_count()}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("focus", "frame", "watch", "rough", "stop"))
    ap.add_argument("--step", type=int, help="counts between sweep positions (default 200; a far start: 1000)")
    ap.add_argument("--out", type=int, help="sweep positions out before coming in (default 4)")
    ap.add_argument("--travel", type=int, help="the most Ekos may go from the start (default 3000)")
    ap.add_argument("--exposure", type=float, help="seconds a frame (default 1; far out of focus: 5)")
    ap.add_argument("--detection", choices=("SEP", "Threshold", "Gradient", "Centroid"),
                    help="Ekos's star detection (default SEP; big doughnuts: Threshold)")
    args = ap.parse_args()
    for key, value in (("focusTicks", args.step), ("focusOutSteps", args.out), ("focusMaxTravel", args.travel),
                       ("focusExposure", args.exposure), ("focusDetection", args.detection)):
        if value:
            SETTINGS[key] = value
    if args.step:
        SETTINGS["focusMaxSingleStep"] = SETTINGS["focusMaxTravel"]
    if args.command == "focus":
        sys.exit(0 if focus()["state"] == COMPLETE else 1)
    elif args.command == "rough":
        rough()
        sys.exit(0 if focus()["state"] == COMPLETE else 1)
    elif args.command == "watch":
        sys.exit(0 if watch()["state"] == COMPLETE else 1)
    elif args.command == "frame":
        frame()
    else:
        stop()


if __name__ == "__main__":
    main()
