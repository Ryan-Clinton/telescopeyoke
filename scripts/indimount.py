#!/usr/bin/env python3
"""The mount through INDI's EQMod driver: answers mount.py's handset commands
from an INDI telescope, as alpaca.py does from an Alpaca one, so that EQMod
can own the mount's one port and PHD2 guide through it
(docs/development/phd2-plan.md, section 2).

Every refusal in mount.py (limits, motion lock, one mover, dry run, example
site) sits above this and is unchanged. What this adds: the driver's site
checked against this computer's before a GoTo, and nothing else of its own.

  ./ty indimount sim      EQMod in its own simulation on a spare port, driven
                          through mount.py: GoTo, tracking, a slew, stop, park.
                          No mount, no serial port.

  ./ty indimount limits   INDI's own hour angle and Sun limits tried on the
                          real mount, with serve running (--dry-run first).

  ./ty indimount serve    EQMod on the real mount, for PHD2 (docs/autoguiding.md).

The slow rates (the Dec creep) and the board-level commands (directions, jog,
findhome) are refused here.
"""
import argparse
import contextlib
import json
import math
import os
import select
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

import config
import host
import indi
import records
from interface import Refusal

DEVICE = "EQMod Mount"
INDI_ADDRESS = "127.0.0.1:7624"   # serve's server: the mount and the guide camera
SIM_PORT = 7698
RA, DEC = 1, 2                  # as direct.py
SIDEREAL = 15.041 / 3600        # degrees a second
RATES = {0: 0, 1: 0.002, 2: 0.004, 3: 0.008, 4: 0.07, 5: 0.13, 6: 0.27, 7: 1.0, 8: 2.5, 9: 3.4}
SITE_TOLERANCE = 0.01           # degrees
PARK_LOST_S = 3                 # neither parking nor parked for this long: something stopped it


class Unknown:
    """PHD2's state after a stop could not be learned (not the same as no PHD2)."""

    def __init__(self, why):
        self.why = why

    def close(self):
        pass


def _hex(degrees):
    return f"{int(degrees % 360 / 360 * 2**32) & 0xFFFFFFFF:08X}"


class IndiHandset:
    """Answers mount.py's handset commands from an INDI telescope driver.
    Positions pass through in the handset's frame (JNow), which is the one
    INDI's EQUATORIAL_EOD_COORD uses."""

    can_creep = False           # the Dec creep's arcsecond-a-second rates: not yet mapped to EQMod
    simulation_ok = False       # only ./ty indimount sim sets it

    def __init__(self, client, sidereal, device=DEVICE, site=None, dec_sign=1):
        self.c, self.device, self.sidereal, self.site = client, device, sidereal, site
        # Which way MOTION_NORTH turns the Dec axis reading; the simulator's
        # and the real mount's are each checked before it is relied on.
        self.dec_sign = dec_sign
        self.reply = b""
        client.connect(device)
        for name in ("EQUATORIAL_EOD_COORD", "ON_COORD_SET", "TELESCOPE_ABORT_MOTION"):
            if client.wait_for(device, name, 10) is None:
                raise Refusal("HANDSET_NOT_SUPPORTED", f"The INDI driver {device} has no {name}.")

    def _get(self, name, element=None):
        self.c.pump(0.05)
        return self.c.get(self.device, name, element)

    def _state(self, name):
        self.c.pump(0.05)
        return (self.c.props.get((self.device, name)) or {}).get("state")

    def _set(self, name, **items):
        """Send, then wait for the driver's own answer to this send (its next
        set of the property), so a refusal that comes late is still seen and
        an old Alert is never read as the answer. A GoTo's every answer is looked at:
        a tracking mount's next position report puts a refused GoTo's Alert
        back to Ok within a fraction of a second (30 December 2026)."""
        prop = self.c.wait_for(self.device, name)
        prop["state"], prop["answers"] = "Sent", []
        self.c.set(self.device, name, **items)
        self.c.wait(lambda: prop.get("state") != "Sent" and prop.get("state"), 5,
                    f"the driver's answer to {name}")
        answers = prop.pop("answers")
        if "Alert" in (answers if name == "EQUATORIAL_EOD_COORD" else answers[-1:]):
            raise Refusal("GOTO_REFUSED", f"The INDI driver refused {name}: " +
                          (self.c.messages[-1] if self.c.messages else "no reason given"))

    # -- where it points

    def pointing(self):
        coords = self._get("EQUATORIAL_EOD_COORD")
        return float(coords["RA"]) * 15 % 360, float(coords["DEC"])

    def looking_west(self, ra=None):
        """INDI's PIER_EAST is the mount east of the pier, looking west: the
        handset's tube over the pole."""
        side = self._get("TELESCOPE_PIER_SIDE")
        if side and "On" in side.values():
            return side.get("PIER_EAST") == "On"
        # The hour angle does not say the side: a mount tracks past the
        # meridian without swinging. Only a driver that reports it is used.
        if not self.simulation_ok:
            raise Refusal("HANDSET_NOT_SUPPORTED", "The INDI driver does not report its side of the pier "
                          "(TELESCOPE_PIER_SIDE), and it is not guessed from the hour angle.")
        if ra is None:
            ra, _ = self.pointing()
        return (self.sidereal() - ra + 180) % 360 - 180 > 0

    def axes(self):
        ra, dec = self.pointing()
        hour_angle = (self.sidereal() - ra + 180) % 360 - 180
        if self.looking_west(ra):
            return (hour_angle - 90) % 360, 180 - dec
        return (hour_angle + 90) % 360, dec

    def site_problem(self):
        """None, "SITE_UNKNOWN" or "SITE_DIFFERS": the driver's site against this computer's."""
        geo = self._get("GEOGRAPHIC_COORD")
        if not geo or self.site is None:
            return "SITE_UNKNOWN"
        lat, lon = float(geo["LAT"]), float(geo["LONG"]) % 360
        if abs(lat - self.site[0]) > SITE_TOLERANCE or \
                abs((lon - self.site[1] % 360 + 180) % 360 - 180) > SITE_TOLERANCE:
            return "SITE_DIFFERS"
        return None

    # -- movement

    def _goto(self, ra, dec):
        problem = self.site_problem()
        if problem:
            raise Refusal("GOTO_REFUSED", "The INDI driver's site is not this computer's (or it gives none): "
                          "./ty mount settime gives it this one.")
        if self._get("TELESCOPE_PARK", "PARK") == "On":
            self._set("TELESCOPE_PARK", UNPARK="On")
        self._set("ON_COORD_SET", TRACK="On")
        self._set("EQUATORIAL_EOD_COORD", RA=f"{ra / 15:.6f}", DEC=f"{dec:.6f}")

    def _slewing(self):
        """A GoTo, or a fixed-rate turn of either axis (a switch still on)."""
        # Unknown is moving: a missing property or state is never read as stopped.
        if self._state("EQUATORIAL_EOD_COORD") in (None, "Busy"):
            return True
        for name in ("TELESCOPE_MOTION_WE", "TELESCOPE_MOTION_NS"):
            switches = self._get(name)
            if not switches or "On" in switches.values():
                return True
        return False

    def _wait_still(self, axis, timeout=8):
        if not self._at_rest(axis, timeout):
            self._stop()
            raise Refusal("SLEW_TIMED_OUT", "The axis did not come to rest before its speed changed; stopped.")

    def _at_rest(self, axis, timeout=8):
        """True once two fresh reports of the axis's step count, each a new send
        from EQMod (about one a second), agree. The cache read twice is not
        two reports: a driver gone quiet is never taken for an axis at rest."""
        key = "RAStepsCurrent" if axis == RA else "DEStepsCurrent"
        # RA keeps tracking once its switch is off: still is no faster than
        # tracking, measured per second between reports (half as fast again
        # allowed for timing). Dec still is the same count.
        allowed = 1.5 * STEPS_360 / 86164.1 if axis == RA else 0
        end = time.monotonic() + timeout
        # The report already cached predates the stop: never one of the two.
        seen = (self.c.props.get((self.device, "CURRENTSTEPPERS")) or {}).get("updates")
        last = None, None
        while time.monotonic() < end:
            self.c.pump(0.2)
            prop = self.c.props.get((self.device, "CURRENTSTEPPERS")) or {}
            if prop.get("updates") is None or prop["updates"] == seen:
                continue
            seen, now, at = prop["updates"], prop.get("items", {}).get(key), time.monotonic()
            if now is not None and last[0] is not None and \
                    abs(float(now) - float(last[0])) <= allowed * (at - last[1]):
                return True
            last = now, at
        return False

    def takes_a_speed(self):
        """Whether an axis can be turned at a speed of ours: EQMod's own setting, which INDI's other mounts do not have."""
        return bool(self._get("SLEWSPEEDS"))

    def takes_up_slack(self):
        """Whether EQMod has been told to run through RA's slack itself (kept_slack). That it is a build which does so after a GoTo is for the
        stars to say: one before our change keeps the setting all the same."""
        return self._get("USEBACKLASH", "USEBACKLASHRA") == "On"

    def _rate(self, axis, speed):
        """A fixed-rate turn of one axis (degrees a second, on top of tracking) or its stop."""
        name, plus, minus = (("TELESCOPE_MOTION_WE", "MOTION_WEST", "MOTION_EAST") if axis == RA else
                             ("TELESCOPE_MOTION_NS", "MOTION_NORTH", "MOTION_SOUTH"))
        if not speed:
            self._set(name, **{plus: "Off", minus: "Off"})
            return
        multiple = abs(speed) / SIDEREAL
        if not 0.05 <= multiple <= 800:      # EQMod's SLEWSPEEDS range
            raise Refusal("INVALID_REQUEST", f"EQMod cannot turn an axis at {abs(speed):.5f}°/s "
                          "(0.05 to 800 times sidereal).")
        if self.parked():
            # A parked EQMod ignores motion with only a warning (17 December
            # 2026: home parks it, and the next jog's turns did nothing for
            # 150 s). A parked mount is never unparked as a side effect:
            # refused at once instead.
            raise Refusal("GOTO_REFUSED", "EQMod is parked: a fixed-rate turn is refused, not unparked for.")
        try:
            self._turn(axis, name, plus, minus, speed, multiple)
        except BaseException:
            # A failed speed change never leaves an axis running.
            self._stop()
            raise

    def _turn(self, axis, name, plus, minus, speed, multiple):
        switches = self._get(name)
        if not switches or "On" in switches.values():
            # EQMod will not change a running axis's speed when its direction
            # or speed range differs (Skywatcher::SetDERate throws, and the
            # driver then never answers SLEWSPEEDS): 17 December 2026, a jog's
            # way back timed out and ran 0.73 deg past home before the stop.
            # The axis is stopped and seen still before the new speed.
            self._set(name, **{plus: "Off", minus: "Off"})
            self._wait_still(axis)
        self._set("SLEWSPEEDS", **{"RASLEW" if axis == RA else "DESLEW": f"{multiple:.2f}"})
        self._set("TELESCOPE_SLEW_RATE", SLEWCUSTOM="On")
        way = speed > 0 if axis == RA else (speed > 0) == (self.dec_sign > 0)
        self._set(name, **{plus if way else minus: "On"})

    def _stop(self):
        """The mount's abort and both motion switches off, each tried
        whatever the others do; PHD2 told to stop guiding at the same time
        on a thread of its own (its pulses reach EQMod without passing here),
        so its connect and answer never hold up the mount's stop; then its
        stop confirmed."""
        import threading
        told = {}
        tell = threading.Thread(target=lambda: told.update(link=self._stop_phd2()), daemon=True)
        tell.start()
        try:
            self._stop_mount()
        except BaseException:
            # The mount's failure is the one to report, at once (the next
            # link is tried without waiting for PHD2's answer).
            tell.join(0.1)
            if told.get("link"):
                told["link"].close()
            raise
        tell.join(5)
        if tell.is_alive():
            told["link"] = Unknown("PHD2's stop did not return in 5 s")
        self._phd2_stopped(told.get("link"))

    def _stop_mount(self):
        failed = []
        for action in (lambda: self._set("TELESCOPE_ABORT_MOTION", ABORT="On"),
                       lambda: self._rate(RA, 0), lambda: self._rate(DEC, 0)):
            try:
                action()
            except (indi.IndiError, Refusal, OSError) as error:
                failed.append(str(error))
        if len(failed) == 3:
            raise Refusal("HANDSET_NOT_ANSWERING", "Nothing reached the INDI driver to stop it: "
                          + "; ".join(failed) + ". Switch the mount off at the mount if it is moving.")
        # One part refused is not a stop unless the driver says nothing moves.
        if failed and self._slewing():
            raise Refusal("HANDSET_NOT_ANSWERING", "The INDI driver did not take every stop ("
                          + "; ".join(failed) + ") and does not say it has stopped. "
                          "Switch the mount off at the mount if it is moving.")
        # Taken is not stopped: EQMod's step counts, each a new report and not
        # the last one kept, must say both axes are at rest (19 December 2026).
        # A driver that gives no counts is judged by its own state alone.
        if (self.device, "CURRENTSTEPPERS") in self.c.props:
            moving = [name for axis, name in ((RA, "RA"), (DEC, "Dec")) if not self._at_rest(axis)]
            if moving:
                raise Refusal("HANDSET_NOT_ANSWERING", "The INDI driver took the stop, but its counts do not "
                              f"show {' and '.join(moving)} at rest. Switch the mount off at the mount if it is moving.")

    def _stop_phd2(self):
        """PHD2 told to stop (stop_capture through its server), if a PHD2 is
        answering, and the link kept so _phd2_stopped can confirm it after
        the mount's own stop: stop_capture returns before PHD2 has stopped
        (c7dbec9), and the mount's stop never waits for PHD2. None answering
        is nothing to stop only when it is known to be absent (the connection
        refused: nothing listens there): None. A PHD2 that cannot be reached
        otherwise is unknown, reported after the mount's stop."""
        if self.simulation_ok:
            return None         # the simulator check has no PHD2 of its own
        import socket
        import phd2
        host, _, port_text = phd2.address().rpartition(":")
        try:
            socket.create_connection((host or "127.0.0.1", int(port_text or phd2.PORT)), timeout=1.0).close()
        except ConnectionRefusedError:
            return None         # nothing listens: no PHD2 there
        except OSError as problem:
            return Unknown(f"PHD2 at {phd2.address()} could not be reached ({problem})")
        try:
            link = phd2.Phd2(phd2.address(), timeout=1.0)
        except Refusal as refusal:
            return Unknown(refusal.message)
        try:
            link.call("stop_capture", timeout=3)
        except (phd2.Fault, OSError) as problem:
            link.refused = str(problem)
        return link

    def _phd2_stopped(self, link, wait=5.0):
        """After the mount has stopped: PHD2 seen stopped, or the stop
        reported as unconfirmed (GUIDER_NOT_STOPPED): its pulses reach EQMod
        without passing here."""
        if link is None:
            return
        if isinstance(link, Unknown):
            raise Refusal("GUIDER_NOT_STOPPED", f"The mount was stopped, but whether PHD2 is still guiding is "
                          f"not known: {link.why}. Stop it in PHD2 or close PHD2.")
        import phd2
        state, end = None, time.monotonic() + wait
        try:
            while True:
                try:
                    state = link.call("get_app_state", timeout=2)
                except (phd2.Fault, OSError) as problem:
                    state = f"not answering ({problem})"
                if state in ("Stopped", "Looping"):
                    return
                if time.monotonic() > end:
                    break
                time.sleep(0.2)
        finally:
            link.close()
        refused = getattr(link, "refused", None)
        raise Refusal("GUIDER_NOT_STOPPED", "The mount was stopped, but PHD2 did not confirm it stopped guiding "
                      f"(its state: {state}{'; the stop was refused: ' + refused if refused else ''}). "
                      "Stop it in PHD2 or close PHD2.")

    def go_home(self, timeout=150):
        """EQMod's park position, waited for."""
        if self.parked() and self.at_home():
            # It refuses to park twice: the emergency park then said NOT parked of a scope that was (28 December 2026).
            return
        self._set("TELESCOPE_PARK", PARK="On")
        end = time.monotonic() + timeout
        parking = time.monotonic()      # when EQMod last said it was
        while self._state("TELESCOPE_PARK") == "Busy" or self._get("TELESCOPE_PARK", "PARK") != "On":
            self.still_allowed()        # the motion lock, made after the move began
            if self._state("TELESCOPE_PARK") == "Busy":
                parking = time.monotonic()
            elif time.monotonic() - parking > PARK_LOST_S:
                # Stopped by something else, or the driver gone: said now, so the emergency park tries again at
                # once (28 December 2026: it waited out the 150 s with the owner standing in the rain).
                raise Refusal("SLEW_TIMED_OUT", "The park was stopped before the mount was home.")
            if time.monotonic() > end:
                self._stop()
                raise Refusal("SLEW_TIMED_OUT", "The INDI driver did not say it had parked in time; stopped.")
            self.c.pump(0.5)

    def still_allowed(self):
        """Mount's own check, put here by Mount.home(); nothing on its own."""

    def parked(self):
        return self._get("TELESCOPE_PARK", "PARK") == "On"

    def at_home(self):
        """At the pole home by the axes, as direct.py reads it, parked or not:
        EQMod starts unparked when it has no park saved (17 December 2026:
        a jog from home was then judged by the hour angle, which means
        nothing at the pole, and refused as 8 h from the meridian)."""
        # Parked counts only at the pole: EQMod's park can be set elsewhere,
        # and home skips the limit checks.
        ra_axis, dec_axis = self.axes()
        return abs((ra_axis + 180) % 360 - 180) < 0.3 and abs(90 - dec_axis) < 0.3

    def set_site(self, latitude, longitude):
        self._set("GEOGRAPHIC_COORD", LAT=f"{latitude:.6f}", LONG=f"{longitude % 360:.6f}")
        self._set("TIME_UTC", UTC=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime()), OFFSET="0")
        geo = self._get("GEOGRAPHIC_COORD")
        return float(geo["LAT"]), float(geo["LONG"])

    # -- the serial-port interface mount.py uses

    def reset_input_buffer(self):
        self.reply = b""

    def write(self, command):
        try:
            self.reply = self._answer(bytes(command))
        except indi.IndiError as error:
            raise Refusal("HANDSET_NOT_ANSWERING", f"The INDI driver did not answer: {error}") from None

    def read_until(self, terminator=b"#", size=64):
        reply, self.reply = self.reply, b""
        return reply

    def close(self):
        self.c.close()

    def _answer(self, c):
        kind = c[:1]
        if kind == b"K":
            # A driver left in simulation (INDI restores saved settings) would
            # report moves that never happened: not a mount, unless asked for.
            if self._get("SIMULATION", "ENABLE") == "On" and not self.simulation_ok:
                return b""
            return c[1:2] + b"#" if self._get("CONNECTION", "CONNECT") == "On" else b""
        if kind == b"h":
            t = time.localtime()      # a year of 22 would read as "not set up"
            return bytes([t.tm_hour, t.tm_min, t.tm_sec, t.tm_mon, t.tm_mday, t.tm_year % 100, 0, 0]) + b"#"
        if kind == b"L":
            return (b"1" if self._slewing() else b"0") + b"#"
        if kind == b"e":
            ra, dec = self.pointing()
            return f"{_hex(ra)},{_hex(dec)}#".encode()
        if kind == b"z":
            ra_axis, dec_axis = self.axes()
            return f"{_hex(ra_axis)},{_hex(dec_axis)}#".encode()
        if kind == b"r":
            ra, dec = (int(x, 16) / 2**32 * 360 for x in c[1:].decode().split(","))
            self._goto(ra, dec if dec < 180 else dec - 360)
            return b"#"
        if kind == b"T":
            if not (c[1] == 0 and self.parked()):
                self._set("TELESCOPE_TRACK_STATE", **{"TRACK_ON" if c[1] else "TRACK_OFF": "On"})
            return b"#"
        if kind == b"M":
            self._stop()
            return b"#"
        if kind == b"P":
            axis, order = RA if c[2] == 16 else DEC, c[3]
            if order in (36, 37):
                speed = RATES.get(c[4], 0)
            else:
                speed = (c[4] * 256 + c[5]) / 4 / 3600
            self._rate(axis, speed if order in (36, 6) else -speed)
            return b"#"
        return b""


# -- the simulator check

def simulated(port=SIM_PORT, say=print, driver="indi_eqmod_telescope", lead=None):
    """indiserver with EQMod, simulation switched on before it connects and
    its port pointed nowhere: (server process, client). `lead`: a pretend board's lead instead (pretend_lead), EQMod as on a real one."""
    cache = config.DATA / "cache"
    # Something already answering there would be driven instead of ours.
    try:
        indi.socket.create_connection(("127.0.0.1", port), timeout=1).close()
        raise Refusal("INVALID_REQUEST", f"Something already answers on port {port}: not using it.")
    except OSError:
        pass
    log = open(cache / "indimount-sim.log", "w")
    # Its own settings (INDI's own advice for tests) and its own home: EQMod
    # keeps its park position and scope settings in ~/.indi/ParkData.xml and
    # ScopeConfig.xml whatever INDICONFIG says (16 December 2026: the first
    # runs left the simulator's park and port there for the real driver).
    home = cache / ("indimount-sim-power" if lead else "indimount-sim-home")
    if lead:
        shutil.rmtree(home, ignore_errors=True)         # no park of an earlier run's written into the board
    (home / ".indi").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, HOME=str(home), INDICONFIG=str(home / ".indi" / "EQMod Mount_config.xml"))
    # Its own local socket (-u), so it runs beside serve's server.
    server = subprocess.Popen(["indiserver", "-p", str(port), "-u", str(home / "indi.sock"),
                               driver], stdout=log, stderr=subprocess.STDOUT, env=env)
    try:
        client = None
        for _ in range(20):
            try:
                client = indi.Indi(port=port)
                break
            except OSError:
                time.sleep(0.25)
        if client is None:
            raise Refusal("HANDSET_NOT_ANSWERING", "indiserver did not start (cache/indimount-sim.log)")
        client.wait_for(DEVICE, "SIMULATION", 10)
        if client.get(DEVICE, "DEVICE_AUTO_SEARCH") is not None:
            # A failed connection would otherwise try the serial ports in turn.
            client.set(DEVICE, "DEVICE_AUTO_SEARCH", INDI_DISABLED="On")
        if lead:
            client.set(DEVICE, "SIMULATION", DISABLE="On")
            client.set(DEVICE, "DEVICE_PORT", PORT=lead)
            client.connect(DEVICE)
            client.wait_for(DEVICE, "CURRENTSTEPPERS", 10)
            client.pump(1.5)
            return server, client
        client.set(DEVICE, "DEVICE_PORT", PORT="/dev/null-no-mount")
        client.set(DEVICE, "SIMULATION", ENABLE="On")
        client.pump(0.5)
        if client.get(DEVICE, "SIMULATION", "ENABLE") != "On":
            raise Refusal("INVALID_REQUEST", "EQMod would not go into simulation; not connecting it.")
        say("EQMod in simulation, port pointed nowhere")
        return server, client
    except BaseException:
        server.terminate()
        raise


@contextlib.contextmanager
def pretend_lead(board):
    """The path of a serial lead with simulator.py's pretend board at its end, for EQMod itself to talk to."""
    import pty
    import threading
    import tty
    ours, theirs = pty.openpty()
    tty.setraw(ours)
    tty.setraw(theirs)
    ending = threading.Event()

    def answer():
        waiting = b""
        while not ending.is_set():
            if not select.select([ours], [], [], 0.2)[0]:
                continue
            try:
                waiting += os.read(ours, 256)
            except OSError:
                return
            while b"\r" in waiting:
                message, waiting = waiting.split(b"\r", 1)
                if b":" in message:
                    os.write(ours, board.exchange(message[message.rindex(b":"):] + b"\r"))
    thread = threading.Thread(target=answer, daemon=True)
    thread.start()
    try:
        yield os.ttyname(theirs)
    finally:
        ending.set()
        thread.join(2)
        os.close(ours)
        os.close(theirs)


def sim_power(step, driver, say=print):
    """A power cut away from home, EQMod itself on a pretend board: set up at home, switched off and on with the tube away, its
    place given back, and EQMod started again where it stands."""
    import simulator
    away = (POWER_ON + 1234567, POWER_ON + 2345678)
    with contextlib.ExitStack() as after:
        def start(board):
            server, client = simulated(say=say, driver=driver, lead=after.enter_context(pretend_lead(board)))
            after.callback(lambda: (server.terminate(), server.wait(10)))
            return server, client
        board = simulator.SimulatedBoard()
        server, client = start(board)
        step("EQMod sets up a pretend board at home", at_pole_home(counts_of(client)), str(counts_of(client)))
        client.close()
        server.terminate()
        server.wait(10)
        board = simulator.SimulatedBoard()                  # its power back: the switch-on counts, set up by nobody
        told = tell_place(board, away)
        orders = len(board.orders)
        server, client = start(board)
        counts, known = counts_of(client), any("already initialized" in words for words in client.messages)
        client.close()
        step("after a power cut away from home EQMod goes on from the place given back, and nothing turned",
             told and known and all(abs(a - b) < 50 for a, b in zip(counts, away)) and not any(o[1] == "J" for o in board.orders[orders:]),
             f"counts {counts[0]:.0f}, {counts[1]:.0f}; EQMod took the board as set up: {known}")


def sim(say=print, driver="indi_eqmod_telescope"):
    import config
    import mount
    site = config.example()["site"]
    lat, lon = site["latitude"], site["longitude"]
    server, client = simulated(say=say, driver=driver)
    steps = []

    def step(what, ok, detail=""):
        steps.append(ok)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    try:
        hand = IndiHandset(client, lambda: mount.true_sidereal(site), site=(lat, lon))
        hand.simulation_ok = True
        step("site given to the driver", hand.set_site(lat, lon)[0] == round(lat, 6) or hand.site_problem() is None,
             f"{hand.site_problem() or 'matches'}")
        m = mount.Mount(handset=hand, watch=False)
        ra0, dec0 = hand.pointing()
        step("position read", True, f"RA {ra0:.3f}°, Dec {dec0:.3f}°, parked {hand.parked()}")
        ha = 2.0 * 15        # two hours east of the meridian, Dec 40: well up from the example site
        ra = (mount.true_sidereal(site) - ha) % 360
        t = time.monotonic()
        m.goto(ra, 40.0)
        got_ra, got_dec = hand.pointing()
        off = math.degrees(math.acos(min(1, math.sin(math.radians(40)) * math.sin(math.radians(got_dec)) +
                                         math.cos(math.radians(40)) * math.cos(math.radians(got_dec)) *
                                         math.cos(math.radians(got_ra - ra)))))
        step("GoTo through mount.py", off < 0.1, f"{off * 60:.1f}' off after {time.monotonic() - t:.0f} s")
        step("tracking after the GoTo", hand._get("TELESCOPE_TRACK_STATE", "TRACK_ON") == "On")
        # A GoTo that ends with RA turning back leaves its slack open; mount.py comes at it again from the east (1 January 2027).
        target = {"id": "west", "ra": (mount.true_sidereal(site) - 15) % 360, "dec": 40.0}
        place = mount.where(target, site)       # its place today: a target's own is for 2000
        m.goto((mount.true_sidereal(site) - place[0]) % 360, place[1])
        seen, rate = [], hand._rate
        hand._rate = lambda axis, speed: (rate(axis, speed), seen.append((speed, mount.wrap(m.axes()[0]))))[0]
        began, t = mount.wrap(m.axes()[0]), time.monotonic()
        aimed = m.from_behind(target, site, 0.0, [0.0, 0.0], True)
        del hand._rate
        back, ended = began - min([a for _, a in seen], default=began), mount.wrap(m.axes()[0])
        off = mount.wrap(mount.true_sidereal(site) - hand.pointing()[0] - mount.where(target, site)[0])
        step("come at again from the east, RA's slack taken up", aimed[2] and hand.looking_west() and back > mount.RA_SLACK
             and ended > began - back + mount.RA_SLACK and abs(off) < 0.1,
             f"RA {back:.2f}° back and {ended - began + back:.2f}° on, {abs(off) * 60:.1f}' off, the same side, {time.monotonic() - t:.0f} s")
        # The same by EQMod itself, which also serves Ekos's own slews: after a GoTo that ends going back, as tracking goes on.
        if kept_slack(client, 0.35):
            m.goto((mount.true_sidereal(site) - 30) % 360, 40.0)        # west, then back to the east on the same side
            heard = len(client.messages)
            ra = (mount.true_sidereal(site) - 15) % 360
            m.goto(ra, 40.0)
            client.pump(2)
            said = [x for x in client.messages[heard:] if x and "Performing backlash" in x]
            off = mount.wrap(hand.pointing()[0] - ra)
            step("EQMod takes up RA's slack itself as tracking goes on after a GoTo back", len(said) >= 2 and abs(off) < 0.05 and
                 hand._get("TELESCOPE_TRACK_STATE", "TRACK_ON") == "On", f"run through {len(said)} times, {abs(off) * 60:.1f}' off after")
            kept_slack(client, 0)
        dec_before = hand.pointing()[1]
        hand.write(bytes([80, 2, 17, 36, 7, 0, 0, 0]))     # Dec, fixed rate 7 (1°/s), positive
        client.pump(2)
        hand.write(b"M")
        client.pump(1)
        moved = hand.pointing()[1] - dec_before
        step("a fixed-rate Dec slew, then stop", abs(moved) > 0.3 and not hand._slewing(),
             f"Dec moved {moved:+.2f}° (dec_sign {hand.dec_sign}: the reading went "
             f"{'up' if moved > 0 else 'down'} for plus)")
        m.stop()
        # A reversal while the axis turns: EQMod silently refuses a speed
        # change in the other direction (17 December 2026, the real mount),
        # so the axis is stopped and seen still on fresh reports first.
        hand._rate(DEC, 1.0)
        client.pump(1.5)
        before = hand.pointing()[1]
        hand._rate(DEC, -1.0)
        client.pump(2)
        after = hand.pointing()[1]
        hand._rate(DEC, 0)
        client.pump(1)
        step("a reversal while turning", (after - before) * (moved or 1) < 0 and not hand._slewing(),
             f"Dec went {after - before:+.2f}° after the reversal")
        m.stop()
        # The refusals: a driver on another site is not sent a GoTo, and the
        # limits (mount.py's own, the same for every link) still refuse.
        hand.site = (lat + 1.0, lon)
        try:
            m.goto(ra, 40.0)
            step("GoTo refused when the driver's site differs", False)
        except Refusal as refusal:
            step("GoTo refused when the driver's site differs", refusal.code_name == "GOTO_REFUSED")
        finally:
            hand.site = (lat, lon)
        # On the meridian, 15° above the southern horizon: below the 20° floor.
        low = {"ra": mount.true_sidereal(site) % 360, "dec": lat - 90 + 15}
        for label, check, code in (
                ("a target 15° up refused", lambda: mount.check_target(low, site, "low"),
                 "TARGET_BELOW_ALTITUDE_LIMIT"),
                ("a target 9 h from the meridian refused", lambda: mount._plan(9 * 15, 40.0, 30.0, "far west"),
                 "TARGET_BEYOND_HOUR_ANGLE_LIMIT")):
            try:
                check()
                step(label, False)
            except Refusal as refusal:
                step(label, refusal.code_name == code, refusal.code_name)
        step("mount.py's stop", not hand._slewing())
        native_limits(client, hand, m, mount, site, step)

        def to(hours, dec):
            hand._goto((mount.true_sidereal(site) - hours * 15) % 360, dec)
            client.pump(1.0)

        def settle(watch, seconds=60):
            end = time.monotonic() + seconds
            while hand._slewing() and time.monotonic() < end:
                watch()
                client.pump(0.5)
            watch()
        if inbuilt_mended(driver):
            inbuilt_steps(client, hand, mount, site, step, to, settle)
        else:
            seen = []
            whole = inbuilt_steps(client, hand, mount, site, lambda what, ok, detail="": seen.append((what, detail)), to, settle)
            step("Inbuilt without the mend: caught before any GoTo on it", not whole, "; ".join(seen[-1]))
        if client.get(DEVICE, "TELESCOPE_HOME", "SET") is not None:     # our build of EQMod
            was = counts_of(client)
            hand._rate(DEC, 1.0)
            client.pump(1)
            step("home not set while an axis turns", not home_set_here(client, say))
            hand._rate(DEC, 0)
            hand._stop()
            client.set(DEVICE, "TELESCOPE_TRACK_STATE", TRACK_OFF="On")
            client.pump(2)
            step("put home by hand, the mount left on: home set where it stands", not at_pole_home(was)
                 and home_set_here(client, say), f"counts {was[0]:.0f}, {was[1]:.0f} before, "
                 "{:.0f}, {:.0f} after".format(*counts_of(client)))
            hand._rate(DEC, 1.0)
            client.pump(2)
            hand._rate(DEC, 0)
            client.pump(1)
        hand.go_home(timeout=120)
        step("park", hand.parked())
        try:
            hand._rate(DEC, 1.0)
            step("a fixed-rate turn refused while parked", False)
        except Refusal as refusal:
            step("a fixed-rate turn refused while parked", hand.parked() and not hand._slewing(),
                 refusal.code_name)
    finally:
        client.close()
        server.terminate()
        server.wait(10)
    sim_power(step, driver, say)
    return all(steps)


def floor_at(client, height):
    """EQMod's own horizon limits, as one flat floor all the way round. Setting
    a point adds it; LISTADDCURRENT would add where the tube points instead."""
    client.set(DEVICE, "HORIZONLIMITSMANAGE", HORIZONLIMITSLISTCLEAR="On")
    for bearing in (0, 90, 180, 270, 359.9):
        client.set(DEVICE, "HORIZONLIMITSPOINT", HORIZONLIMITS_POINT_AZ=bearing, HORIZONLIMITS_POINT_ALT=height)
        client.pump(0.3)


def kept_floor(client, height):
    """EQMod told the mount's least altitude as limits of its own, for every
    program that moves the mount through it (Ekos, PHD2), and read back: a
    GoTo to below it is refused, and tracking stops on reaching it. Raises
    where what it reads back is not what it was told.

    The floor only, never the measured skyline: the tube's home at the pole is
    behind the house here, and EQMod would stop the mount there. Nor its
    limits on a slew or a GoTo under way: they judge where the tube is now,
    so a way out from below the floor would be stopped too, and a fixed-rate
    slew runs past them anyway (the simulator, 19 December 2026)."""
    client.wait_for(DEVICE, "HORIZONLIMITSPOINT", 10)
    floor_at(client, height)
    client.set(DEVICE, "HORIZONLIMITSLIMITGOTO", HORIZONLIMITSLIMITGOTOENABLE="On")
    client.set(DEVICE, "HORIZONLIMITSONLIMIT", HORIZONLIMITSONLIMITTRACK="On", HORIZONLIMITSONLIMITSLEW="Off",
               HORIZONLIMITSONLIMITGOTO="Off")
    client.pump(0.5)
    read = []
    for way in ("HORIZONLIMITSLISTFIRST", *["HORIZONLIMITSLISTNEXT"] * 4):
        client.set(DEVICE, "HORIZONLIMITSTRAVERSE", **{way: "On"})
        client.pump(0.3)
        read.append(tuple(float(client.get(DEVICE, "HORIZONLIMITSPOINT", f"HORIZONLIMITS_POINT_{x}")) for x in ("AZ", "ALT")))
    ok = ([az for az, _ in read] == [0, 90, 180, 270, 359.9] and all(abs(alt - height) < 0.01 for _, alt in read)
          and client.get(DEVICE, "HORIZONLIMITSLIMITGOTO", "HORIZONLIMITSLIMITGOTOENABLE") == "On"
          and client.get(DEVICE, "HORIZONLIMITSONLIMIT", "HORIZONLIMITSONLIMITTRACK") == "On")
    if not ok:
        raise Refusal("HANDSET_NOT_SET_UP", f"EQMod did not keep the {height:g}° floor it was told: it reads back {read}.")


def kept_limits(client, hours, sun):
    """INDI told the hour angle and the distance from the Sun as limits of
    its own, for every program that moves the mount through it, and read back.
    False where this INDI has none (TELESCOPE_LIMITS is ours, not in a release
    yet). Raises where what it reads back is not what it was told."""
    if client.get(DEVICE, "TELESCOPE_LIMITS") is None:
        return False
    client.set(DEVICE, "TELESCOPE_LIMITS", HOUR_ANGLE=hours, SUN_DISTANCE=sun)
    client.pump(0.5)
    read = [float(client.get(DEVICE, "TELESCOPE_LIMITS", x)) for x in ("HOUR_ANGLE", "SUN_DISTANCE")]
    if any(abs(a - b) > 0.01 for a, b in zip(read, (hours, sun))):
        raise Refusal("HANDSET_NOT_SET_UP", f"INDI did not keep the limits it was told ({hours:g} h, {sun:g}°): it reads back {read}.")
    return True


def kept_slack(client, degrees):
    """EQMod told RA's slack, to run through fast each time RA changes direction, whoever moves the mount, its count put back
    after (its own backlash setting). Zero turns it off. EQMod before our slack-direction change forgets which way a GoTo
    went, and does not do it as tracking goes on after one. False where the driver has no such setting."""
    a_turn = client.get(DEVICE, "STEPPERS", "RASteps360")
    if client.get(DEVICE, "BACKLASH") is None or not a_turn:
        return False
    steps = max(10, round(float(a_turn) * degrees / 360))
    client.set(DEVICE, "BACKLASH", BACKLASHRA=steps, BACKLASHDE=client.get(DEVICE, "BACKLASH", "BACKLASHDE"))
    client.set(DEVICE, "USEBACKLASH", USEBACKLASHRA="On" if degrees else "Off", USEBACKLASHDE="Off")
    client.pump(0.5)
    return float(client.get(DEVICE, "BACKLASH", "BACKLASHRA")) == steps and \
        (client.get(DEVICE, "USEBACKLASH", "USEBACKLASHRA") == "On") == bool(degrees)


def native_limits(client, hand, m, mount, site, step):
    """What EQMod's horizon limits do by themselves (docs/roadmap.md, "The
    mount's limits"): asked of the driver directly, past mount.py's checks,
    as Ekos or PHD2 would."""
    def to(hours, dec):
        hand._goto((mount.true_sidereal(site) - hours * 15) % 360, dec)
        client.pump(1.0)

    def settle(seconds=60):
        end = time.monotonic() + seconds
        while hand._slewing() and time.monotonic() < end:
            client.pump(0.5)

    def tracking():
        return hand._get("TELESCOPE_TRACK_STATE", "TRACK_ON") == "On"
    if client.get(DEVICE, "HORIZONLIMITSPOINT") is None:
        step("EQMod's horizon limits offered", False)
        return
    try:
        kept_floor(client, mount.MIN_ALTITUDE)
        step("EQMod keeps the floor serve gives it", True)
    except Refusal as refusal:
        step("EQMod keeps the floor serve gives it", False, refusal.message)
    to(-2, 40)
    settle()
    before = hand.axes()
    try:
        to(0, site["latitude"] - 90 + 10)       # on the meridian, 10 degrees up
        refused = "no answer of its own"
    except Refusal as refusal:
        refused = refusal.message
    settle()
    moved = max(abs((a - b + 180) % 360 - 180) for a, b in zip(hand.axes(), before))
    step("EQMod itself refuses a GoTo under its floor", moved < 1, f"moved {moved:.1f}°; {refused}")
    if kept_limits(client, mount.max_hour_angle(), mount.SUN_DISTANCE):
        step("INDI keeps the hour angle and Sun limits serve gives it", True)
        far_limits(client, hand, mount, site, step, to, settle, mount.max_hour_angle(), mount.SUN_DISTANCE)
        far_limits(client, hand, mount, site, step, to, settle, 2, 75)      # as `limits` does on the real mount
    else:
        step("INDI's hour angle and Sun limits", True, "this INDI has none: only mount.py holds them")
    to(-2, 40)
    settle()
    was = tracking()
    floor_at(client, 89)                        # the floor raised over the tube: it is now outside
    client.pump(3)
    said = [line for line in client.messages[-12:] if "orizon" in line]
    step("EQMod itself stops tracking outside its limits", was and not tracking(),
         f"tracking {was} -> {tracking()}; it said: {said[-4:]}")
    try:
        # Reported, not judged: eqmodbase.cpp's MoveNS and MoveWE leave the
        # state as it was ("//TrackState = SCOPE_SLEWING;"), so the limit on
        # slews has nothing to stop when the mount was not tracking.
        hand._rate(DEC, 1.0)
        client.pump(3)
        ended = not hand._slewing()
        step("a fixed-rate slew from rest outside EQMod's limits", True,
             "EQMod ended it" if ended else "EQMod let it run (known: our own checks are needed for these)")
    except Refusal as refusal:
        step("a fixed-rate slew from rest outside EQMod's limits", not hand._slewing(), refusal.code_name)
    finally:
        client.set(DEVICE, "HORIZONLIMITSMANAGE", HORIZONLIMITSLISTCLEAR="On")
        hand._stop()


def far_limits(client, hand, mount, site, step, to, settle, hours, nearest):
    """INDI's own hour angle and Sun limits, asked past mount.py as Ekos would: a GoTo past each refused, one inside allowed,
    tracking and a fixed-rate turn stopped. Set to `hours` and `nearest` for it, and put back to mount.py's own after."""
    from astropy.coordinates import get_sun
    from astropy.time import Time

    def tracking():
        return hand._get("TELESCOPE_TRACK_STATE", "TRACK_ON") == "On"

    def refused(label, *place):
        before = hand.axes()
        try:
            to(*place)
            said = "no answer of its own"
        except Refusal as refusal:
            said = refusal.message
        settle()
        moved = max(abs((a - b + 180) % 360 - 180) for a, b in zip(hand.axes(), before))
        step(label, moved < 1 and "Goto refused" in said, f"moved {moved:.1f}°; {said}")
    try:
        kept_limits(client, hours, 0)
        refused(f"INDI itself refuses a GoTo {hours + 0.1:g} h west", hours + 0.1, 60)
        refused(f"INDI itself refuses a GoTo {hours + 0.1:g} h east", -hours - 0.1, 60)
        to(hours - 0.2, 60)
        settle()
        ha = ((mount.true_sidereal(site) - hand.pointing()[0]) / 15 + 12) % 24 - 12
        step(f"and allows one {hours - 0.2:g} h west", abs(ha - hours + 0.2) < 0.05, f"it stands {ha:.2f} h west")
        was = tracking()
        kept_limits(client, ha - 0.01, 0)       # the limit brought to the tube, not hours waited for the sky
        client.pump(3)
        step("INDI itself stops tracking at the hour angle", was and not tracking(), f"tracking {was} -> {tracking()}")
        ended, moved = {}, {}
        for rate in (1.0, -1.0):
            start = hand.pointing()[0]
            hand._rate(RA, rate)
            client.pump(3)
            turned = (hand.pointing()[0] - start + 180) % 360 - 180
            # By what was asked: one stopped at once has hardly moved, and the sky's own turning then decides its sign (1 January 2027).
            ended["out" if rate > 0 else "back"] = not hand._slewing()
            moved["out" if rate > 0 else "back"] = round(turned, 2)
            hand._rate(RA, 0)
            client.pump(1)
        step("INDI itself stops a fixed-rate turn further out, and lets one back", ended == {"out": True, "back": False} and moved["back"] > 1,
             f"stopped {ended}, RA turned {moved}")
        sun = get_sun(Time.now())
        ha = ((mount.true_sidereal(site) - sun.ra.deg) / 15 + 12) % 24 - 12
        kept_limits(client, 0, nearest)
        lat, dec, h = (math.radians(x) for x in (site["latitude"], sun.dec.deg, ha * 15))
        if math.sin(lat) * math.sin(dec) + math.cos(lat) * math.cos(dec) * math.cos(h) > 0:
            refused(f"INDI itself refuses a GoTo {nearest - 10:g}° from the Sun", ha, sun.dec.deg + nearest - 10)
        else:
            step("INDI's Sun limit", True, "NOT TRIED: the Sun is down there now")
    except Refusal as refusal:
        step("INDI's own limits, to the end", False, refusal.message)
    finally:
        hand._stop()
        kept_limits(client, mount.max_hour_angle(), mount.SUN_DISTANCE)


def under_floor(client, hand, mount, site, step):
    """EQMod's own floor, as serve gave it: a GoTo 2° under it on the meridian asked past mount.py, and stopped at once if it goes."""
    before, said = hand.axes(), "no answer of its own"
    try:
        hand._goto(mount.true_sidereal(site) % 360, site["latitude"] - 90 + mount.MIN_ALTITUDE - 2)
        client.pump(2.0)
        if hand._slewing():
            hand._stop()
    except Refusal as refusal:
        said = refusal.message
    moved = max(abs((a - b + 180) % 360 - 180) for a, b in zip(hand.axes(), before))
    step(f"EQMod itself refuses a GoTo {mount.MIN_ALTITUDE - 2:g}° up", moved < 1 and said != "no answer of its own", f"moved {moved:.1f}°; {said}")


INBUILT_PLACES = ((-2.0, 50), (-2.0 + 10 / 15, 60))      # hour angle, Dec: 10 degrees apart on each axis, two hours east


def inbuilt_steps(client, hand, mount, site, step, to, settle):
    """INDI's Inbuilt alignment plugin chosen after another one (docs/development/offering-to-indi.md, "The Inbuilt
    alignment plugin"): the place read must stay as it was, and a GoTo then turn each axis by what the RA, the Dec and the
    time say. An INDI without the mend reads another place at once, with nothing moving, so it is caught there and no GoTo
    is sent on it: False."""
    turn = [float(client.get(DEVICE, "STEPPERS", x)) for x in ("RASteps360", "DESteps360")]
    sense = []          # which way the counts go for a plus, from the first GoTo, made without Inbuilt

    def between(a, b):
        return (b - a + 180) % 360 - 180

    def stands():
        """The axes' angles by the motors' own counts, and the sidereal time they were read at."""
        client.pump(1.5)
        return *(c / t * 360 for c, t in zip(counts_of(client), turn)), mount.true_sidereal(site)

    def choose(plugin):
        client.set(DEVICE, "ALIGNMENT_SUBSYSTEM_MATH_PLUGINS", **{plugin: "On"})
        client.pump(1.5)

    def go(ra, dec, most=None):
        start = stands()

        def far():
            if most and max(abs(between(a, b * 360 / t)) for a, b, t in zip(start, counts_of(client), turn)) > most:
                raise Refusal("GOTO_REFUSED", f"An axis has turned more than {most}° for a GoTo of 10°: stopped.")
        to(between(ra, mount.true_sidereal(site)) / 15, dec)
        settle(far)
        return start, stands()

    def turned(label, a, b, ra, dec):
        """The RA axis turns with the hour angle: the sky's turn less the change in RA."""
        due = between(a[2], b[2]) - ra, dec
        got = [between(x, y) for x, y in zip(a[:2], b[:2])]
        if not sense:
            sense[:] = [1 if x * y > 0 else -1 for x, y in zip(due, got)]
        got = [g * s for g, s in zip(got, sense)]
        step(label, all(abs(x - y) < 0.1 for x, y in zip(due, got)),
             f"RA axis {got[0]:+.3f}° (due {due[0]:+.3f}°), Dec axis {got[1]:+.3f}° (due {due[1]:+.3f}°)")

    was = next((k for k in ("ALIGN_METHOD_EQMOD", "ALIGN_METHOD_SUBSYSTEM") if client.get(DEVICE, "ALIGN_METHOD", k) == "On"), None)
    if was is None or client.get(DEVICE, "ALIGNMENT_SUBSYSTEM_MATH_PLUGINS", "INBUILT_MATH_PLUGIN") is None:
        step("INDI's alignment plugins offered", False)
        return False
    if float(client.get(DEVICE, "ALIGNMENT_POINTSET_SIZE", "ALIGNMENT_POINTSET_SIZE") or 0):
        step("INDI's list of alignment points empty before it starts", False, "it holds some, which this test would clear")
        return False
    (hours, dec), (hours_2, dec_2) = INBUILT_PLACES
    try:
        client.set(DEVICE, "ALIGN_METHOD", ALIGN_METHOD_SUBSYSTEM="On")
        choose("Nearest Math Plugin")
        ra = (mount.true_sidereal(site) - hours * 15) % 360
        step_ra, step_dec = -(hours_2 - hours) * 15, dec_2 - dec
        go(ra, dec)
        turned("Nearest, no sync: a GoTo 10° away on each axis", *go(ra + step_ra, dec_2), step_ra, step_dec)
        for syncs, way in ((0, -1), (1, 1)):
            choose("Nearest Math Plugin")
            if syncs:       # the sky said to be half a degree of RA further on, as a night's first sync says
                here = hand.pointing()
                client.set(DEVICE, "ON_COORD_SET", SYNC="On")
                client.set(DEVICE, "EQUATORIAL_EOD_COORD", RA=((here[0] + 0.5) % 360) / 15, DEC=here[1])
                client.pump(1.5)
                client.set(DEVICE, "ON_COORD_SET", TRACK="On")
                step("the sync taken", abs(between(here[0] + 0.5, hand.pointing()[0])) < 0.05)
            label = "one sync" if syncs else "no sync"
            before = hand.pointing()
            choose("INBUILT_MATH_PLUGIN")
            here = hand.pointing()
            same = all(abs(between(x, y)) < 0.1 for x, y in zip(before, here))
            step(f"Inbuilt chosen after Nearest, {label}: the place read stays", same,
                 f"RA {before[0]:.3f}°, Dec {before[1]:+.3f}°, then RA {here[0]:.3f}°, Dec {here[1]:+.3f}°")
            if not same:
                return False
            turned(f"Inbuilt, {label}: a GoTo 10° away on each axis",
                   *go(here[0] + way * step_ra, here[1] + way * step_dec, most=15), way * step_ra, way * step_dec)
        return True
    finally:
        hand._stop()
        client.set(DEVICE, "ON_COORD_SET", TRACK="On")
        client.set(DEVICE, "ALIGNMENT_POINTSET_ACTION", CLEAR="On")
        client.set(DEVICE, "ALIGNMENT_POINTSET_COMMIT", ALIGNMENT_POINTSET_COMMIT="On")
        choose("Nearest Math Plugin")
        client.set(DEVICE, "ALIGN_METHOD", **{was: "On"})
        # EQMod keeps the sync in a list of its own as well: left there, home read half a degree off (1 January 2027).
        client.set(DEVICE, "ALIGNLIST", ALIGNLISTCLEAR="On")


def inbuilt_mended(driver):
    """Whether this build of EQMod has INDI's alignment library with the mend beside it: its BUILD.txt says so."""
    made = Path(shutil.which(driver) or driver).with_name("BUILD.txt")
    return made.is_file() and "Inbuilt plugin mended" in made.read_text(encoding="utf-8")


def inbuilt(dry_run=False, say=print):
    """INDI's Inbuilt alignment plugin on the real mount, `serve` running on a build with the mend (its BUILD.txt says so).
    Then parked."""
    import mount
    site = config.load()["site"]
    for hours, dec in INBUILT_PLACES:
        mount.check_target({"ra": (mount.true_sidereal(site) - hours * 15) % 360, "dec": dec}, site, f"{hours:+.2f} h, Dec {dec:+d}°")
    places = "GoTos between 2 h east at Dec +50° and 1.3 h east at Dec +60°, on Nearest, then on Inbuilt without a sync and after one; then home"
    if dry_run:
        say(f"DRY RUN: {places}. All are inside mount.py's limits; nothing sent.")
        return True
    if not mount.eqmod_serving():
        raise Refusal("MOUNT_NOT_CONNECTED", "EQMod is not being served: ./ty indimount serve first, on the build with the mend.")
    driver = json.loads(SERVING.read_text(encoding="utf-8")).get("driver", "none named")
    if not inbuilt_mended(driver):
        raise Refusal("HANDSET_NOT_SUPPORTED", f"{driver} is not a build with the Inbuilt plugin mended: without it the mount goes to a wrong place.")
    m = mount.Mount(watch=False)
    hand, client = m.s, m.s.c
    steps = []

    def step(what, ok, detail=""):
        steps.append(ok)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    def to(hours, dec):
        target = {"ra": (mount.true_sidereal(site) - hours * 15) % 360, "dec": dec}
        mount.check_target(target, site, f"{hours:+.2f} h, Dec {dec:+.0f}°")
        m.may_move()
        hand._goto(target["ra"], dec)
        client.pump(1.0)

    def settle(watch, seconds=120):
        end = time.monotonic() + seconds
        while hand._slewing():
            m.still_allowed()
            watch()
            if time.monotonic() > end:
                raise Refusal("SLEW_TIMED_OUT", "Still moving after two minutes.")
            client.pump(0.5)
        watch()
    m.may_move()
    say(places)
    with m.stopped_if_it_fails():
        inbuilt_steps(client, hand, mount, site, step, to, settle)
    m.may_move()
    hand.go_home(timeout=180)
    step("parked at home, and read as home", hand.parked() and hand.at_home())
    say("PASSED" if all(steps) else "NOT PASSED")
    return all(steps)


def limits(dry_run=False, say=print):
    """INDI's own hour angle and Sun limits on the real mount, `serve` running on the build that has them. They are set to 2 h
    and 75° for it, so that every place asked for is one mount.py allows too: a limit that failed would let the tube go
    somewhere safe. Then parked."""
    import mount
    site = config.load()["site"]
    places = "GoTos 2.1 h west, 2.1 h east, 1.8 h west at Dec +60°, a 3 s turn of RA out and back, then 65° north of the Sun, then 18° up in the south; then home"
    if dry_run:
        for hours in (2.1, -2.1, 1.8):
            mount.check_target({"ra": (mount.true_sidereal(site) - hours * 15) % 360, "dec": 60}, site, f"{hours:+g} h, Dec +60°")
        say(f"DRY RUN: {places}. All are inside mount.py's limits; nothing sent.")
        return True
    if not mount.eqmod_serving():
        raise Refusal("MOUNT_NOT_CONNECTED", "EQMod is not being served: ./ty indimount serve first, on the build with the limits.")
    m = mount.Mount(watch=False)
    hand, client = m.s, m.s.c
    if client.get(DEVICE, "TELESCOPE_LIMITS") is None:
        raise Refusal("HANDSET_NOT_SUPPORTED", "This INDI has no limits of its own: [mount] eqmod_driver in config.toml names another build.")
    steps = []

    def step(what, ok, detail=""):
        steps.append(ok)
        say(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + detail if detail else ''}")

    def to(hours, dec):
        target = {"ra": (mount.true_sidereal(site) - hours * 15) % 360, "dec": dec}
        mount.check_target(target, site, f"{hours:+.1f} h, Dec {dec:+.0f}°")
        m.may_move()
        hand._goto(target["ra"], dec)
        client.pump(1.0)

    def settle(seconds=120):
        end = time.monotonic() + seconds
        while hand._slewing():
            m.still_allowed()
            if time.monotonic() > end:
                raise Refusal("SLEW_TIMED_OUT", "Still moving after two minutes.")
            client.pump(0.5)
    m.may_move()
    say(places)
    with m.stopped_if_it_fails():
        far_limits(client, hand, mount, site, step, to, settle, 2, 75)
        under_floor(client, hand, mount, site, step)
    m.may_move()
    hand.go_home(timeout=180)
    step("parked at home", hand.parked())
    say("PASSED" if all(steps) else "NOT PASSED")
    return all(steps)


REAL_HOME = config.DATA / "cache" / "indi-eqmod-home"
SERVING = config.DATA / "cache" / "indimount-serving.json"   # while serve runs
POWER_ON = 0x800000         # the board's counts when switched on
STEPS_360 = 4576000         # this rig's EQ3 Pro (EQMod's STEPPERS, 17 December 2026)


def counts_of(client):
    return (float(client.get(DEVICE, "CURRENTSTEPPERS", "RAStepsCurrent") or -1),
            float(client.get(DEVICE, "CURRENTSTEPPERS", "DEStepsCurrent") or -1))


def at_pole_home(counts, turn=STEPS_360):
    """Whether these counts are the pole home; `turn`: the Dec axis's counts for a full turn."""
    return all(abs(a - b) <= 50 for a, b in zip(counts, (POWER_ON, POWER_ON + turn / 4)))


SET_UP = config.DATA / "cache" / "eqmod-set-up.json"     # when EQMod last set the board up from home, while that stands


def set_up_from_home(now=None):
    records.write(SET_UP, {"at": now or time.time()}, indent=None)


def counts_kept(messages, counts, now=None):
    """Whether counts that read away from home are still EQMod's own, so it may be started again there: EQMod set the board up
    from home, the board has been on ever since (EQMod's word: on such a board it leaves the counts, and its home, as they
    were), and the kit has not been recorded carried since. Anything else that sets the board up forgets it (direct.py
    Board.ready, a changed link). 31 December 2026: its server killed part way through a move, the mount went on to the end of it
    and EQMod would not start again, so a night could neither go on nor be parked."""
    import kitwatch
    now = now or time.time()
    try:
        at = float((records.read(SET_UP, empty=None) or {})["at"])
    except (ValueError, KeyError, TypeError):
        return False
    return (tuple(counts) != (POWER_ON, POWER_ON)       # switched off since, and set up by something else
            and any("already initialized" in words for words in messages) and 0 <= now - at < 24 * 3600
            and float(kitwatch.status().get("since") or 0) < at)


AXES = config.DATA / "cache" / "mount-axes.json"         # where the counts last were, while EQMod serves
KEEP_S = 5                                               # how often, and so how far tracking can have gone on unkept: 75"


class Lost(Exception):
    """The mount lost its power, or its lead came out, while EQMod served it."""


def switched_on(counts):
    """A board's own counts as it is switched on, both 0x800000: EQMod's home has Dec a quarter turn from it."""
    return all(abs(x - POWER_ON) <= 2 for x in counts)


class Place:
    """Where the mount's counts are, kept while EQMod serves, and the loss of its power noticed: a board just switched on reads as
    if it stood at home, wherever the tube is (31 December 2026, 22:15: with the tube on NGC 869 the next move would have gone from
    the wrong place)."""

    def __init__(self, lead, clock=time.monotonic):
        self.lead, self.mark, self.clock = lead, host.plugged(lead), clock
        self.kept_at, self.updates, self.last = None, None, None

    def look(self, client):
        """Raises Lost when the mount has gone. Only fresh readings are kept: what a driver repeats after the mount has gone is not."""
        if host.plugged(self.lead) != self.mark:
            raise Lost("its lead has left USB")
        seen = client.props.get((DEVICE, "CURRENTSTEPPERS")) or {}
        if seen.get("updates") == self.updates:
            return
        self.updates, counts = seen.get("updates"), counts_of(client)
        if min(counts) < 0:
            return
        if switched_on(counts) and self.last and max(abs(a - b) for a, b in zip(counts, self.last)) > STEPS_360 / 72:
            raise Lost("its board reads as just switched on")       # 5 degrees between two readings a fraction of a second apart
        self.last = counts
        if self.kept_at is None or self.clock() - self.kept_at >= KEEP_S:
            self.kept_at = self.clock()
            records.write(AXES, {"at": time.time(), "counts": counts, "tracking": client.get(DEVICE, "TELESCOPE_TRACK_STATE", "TRACK_ON") == "On"}, indent=None)


def last_place(now=None):
    """The record Place kept, when it may still be where the tube is: today's, away from home, the kit not carried since. Or None."""
    import kitwatch
    now = now or time.time()
    try:
        kept = records.read(AXES, empty=None) or {}
        at, counts = float(kept["at"]), [float(x) for x in kept["counts"]]
    except (ValueError, KeyError, TypeError):
        return None
    if not 0 <= now - at < 24 * 3600 or float(kitwatch.status().get("since") or 0) > at:
        return None
    return None if at_pole_home(counts) or switched_on(counts) else {"at": at, "counts": counts}


def tell_place(link, counts):
    """A board nobody has set up since it was switched on given these counts as its place; False for one that was on."""
    import direct
    board = direct.Board(link)
    if any(board.status(axis)["ready"] for axis in (direct.RA, direct.DEC)):
        return False
    for axis, count in zip((direct.RA, direct.DEC), counts):
        board.ask("F", axis)
        board.ask("E", axis, direct.encode(round(count)))
        if abs(board.position(axis) - count) > 50:
            raise Refusal("HANDSET_NOT_SET_UP", "The mount lost its power away from home and did not take its place back: nothing is moved. "
                          "With the tube put home by hand, start this again with --at-home.")
    return True


def give_place_back(link, kept, say=print):
    """The board told where it was before its power went, when it has been switched on since (EQMod then takes its counts as they
    are). Nothing turns. In doubt until the stars have said so: somebody may have moved the tube. True when it was given back."""
    import moved
    if not tell_place(link, kept["counts"]):
        return False                                    # on ever since: its counts are its own
    when = time.strftime("%H:%M", time.gmtime(kept["at"]))
    moved.suspect(f"its power went about {when} UT and its place then was given back to it", power=True)
    say(f"The mount has been without power: given back where it stood at {when} UT (counts {kept['counts'][0]:.0f}, {kept['counts'][1]:.0f}). "
        "The stars have to confirm it (./ty mount confirm) before anything unattended moves it")
    return True


def place_back(lead, say=print):
    """give_place_back over the lead, where there is a place to give."""
    import direct
    kept = last_place()
    if not kept:
        return False
    link = direct.Serial(lead, config.hardware().get("mount", {}).get("baud", 9600))
    try:
        return give_place_back(link, kept, say)
    finally:
        link.close()


def still_the_motors(lead, say=print):
    """A mount EQMod left on, stopped over its lead before EQMod opens it: it goes on with a move after its server has died, and
    EQMod will not connect while a motor turns. Only stops; sets nothing up. Nothing answering is EQMod's to say."""
    import direct
    try:
        link = direct.Serial(lead, config.hardware().get("mount", {}).get("baud", 9600))
    except Exception as problem:            # noqa: BLE001
        say(f"the lead could not be opened to stop the motors ({problem})")
        return
    try:
        board = direct.Board(link)
        for axis, name in ((direct.RA, "RA"), (direct.DEC, "Dec")):
            if board.status(axis)["running"]:
                board.halt(axis)
                say(f"the {name} motor was still turning from before: stopped")
    except (Exception, SystemExit) as problem:      # noqa: BLE001
        say(f"whether the motors are still could not be read ({problem})")
    finally:
        link.close()


def build_of(driver):
    """Which build of EQMod this is: several have called themselves 1.8. Its checksum, and the commit if BUILD.txt beside it says."""
    import hashlib
    from pathlib import Path
    file = shutil.which(driver)
    if not file:
        return f"{driver}, not found"
    made = Path(file).with_name("BUILD.txt")
    commit = next((line for line in made.read_text(encoding="utf-8").splitlines() if line.startswith("commit ")), "") if made.exists() else ""
    return f"{file}, sha256 {hashlib.sha256(Path(file).read_bytes()).hexdigest()[:16]}" + (f", {commit}" if commit else "")


def home_switch(client):
    """What EQMod's "set home" is called: SET, or HOME_SET in the older build the pretend mount is; None with a build that cannot."""
    return next((name for name in ("SET", "HOME_SET") if client.get(DEVICE, "TELESCOPE_HOME", name) is not None), None)


def home_set_here(client, say):
    """The mount counts from its pole home where it stands: for a tube put home by hand with the mount left on, whose
    counts are still those of where it was. EQMod's own "set home" (our build of 1.7): nothing turns. True once the
    counts read home; False with a build that cannot, or that refused (it does while the mount moves or tracks)."""
    if (switch := home_switch(client)) is None:
        return False
    turn = float(client.get(DEVICE, "STEPPERS", "DESteps360") or STEPS_360)     # the mount's own gears
    client.set(DEVICE, "TELESCOPE_HOME", **{switch: "On"})
    for _ in range(10):
        client.pump(0.5)
        if at_pole_home(counts_of(client), turn):
            say("EQMod counts from home where the mount stands: it was put home by hand")
            return True
    return False


def serve(port=7624, say=print, at_home=False):
    """EQMod on the real mount, the one way it is started (runs until
    stopped; start it with ./ty bg). Before EQMod opens the port:
    direct.py's recorded home is forgotten, since EQMod may rewrite the Dec
    counts and direct.py would not notice (every native move is refused until
    ./ty mount sethome at home); EQMod's own folder is cache/indi-eqmod-home,
    whose park file is shown here, because a saved park makes EQMod write the
    park counts into the board as it connects. The port is found as mount.py
    finds the EQDIR lead (serial_match). EQMod sets up a board freshly
    switched on with its own Dec convention, so start this with the mount
    switched on at home and nothing else having talked to it. `at_home`: the
    owner has said the tube is at home, so counts that read somewhere else
    (put home by hand, the mount left on) are set to home (home_set_here)."""
    import config
    import direct
    import host
    import mount
    # EQMod moves the mount for any INDI client (PHD2 too) without
    # Mount.may_move, so it is not started while the lock is there, on the
    # example site, or while another command holds the mount (which may have
    # the port open). Moves through mount.py's INDI link keep its limits;
    # other clients get EQMod's own floor only (kept_floor). indiserver 1.9.9
    # listens on every address (section "indiserver listening check").
    if mount.motion_locked():
        raise Refusal("MOTION_LOCKED", "MOTION_LOCKED is there: EQMod is not started.")
    if not mount.own_site_set():
        raise Refusal("SITE_NOT_SET", "config.toml has no site of its own: EQMod is not started.")
    held = mount.owner()
    if held:
        raise Refusal("MOUNT_IN_USE", f"{held.get('what', 'another command')} (process {held['pid']}) holds "
                      "the mount: EQMod is not started.")
    try:
        indi.Indi("127.0.0.1", port).close()
        raise Refusal("MOUNT_IN_USE", f"Something already answers on INDI's port {port}: not starting another.")
    except (OSError, indi.IndiError):
        pass
    match = config.hardware().get("mount", {}).get("serial_match", "CP2102")
    lead = host.one_serial_port(match, "EQDIR lead")
    if not lead:
        raise Refusal("MOUNT_NOT_CONNECTED", f"No serial port matches {match!r}: plug in the EQDIR lead.")
    # A saved park marked parked is written into the board's counts as EQMod
    # connects (skywatcher.cpp Init). Right only when that park is the pole
    # home (EQMod's own: RA 0x800000, Dec 0x800000 + a quarter turn) and the
    # mount was parked there: any other park is refused, unread too.
    # Unparked, or none, leaves the counts alone.
    park = REAL_HOME / ".indi" / "ParkData.xml"
    if park.exists():
        import re
        text = park.read_text(encoding="utf-8")
        found = [re.search(rf"<{tag}>\s*([\w.]+)\s*</{tag}>", text)
                 for tag in ("parkstatus", "axis1position", "axis2position")]
        if not all(found):
            raise Refusal("INVALID_REQUEST", f"EQMod's saved park ({park}) cannot be read: not started.")
        parked, axis1, axis2 = found[0].group(1).lower(), float(found[1].group(1)), float(found[2].group(1))
        if parked != "false" and (axis1, axis2) != (POWER_ON, POWER_ON + STEPS_360 / 4):
            raise Refusal("INVALID_REQUEST", f"EQMod's saved park ({park}) is parked at counts {axis1:.0f}, "
                          f"{axis2:.0f}, not the pole home: EQMod would write them into the board. Not started.")
        say(f"EQMod's park file: {'parked at the pole home' if parked != 'false' else 'unparked'}")
    else:
        say("EQMod's park file: none, so it starts unparked")
    direct.DirectHandset.forget_home("EQMod started on the board (indimount serve)")
    say("direct.py's home forgotten: native moves refused until ./ty mount sethome at home")
    (REAL_HOME / ".indi").mkdir(parents=True, exist_ok=True)
    # Its own HOME only: each driver keeps INDI's own file per device there
    # (INDICONFIG would make the mount and the camera share one).
    env = dict(os.environ, HOME=str(REAL_HOME))
    env.pop("INDICONFIG", None)
    # One INDI server for the mount and the guide camera (the legacy-library
    # shim, indi/altair-legacy/): PHD2's camera and mount read the same
    # INDIhost and INDIport.
    # `[mount] eqmod_driver`: another build of EQMod, such as ours that can set home (ekosmount.py).
    drivers = [config.hardware().get("mount", {}).get("eqmod_driver") or "indi_eqmod_telescope"]
    say(f"EQMod's driver: {build_of(drivers[0])}")
    camera = config.ROOT / "indi" / "altair-legacy" / "build" / "bin" / "indi_altair_legacy_ccd"
    if camera.exists():
        drivers.append(str(camera))
    else:
        say(f"the guide camera's driver is not built ({camera}): indi/altair-legacy/build.sh")
    # A stop (./ty jobs --stop sends SIGTERM) runs the finally below, so the
    # server goes with it (17 December 2026: it was left holding the port).
    signal.signal(signal.SIGTERM, lambda *_: (_ for _ in ()).throw(SystemExit(143)))
    while True:
        try:
            return serve_once(port, drivers, env, lead, camera, at_home, say)
        except Lost as why:
            say(f"THE MOUNT HAS GONE: {why}. Waiting for it")
            if last_place():                # not when it is packed up, parked at home
                import notify
                notify.send(f"The mount has gone ({why}). It is taken up again when it is back.")
        at_home = False
        while not (lead := host.one_serial_port(match, "EQDIR lead")):
            time.sleep(2)
        time.sleep(5)                   # the board and its adapter starting
        say("the mount's lead is there")


def serve_once(port, drivers, env, lead, camera, at_home, say):
    """EQMod from its start to its end: its exit code. Raises Lost when the mount went from under it."""
    import mount
    if not at_home:
        place_back(lead, say)
    if SET_UP.exists():
        still_the_motors(lead, say)
    server = subprocess.Popen(["indiserver", "-p", str(port), *drivers], env=env)
    # While it runs, ./ty mount stop goes through it first (EQMod holds the
    # EQDIR port): the mark names this process, so a stale one is ignored.
    SERVING.write_text(json.dumps({"pid": os.getpid(), "port": port, "driver": drivers[0], "argv": mount._command_of(os.getpid())}), encoding="utf-8")
    try:
        client = None
        for _ in range(20):
            try:
                client = indi.Indi(port=port)
                break
            except OSError:
                time.sleep(0.25)
        if client is None:
            raise Refusal("HANDSET_NOT_ANSWERING", "indiserver did not start.")
        client.wait_for(DEVICE, "SIMULATION", 10)
        if client.get(DEVICE, "DEVICE_AUTO_SEARCH") is not None:
            # A failed connection would otherwise try the serial ports in turn.
            client.set(DEVICE, "DEVICE_AUTO_SEARCH", INDI_DISABLED="On")
        client.set(DEVICE, "SIMULATION", DISABLE="On")
        client.set(DEVICE, "DEVICE_PORT", PORT=lead)
        client.connect(DEVICE)
        # Its position four times a second, not once: mount.py steers a
        # fixed-rate slew by the readout, and at 2.5 deg/s a second-old one
        # ran 1.3 deg past home (17 December 2026).
        if client.get(DEVICE, "POLLING_PERIOD") is not None:
            client.set(DEVICE, "POLLING_PERIOD", PERIOD_MS="250")
            client.pump(1.0)
            said = client.get(DEVICE, "POLLING_PERIOD", "PERIOD_MS")
            if said is None or float(said) > 250:
                say(f"EQMod kept its position report at {said} ms, not 250: slews steer on older readings")
        # EQMod must have set the board up itself at home: the counts read
        # its pole home exactly (RA 0x800000, Dec 0x800000 + a quarter turn),
        # or the park it was started parked at. Anything else (a board some
        # other program set up, EQMod's Dec then 90 degrees out) disconnects.
        client.wait_for(DEVICE, "CURRENTSTEPPERS", 10)
        client.pump(1.0)
        counts, home = counts_of(client), (POWER_ON, POWER_ON + STEPS_360 / 4)
        fresh = not any("already initialized" in words for words in client.messages)     # EQMod's own word for a board left on
        if not at_pole_home(counts) and at_home and home_set_here(client, say):
            counts, fresh = counts_of(client), True
        kept = not at_pole_home(counts) and counts_kept(client.messages, counts)
        if kept:
            client.set(DEVICE, "TELESCOPE_ABORT_MOTION", ABORT="On")     # whatever was turning it has gone
            client.pump(1.0)
            counts = counts_of(client)
            say(f"The mount was left on with EQMod's own counts: started where it stands (counts {counts[0]:.0f}, {counts[1]:.0f}), "
                "and told to stop. ./ty mount home takes it home")
        elif not at_pole_home(counts):
            client.set(DEVICE, "CONNECTION", DISCONNECT="On")
            raise Refusal("HANDSET_NOT_SET_UP", f"EQMod reads counts {counts[0]:.0f}, {counts[1]:.0f}, not its "
                          f"pole home {home[0]:.0f}, {home[1]:.0f}: it did not set the board up itself at home. Disconnected. "
                          + ("It would not take home where it stands either: with the mount at home, switch it off and on, "
                             "then start this again." if at_home else "The tube put home by hand with the mount left on: "
                             "start this again with --at-home, on the owner's word that it is at home (\"outside and "
                             "plugged in\" says so). Nothing for them to do."))
        else:
            set_up_from_home()
            say(f"EQMod on {lead}, INDI port {port}, set up from home (counts {counts[0]:.0f}, {counts[1]:.0f})")
        if fresh:
            import readiness
            readiness.disturb(["home"], "the mount was switched on or put home by hand")
        try:
            kept_floor(client, mount.MIN_ALTITUDE)
        except (Refusal, indi.IndiError):
            client.set(DEVICE, "CONNECTION", DISCONNECT="On")       # nothing may move it without
            raise
        say(f"EQMod refuses a GoTo below {mount.MIN_ALTITUDE}° itself, and stops tracking there; read back")
        try:
            far = kept_limits(client, mount.max_hour_angle(), mount.SUN_DISTANCE)
        except (Refusal, indi.IndiError):
            client.set(DEVICE, "CONNECTION", DISCONNECT="On")
            raise
        say(f"INDI holds {mount.max_hour_angle():g} h from the meridian and {mount.SUN_DISTANCE}° from the Sun itself; read back" if far else
            f"INDI has no hour angle or Sun limit: {mount.max_hour_angle():g} h and {mount.SUN_DISTANCE}° are held by mount.py alone, not for Ekos or PHD2")
        slack = float((config.hardware().get("mount") or {}).get("ra_slack") or 0)
        if slack:
            say(f"EQMod runs through RA's {slack:g}° of slack itself at each change of direction; read back" if kept_slack(client, slack) else
                "EQMod did not keep RA's slack: a GoTo that ends going back may stand still for a minute or two")
        if camera.exists():
            _warm_camera(client, say)
        place = Place(lead)
        while server.poll() is None:
            try:
                client.pump(1)
            except (OSError, indi.IndiError):
                time.sleep(1)               # the server ending: poll says so
                continue
            place.look(client)
        client.close()
        return server.returncode
    finally:
        if server.poll() is None:
            server.terminate()
            server.wait(10)
        SERVING.unlink(missing_ok=True)


GUIDE_CAMERA = "Altair GPCAMMT9M034M"
# The wrapper serve starts, and INDI's own driver, whose name the process has once the wrapper hands over to it.
GUIDE_DRIVERS = ("indi_altair_legacy_ccd", "indi_altair_ccd")


def _guide_drivers(serving, proc=Path("/proc")):
    """The guide camera's driver under the INDI server `serving` (serve's own process) started: its process ids."""
    found, parent, name = [], {}, {}
    for d in proc.iterdir():
        if d.name.isdigit():
            try:
                fields = (d / "stat").read_text(encoding="utf-8", errors="replace").rsplit(")", 1)[1].split()
                words = (d / "cmdline").read_bytes().split(b"\0")
                parent[int(d.name)], name[int(d.name)] = int(fields[1]), Path(words[0].decode(errors="replace")).name
            except (OSError, ValueError, IndexError):
                continue
    for pid, called in name.items():
        if called in GUIDE_DRIVERS and parent.get(parent[pid]) == int(serving):
            found.append(pid)
    return found


def restart_guide_camera(say=print, wait=time.sleep):
    """The guide camera's driver alone ended, for indiserver to start afresh, and the camera warmed: what brought it
    back on 26 December 2026, when a stalled camera outlived PHD2's own reconnections and a disconnect through the
    driver hung it. EQMod, in a process of its own under the same server, keeps the mount and its home. False when
    there is no such driver here to restart, or it did not come back."""
    import config
    import host
    if config.DEMO or host.WINDOWS:
        return False
    try:
        serving = json.loads(SERVING.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    old = _guide_drivers(serving["pid"]) if host.alive(serving["pid"]) else []
    if not old:
        return False
    say(f"guide camera: restarting its driver alone (process {old[0]}); the mount's is left as it is")
    for number, seconds in ((signal.SIGTERM, 3), (signal.SIGKILL, 3)):      # a hung driver ignores the first
        for pid in old:
            if host.alive(pid):
                try:
                    os.kill(pid, number)
                except OSError:
                    pass
        for _ in range(int(seconds / 0.25)):
            if not any(host.alive(pid) for pid in old):
                break
            wait(0.25)
    for _ in range(40):
        if set(_guide_drivers(serving["pid"])) - set(old):
            break
        wait(0.25)
    else:
        say("guide camera: its driver did NOT start again")
        return False
    wait(1.0)
    try:
        client = indi.Indi(port=serving["port"])
    except (OSError, indi.IndiError) as problem:
        say(f"guide camera: its driver is back but could not be asked ({problem})")
        return False
    try:
        _warm_camera(client, say)
    finally:
        client.close()
    return True


def _warm_camera(client, say, frames=6):
    """The guide camera connected, its frames sent to clients (PHD2), never
    saved here, and a few 1 s frames taken: its first frames after connecting
    are slow (2 to 19 s, 17 December 2026), steady after (one every 2 s).
    Says how long each took; PHD2 then connects to a camera already steady."""
    try:
        client.wait_for(GUIDE_CAMERA, "CONNECTION", 10)
        client.connect(GUIDE_CAMERA)
        client.set(GUIDE_CAMERA, "UPLOAD_MODE", UPLOAD_CLIENT="On")
        client.wait_for(GUIDE_CAMERA, "CCD_EXPOSURE", 10)
        took = []
        for _ in range(frames):
            start = time.monotonic()
            client.props[(GUIDE_CAMERA, "CCD_EXPOSURE")]["state"] = "Sent"   # its next answer, not the last
            client.set(GUIDE_CAMERA, "CCD_EXPOSURE", CCD_EXPOSURE_VALUE="1")
            state = client.wait(lambda: (client.props.get((GUIDE_CAMERA, "CCD_EXPOSURE")) or {}).get("state")
                                in ("Ok", "Alert") and client.props[(GUIDE_CAMERA, "CCD_EXPOSURE")]["state"], 30,
                                "a guide frame")
            took.append(f"{time.monotonic() - start:.1f}" if state == "Ok" else "failed")
        good = sum(1 for t in took if t != "failed")
        say(f"guide camera: {good} of {frames} frames came ({', '.join(took)} s)"
            + ("" if good >= frames - 1 else ": not warmed; PHD2 may lose frames"))
    except (indi.IndiError, OSError) as problem:
        say(f"guide camera not warmed ({problem}): PHD2 will meet its slow first frames")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["sim", "serve", "limits", "inbuilt"])
    ap.add_argument("--dry-run", action="store_true", help="limits, inbuilt: say what it would do and send nothing")
    ap.add_argument("--driver", default="indi_eqmod_telescope", help="sim: another build of EQMod to try")
    ap.add_argument("--power", action="store_true", help="sim: the power cut away from home alone")
    ap.add_argument("--at-home", action="store_true", help="serve: the owner has said the tube is at home, so the mount "
                    "counts from there whatever it reads (put home by hand, left switched on)")
    ap.add_argument("--stay", action="store_true", help="serve: for a test with the kit indoors, so the night's end (looked at "
                    "every ten minutes) leaves it running; stop it yourself")
    args = ap.parse_args(argv)
    if args.command == "serve":
        import config
        if config.DEMO:         # never the real mount's port from a pretend run
            import pretendkit
            pretendkit.driver()
        sys.exit(serve(at_home=args.at_home))
    if args.command == "inbuilt":
        sys.exit(0 if inbuilt(args.dry_run) else 1)
    if args.command == "limits":
        sys.exit(0 if limits(args.dry_run) else 1)
    if args.command == "sim":
        os.environ.setdefault("TY_NO_WATCH", "1")
        if args.power:
            passed = []
            sim_power(lambda what, ok, detail="": (passed.append(ok), print(f"  {'ok  ' if ok else 'FAIL'} {what}: {detail}")), args.driver)
            sys.exit(0 if all(passed) else 1)
        sys.exit(0 if sim(driver=args.driver) else 1)


if __name__ == "__main__":
    try:
        main()
    except Refusal as refusal:
        sys.exit(refusal.message)
