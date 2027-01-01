"""The telescope camera through Altair's own library, with no INDI server.

    with AltairCamera(gain=300) as cam:
        data, header = cam.frame(2.0)      # raw 12-bit Bayer mosaic, or plain grey from a mono camera

camera.Camera hands out one of these when config.toml says
[camera] backend = "altair", which is the default on Windows, where INDI does
not run. It gives its callers what the INDI route gives them and nothing else
changes above it.

The library and its Python wrapper belong to Altair and are not part of this
project. Put altaircam.py, and on Windows the 64-bit altaircam.dll beside it,
in vendor/altair/. On Windows the camera's driver comes with AltairCapture.
"""
import ctypes
import json
import os
import struct
import sys
import threading
import time
from collections import deque
from datetime import datetime, timezone

import numpy as np
from astropy.io import fits

import config
import host
from indi import IndiError as CameraError   # one error for both routes
from interface import Refusal

ROOT = config.ROOT
VENDOR = ROOT / "vendor" / "altair"
SETTINGS = config.hardware()
WHITE = 2 ** SETTINGS["camera"]["bit_depth"] - 1  # brightest raw value
FLUSH_BOTH = 3      # ALTAIRCAM_OPTION_FLUSH: 1 the camera's memory, 2 the library's, 3 both
USB3_ON_USB2 = 0x100   # ALTAIRCAM_FLAG_USB30_OVER_USB20
USB3 = 0x40            # ALTAIRCAM_FLAG_USB30
FAN = 0x10000          # ALTAIRCAM_FLAG_FAN
MONO = 0x10            # ALTAIRCAM_FLAG_MONO: no colour filters on the sensor (the 183M)
TEC = 0x80             # ALTAIRCAM_FLAG_TEC: a cooler with a target temperature
# The cooler (docs/mono-upgrade.md, item 2), on a camera with a TEC only.
ON_TARGET = 0.5        # °C: a frame further than this from the target is kept but flagged (TY_ONTGT)
TEC_READY = ON_TARGET  # °C: a run keeps no frames until the sensor is this close to its target; the same
#                        as ON_TARGET, since the stack leaves out frames further off (4 November 2026: at
#                        1.0 °C, 6 of the Pacman's 31 frames were taken at -4.0 to -4.5 °C and thrown away)
COOL_WAIT_S = 900      # the longest a run waits for the sensor to get there, after the ramp's own time
# Cooling slowly, from the camera's owner (years with it): never below -5 °C,
# where this sensor gains nothing, and down a step at a time, never one jump,
# or the sensor's window can frost: 0.5 °C every 30 s, 1 °C a minute, so
# about 20 minutes from a sensor at 15 °C to -5 °C.
TEC_LOWEST = -5.0
TEST_LOWEST = -10.0    # only darktest.py --colder, on the owner's word (24 November 2026); nothing else
RAMP_STEP_C, RAMP_EVERY_S = 0.5, 30.0
RAMP_LEAD_C = 2.0      # the set point never runs more than this below the sensor (10 November 2026)
COOL_POLL_S = 5.0
COOLER_REST_S = 30.0   # a cooler already running by itself is left off this long before ours starts it
POWER_GONE_S = 15.0    # the cooler drawing nothing this long, with the air warmer than its target: no 12 V
POWER_SETTLE_S = 60.0  # ...judged only once the cooler has been on this long (19 November 2026)
LET_GO_ABOVE_C = (10.0, 5.0, 2.0)    # the target this far above a warm sensor while the cooler's kept power is let go: nearer
                       # by stages, as far above it reads nothing with 11 % still kept (30 December 2026)
LET_GO_DIP_C = 1.5     # each spell of that ended this far down
LET_GO_IDLE_S = 5.0    # this long at nothing, at each: let go (the camera takes 2 to 3 s to show its power)
LET_GO_LIMIT_S = 900.0
RUNAWAY_BELOW_C = 5.0  # the sensor this far below the set point twice running: a runaway (19 November 2026)
RUNAWAY_POWER = 0.5    # ...with the cooler at this share of its power or more
NO_POWER_MARGIN_C = 1.0  # the sensor this far above its set point before nothing drawn counts (3 December 2026)
POWER_NEEDED_C = 3.0   # the air this much warmer than the set point: the cooler must always be drawing something
UNREAD_S = 30.0        # no temperature reading this long with the cooler on: it fails safe
FULL_POWER = 0.95      # a share of the cooler's most voltage taken as all it has
STUCK_S = 180          # at full power this long with the sensor no colder: it cannot reach the target
NO_POWER_S = 120.0     # the cooler at 0 % this long while the sensor is well above its set point: no 12 V
NO_POWER_ABOVE_C = 2.0
WARM_STEP_C, WARM_EVERY_S, WARM_STEPS_MOST = 3.0, 60.0, 15   # the warm-up at the end of a run
WARM_STILL_C, WARM_STILL_LOOKS = 0.3, 2      # the cooler drawing nothing and the sensor up by less than this, so many steps running: done
WARM_MOST_S = 600      # the longest the warm-up takes, however it ends: then the cooler goes off regardless
AMBIENT_FILE = "cache/sensor_ambient.json"   # under config.DATA: the sensor's temperature before cooling
COLD_MEMORY_S = 1800   # a camera closed cold this recently reads cold as it opens: the kept figure is used
BUFFER = 0x1000000     # ALTAIRCAM_FLAG_BUFFER: a frame buffer of some size in the camera
DDR = 0x2000000        # ALTAIRCAM_FLAG_DDR: one big enough for a whole frame
# Settings that could stop long frames while short ones arrive: a low-power
# mode the camera enters above a set exposure, and the library's own
# give-ups when no packet or no frame comes in time (0: off).
WATCHED = (("low_power", "LOW_POWERCONSUMPTION"), ("low_power_above_ms", "LOW_POWER_EXPOTIME"),
           ("no_packet_timeout_ms", "NOPACKET_TIMEOUT"), ("no_frame_timeout_ms", "NOFRAME_TIMEOUT"),
           # A cooler that draws nothing (1 January 2027): whether its 12 V is there is not said by any light but the TEC's
           ("power_mw", "POWER"), ("cooler_on", "TEC"), ("cooler_target_tenths_c", "TECTARGET"), ("cooler_tenths_v", "TEC_VOLTAGE"),
           ("cooler_most_tenths_v", "TEC_VOLTAGE_MAX"), ("fan", "FAN"))


def wait_for(seconds):
    """Longest wait for a frame. Measured through the SDK: a 16 s frame
    comes back after about 20.5 s, and speed 0 in the fault gathers for
    1.27 times the time asked (docs/camera-fault.md), so 10 s more than
    half again the exposure is ample. It was the INDI route's 12 + 6 x
    the exposure, 108 s for 16 s: on 1 November 2026 a jam took about seven
    minutes over four tries to be said, while the person waited outside."""
    return 10 + 1.5 * seconds


def sdk():
    """Altair's Python wrapper, from vendor/altair/."""
    if "altaircam" not in sys.modules:
        if not (VENDOR / "altaircam.py").exists():
            raise Refusal("CAMERA_NOT_CONNECTED",
                          f"Altair's SDK is not installed: put altaircam.py"
                          f"{' and the 64-bit altaircam.dll' if host.WINDOWS else ''} from the "
                          f"SDK zip in {VENDOR}.")
        sys.path.insert(0, str(VENDOR))
    import altaircam
    return altaircam


def cameras(lib):
    """The cameras plugged in, as the library lists them."""
    return list(lib.Altaircam.EnumV2())


def _serial(lib, device):
    """A camera's serial number, which needs it opened for a moment."""
    handle = lib.Altaircam.Open(device.id)
    if handle is None:
        return ""
    try:
        return handle.SerialNumber()
    finally:
        handle.Close()


REPLUG_WAIT = 15.0        # seconds for the camera to come back after the library's replug


def replug(lib, device, wait=REPLUG_WAIT, sleep=time.sleep):
    """The library's replug: the camera dropped from USB and found again, as
    if its lead were pulled and pushed back. On 30 October 2026, behind a
    hub, a lost frame left the camera refusing its first setting (0x8000ffff)
    at every speed, until it was replugged. True once a camera is back."""
    try:
        if lib.Altaircam.Replug(device.id) <= 0:
            return False
    except (AttributeError, lib.HRESULTException):
        return False
    end = time.monotonic() + wait
    while time.monotonic() < end:
        if cameras(lib):
            return True
        sleep(0.5)
    return False


def choose(lib, wanted=None, profile=None):
    """The one camera to use. None plugged in is a refusal; so are several,
    unless config.toml names one by its serial number, or `profile` (a
    camera profile asked for by --camera or [imaging] camera) matches just
    one of them. Never the first of several: the wrong camera would give
    frames that look plausible."""
    found = cameras(lib)
    if not found:
        raise Refusal("CAMERA_NOT_CONNECTED", "No camera found. Is it plugged in?" + (
            " On Windows its driver comes with AltairCapture: install that, check the "
            "camera shows a picture in it, then close it." if host.WINDOWS else ""))
    if len(found) == 1 and not wanted:
        return found[0]
    serials = {device.id: _serial(lib, device) for device in found}
    if wanted:
        for device in found:
            if serials[device.id] == wanted:
                return device
    listed = "; ".join(f"{d.displayname} (serial {serials[d.id] or 'unreadable'})" for d in found)
    if wanted:
        raise Refusal("CAMERA_NOT_CONNECTED",
                      f"No camera has the serial number {wanted} named in config.toml. Found: {listed}.")
    if profile and "cameras" in SETTINGS:
        fits_it = [d for d in found if config.match_camera(d.displayname, serials[d.id], SETTINGS) == profile]
        if len(fits_it) == 1:
            return fits_it[0]
        raise Refusal("CAMERA_NOT_CONNECTED",
                      f"The {profile} profile was asked for, and {'none' if not fits_it else 'more than one'} "
                      f"of the cameras plugged in matches it: {listed}.")
    raise Refusal("CAMERA_NOT_CONNECTED",
                  f"{len(found)} cameras are plugged in: {listed}. Name the one to use with "
                  + ("--camera NAME (ty --camera 183m ...) or camera = \"NAME\" under [imaging], or "
                     if "cameras" in SETTINGS else "")
                  + "serial = \"...\" under [camera] in config.toml.")


def matched_profile(device, serial):
    """The camera profile the opened camera is (config.match_camera), with
    what to do about it: (name, profile settings). Refused, never guessed,
    when it matches no profile, or is not the camera asked for. A camera
    other than the one this command started with is remembered for the
    next command and refused for this one, whose figures (focal length,
    darks, focus) were worked out for the other."""
    using = SETTINGS["camera"]
    if "cameras" not in SETTINGS:          # settings made by hand: one camera, as it was
        return using.get("name", config.LEGACY_CAMERA), using
    found = config.match_camera(device.displayname, serial, SETTINGS)
    if found is None:
        raise Refusal("CAMERA_NOT_CONNECTED",
                      f"{device.displayname} (serial {serial or 'unreadable'}) is not a camera with a profile "
                      f"in config.toml, which has: {', '.join(sorted(SETTINGS['cameras']))}. Add a "
                      "[cameras.NAME] table for it (model = part of the name above).")
    if found != using["name"]:
        chosen = using.get("chosen_by", "default")
        if chosen in ("--camera", "setting"):
            raise Refusal("CAMERA_NOT_CONNECTED",
                          f"The {using['name']} was asked for (by {'--camera' if chosen == '--camera' else '[imaging] camera'}), "
                          f"but the camera plugged in is {device.displayname}, the {found}.")
        remember(found)
        raise Refusal("CAMERA_NOT_CONNECTED",
                      f"The {found} is plugged in, not the {using['name']} this command started with. The {found} "
                      "is remembered now: run the command again.")
    if len(SETTINGS["cameras"]) > 1:
        remember(found)
    return found, using


def remember(name):
    """Keep which profile the camera Altair's library opened matched, for the
    commands that run before it opens (config.remembered_camera)."""
    if config.remembered_camera() == name:
        return
    import records
    records.write(config.DATA / config.REMEMBERED_CAMERA, {"camera": name, "when": time.time()})


def _terminated(signum, frame):
    raise KeyboardInterrupt(f"stopped by signal {signum}")


def stop_on_terminate():
    """A plain kill (SIGTERM) ends a command the way Ctrl-C does, so the
    camera is closed and the mount stopped on the way out. Without this a
    kill ends Python at once and nothing is tidied up. Only from the main
    thread, and never over a handler the command set itself."""
    import signal
    if threading.current_thread() is not threading.main_thread() or not hasattr(signal, "SIGTERM"):
        return
    if signal.getsignal(signal.SIGTERM) in (signal.SIG_DFL, None):
        signal.signal(signal.SIGTERM, _terminated)


def owns_cooling():
    """Whether this process may start the cooler as it opens the camera: the
    keeper, or any run where the keeper cannot hold this camera."""
    import keeper
    return bool(os.environ.get("TY_KEEPER")) or not keeper.supported()


def ambient_before(now, clock=time.time):
    """What the warm-up brings the sensor back to, as a camera opens reading
    `now`. 4 November 2026: every re-centre and dither opens the camera
    afresh, so each opening read the already-cold sensor as where it began,
    and a run's warm-up would have had nothing to do and cut the cooler off
    at -5 °C. A camera closed cold within COLD_MEMORY_S keeps the figure kept
    when its cooling began (the warmer of the two); otherwise its own reading
    is the truth (an old figure from a warmer evening is not)."""
    import records
    kept = records.read(config.DATA / AMBIENT_FILE, empty={}) or {}
    ambient, cold_at = kept.get("ambient"), kept.get("cold_at")
    if (ambient is not None and cold_at is not None and clock() - float(cold_at) < COLD_MEMORY_S
            and (now is None or now < float(ambient))):
        return float(ambient)
    return now


def keep_ambient(ambient, clock=time.time):
    """The sensor's temperature before cooling, and that it is cold now."""
    if ambient is None:
        return
    import records
    try:
        records.write(config.DATA / AMBIENT_FILE, {"ambient": float(ambient), "cold_at": clock()})
    except OSError:
        pass   # the warm-up still has this run's own figure


FAULT_FILE = "cache/cooler-fault.json"
FAULT_REST_S = 600     # closed this long after a cooler fault before it may be opened again


NO_POWER, RUNAWAY, CHANGED, UNREAD, OTHER = "no_power", "runaway", "changed", "unread", "other"   # a fault's kind
UNBIDDEN = "unbidden"      # a cooler a driver says is on though nobody asked, and will not turn off


OPENING_S, OPENING_EVERY_S = 10.0, 0.5     # how long a camera just opened is given to say its real temperature

# Every kind is tried once by itself (keeper.mend), and only after seen_off() has found the cooler off: what stands between
# a fault and the next cooling is that look, never somebody's word, which says nothing about the cooler (docs/agents/safety.md,
# "When something fails", 1 January 2027). What repeats is shut for longer (keeper.clear), by this log of them.
FAULTS_LOG = "cooler-faults.jsonl"     # beside FAULT_FILE, wherever a pretend camera keeps that
REPEAT_S = 12 * 3600       # faults this close together are one trouble


def _log_fault(entry):
    path = (config.DATA / FAULT_FILE).with_name(FAULTS_LOG)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
    except OSError:
        pass            # the fault itself is kept apart (FAULT_FILE)


def faults_lately(clock=lambda: time.time()):
    """When each cooler fault of the last REPEAT_S was, the one kept now included, those shown to be none left out."""
    try:
        lines = (config.DATA / FAULT_FILE).with_name(FAULTS_LOG).read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = []
    found, none = set(), set()
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue        # a line cut short
        if "latched" in entry:
            found.add(entry["latched"])
        elif "not_a_fault" in entry:
            none.add(entry["not_a_fault"])
    kept = fault_latched() or {}
    if kept.get("at") and not kept.get("cleared_at"):
        found.add(kept["at"])
    return sorted(at for at in found - none if clock() - at < REPEAT_S)


def not_a_fault(fault, why, clock=lambda: time.time()):
    """The kept fault marked cleared as none at all (a check stopped on purpose, the kit unplugged for the rain), and not counted."""
    import records
    records.write(config.DATA / FAULT_FILE, {**fault, "cleared_at": clock()})
    _log_fault({"not_a_fault": fault.get("at"), "why": why, "t": clock()})


def latch_fault(reason, clock=lambda: time.time(), kind=OTHER):
    """Keep that the cooler failed safe, so no command cools the camera
    again until it is cleared: by the keeper's one try (keeper.recover), or
    by ./ty keeper clear, both only once its cooler is seen to be off. The
    ten minutes' rest is from one night: 10 November 2026, opened again at
    once after a runaway it ran away again; closed for ten minutes after
    the first, it cooled and held -5 °C all evening. Time alone is not
    proof it has cleared, so the next cooling is watched by obeying()."""
    import records
    at = clock()
    _log_fault({"latched": at, "reason": reason, "kind": kind})
    try:
        records.write(config.DATA / FAULT_FILE, {"reason": reason, "kind": kind, "at": at, "cleared_at": None})
        return True
    except OSError:
        return False        # said in the fail-safe's error: never taken as kept


def fault_latched():
    """The cooler fault kept by latch_fault(), or None."""
    import records
    return records.read(config.DATA / FAULT_FILE, empty=None) or None


OFF_EVERY_S, OFF_LOOKS, OFF_FALL_C = 2.0, 15, 2.0     # seen_off(): its looks, and the most the sensor may fall in them


def seen_off(sleep=time.sleep, opened=None):
    """Why a closed camera's cooler is NOT known to be off, or None: the camera
    opened by the maker's own library with the cooler told off, left
    COOLER_REST_S, then every look has the sensor read, no power drawn, and no
    fall. What a cooling after a fault waits on, rather than on time or a word."""
    was = os.environ.get("TY_COOLER_OFF")
    os.environ["TY_COOLER_OFF"] = "1"
    try:
        with (opened or AltairCamera)() as cam:
            sleep(COOLER_REST_S)
            looks = []
            for _ in range(OFF_LOOKS):
                sleep(OFF_EVERY_S)
                looks.append((cam.temperature(), cam.tec_power()))
    except (Exception, Refusal) as problem:     # noqa: BLE001 - a camera that cannot be looked at is not known to be off
        return f"it could not be looked at ({problem})"
    finally:
        if was is None:
            os.environ.pop("TY_COOLER_OFF", None)
        else:
            os.environ["TY_COOLER_OFF"] = was
    if any(degrees is None for degrees, _ in looks):
        return "its sensor is not read every time"
    if any(power is None for _, power in looks):
        return "its cooler does not say what it draws"
    if most := max(power[0] for _, power in looks):
        return f"its cooler draws {most:g} V though told to be off"
    if (fell := looks[0][0] - min(degrees for degrees, _ in looks)) > OFF_FALL_C:
        return f"its sensor fell {fell:.1f} °C with the cooler told to be off"
    return None


def still_resting(fault, clock=lambda: time.time()):
    """Why a fault may not be cleared yet, or None: FAULT_REST_S with the camera closed."""
    waited = clock() - float(fault.get("at") or 0)
    # A fault where the cooler drew nothing left nothing to rest from: no
    # rest (the user's go, 19 November 2026). A runaway, or any other, rests.
    # A fault kept before the kinds were (19 November) is read by its words.
    drew_nothing = fault.get("kind") == NO_POWER or (
        "kind" not in fault and "has drawn nothing" in str(fault.get("reason") or ""))
    if waited < FAULT_REST_S and not drew_nothing:
        return (f"the cooler failed safe {waited / 60:.0f} min ago ({fault.get('reason')}); leave the "
                f"camera closed {FAULT_REST_S / 60:.0f} minutes in all")
    return None


STAND_EVERY_S, STAND_LOOKS, STAND_MOST_S = 30.0, 4, 600     # stands_still(): its looks, and the longest it goes on


def stands_still(read, say=print, sleep=time.sleep):
    """Whether the sensor, its cooler seen to be off, has come to the air's temperature: `read` every STAND_EVERY_S until it
    has changed by less than WARM_STILL_C over STAND_LOOKS of them. What ends a warm-up where no power is said, as Ekos's
    passive one does (cooler off, then the sensor watched for 10 minutes at most). False: still changing at the end, falling
    with the cooler off, or not read: none of those is known to be warm."""
    looks = []
    for _ in range(int(STAND_MOST_S / STAND_EVERY_S) + 1):
        try:
            now = read()
        except Exception:       # noqa: BLE001 - not read is not known
            now = None
        if now is None:
            say("camera: the cooler is off, but the sensor is not read: how warm it is is not known")
            return False
        looks.append(now)
        if looks[0] - now > OFF_FALL_C:
            say(f"camera: the sensor FELL from {looks[0]:.1f} to {now:.1f} °C with the cooler off")
            return False
        if len(looks) > STAND_LOOKS and abs(now - looks[-1 - STAND_LOOKS]) < WARM_STILL_C:
            say(f"camera: the cooler is off and the sensor stands still at {now:.1f} °C: warm")
            return True
        sleep(STAND_EVERY_S)
    say(f"camera: the cooler is off; the sensor is still changing at {looks[-1]:.1f} °C after {STAND_MOST_S / 60:.0f} min")
    return False


def clear_fault(clock=lambda: time.time(), because=None):
    """Cooling allowed again after a fault, watched: refused within FAULT_REST_S. Only for keeper.mend and keeper.clear,
    which look first that the cooler is off."""
    fault = fault_latched()
    if not fault:
        return None
    if resting := still_resting(fault, clock):
        raise CameraError(resting)
    # Kept, marked cleared: cool() may start again, and the fault goes only
    # once the cooler has held its target (ramp()), so a reopening that
    # fails leaves it in place.
    import records
    records.write(config.DATA / FAULT_FILE, {**fault, "cleared_at": clock()})
    _log_fault({"cleared": fault.get("at"), "because": because, "t": clock()})
    return fault


def came_early(early, speed):
    """What a lost frame's message says of frames that came back too soon, and what has kept them (docs/camera-fault.md)."""
    if not early:
        return ""
    return f"; one came back after {early[0]:g} s, too soon to be it" + (
        ". The slowest readout has kept such frames: readout_speed = 0 under [camera] in config.toml, then "
        "./ty camera_test --timing" if speed else "")


class AltairCamera:
    def __init__(self, gain=300):
        self.gain = gain
        self.lib = sdk()
        self.handle = None
        # What the library's own thread tells us, and what we are waiting for.
        self._changed = threading.Condition()
        self._waiting = False     # an exposure has been triggered and not yet collected
        self._ready = 0           # frames that have arrived for it and not been pulled
        self._failure = None      # or the camera said why it will not
        self._shifted = None      # whether the 12 bits arrive at the top of the 16, once certain
        self.exposures = 0        # how many have been triggered
        self.binning = 1          # what the frames now arriving are binned by
        self.refuses_binning = False     # asked once and it failed: not asked again
        self.probed = False       # camera_probe.py has run on this camera (once is enough)
        self._forget_clock()
        # One command at a time, and a second one told which (cameralock.py).
        from cameralock import CameraLock
        self.lock = CameraLock()
        stop_on_terminate()
        try:
            self._open()
        except BaseException:
            self.lock.release()
            raise

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
        self.lock.release()

    # --- opening and closing ---------------------------------------------------

    def _forget_clock(self):
        self.clock = None             # True once the camera's frame stamps have proved usable
        self._last = None             # (stamp, arrival) of the last good frame
        self._offsets = deque(maxlen=20)   # arrival minus stamp, for recent good frames

    def _open(self, replugged=False):
        lib, camera = self.lib, SETTINGS["camera"]
        asked = camera.get("name") if camera.get("chosen_by") in ("--camera", "setting") else None
        device = choose(lib, camera.get("serial"), asked)
        self.name = device.displayname
        handle = lib.Altaircam.Open(device.id)
        if handle is None:
            raise Refusal("CAMERA_NOT_CONNECTED",
                          f"{self.name} would not open. Only one program can use the camera: "
                          "close AltairCapture, SharpCap or anything else that has it.")
        self.handle = handle
        try:
            serial = handle.SerialNumber()
        except Exception:
            serial = ""
        try:
            self.profile_name, self.profile = matched_profile(device, serial)
        except Refusal:
            self.close()
            raise
        self.base_profile = self.profile
        self.profile = camera = {**self.profile, **getattr(self, "asked", {})}     # a reopening keeps what a job asked for
        try:
            handle.put_AutoExpoEnable(0)
            handle.put_Option(lib.ALTAIRCAM_OPTION_RAW, 1)        # only settable before starting
            # The sensor's full depth, not its 8-bit mode. Each value still
            # arrives in a 16-bit number, whatever the depth.
            handle.put_Option(lib.ALTAIRCAM_OPTION_BITDEPTH, 1)
            handle.put_eSize(0)                                   # the first size listed is the full sensor
            handle.put_Option(lib.ALTAIRCAM_OPTION_BINNING, 1)
            self.binning = 1
            if camera.get("readout_speed") is not None:
                handle.put_Speed(int(camera["readout_speed"]))
            # Ultra Low Noise only when asked ([camera] low_noise = true): Altair's own article says it is for
            # scientific imaging, slower and heavier on USB, and not recommended for amateur rigs (12 December
            # 2026); this rig's USB has stalled the camera before (docs/agents/owner-rig.md).
            if camera.get("low_noise", False) and hasattr(lib, "ALTAIRCAM_OPTION_LOW_NOISE"):
                try:
                    handle.put_Option(lib.ALTAIRCAM_OPTION_LOW_NOISE, 1)
                except Exception:
                    pass   # a camera without the mode refuses it; nothing else changes
            # The black level and fan from this camera's settings, every time it
            # opens: the camera does not keep them (4 November 2026: the 183M's
            # offset of 80 was not in its darks, which sat at the default 17).
            if camera.get("offset") is not None:
                handle.put_Option(lib.ALTAIRCAM_OPTION_BLACKLEVEL, int(camera["offset"]))
            if camera.get("fan") in ("on", "off") and hasattr(lib, "ALTAIRCAM_OPTION_FAN"):
                handle.put_Option(lib.ALTAIRCAM_OPTION_FAN, -1 if camera["fan"] == "on" else 0)
                # Set is not the same as on: read it back where the camera says.
                try:
                    running = handle.get_Option(lib.ALTAIRCAM_OPTION_FAN)
                except Exception:
                    running = None
                if running is not None and (running != 0) != (camera["fan"] == "on"):
                    print(f"camera: the fan was set {camera['fan']} and reads back {running}",
                          file=sys.stderr, flush=True)
            handle.put_Option(lib.ALTAIRCAM_OPTION_TRIGGER, 1)    # one exposure per request
            self.width, self.height = self._size()
            fourcc, self.bits = handle.get_RawFormat()
            self.pattern = struct.pack("<I", fourcc).decode("ascii", "replace")
            # A mono sensor's raw format is "YYYY" and its model says MONO:
            # its frames have no colour pattern and carry no BAYERPAT.
            self.flags = int(getattr(getattr(device, "model", None), "flag", 0) or 0)
            self.mono = self.pattern.upper() == "YYYY" or bool(self.flags & MONO)
            # A camera opened again to recover a lost frame keeps any cooling
            # already under way (set from config, or by cool() as a test does):
            # 4 November 2026, a reopen mid-test left no target, so the warm-up
            # had nothing to do and the cooler went off cold.
            # Only the keeper starts the cooler (docs/camera-session.md): a camera opened for
            # a look used to start it and cut it at closing, with no warm-up.
            cooling = self.target if getattr(self, "target", None) is not None else (
                camera.get("tec_target") if owns_cooling() else None)
            if os.environ.get("TY_COOLER_OFF"):
                # Opened only to watch (camera_test.py --watch-cooler): the
                # cooler is held off, whatever the settings say.
                cooling = None
                option = getattr(lib, "ALTAIRCAM_OPTION_TEC", None)
                if option is not None and self.flags & TEC:
                    try:
                        handle.put_Option(option, 0)
                    except Exception as problem:
                        # Opened all the same: who asked is watching it, and alarms if it cools.
                        print(f"camera: the cooler would not be told to stay off ({_reason(problem)})",
                              file=sys.stderr, flush=True)
            self.target = None
            if not hasattr(self, "ambient"):
                # Before the cooler starts, the first time only (not when opened
                # again after a jam): what warm_up() brings the sensor back to.
                self.ambient = ambient_before(self.temperature())
            if cooling is not None and self.flags & TEC:
                # A cooler that will not take its target, or a sensor whose
                # temperature cannot be read back, stops here: frames at a
                # temperature nobody knows match no dark (docs/calibration.md).
                try:
                    self.cool(cooling)
                except lib.HRESULTException as problem:
                    self.close()
                    raise CameraError(f"the cooler would not be set to {float(cooling):g} °C: "
                                      f"{_reason(problem)}. No frames are kept at a temperature no dark matches.")
                except CameraError:
                    self.close()
                    raise
            elif self.flags & TEC and not os.environ.get("TY_COOLER_OFF"):
                # Opened for a look, with nobody to cool it: the camera turns its cooler on by itself as it opens, and a warm
                # sensor fell 11 °C in a minute during the dark before camera_test.py's cooling (1 January 2027).
                try:
                    self._stop_chasing(rest=False)
                except CameraError:
                    self.close()
                    raise
            handle.put_ExpoAGain(self.gain)
            # The library keeps only a pointer to the callback. Holding it on
            # this object keeps it alive for as long as the camera can call it.
            self._callback = self._event
            handle.StartPullModeWithCallback(self._callback, self)
        except lib.HRESULTException as problem:
            self.close()
            if not replugged and replug(lib, device):
                return self._open(replugged=True)
            raise CameraError(f"the camera would not be set up: {_reason(problem)}"
                              + (" (even after a replug by the library)" if replugged else ""))

    def _size(self):
        """(width, height) of the frames the camera will now send. With
        binning on, that is the library's "final" size, not the sensor's."""
        return getattr(self.handle, "get_FinalSize", self.handle.get_Size)()

    def use(self, profile):
        """Set the camera up for what its frames are for (a name in
        camera.PROFILES) and return the binning now in effect. A camera that
        will not bin stays on the full sensor and the answer is 1."""
        from camerainfo import PROFILES
        lib, handle, wanted = self.lib, self.handle, PROFILES[profile]
        if wanted == self.binning or (wanted > 1 and self.refuses_binning):
            return self.binning
        try:
            # The frame's size changes, so the stream is stopped around it.
            handle.Stop()
            handle.put_Option(lib.ALTAIRCAM_OPTION_BINNING, wanted)   # 2: each 2x2 block added up
            size = self._size()
            if wanted > 1 and size == (self.width, self.height):
                raise CameraError("the frame's size did not change")
            self.width, self.height = size
            self.binning = wanted
            handle.StartPullModeWithCallback(self._callback, self)
        except (CameraError, lib.HRESULTException):
            self.refuses_binning = True
            self.close()
            self._open()      # on the full sensor, as it always was
        return self.binning

    def _cycles_power(self):
        return bool(SETTINGS["camera"].get("power_cycle_on_jam")) and not host.WINDOWS

    def _power_cycle(self):
        """Cut the closed camera's power at the hub and give it back. True
        once it is on USB again; False when that is not set up or not
        possible, said, so the caller opens it again as before. Only with a
        hub that switches its ports' power: the owner's rig has had none
        since 1 November 2026 (docs/agents/owner-rig.md)."""
        if not self._cycles_power():
            return False
        import usbpower
        say = lambda line: print(f"camera: {line}", file=sys.stderr, flush=True)
        try:
            return usbpower.cycle(say=say)["back"]
        except usbpower.PowerError as problem:
            say(f"could not cut its power: {problem}")
            return False

    def close(self):
        handle, self.handle = self.handle, None
        if handle is None:
            return
        if getattr(self, "target", None) is not None:
            keep_ambient(getattr(self, "ambient", None))   # closed cold: the next opening is told
        for step in (lambda: handle.Trigger(0), handle.Stop, handle.Close):
            try:
                step()
            except Exception:
                pass   # it is being closed whatever it says

    def settings(self, fan=None, offset=None, speed=None):
        """As camera.Camera.settings: the fan ("on" or "off"), the black
        level and the readout speed; None leaves each as it is. 23 October
        2026: 2 s frames arrived at speeds 0 and 1 and never at 2."""
        lib, handle = self.lib, self.handle
        if speed is not None:
            handle.put_Speed(int(speed))
        if fan in ("on", "off"):
            handle.put_Option(lib.ALTAIRCAM_OPTION_FAN, -1 if fan == "on" else 0)   # -1: its usual speed
        if offset is not None:
            handle.put_Option(lib.ALTAIRCAM_OPTION_BLACKLEVEL, int(offset))

    def take(self, **asked):
        """The settings a job asked the keeper for (offset, readout_speed,
        tec_target, and darktest.py's own floor, `lowest`) in place of
        config.toml's; none asked puts those back. The temperature goes there
        by ramp(), up or down, the cooler never turned off."""
        wanted = {**self.base_profile, **asked}
        lowest, target = asked.get("lowest", TEC_LOWEST), float(wanted["tec_target"])
        if target < lowest:
            raise CameraError(f"a cooler target of {target:g} °C is below {lowest:g} °C, the lowest this sensor is set to")
        if self.target is None:
            raise CameraError("the camera is not being cooled, so it cannot be taken to another temperature")
        self.settings(offset=wanted.get("offset"), speed=wanted.get("readout_speed"))
        self.asked, self.profile, self.lowest = dict(asked), wanted, lowest
        if target != self.target:
            self.target, self.held_since = target, None

    def cool(self, degrees, clock=time.monotonic):
        """Turn the cooler on and start the slow way down to the sensor's
        target, in °C: never one jump, which can frost the sensor's window
        (the camera's owner, who has used it for years). The set point starts
        RAMP_STEP_C below the sensor's own temperature now and ramp() takes
        it down a step every RAMP_EVERY_S (1 °C a minute, so about 20 minutes
        from a warm sensor); a camera opened again with its sensor already
        near the target (a re-centre, a jam) gets there in a step or two, not
        a fresh 20 minutes. Never below TEC_LOWEST. Nothing on a camera
        without a cooler (the 183C), so one config.toml suits both."""
        if not self.flags & TEC:
            return False
        fault = fault_latched()
        if fault and not fault.get("cleared_at"):
            # Every command that cools the camera comes through here, so none
            # can start the cooler again after a fault until it is cleared, its cooler seen to be off.
            raise CameraError(f"the cooler failed safe ({fault.get('reason')}): not cooled again until "
                              "./ty keeper start --after-fault")
        degrees = float(degrees)
        lowest = getattr(self, "lowest", TEC_LOWEST)    # raised only by darktest.py --colder, on its own camera
        if degrees < lowest:
            raise CameraError(f"a cooler target of {degrees:g} °C is below {lowest:g} °C, the lowest this "
                              "sensor is ever set to (no gain below it): set tec_target to -5 or warmer")
        lib, handle = self.lib, self.handle
        option = getattr(lib, "ALTAIRCAM_OPTION_TEC", None)
        # The target is the sensor's own temperature before the cooler goes on:
        # the camera holds one of its own (the last it was given, or perhaps
        # the model's default once its power has been cut) and may chase that
        # first. 20 December 2026: the first start after a power cut fell
        # 11 °C in a minute; the next, after a warm-up, did not.
        cold = self._stop_chasing()
        self._preset(start := self._true_temperature())
        # Cold and at tonight's target: handed over, its power the right one.
        # Colder than the camera's own 10 °C may only be a winter night.
        if option is not None and not (cold and start <= degrees + RAMP_LEAD_C):
            self._let_power_go(start)
        if option is not None:
            handle.put_Option(option, 1)
        self.cooler_on_at = clock()
        now = self.temperature()
        if now is None:
            raise CameraError("the cooler is on but the sensor's temperature cannot be read, so no dark could be "
                              "matched to the frames")
        if getattr(self, "ambient", None) is None or now > self.ambient:
            # The camera may not say its temperature the moment it opens: then
            # the sensor's temperature as cooling starts is what warm_up()
            # brings it back to (4 November 2026: with none, the warm-up was
            # skipped and the cooler went off at -0.7 °C). It may also say a
            # false 0.0 °C as it opens: the same night the sensor read 9.9 °C
            # as cooling began, and the warm-up stopped at 0.0 °C. The warmer
            # reading is the sensor's own; a reopen while cold reads colder
            # and keeps the first.
            self.ambient = now
        keep_ambient(self.ambient)
        level = degrees if now - degrees <= RAMP_STEP_C else now - RAMP_STEP_C
        self._set_point(level)
        self.target, self.level, self._stepped = degrees, level, clock()
        self.held_since = None
        return True

    def _stop_chasing(self, sleep=time.sleep, rest=True):
        """The cooler off, and seen to draw nothing, where the camera has it on
        by itself and far from the target it holds. After a power cut the 183M
        runs for its own 10 °C from the moment it is opened: 29 December 2026,
        21 % within two seconds, and a target given while it ran did not stop
        the fall (21.2 to 13.2 °C with the set point at 20.3). Only a sensor
        warmer than the held target can plunge: one handed over cold is left
        on, whatever is held, as the camera goes back to its own 10 °C each
        time it is opened (the same day: rested there, a sensor at -0.4 °C
        was at 8.9 before the cooler was on again). True for one of those.
        `rest` False: a camera opened for a look waits for nothing; the rest is taken if it is cooled after all."""
        on, held = (getattr(self.lib, f"ALTAIRCAM_OPTION_{name}", None) for name in ("TEC", "TECTARGET"))
        if on is None or held is None:
            return
        if not self.handle.get_Option(on):
            if rest and getattr(self, "rest_owed", False):
                self.rest_owed = False
                sleep(COOLER_REST_S)
            return
        warmest = self.handle.get_Option(held) / 10 + RAMP_LEAD_C
        now = self.temperature()
        if now and now <= warmest:      # a 0.0 may be false as it opens
            return True
        self.handle.put_Option(on, 0)
        if not now and (now := self._true_temperature(sleep)) is not None and now <= warmest:
            if not rest:
                self.handle.put_Option(on, 1)       # only looked at: left as it was found
            return True                 # cold after all: no rest, on again at once
        if not rest:
            self.rest_owed = True
            print("camera: the cooler was on by itself as the camera opened: turned off", file=sys.stderr, flush=True)
            return
        sleep(COOLER_REST_S)
        power = self.tec_power()
        if power and power[0]:
            raise CameraError(f"the cooler was already on as the camera opened and does not stop: it draws {power[0]:g} V "
                              f"{COOLER_REST_S:.0f} s after it was turned off")
        print("camera: the cooler was already on by itself as the camera opened: turned off first", file=sys.stderr, flush=True)

    def _let_power_go(self, start, sleep=time.sleep, clock=time.monotonic):
        """The power the camera kept from its last cooling brought to nothing
        before a warm sensor is cooled. Switched off cold, it starts again at
        its old power whatever its target, and neither time nor a USB power
        cut clears that (shown 30 December 2026,
        docs/development/cooler-plunge.md); run with the target above the
        sensor it lets go in under a minute, here in spells of LET_GO_DIP_C.
        A start with none kept takes LET_GO_IDLE_S for each stage. Raises, the cooler off,
        where a figure is missing or it does not let go."""
        on = self.lib.ALTAIRCAM_OPTION_TEC
        if self.tec_power() is None:        # a camera that never says its power: started as before
            return
        began, most, stages, now, level = clock(), 0.0, list(LET_GO_ABOVE_C), start, start

        def say(line):
            print(f"camera: {line}", file=sys.stderr, flush=True)

        def aim():
            self._set_point(min(now + stages[0], 35.0))
            return now
        try:
            while stages:
                aimed, level = aim(), max(level, now)      # each dip from the same level: they do not add up
                self.handle.put_Option(on, 1)
                idle, high = clock(), 0.0
                while stages and now >= level - LET_GO_DIP_C:
                    if clock() - began > LET_GO_LIMIT_S:
                        raise CameraError(f"the cooler's kept power was not let go in {LET_GO_LIMIT_S / 60:.0f} min")
                    sleep(0.5)
                    now, power = self.temperature(), self.tec_power()
                    if now is None or power is None:
                        raise CameraError("the cooler's kept power could not be let go: its temperature or power is not read")
                    if now < start - RUNAWAY_BELOW_C:
                        raise CameraError(f"the sensor fell to {now:.1f} °C as the cooler's kept power was let go")
                    most, high = max(most, power[0]), max(high, power[0])
                    if power[0] > 0.15:
                        idle = clock()
                    if clock() - idle >= LET_GO_IDLE_S:
                        stages.pop(0)
                        idle = clock()
                        aimed = aim() if stages else now
                    elif now > aimed + 0.5:     # it warms a degree or two by being open: the target stays above it
                        aimed = aim()
                if stages:
                    self.handle.put_Option(on, 0)
                    say(f"letting the cooler's kept power go: {high:g} V, the sensor at {now:.1f} °C")
                    rest = clock()
                    while clock() - rest < 60 and ((now := self.temperature()) is None or now < level - 0.5):
                        sleep(0.5)
                    now = level if now is None else now
        finally:
            self.handle.put_Option(on, 0)
        say(f"no power kept from the last cooling (at most {most:g} V seen, now none)" if most <= 0.15 else
            f"the power kept from the last cooling is let go: {most:g} V at most, {clock() - began:.0f} s")
        self._set_point(self._true_temperature(sleep))

    def _true_temperature(self, sleep=time.sleep):
        """The sensor's temperature once the camera says a real one: as it opens
        it may say none, or a false 0.0 °C (4 November, and 20 December 2026,
        when 0 °C was given as the sensor's own target at 22.8). Two readings
        alike and not 0.0; a 0.0 that lasts OPENING_S is taken as true."""
        last = None
        for _ in range(int(OPENING_S / OPENING_EVERY_S)):
            now = self.temperature()
            if now and last is not None and abs(now - last) <= RAMP_STEP_C:
                return now
            last = now
            sleep(OPENING_EVERY_S)
        return last

    def _preset(self, degrees):
        """Give the camera `degrees`, the sensor's own temperature, as its
        target with the cooler still off, saying the one it held, which is
        evidence. Raises, the cooler never on, where the sensor is not read
        or the target is not taken."""
        if degrees is None:
            raise CameraError("the sensor's temperature cannot be read, so the cooler is not turned on")
        readback = getattr(self.lib, "ALTAIRCAM_OPTION_TECTARGET", None)
        try:
            held = "unknown" if readback is None else f"{self.handle.get_Option(readback) / 10:g} °C"
            self._set_point(degrees)
        except (CameraError, self.lib.HRESULTException) as problem:
            raise CameraError(f"the cooler is not turned on: it did not take a target while off ({problem})") from None
        print(f"camera: the cooler held a target of {held}; now {degrees:g} °C, the sensor's own",
              file=sys.stderr, flush=True)

    def _set_point(self, degrees):
        """The cooler's set point now, read back where the library can say it
        (ALTAIRCAM_OPTION_TECTARGET): a set point the camera does not hold
        stops the run."""
        lib, handle = self.lib, self.handle
        tenths = int(round(float(degrees) * 10))      # the library counts tenths of a degree
        handle.put_Temperature(tenths)
        readback = getattr(lib, "ALTAIRCAM_OPTION_TECTARGET", None)
        if readback is not None:
            held = handle.get_Option(readback)
            if held != tenths:
                raise CameraError(f"the cooler was set to {tenths / 10:g} °C and says its target is "
                                  f"{held / 10:g} °C")

    def obeying(self, degrees):
        """Raises when the sensor is colder than the cooler was ever set: it
        is not obeying its set point, and closing the camera is the one thing
        shown to stop it. 10 November 2026: twice the 12 V lead fell out and
        went back in and the cooler ran flat out (-21 °C at 18:30; -17.6 °C
        at 21:25 with its set point at +7.4 °C), and a camera opened again at
        once went from -6 to -19.1 °C in 3 minutes with its set point at
        -5 °C. Checked by ramp() and before every exposure."""
        if degrees is None or self.target is None or not self.flags & TEC:
            return
        if degrees < min(self.level, TEC_LOWEST) - RAMP_LEAD_C:
            self.fail_safe(f"the sensor is at {degrees:.1f} °C with the cooler set to {self.level:g} °C: the "
                           "cooler is not obeying its set point", kind=RUNAWAY)
        # Sooner, by the set point itself, on two readings in a row: 19
        # November 2026 the sensor went from 14.7 to -7.3 °C with the set
        # point at 13.8 before the floor above was crossed. Two readings, as
        # one bad reading on 18 November (11.3, -4.6, 4.9 °C in minutes) would
        # otherwise stop a cooler that was obeying. Only with the cooler
        # working hard: a sensor colder than its set point with the cooler
        # idle is the air (carried out into the cold) or the warm-up's set
        # point rising ahead of it, not a runaway.
        power = self.tec_power() if degrees < self.level - RUNAWAY_BELOW_C else None
        working = power is not None and power[1] is not None and power[1] >= RUNAWAY_POWER
        if degrees < self.level - RUNAWAY_BELOW_C and working:
            self.below_count = getattr(self, "below_count", 0) + 1
            if self.below_count >= 2:
                self.fail_safe(f"the sensor is at {degrees:.1f} °C, {self.level - degrees:.1f} °C below the "
                               f"cooler's set point of {self.level:g} °C, twice running: the cooler is not "
                               "obeying its set point", kind=RUNAWAY)
        else:
            self.below_count = 0

    def target_held(self):
        """Raises when the cooler's own target is no longer the one we set.
        The library says a target at or below -273 °C means the model's
        default, and a cooler whose power was cut may come back on that:
        a changed target is the trace of an interruption however short,
        where polling the cooler's draw can miss one of a few seconds."""
        readback = getattr(self.lib, "ALTAIRCAM_OPTION_TECTARGET", None)
        if readback is None or self.target is None or not self.flags & TEC:
            return
        try:
            held = self.handle.get_Option(readback)
        except self.lib.HRESULTException:
            return
        if held != int(round(self.level * 10)):
            self.fail_safe(f"the cooler's target is {held / 10:g} °C, not the {self.level:g} °C it was set to: "
                           "it changed by itself, as after its power was cut", kind=CHANGED)

    def fail_safe(self, why, kind=OTHER):
        """Turn the cooler off here and now, whatever the caller does with
        the error; keep the fault so nothing cools the camera again until it
        is cleared (keeper.clear); and raise, which closes the camera."""
        self.disobeying = True
        option = getattr(self.lib, "ALTAIRCAM_OPTION_TEC", None)
        off = "the cooler is switched off"
        try:
            if option is not None:
                self.handle.put_Option(option, 0)
        except Exception as problem:            # still latched and raised: the close turns it off
            off = f"switching the cooler off failed ({problem}); closing the camera will"
        kept = latch_fault(why, kind=kind)
        reset = self._reset_controller() if kind in (RUNAWAY, CHANGED) else ""
        # The lead is named only where the cooler drew nothing: one that cooled too far had its power.
        wait = "See whether the 12 V lead is in, " if kind == NO_POWER else f"Leave the camera closed {FAULT_REST_S / 60:.0f} minutes, "
        raise CameraError(f"{why}: {off} and the camera closed{reset}. {wait}"
                          "then ./ty keeper start --after-fault"
                          + ("" if kept else ". THE FAULT COULD NOT BE WRITTEN DOWN: do not start the keeper "
                             "again tonight"))

    def _reset_controller(self):
        """After a runaway, or a target changed by itself: close the camera
        and cut its USB power at the hub for a few seconds, which has it back
        on USB afresh. It does not clear the power the cooler keeps (30
        December 2026): _let_power_go does, at the next start. Where nothing can cut
        the power (the camera on a laptop socket), said, and the fault stands
        as before. Returns words for the error."""
        if host.WINDOWS:
            return ""
        self.close()
        try:
            import usbpower
            done = usbpower.cycle(say=lambda line: print(f"camera: {line}", file=sys.stderr, flush=True))
        except Exception as problem:                # a help: the fault is latched whatever happens here
            return f"; its USB power could not be cut ({problem})"
        return ("; its USB power was cut and given back, which does not clear the power its cooler keeps: the next start lets that go first"
                + ("" if done.get("back") else " (it has not come back on USB)"))

    def ramp(self, clock=time.monotonic):
        """One step further down towards the target when RAMP_EVERY_S has
        passed since the last, but only while the sensor follows: a sensor
        more than RAMP_LEAD_C above the set point holds the ramp, and the set
        point is brought back up to RAMP_STEP_C below the sensor, so the
        cooler is never left far below it. 10 November 2026: with the 12 V
        lead out the set point went on down to -5 °C on its timer while the
        sensor warmed to 10.8 °C; plugged in, the cooler went flat out and
        the sensor reached -21 °C within a minute. `held_since` is when the
        ramp stopped following (None while it follows). True once the set
        point is the target."""
        if self.target is None or not self.flags & TEC:
            return True
        degrees = self.temperature()
        self.obeying(degrees)
        self.target_held()
        # No reading: tolerated for a moment, never for long with the cooler on.
        if degrees is None:
            self.unread_since = getattr(self, "unread_since", None) or clock()
            if clock() - self.unread_since >= UNREAD_S:
                self.fail_safe(f"the sensor's temperature has not been read for {UNREAD_S:.0f} s with the cooler on",
                               kind=UNREAD)
        else:
            self.unread_since = None
        # The 12 V gone, told by the cooler itself rather than by the sensor
        # warming: with the air warmer than the target the cooler always
        # draws something, so nothing for POWER_GONE_S is the lead out. The
        # camera is closed then, so when the lead goes back in the cooler is
        # not on to run away (10 November 2026, twice), and cooling starts
        # again only through the look that it is off (keeper.mend, keeper.clear).
        # Only while the sensor is warmer than its set point: one already
        # below it leaves the cooler nothing to do. 17 November 2026: carried
        # out of the warm house, the sensor fell to 14.1 °C by itself with
        # the set point at 15.0 °C, the cooler rightly drew nothing, and the
        # keeper stopped the camera blaming a 12 V lead that was in.
        power = self.tec_power()
        share = power[1] if power else None
        ambient = getattr(self, "ambient", None)
        # 19 November 2026: 15 s after the cooler went on, the sensor 0.5 °C
        # above its first set point, it drew nothing with the 12 V lead in,
        # twice. A lead truly out is caught within POWER_SETTLE_S + NO_POWER_S
        # (about 3 minutes) by the check just below, whatever the air.
        settled = clock() - getattr(self, "cooler_on_at", float("-inf")) >= POWER_SETTLE_S
        # Nothing drawn at all for NO_POWER_S with the sensor above its set
        # point, whatever the air: 19 November 2026 the lead was out for 30
        # minutes and neither check here fired, as the ramp kept the set point
        # near the sensor (so the air was never 3 °C above it) and each step
        # down reset held_since below. A cooler that is powered draws
        # something within a minute of a set point below the sensor.
        # The camera reports only the cooler's own output, never the 12 V
        # itself: nothing drawn is a guess at the lead, so each check below
        # says "may be out" and waits for the sensor to be clearly above its
        # set point (3 December 2026: twice it sat at its set point, carried
        # out of the warm house, and the lead was blamed).
        if (settled and share is not None and share <= 0 and degrees is not None
                and degrees > self.level + NO_POWER_MARGIN_C):
            self.drawless_since = getattr(self, "drawless_since", None) or clock()
            if clock() - self.drawless_since >= NO_POWER_S:
                self.fail_safe(f"the cooler has drawn nothing for {NO_POWER_S / 60:.0f} min with the sensor at "
                               f"{degrees:.1f} °C, above its set point of {self.level:g} °C: its 12 V lead may be out "
                               "(not measured: the camera reports only the cooler's own output)",
                               kind=NO_POWER)
        else:
            self.drawless_since = None
        if (settled and share is not None and share <= 0 and ambient is not None
                and ambient > self.level + POWER_NEEDED_C and degrees is not None
                and degrees > self.level + POWER_NEEDED_C):
            # Clearly above its set point, not just at it: 3 December 2026,
            # carried out of the warm house, the sensor fell by itself to its
            # set point (9.6 °C), the cooler rightly drew nothing, and the
            # "air" was the sensor's own reading indoors (15 °C).
            self.powerless_since = getattr(self, "powerless_since", None) or clock()
            if clock() - self.powerless_since >= POWER_GONE_S:
                self.fail_safe(f"the cooler has drawn nothing for {POWER_GONE_S:.0f} s with the air at about "
                               f"{ambient:.0f} °C and its target {self.target:g} °C: its 12 V lead may be out "
                               "(not measured: the camera reports only the cooler's own output)",
                               kind=NO_POWER)
        else:
            self.powerless_since = None
        if degrees is not None and degrees > self.level + RAMP_LEAD_C:
            if getattr(self, "held_since", None) is None:
                self.held_since = clock()
            if self.cooler_unpowered(clock):
                self.fail_safe(f"the cooler has drawn nothing for {NO_POWER_S / 60:.0f} min with the sensor at "
                               f"{degrees:.1f} °C, {degrees - self.level:.1f} °C above its set point: its 12 V "
                               "lead may be out (not measured)", kind=NO_POWER)
            if self.power_unsaid(clock):
                self.fail_safe(f"the sensor is at {degrees:.1f} °C, {degrees - self.level:.1f} °C above its set point "
                               f"for {NO_POWER_S / 60:.0f} min, and the cooler has not said what it draws: the cause is "
                               "not known")
            level = degrees - RAMP_STEP_C
            try:
                self._set_point(level)
            except self.lib.HRESULTException as problem:
                raise CameraError(f"the cooler would not take its set point back up to {level:g} °C: "
                                  f"{_reason(problem)}")
            self.level, self._stepped = level, clock()
            return False
        if self.level != self.target and clock() - self._stepped >= RAMP_EVERY_S:
            # Up as well as down: a job may ask for a warmer sensor (take()).
            level = (max(self.target, self.level - RAMP_STEP_C) if self.level > self.target
                     else min(self.target, self.level + RAMP_STEP_C))
            try:
                self._set_point(level)
            except self.lib.HRESULTException as problem:
                raise CameraError(f"the cooler would not take its next step to {level:g} °C: {_reason(problem)}")
            self.level, self._stepped = level, clock()
            self.held_since = None
        if (self.level <= self.target and degrees is not None and abs(degrees - self.target) <= TEC_READY
                and (fault_latched() or {}).get("cleared_at")):
            (config.DATA / FAULT_FILE).unlink(missing_ok=True)    # recovered: held its target after a fault
        return self.level == self.target

    def cooler_unpowered(self, clock=time.monotonic):
        """True when the ramp has been held NO_POWER_S with the sensor not
        following and the cooler saying it draws nothing. Not saying is not
        drawing nothing (power_unsaid())."""
        power = self.tec_power()
        return self.held_long(clock) and power is not None and power[1] is not None and power[1] <= 0

    def power_unsaid(self, clock=time.monotonic):
        """True when the ramp has been held that long and the cooler does not
        say what it draws: nothing is known of its supply."""
        power = self.tec_power()
        return self.held_long(clock) and (power is None or power[1] is None)

    def held_long(self, clock=time.monotonic):
        held = getattr(self, "held_since", None)
        return held is not None and clock() - held >= NO_POWER_S

    def temperature(self):
        """The sensor's temperature in °C as the camera reports it; None on a
        camera without a cooler, or when it will not say."""
        if not self.flags & TEC or not hasattr(self.handle, "get_Temperature"):
            return None
        try:
            return self.handle.get_Temperature() / 10
        except Exception:
            return None

    def tec_power(self):
        """How hard the cooler is working: (volts, share of its most) from the
        library's ALTAIRCAM_OPTION_TEC_VOLTAGE and _TEC_VOLTAGE_MAX, both in
        tenths of a volt. None without a cooler, or when it will not say."""
        lib = self.lib
        now, most = (getattr(lib, f"ALTAIRCAM_OPTION_TEC_VOLTAGE{s}", None) for s in ("", "_MAX"))
        if not self.flags & TEC or now is None or most is None:
            return None
        try:
            volts, top = self.handle.get_Option(now) / 10, self.handle.get_Option(most) / 10
        except Exception:
            return None
        return volts, (volts / top if top > 0 else None)

    def settle(self, say=print, sleep=time.sleep, clock=time.monotonic, wait=None):
        """Take the cooler's set point down its ramp (cool(), ramp()) and wait
        until the ramp has reached the target and the sensor is within
        TEC_READY of it, so a run keeps no frame at the wrong temperature (its
        darks would not match). At once on a camera with no cooler or no
        target: the 183C. A cooler at full power whose sensor has stopped
        getting colder once the ramp is done, one not there within `wait`
        seconds (the ramp's own time plus COOL_WAIT_S), or a sensor whose
        temperature cannot be read, says so with the figures and stops the
        run (CameraError): never frames at a temperature no dark suits."""
        if self.target is None or not self.flags & TEC:
            if self.flags & TEC and getattr(self, "profile", {}).get("tec_target") is not None:
                raise CameraError("the camera is not being cooled: no frames are kept at a temperature no dark matches "
                                  "(a job that needs it cold opens it inside keeper.session)")
            return True
        if wait is None:
            wait = (self.level - self.target) / RAMP_STEP_C * RAMP_EVERY_S + COOL_WAIT_S
        end, said, best, since, idle = clock() + wait, None, None, clock(), None
        self._stepped = clock()          # the step cool() set counts from here, on this clock
        while True:
            ramped = self.ramp(clock)
            degrees, power = self.temperature(), self.tec_power()
            if degrees is None:
                raise CameraError(f"the sensor's temperature cannot be read while cooling to {self.target:g} °C: "
                                  "no frames are kept at a temperature no dark matches")
            share = power[1] if power and power[1] is not None else None
            if ramped and abs(degrees - self.target) <= TEC_READY:
                say(f"camera: sensor at {degrees:.1f} °C, its target {self.target:g} °C")
                return True
            if not ramped or best is None or degrees < best - 0.2:
                best, since = degrees, clock()
            usage = f", cooler at {100 * share:.0f}% of its power" if share is not None else ""
            # A cooler drawing nothing while the sensor sits well above the set
            # point has no power (6 November 2026: 14 min at 0 %, the sensor
            # rising from 24.8 to 31.0 °C as the set point went down to -1.7 °C).
            # Since 10 November the ramp holds the set point near the sensor, so
            # the sign is the ramp held (held_since) as well as the gap.
            if share is not None and share <= 0 and (degrees > self.level + NO_POWER_ABOVE_C
                                                     or getattr(self, "held_since", None) is not None):
                idle = clock() if idle is None else idle
                if clock() - idle >= NO_POWER_S:
                    raise CameraError(f"the cooler has drawn no power for {NO_POWER_S / 60:.0f} min while the sensor is "
                                      f"at {degrees:.1f} °C, {degrees - self.level:.1f} °C above its set point of "
                                      f"{self.level:g} °C: is the cooler's 12 V supply plugged in? No frames kept.")
            else:
                idle = None
            if ramped and share is not None and share >= FULL_POWER and clock() - since >= STUCK_S:
                raise CameraError(f"the cooler is at full power and the sensor has stayed at {degrees:.1f} °C, "
                                  f"{degrees - self.target:.1f} °C above its target of {self.target:g} °C: it cannot "
                                  "reach it tonight. Set a warmer tec_target for this camera, and take darks at it.")
            if clock() >= end:
                raise CameraError(f"the sensor did not reach {self.target:g} °C within {wait / 60:.0f} min: "
                                  f"it is at {degrees:.1f} °C{usage}")
            if said is None or clock() - said >= 60:
                step = "" if ramped else f", set point {self.level:g} °C stepping down {RAMP_STEP_C:g} °C every {RAMP_EVERY_S:g} s"
                say(f"camera: cooling, sensor at {degrees:.1f} °C, target {self.target:g} °C{step}{usage}; "
                    f"no frames kept until it is within {TEC_READY:g} °C")
                said = clock()
            sleep(COOL_POLL_S)

    def warm_up(self, say=print, sleep=time.sleep, clock=time.monotonic, most=None, cancel=None):
        """At the end of a run: step the cooler's target up WARM_STEP_C every
        WARM_EVERY_S towards the temperature the sensor had before it was
        cooled, or until the cooler has nothing left to do (a night colder than
        that never comes back to it; N.I.N.A. ends its warming so too), then
        turn the cooler off, rather than cutting it cold (the
        camera stops its cooler when it is closed), to spare the sensor the
        shock and the window condensation. Nothing on a camera with no cooler
        or no target, or a sensor already within a step of where it began.
        Bounded: after `most` seconds (WARM_MOST_S), a step the camera
        refuses, or any failure part way, the cooler is turned off regardless.
        Never raises, so a run that failed can warm on its way out without its
        own error being hidden.

        `cancel` (a threading.Event): set, the warm-up ends within a second,
        the cooler stays on and the target goes back to where it was, the
        normal ramp taking the sensor down again; returns "cancelled".
        17 December 2026: a keeper stopped to free the camera warmed for six
        minutes nobody could stop, a minute after the gap arrived."""
        if self.target is None or not self.flags & TEC or self.handle is None:
            return False
        lib, handle = self.lib, self.handle
        most = WARM_MOST_S if most is None else most
        began = clock()
        self.warm_finished, self.warm_from, self.warm_level, self.warm_now = False, None, None, None
        self.warm_still = self.warm_watching = False    # the cooler off and the sensor watched (stands_still)
        self.warm_idle = False      # the set point above the sensor and the cooler drawing nothing: as warm as the air makes it
        kept_target = self.target
        cancelled = False

        def rest(seconds):
            """The wait between steps, cut short by `cancel`."""
            nonlocal cancelled
            if cancel is None:
                sleep(seconds)
                return
            end = clock() + seconds
            while clock() < end:
                if cancel.is_set():
                    cancelled = True
                    return
                sleep(min(1.0, end - clock()))
            cancelled = cancel.is_set()

        try:
            degrees = self.temperature()
            self.warm_from = degrees
            if degrees is None or self.ambient is None:
                say(f"camera: the warm-up cannot tell the sensor's temperature "
                    f"({'now' if degrees is None else 'from before cooling'}); the cooler goes off now")
            if getattr(self, "disobeying", False):
                say("camera: the cooler is not obeying its set point, so a slow warm-up cannot be done: "
                    "the cooler goes off now")
            elif degrees is not None and self.ambient is not None and degrees < self.ambient - WARM_STEP_C:
                level = max(self.level, degrees)
                say(f"camera: warming the sensor from {degrees:.1f} °C to {self.ambient:.1f} °C, "
                    f"{WARM_STEP_C:g} °C a minute, before the cooler is turned off")
                last, still = degrees, 0
                for _ in range(WARM_STEPS_MOST):
                    if cancel is not None and cancel.is_set():
                        cancelled = True
                    if cancelled:
                        break
                    if level >= self.ambient:
                        self.warm_finished = True   # every step taken: keeper.py tells cold air from a fault
                        break
                    if clock() - began + WARM_EVERY_S > most:
                        say(f"camera: the warm-up has had its {most / 60:g} minutes; the cooler goes off with the "
                            f"sensor near {level:.1f} °C")
                        break
                    level = min(self.ambient, level + WARM_STEP_C)
                    try:
                        handle.put_Temperature(int(round(level * 10)))
                    except lib.HRESULTException:
                        break
                    self.warm_level = level         # the set point now, for a cancel to ramp down from
                    rest(WARM_EVERY_S)
                    if cancelled:
                        break
                    # Each step said with what the sensor reads now (4 December
                    # 2026: seven silent minutes, the status left at -4.9 °C).
                    try:
                        now = self.temperature()
                    except Exception:
                        now = None
                    self.warm_now, self.warm_level = now, level
                    power = self.tec_power()
                    self.warm_idle = (now is not None and power is not None and power[0] <= 0 and level > now)
                    still = still + 1 if self.warm_idle and last is not None and now - last < WARM_STILL_C else 0
                    last = now
                    if still >= WARM_STILL_LOOKS:
                        self.warm_finished = True
                        say(f"camera: the cooler draws nothing and the sensor is no warmer at {now:.1f} °C: that is the "
                            "air tonight, so the cooler goes off now")
                        break
                    left = max(0.0, (self.ambient - level) / WARM_STEP_C) * WARM_EVERY_S / 60
                    say(f"camera: warming: sensor {'unread' if now is None else f'{now:.1f} °C'}, "
                        f"set {level:.1f} °C of {self.ambient:.1f} °C, about {left:.0f} min left")
        except Exception as problem:             # a failing camera still has its cooler turned off
            say(f"camera: the warm-up stopped ({problem}); the cooler goes off now")
        finally:
            if cancelled and not getattr(self, "disobeying", False):
                # Back to the night's target from where the warm-up got to:
                # ramp() steps the set point down at its usual pace.
                self.target = kept_target
                warm_level = getattr(self, "warm_level", None)     # 0 °C is a level (not `or`)
                self.level = self.level if warm_level is None else max(self.level, warm_level)
                self._stepped = clock()
                self.held_since = None
                say(f"camera: the warm-up was cancelled; cooling back to {kept_target:g} °C at the usual ramp")
                off = "cancelled"
            else:
                option = getattr(lib, "ALTAIRCAM_OPTION_TEC", None)
                off = True
                if option is not None:
                    try:
                        handle.put_Option(option, 0)
                        off = not handle.get_Option(option)     # read back, not taken as done
                    except Exception:
                        off = False     # closing the camera stops the cooler; the caller says it is not confirmed
                self.target = None
        # Not known to be warm by the cooler's power or by being back where it
        # began: seen by the sensor itself, now nothing cools it.
        if off is True and not self.warm_idle and not getattr(self, "disobeying", False) and self.ambient is not None:
            now = self.warm_from if self.warm_now is None else self.warm_now
            if now is not None and now < self.ambient - WARM_STEP_C:
                self.warm_watching = True       # too late to cancel: the cooler is off
                self.warm_still = stands_still(self.temperature, say, sleep)
        return off

    # --- the library's thread ----------------------------------------------------

    @staticmethod
    def _event(event, self):
        """Called by the library on its own thread. It only notes what
        happened and wakes frame(); the frame is pulled by the caller."""
        lib = self.lib
        with self._changed:
            if event == lib.ALTAIRCAM_EVENT_IMAGE:
                # A frame nobody is waiting for is a late one from an exposure
                # that timed out. It must never answer the next request, so it
                # is not remembered; frame() discards it before it triggers.
                if self._waiting:
                    self._ready += 1
            elif event == lib.ALTAIRCAM_EVENT_DISCONNECTED:
                self._failure = "the camera was unplugged"
            elif event == lib.ALTAIRCAM_EVENT_ERROR:
                self._failure = "the camera reported an error"
            elif event == lib.ALTAIRCAM_EVENT_TRIGGERFAIL:
                self._failure = "the camera could not take the exposure"
            else:
                return
            self._changed.notify_all()

    # --- taking a frame ------------------------------------------------------------

    def _discard(self):
        """Throw away any frame left in the camera or the library."""
        try:
            self.handle.put_Option(self.lib.ALTAIRCAM_OPTION_FLUSH, FLUSH_BOTH)
        except self.lib.HRESULTException:
            pass   # nothing to discard, or not supported: the count below still guards

    def _expose(self, seconds, wait=None, set_time=True):
        lib, handle = self.lib, self.handle
        if getattr(self, "target", None) is not None:
            self.obeying(self.temperature())    # a camera opened without the keeper is checked too
        if set_time:        # False only for camera_probe.order_test: the time is set before the speed there
            handle.put_ExpoTime(max(1, round(seconds * 1e6)))
        handle.put_ExpoAGain(self.gain)
        with self._changed:
            self._waiting, self._ready, self._failure = False, 0, None
        self._discard()
        with self._changed:
            self.exposures += 1
            self._waiting = True
        started, began = datetime.now(timezone.utc), time.perf_counter()
        self.triggered = began      # for timing a light against the trigger (camera_probe.pulsed)
        handle.Trigger(1)
        give_up = began + (wait or wait_for(seconds))
        self.early = []         # seconds after the trigger of each frame too soon to be this one
        self.early_frame = None  # the last of them, kept to be looked at, never returned
        self.back_s = None      # seconds from the trigger to the frame kept
        while True:
            left = max(0, give_up - time.perf_counter())
            with self._changed:
                arrived = self._changed.wait_for(lambda: self._ready or self._failure,
                                                 timeout=min(left, COOL_POLL_S))
                failure = self._failure
                if arrived and not failure:
                    self._ready -= 1      # one frame is there to be pulled
            if not arrived and not failure and left > COOL_POLL_S:
                # The cooler is watched through the exposure, from this same
                # thread (no second caller into the library): a 300 s frame
                # held the keeper's checks off for its whole length.
                if getattr(self, "target", None) is not None:
                    self.ramp()
                continue
            if failure or not arrived:
                break
            # Is it ours? No exposure can be back before its shutter has
            # closed, and the camera's own clock says when a frame was taken.
            # A late frame from an earlier exposure is taken out of the way
            # and the wait goes on for ours.
            landed = time.perf_counter()
            data, info = self._pull()
            # (The 50 ms is slack for timing; a focusing exposure is shorter.)
            older = self._older(info, began)
            if landed - began >= 0.9 * seconds - 0.05 and not older:
                self._learn(info, landed)
                self.back_s = round(landed - began, 2)
                break
            if not older:
                # 31 October 2026: in the fault, a 16 s frame came back after
                # 10.3 s instead of the usual 20.5, at speeds 1 and 2 only, and
                # was turned away here; it is named, not taken, and kept aside
                # so its light can be measured against a good frame's.
                self.early.append(round(landed - began, 1))
                self.early_frame = data
        with self._changed:
            self._waiting = False
        if failure or not arrived:
            # Cancel it and empty the pipes, so a frame that turns up late
            # cannot be taken for the next one.
            try:
                handle.Trigger(0)
            except lib.HRESULTException:
                pass
            self._discard()
            try:
                soon = came_early(self.early, handle.get_Speed())
            except lib.HRESULTException:
                soon = came_early(self.early, 0)
            raise CameraError(failure or f"no frame within {wait or wait_for(seconds):.0f} s "
                                         f"of a {seconds:g} s exposure{soon}")
        return self._normalise(data), started

    def _pull(self):
        """The frame the library is holding, as it gave it, and what the
        camera says about it (its sequence number and timestamp)."""
        data = np.empty((self.height, self.width), dtype=np.uint16)
        # The wrapper declares the buffer as a C string pointer, so the array's
        # own memory is handed over as one, by its address; the library writes
        # the frame into it. Not ctypes.cast, whose result and source refer to
        # each other: every frame then waits for the garbage collector, and on
        # 30 October 2026 a Moon video's 24 MB frames piled up to 18.5 GB in
        # 1018 frames before the system killed it.
        buffer = ctypes.c_char_p(data.ctypes.data)
        info = self.lib.AltaircamFrameInfoV3()
        self.handle.PullImageV3(buffer, 0, 16, -1, info)   # -1: rows packed with no padding
        return data, info

    # The camera stamps each frame with its own clock, in microseconds from a
    # start nobody documents. Three things make it usable. The gap between
    # two frames' stamps must match the gap between their arrivals here, or
    # it is not a clock we understand and it is never used. The smallest
    # (arrival - stamp) seen ties the camera's clock to this computer's. And
    # a stamp lower than the last good one means the clock has started again,
    # so what was learned is dropped.

    def _learn(self, info, landed):
        """Note a frame known to be good, to tie the camera's clock to ours."""
        stamp = getattr(info, "timestamp", 0) / 1e6
        if not stamp or self.clock is False:
            return
        if self._last and stamp < self._last[0]:
            self._forget_clock()
        if self._last:
            gap, real = stamp - self._last[0], landed - self._last[1]
            if real >= 1.5:      # closer together than this, the two gaps say nothing
                if abs(gap - real) > 1 + 0.1 * real:
                    self.clock = False      # leave it out for good
                    return
                self.clock = True
        self._last = (stamp, landed)
        # From recent frames only, so two clocks that drift apart over a
        # long night never make a good frame look old.
        self._offsets.append(landed - stamp)

    def _older(self, info, began):
        """True if the camera's clock says this frame was taken before the
        exposure now being waited for was even asked for."""
        stamp = getattr(info, "timestamp", 0) / 1e6
        if not self.clock or not stamp or stamp < self._last[0]:
            return False
        # The estimate can only be late, by the quickest delivery seen, so a
        # frame it puts before the trigger really was taken before it.
        return stamp + min(self._offsets) < began - 0.05

    def _normalise(self, data):
        """Values from 0 to WHITE. The library may hand the sensor's 12 bits
        over at the top of each 16-bit number; then the bottom four bits of
        every value are empty, which never happens in a real frame otherwise."""
        spare = 16 - self.bits
        if spare <= 0:
            return data
        shifted = self._shifted
        if shifted is None:
            # Two things settle it for good: a value above WHITE can only be
            # shifted up, and a value using the bottom bits cannot be. A dark
            # frame may show neither; it is judged by itself, by its empty
            # bottom bits, and the question stays open for the next frame.
            if data.max() > WHITE:
                shifted = self._shifted = True
            elif np.bitwise_or.reduce(data, axis=None) & ((1 << spare) - 1):
                shifted = self._shifted = False
            else:
                shifted = bool(data.any())
        if shifted:
            data >>= spare
        return data

    def frame(self, seconds):
        """One exposure as (uint16 Bayer mosaic, FITS header). An exposure
        that fails is tried once more, then twice more with the camera closed
        and opened again. With [camera] probe_on_loss, the first frame
        lost is followed at once by camera_probe.py's look at the camera
        in that state, before it can clear (31 October 2026: the fault
        comes and goes, and hours spent making it happen found nothing);
        the speed is not changed for the frames that follow.

        With [camera] power_cycle_on_jam, the camera is not just opened again
        the second time: its power is cut at the hub's port and given back
        first (usbpower.py), as the hub's button does, and so too when it
        drops off USB. The jam clears only that way (1 November 2026: twice
        in an hour at speeds 0 and 2), and until then it took a walk outside."""
        lib = self.lib
        asked_at = time.monotonic()
        for attempt in range(4):        # the 4th: the first frame after opening again is often lost
            try:
                data, started = self._expose(seconds)
                break
            except (CameraError, lib.HRESULTException) as problem:
                if isinstance(problem, lib.HRESULTException):
                    problem = CameraError(_reason(problem))
                unplugged = "unplugged" in str(problem)
                # A cooler that failed safe is never tried again here: trying
                # again opens the camera again, the one thing a runaway must
                # not have (18 November 2026: the keeper's frame after a
                # runaway to -7.2 °C retried and reopened it twice).
                if getattr(self, "disobeying", False):
                    raise problem
                if attempt == 3 or (unplugged and not self._cycles_power()):
                    raise problem
                # Said, never silent: on 31 October 2026 a run's first frame was
                # lost twice and kept on the third try, and its count said 720 of 720.
                print(f"camera: {problem}; trying again", file=sys.stderr, flush=True)
                if attempt == 0 and SETTINGS["camera"].get("probe_on_loss") and not self.probed:
                    self.probed = True
                    try:
                        import camera_probe
                        camera_probe.after_loss(self, seconds, problem,
                                                say=lambda line: print(line, file=sys.stderr, flush=True))
                    except Exception as failed:
                        print(f"camera: the probe failed: {failed}", file=sys.stderr, flush=True)
                if attempt == 1 or unplugged:
                    self.close()
                    if not self._power_cycle() and unplugged:
                        raise problem
                    self._open()
        header = fits.Header()
        header["EXPTIME"] = (float(seconds), "seconds")
        header["GAIN"] = (self.gain, "camera gain, percent")
        # When the camera was triggered, not when the frame arrived. The
        # exposure itself begins a little after, by an amount not yet
        # measured on this camera (camera_probe.pulsed can: a light switched
        # at known times after the trigger); transits.py says so.
        header["DATE-OBS"] = (started.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3], "UTC, when the exposure was triggered")
        # The values are stored as the sensor gives them, not shifted to fill 16 bits; tools that want
        # full-range data scale at their own boundary from this card.
        header["TY_BITS"] = (int(self.bits), "native ADC bits; values stored unscaled")
        if not self.mono:
            header["BAYERPAT"] = self.pattern
        else:
            header["TY_MONO"] = (True, "mono sensor: no colour pattern")
        degrees = self.temperature()
        if degrees is not None:
            header["CCD-TEMP"] = (round(degrees, 1), "sensor temperature, C")
        if self.target is not None:
            header["SET-TEMP"] = (self.target, "cooler target, C")
            power = self.tec_power()
            if power is not None:
                header["TY_TECV"] = (round(power[0], 1), "cooler voltage, V")
                if power[1] is not None:
                    header["TY_TECP"] = (round(100 * power[1]), "cooler power, % of its most")
            if degrees is not None:
                # Kept either way; one off target is left out of science stacks.
                header["TY_ONTGT"] = (abs(degrees - self.target) <= ON_TARGET,
                                      f"sensor within {ON_TARGET:g} C of SET-TEMP")
        from camerainfo import identify
        identify(header, SETTINGS, model=self.name)
        try:
            header["READSPD"] = (int(self.handle.get_Speed()), "readout speed")
        except self.lib.HRESULTException:
            pass
        # What a matched dark is chosen by besides exposure, gain, speed and
        # set temperature (stacking.MatchedCalibration).
        header["XBINNING"] = (int(self.binning), "binning the camera applied")
        level = getattr(self.lib, "ALTAIRCAM_OPTION_BLACKLEVEL", None)
        if level is not None:
            try:
                header["OFFSET"] = (int(self.handle.get_Option(level)), "black level (offset)")
            except self.lib.HRESULTException:
                pass
        # How long after the trigger the frame came back. 31 October 2026:
        # at speed 2 a 16 s frame comes back after 20.5 s when healthy and
        # 10.3 s in the fault, so a run shows when the camera changes state.
        if getattr(self, "back_s", None) is not None:
            header["TY_BACK"] = (self.back_s, "s from trigger to the frame arriving")
        # What getting this frame cost the camera layer: how many tries failed
        # first and the seconds from the first try to this frame. A recorded
        # stall, as against a gap between frames inferred afterwards
        # (outcome.py; 4 November 2026).
        header["TY_RETRY"] = (attempt, "failed tries before this frame")
        header["TY_GOT_S"] = (round(time.monotonic() - asked_at, 1), "s from the first try to this frame")
        return data, header

    def video(self, seconds, count, roi=None, timeout=5.0):
        """`count` frames as fast as the camera sends them, in its video mode
        rather than one triggered exposure at a time, for lucky imaging
        (lucky.py): yields (uint16 Bayer mosaic, seconds since the first, the camera's frame number).
        `roi` is (x, y, width, height) on the sensor, rounded to even numbers
        so the Bayer pattern stays the same. The camera is put back as it
        was afterwards, however the loop ends."""
        lib, handle = self.lib, self.handle
        full = (self.width, self.height)
        handle.Stop()
        try:
            handle.put_Option(lib.ALTAIRCAM_OPTION_TRIGGER, 0)     # 0: video, frames back to back
            if roi:
                x, y, w, h = (max(8, int(v)) // 2 * 2 for v in roi)
                handle.put_Roi(x, y, w, h)
                self.width, self.height = w, h
            handle.put_ExpoTime(max(1, round(seconds * 1e6)))
            handle.put_ExpoAGain(self.gain)
            with self._changed:
                self._ready, self._failure, self._waiting = 0, None, True
            handle.StartPullModeWithCallback(self._callback, self)
            first = None
            for _ in range(count):
                with self._changed:
                    arrived = self._changed.wait_for(lambda: self._ready or self._failure, timeout=timeout)
                    if self._failure or not arrived:
                        raise CameraError(self._failure or f"no video frame within {timeout:g} s")
                    self._ready -= 1
                data, info = self._pull()
                now = time.perf_counter()
                first = first if first is not None else now
                yield self._normalise(data), now - first, int(getattr(info, "seq", 0))
        finally:
            with self._changed:
                self._waiting = False
            for step in (handle.Stop, lambda: handle.put_Roi(0, 0, 0, 0),
                         lambda: handle.put_Option(lib.ALTAIRCAM_OPTION_TRIGGER, 1)):
                try:
                    step()
                except Exception:
                    pass   # put back as far as it will go
            self.width, self.height = full
            handle.StartPullModeWithCallback(self._callback, self)

    # --- what the camera is, for camera_test.py and the doctor ----------------------

    def details(self):
        """What the library knows of the camera: the camera's part of the
        Diagnose File Altair's support ask for from AltairCapture, which
        reads it through this same library."""
        lib, handle = self.lib, self.handle
        device = next((d for d in cameras(lib) if d.displayname == self.name), None)
        flags = device.model.flag if device else 0
        asked = lambda name: getattr(handle, name)() if hasattr(handle, name) else None   # not in older wrappers
        return {
            "model": self.name, "serial": handle.SerialNumber(),
            "sdk_version": lib.Altaircam.Version(), "firmware": handle.FwVersion(),
            "hardware": asked("HwVersion"), "fpga": asked("FpgaVersion"),
            "production_date": asked("ProductionDate"), "revision": asked("Revision"),
            "pixel_um": getattr(device.model, "xpixsz", None) if device else None,
            "fan": bool(flags & FAN),
            # Without one, each row goes down the lead as it is read, so
            # anything that holds the link up meets the readout.
            "frame_buffer": "whole frame" if flags & DDR else "part of a frame" if flags & BUFFER else "none",
            "usb3_camera": bool(flags & USB3),
            "flags": hex(flags), "usb3_camera_on_usb2_port": bool(flags & USB3_ON_USB2),
            "size": [self.width, self.height], "bit_depth": self.bits, "bayer": self.pattern,
            "mono": self.mono, "cooler": bool(flags & TEC), "sensor_c": self.temperature(),
            "cooler_target_c": self.target,
            "readout_speed": handle.get_Speed(), "max_readout_speed": handle.MaxSpeed(),
            # None until two frames have been taken; False if the camera's
            # frame stamps turned out not to keep time.
            "frame_clock_usable": self.clock,
            "values_shifted_up": self._shifted,
            "watched": self.watched(),
        }

    def watched(self):
        """The camera's WATCHED settings as it reports them; None for one
        this library or this camera does not have."""
        found = {}
        for key, option in WATCHED:
            number = getattr(self.lib, "ALTAIRCAM_OPTION_" + option, None)
            try:
                found[key] = self.handle.get_Option(number) if number is not None else None
            except Exception:
                found[key] = None     # a 2017 firmware may not know it
        return found


def _reason(problem):
    hr = getattr(problem, "hr", None)
    return f"SDK error 0x{hr & 0xffffffff:08x}" if isinstance(hr, int) else str(problem)


def checks():
    """Four lines for the doctor: Python, the wrapper, the library, a camera."""
    OK, WARN, FAIL = host.OK, host.WARN, host.FAIL
    bits = struct.calcsize("P") * 8
    if host.WINDOWS and bits != 64:
        return [(FAIL, f"Python is {bits}-bit; the camera needs 64-bit Python and the 64-bit DLL")]
    out = [(OK, f"Python is {bits}-bit")]
    if not (VENDOR / "altaircam.py").exists():
        return out + [(FAIL, "Altair's camera library is not here yet: download \"Altair Camera SDK\" from altairastro.help, leave the zip in "
                             f"Downloads and run {'.' + chr(92) + 'ty.cmd' if host.WINDOWS else './ty'} camera_setup. "
                             "Another make of camera: change it in Settings")]
    out.append((OK, "Altair SDK wrapper (vendor/altair/altaircam.py)"))
    if host.WINDOWS and not (VENDOR / "altaircam.dll").exists():
        return out + [(FAIL, f"Altair SDK library not found: copy altaircam.dll from the SDK "
                             f"zip's win/x64 folder to {VENDOR}")]
    try:
        lib = sdk()
        found = cameras(lib)
        version = lib.Altaircam.Version()
    except OSError as problem:
        if getattr(problem, "winerror", None) == 193:
            return out + [(FAIL, "Altair SDK library is the 32-bit one: copy altaircam.dll "
                                 "from the SDK zip's win/x64 folder instead")]
        return out + [(FAIL, f"Altair SDK library would not load: {problem}")]
    except Exception as problem:
        return out + [(FAIL, f"Altair SDK would not start: {type(problem).__name__}: {problem}")]
    out.append((OK, f"Altair SDK library, version {version}"))
    if not found:
        advice = (": install AltairCapture for the driver and check the camera shows in it"
                  if host.WINDOWS else " (is it plugged in?)")
        return out + [(FAIL, "no camera found" + advice)]
    slow = [d.displayname for d in found if d.model.flag & USB3_ON_USB2]
    if slow:
        out.append((WARN, f"{slow[0]} is a USB 3 camera on a USB 2 port; frames will be slow"))
    try:
        # The same choice frame-taking makes, so this names the camera that
        # will really be used when config.toml picks one of several.
        out.append((OK, f"camera: {choose(lib, SETTINGS['camera'].get('serial')).displayname}"))
    except Refusal as refusal:
        out.append((FAIL, refusal.message))
    return out
