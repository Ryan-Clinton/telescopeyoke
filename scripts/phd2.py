#!/usr/bin/env python3
"""Guiding by PHD2: the guiding program almost everyone uses, on Windows or
Linux, with whatever guide camera and mount connection it already has.

PHD2 has a server for other programs (Tools > Enable Server; port 4400 for
its first instance). Over it this asks PHD2 to guide, dither, pause around a
GoTo and stop, and listens to PHD2's own record of every guide frame, so a
guided run's frames carry the same GUIDED, GUIDERMS and GUIDEMAX as with the
project's own guider. Supervisor answers shoot.py --guide exactly as
guider.Supervisor did; it is the only guider since 22 December 2026, with
phd2_address = "HOST:PORT" (127.0.0.1:4400 unless set).

    ./ty phd2 status        what PHD2 says it is doing; changes nothing
    ./ty phd2 guide         guides where the mount points, with no imaging
    ./ty phd2 strength ra 0.5   how much of each error PHD2 corrects (0.2 to 1), while it guides; no
                            figure: what it is now
    ./ty phd2 sim           PHD2 on its own simulator; no camera or mount
    ./ty phd2 gpcam         PHD2 looping on the real guide camera; no mount

PHD2 keeps its own calibration, guide star, exposure and Dec guide mode:
this never changes them (`strength` changes only the one figure named). It needs its camera and mount connected in PHD2
first. Built to PHD2's published protocol (EventMonitoring). What is proven:
docs/validation.md, "Guiding by PHD2".
"""
import config
import argparse
import collections
import contextlib
import itertools
import json
import math
import os
import re
import socket
import sys
import threading
import time
from pathlib import Path

from interface import Refusal

PORT = 4400
SETTLE = {"pixels": 1.5, "time": 10, "timeout": 420}    # PHD2's own settle test, as NINA's, but 300 s: after its calibration PHD2 starts the star ~30 px off and took over 90 s to pull it in (18 Dec 2026); 420 since 1 Jan 2027: after the tube changes sides RA stands still for over a minute in its slack, the star was 60 px off, and 300 s ran out as it came in
LOST_WAIT_S = 300          # lost or stopped this long while a frame waits: guided imaging stops
CALL_S = 15.0
EXPOSURE_MS = 2000         # what the guide camera ran all night at before PHD2 (docs/guide-camera-fault.md)
READOUT_S = 2.0            # a guide frame's download and pulses on top of its exposure
GAP_FACTOR = 2.0           # a gap between guide steps longer than this many cycles is time unguided


def unguided(times, start, end, cycle):
    """Seconds of start..end with no guide step near enough: every stretch
    between steps (and from the start to the first, and the last to the
    end) longer than GAP_FACTOR cycles counts, less the one cycle a step
    would cover. `cycle` is what the guider is set to, never read from the
    gaps themselves, which a stalled stream would make long."""
    marks = [start] + sorted(t for t in times if start <= t <= end) + [end]
    return sum((b - a) - cycle for a, b in zip(marks, marks[1:]) if b - a > GAP_FACTOR * cycle)


CAMERA_STALLED = "the camera has not completed"      # in PHD2's alert when a guide frame never comes
WOULD_NOT_CONNECT = "PHD2's camera and mount would not connect"
DRIVER_RESTARTS = 2         # a run restarts the guide camera's driver this many times at most
STALL_LOOK_S = 300          # an alert this long before a recovery is why it is needed (LOST_WAIT_S and to spare)


class Fault(Refusal):
    """PHD2 cannot guide as asked: guided imaging stops (a Refusal, as
    guider.Fault is, so shoot.py ends the guided run the same way)."""

    def __init__(self, message):
        super().__init__("INVALID_REQUEST", message)


class Phd2:
    """One connection to PHD2's server: calls and their answers, and every
    event PHD2 sends, kept with the time it came."""

    def __init__(self, address="127.0.0.1:4400", timeout=5.0):
        host, _, port = address.rpartition(":")
        self.address = address
        try:
            self.sock = socket.create_connection((host or "127.0.0.1", int(port or PORT)), timeout=timeout)
        except OSError as error:
            raise Refusal("INVALID_REQUEST", f"PHD2 is not answering at {address} ({error}). Start PHD2 and turn "
                          "on its server (Tools > Enable Server).") from None
        self.sock.settimeout(None)
        self.ids = itertools.count(1)
        self.answers, self.events = {}, collections.deque(maxlen=20000)
        self.changed = threading.Condition()
        self.closed = False
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        pending = b""
        try:
            while True:
                data = self.sock.recv(65536)
                if not data:
                    break
                pending += data
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    try:
                        message = json.loads(line)
                    except ValueError:
                        continue
                    with self.changed:
                        if "jsonrpc" in message and "id" in message:
                            self.answers[message["id"]] = message
                        elif "Event" in message:
                            message["_seen"] = time.time()
                            self.events.append(message)
                        self.changed.notify_all()
        except OSError:
            pass
        with self.changed:
            self.closed = True
            self.changed.notify_all()

    def call(self, method, params=None, timeout=CALL_S):
        ident = next(self.ids)
        request = {"method": method, "id": ident}
        if params is not None:
            request["params"] = params
        self.sock.sendall((json.dumps(request) + "\r\n").encode())
        end = time.monotonic() + timeout
        with self.changed:
            while ident not in self.answers:
                left = end - time.monotonic()
                if left <= 0 or self.closed:
                    raise Fault(f"PHD2 did not answer {method}" + (" (the connection closed)" if self.closed else ""))
                self.changed.wait(left)
            answer = self.answers.pop(ident)
        if "error" in answer:
            raise Fault(f"PHD2 refused {method}: {answer['error'].get('message', answer['error'])}")
        return answer.get("result")

    def wait_event(self, names, since, timeout):
        """The first event named in `names` that came after `since`, or None."""
        end = time.monotonic() + timeout
        with self.changed:
            while True:
                for event in self.events:
                    if event["_seen"] >= since and event["Event"] in names:
                        return event
                left = end - time.monotonic()
                if left <= 0 or self.closed:
                    return None
                self.changed.wait(min(left, 1.0))

    def steps(self, start, end):
        """GuideStep and StarLost events seen between two times."""
        with self.changed:
            return [e for e in self.events
                    if e["Event"] in ("GuideStep", "StarLost") and start <= e.get("Timestamp", e["_seen"]) <= end]

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def address():
    # The demo guides through PHD2's own simulator (instance 2, port 4401),
    # never the person's PHD2 on 4400, which drives the real mount (22
    # December 2026: a demo guided run would have used it, or started one
    # with the rig's own profile).
    if config.DEMO:
        return f"127.0.0.1:{PORT + SIM_INSTANCE - 1}"
    return str(config.hardware().get("guider", {}).get("phd2_address") or f"127.0.0.1:{PORT}")


class Supervisor:
    """guider.Supervisor's part, done by PHD2: started (or one already
    guiding used), paused around every GoTo and guiding again after, the
    Dec creep off while it guides, settled before each frame, each frame's
    guiding measured from PHD2's guide steps, dithers by PHD2. Every way it
    gives up is a Fault: a guided run never carries on unguided."""

    def __init__(self, exposure=2.0, say=print, site=None, dec_one_way=None, link=None, settle=None, profile=None):
        self.say, self.site = say, site
        # The profile expected: the simulator's for `phd2 sim` and in the demo
        # (which guides only through PHD2's simulator), the rig's otherwise.
        self.profile = profile or ("Simulator" if config.DEMO else None)
        self.settle_rule = dict(SETTLE, **(settle or {}))
        self.link = link
        self.launched = self.active = False
        self.locked = None          # the watch's reason, once MOTION_LOCKED appeared
        self.watching = None
        self.restarts = 0
        self.scale = None
        self.cycle = 2.0 + READOUT_S
        # One-way Dec asked for is set in PHD2 (set_dec_guide_mode, its own
        # North/South modes), never only logged: _connect sets it or refuses.
        self.dec_one_way = dec_one_way
        self.app = None             # a PHD2 this run started itself (_launch), ended by stop()
        self.move_failed = None     # why the last move failed: guiding is not started again
        self.driver_restarts = 0    # the guide camera's driver started afresh by this run (_fresh_camera)

    # -- the mount's Dec creep: off while PHD2 owns Dec (as guider.Supervisor)

    def creep_off(self):
        import mount
        try:
            mount.Mount(watch=False).dec_creep(0)
        except (OSError, SystemExit) as problem:
            raise Fault(f"The Dec creep could not be turned off for guiding ({problem}).") from None

    def creep_back(self):
        import mount
        try:
            scope = mount.Mount(watch=False)
            if self.site:
                scope.apply_drift_correction(self.site)
        except (OSError, SystemExit, KeyError, ValueError) as problem:
            self.say(f"  guide: the Dec creep could not be put back ({problem})")

    # -- PHD2

    def _connect(self):
        if self.link is None:
            try:
                self.link = Phd2(address())
            except Refusal as refusal:
                if not self._launch():
                    raise Fault(refusal.message) from None
        # Which PHD2 equipment profile, camera and mount, before anything is
        # connected or set: phd2_profile under [guider], or this rig's own
        # (rig_profile, "TelescopeYoke", with its camera and mount checked).
        # Any other is refused: a PHD2 guiding another telescope would give
        # this rig's frames its guiding.
        profile = (self._quiet_call("get_profile") or {}).get("name")
        wanted = self.profile or config.hardware().get("guider", {}).get("phd2_profile") or (
            RIG_PROFILE if sys.platform != "win32" else self._only_profile())
        if profile != wanted:
            raise Fault(f"PHD2's equipment profile is {profile!r}, not {wanted!r} (phd2_profile under [guider]): "
                        "not this rig's guiding.")
        kit = self._quiet_call("get_current_equipment") or {}
        if wanted == RIG_PROFILE:
            import indimount
            expected = {"camera": f"INDI Camera [{GPCAM_DEVICE}]", "mount": f"INDI Mount [{indimount.DEVICE}]"}
            for part, name in expected.items():
                if (kit.get(part) or {}).get("name") != name:
                    raise Fault(f"PHD2's {part} is {(kit.get(part) or {}).get('name')!r}, not {name!r}: "
                                "not this rig's guiding.")
        if not self.link.call("get_connected"):
            # Its own equipment profile's camera and mount, connected through
            # its server: no one at its window.
            try:
                self.link.call("set_connected", [True])
            except Fault:
                pass
            if not self.link.call("get_connected"):
                raise Fault(f"{WOULD_NOT_CONNECT} (its equipment profile).")
        self.scale = float(self.link.call("get_pixel_scale") or 0) or None
        names = ", ".join(f"{part} {(kit.get(part) or {}).get('name')}" for part in ("camera", "mount")
                          if (kit.get(part) or {}).get("name"))
        self.identity = f"PHD2 (profile {profile or 'unnamed'}{'; ' + names if names else ''})"
        if self.dec_one_way:
            mode = {"north": "North", "south": "South"}.get(str(self.dec_one_way).lower())
            if not mode:
                raise Fault(f"--dec-one-way {self.dec_one_way!r}: PHD2 takes north or south.")
            self.link.call("set_dec_guide_mode", {"mode": mode})
            if self.link.call("get_dec_guide_mode") != mode:
                raise Fault(f"PHD2 did not take Dec guide mode {mode}: not guiding the other way.")
            self.say(f"  guide: PHD2's Dec guide mode set to {mode}")
        # The guide cycle PHD2 is set to, not one read from the gaps it leaves.
        exposure = self._quiet_call("get_exposure")
        self.cycle = (float(exposure) / 1000 if exposure else 2.0) + READOUT_S

    def _only_profile(self):
        """On Windows PHD2 is the person's own, its camera and mount chosen in it by them (this rig's own profile reaches them by INDI,
        which is not on Windows). With one profile there is nothing to mix up; with more they say which is this telescope's."""
        names = [p.get("name") for p in self._quiet_call("get_profiles") or []]
        if len(names) == 1:
            return names[0]
        raise Fault(f"PHD2 has {len(names)} equipment profiles ({', '.join(map(str, names))}): say in Settings which one is this telescope's "
                    "(PHD2's equipment profile).")

    def _launch(self):
        """No PHD2 answering at a local address: this run starts one itself
        (hidden, its own folder cache/phd2-home), with this rig's equipment
        profile, and ends it at the run's end. False when the address is
        another computer's (nothing is started there)."""
        host, _, port_text = address().rpartition(":")
        if host not in ("", "127.0.0.1", "localhost"):
            return False
        instance = int(port_text or PORT) - PORT + 1
        self.say(f"  guide: no PHD2 answering at {address()}; starting one (instance {instance})")
        if config.DEMO:     # the simulator's camera and mount, never the rig's
            self.app, port = _hidden_phd2(SIM_INSTANCE, SIM_PROFILE, "phd2-sim-home")
        else:
            self.app, port = _hidden_phd2(instance, rig_profile() if sys.platform != "win32" else {}, "phd2-home")
        for _ in range(120):
            try:
                self.link = Phd2(f"127.0.0.1:{port}")
                if sys.platform == "win32" and not config.DEMO:
                    return True     # the person's own PHD2, at their own exposure
                if config.DEMO:     # as sim() sets it: the simulator's star is lost at its default
                    self.link.call("set_exposure", [1000])
                else:
                    self._our_exposure()
                return True
            except Refusal:
                time.sleep(0.5)
        _end(self.app)
        self.app = None
        if sys.platform == "win32" and not config.DEMO:
            raise Fault("PHD2 was started but its server did not answer: turn on Tools > Enable Server in PHD2, once.")
        raise Fault("PHD2 was started but its server did not answer "
                    f"(cache/{'phd2-sim-home' if config.DEMO else 'phd2-home'}/phd2.log).")

    def _our_exposure(self):
        """The rig's guide exposure, in the PHD2 this run started; guiding goes on at PHD2's own if it says no."""
        try:
            self.link.call("set_exposure", [EXPOSURE_MS])
            # Not read back here: for a moment after it starts PHD2 answers 0 (its guide log says what it used).
            self.say(f"  guide: PHD2's exposure set to {EXPOSURE_MS / 1000:g} s")
        except (Fault, Refusal) as problem:
            self.say(f"  guide: PHD2 kept its own exposure ({problem})")

    def _quiet_call(self, method):
        try:
            return self.link.call(method)
        except Fault:
            return None

    def _guide(self, why):
        """PHD2 guiding and settled, with its own calibration (made if it has
        none) and a star it chooses itself."""
        self._unless_locked()
        since = time.time()
        self.link.call("guide", {"settle": self.settle_rule, "recalibrate": False})
        done = self.link.wait_event(("SettleDone",), since, self.settle_rule["timeout"] + 300)
        if done is None or done.get("Status", 0) != 0:
            self._unless_locked()       # stopped by the lock's watch: said as the lock
        if done is None:
            raise Fault(f"PHD2 did not settle {why} in time.")
        if done.get("Status", 0) != 0:
            raise Fault(f"PHD2 could not guide {why}: {done.get('Error') or 'it did not settle'}.")
        self.active = True

    def moved_badly(self, why):
        """The GoTo failed or was cut short: where the mount is is not known,
        so guiding is not started again (after_move and recover refuse)."""
        self.move_failed = str(why) or "unknown"
        self.resume = False

    def _unless_locked(self):
        """The motion lock holds PHD2's pulses too: through INDI they reach
        the mount without Mount.may_move, so PHD2 is stopped and the guided
        run ends while MOTION_LOCKED is there."""
        import mount
        if self.locked or mount.motion_locked():
            stopped = bool(self.link) and self._stop_confirmed()
            self.active = False
            raise Fault("Motion is locked (MOTION_LOCKED): "
                        + ("PHD2 stopped" if stopped else "PHD2 asked to stop, NOT confirmed stopped")
                        + ", guided imaging stops.")

    def _watch_lock(self):
        """MOTION_LOCKED looked for every second while the run lasts, not only
        between frames: a lock made during a long exposure stops PHD2 within a
        second or two, through a link of the watch's own (the run's link is
        not shared between threads). The frame then ends unguided and the run
        stops at its next settle."""
        if self.watching:
            return
        import mount
        self.watching = threading.Event()

        def watch(done=self.watching):
            while not done.wait(1.0):
                if not mount.motion_locked():
                    continue
                self.locked = "MOTION_LOCKED appeared"
                for _ in range(10):         # tried until PHD2 says it has stopped
                    try:
                        own = Phd2(self.link.address, timeout=2.0)
                        try:
                            own.call("stop_capture", timeout=3)
                            if own.call("get_app_state", timeout=3) in ("Stopped", "Looping"):
                                return
                        finally:
                            own.close()
                    except (Fault, Refusal, OSError):
                        pass
                    if done.wait(1.0):
                        return
                self.say("  guide: MOTION_LOCKED: PHD2 did not confirm it had stopped guiding")
                return
        threading.Thread(target=watch, daemon=True, name="phd2-lock").start()

    def _stalled(self, since):
        """PHD2's own word that the guide camera stopped sending pictures (its alert as it gives a frame up)."""
        with self.link.changed:
            return any(e["_seen"] >= since and e["Event"] == "Alert" and CAMERA_STALLED in str(e.get("Msg"))
                       for e in self.link.events)

    def _fresh_camera(self, since=None):
        """The guide camera's driver restarted when PHD2 says the camera stalled after `since` (None: known already),
        so guiding is never asked again of a camera that sends nothing (26 December 2026: three steps were started
        again on a stalled one). True once it is back. Twice a run at most, and never for a lost star."""
        if self.driver_restarts >= DRIVER_RESTARTS or (since is not None and not self._stalled(since)):
            return False
        import indimount
        self.driver_restarts += 1
        return indimount.restart_guide_camera(say=lambda words: self.say(f"  guide: {words}"))

    def start(self):
        try:
            self._connect()
        except Fault as fault:
            # Left hung by an earlier run's stall, it does not connect at all.
            if WOULD_NOT_CONNECT not in fault.message or not self._fresh_camera():
                raise
            self._connect()
        state = self.link.call("get_app_state")
        self.creep_off()
        if state == "Guiding":
            # Adopted guiding is pulses too: the lock is checked as for a start.
            self._unless_locked()
            self.say(f"  guide: PHD2 already guiding at {self.link.address}; using it")
            self.active = True
            self._watch_lock()
            return
        self.say(f"  guide: asking PHD2 at {self.link.address} to guide (its own calibration and star)")
        # Ours from the moment it is asked (a calibration that fails still
        # leaves it ours to stop), and the lock watched from before its
        # calibration, which moves the mount.
        self.launched = True
        self._watch_lock()
        since = time.time()
        try:
            self._guide("at the start")
        except Fault:
            if not self._fresh_camera(since):
                raise
            self._connect()
            self._guide("at the start, its camera's driver restarted")
        self.say(f"  guide: PHD2 guiding{f', {self.scale:.2f} arcsec a guide pixel' if self.scale else ''}")

    def dither(self, size_arcsec, rng):
        """A dither by PHD2 (its own random direction), settled. Returns the
        size in the project's guide pixels (shoot.py says it in arcseconds
        through guider.SCALE) and PHD2's word."""
        import guider
        if not self.scale:
            raise Fault("PHD2 did not say its pixel scale, so a dither cannot be sized.")
        amount = size_arcsec * (0.5 + 0.5 * rng.random()) / self.scale
        since = time.time()
        self.link.call("dither", {"amount": round(amount, 2), "raOnly": False, "settle": self.settle_rule})
        done = self.link.wait_event(("SettleDone",), since, self.settle_rule["timeout"] + 60)
        if done is None or done.get("Status", 0) != 0:
            # The lock's watch stops PHD2, and a dither waiting then fails: said
            # as the lock, not as a dither (22 December 2026, the pretend night).
            self._unless_locked()
            raise Fault(f"PHD2's dither did not settle: {(done or {}).get('Error') or 'no answer'}.")
        return (amount * self.scale / guider.SCALE, 0.0), f"PHD2, {amount:.1f} px, settled in {time.time() - since:.0f} s"

    def before_move(self):
        """PHD2 stopped, so no pulse goes while the mount slews. Before the
        guiding has started (the run's first GoTo), a PHD2 found guiding
        (left from an earlier run) is stopped all the same."""
        self.resume = self.active
        if not self.active:
            # Only a known-safe PHD2 lets the mount slew: none there (the
            # connection refused: nothing listens), or Stopped or Looping
            # (no pulses). Calibrating, LostLock or Guiding is stopped and
            # waited for; one that cannot be reached otherwise is unknown.
            if self.link is None:
                host, _, port_text = address().rpartition(":")
                try:
                    socket.create_connection((host or "127.0.0.1", int(port_text or PORT)), timeout=1.0).close()
                except ConnectionRefusedError:
                    return                  # no PHD2 there: nothing to stop
                except OSError as problem:
                    raise Fault(f"PHD2 at {address()} could not be reached before the move ({problem}): "
                                "not slewing.") from None
                try:
                    self.link = Phd2(address(), timeout=1.0)
                except Refusal as refusal:
                    raise Fault(f"PHD2's state could not be read before the move ({refusal.message}): "
                                "not slewing.") from None
            self.active = self.link.call("get_app_state") not in ("Stopped", "Looping")
        if self.active:
            self.active = False
            if not self._stop_confirmed():
                raise Fault("PHD2 did not stop guiding for the move in 15 s: not slewing under it.")

    def _stop_confirmed(self, wait=15):
        """stop_capture, then True only once PHD2 says Stopped or Looping:
        stop_capture returns before PHD2 has stopped (seen against PHD2
        2.6.14, 16 December 2026: still "Guiding" just after). False when it
        did not say so in `wait` seconds or could not be asked."""
        try:
            self.link.call("stop_capture")
            end = time.monotonic() + wait
            while self.link.call("get_app_state") not in ("Stopped", "Looping"):
                if time.monotonic() > end:
                    return False
                time.sleep(0.2)
            return True
        except Fault:
            return False

    def after_move(self):
        """The creep the GoTo set off again, and PHD2 guiding on a star where
        it now is, if it was guiding before the move."""
        if self.move_failed:
            raise Fault(f"The move failed ({self.move_failed}): PHD2 is not started again.")
        if getattr(self, "resume", False):
            self.resume = False
            self.creep_off()
            self._guide("after the GoTo")

    def settle(self, sleep=time.sleep):
        """True when PHD2 is guiding, its guide steps are coming and it says
        it is not settling (get_settling); False if still settling after its
        settle time; a Fault when it has been lost or stopped LOST_WAIT_S."""
        begun, troubled = time.monotonic(), None
        while True:
            self._unless_locked()
            state = self.link.call("get_app_state")
            now = time.monotonic()
            if state != "Guiding":
                troubled = troubled or now
                if now - troubled > LOST_WAIT_S:
                    raise Fault(f"PHD2 has been {state} for {LOST_WAIT_S / 60:.0f} minutes: guided imaging stops.")
                if state in ("Stopped", "Looping") and self.restarts < 1:
                    self.recover(f"PHD2 {state.lower()}")
                    begun, troubled = time.monotonic(), None
                    continue
            else:
                recent = [e for e in self.link.steps(time.time() - 3 * 60, time.time()) if e["Event"] == "GuideStep"][-3:]
                # The newest step fresh too: a stream that has stopped cannot
                # pass on steps from before it stopped.
                fresh = recent and time.time() - recent[-1].get("Timestamp", recent[-1]["_seen"]) <= GAP_FACTOR * self.cycle
                troubled = None
                # Kept across frames (settle gives up on each frame sooner):
                # "Guiding" with no guide step coming is a fault of its own, as
                # a stopped PHD2 is, never frame after frame taken unguided.
                self.silent_since = None if fresh else (getattr(self, "silent_since", None) or now)
                if self.silent_since is not None:
                    if now - self.silent_since > LOST_WAIT_S:
                        raise Fault(f"PHD2 says it is guiding but has sent no guide step for "
                                    f"{LOST_WAIT_S / 60:.0f} minutes: guided imaging stops.")
                # Settled is PHD2's own word (get_settling, after its start or
                # a dither), not a test of our own on its guide steps.
                if fresh and self._quiet_call("get_settling") is False:   # unknown is not settled
                    return True
                if now - begun > self.settle_rule["time"] * 3:
                    return False
            sleep(0.5)

    def recover(self, why):
        if self.move_failed:
            raise Fault(f"PHD2 {why} after a failed move ({self.move_failed}): guided imaging stops.")
        if self.restarts >= 1:
            raise Fault(f"PHD2 failed again ({why}): guided imaging stops.")
        self.restarts += 1
        self.say(f"  guide: {why}; asking PHD2 to guide again, once")
        self.creep_off()
        # Its camera may have been disconnected by PHD2 itself (a GPCAM frame
        # stalled past 16 s, 18 December 2026): reconnected first, as at the start, its driver
        # started afresh when it was a stall, which reconnecting alone does not clear.
        since = time.time()
        fresh = self._fresh_camera(since - STALL_LOOK_S)
        try:
            self._connect()
            self._guide("after a fault")
        except Fault:
            if fresh or not self._fresh_camera(since):
                raise
            self._connect()
            self._guide("after a fault, its camera's driver restarted")

    def during(self, start, end):
        """How guiding went from `start` to `end` (UTC seconds), in the keys
        guider.Supervisor.during gives: RMS and largest error in arcseconds
        from PHD2's raw distances, seconds without the star, coverage."""
        rows = self.link.steps(start - 1, end)
        steps = sorted((e.get("Timestamp", e["_seen"]), math.hypot(e.get("RADistanceRaw", 0), e.get("DECDistanceRaw", 0)))
                       for e in rows if e["Event"] == "GuideStep")
        rejected = sum(1 for e in rows if e["Event"] == "StarLost")
        # Arcseconds only from a pixel scale PHD2 gave: never an assumed 1"/px.
        moved = [d for t, d in steps if t >= start]
        errors = [d * self.scale for d in moved] if self.scale else []
        # Time unguided, from the steps' own times against the cycle PHD2 is
        # set to: every stretch between steps (and from the frame's start to
        # the first, and the last to its end) longer than GAP_FACTOR cycles
        # counts, less the one cycle a step would cover. Never judged from
        # the gaps themselves, which a stalled PHD2 would make long.
        cycle = self.cycle
        lost = unguided([t for t, _ in steps], start, end, cycle)
        covered = max(0.0, (end - start) - lost)
        state = self.link.call("get_app_state")
        # LostLock now is a star lost since the frame ended (31 December 2026, 2 s after it) or during it: the steps and losses below say which.
        ok, why = True, ""
        if self.locked:
            ok, why = False, "motion locked during it: PHD2 stopped"
        elif state not in ("Guiding", "LostLock"):
            ok, why = False, f"PHD2 was {state} at the frame's end"
        elif not moved:
            ok, why = False, "no guide step during it"
        elif rejected:
            ok, why = False, f"PHD2 lost the star {rejected} time(s) during it"
        elif lost > 0.5 * cycle:
            ok, why = False, f"{lost:.0f} s of it with no guide step"
        return {"rms": round(math.sqrt(sum(e * e for e in errors) / len(errors)), 2) if errors else None,
                "max": round(max(errors), 2) if errors else None,
                "lost_s": round(lost, 1), "rejected": rejected,
                "coverage": round(covered / (end - start), 3) if end - start >= 2 * cycle else None,
                "frames": len(steps), "guided": ok, "why": why, "by": getattr(self, "identity", "PHD2"),
                "mode": "PHD2"}

    def stop(self):
        """PHD2 stopped if this run started it, and the creep put back only
        once the guiding is known to have ended; one found guiding is left
        guiding. True when nothing of this run's guiding can still be
        pulsing the mount."""
        stopped = True
        try:
            if self.launched and self.link and not self._stop_confirmed():
                stopped = False
                self.say("  guide: PHD2 asked to stop, NOT confirmed stopped")
        finally:
            self.active = False
            if self.watching:
                self.watching.set()
                self.watching = None
            if self.link:
                self.link.close()
            if self.app:
                _end(self.app)      # the PHD2 this run started: its pulses end with it
                self.app = None
                stopped = True
            if self.launched:
                if stopped:
                    self.creep_back()
                else:
                    self.say("  guide: own Dec creep NOT put back, PHD2 may still be guiding")
        return stopped

def own_logs():
    """The guide logs of the PHD2 TelescopeYoke runs (the demo's simulator has its own), oldest first."""
    folder = config.DATA / "cache" / ("phd2-sim-home" if config.DEMO else "phd2-home") / "PHD2"
    return sorted(folder.glob("PHD2_GuideLog_*.txt"), key=lambda p: p.stat().st_mtime)


def frames_of(path):
    """One PHD2 guide log as guidelog.py and guidegraph.py read a run: {when guiding began, "HHMMSS": [a row a guide frame]},
    errors in arcseconds with PHD2's own signs, a lost star without them. The frames PHD2 marks as settling are left out."""
    import csv
    found, run, scale, settling = {}, None, None, False
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if got := re.match(r"Guiding Begins at (\d{4}-\d\d-\d\d \d\d:\d\d:\d\d)", line):
            began = time.mktime(time.strptime(got[1], "%Y-%m-%d %H:%M:%S"))
            run, settling = found.setdefault(got[1][11:].replace(":", ""), []), False
        elif line.startswith("Guiding Ends"):
            run = None
        elif got := re.match(r"Pixel scale = ([\d.]+)", line):
            scale = float(got[1])
        elif "SETTLING STATE CHANGE" in line:
            settling = "started" in line
        elif run is not None and line.startswith("Frame,Time,"):
            columns = line.split(",")
        elif run is not None and line[:1].isdigit() and not settling:
            seen = dict(zip(columns, next(csv.reader([line])), strict=False))
            row = {"time": {"mid": began + float(seen["Time"])}, "state": "lost", "run": time.strftime("%H%M%S", time.localtime(began)),
                   "by": "PHD2"}
            if seen["mount"] != "DROP":
                pulse = [(1 if seen[way] in "WN" else -1) * float(seen[long] or 0) / 1000
                         for way, long in (("RADirection", "RADuration"), ("DECDirection", "DECDuration"))]
                row.update(state="guiding", ra_err=float(seen["RARawDistance"]) * (scale or 1), dec_err=float(seen["DECRawDistance"]) * (scale or 1),
                           pulse_s=pulse, star={"snr": float(seen["SNR"] or 0)})
            run.append(row)
    return {name: rows for name, rows in found.items() if rows}


def runs_of_night(day=None):
    """frames_of every log of the night that began on `day` ("YYYYMMDD"), or of the newest log with guiding in it."""
    out = {}
    for path in reversed(own_logs()):
        for name, rows in frames_of(path).items():
            night = time.strftime("%Y%m%d", time.localtime(rows[0]["time"]["mid"] - 12 * 3600))
            if day in (None, night):
                out[name] = rows
        if out and day is None:
            break
    return dict(sorted(out.items(), key=lambda item: item[1][0]["time"]["mid"]))


def status(link=None):
    """What PHD2 says: its state, whether its equipment is connected, its
    pixel scale. Reads only."""
    link = link or Phd2(address())
    try:
        return {"address": link.address, "state": link.call("get_app_state"),
                "equipment_connected": link.call("get_connected"),
                "pixel_scale": link.call("get_pixel_scale")}
    finally:
        link.close()


STRENGTH = 0.2, 1.0         # what `strength` accepts: less hardly guides, more over-corrects


def strength(axis, value=None, link=None):
    """(before, now) of an axis's Aggression in PHD2, 0 to 1; set to `value` where one is given."""
    if value is not None and not STRENGTH[0] <= value <= STRENGTH[1]:
        raise Refusal("INVALID_REQUEST", f"The strength is {STRENGTH[0]} to {STRENGTH[1]:g}, not {value:g}.")
    link = link or Phd2(address())
    try:
        name = next((n for n in link.call("get_algo_param_names", [axis]) if n.lower() == "aggression"), None)
        if name is None:
            raise Refusal("INVALID_REQUEST", f"PHD2's {axis} algorithm has no Aggression.")
        before = link.call("get_algo_param", [axis, name])
        if value is None:
            return before, before
        whole = 100 if before > 1 else 1        # some of PHD2's algorithms count it in percent
        link.call("set_algo_param", [axis, name, value * whole])
        now = link.call("get_algo_param", [axis, name])
        if abs(now / whole - value) > 0.01:
            raise Refusal("INVALID_REQUEST", f"PHD2 kept {now:g}, not {value * whole:g}.")
        return before, now
    finally:
        link.close()


STAR_WAIT_S = 20.0          # for a guide step while PHD2 guides


def star_now(wait=STAR_WAIT_S):
    """(whether PHD2 has the guide camera, whether it sees a star now or None
    when it cannot say, the words). Looping, paused, selected or stopped say
    nothing of a star: only a guide step does, or PHD2 finding one on a frame
    it is looping now. Nothing of PHD2's is started or stopped for it."""
    import errno
    host, _, port = address().rpartition(":")
    try:
        socket.create_connection((host or "127.0.0.1", int(port or PORT)), timeout=3).close()
    except OSError as error:
        if getattr(error, "errno", None) == errno.ECONNREFUSED:
            return False, None, "PHD2 is not running"       # the camera is ours to open
        return True, None, f"PHD2 cannot be asked ({error}): its camera is left alone"
    link = None
    try:
        link = Phd2(address())
        if not link.call("get_connected"):
            return False, None, "PHD2 is running with nothing connected"
        state, since = link.call("get_app_state"), time.time()
        if state == "Guiding":
            step = link.wait_event(("GuideStep", "StarLost"), since, wait)
            if step is None:
                return True, None, f"PHD2 says it is guiding, but sent no guide step in {wait:g} s"
            if step["Event"] == "StarLost":
                return True, False, "PHD2 has lost its guide star"
            return True, True, f"PHD2 is guiding on a star, SNR {step.get('SNR', '?')}"
        if state == "Looping":
            if link.wait_event(("LoopingExposures",), since, wait) is None:
                return True, None, f"PHD2 says it is looping, but took no frame in {wait:g} s"
            try:
                found = link.call("find_star")
            except Fault as refused:
                return True, False, f"PHD2 finds no star in the frames it is looping ({refused})"
            return True, bool(found), "PHD2 finds a star in the frames it is looping"
        return True, False if state == "LostLock" else None, (
            "PHD2 has lost its guide star" if state == "LostLock"
            else f"PHD2 has the guide camera and is {state}: no star measured")
    except (Fault, Refusal, OSError) as problem:
        return True, None, f"PHD2 did not answer ({problem}): its camera is left alone"
    finally:
        if link is not None:
            link.close()


SIM_INSTANCE = max(2, int(os.environ.get("TY_PHD2_INSTANCE") or 2))      # instance 2 answers on 4401, never the real one's 4400; another for a second demo beside it
SIM_PROFILE = {             # PHD2's own simulated camera and mount (wx config types: 1 text, 3 whole number, 4 decimal)
    "/ConfigVersion": (3, 2001), "/currentProfile": (3, 1), "/ServerMode": (3, 1),
    "/profile/1/name": (1, "Simulator"), "/profile/1/camera/LastMenuChoice": (1, "Simulator"),
    "/profile/1/scope/LastMenuChoice": (1, "On-camera"), "/profile/1/frame/focalLength": (3, 750),
    "/profile/1/SimCam/nr_hot_pixels": (3, 0),  # 16 Dec 2026: it chose a hot pixel as its star and lost it
    "/profile/1/SimCam/seeing_scale": (4, 2.5),  # FWHM 2.5": its default star sat at the 1.5 px HFD floor (lost again and again), 4" too rough to settle
    "/profile/1/camera/pixelsize": (4, 3.75),   # with the focal length, PHD2's pixel scale (1.03"/px)
    # Its pretend stars come out at 1.5 to 1.8 px some days, on PHD2's own floor of 1.5: four frames in ten were "low HFD"
    # and guiding never settled (18 and 27 December 2026). At a floor of 1 a fainter pretend star (1.1 px) still was, one run in three, 124 times
    # in four minutes (1 January 2027). Here only; the real profile keeps PHD2's figure, its stars being about 5 px.
    "/profile/1/guider/StarMinHFD": (4, 0.1),
}


def sim(say=print):
    """The real PHD2 (2.6.14) with its own simulated camera and mount, driven
    through Supervisor as shoot.py drives it: start (its own calibration and
    star), settle, dither, pause and resume round a move, the guiding
    figures, stop. In a hidden display, as instance 2 (port 4401), with its
    own home folder: never the person's PHD2 settings, never the mount (the
    Dec creep, which Supervisor turns off on the real mount, is left alone)."""
    import random
    import signal
    # Stopped from outside, it still ends its PHD2 and hidden display (27 December 2026: a display left running twice).
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit(143)))
    app, port = _hidden_phd2(SIM_INSTANCE, SIM_PROFILE, "phd2-sim-home")
    steps = []

    def step(what, ok, detail=""):
        steps.append(ok)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    link = None
    try:
        for _ in range(120):
            try:
                link = Phd2(f"127.0.0.1:{port}")
                break
            except Refusal:
                time.sleep(0.5)
        if link is None:
            raise Fault("PHD2 did not start its server (cache/phd2-sim-home/phd2.log)")
        say(f"PHD2 {link.call('get_app_state')} at 127.0.0.1:{port}, profile "
            f"{(link.call('get_profile') or {}).get('name')}")
        link.call("set_connected", [True])
        step("camera and mount connected", bool(link.call("get_connected")))
        link.call("set_exposure", [1000])
        guide = Supervisor(say=say, link=link, settle={"timeout": 300}, profile="Simulator")
        guide.creep_off = guide.creep_back = lambda: None      # the real mount is not this test's
        t = time.time()
        guide.start()
        step("started guiding (its own calibration and star)", guide.active, f"{time.time() - t:.0f} s")
        t = time.time()
        step("settled for a frame", guide.settle() is True, f"{time.time() - t:.0f} s")
        start = time.time()
        time.sleep(20)
        seen = guide.during(start, time.time())
        step("guiding figures for a 20 s frame", seen.get("frames", 0) >= 5 and seen.get("guided"),
             ", ".join(f"{k} {seen.get(k)}" for k in ("frames", "rms", "max", "coverage", "guided") if k in seen))
        offset, word = guide.dither(3.0, random.Random(1))
        step("dither, settled", True, word)
        guide.before_move()
        step("stopped for a move", link.call("get_app_state") in ("Stopped", "Looping"), link.call("get_app_state"))
        guide.after_move()
        step("guiding again after the move", link.call("get_app_state") == "Guiding")
        guide.stop()                # closes its link
        time.sleep(2)
        link = Phd2(f"127.0.0.1:{port}")
        state = link.call("get_app_state")
        step("stopped at the end", state != "Guiding", state)
    finally:
        if link:
            link.close()
        _end(app)
    return all(steps)


def reuse_calibration(text):
    """PHD2's settings file with its own "auto restore calibration" on: a fresh
    PHD2 uses the calibration it kept, as when a person restarts it. It reads the
    setting in the profile (2.6.14's debug log, 26 December 2026); written outside
    it, as it was from 18 December, every start calibrated again for minutes."""
    lines = [line for line in text.splitlines() if not line.startswith("AutoLoadCalibration=")]
    if "[profile/1]" in lines:
        lines.insert(lines.index("[profile/1]") + 1, "AutoLoadCalibration=1")
    return "\n".join(lines) + "\n"


def many_stars(text):
    """PHD2's settings file with its own multi-star guiding on: the guide error is the average over up to 12 stars,
    not one star's. On 26 December 2026 one faint star (SNR 12 to 15) gave 255 jumps of over 8" in RA and Dec that
    the pictures, their stars 4" wide, show the telescope did not make; half a dozen like it were in view."""
    head = "[profile/1/guider/multistar]"
    lines, out, inside = text.splitlines(), [], False
    if head not in lines and "[profile/1]" in lines:
        lines.append(head)
    for line in lines:
        if line.startswith("["):
            inside = line == head
        if inside and line.startswith("enabled="):
            continue
        out.append(line)
        if line == head:
            out.append("enabled=1")
    return "\n".join(out) + "\n"


RA_RATE_OUT = 1.6       # a kept RA rate this many times the mount's own guide rate, or as many times under, is calibrated again


def sound_ra_rate(text, say=print):
    """PHD2's settings file told not to use a kept calibration whose RA rate cannot be the mount's. One taken while the
    motor ran through slack in RA's gears sees the sky drift past a tube standing still: three times the rate, and the
    wrong way round, so that its guiding drives the star off (1 January 2027, on simulators). PHD2 only warns, and uses it
    at every start after."""
    head = "[profile/1/scope/calibration]"
    if head not in text:
        return text
    kept = dict(line.partition("=")[::2] for line in text.split(head, 1)[1].split("\n[", 1)[0].splitlines() if "=" in line)
    try:
        rate, scale, where, guide = (float(kept[k]) for k in ("xRate", "image_scale", "declination", "ra_guide_rate"))
    except (KeyError, ValueError):
        return text
    if min(rate, scale, guide) <= 0 or abs(where) > math.radians(60):
        return text
    times = rate * 1000 * scale / math.cos(where) / (guide * 3600)
    if 1 / RA_RATE_OUT <= times <= RA_RATE_OUT:
        return text
    say(f"  guide: PHD2's kept RA rate is {times:.1f} times the mount's guide rate: it calibrates again")
    return "\n".join("AutoLoadCalibration=0" if line.startswith("AutoLoadCalibration=") else line for line in text.splitlines()) + "\n"


DEC_RATE_OUT = 1.3      # a kept Dec rate this many times what RA's says, or as many times under, is not used


def true_dec_rate(text, say=print):
    """PHD2's settings file with a kept Dec rate that cannot be right put right. Both axes are pulsed at one guide
    rate, so on the sky Dec moves at RA's rate over the cosine of the declination; PHD2 only warns when they differ
    ("Last Cal Issue = Rates"). The calibration kept from 18 December 2026 had Dec 1.8 times too fast, as its slack
    let go in one step and was averaged in, and every Dec pulse was that much too short."""
    head = "[profile/1/scope/calibration]"
    lines = text.splitlines()
    if head not in lines:
        return text
    at = lines.index(head) + 1
    end = next((i for i in range(at, len(lines)) if lines[i].startswith("[")), len(lines))
    kept = {k: (i, v) for i in range(at, end) for k, eq, v in [lines[i].partition("=")] if eq}
    try:
        ra, dec, where = (float(kept[k][1]) for k in ("xRate", "yRate", "declination"))
        same = float(kept["ra_guide_rate"][1]) == float(kept["dec_guide_rate"][1]) > 0
    except (KeyError, ValueError):
        return text
    if not same or ra <= 0 or dec <= 0 or abs(where) > math.radians(60):     # near the pole RA's own rate is poorly measured
        return text
    right = ra / math.cos(where)
    if 1 / DEC_RATE_OUT <= dec / right <= DEC_RATE_OUT:
        return text
    lines[kept["yRate"][0]] = f"yRate={right:.9f}"
    say(f"  guide: PHD2's kept Dec rate was {dec / right:.1f} times what RA's says: put right")
    return "\n".join(lines) + "\n"


def windows_program():
    """phd2.exe: on PATH, or where its installer puts it (it is a 32-bit program)."""
    import os
    import shutil
    from pathlib import Path
    places = [Path(os.environ[v]) / "PHDGuiding2" / "phd2.exe" for v in ("ProgramFiles(x86)", "ProgramFiles") if os.environ.get(v)]
    return shutil.which("phd2") or next((str(p) for p in places if p.exists()), None)


def _windows_phd2(instance, settings, home_name):
    """PHD2 on Windows, minimised. Instance 1 is the person's own, with the settings they gave it: nothing is loaded into it. Any other
    (the demo's and the tests') keeps settings of its own under its number, and `settings` are loaded into those."""
    import subprocess
    program = windows_program()
    if not program:
        raise Fault("Guiding needs PHD2, which this computer does not have: https://openphdguiding.org/downloads/")
    port = PORT + instance - 1
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
    except OSError:
        pass
    else:
        raise Fault(f"Something already answers on port {port}: not using it.")
    if instance > 1:
        home = config.DATA / "cache" / home_name
        home.mkdir(parents=True, exist_ok=True)
        profile = home / "profile.txt"
        profile.write_text("PHD Config 1\n" + "".join(f"{k}\t{t}\t{v}\n" for k, (t, v) in settings.items()))
        done = subprocess.run([program, "-i", str(instance), "-l", str(profile)], timeout=60, capture_output=True)
        if done.returncode:
            raise Fault(f"PHD2 would not load its equipment profile: {done.stderr.decode(errors='replace').strip()[-200:]}")
    small = subprocess.STARTUPINFO()
    small.dwFlags, small.wShowWindow = subprocess.STARTF_USESHOWWINDOW, 7      # minimised, and the person's window stays in front
    app = subprocess.Popen([program, "-i", str(instance)], startupinfo=small)
    app.port = port
    return app, port


def _windows_end(app):
    """PHD2's own way out, which saves its settings; ended outright only if it does not go."""
    import subprocess
    try:
        link = Phd2(f"127.0.0.1:{app.port}")
        try:
            link.call("shutdown")
        finally:
            link.close()
    except (Refusal, OSError):
        pass
    try:
        app.wait(15)
    except subprocess.TimeoutExpired:
        app.terminate()
        app.wait(5)


def _hidden_phd2(instance, settings, home_name):
    """A PHD2 of our own in a hidden display: instance N (port 4400+N-1, never
    the person's 4400), its own home folder under cache/ with its profile
    loaded from `settings`. Returns the process and its port."""
    if sys.platform == "win32":
        return _windows_phd2(instance, settings, home_name)
    import os
    import shutil
    import subprocess
    import config as settings_of
    home = settings_of.DATA / "cache" / home_name
    home.mkdir(parents=True, exist_ok=True)
    profile = home / "profile.txt"
    text = "PHD Config 1\n" + "".join(f"{k}\t{t}\t{v}\n" for k, (t, v) in settings.items())
    # Loaded only when it has changed: loading replaces PHD2's whole
    # profile, its last calibration with it (18 December 2026: a restart
    # cost a 7-minute calibration in a short gap).
    load = not profile.exists() or profile.read_text() != text
    # Its own X display, started here: on 17 December 2026 xvfb-run's
    # PHD2 showed its windows on the person's screen, and closing them
    # ended PHD2 mid-calibration.
    # Xvfb picks a free display and says which: a fixed one was refused for good once a killed run had left its lock
    # behind (31 December 2026).
    missing = [name for name in ("phd2", "Xvfb") if not shutil.which(name)]
    if missing:
        raise Fault(f"Guiding needs {' and '.join(missing)}, which this computer does not have.")
    said, saying = os.pipe()
    xvfb = subprocess.Popen(["Xvfb", "-displayfd", str(saying), "-screen", "0", "1280x1024x24", "-nolisten", "tcp"],
                            pass_fds=(saying,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    os.close(saying)
    with os.fdopen(said) as told:
        number = told.readline().strip()
    if not number:
        raise Fault("The hidden display PHD2 runs in did not start (Xvfb).")
    display = f":{number}"
    env = {k: v for k, v in os.environ.items() if k not in ("WAYLAND_DISPLAY", "XAUTHORITY")}
    env.update(HOME=str(home), DISPLAY=display, QT_QPA_PLATFORM="xcb", GDK_BACKEND="x11")
    port = PORT + instance - 1
    try:
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
        raise Fault(f"Something already answers on port {port}: not using it.")
    except OSError:
        pass
    if load:
        # Kept as the profile it has only once it has it: a load that failed was taken for done ever after (31 December 2026).
        asked = home / "profile-asked.txt"
        asked.write_text(text)
        done = subprocess.run(["phd2", "-i", str(instance), "-l", str(asked)], env=env, timeout=60, capture_output=True)
        if done.returncode:
            xvfb.terminate()
            raise Fault(f"PHD2 would not load its equipment profile: {done.stderr.decode(errors='replace').strip()[-200:]}")
        asked.replace(profile)
    # PHD2 names its settings by the instance, all but the first (the demo's and the tests' are never the first).
    config = home / (".PHDGuidingV2" + (f"-instance{instance}" if instance > 1 else ""))
    if config.exists():
        config.write_text(true_dec_rate(sound_ra_rate(many_stars(reuse_calibration(config.read_text())))))
    forget_dead(home / f"phd2.{instance}")
    log = open(home / "phd2.log", "w")
    app = subprocess.Popen(["phd2", "-i", str(instance)], env=env,
                           stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
    app.xvfb = xvfb
    return app, port


def forget_dead(lock):
    """The lock a killed PHD2 left, taken away unless a PHD2 has that process number: once another program has it, PHD2 takes itself for
    already running and ends without a word (1 January 2027; a power cut or a kill leaves one)."""
    with contextlib.suppress(OSError, ValueError):
        number = int(lock.read_text().strip("\0 \n"))
        try:
            name = Path(f"/proc/{number}/comm").read_text().strip()
        except OSError:
            name = ""
        if not name.startswith("phd2"):
            lock.unlink()


def _end(app):
    import os
    import signal
    if sys.platform == "win32":
        return _windows_end(app)
    try:
        os.killpg(app.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    app.wait(15)
    xvfb = getattr(app, "xvfb", None)
    if xvfb:
        xvfb.terminate()
        xvfb.wait(5)


def rig_profile(indi_address=None):
    """This rig's PHD2 equipment profile: the GPCAM and EQMod, both through
    one INDI server (PHD2's camera and mount read the same INDIhost and
    INDIport), the guide scope's focal length and the camera's pixel from
    guider.py's settings ([guider] focal_mm; 162 mm, 3.75 um, 4.77"/px)."""
    import guider
    import indimount
    host, _, port_text = (indi_address or indimount.INDI_ADDRESS).rpartition(":")
    return {
        "/ConfigVersion": (3, 2001), "/currentProfile": (3, 1), "/ServerMode": (3, 1),
        "/profile/1/name": (1, RIG_PROFILE),
        "/profile/1/camera/LastMenuChoice": (1, f"INDI Camera [{GPCAM_DEVICE}]"),
        "/profile/1/scope/LastMenuChoice": (1, f"INDI Mount [{indimount.DEVICE}]"),
        "/profile/1/indi/INDIhost": (1, host or "127.0.0.1"), "/profile/1/indi/INDIport": (3, int(port_text)),
        "/profile/1/indi/INDIcam": (1, GPCAM_DEVICE), "/profile/1/indi/INDImount": (1, indimount.DEVICE),
        # The camera itself sends 2 x 2 binned frames, at USB speed 0 (indi/altair-legacy/shim.c: full size stalls,
        # docs/guide-camera-fault.md). Its driver still gives PHD2 the unbinned pixel, and PHD2 drops its calibration
        # when the profile disagrees with the driver (26 December 2026), so the doubled scale, 9.55"/px, is said as
        # half the focal length.
        "/profile/1/frame/focalLength": (3, round(guider.FOCAL_MM / 2)),
        "/profile/1/camera/pixelsize": (4, guider.PIXEL_UM), "/profile/1/camera/binning": (3, 1),
    }


RIG_PROFILE = "TelescopeYoke"   # rig_profile's name, the one phd2.py accepts unless phd2_profile says another
GPCAM_INSTANCE = 3          # port 4402
GPCAM_DEVICE = "Altair GPCAMMT9M034M"


def gpcam(indi_address="127.0.0.1:7625", say=print):
    """The real PHD2 looping on the GPCAM through INDI (indi_altair_ccd with
    the legacy-library shim, indi/altair-legacy/, already running under an
    indiserver at `indi_address`): connected, frames looped, one kept. No
    mount in PHD2 ("None"): this never guides or moves anything."""
    import guider
    host, _, port_text = indi_address.rpartition(":")
    settings = {
        "/ConfigVersion": (3, 2001), "/currentProfile": (3, 1), "/ServerMode": (3, 1),
        "/profile/1/name": (1, "GPCAM test"),
        "/profile/1/camera/LastMenuChoice": (1, f"INDI Camera [{GPCAM_DEVICE}]"),
        "/profile/1/indi/INDIhost": (1, host or "127.0.0.1"), "/profile/1/indi/INDIport": (3, int(port_text)),
        "/profile/1/indi/INDIcam": (1, GPCAM_DEVICE),
        "/profile/1/scope/LastMenuChoice": (1, "None"),
        "/profile/1/frame/focalLength": (3, round(guider.FOCAL_MM)), "/profile/1/camera/pixelsize": (4, guider.PIXEL_UM),
    }
    app, port = _hidden_phd2(GPCAM_INSTANCE, settings, "phd2-gpcam-home")
    steps, link = [], None

    def step(what, ok, detail=""):
        steps.append(ok)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    try:
        for _ in range(120):
            try:
                link = Phd2(f"127.0.0.1:{port}")
                break
            except Refusal:
                time.sleep(0.5)
        if link is None:
            raise Fault("PHD2 did not start its server (cache/phd2-gpcam-home/phd2.log)")
        kit = link.call("get_current_equipment") or {}
        say(f"PHD2 at 127.0.0.1:{port}, camera {(kit.get('camera') or {}).get('name')}")
        link.call("set_connected", [True])
        step("camera connected through INDI", bool(link.call("get_connected")))
        link.call("set_exposure", [1000])
        since = time.time()
        link.call("loop")
        time.sleep(8)
        with link.changed:
            events = list(link.events)
        frames = sum(1 for e in events if e.get("Event") == "LoopingExposures" and e["_seen"] >= since)
        step("frames looping", frames >= 3, f"{frames} frames in 8 s, state {link.call('get_app_state')}")
        kept = link.call("save_image")
        step("a frame kept", bool(kept and kept.get("filename")), (kept or {}).get("filename", ""))
        link.call("stop_capture")
    finally:
        if link:
            link.close()
        _end(app)
    return all(steps)


def guide(minutes, say=print):
    """PHD2 guiding where the mount points now, with no imaging and no GoTo,
    for `minutes`, through the same Supervisor (start, recovery, stop) a
    guided shoot.py run uses, reporting each minute (17 December 2026: the
    main camera was focusing while the guiding was tried)."""
    import signal
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit(143)))
    import mount
    # PHD2's pulses move the mount: this command holds it as any mover does,
    # so no other command slews under the guiding (MOUNT_IN_USE).
    mount.claim("phd2.py guide")
    sup = Supervisor(say=say)
    try:
        sup.start()
        end = time.time() + minutes * 60
        while time.time() < end:
            begun = time.time()
            time.sleep(60)
            seen = sup.during(begun, time.time())
            say(f"  guided minute: RMS {seen['rms']}\", largest {seen['max']}\", {seen['frames']} steps, "
                f"lost {seen['lost_s']} s, {'guided' if seen['guided'] else 'NOT guided: ' + seen['why']}")
    finally:
        stopped = sup.stop()
    return stopped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["status", "sim", "gpcam", "guide", "strength"])
    ap.add_argument("axis", nargs="?", choices=["ra", "dec"], help="with strength")
    ap.add_argument("value", nargs="?", type=float, help="with strength: 0.2 to 1")
    ap.add_argument("--minutes", type=float, default=30, help="with guide: how long to guide")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    if (args.command == "strength") != bool(args.axis):
        ap.error("strength takes ra or dec, the others neither")
    if args.command == "strength":
        before, now = strength(args.axis, args.value)
        print(f"{args.axis} strength {now:g}" + (f" (was {before:g})" if args.value is not None else ""))
        return
    if args.command == "guide":
        sys.exit(0 if guide(args.minutes) else 1)
    if args.command == "sim":
        sys.exit(0 if sim() else 1)
    if args.command == "gpcam":
        sys.exit(0 if gpcam() else 1)
    seen = status()
    print(json.dumps(seen) if args.json else "\n".join(f"{k}: {v}" for k, v in seen.items()))


if __name__ == "__main__":
    try:
        main()
    except Refusal as refusal:
        sys.exit(refusal.message)
