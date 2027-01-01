#!/usr/bin/env python3
"""The one way into KStars/Ekos, and Ekos's autofocus on the owner's rig.

Every other script asks Ekos through here (docs/architecture.md, "The way into Ekos"):
`ask`, `get`, `log` and `heard` are its D-Bus, `open_ekos`, `connect` and `close_ekos` its
start and end, `start` and `stop` the real session, which one command has at a time, and
`with_camera` the camera handed over and back.

The autofocus: the 183M and the myFocuserPro2 focuser through INDI (./ty bg myfp2 --kind
service -- ./ty myfp2 serve). TelescopeYoke only starts it, sets it up from our
own focus history, follows it, and puts the focuser back where it began when
a run fails (Ekos restarts a failed run by itself and has been seen to stop
elsewhere: docs/development/focuser-myfp2.md).

    ./ty ekos focus             the camera handed over and one autofocus run on whatever is in the field
    ./ty ekos stop              close KStars (the camera stays INDI's until serve stops)

Each run is kept in cache/ekos/last-focus.json.
"""
import argparse
import ast
import json
import os
import re
import selectors
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import contextmanager, suppress
from pathlib import Path

import activity  # noqa: E402
import cameralock  # noqa: E402
import config  # noqa: E402

ROOT = config.ROOT


PROFILE = "TY focus"
# KDE's own build (Flatpak, 3.8), as KDE recommends for Linux: Ekos with INDI,
# and its D-Bus open to outside callers (the 3.7 snap had neither). The distro's
# 3.6.2 is the fallback, chosen by `[focuser] ekos = "system"` in config.toml.
# 3.8's calls name the optical train.
FLATPAK = (config.hardware().get("focuser", {}).get("ekos", "flatpak") == "flatpak"     # a sealed run's home hides it, not its folder
           and (Path(os.environ.get("FLATPAK_USER_DIR") or Path.home() / ".local/share/flatpak") / "app/org.kde.kstars").exists())
USERDB = Path.home() / (".var/app/org.kde.kstars/data" if FLATPAK else ".local/share") / "kstars/userdb.sqlite"
TRAIN = ("Primary",) if FLATPAK else ()
KSTARSRC = Path.home() / (".var/app/org.kde.kstars/config" if FLATPAK else ".config") / "kstarsrc"
# As it connects, Ekos has each driver load its saved settings unless told not to: on
# 20 December 2026 that stopped the cooler of a sensor at -5 °C (+12 °C within a minute)
# and put gain 100, offset 0 in place of a run's own.
KEEP_DRIVERS = {"neverLoadConfig": "true", "loadConfigOnConnection": "false", "loadDefaultConfig": "false"}
# Let into our folder for this run: the Flatpak otherwise sees only Documents, Pictures and
# Videos, and Ekos writes its frames where ekoscapture.py says.
# No documents portal: nothing is opened through a file window, and with that service gone Flatpak starts nothing (29 December 2026).
KSTARS = (["flatpak", "run", "--no-documents-portal", "--env=QT_QPA_PLATFORM=offscreen", f"--filesystem={config.DATA}", "org.kde.kstars"]
          if FLATPAK else ["kstars"])
APP = "org.kde.kstars"
INDI_PORT = config.hardware().get("focuser", {}).get("indi_port", 7625)
FOCUSER = config.hardware().get("focuser", {}).get("indi_device", "MyFocuserPro2")

# The run that focused on M45 on 18 December 2026 (14371, HFR 2.14): 2 s at
# gain 1500, sweep positions 100 counts apart, four out; 100 counts of slack
# taken up, Ekos's one layer of backlash.
SETTINGS = {"focusAlgorithm": "Linear 1 Pass", "focusBinning": "1x1", "focusExposure": 2, "focusGain": 1500,
            "focusTicks": 100, "focusOutSteps": 4, "focusBacklash": "100",
            # From the furthest start seen (19,947 on 17 Dec) to focus (14,371) is 5,576;
            # 12,241-20,022 has been driven without a stop.
            "focusMaxTravel": 6000, "focusMaxSingleStep": 1000, "focusUseFullField": True,
            "focusAutoStarEnabled": False, "focusFramesCount": 1, "focusTolerance": 1,
            # Ekos's own check on the curve: on 17 Dec a run "focused" on noise, its
            # HFR flat 1.36-1.47 over 3,500 counts; a curve fitting this badly fails.
            "focusR2Limit": 0.8}

# Near focus already (the owner, 26 December 2026: "less than maybe 3 do a tight sweep"). From four logged
# sweeps HFR 3 is about 140 counts off focus, so 60 a step reaches about 100 past it on either side. In a model
# of them 50 to 125 a step find focus equally well and under 50 begins to miss it; what the tight sweep leaves
# out is the far pictures (HFR 6 to 10), which pulled that evening's curve by about 40 counts.
TIGHT_BELOW_HFR, TIGHT_STEP, WIDE_STEP = 3.0, 60, SETTINGS["focusTicks"]


def step_for(hfr):
    """Counts between sweep positions for stars now `hfr` across; wide when that is not known."""
    return TIGHT_STEP if hfr and hfr < TIGHT_BELOW_HFR else WIDE_STEP


# 3.8 only (the handbook, "Donut Buster", "Scan for Start Position"): both need
# Linear 1 Pass, Fixed Steps, a hyperbola or parabola, and HFR. The scan runs when
# a run fails (Always On off), from five points; Donut Buster for the 150P's
# central obstruction, and the star detection profile made for doughnuts.
SETTINGS_38 = {"focusWalk": "Fixed Steps", "focusCurveFit": "Hyperbola", "focusStarMeasure": "HFR",
               "focusDonut": True, "focusScanStartPos": True, "focusScanAlwaysOn": False,
               "focusScanDatapoints": 5}
if FLATPAK:
    SETTINGS.update(SETTINGS_38)

# Ekos::FocusState, the same in KStars 3.6.2 and 3.8 (3.8.6 on the simulators: 1 at the end).
COMPLETE, FAILED, ABORTED, WAITING = 1, 2, 3, 4
QUIET_S = 12          # after our abort of a run that had ended: how long a new one is given to show itself


def here():
    """This KStars's own record and lock. A sealed run's KStars is another one, so its are in its own home: a pretend night
    neither waits for the real Ekos nor holds it up."""
    return Path.home() / "ekos" if os.environ.get("TY_POLAR_SEALED") == "1" else config.DATA / "cache" / "ekos"


# --- Ekos over D-Bus --------------------------------------------------------

class EkosError(RuntimeError):
    """Ekos did not answer, or answered with an error."""


class Absent(EkosError):
    """No KStars is open."""


class Unsupported(EkosError):
    """The KStars that is open has no such call."""


ANSWER_S = 60       # a busy KStars has said nothing for over 25 s, gdbus's own limit (29 December 2026)


def _gdbus(*args, timeout=ANSWER_S):
    try:
        done = subprocess.run(["gdbus", "call", "--session", "-t", str(timeout), *args], capture_output=True, text=True,
                              timeout=timeout + 5)
    except subprocess.TimeoutExpired:
        raise EkosError(f"no answer in {timeout} s to {args[-1]}") from None
    if done.returncode:
        raise EkosError(done.stderr.strip())
    return done.stdout.strip()


def owner():
    """The open KStars's own address on the bus. Everything is sent there and never to the name: D-Bus starts the
    installed KStars for a call to the name when none is open (28 December 2026, twice)."""
    try:
        return value(_gdbus("-d", "org.freedesktop.DBus", "-o", "/org/freedesktop/DBus",
                            "-m", "org.freedesktop.DBus.GetNameOwner", APP))
    except EkosError as why:
        if "NameHasNoOwner" in str(why):
            raise Absent("KStars is not open") from None
        raise


def call(path, method, *args, timeout=ANSWER_S):
    """What gdbus prints of one call's answer."""
    try:
        return _gdbus("-d", owner(), "-o", path, "-m", method, *map(str, args), timeout=timeout)
    except EkosError as why:
        if re.search(r"Unknown(Method|Property|Interface)|No such (method|property|interface)", str(why)):
            raise Unsupported(f"this KStars has no {method} {' '.join(map(str, args))}".strip()) from None
        raise


def value(said):
    """What gdbus prints, as Python's own: (<(1,)>,) is 1, (true,) is True, (<@as []>,) is []."""
    words = {"true": "True", "false": "False"}
    got = ast.literal_eval(re.sub(
        r"""('(?:[^'\\]|\\.)*'|"(?:[^"\\]|\\.)*")|@\S+ |\b(?:u?int(?:16|32|64)|byte|double|objectpath) |[<>]|\b(?:true|false)\b""",
        lambda m: m[1] or words.get(m[0], ""), said))
    while isinstance(got, tuple) and len(got) == 1:
        got = got[0]
    return None if got == () else got


def _place(module):
    """(path, interface) of one of Ekos's modules (Focus, Align, Mount, Capture, Guide, Scheduler), or of Ekos itself."""
    return ("/KStars/Ekos", f"{APP}.Ekos") if module == "Ekos" else (f"/KStars/Ekos/{module}", f"{APP}.Ekos.{module}")


def ask(module, method, *args, timeout=ANSWER_S):
    """One of a module's methods called; its answer. No answer is an EkosError, never taken for a yes."""
    path, face = _place(module)
    return value(call(path, f"{face}.{method}", *args, timeout=timeout))


def get(module, name):
    """One of a module's properties."""
    path, face = _place(module)
    return value(call(path, "org.freedesktop.DBus.Properties.Get", face, name))


def log(module):
    """What a module has said, oldest line first (Ekos keeps the newest at the top)."""
    return [line for line in reversed(get(module, "logText")) if line]


def heard(module, out=subprocess.PIPE):
    """gdbus following a module's signals, into `out`. It says "does not have an owner" when KStars goes."""
    return subprocess.Popen(["gdbus", "monitor", "--session", "-d", owner(), "-o", _place(module)[0]],
                            stdout=out, stderr=subprocess.DEVNULL)


def open_ekos(process, timeout=120):
    """Until the KStars just started as `process` has Ekos open and answering."""
    end = time.monotonic() + timeout
    while True:
        try:
            # It answers false from the first second, before it has the action.
            if value(call("/KStars", "org.kde.KMainWindow.activateAction", "show_ekos")) is True:
                get("Ekos", "ekosStatus")
                return
        except EkosError:
            pass
        if process.poll() is not None:
            raise EkosError(f"KStars stopped by itself (exit code {process.returncode}): see its kstars.log")
        if time.monotonic() > end:
            raise TimeoutError(f"KStars did not come up on D-Bus in {timeout:g} s")
        time.sleep(0.5)


def connect(profile):
    """Ekos started on one of KStars's equipment profiles."""
    if ask("Ekos", "setProfile", profile) is not True:
        raise EkosError(f"KStars has no equipment profile '{profile}'")
    ask("Ekos", "start")


def close_ekos():
    """Ekos stopped, then KStars asked to quit; the caller sees that it has gone. In that order: asked to quit with
    Ekos connected, KStars stayed up for an hour (20 December 2026); with Ekos stopped it is gone in a second."""
    try:
        ask("Ekos", "stop", timeout=20)
        for _ in range(20):
            if get("Ekos", "indiStatus") == 0:
                break
            time.sleep(0.5)
    except EkosError:
        pass
    try:
        call("/KStars", "org.kde.KMainWindow.activateAction", "quit", timeout=20)
    except EkosError:
        pass


def focus_call(method, *args):
    return ask("Focus", method, *TRAIN, *args)


def prop(name):
    return focus_call(name) if FLATPAK else get("Focus", name)


# --- the focuser, through INDI ----------------------------------------------


def indi_count():
    out = subprocess.run(["indi_getprop", "-p", str(INDI_PORT), "-1",
                          f"{FOCUSER}.ABS_FOCUS_POSITION.FOCUS_ABSOLUTE_POSITION"],
                         capture_output=True, text=True, timeout=10).stdout.strip()
    return int(float(out)) if out else None


def indi_state():
    """The focuser's move state as the driver gives it: Ok, Busy or Alert."""
    return subprocess.run(["indi_getprop", "-p", str(INDI_PORT), "-1", f"{FOCUSER}.ABS_FOCUS_POSITION._STATE"],
                          capture_output=True, text=True, timeout=10).stdout.strip()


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


def keep_drivers(path=None):
    """KStars told never to load a driver's saved settings (KStars closed: it writes this file itself)."""
    path = path or KSTARSRC
    lines = path.read_text().splitlines() if path.exists() else []
    if "[Ekos]" not in lines:
        lines += ["", "[Ekos]"]
    at = lines.index("[Ekos]") + 1
    end = next((n for n in range(at, len(lines)) if lines[n].startswith("[")), len(lines))
    ours = [line for line in lines[at:end] if line.split("=")[0] not in KEEP_DRIVERS]
    lines[at:end] = [f"{k}={v}" for k, v in KEEP_DRIVERS.items()] + ours
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n")


def write_settings():
    """Our settings into the profile's optical train (KStars closed: it keeps its own copy)."""
    keep_drivers()
    import skylineexport
    skylineexport.follow()              # the skyline of the spot in use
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
    """A KStars open that could reach the camera or the servers. A pretend one
    in ekospolar.py's sealed network cannot, so it holds nothing up (26
    December 2026: a practice window left open stopped a focus in a clear gap)."""
    ours = os.readlink("/proc/self/ns/net")
    for pid in subprocess.run(["pgrep", "-x", "kstars"], capture_output=True, text=True).stdout.split():
        try:
            if os.readlink(f"/proc/{pid}/ns/net") == ours:
                return True
        except FileNotFoundError:
            continue        # gone since
        except OSError:
            return True     # cannot tell: taken as one that could
    return False


SESSION = None      # this command's hold on the real Ekos, from start() to stop()


def only_one():
    """The real Ekos for this command alone, until release(); a Refusal naming the command that has it."""
    return cameralock.CameraLock(here() / "ekos.lock", what="Ekos")


@contextmanager
def alone():
    """Ekos this command's alone for the block, on top of any hold it has already: for whatever asks Capture or the
    Scheduler to take pictures. That Ekos was idle when asked says nothing of who else has just seen the same."""
    held = only_one()
    try:
        yield
    finally:
        held.release()


def started(pid):
    """When this process began, or None once it is gone: a number used again is another process."""
    try:
        state = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
    except (OSError, IndexError):
        return None
    return None if state[0] == "Z" else state[19]


def boot():
    """This start of the computer: process numbers and their times begin again at the next."""
    return Path("/proc/sys/kernel/random/boot_id").read_text().strip()


def of_session(leader):
    """[(pid, when it began)] of the session `leader` began. Flatpak's go-between to the bus is no child of the KStars it
    speaks for, but it is of the same session."""
    found = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        with suppress(OSError, IndexError):
            if int(stat.read_text().rsplit(")", 1)[1].split()[3]) == leader and (began := started(int(stat.parent.name))):
                found.append((int(stat.parent.name), began))
    return found


def keep_ours(leader):
    """Which processes start() has made, by number and start: a number alone may be anybody's by the time it is read."""
    (here() / "kstars.pid").write_text(json.dumps({"boot": boot(), "session": leader, "ours": of_session(leader)}))


def ours():
    """[(pid, when it began)] of the KStars start() opened and all that goes with it, those still running. Empty for a file
    left behind, or an older one with a number alone: none of what is open is then known to be ours."""
    try:
        kept = json.loads((here() / "kstars.pid").read_text())
        # A session's number is nobody else's while one of it is left, so one known by its start vouches for the rest.
        if kept["boot"] == boot() and any(started(pid) == began for pid, began in kept["ours"]):
            return of_session(kept["session"])
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return []


def answers(known):
    """Whether the KStars on the bus is one of these processes, so that asking it to quit asks no other."""
    try:
        pid = value(_gdbus("-d", "org.freedesktop.DBus", "-o", "/org/freedesktop/DBus",
                           "-m", "org.freedesktop.DBus.GetConnectionUnixProcessID", owner(), timeout=20))
    except EkosError:
        return False
    return (pid, started(pid)) in known


def stop(anyone=False):
    """KStars closed, if start() opened it. Another command's is left alone, unless `anyone`: a person's own stop."""
    global SESSION
    mine = None if anyone else only_one()
    try:
        _stop()
    finally:
        for held in (mine, SESSION):
            if held:
                held.release()
        SESSION = None


def _stop():
    known = ours()
    if known and answers(known):
        close_ekos()        # the Flatpak's KStars outlives a signal to `flatpak run`: it is asked to quit
    # Asked first, then ended: a window nobody can see offscreen (Ekos's "Does it have a shutter?") holds KStars
    # open for good. Only what start() made, each known by when it began, never another KStars.
    for how in (None, signal.SIGTERM, signal.SIGKILL):
        known = [(pid, began) for pid, began in known if started(pid) == began]
        for pid, _ in known if how else ():
            with suppress(ProcessLookupError):
                os.kill(pid, how)
        end = time.monotonic() + 10
        while time.monotonic() < end and any(started(pid) == began for pid, began in known):
            time.sleep(0.5)
    (here() / "kstars.pid").unlink(missing_ok=True)
    if running():
        sys.exit("KStars is open and was not started by this command: close it first")


def start():
    """KStars with our settings, Ekos on our profile, the camera and focuser online."""
    if indi_count() is None:
        sys.exit("No focuser on INDI port 7625: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    global SESSION
    SESSION = SESSION or only_one()     # before one that is up is taken for ours
    kept = here() / "settings.json"
    if ours() and kept.exists() and json.loads(kept.read_text()) == SETTINGS:
        try:
            if focus_call("canAutoFocus") is True:
                return              # ours, up, with these settings: no restart
        except EkosError:
            pass
    _stop()
    write_settings()
    here().mkdir(parents=True, exist_ok=True)
    kept.write_text(json.dumps(SETTINGS))
    out = open(here() / "kstars.log", "w")
    # No windows on the desktop: Qt draws offscreen, D-Bus works the same.
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    kstars = subprocess.Popen(KSTARS, stdout=out, stderr=out, start_new_session=True, env=env,
                              cwd=here())       # its crash reporter keeps a folder where it starts
    keep_ours(kstars.pid)
    try:
        open_ekos(kstars)
        keep_ours(kstars.pid)           # with all that its wrapper has started by now
        connect(PROFILE)
    except (EkosError, TimeoutError) as why:
        sys.exit(str(why))
    for _ in range(45):
        time.sleep(2)
        try:
            if "Altair" in prop("camera") and FOCUSER in prop("focuser") and focus_call("canAutoFocus") is True:
                return
        except EkosError:
            pass
    sys.exit("Ekos did not bring the camera and focuser online in 90 s")


def lines_until(pipe, end):
    """The pipe's lines as they come, then None once the time is up or the pipe
    ends. The pipe is read straight from its descriptor, so a line is never left
    in a buffer while the wait goes on, and a silent pipe cannot hold it past end."""
    fd, held = pipe.fileno(), b""
    waiting = selectors.DefaultSelector()
    waiting.register(fd, selectors.EVENT_READ)
    while True:
        while b"\n" in held:
            line, held = held.split(b"\n", 1)
            yield line.decode(errors="replace") + "\n"
        left = end - time.monotonic()
        if left <= 0:
            yield None
            return
        if waiting.select(timeout=min(5.0, left)):
            more = os.read(fd, 65536)
            if not more:
                yield None
                return
            held += more


def follow(begin, timeout, say=print, final=(COMPLETE, FAILED, ABORTED, WAITING)):
    """Start Ekos (begin), follow its signals until a final state; (state, [(hfr, count)], log)."""
    monitor = heard("Focus")
    points, lines, state = [], [], None
    end = time.monotonic() + timeout
    try:
        time.sleep(1)
        begin()
        for line in lines_until(monitor.stdout, end):
            if line is None:        # out of time, or the monitor itself ended
                return None, points, lines
            if "does not have an owner" in line:
                lines.append("KStars closed")
                return None, points, lines
            if "newHFR" in line:
                # 3.6.2: (hfr, count); 3.8 adds whether the frame is in focus, and the train.
                hfr, count = line.split("(", 1)[-1].rstrip(")\n").split(",")[:2]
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
    finally:
        monitor.terminate()
    return state, points, lines


def focus(timeout=900, say=print, ready=None):
    """One Ekos autofocus, once `ready` (start) has Ekos up. The filter the drawtube is focused for is unknown
    from before it starts, whatever ends it; put back only when the focuser
    is confirmed back at its start. A verified focus is recorded by
    focus.keep_filter_focus, once the wheel has said which filter."""
    import filters
    import records
    (ready or start)()
    began = indi_count()
    say(f"Ekos autofocus from {began}")
    result = {"start": began, "began_at": time.time(), "settings": SETTINGS}

    def interrupted(*_):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, interrupted)
    wheel = filters.wheel_in_train()
    before = filters.focus_moving("a focus Ekos did not verify") if wheel else None
    try:
        state, points, lines = follow(lambda: focus_call("start"), timeout, say)
    except KeyboardInterrupt:
        state, points, lines = None, [], ["stopped by hand"]
    except Exception as e:      # D-Bus gone, a line not understood: recovered like any other ending
        state, points, lines = None, [], [f"following Ekos failed: {e}"]
    result.update(state=state, points=points, log=lines[-20:])
    if state != COMPLETE:
        # Ekos 3.6.2 restarts a failed run by itself, so no ending says it has
        # let go: only its own "aborted", after our abort, does. The return is
        # sent only then and with the driver's move state Ok; otherwise nothing
        # more is sent and the position is unknown.
        try:
            # Already "aborted" (KStars 3.8.6 ends a failed run so, its focuser sent back): it does not say it twice, and 30 s on the
            # place was called unknown (22:06 and 00:48 on the night of 31 December 2026). Then the state it gives when asked, after a
            # wait with no new measurement. What it says meanwhile proves nothing: its advice on the failure comes after the "aborted".
            had_ended = state == ABORTED
            again, seen, _ = follow(lambda: focus_call("abort"), QUIET_S if had_ended else 30, say, final=(ABORTED,))
            stopped = again == ABORTED or had_ended and again is None and not seen and prop("status") == ABORTED
        except Exception:
            stopped = False
        back = False
        try:
            back = bool(stopped and indi_state() == "Ok" and indi_go(began))
        except Exception:           # the driver not answering: nothing sent, the place unknown
            back = False
        if not back:
            import focuser
            focuser.forget_position()   # focus unknown until a run sets it again
        elif wheel:
            filters.focus_back(before)
        result["returned"] = back
        say(f"Ekos did not finish (state {state}); the focuser {'back at' if back else 'not confirmed back at'} {began}")
    result["end"] = indi_count()
    # The HFR is the final one only when Ekos measured it where it left the
    # focuser; otherwise the run finished but its end was not measured.
    last = points[-1] if points else None
    # Ekos gives -1 for a frame with no star measured: no HFR at all.
    result["hfr"] = last[0] if last and last[1] == result["end"] and last[0] > 0 else None
    # Ekos finishing is not focus verified: that needs the HFR measured where it ended.
    result["verified"] = state == COMPLETE and result["hfr"] is not None
    records.write(here() / "last-focus.json", result)
    if state == COMPLETE:
        say(f"Ekos focused: at {result['end']}, "
            + (f"HFR {result['hfr']:.2f}" if result["verified"] else "but its final HFR was not measured: not verified"))
        if result["verified"]:
            history(result)
    return result


NEWER = ROOT / "drivers" / "indi_altaircam_ccd"     # in KStars's own Flatpak (2.2.6): leaves the cooler alone as it connects
DRIVER = None


def driver_name():
    """The camera's INDI driver: config.toml's `[camera] indi_driver`, else NEWER where KStars is
    the Flatpak it comes in, which takes the camera over cold, else the distro's."""
    return DRIVER or config.hardware()["camera"].get("indi_driver") or (str(NEWER) if FLATPAK else "indi_altair_ccd")


def camera_driver(action):
    """Start or stop the camera's INDI driver on the focuser's own server,
    through indiserver's FIFO (its own way to add and remove drivers), so the
    focuser's server never restarts."""
    import myfp2
    driver = driver_name()
    fifo = myfp2.here() / "indi.fifo"
    if not fifo.exists():
        raise RuntimeError("the focuser's INDI server has no FIFO: restart it "
                           "(./ty bg myfp2 --kind service -- ./ty myfp2 serve)")
    with open(fifo, "w") as pipe:       # opening waits for the server, which always reads it
        pipe.write(f"{action} {driver}\n")


def take_cold(target):
    """indicam.take_cold, back as soon as INDI holds the camera at its target; its watch over the sensor goes on
    beside whatever starts next (45 s of waiting before KStars even started, 26 December 2026). Returns what to
    call before the camera is let go: it waits for the watch's end, and raises what it found. A watch that finds
    a fault disconnects the camera itself, whoever is using it."""
    import indicam
    held, fault = threading.Event(), []

    def watch():
        try:
            indicam.take_cold(target, held=held.set)
        except BaseException as problem:
            fault.append(problem)
        held.set()

    watching = threading.Thread(target=watch)
    watching.start()

    def watched():
        watching.join()
        if fault:
            raise fault[0]
    held.wait()
    if fault:
        watched()
    return watched


def said_file():
    return config.DATA / "cache" / "ekos-said.jsonl"


def keep_said(what, text):
    """One line of an Ekos job for the status page's log (serve.kit_log), as it is said; the last night or so kept."""
    try:
        path = said_file()
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists() and path.stat().st_size > 400_000:
            path.write_text("".join(path.read_text(encoding="utf-8").splitlines(True)[-1000:]), encoding="utf-8")
        with open(path, "a", encoding="utf-8") as out:
            out.write(json.dumps({"at": round(time.time(), 1), "job": what, "said": str(text).strip()}) + "\n")
    except OSError:
        pass            # a line for the page, never a reason for the job to stop


@contextmanager
def shown(what, say):
    """`say` for the block, each line also put under the status page's "Doing now" (activity.py): Ekos's last
    words, and the HFR at every place measured so far."""
    points = []

    def told(text):
        say(text)
        keep_said(what, text)
        words = re.sub(r"^\[[^]]*\] ", "", str(text)).strip()
        if hfr := re.fullmatch(r"HFR (-?[\d.]+) at (\d+)", words):
            points.append(f"{hfr[1]} at {hfr[2]}")
        sweep = f" · HFR so far: {', '.join(points[-12:])}" if points else ""
        activity.set_(what, words + sweep, key=key)

    key = f"{os.getpid()}-ekos"
    activity.set_(what, "starting", key=key)
    stopped = True
    try:
        yield told
        stopped = False
    finally:
        activity.clear(key, stopped=stopped)


def in_place(say=print):
    """A focus by the KStars that has the camera already (`[camera] backend = "ekos"`): nothing is handed over, and it is
    not started again for a different sweep, as that would let go of a cold camera."""
    from interface import Refusal

    def ready():
        if get("Capture", "status") not in (0, 6, 19):          # idle, aborted, complete (ekoscapture.STOPPED)
            raise EkosError("Ekos is taking pictures")
        focus_call("setAutoFocusParameters", 64, SETTINGS["focusTicks"], SETTINGS["focusMaxTravel"], float(SETTINGS["focusTolerance"]))
        if indi_count() is None or focus_call("canAutoFocus") is not True:
            raise EkosError("Ekos has no camera and focuser to focus with")
    try:
        mine = only_one()
    except Refusal as why:
        return {"verified": False, "why": why.message}
    try:
        with shown("Focusing with Ekos", say) as told:
            return focus(say=told, ready=ready)
    except (EkosError, OSError, subprocess.SubprocessError) as why:
        return {"verified": False, "why": str(why)}
    finally:
        mine.release()


def with_camera(say=print, run=None, what="Focusing with Ekos", at_night=False):
    """_with_camera, with what it says also on the status page as `what`, and Ekos this command's alone throughout. `at_night`: where
    the night has the camera (`indicam.py night`), `run` has a KStars of its own in the place of the night's, which then comes back."""
    import indicam
    from interface import Refusal
    try:
        mine = only_one()
    except Refusal as why:
        return {"verified": False, "camera_back": None, "why": f"{why.message} The camera was left alone."}
    try:
        with shown(what, say) as told:
            if night := indicam.night_now():
                result = _at_night(told, run, night) if at_night else {
                    "verified": False, "camera_back": None, "why": "the camera is held for the night (./ty indicam night), and was left alone"}
            else:
                result = _with_camera(told, run)
    finally:
        mine.release()
    if result.pop("swapped", False):        # Ekos is free again from here, and the night's hold opens its own
        result["night_back"] = back_at_night(say)
    return result


def _at_night(say, run, night):
    """`run` while the night's hold keeps the camera, its cooler and its driver: the night's KStars is closed, which only ends its link to
    the camera, and while this command has Ekos the hold cannot open it again (it tries each minute). Nothing here touches the cooler."""
    result = {"verified": False, "camera_back": None}
    if night.get("state") != "ready":
        return {**result, "why": f"the night's camera is not ready ({night.get('state')}): nothing was changed"}
    try:
        if get("Capture", "status") not in (0, 6, 19):          # idle, aborted, complete, as in_place
            return {**result, "why": "Ekos is taking pictures: nothing was changed"}
    except EkosError as why:
        return {**result, "why": f"the night's Ekos does not answer ({why}): nothing was changed"}
    result["swapped"] = True
    try:
        say("the night's KStars closes; its hold keeps the camera as it is")
        _stop()
        result.update(run(say=say))
    except (Exception, SystemExit) as e:        # the night's KStars comes back whatever happened
        result["why"] = f"it failed with the night's camera: {e}"
        say(result["why"])
    return result


def back_at_night(say, timeout=300):
    """Whether the night's hold has its own Ekos open again, and has let go of it for whoever is next."""
    say("waiting for the night's KStars to open again")
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        with suppress(Exception):       # not up yet, or still the hold's own while it opens
            if ours() and get("Ekos", "ekosStatus") == 2:
                only_one().release()
                say("the night's KStars is open again")
                return True
        time.sleep(3)
    say("THE NIGHT'S KSTARS HAS NOT OPENED AGAIN: see the ekos-night job's log")
    return False


def _with_camera(say, run):
    """A focus with the main camera handed to INDI, and back. With the newer
    driver (NEWER) a camera the keeper holds cold goes over cold: the driver
    waits beside it, the keeper lets go at its target, and INDI holds that
    same target, never another (indicam.take_cold). INDI is not asked to cool
    from warm: the 1.9.9 driver took the sensor from 23.8 to 12.5 °C in 22 s
    (20 December 2026), so with that one the keeper warms it slowly first and
    cools it again after. The result says whether focus is verified and
    whether the camera went back; any failure on the way leaves focus
    unverified (never a reason to image). `run` is focus() (a test's own)."""
    import indicam
    import interface
    import keeper
    run = run or focus
    kept, session = keeper.running(), keeper.session_id()
    result = {"verified": False, "camera_back": None}
    from altair import fault_latched
    fault = fault_latched()
    if fault and not fault.get("cleared_at"):
        result["why"] = (f"the cooler failed safe ({fault.get('reason')}): the camera is not handed to INDI, "
                         "which would start it")
        return result
    # Before the camera changes hands, never after (26 December 2026: found once INDI had it, it cost the cooling).
    if running() and not ours():
        result["why"] = "KStars is open and was not started by this command: close it first; the camera was left alone"
        return result
    cold = kept and driver_name() == str(NEWER)
    if cold:
        target, why = keeper.hold_here(say=say), None
        if target is None:
            why = "the camera never settled at its temperature"
        else:
            camera_driver("start")          # beside the keeper, connected to nothing, so the gap is a second or two
            try:
                indicam.listed()
                if not keeper.stop(say=say, release=True, wait=60):
                    why = "the camera keeper did not let the camera go"
            except interface.Refusal as problem:
                why = str(problem)
            if why:
                camera_driver("stop")
                if keeper.running():
                    keeper.ask(("done", os.getpid()), quiet=True)       # on down to its own target
        if why:
            result["why"] = why
            return result
    elif kept and not keeper.stop(say=say, over=False):      # the session goes on
        result["why"] = "the camera keeper did not let the camera go"
        return result
    watched = lambda: None      # noqa: E731
    try:
        if cold:
            watched = take_cold(target)
        else:
            camera_driver("start")
            time.sleep(5)
            indicam.uncooled()
        result.update(run(say=say))
    except (Exception, SystemExit) as e:        # ekos.start() ends by sys.exit where KStars does not come up
        result["why"] = f"the focus with the camera handed over failed: {e}"
        say(result["why"])
    finally:
        # KStars lets go of the camera first; its driver is stopped even where that fails.
        for letting_go in (stop, watched, lambda: camera_driver("stop")):
            try:
                letting_go()
            except (Exception, SystemExit) as e:    # whatever happens, the keeper takes the camera back below
                say(f"letting go of the camera failed: {e}")
                if letting_go is watched:
                    result.update(verified=False, why=str(e))
        time.sleep(3)       # opened at once after another program let go, it refuses (docs/camera-fault.md)
        for again in range(2 if kept else 0):
            if again:
                say("the camera keeper did not start: once more")
                time.sleep(5)
            started = subprocess.run([str(ROOT / "ty"), "bg", "keeper", "--kind", "service", "--", "./scripts/keeper.py", "start"],
                                     cwd=ROOT, capture_output=True, text=True,
                                     env={**os.environ, **({"TY_SESSION": str(session)} if session else {})})    # the same session
            for _ in range(60):
                if keeper.running() or keeper.recovering():
                    break
                time.sleep(1)
            result["camera_back"] = keeper.running()
            if result["camera_back"]:
                break
            if keeper.recovering():     # a cooler fault in INDI's hands: its start puts that right first, and the night waits for it
                say("the camera is being brought back after a cooler fault")
                break
            if again:
                say("the camera keeper did not start again: " + (started.stdout + started.stderr)[-300:])
    return result


def history(result):
    """Into the focus history the rest of TelescopeYoke reads (readiness,
    last_focused, last_star_focus), with focus.py's own fields.
    The place is the controller's own count, `indi_position`: never written as
    `position`, which is the old half-step count the landmark work reads, so
    nothing takes it for an old count and the LED work finds no star focus to
    work from until it uses the controller's counts (its travel unproven)."""
    import focus
    hfr = round(result["hfr"], 2)       # in Ekos's 1x1 pixels; comparable with other Ekos runs only
    arcsec = round(result["hfr"] * config.scale(config.hardware(), 1), 2)
    now = time.time()
    for path, line in ((focus.RUNS_FILE, {"saved": now, "hfr": hfr, "best_arcsec": arcsec}),
                       (focus.FOCUS_LOG, {"time": now, "hfr": hfr, "ended_hfr": hfr, "position": None})):
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps({**line, "engine": "ekos", "indi_position": result["end"]}) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("focus", "stop"))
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
        result = with_camera()       # the one way Ekos is given the camera
        if result.get("why"):
            print(result["why"])
        sys.exit(0 if result["verified"] else 1)
    else:
        stop(anyone=True)


if __name__ == "__main__":
    main()
