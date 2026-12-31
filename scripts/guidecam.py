#!/usr/bin/env python3
"""The guide camera: an Altair GPCAM MT9M034M (mono, 1280 x 960, 3.75 um).

    ./ty guidecam                       find it and say what it is
    ./ty guidecam snap --exposure 0.5   one frame, kept in frames/guide/
    ./ty guidecam install               fetch the library it needs
    ./ty guidecam star [--count 30]     find a guide star and follow it,
                                        no pulses: how much it wanders
    ./ty guidecam focus                 hand focus of the guide scope
    ./ty guidecam align                 where the guide scope points

PHD2 guides (phd2.py, docs/autoguiding.md); the project's own calibration
and guiding were retired on 22 December 2026 (their history is in git).

This early GPCAM (USB 16d0:0b2a) is no longer opened by Altair's current
library, on Linux or Windows, nor by ToupTek's: on 2 November 2026 versions
from 2018 to 2026 all listed no camera. The oaCapture project's
libaltaircamlegacy 1.24.11330, kept for cameras the SDK dropped, opens it:
1280 x 960 frames, the level rising with the exposure. It is used here for
the guide camera only; the main camera stays on the current library
(altair.py). Frames are kept under frames/guide/ and never shown on the
status page; a permitted chat may ask for the newest (latest.jpg there). Linux only for now. On Windows it has
no driver until Altair's own is put in (altaircam.inf, in their SDK zip, names it), and PHD2 brings a 32-bit library of 2016 that names it too
(31 December 2026); the two together are still to be tried.
"""
import argparse
import ctypes
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import numpy as np

import camerainfo
import config
import interface

VENDOR = config.ROOT / "vendor" / "altair-legacy"
LIBRARY = VENDOR / "libaltaircamlegacy.so.1.24.11330"
PACKAGE = ("http://www.openastroproject.org/wp-content/uploads/2020/12/ubuntu-20.04-amd64/"
           "libaltaircamlegacy_1.24.11330-2_amd64.deb")
MODEL = camerainfo.GUIDE_CAMERA
USB_ID = "16d0:0b2a"
FOLDER = config.DATA / "frames" / "guide"


def stamped(line):
    """A calibration line with its time, so a guider start can be split into
    its parts from the log (6 December 2026: 12 minutes with no times)."""
    print(f"{time.strftime('%H:%M:%S')} {line}", flush=True)
WAIT_S = 5.0          # beyond the exposure, how long a frame may take to come
DUPLICATES = 3        # the same frame again this many times running: a camera fault
# How guiding opens the camera: 640 x 480 (the library's size 1, 2 x 2
# binning) at USB speed 0. At full size, at any speed, it sends one 2 s
# frame in 13 to 18 s; this way it sent 149 of 150 in 5 minutes
# (6 November 2026, docs/guide-camera-fault.md). guider.BIN must match.
GUIDE_SIZE = 1
GUIDE_SPEED = 0
COMPARE_WINDOW = (512, 960)   # the widest full-resolution window that streamed (19 November 2026)


def shut_out(devices=Path("/sys/bus/usb/devices"), nodes=Path("/dev/bus/usb")):
    """The guide camera's USB device when this user may not open it, else None. Its library says only E_FAIL."""
    for d in devices.glob("*") if devices.is_dir() else ():
        try:
            if ":".join((d / f).read_text().strip() for f in ("idVendor", "idProduct")) != USB_ID:
                continue
            node = nodes / f"{int((d / 'busnum').read_text()):03d}" / f"{int((d / 'devnum').read_text()):03d}"
        except (OSError, ValueError):
            continue
        if node.exists() and not os.access(node, os.R_OK | os.W_OK):
            return node
    return None


def refuse(why):
    raise interface.Refusal("CAMERA_NOT_CONNECTED", why)


class Driver:
    """The legacy library through ctypes, as plain Python calls. Another
    object with the same methods can stand in."""

    class _Model(ctypes.Structure):
        _fields_ = [("name", ctypes.c_char_p)]

    class _Device(ctypes.Structure):
        pass

    _Device._fields_ = [("displayname", ctypes.c_char * 64), ("id", ctypes.c_char * 64),
                        ("model", ctypes.POINTER(_Model))]

    def __init__(self, path=LIBRARY):
        if sys.platform != "linux":
            refuse("TelescopeYoke takes no picture with this early GPCAM on Windows yet. PHD2 there may use it: Altair's driver "
                   "from their SDK zip, then \"Altair Camera (2015/2016)\" in PHD2.")
        if not Path(path).exists():
            refuse(f"The guide camera's library is not installed: ./ty guidecam install puts it in {VENDOR}.")
        self.lib = ctypes.CDLL(str(path))          # its own copy: the main camera's library is untouched
        self.lib.Altaircam_EnumV2.restype = ctypes.c_uint
        self.lib.Altaircam_Open.restype = ctypes.c_void_p
        self.lib.Altaircam_Open.argtypes = [ctypes.c_char_p]
        self.buffer = None
        self.pull_error = None  # the last code from PullImage that was not "no frame yet"
        self.pull_errors = 0    # how many such codes, for the probe
        self.events = []        # (time.monotonic(), code) for every event the library sends

    def _event(self, kind, ctx):
        # Runs on the library's own thread: a note and nothing more.
        self.events.append((time.monotonic(), kind))

    def cameras(self):
        found = (self._Device * 16)()
        n = self.lib.Altaircam_EnumV2(found)
        return [(d.model.contents.name.decode(), d.id) for d in found[:n]]

    def open(self, ident, size=None, raw=False, roi=None, roi_at=None, speed=None):
        """Open and start the stream. `size` is the library's resolution
        index (0 is the full 1280 x 960); `raw` takes the sensor's data
        without the library's conversion; `roi` (width, height) reads only
        that window from the middle of the full-size sensor, or with its
        top left corner at `roi_at` (x, y); `speed` sets the USB speed before
        the stream starts (the guider sets it after). All are set before the
        stream starts, so a start or a setting the library refuses is a
        refusal here, with its code."""
        handle = self.lib.Altaircam_Open(ident)
        if not handle:
            refuse("The guide camera is listed but would not open: unplug it and plug it in again.")
        handle = ctypes.c_void_p(handle)
        if size is not None:
            self.lib.Altaircam_get_ResolutionNumber.argtypes = [ctypes.c_void_p]
            sizes = self.lib.Altaircam_get_ResolutionNumber(handle)
            self.lib.Altaircam_put_eSize.argtypes = [ctypes.c_void_p, ctypes.c_uint]
            self._checked(handle, f"size {size} (of {sizes})", self.lib.Altaircam_put_eSize(handle, size))
        if raw:
            self.lib.Altaircam_put_Option.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int]
            self._checked(handle, "raw mode", self.lib.Altaircam_put_Option(handle, 0x04, 1))
        if roi:
            # 19 November 2026: full size lost nearly every frame in every mode,
            # at every exposure and USB speed, straight into the laptop, while
            # binned kept every one. A window keeps full resolution with less to send.
            w, h = (v // 2 * 2 for v in roi)              # the library wants even numbers
            self.lib.Altaircam_put_Roi.argtypes = [ctypes.c_void_p] + [ctypes.c_uint] * 4
            x, y = (v // 2 * 2 for v in roi_at) if roi_at else ((1280 - w) // 4 * 2, (960 - h) // 4 * 2)
            if w < 2 or h < 2 or x < 0 or y < 0 or x + w > 1280 or y + h > 960:
                self.lib.Altaircam_Close(handle)
                refuse(f"A {w} x {h} window at {x}, {y} does not fit the 1280 x 960 sensor.")
            self._checked(handle, f"a {w} x {h} window at {x}, {y}",
                          self.lib.Altaircam_put_Roi(handle, x, y, w, h))
        if speed is not None:
            self.lib.Altaircam_put_Speed.argtypes = [ctypes.c_void_p, ctypes.c_ushort]
            self._checked(handle, f"USB speed {speed}", self.lib.Altaircam_put_Speed(handle, speed))
        width, height = ctypes.c_int(), ctypes.c_int()
        self.lib.Altaircam_get_Size(handle, ctypes.byref(width), ctypes.byref(height))
        self.buffer = ctypes.create_string_buffer(width.value * height.value * 3)
        self.lib.Altaircam_put_AutoExpoEnable(handle, 0)
        self._callback = ctypes.CFUNCTYPE(None, ctypes.c_uint, ctypes.c_void_p)(self._event)
        self._checked(handle, "starting the stream",
                      self.lib.Altaircam_StartPullModeWithCallback(handle, self._callback, None))
        return handle, (width.value, height.value)

    def _checked(self, handle, what, hr):
        if hr < 0:
            self.lib.Altaircam_Close(handle)
            refuse(f"The guide camera's library refused {what}: {hresult(hr)}.")
        return hr

    def exposure(self, handle, seconds):
        """Set the exposure; the library's answer (below zero is a refusal)."""
        return self.lib.Altaircam_put_ExpoTime(handle, ctypes.c_uint(int(round(seconds * 1e6))))

    def gain(self, handle, percent):
        """Set the gain; the library's answer (below zero is a refusal)."""
        return self.lib.Altaircam_put_ExpoAGain(handle, ctypes.c_ushort(int(percent)))

    def pull(self, handle):
        """The next frame as (width, height, bytes), or None if none is ready.
        This legacy library answers E_FAIL, not E_PENDING, while no frame is
        ready (6 November 2026: 585 E_FAIL to 2 S_OK in 6 s at 2 s, binned),
        so E_FAIL is not an error here. Any other code is kept in
        `pull_error` for the refusal when no frame comes."""
        width, height = ctypes.c_uint(), ctypes.c_uint()
        hr = self.lib.Altaircam_PullImage(handle, self.buffer, 8, ctypes.byref(width), ctypes.byref(height))
        if hr != 0:
            if hr & 0xFFFFFFFF not in (NOT_READY, PENDING):
                self.pull_error = hr
                self.pull_errors += 1
            return None
        return width.value, height.value, self.buffer.raw[:width.value * height.value]

    def triggered(self, handle, on):
        """Software trigger mode (option 0x0b = 1): one frame per trigger(),
        of exactly the exposure set, instead of a video stream."""
        self.lib.Altaircam_put_Option.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int]
        return self.lib.Altaircam_put_Option(handle, 0x0b, 1 if on else 0)

    def trigger(self, handle):
        self.lib.Altaircam_Trigger.argtypes = [ctypes.c_void_p, ctypes.c_ushort]
        return self.lib.Altaircam_Trigger(handle, 1)

    def speed(self, handle, value=None):
        """The camera's USB speed setting (0 is slowest); set it if given.
        Returns (speed, the most it can be)."""
        if value is not None:
            self.lib.Altaircam_put_Speed.argtypes = [ctypes.c_void_p, ctypes.c_ushort]
            hr = self.lib.Altaircam_put_Speed(handle, value)
            if hr < 0:
                refuse(f"The guide camera's library refused USB speed {value}: {hresult(hr)}.")
        now = ctypes.c_ushort()
        self.lib.Altaircam_get_Speed(handle, ctypes.byref(now))
        self.lib.Altaircam_get_MaxSpeed.argtypes = [ctypes.c_void_p]
        return now.value, self.lib.Altaircam_get_MaxSpeed(handle)

    def realtime(self, handle, on):
        """Real-time mode: the library hands over only the newest frame
        (shorter delay, maybe fewer frames). Its answer; below zero is a refusal."""
        self.lib.Altaircam_put_RealTime.argtypes = [ctypes.c_void_p, ctypes.c_int]
        return self.lib.Altaircam_put_RealTime(handle, 1 if on else 0)

    def frame_count(self, handle):
        """The library's own count of frames since the stream started (get_FrameRate's
        total), or None if it will not say: set against the frames pulled, it tells
        frames the library had but never handed over from frames it never had."""
        frames, ms, total = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        self.lib.Altaircam_get_FrameRate.argtypes = [ctypes.c_void_p] + [ctypes.POINTER(ctypes.c_uint)] * 3
        hr = self.lib.Altaircam_get_FrameRate(handle, ctypes.byref(frames), ctypes.byref(ms), ctypes.byref(total))
        return None if hr < 0 else total.value

    def exposure_range(self, handle):
        """(shortest, longest) exposure in seconds the library allows."""
        lo, hi, default = ctypes.c_uint(), ctypes.c_uint(), ctypes.c_uint()
        self.lib.Altaircam_get_ExpTimeRange(handle, ctypes.byref(lo), ctypes.byref(hi), ctypes.byref(default))
        return lo.value / 1e6, hi.value / 1e6

    def st4(self, handle, direction, ms):
        """A guiding pulse out of the camera's ST4 port: 0 north, 1 south,
        2 east, 3 west, 4 stop. Below zero is a refusal."""
        self.lib.Altaircam_ST4PlusGuide.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint]
        return self.lib.Altaircam_ST4PlusGuide(handle, direction, ms)

    def st4_busy(self, handle):
        """True while a pulse is going (S_OK), False once none is (S_FALSE),
        None when the library cannot say (an error): never taken for ended."""
        self.lib.Altaircam_ST4PlusGuideState.argtypes = [ctypes.c_void_p]
        hr = self.lib.Altaircam_ST4PlusGuideState(handle)
        return None if hr < 0 else hr == 0

    def close(self, handle):
        # The stream is stopped before the camera is closed, as altair.py does
        # for the main camera: on 1-2 December 2026 the guider hung inside
        # Altaircam_Close three times, each after a fault with the stream running.
        try:
            self.lib.Altaircam_Stop.argtypes = [ctypes.c_void_p]
            self.lib.Altaircam_Stop(handle)
        except AttributeError:
            pass
        self.lib.Altaircam_Close(handle)


NOT_READY = 0x80004005     # E_FAIL: this legacy library's answer while no frame is ready
PENDING = 0x8000000A       # E_PENDING: the newer libraries' answer for the same

# The library's events (altaircam.h), as the probe names them.
EVENTS = {0x0001: "exposure changed", 0x0004: "image", 0x0005: "still image", 0x0007: "trigger failed",
          0x0080: "error", 0x0081: "disconnected", 0x0082: "no frame timeout", 0x0085: "no packet timeout"}


def hresult(hr):
    """A library return code as its hex and name."""
    names = {0: "S_OK", 1: "S_FALSE", 0x8000FFFF: "E_UNEXPECTED", 0x80004001: "E_NOTIMPL",
             0x80070057: "E_INVALIDARG", 0x80004005: "E_FAIL", 0x8000000A: "E_PENDING",
             0x8001010E: "E_WRONG_THREAD", 0x80004003: "E_POINTER", 0x80070005: "E_ACCESSDENIED", 0x8007000E: "E_OUTOFMEMORY",
             0x800700AA: "E_BUSY", 0x8001011F: "E_TIMEOUT"}
    code = hr & 0xFFFFFFFF
    return f"0x{code:08x}" + (f" {names[code]}" if code in names else "")


DIRECTIONS = {"north": 0, "south": 1, "east": 2, "west": 3}
STOP = 4


class GuideCamera:
    """The guide camera opened: frame(seconds) gives one 8-bit frame taken
    wholly at that exposure. The first frame after a change of exposure was
    still taken at the old one (2 November 2026: at 10 ms the first read 17,
    as at 1 ms, the next 151), so frames that began before the change are
    let go."""

    def __init__(self, driver=None, clock=time.monotonic, sleep=time.sleep, role="use", run=None, size=None, raw=False,
                 speed=None, roi=None, roi_at=None, speed_first=False):
        import guider
        # The guide camera's lock, taken before it is opened and let go only
        # after it is closed: no two commands ever use it, or its ST4 port, at once.
        self.owned = guider.Ownership(run, role).__enter__()
        try:
            self.driver = driver or Driver()
            self.clock, self.sleep = clock, sleep
            found = [c for c in self.driver.cameras() if c[0] == MODEL]
            if not found:
                refuse(f"No guide camera ({MODEL}, USB {USB_ID}) found. Is it plugged in? This is the one model TelescopeYoke takes a picture with "
                       "itself; any other is looked at in PHD2.")
            if driver is None and (node := shut_out()):
                refuse(f"The guide camera is there, and this user may not open it ({node}). ./install.sh adds the rule that lets "
                       "them (/etc/udev/rules.d/90-ty-guidecam.rules).")
            opened = {k: v for k, v in (("size", size), ("raw", raw), ("roi", roi), ("roi_at", roi_at),
                                        ("speed", speed if speed_first else None))
                      if v is not None and v is not False}
            self.handle = None
            self.handle, self.size = self.driver.open(found[0][1], **opened)
            if speed is not None and not speed_first:
                self.driver.speed(self.handle, speed)
            self.seconds = None
        except BaseException:
            if getattr(self, "handle", None) is not None:   # opened, then refused: close it before the lock goes
                self.driver.close(self.handle)
            self.owned.__exit__(None, None, None)
            raise

    def frame(self, seconds, gain=None):
        if gain is not None and (self.driver.gain(self.handle, gain) or 0) < 0:
            refuse(f"The guide camera's library refused gain {gain}.")
        if seconds != self.seconds:
            if (self.driver.exposure(self.handle, seconds) or 0) < 0:
                refuse(f"The guide camera's library refused a {seconds:g} s exposure.")
            self.seconds = seconds
        asked = self.clock()
        while True:
            got = self.driver.pull(self.handle)
            now = self.clock()
            if got and now - asked >= seconds:
                width, height, data = got
                return np.frombuffer(data, np.uint8).reshape(height, width).copy()
            if now - asked > seconds + WAIT_S:
                last = getattr(self.driver, "pull_error", None)
                refuse(f"The guide camera sent no frame within {seconds + WAIT_S:.0f} s"
                       + (f" (the library last said {hresult(last)})." if last is not None else "."))
            if not got:
                self.sleep(0.02)

    def timed_frame(self, seconds, gain=None, wall=time.time):
        """One frame from the video stream and its times (UTC seconds): its
        exposure's start, midpoint and arrival, taking the readout as
        instant. frame() lets go of any frame that began before it was
        asked for, so a frame never mixes in a pulse sent before it. The
        stream, not software trigger mode: at 2 x 2 binning and USB speed 0
        it sent 149 of 150 2 s frames in 5 minutes (6 November 2026);
        trigger mode was not tried that way. A frame identical to the one
        before is let go."""
        repeats = 0
        for _ in range(DUPLICATES + 1):
            frame = self.frame(seconds, gain)
            arrived = wall()
            digest = hash(frame.tobytes())
            if digest != getattr(self, "_last_digest", None):
                self._last_digest = digest
                return frame, {"start": arrived - seconds, "mid": arrived - seconds / 2, "arrived": arrived}
            repeats += 1
        # The library has no frame number to tell a stale buffer from a new
        # frame; the same bytes this many times running is a camera fault.
        refuse(f"The guide camera sent the same frame {repeats + 1} times running.")

    def pulse(self, direction, seconds):
        """One ST4 pulse, waited out: the call returns only once the camera
        says it has ended. Still going 1 s past its length is a fault."""
        if self.driver.st4(self.handle, DIRECTIONS[direction], int(round(seconds * 1000))) < 0:
            refuse("The guide camera refused to send an ST4 pulse.")
        end = self.clock() + seconds + 1
        self.sleep(seconds)
        while True:
            busy = self.driver.st4_busy(self.handle)
            if busy is None:
                stopped = self.stop_pulse()
                refuse(f"The guide camera could not say whether its ST4 pulse {direction} had ended"
                       + ("; a stop was sent." if stopped else ", and refused the stop: the mount may still be "
                          "turning at the guide rate."))
            if not busy:
                return
            if self.clock() > end:
                stopped = self.stop_pulse()
                refuse(f"The guide camera's ST4 pulse {direction} did not end 1 s after its {seconds:.2f} s"
                       + ("." if stopped else ", and the camera refused the stop."))
            self.sleep(0.02)

    def stop_pulse(self):
        """Any pulse ended; whether the camera took the stop."""
        return (self.driver.st4(self.handle, STOP, 0) or 0) >= 0

    def close(self):
        try:
            self.driver.close(self.handle)
        finally:
            self.owned.__exit__(None, None, None)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def keep(frame, seconds, gain, folder=None, now=None):
    """The frame as a FITS file under frames/guide/, with its exposure."""
    from astropy.io import fits
    folder = Path(folder or FOLDER)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"guide-{(now or datetime.now()):%Y%m%d-%H%M%S-%f}.fits"
    header = fits.Header({"EXPTIME": seconds, "INSTRUME": MODEL, "GAIN": gain if gain is not None else -1})
    fits.writeto(path, frame, header, overwrite=True)
    return path


def to_look_at(frame, folder=None):
    """The newest frame beside the kept ones as a picture, stretched so that faint stars show."""
    from PIL import Image
    low, high = np.percentile(frame, (1, 99.8))
    path = Path(folder or FOLDER) / "latest.jpg"
    Image.fromarray((np.clip((frame - low) / max(high - low, 1), 0, 1) * 255).astype("uint8")).save(path, quality=90)
    return path


def library():
    """The pretend telescope's guide camera in the demo, else None: the real one's own library."""
    if not config.DEMO:
        return None
    import simulator
    return simulator.GuideLibrary()


def probe(cam, exposures, trigger=False, speed=None, window=12.0, realtime=False, say=print):
    """When frames arrive at each exposure: the camera's frames counted for
    `window` seconds after the exposure is set, video or triggered, at the
    given USB speed. For finding why long exposures send nothing."""
    d, h = cam.driver, cam.handle
    if speed is not None:
        d.speed(h, speed)
    now, most = d.speed(h)
    say(f"USB speed {now} of {most}; {'software trigger' if trigger else 'video'} mode; "
        f"frames {cam.size[0]} x {cam.size[1]}")
    if trigger:
        say(f"  trigger mode: {d.triggered(h, True)}")
    if realtime:
        say(f"  real-time mode: {hresult(d.realtime(h, True))}")
    counted = getattr(d, "frame_count", lambda h: None)
    events = getattr(d, "events", None)
    for seconds in exposures:
        hr = d.exposure(h, seconds)
        if hr is not None and hr < 0:
            say(f"{seconds:g} s: the library refused the exposure, {hresult(hr)}")
            continue
        while d.pull(h):
            pass
        began = cam.clock()
        seen = len(events) if events is not None else 0
        errors, total = getattr(d, "pull_errors", 0), counted(h)
        arrivals, levels, shapes, digests, repeats = [], [], set(), None, 0
        if trigger:
            say(f"  trigger: {d.trigger(h)}")
        while cam.clock() - began < window:
            got = d.pull(h)
            if got:
                arrivals.append(cam.clock() - began)
                levels.append(np.frombuffer(got[2], np.uint8).mean())
                shapes.add(f"{got[0]} x {got[1]}")     # what really came, a window included
                # The same bytes again is a stale buffer, not a new exposure:
                # even capped, a new frame's noise differs.
                digest = hash(got[2])
                repeats += digest == digests
                digests = digest
                if trigger:
                    d.trigger(h)
            else:
                cam.sleep(0.01)
        gaps = np.diff([0.0] + arrivals + [window])     # the wait after the last frame counts too
        say(f"{seconds:g} s: {len(arrivals)} frames in {window:g} s"
            + (f", at {', '.join(f'{a:.2f}' for a in arrivals[:8])} s; gaps up to {gaps.max():.2f} s, "
               f"{int((gaps[1:-1] > 2 * seconds).sum())} over {2 * seconds:g} s; {repeats} repeated; "
               f"levels {', '.join(f'{v:.1f}' for v in levels[:8])}; frames {', '.join(sorted(shapes))}"
               if arrivals else ""))
        errors = getattr(d, "pull_errors", 0) - errors
        after = counted(h)
        library = f"the library counted {after - total}" if None not in (total, after) else "no library count"
        say(f"  {library}; {errors} pull errors" + (f", the last {hresult(d.pull_error)}" if errors else ""))
        if events is not None:
            say_events(events[seen:], began, say)


def say_events(got, began, say):
    """What the library reported in a window: a count of each event, and
    when each one that was not an image came."""
    if not got:
        say("  library events: none")
        return
    counts = {}
    for _, kind in got:
        counts[kind] = counts.get(kind, 0) + 1
    say("  library events: " + ", ".join(f"{EVENTS.get(k, hex(k))} {n}" for k, n in sorted(counts.items())))
    other = [(t - began, k) for t, k in got if k not in (0x0001, 0x0004)]
    if other:
        say("  at " + ", ".join(f"{t:.2f} s {EVENTS.get(k, hex(k))}" for t, k in other[:20])
            + (f" (and {len(other) - 20} more)" if len(other) > 20 else ""))



def wheel_test(cam, wheel, minutes=10.0, seconds=2.0, every=15.0, say=print):
    """The guide camera and the filter wheel together (autoguiding.md,
    hardware step 1): guide frames for `minutes` while the wheel turns to
    the next filter every `every` seconds, round all of them. Passes with
    at least 90 % of the frames, no gap over twice the exposure, no error
    from the camera's library, and every turn of the wheel arriving.
    True if it passed."""
    import threading
    import sxwheel
    d, h = cam.driver, cam.handle
    d.exposure(h, seconds)
    while d.pull(h):
        pass
    window = minutes * 60
    began = cam.clock()
    seen = len(getattr(d, "events", []))
    moves, stop = [], threading.Event()

    def turn():
        _, total = wheel.status()
        filt = 0
        while not stop.wait(every):
            filt = filt % max(total, 1) + 1
            t = cam.clock() - began
            try:
                wheel.move(filt)
                moves.append((t, filt, cam.clock() - began - t, None))
            except sxwheel.WheelError as e:
                moves.append((t, filt, None, str(e)))

    arrivals = []
    mover = threading.Thread(target=turn, daemon=True)
    mover.start()
    last_said = 0
    try:
        while cam.clock() - began < window:
            if d.pull(h):
                arrivals.append(cam.clock() - began)
            else:
                cam.sleep(0.01)
            if cam.clock() - began - last_said >= 60:
                last_said = cam.clock() - began
                say(f"  {last_said / 60:.0f} min: {len(arrivals)} frames, {sum(1 for m in moves if not m[3])} "
                    f"turns arrived, {sum(1 for m in moves if m[3])} failed")
    finally:
        stop.set()
        mover.join(timeout=every + sxwheel.TIMEOUT)
    expected = int(window // seconds)
    gaps = np.diff([0.0] + arrivals) if arrivals else np.array([window])
    long_gaps = int((gaps[1:] > 2 * seconds).sum()) if len(gaps) > 1 else 0
    errors = [k for _, k in getattr(d, "events", [])[seen:] if k >= 0x0080]
    failed = [m for m in moves if m[3]]
    visited = {m[1] for m in moves if not m[3]}
    say(f"guide camera: {len(arrivals)} of {expected} {seconds:g} s frames in {minutes:g} min "
        f"({100 * len(arrivals) / max(expected, 1):.0f} %), gaps up to {gaps.max():.2f} s, "
        f"{long_gaps} over {2 * seconds:g} s; library errors: {len(errors)}")
    say(f"filter wheel: {len(moves) - len(failed)} of {len(moves)} turns arrived, filters reached "
        f"{sorted(visited)}" + (f"; slowest {max(m[2] for m in moves if not m[3]):.1f} s" if visited else ""))
    for t, filt, _, why in failed[:10]:
        say(f"  at {t:.0f} s, to filter {filt}: {why}")
    passed = (len(arrivals) >= 0.9 * expected and long_gaps == 0 and not errors and not failed
              and len(visited) >= 7)
    say("PASSED" if passed else "FAILED")
    return passed


MOVED = 4.0        # arcseconds an axis must turn beyond the still reading to count as moved




def install(say=print, fetch=None, run=subprocess.run):
    """The legacy library fetched from the oaCapture project and unpacked into vendor/."""
    if LIBRARY.exists():
        say(f"already installed: {LIBRARY}")
        return LIBRARY
    import requests
    fetch = fetch or (lambda url: requests.get(url, timeout=60).content)
    VENDOR.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as scratch:
        deb = Path(scratch) / "legacy.deb"
        deb.write_bytes(fetch(PACKAGE))
        run(["dpkg-deb", "-x", str(deb), scratch], check=True)
        found = next(Path(scratch).rglob(LIBRARY.name), None)
        if found is None:
            refuse(f"The package from {PACKAGE} did not hold {LIBRARY.name}.")
        LIBRARY.write_bytes(found.read_bytes())
    say(f"installed {LIBRARY}")
    return LIBRARY






FOCUS_RADIUS = 30    # px (binned) round a star its light is summed within: a disc far out of focus fits
FOCUS_SKY = 8        # px of ring outside that, for the background


def focus_size(frame, where=None):
    """The size of the brightest star (or the one near `where`), in or far out
    of focus: its true half-flux diameter, from all its light within
    FOCUS_RADIUS. guider.measure's box is 13 px, and a star out of focus is a
    faint disc 30 px or more across: there it measured noise specks and said
    1.4 (9 November 2026). Returns (x, y, hfd, snr, peak) or (None, why)."""
    import guider
    from scipy import ndimage
    f = frame.astype(float)
    med, noise = guider.background(f)
    smooth = ndimage.gaussian_filter(f, 3)
    local = ndimage.maximum_filter(smooth, size=9)
    ys, xs = np.nonzero((smooth == local) & (smooth > med + 2 * noise / 10))
    if not len(xs):
        return None, "no star above the background"
    h, w = f.shape
    r_out = FOCUS_RADIUS + FOCUS_SKY
    inside = (xs >= r_out) & (ys >= r_out) & (xs < w - r_out) & (ys < h - r_out)
    xs, ys = xs[inside], ys[inside]
    if not len(xs):
        return None, "no star away from the edge"
    if where is not None:
        near = np.hypot(xs - where[0], ys - where[1]) < 20
        if near.any():
            xs, ys = xs[near], ys[near]
    k = int(np.argmax(smooth[ys, xs]))
    cx, cy = int(xs[k]), int(ys[k])
    cut = f[cy - r_out:cy + r_out + 1, cx - r_out:cx + r_out + 1]
    yy, xx = np.mgrid[-r_out:r_out + 1, -r_out:r_out + 1]
    r = np.hypot(xx, yy)
    ring = cut[(r > FOCUS_RADIUS) & (r <= r_out)]
    bg = float(np.median(ring))
    sky_noise = max(float(np.median(np.abs(ring - bg))) * 1.4826, 0.5)
    disc = r <= FOCUS_RADIUS
    signal = (cut - bg)[disc]
    flux = float(signal.sum())
    snr = flux / (sky_noise * float(np.sqrt(disc.sum()))) if flux > 0 else 0.0
    if snr < guider.SNR_FIND:
        return None, f"the brightest star's SNR is {snr:.1f}, under {guider.SNR_FIND}"
    # Centre on the light itself, then the radius holding half of it.
    pos = np.clip(signal, 0, None)
    mx = float((pos * xx[disc]).sum() / pos.sum())
    my = float((pos * yy[disc]).sum() / pos.sum())
    rr = np.hypot(xx[disc] - mx, yy[disc] - my)
    order = np.argsort(rr)
    half = np.searchsorted(np.cumsum(signal[order]), flux / 2)
    hfd = 2 * float(rr[order][min(half, len(order) - 1)])
    return (cx + mx, cy + my, hfd, snr, float(cut.max())), ""


def focus_aid(cam, seconds, minutes, gain=None, say=print, speak=None):
    """Hand focus of the guide scope: the brightest star's half-flux
    diameter each frame (focus_size, which sees a star far out of focus as
    well as a sharp one), said aloud as a number (one decimal) and nothing
    else but "no stars"; printed with the best so far. The same star is
    followed while it can be. Nothing moves but the person's hand on the
    focuser."""
    if speak is None:
        from host import speak
    end, best, where = time.monotonic() + 60 * minutes, None, None
    say(f"guide scope focus: {seconds:g} s frames for {minutes:g} min; a smaller number is better")
    while time.monotonic() < end:
        frame = cam.frame(seconds, gain)
        found, why = focus_size(frame, where)
        if found is None:
            where = None
            say(f"{time.strftime('%H:%M:%S')}  no stars: {why}")
            speak("no stars")
            continue
        x, y, hfd, snr, peak = found
        if where and abs(x - where[0]) + abs(y - where[1]) > 10:
            say(f"{time.strftime('%H:%M:%S')}  another star, at {x:.0f}, {y:.0f}")
        where = (x, y)
        trend = "" if best is None else ("best" if hfd < best else "worse" if hfd > best * 1.1 else "steady")
        best = hfd if best is None else min(best, hfd)
        say(f"{time.strftime('%H:%M:%S')}  HFD {hfd:.1f} px  SNR {snr:.0f}  peak {peak:.0f}  "
            f"best {best:.1f}  {trend}")
        speak(f"{hfd:.1f}")
    say(f"best HFD {best:.1f} px" if best is not None else "no star measured")


def watch_star(args):
    """./ty guidecam star: a guide star found and followed, no pulses (the
    project's own guiding is retired: PHD2 guides)."""
    import guider
    with GuideCamera(role="star", size=GUIDE_SIZE, speed=GUIDE_SPEED) as cam:
        shortest, longest = cam.driver.exposure_range(cam.handle)
        print(f"guide camera exposures {shortest * 1000:g} ms to {longest:g} s")
        rows = guider.watch(cam, args.exposure, args.count, args.gain)
    if args.compare_window and rows:
        # The same star at full resolution, in the widest window that
        # streams (19 November 2026: 512 x 960 at USB speed 0 set before
        # the stream starts), straight after the binned frames: the two
        # wanders, in arcseconds, side by side. No pulses either way.
        w, h = COMPARE_WINDOW
        x, y = rows[-1][1] * 2, rows[-1][2] * 2           # binned pixels to the full sensor's
        at = (int(min(max(x - w / 2, 0), 1280 - w)), int(min(max(y - h / 2, 0), 960 - h)))
        print(f"the same star at full resolution: a {w} x {h} window at {at[0]}, {at[1]}")
        with GuideCamera(role="star", size=0, roi=(w, h), roi_at=at, speed=0, speed_first=True) as cam:
            guider.watch(cam, args.exposure, args.count, args.gain,
                         scale=guider.SCALE / guider.BIN, window=guider.WINDOW * guider.BIN)




ALIGN_FILE = config.DATA / "cache" / "guide-align.json"
ALIGN_FRESH_S = 1800      # the main camera's solve this recent, with the mount not moved since


def align(exposure=2.0, gain=None, say=print):
    """Where the guide scope points against the main camera: one full guide
    frame plate-solved at the guide scope's scale, near the main camera's
    last solve, and the difference between the two centres, in arcminutes
    east-west and north-south. Moves nothing. Kept in cache/guide-align.json
    so a later one shows flexure (the guide scope on its permanent dovetail
    bar since 28 November 2026). Needs the guide camera free, so between
    runs, not while guiding."""
    import math

    import guider
    import records
    import solve
    from planning.targets import last_solve
    main = last_solve()
    if not main:
        raise interface.Refusal("PLATE_SOLVE_FAILED", "No plate solve by the main camera through this light path to compare with.")
    age = time.time() - float(main.get("saved") or 0)
    if age > ALIGN_FRESH_S:
        raise interface.Refusal("PLATE_SOLVE_FAILED", f"The main camera's last solve is {age / 60:.0f} minutes old: solve with "
                                "it first (./ty solve), the mount not moved since.")
    with GuideCamera(role="align") as cam:
        frame = cam.frame(exposure, gain)
        path = keep(frame, exposure, gain, now=datetime.now())
    scale = guider.SCALE / guider.BIN * 960 / frame.shape[0]     # arcsec a pixel at the size read
    height = frame.shape[0] * scale / 3600
    say(f"guide frame {frame.shape[1]} x {frame.shape[0]} kept as {path.name}; solving ({height:.2f} deg high)")
    found = solve.solve(np.asarray(frame, float), main["ra"], main["dec"], radius=5, field=height)
    if not found:
        raise interface.Refusal("PLATE_SOLVE_FAILED", f"The guide frame did not solve near the main camera's aim ({path.name}).")
    east = (found["ra"] - main["ra"]) * math.cos(math.radians(main["dec"])) * 60
    north = (found["dec"] - main["dec"]) * 60
    apart = math.hypot(east, north)
    row = {"saved": time.time(), "guide": {k: found[k] for k in ("ra", "dec", "rotation", "scale")},
           "main": {k: main.get(k) for k in ("ra", "dec", "rotation", "saved")},
           "east_arcmin": round(east, 2), "north_arcmin": round(north, 2), "apart_arcmin": round(apart, 2),
           "frame": path.name}
    records.change(ALIGN_FILE, lambda rows: rows.append(row), empty=[])
    say(f"the guide scope points {abs(east):.1f}' {'east' if east >= 0 else 'west'} and {abs(north):.1f}' "
        f"{'north' if north >= 0 else 'south'} of the main camera: {apart:.1f}' apart "
        f"({apart / 60:.2f} deg; the guide field is {height:.2f} deg high, the main one "
        f"{config.field_height():.2f})")
    return row


def main(argv=None):
    # Each line out as it is printed, so a log being tailed (a run left in
    # the background) shows progress, not nothing until the end
    # (18 November 2026: a guiding calibration's log stayed empty for 5 min).
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="action")
    sub.add_parser("install", help="fetch the library this camera needs")
    s = sub.add_parser("snap", help="one frame, kept under frames/guide/")
    s.add_argument("--exposure", type=float, default=0.5, help="seconds")
    s.add_argument("--gain", type=int, help="the camera's gain, per cent (100 = none)")
    s.add_argument("--count", type=int, default=1, help="frames one after another, each kept")
    a = sub.add_parser("align", help="where the guide scope points against the main camera (moves nothing)")
    a.add_argument("--exposure", type=float, default=2.0, help="seconds")
    a.add_argument("--gain", type=int, default=400, help="the camera's gain, per cent")
    q = sub.add_parser("probe", help="when frames arrive at each exposure, video or triggered")
    q.add_argument("--exposures", default="0.1,0.5,1,2", help="seconds, comma-separated")
    q.add_argument("--trigger", action="store_true", help="software trigger mode instead of video")
    q.add_argument("--speed", type=int, help="the camera's USB speed setting (0 is slowest)")
    q.add_argument("--window", type=float, default=12.0, help="seconds to count frames at each exposure")
    q.add_argument("--size", type=int, help="the library's resolution index (0 is 1280 x 960; higher is smaller)")
    q.add_argument("--raw", action="store_true", help="the sensor's raw data, not the library's converted frames")
    q.add_argument("--roi", help="WIDTHxHEIGHT: only that window from the middle, at full resolution (with --size 0)")
    q.add_argument("--roi-at", help="X,Y: the window's top left corner on the full sensor, instead of the middle")
    q.add_argument("--speed-first", action="store_true", help="set --speed before the stream starts, not after")
    q.add_argument("--realtime", action="store_true", help="the library's real-time mode: only the newest frame")
    k = sub.add_parser("wheeltest", help="the guide camera and the filter wheel together: frames while the wheel turns")
    k.add_argument("--minutes", type=float, default=10.0, help="how long (default 10)")
    k.add_argument("--every", type=float, default=15.0, help="seconds between turns of the wheel")
    w = sub.add_parser("star", help="find a guide star and follow it, no pulses")
    w.add_argument("--count", type=int, default=30, help="frames to follow it through")
    w.add_argument("--compare-window", action="store_true",
                   help="then the same star at full resolution in a 512 x 960 window, the same count")
    f = sub.add_parser("focus", help="hand focus of the guide scope: the guide star's size said aloud each frame")
    f.add_argument("--minutes", type=float, default=10.0, help="how long (default 10)")
    for name in ("star", "focus"):
        sub.choices[name].add_argument("--exposure", type=float, default=2.0, help="guide exposure, seconds (0.5 to 4)")
        sub.choices[name].add_argument("--gain", type=int, help="the camera's gain, per cent (100 = none)")
    args = ap.parse_args(argv)
    if args.action in ("star", "focus") and args.gain is None:
        # [guider] gain, 400 unless set: with none the camera ran at its own
        # default and found no star (20 November 2026, the run's guider and
        # then the Dec test, where gain 400 found it at SNR 47).
        import config
        args.gain = int(config.hardware().get("guider", {}).get("gain", 400))
    if args.action in ("star", "focus") and not 0.5 <= args.exposure <= 4:
        sys.exit("The guide exposure is 0.5 to 4 s.")
    try:
        if args.action == "install":
            install()
            return
        if args.action == "focus":
            with GuideCamera(role="focus", size=GUIDE_SIZE, speed=GUIDE_SPEED) as cam:
                focus_aid(cam, args.exposure, args.minutes, args.gain)
            return
        if args.action == "star":
            watch_star(args)
            return
        if args.action == "wheeltest":
            import sxwheel
            try:
                wheel = sxwheel.Wheel.open()
            except sxwheel.WheelError as e:
                refuse(str(e))
            with wheel, \
                    GuideCamera(role="wheel test", size=GUIDE_SIZE, speed=GUIDE_SPEED) as cam:
                print(f"guide camera {cam.size[0]} x {cam.size[1]}, wheel {wheel.status()}; "
                      f"{args.minutes:g} min, a turn every {args.every:g} s")
                ok = wheel_test(cam, wheel, args.minutes, every=args.every)
            sys.exit(0 if ok else 1)
        if args.action == "probe":
            roi = tuple(int(v) for v in args.roi.lower().split("x")) if args.roi else None
            at = tuple(int(v) for v in args.roi_at.split(",")) if args.roi_at else None
            with GuideCamera(role="probe", size=args.size, raw=args.raw, roi=roi, roi_at=at,
                             speed=args.speed if args.speed_first else None, speed_first=args.speed_first) as cam:
                probe(cam, [float(e) for e in args.exposures.split(",")], args.trigger,
                      None if args.speed_first else args.speed, args.window, args.realtime)
            return
        if args.action == "align":
            align(args.exposure, args.gain)
            return
        with GuideCamera(library(), role=args.action or "find") as cam:
            width, height = cam.size
            print(f"guide camera: {MODEL}, {width} x {height}")
            for n in range(args.count if args.action == "snap" else 0):
                frame = cam.frame(args.exposure, args.gain)
                path = keep(frame, args.exposure, args.gain, now=datetime.now())
                to_look_at(frame)
                print(f"{args.exposure:g} s: level {frame.mean():.1f} of 255 (lowest {frame.min()}, "
                      f"highest {frame.max()}); kept as {path.name}")
    except interface.Refusal as refusal:
        sys.exit(str(refusal))


if __name__ == "__main__":
    main()
