#!/usr/bin/env python3
"""Keep the cooled camera open and cold for the whole night.

    ./ty keeper start      open the camera, cool it slowly to its tec_target,
                           and hold it open for every other command (run it in
                           the background, at the start of setup)
    ./ty keeper status     the sensor's temperature, its target, and whether
                           it is ready
    ./ty keeper stop       end the camera's cold session: warm the sensor
                           slowly, close the camera, tell the phone;
                           ./ty keeper cancel during the warm-up stops it and
                           cools back to the target. --session-goes-on: more
                           is to come, so the phone is not told
    ./ty keeper release    close the camera at once with no warm-up, for a
                           command of ours that needs Altair's library itself;
                           start takes it back cold. Never for INDI or Ekos,
                           which may not cool it (stop, or focus.py --auto)

The 183M's cooler runs only while a program has the camera open, and each
command (focus, polar alignment, a plate solve, a run, the darks) used to
open and close it, so the cooler stopped and the sensor was cooled again
from warm each time. Gary's way, and the right one: cool slowly once at the
start of the night and warm slowly once at the end. So this holds the
camera, and while it runs, Camera() in any other command is lent it
(camera.Kept): frames, settings and the temperature pass through here, one
call at a time, and the borrower's close and warm-up leave it cold.
5 November 2026: the first night with the 183M lost hours to warming and
re-cooling between steps.

The cold session is the equipment's, not a job's (docs/camera-session.md):
a job that needs the camera cold opens it inside session(), which starts the
keeper if none runs, and nothing a job does warms it.

Only a cooled camera on the SDK backend is kept; on any other, `start` says
so and ends. Nothing here moves the mount.
"""
import argparse
import contextlib
import os
import secrets
import signal
import socket
import struct
import sys
import threading
import time

import config
import filepaths

SOCKET = config.DATA / "cache" / "camera.sock"
KEY = config.DATA / "cache" / "camera.key"
STATE = filepaths.KEEPER
POLL_S = 5          # seconds between the cooler's ramp steps and temperature checks
SAY_EVERY_S = 60
COLD_START_S = 120   # every look is said for this long after the cooler goes on: a plunge takes seconds
RECOVERED_IN_S = 3600   # a recovery is over this long after it began, cold or not: nothing waits on it longer
RECOVERING = ("resting", "resetting", "cooling")    # then "ready", "failed" or "cancelled"
ENDED = config.DATA / "cache" / "keeper-ended.json"     # how the last cold session ended: warmed, or not
SAFE = "safe to switch off."    # how warmed_words ends only when the warm-up is known to have finished
HANDOVER = config.DATA / "cache" / "camera-handover.json"   # the target a cold hand-over leaves for the taker
RECOVERY = config.DATA / "cache" / "cooler-recovery.json"   # the last time the keeper tried to recover by itself
RECOVER_AGAIN_S = 12 * 3600     # one try a night by itself: a second fault within this stays shut until clear()
MOST_FAULTS = 3     # this many within altair.REPEAT_S: shut until they are that old, or somebody has worked on the kit
TRIES = 5           # errors running in the keeper's own loop before it warms the sensor and closes
OPENED_IN_S = 90    # a keeper just started has the camera open within this
MINE = None         # what this process's session() asked for, while inside one
SESSION = None          # when the cold session this process keeps began
SEND_WAIT_S = 30    # a video frame a borrower has not taken after this long ends the video


def key():
    """The secret a borrower shows (a file only this user can read)."""
    return KEY.read_bytes()


def address():
    return str(SOCKET)


QUICK_ANSWER_S = 10     # seconds a ping or status is waited for


def running():
    """Whether a keeper is answering now."""
    return ask(("ping",), quiet=True) == "pong"


def ask(request, quiet=False):
    """One request to the keeper; its answer. None (quiet) if none answers.

    A ping or a status is answered at once by a keeper that is listening;
    one warming up answers nothing, not even the connection's handshake, and
    asking it must not wait for ever (24 November 2026: ./ty jobs and
    ./ty keeper status hung through the warm-up). So those two are asked in
    a thread given QUICK_ANSWER_S; a frame may take its whole exposure, so
    other requests wait as long as they need."""
    if not (request and request[0] in ("ping", "status")):
        return _ask(request, quiet)
    got = {}

    def asking():
        try:
            got["answer"] = _ask(request, quiet)
        except BaseException as problem:     # handed back to the caller below
            got["problem"] = problem
    t = threading.Thread(target=asking, daemon=True)
    t.start()
    t.join(QUICK_ANSWER_S)
    if t.is_alive():
        if quiet:
            return None
        raise TimeoutError(f"the keeper did not answer within {QUICK_ANSWER_S} s (warming up?)")
    if "problem" in got:
        raise got["problem"]
    return got.get("answer")


def _ask(request, quiet=False):
    from multiprocessing.connection import Client
    try:
        with Client(address(), family="AF_UNIX", authkey=key()) as link:
            link.send(request)
            ok, answer = link.recv()
    except (OSError, EOFError, ConnectionError):
        if quiet:
            return None
        raise
    if not ok:
        raise failure(*answer)
    return answer


def video(gain, seconds, count, roi=None, timeout=5.0):
    """A video from the kept camera, one frame at a time, as AltairCamera.video
    yields them. A generator cannot cross to the keeper, so the keeper runs it
    and sends each frame down this connection. Leaving the loop early closes
    the connection, which ends the video there."""
    from multiprocessing.connection import Client
    with Client(address(), family="AF_UNIX", authkey=key()) as link:
        link.send(("video", gain, seconds, count, roi, timeout))
        while True:
            try:
                ok, answer = link.recv()
            except (EOFError, OSError):
                raise failure("CameraError", "the camera keeper stopped answering during the video") from None
            if not ok:
                raise failure(*answer)
            if answer is None:
                return
            yield answer


def failure(kind, message, code=None):
    """The keeper's error, raised again in the borrower as what it was."""
    if code:
        import interface
        return interface.Refusal(code, message)
    if kind in ("CameraError", "IndiError"):
        from altair import CameraError
        return CameraError(message)
    if kind == "KeyboardInterrupt":
        return KeyboardInterrupt()
    return RuntimeError(f"camera keeper: {kind}: {message}")


def write_state(**fields):
    import records
    try:
        records.write(STATE, dict(fields, updated=time.time()))
    except OSError:
        pass


def warmed_words(off, degrees, ambient, finished, warm_from, settled=False):
    """How the warm-up ended, for the person: whether it is safe to switch off.
    `off` False is a cooler that did not take the off command; `finished` is
    every step taken, beginning at `warm_from`; `settled` the sensor known
    to be at the air's temperature, however little it rose (air below 0 °C):
    the cooler seen to draw nothing with its set point above the sensor, or
    the sensor standing still with the cooler off."""
    import altair
    if off is False or degrees is None:
        # What is known, said as known: the cooler's off command refused,
        # or the sensor not read, is not a finished warm-up.
        warmed = ("The camera is closing, but " + ("its cooler did not take the off command (closing the "
                  "camera stops it)" if off is False else "its sensor's temperature could not be read")
                  + ": whether it has warmed up is not known. Leave it a few minutes before switching off.")
    elif (degrees < (ambient if ambient is not None else degrees) - 2 * altair.WARM_STEP_C
          and (settled or finished and warm_from is not None
               and degrees >= warm_from + altair.WARM_STEP_C)):
        # Every step taken and the sensor rose with them, but it began
        # the night warmer than the air is now (21 November 2026: 1.7 °C
        # against 13.3 °C, the air about -2.5 °C). Not a fault.
        warmed = (f"The camera's warm-up finished at {degrees:.1f} °C, below the {ambient:.1f} °C it started "
                  "from, most likely because the night air is colder now. Its cooler is off: safe to "
                  "switch off.")
    elif degrees is not None and ambient is not None and degrees < ambient - 2 * altair.WARM_STEP_C:
        # The warm-up was cut short (its time up, a refused step, a
        # faulted cooler): said as it is, not as a finished warm-up.
        warmed = (f"The camera's warm-up was cut short at {degrees:.1f} °C, below the {ambient:.1f} °C it "
                  "started from; its cooler is off. Leave it a few minutes before switching off.")
    else:
        warmed = ("The camera has warmed up" + (f" ({degrees:.1f} °C)" if degrees is not None else "")
                  + " and its cooler is off: safe to switch off.")
    return warmed


def supported():
    """Whether a keeper can hold this camera: a cooled one, through Altair's
    own library, where it can be answered (a Unix socket: not Windows)."""
    import host
    import camera
    return (camera.BACKEND == "altair" and not config.DEMO and not host.WINDOWS
            and config.hardware().get("camera", {}).get("tec_target") is not None)


def want(**asked):
    """Ask the keeper for these settings for this process, in place of any it asked for before."""
    import jobs
    global MINE
    ask(("want", os.getpid(), jobs.started_at(os.getpid()), asked))
    MINE = asked


@contextlib.contextmanager
def session(say=print, **asked):
    """The camera held cold for a job, at the settings it asks for
    (tec_target, offset, readout_speed; config.toml's where not said). A
    keeper is started where none runs. Leaving, however it is left, gives the
    settings back and never warms the sensor."""
    global MINE
    if not supported():
        yield
        return
    bring_up(say)
    want(**asked)
    try:
        yield
    finally:
        MINE = None
        ask(("done", os.getpid()), quiet=True)


def bring_up(say=print, sleep=time.sleep):
    """A keeper running: the one there is, or one started as a job of its own, which outlives this one."""
    import altair
    import interface
    import jobs
    if running():
        return
    fault = altair.fault_latched()
    if not recovering() and may_recover(fault):     # its start puts it right first; the night waits on recovering()
        jobs.launch("keeper", [sys.executable, os.path.abspath(__file__), "start"], kind="service",
                    why="the camera's cold session, after a cooler fault", cwd=os.path.dirname(os.path.abspath(__file__)))
        for _ in range(20):
            if recovering():
                break
            sleep(1)
    if recovering() or (fault and not fault.get("cleared_at")):
        raise interface.Refusal("CAMERA_BUSY", "The camera's cooler shut itself off" + (
            " and the keeper is recovering it: try again when it is cold." if recovering() else
            f" ({fault.get('reason')}): ./ty keeper start --after-fault cools it again."))
    say("camera: starting its cold session (the keeper; ./ty keeper stop ends it)")
    made = jobs.launch("keeper", [sys.executable, os.path.abspath(__file__), "start"], kind="service",
                       why="the camera's cold session", cwd=os.path.dirname(os.path.abspath(__file__)))
    for _ in range(OPENED_IN_S):
        if running():
            return
        if jobs.look(made)["phase"] not in ("queued", "running", "waiting"):
            break
        sleep(1)
    raise interface.Refusal("CAMERA_NOT_CONNECTED", f"The camera keeper did not start: ./ty jobs --log {made}")


def serve(cam, say=print, job=None):
    """Hold `cam` and answer borrowers until told to stop or killed. `job`
    (jobs.py) is told the sensor's state, and when it first reaches its target."""
    from multiprocessing.connection import Listener

    import altair
    calls = threading.Lock()        # one camera call at a time, from any borrower
    stopping = threading.Event()
    releasing = threading.Event()   # stop with no warm-up: the camera handed to another program cold
    cancel = threading.Event()      # ends a warm-up; the keeper goes on holding the camera
    streaming = threading.Event()   # a video holds `calls`; plain values may still be read
    quiet_end = threading.Event()   # a stop the session goes on after: the phone is not told
    asking = {}                     # {pid: (its start, the settings it asked for)}: the jobs in a session
    failed = []                     # errors running in hold()
    global SESSION
    ended = {"words": None, "broke": None, "warmed": False}      # for told(), once the camera is closed
    status = {"ready": False, "sensor_c": None, "target_c": getattr(cam, "target", None), "began": float(os.environ.get("TY_SESSION") or time.time()), "users": []}
    SESSION = status["began"]

    def living():
        """The settings the jobs in a session share, {} for none; a job that died without saying so is let go."""
        import jobs
        for pid, (start, _) in list(asking.items()):
            if not jobs.running(pid, start, jobs.boot_id()):
                asking.pop(pid, None)
        status["users"] = list(asking)
        return next((a for _, a in list(asking.values())), {})

    def unasked():
        """The settings with no job in a session: config.toml's, but the
        temperature left where the last job had it, since the next may want
        the same. One below the usual floor (darktest.py --colder) is not kept."""
        target = getattr(cam, "asked", {}).get("tec_target")
        return {} if target is None or target < altair.TEC_LOWEST else {"tec_target": target}

    def settle_on(asked):
        """The camera at `asked` (with `calls` held); nothing where it is already."""
        if asked == getattr(cam, "asked", {}):
            return
        before = getattr(cam, "target", None)
        cam.take(**asked)
        if cam.target != before:
            status.update(ready=False, target_c=cam.target)
        say(f"camera: {asked or 'the settings of config.toml'}" + (" asked for by a job" if asked else " again")
            + f"; target {cam.target:g} °C")

    def lend_to(pid, start, asked):
        import interface
        if stopping.is_set() or status.get("warming"):
            raise interface.Refusal("CAMERA_BUSY", "The camera's cold session is being ended (./ty keeper cancel keeps it).")
        with calls:
            living()
            others = {p: a for p, (_, a) in list(asking.items()) if p != pid}
            if any(a != asked for a in others.values()):
                raise interface.Refusal("CAMERA_BUSY", f"The camera is held at other settings for process "
                                        f"{', '.join(map(str, others))}: {next(iter(others.values())) or 'config.toml'}")
            settle_on(asked)
            asking[pid] = (start, asked)
            status.update(users=list(asking), used_at=time.time())

    def stream(link, gain, seconds, count, roi, timeout):
        """Frames to one borrower. The video holds the camera, so the main
        loop cannot look after the cooler: its ramp and checks run here,
        between frames. A borrower that stops reading for SEND_WAIT_S ends
        the video rather than leaving the cooler unwatched."""
        with socket.socket(fileno=os.dup(link.fileno())) as raw:
            raw.setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, struct.pack("ll", SEND_WAIT_S, 0))
        with calls:
            cam.gain = gain
            frames = cam.video(seconds, count, roi=roi, timeout=timeout)
            checked = time.monotonic()
            streaming.set()
            try:
                for frame in frames:
                    link.send((True, frame))
                    if time.monotonic() - checked >= POLL_S:
                        checked = time.monotonic()
                        cam.ramp()
                        status.update(sensor_c=cam.temperature(), level_c=getattr(cam, "level", None))
                        write_state(**status, pid=os.getpid())
            finally:
                streaming.clear()
                frames.close()      # puts the camera back in its single-frame mode

    def handle(link):
        with link:
            while True:
                try:
                    request = link.recv()
                except (EOFError, OSError):
                    return
                kind = request[0]
                try:
                    if kind == "ping":
                        answer = "pong"
                    elif kind == "status":
                        answer = dict(status)
                    elif kind == "stop":
                        (quiet_end.set if request[1:] == (False,) else quiet_end.clear)()
                        stopping.set()
                        answer = "stopping"
                    elif kind == "want":
                        lend_to(*request[1:])
                        answer = True
                    elif kind == "done":
                        asking.pop(request[1], None)        # hold() settles on unasked()
                        status.update(users=list(asking), used_at=time.time())
                        answer = True
                    elif kind == "release":
                        releasing.set()
                        stopping.set()
                        answer = "releasing"
                    elif kind == "cancel":
                        cancel.set()
                        answer = "cancelling" if status.get("warming") and not getattr(cam, "warm_watching", False) else "nothing to cancel"
                    elif kind == "get" and streaming.is_set():
                        # The video's borrower asks the camera's name while
                        # the video holds `calls`: waiting would stop both.
                        answer = getattr(cam, request[1])
                    elif kind == "get":
                        with calls:
                            answer = getattr(cam, request[1])
                    elif kind == "call":
                        _, name, gain, args, kwargs = request
                        status["used_at"] = time.time()
                        with calls:
                            cam.gain = gain
                            answer = getattr(cam, name)(*args, **kwargs)
                    elif kind == "video":
                        stream(link, *request[1:])
                        answer = None       # the end of the video
                    else:
                        raise ValueError(f"the keeper does not know {kind!r}")
                    link.send((True, answer))
                except BaseException as problem:
                    if getattr(cam, "disobeying", False):
                        # The cooler failed safe inside this request: the
                        # keeper ends now (its cooler off, the camera closed)
                        # rather than ramping a faulted cooler on.
                        stopping.set()
                    try:
                        link.send((False, (problem.__class__.__name__, str(problem),
                                           getattr(problem, "code_name", None))))
                    except (OSError, EOFError):
                        return

    if SOCKET.exists():
        SOCKET.unlink()
    KEY.parent.mkdir(parents=True, exist_ok=True)
    KEY.write_bytes(secrets.token_bytes(32))
    os.chmod(KEY, 0o600)
    listener = Listener(address(), family="AF_UNIX", authkey=key())
    # start() removes the socket itself once the camera is closed; Python removing it again as it exits ended every night's log in a traceback.
    unlink = getattr(getattr(listener, "_listener", None), "_unlink", None)
    if unlink is not None:
        unlink.cancel()

    def accept():
        # Answers until the camera is closed, the warm-up included: a ping,
        # status and cancel all work while it warms (17 December 2026: stop
        # was told "gone" by a ping that failed during the warm-up).
        # It ends with the process, once start() has closed the camera.
        while True:
            try:
                link = listener.accept()
            except Exception:
                continue
            threading.Thread(target=handle, args=(link,), daemon=True).start()

    threading.Thread(target=accept, daemon=True).start()
    signal.signal(signal.SIGTERM, lambda *_: stopping.set())
    said, began = 0.0, time.monotonic()

    def hold():
        """Ramp, watch and report the cooler until told to stop."""
        nonlocal said
        while not stopping.is_set():
            with calls:
                if hasattr(cam, "take"):
                    asked = living()
                    settle_on(asked if asking else unasked())
                ramped = cam.ramp()
                degrees = cam.temperature()
                # Kept so the cooler's draw in normal running is on record
                # (does it ever read 0 while holding? the power-loss check assumes not).
                status["tec_power"] = getattr(cam, "tec_power", lambda: None)()
                # Once, while no borrower is at the camera: it may ask the cooler.
                unpowered = bool(getattr(cam, "cooler_unpowered", lambda: False)())
            target = getattr(cam, "target", None)
            ready = ramped and degrees is not None and target is not None \
                and abs(degrees - target) <= altair.TEC_READY
            if ready and not status["ready"]:
                say(f"camera: sensor at {degrees:.1f} °C, its target {target:g} °C: ready")
                if job is not None and not status.get("was_ready"):
                    # Once: the reading wobbling round the line is not news.
                    job.milestone(f"camera ready: sensor at {degrees:.1f} °C, target {target:g} °C", name="ready")
                status["was_ready"] = True
                recovery_is("ready")
            if job is not None and degrees is not None:
                job.reading(f"sensor {degrees:.1f} °C, target {target} °C" + ("" if ready else ", cooling"))
            if not ready and (time.monotonic() - said >= SAY_EVERY_S or time.monotonic() - began < COLD_START_S):
                note = ("; NOT FOLLOWING: the cooler draws nothing, set point held near the sensor: "
                        "is the camera's 12 V lead plugged in?") if unpowered else ""
                say(f"camera: cooling, sensor at {degrees} °C, set point {getattr(cam, 'level', None)} °C, "
                    f"target {target} °C, cooler (volts, share) {status['tec_power']}{note}")
                said = time.monotonic()
            status["unpowered"] = unpowered
            status.update(ready=ready, sensor_c=degrees, target_c=target, level_c=getattr(cam, "level", None))
            write_state(**status, pid=os.getpid())
            failed.clear()
            stopping.wait(POLL_S)

    def warm():
        """The slow warm-up; "cancelled" when `cancel` ended it, the camera still held."""
        say("camera: the keeper is stopping: warming the sensor slowly, then closing the camera "
            "(./ty keeper cancel stops the warm-up and cools again)")
        if job is not None:
            job.expect(25 * 60, "the slow warm-up, then the camera closed")
        if cancel.is_set():         # called off before the warm-up began
            cancel.clear()
            say("camera: the warm-up was cancelled before it began; holding the camera cold")
            return "cancelled"
        status.update(warming=True, ready=False)
        with calls:
            def warming(line):
                # keeper.json follows the warm-up, so the jobs' status line
                # shows the sensor warming, not the last cold reading.
                say(line)
                if getattr(cam, "warm_now", None) is not None:
                    status.update(sensor_c=cam.warm_now, target_c=getattr(cam, "warm_level", None))
                    write_state(**status, pid=os.getpid())
            off = cam.warm_up(say=warming, cancel=cancel)
            status["warming"] = False
            if off == "cancelled":
                return off
            try:
                degrees = cam.temperature()
            except Exception:       # noqa: BLE001 - the message goes either way
                degrees = None
        ambient = getattr(cam, "ambient", None)
        warmed = warmed_words(off, degrees, ambient, getattr(cam, "warm_finished", False),
                              getattr(cam, "warm_from", None), getattr(cam, "warm_idle", False) or getattr(cam, "warm_still", False))
        say(f"camera: {warmed}")
        ended["words"] = None if quiet_end.is_set() else warmed
        ended["warmed"] = warmed.endswith(SAFE)
        return off

    try:
        while True:
            try:
                hold()
            except KeyboardInterrupt:
                stopping.set()
            except Exception as problem:        # noqa: BLE001 - the camera still warms and closes
                failed.append(problem)
                if not getattr(cam, "disobeying", False) and len(failed) < TRIES:
                    # One error is not the end of the session; a cooler's own fault is.
                    say(f"camera: a look at the camera failed ({problem}), {len(failed)} running: trying again")
                    stopping.wait(POLL_S)
                    if not stopping.is_set():
                        continue
                say(f"camera: the keeper's loop ended ({problem}): warming and closing")
                ended["broke"] = str(problem)
                stopping.set()
            if releasing.is_set():
                break
            if warm() != "cancelled":
                break
            cancel.clear()
            stopping.clear()            # the warm-up cancelled: hold the camera cold again
            status["cancelled_at"] = time.time()
    finally:
        stopping.set()
        if releasing.is_set():
            # A cold hand-over: no warm-up. The camera stops its cooler when
            # closed, so the taker sets the target at once (myfp2.py --camera
            # reads it from here); the sensor drifts up only for those seconds.
            target = getattr(cam, "target", None)
            try:
                degrees = cam.temperature()
            except Exception:       # noqa: BLE001
                degrees = None
            import records
            records.write(HANDOVER, {"t": time.time(), "target_c": target, "sensor_c": degrees,
                                     "fault": bool(getattr(cam, "disobeying", False)),
                                     "ambient_c": getattr(cam, "ambient", None)}, indent=None)
            say(f"camera: released cold to another program (sensor {degrees} °C, target {target} °C): "
                "no warm-up; the taker sets the target, and ./ty keeper start takes it back cold")
        # The camera is closed by start()'s `with` after this returns, and
        # the socket and keeper.json go only then: stop() waits for this
        # process to end, so "closed" is said only once it really is.
    return ended


TELL_AGAIN_S = (20, 60, 180, 300)


def told(ended, say=print, send=None, despite_fault=False, sleep=time.sleep):
    """The phone told that the session is over, once, with the camera closed.
    Not after a cooler's fault (recover() says what happens then), nor where
    the session goes on; with a job still queued for the camera, that it is
    not yet safe to switch off. The person asked to be told (18 November
    2026): it is the last step before the power goes off at the night's end."""
    import altair
    import jobs
    fault = altair.fault_latched()
    if not ended["words"] or (fault and not fault.get("cleared_at") and not despite_fault):
        say("camera: closed; the phone is not told it is safe to switch off")
        return
    words = ended["words"]
    if ended["broke"]:
        words = f"The camera keeper stopped by itself ({ended['broke']}). {words}"
    if jobs.wanted("camera"):
        words = "The camera has been warmed and closed, but a job is queued that will cool it again: do not switch off yet."
    try:
        if send is None:
            import notify
            send = notify.send
            if not notify.settings()[0] or notify.quiet():
                sleep = None                # nowhere to send it: once is enough
        for wait in (*TELL_AGAIN_S, None):
            if send(words) != 0 or sleep is None:
                return
            if wait is None:
                say("camera: the phone was NOT told; its network did not answer")
                return
            sleep(wait)                     # 20 December 2026: one lost connection, and the person was never told
    except Exception as problem:   # noqa: BLE001 - a help, never a step anything waits on
        say(f"camera: the phone could not be told ({problem})")


def start(say=print):
    import camera
    if running():
        say("The camera keeper is already running: " + words(ask(("status",))))
        return {"started": False}
    os.environ["TY_KEEPER"] = "1"           # this process opens the camera itself
    with camera.Camera() as cam:
        if getattr(cam, "warm_up", None) is None or getattr(cam, "target", None) is None:
            say("This camera has no cooler, or no tec_target in its settings: nothing to keep cold.")
            return {"started": False}
        say(f"camera: open and cooling slowly to {cam.target:g} °C; held for every command until "
            "./ty keeper stop")
        import activity
        with activity.job("keeper", kind="service") as job:
            ended = serve(cam, say=lambda line: print(line, flush=True), job=job)
    record_end(ended)
    for path in (SOCKET, STATE):        # the camera is closed now
        try:
            path.unlink()
        except OSError:
            pass
    told(ended, say=say)
    return {"started": True}


def record_end(ended):
    """How this cold session ended, kept once the camera is closed: the
    positive evidence the night's end needs before saying the kit can come in
    (22 December 2026: a keeper not answering is no proof it warmed)."""
    import records
    try:
        records.write(ENDED, {"t": time.time(), "warmed": bool(ended.get("warmed")) and not ended.get("broke"),
                              "broke": ended.get("broke"), "words": ended.get("words")})
    except OSError:
        pass


def ended_since(since):
    """The kept ending of a session that closed after `since`, or None."""
    import records
    kept = records.read(ENDED) or {}
    return kept if kept and (kept.get("t") or 0) >= since else None


def words(status):
    if not status:
        return "not running"
    sensor = status.get("sensor_c")
    return (f"sensor at {sensor if sensor is None else f'{sensor:.1f}'} °C, target {status.get('target_c')} °C, "
            + ("ready" if status.get("ready") else
               "NOT COOLING: the cooler draws nothing; is its 12 V lead plugged in?" if status.get("unpowered")
               else "still cooling"))


def began():
    """When the cold session running now began, or None."""
    import records
    return (records.read(STATE, {}) or {}).get("began") if STATE.exists() and _alive() else None


def session_id():
    """The cold session there is, by when it began; one being recovered after a fault is the same session."""
    import records
    return began() or ((records.read(RECOVERY, empty=None) or {}).get("session") if recovering() else None)


def in_use(now=None, within=0):
    """Why the camera is not free to be warmed, or None: a job in the session,
    one queued for the camera, or a use of it in the last `within` seconds."""
    import jobs
    status = ask(("status",), quiet=True) if running() else None
    status = status if isinstance(status, dict) else {}
    if status.get("users"):
        return f"a job has the camera (process {', '.join(map(str, status['users']))})"
    claimed = jobs.claimed("camera")
    if claimed:
        return f"the job {claimed} needs the camera"
    if within and (now or time.time()) - (status.get("used_at") or 0) < within:
        return "the camera was used a short while ago"
    return None


def cold_owed():
    """The work owed that needs the camera cold, while it is cold: what a warm-up now would cost another cool-down."""
    import jobs
    status = ask(("status",), quiet=True) if running() else None
    if not isinstance(status, dict) or not status.get("ready"):
        return None
    names = [o["name"] for o in jobs.owed() if o["cold"]]
    return (f"{', '.join(names)} is owed and needs the camera cold, as it is now (./ty jobs --start-owed {names[0]})"
            if names else None)


def obsolete(session, after=None):
    """Why a stop queued earlier no longer stands, or None: it was for
    `session`, and for the end of the job `after`. A job stopped by hand
    means somebody is at work, unless the kit is being brought in."""
    import jobs
    import schedule
    if session and session_id() != session:
        return "the cold session it was for is over"
    used = in_use()
    if used:
        return used
    if after and jobs.stopped_by_hand(after):
        said = schedule.coming_in_tonight()
        if not said or said.get("when") == "all-night":
            return f"{after} was stopped by hand"
    return None


def _alive():
    """Whether the keeper's process is still there (the camera still open)."""
    import host
    import records
    state = records.read(STATE, {}) if STATE.exists() else {}
    return bool(state.get("pid")) and host.alive(state["pid"])


def may_recover(fault, now=None):
    """Whether the keeper may try by itself to clear this fault: no other try within RECOVER_AGAIN_S."""
    import records
    tried = (records.read(RECOVERY, empty=None) or {}).get("at") or 0
    return bool(fault and not fault.get("cleared_at") and (now or time.time()) - tried > RECOVER_AGAIN_S)


def clear(because=None, hands=None, say=print, sleep=time.sleep):
    """A kept cooler fault cleared by whoever is at work, agent or person, on what is seen and not on a word: rested, its USB
    power cut and given back, its cooler seen to be off (altair.seen_off). A second within 12 hours needs `because`, what was
    found and changed since; from the third it stays shut until they are 12 hours old, unless `hands`: what somebody did to the
    kit, which nothing here can see. Returns the fault cleared, or None with none kept; raises CameraError."""
    import altair
    fault = altair.fault_latched()
    if not fault or fault.get("cleared_at"):
        return None
    if running() or recovering():
        raise altair.CameraError("the keeper has the camera (./ty keeper status)")
    lately = altair.faults_lately()
    if len(lately) >= MOST_FAULTS and not hands:
        raise altair.CameraError(
            f"{len(lately)} cooler faults in 12 hours ({fault.get('reason')}): it stays shut until "
            f"{time.strftime('%H:%M on %d %B', time.localtime(lately[-MOST_FAULTS] + altair.REPEAT_S))}. Find the cause without cooling it, and go on "
            "with what needs no cold camera. --hands WHAT: only what a person has done to the kit itself, in their words")
    if len(lately) > 1 and not (because or hands):
        raise altair.CameraError(f"its second cooler fault in 12 hours ({fault.get('reason')}): say with --because what was found "
                                 "to cause it and what has been changed since. Tried again as it was, it does the same")
    if altair.still_resting(fault):
        raise altair.CameraError(altair.still_resting(fault))
    if not reset(say):
        raise altair.CameraError("the camera's USB power could not be cut and given back, or it did not come back on USB")
    sleep(3)
    if why := altair.seen_off(sleep=sleep):
        raise altair.CameraError(f"after its reset {why}")
    say("camera: its cooler is off: nothing drawn, the sensor read and not falling")
    return altair.clear_fault(because=because or hands or "its cooler seen to be off")


def records_of(path):
    import records
    return records.read(path, empty=None) or {}


def recovery_is(state):
    """This process's recovery under way has come to `state`; nothing when it has none."""
    import records
    kept = records.read(RECOVERY, empty=None) or {}
    if kept.get("state") in RECOVERING and kept.get("pid") == os.getpid():
        records.write(RECOVERY, {**kept, "state": state, "changed": time.time()})


def recovering():
    """Whether the keeper is recovering from a cooler fault by itself: from the
    fault until the sensor is at its target again, its record says so, its
    process lives and its time is not up. A night's steps wait for it."""
    import altair
    import jobs
    import records
    trying = records.read(RECOVERY, empty=None) or {}
    if trying.get("state") in RECOVERING:
        return (time.time() - trying["at"] < RECOVERED_IN_S
                and jobs.running(trying.get("pid"), trying.get("pid_start"), trying.get("boot")))
    # The moments between the fault and its record.
    return not running() and _alive() and may_recover(altair.fault_latched())


def reset(say=print):
    """The camera's USB power cut and given back, which has it back on USB
    afresh; the power its cooler kept stays (30 December 2026) and is let go
    as the next cooling starts (altair._let_power_go). False where the cut
    cannot be done, or it does not come back."""
    import usbpower
    try:
        return bool(usbpower.cycle(say=say).get("back"))
    except Exception as problem:        # noqa: BLE001 - the fault stands
        say(f"camera: its USB power could not be cut ({problem})")
        return False


def unplugged_for_rain():
    """Whether the camera went unread because the kit was unplugged to be covered: nothing of it is on USB, and it
    is recorded bagged or the rain watch says rain. Bagging takes the USB lead out of the laptop (the owner, 26
    December 2026: the keeper called that a cooler fault, told the phone, and would have cooled it again)."""
    import kitwatch
    import newhardware
    import rain
    import records
    if newhardware.usb_inventory():
        return False
    seen = records.read(rain.WATCH_BEAT, {}) or {}
    return kitwatch.status().get("state") == "bagged" or (
        seen.get("state") in ("here", "due") and time.time() - (seen.get("t") or 0) < 900)


def mend(fault, say=print, sleep=time.sleep, tell=None, covered=lambda: False):
    """A cooler fault put right with nobody there, once in RECOVER_AGAIN_S,
    whoever had the camera: left closed FAULT_REST_S, its USB power cut and
    given back, then its cooler seen to be off (altair.seen_off). Only then is
    the fault cleared, and True: the caller cools it, watched. Anything else
    leaves it kept and the phone told. `covered`: put away meanwhile."""
    import altair
    import jobs
    import records
    if tell is None:
        import notify
        tell = notify.send
    if not may_recover(fault):
        recovery_is("failed")
        tell(f"The camera's cooler stays off: {fault.get('reason')}. It has had its one try by itself tonight; the next needs its "
             "cause found first (./ty keeper clear --because).")
        return False
    session = SESSION or float(os.environ.get("TY_SESSION") or 0) or None
    pid, at = os.getpid(), float(fault.get("at") or time.time())
    records.write(RECOVERY, {"at": time.time(), "reason": fault.get("reason"), "kind": fault.get("kind"), "state": "resting", "pid": pid,
                             "session": session,
                             "pid_start": jobs.started_at(pid), "boot": jobs.boot_id()})
    left = max(0.0, at + altair.FAULT_REST_S + 5 - time.time())
    tell(f"The camera's cooler was shut off: {fault.get('reason')}. It will be reset, checked and cooled again once, by itself, "
         + (f"in {left / 60:.0f} minutes." if left >= 30 else "now."))
    while (left := at + altair.FAULT_REST_S + 5 - time.time()) > 0:
        say(f"camera: closed after the cooler fault, tried again in {left / 60:.0f} min (./ty keeper stop calls it off)")
        sleep(min(SAY_EVERY_S, left))
        if covered():           # recorded bagged since
            return False
    recovery_is("resetting")
    if not reset(say):
        recovery_is("failed")
        tell("The camera could not be reset, so its cooler stays off.")
        return False
    sleep(3)        # opened at once after it is back, it refuses (docs/camera-fault.md)
    if why := altair.seen_off(sleep=sleep):
        recovery_is("failed")
        tell(f"The camera's cooler stays off: after its reset {why}.")
        return False
    say("camera: its cooler is off: nothing drawn, the sensor read and not falling")
    altair.clear_fault(clock=time.time, because="put right by itself")
    recovery_is("cooling")
    return True


def recover(fault, say=print, sleep=time.sleep, tell=None, again=None):
    """One try, by itself, after a cooler fault (mend), then the keeper started
    afresh (this process becomes it), with every check as before. `stop` calls
    it off. A camera unplugged for the rain is no fault: nothing is tried or
    told, and `start` cools it as on any night, watched."""
    import altair

    def covered():
        if fault.get("kind") != altair.UNREAD or not unplugged_for_rain():
            return False
        altair.not_a_fault(fault, "unplugged for the rain")
        recovery_is("cancelled")
        say("camera: unplugged with the rest of the kit for the rain; ./ty keeper start when it is plugged in again")
        return True
    if covered():
        return False
    if may_recover(fault):
        signal.signal(signal.SIGTERM, signal.SIG_DFL)       # serve()'s only told its own loop
    if SESSION:
        os.environ["TY_SESSION"] = str(SESSION)     # the keeper started afresh below goes on with the same session
    if not mend(fault, say, sleep, tell, covered):
        return False
    say("camera: reset after the cooler fault; cooling again, watched")
    (again or (lambda: os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "start"])))()
    return True


def stop(say=print, wait=1500, release=False, sleep=time.sleep, over=True):
    """End the cold session (`over` False: more is to come, so the phone is
    not told it is safe to switch off). Tell the keeper to warm up and close (or, with `release`, to close at
    once with no warm-up for another program to take the camera cold); wait
    until its process has ended, so the camera is really closed. Not the
    ping: 17 December 2026, stop took a ping failing during the warm-up for
    the camera closed."""
    if not running() and recovering() and not _alive():
        import records
        kept = records.read(RECOVERY)
        os.kill(kept["pid"], signal.SIGTERM)
        records.write(RECOVERY, {**kept, "state": "cancelled", "changed": time.time()})
        say("The camera is closed after a cooler fault; cooling it again is called off.")
        if over:
            told({"broke": None, "words": "The camera is closed and its cooler is off, after a fault; it will not be cooled "
                  "again. Leave it a few minutes before switching off."}, say=say, despite_fault=True)
        return True
    if not running():
        say("The camera keeper is not running.")
        return False
    ask(("release",) if release else ("stop", over))
    say("The camera keeper is closing the camera now, with no warm-up (a cold hand-over)." if release else
        "The camera keeper is warming the sensor slowly, then closing the camera (./ty keeper cancel stops "
        "the warm-up).")
    end = time.monotonic() + wait
    asked = time.time()
    while time.monotonic() < end and (_alive() or running()):
        state = {} if release else ask(("status",), quiet=True)
        if isinstance(state, dict) and (state.get("cancelled_at") or 0) >= asked:
            say("The warm-up was cancelled: the keeper holds the camera cold again.")
            return False
        sleep(1 if release else 5)
    if _alive() or running():
        say(f"The camera keeper has not gone after {wait / 60:.0f} minutes: whether the camera is closed "
            "is not known. ./ty keeper status")
        return False
    say("The camera is closed" + (": released cold, its target in cache/camera-handover.json." if release else "."))
    return True


def settled(wait=2700, sleep=time.sleep):
    """The target the keeper holds, once the sensor is at it; None if it never is."""
    for _ in range(wait // 5):
        status = ask(("status",), quiet=True)
        if not isinstance(status, dict) or status.get("warming"):
            return None
        if status.get("ready"):
            return status.get("target_c")
        sleep(5)
    return None


def hold_here(say=print, sleep=time.sleep):
    """A temperature the camera can be handed over at now. At its target:
    that. Still on the way: the ramp's own set point becomes this process's
    target, so the sensor is already there and whoever takes it has no
    further to cool; the next keeper goes on down slowly to config.toml's.
    26 December 2026: a focus waited minutes of a clear gap for 0 °C, which
    focusing does not need. None as settled()."""
    import interface
    import jobs
    status = ask(("status",), quiet=True)
    if not isinstance(status, dict) or status.get("ready") or status.get("warming"):
        return settled(sleep=sleep)
    level, power = status.get("level_c"), status.get("tec_power")
    if level is None or not power or not power[1]:      # not cooling yet: nothing to hold
        return settled(sleep=sleep)
    pid = os.getpid()
    try:
        ask(("want", pid, jobs.started_at(pid), {**(MINE or {}), "tec_target": level}))
    except (interface.Refusal, OSError, ValueError, RuntimeError) as problem:
        say(f"the camera cannot be held at {level:.1f} °C ({problem}): waiting for its target")
        return settled(sleep=sleep)
    say(f"the camera is still cooling: held at {level:.1f} °C for the hand-over, not waited for")
    sleep(6)        # one look of the keeper's, so "ready" is about the new target
    return settled(wait=180, sleep=sleep)


def cancel(say=print):
    """Stop a warm-up under way: the keeper cools back to its target and holds the camera."""
    answer = ask(("cancel",), quiet=True)
    say("The warm-up is cancelled: cooling back to the target." if answer == "cancelling" else
        "No warm-up to cancel." if answer else "The camera keeper is not answering.")
    return answer == "cancelling"


def main():
    # Each line out as it is printed, so a log being tailed (a run left in
    # the background) shows progress, not nothing until the end
    # (18 November 2026: a guiding calibration's log stayed empty for 5 min).
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["start", "status", "stop", "release", "cancel", "reset", "clear"],
                    help="reset: the closed camera's USB power cut and given back, so it is found afresh; clear: a kept cooler fault "
                         "cleared, once its cooler is seen to be off")
    ap.add_argument("--after-fault", action="store_true",
                    help="with start: clear, then cool again")
    ap.add_argument("--because", metavar="WHAT", help="with clear or --after-fault: a second fault in 12 hours, what was found to cause it and "
                    "what has been changed")
    ap.add_argument("--hands", metavar="WHAT", help="with clear or --after-fault: what a person did to the kit itself, in their words")
    ap.add_argument("--session-goes-on", action="store_true",
                    help="with stop: the camera is wanted again soon, so the phone is not told it is safe to switch off")
    ap.add_argument("--of", type=float, metavar="SESSION",
                    help="with stop: only if this cold session is still the one running, and unused")
    ap.add_argument("--now", metavar="WHY", help="with stop: though a job needs the camera, or work is owed that needs it cold")
    ap.add_argument("--after-job", metavar="JOB", help="with stop: not if this job was stopped by hand")
    args = ap.parse_args()
    if args.action == "clear" or args.action == "start" and args.after_fault:
        import altair
        try:
            cleared = clear(args.because, args.hands)
        except altair.CameraError as problem:
            raise SystemExit(f"Not cleared: {problem}.")
        print(f"Cooler fault cleared ({cleared.get('reason')}); the next cooling is watched." if cleared else "No cooler fault is kept.")
    if args.action == "start":
        import altair
        if recovering() and (records_of(RECOVERY).get("pid") != os.getpid()):
            raise SystemExit("Not started: the camera is being brought back after a cooler fault already (./ty jobs).")
        elif may_recover(altair.fault_latched()):
            # Kept by another program (INDI's watch), or by a try called off: 31 December 2026 one of those, hours old,
            # refused the night's first focus.
            recover(altair.fault_latched())
            raise SystemExit("Not started.")          # recover has said why, here and to the phone
        elif altair.fault_latched() and not altair.fault_latched().get("cleared_at"):
            # A fault a person has cleared is kept only until the sensor holds
            # its target (altair.ramp); it does not stop the next start.
            raise SystemExit(f"Not started: the cooler failed safe ({altair.fault_latched().get('reason')}). "
                             "./ty keeper start --after-fault cools it again, its cause found first (--because).")
        began = time.time()
        try:
            start()
        finally:        # a fault while the camera was still opening raises
            fault = altair.fault_latched()
            if fault and not fault.get("cleared_at") and float(fault.get("at") or 0) >= began:
                recover(fault)
            else:
                recovery_is("cancelled")        # stopped, or never opened, before it was cold again
    elif args.action == "status":
        import host
        import records
        answer = ask(("status",), quiet=True)
        state = records.read(STATE, {}) if STATE.exists() else {}
        if answer is None and state and host.alive(state.get("pid")):
            # Alive but not answering: the warm-up holds it (its log says how far).
            print("The camera keeper: running but not answering (warming up, or a long camera call)")
        else:
            print("The camera keeper: " + words(answer))
    elif args.action == "release":
        stop(release=True, wait=60)
    elif args.action == "cancel":
        cancel()
    elif args.action == "reset":
        import cameralock
        if running() or recovering() or cameralock.holder():
            raise SystemExit("Not reset: a program has the camera.")
        if not reset():
            raise SystemExit("The camera was not reset.")
    else:
        why = (obsolete(args.of, args.after_job) if args.of or args.after_job else None if args.now
               else in_use() or (None if args.session_goes_on else cold_owed()))
        if why:
            raise SystemExit(f"The camera is left cold: {why}. ./ty keeper stop --now \"WHY\" ends the session all the same: "
                             "the person asked for it, or the kit must come in.")
        if args.now:
            print(f"Ended now: {args.now}")
        stop(over=not args.session_goes_on)


if __name__ == "__main__":
    main()
