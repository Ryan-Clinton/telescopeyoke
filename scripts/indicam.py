#!/usr/bin/env python3
"""Can INDI's own driver keep the cooled camera all evening, in place of
keeper.py (docs/roadmap.md, "Handing work to established software")?

    ./ty indicam look             what the driver offers and says now; sets nothing, connects nothing
    ./ty indicam bench --dry-run  what the bench check would do, and how long
    ./ty indicam bench            cap on: cool by the driver's own ramp, hold it cold for hours of
                                  frames, open and close Ekos part way, warm up slowly
    ./ty indicam bench --ekos     the same, every frame of the hold taken by Ekos Capture
    ./ty indicam handover         the keeper cold: the camera given to INDI and Ekos at the same
                                  temperature and taken back, no focus run (docs/camera-session.md)
    ./ty indicam memory           does the cooler start again with the power it had when switched off?
                                  about 35 min, never far below the room, nobody needed (docs/development/cooler-plunge.md)
    ./ty indicam replug           afterwards, warm: the USB lead out and in, and what comes back

    ./ty indicam night            the camera for a night on Ekos's frames, in place of the keeper: cooled, Ekos
                                  opened on it, both held until night-end or the night's end, then warmed slowly
    ./ty indicam night-end        that ended: Ekos closed and the camera warmed; returns once it is

Needs the camera on INDI first, and no keeper:
    ./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera

Every frame's figures go in cache/indicam/ as they are taken, with the first,
middle and last frames themselves. The focuser and the mount are never moved. The
sensor is never sent below altair.py's TEC_LOWEST, and is warmed slowly however
the check ends. A sensor colder than it was ever told to be (the runaways of
November 2026) has the cooler switched off, the camera disconnected and the
fault kept, as altair.py does; with such a fault kept, nothing here connects.
"""
import argparse
import io
import os
import signal
import sys
import threading
import time
from datetime import datetime, timezone

import numpy as np

import activity
import config
import indi
import interface
import jobs
import records
import voice
from altair import stands_still, COOL_POLL_S, OTHER, RAMP_LEAD_C, RUNAWAY, RUNAWAY_BELOW_C, TEC_LOWEST, UNBIDDEN, UNREAD, fault_latched, latch_fault, not_a_fault
from camera import WHITE

PORT = 7625             # myfp2.py's server
SLOPE = 1.0             # °C a minute, altair.py's own pace
FASTEST = 2.5           # °C lost in a minute: the driver's ramp is not working
FASTEST_AT_START, START_C = 4.0, 8.0     # that, until the sensor is START_C below where it started: letting the kept power go is spells of
                        # 1.5 °C, and the reading wanders by a degree (2.8 and 3.4 °C in good starts of 30 December 2026; a plunge is 5 in 15 s)
ON_TARGET = 0.5
STEADY_S, STEADY_LIMIT_S = 120.0, 900.0      # steady(): that long within ON_TARGET before the first frame, and the longest wait for it
STEP_C, STEP_S = 0.5, 30.0      # the warm-up's own steps, where the driver's ramp did not hold
FIRST_STEP_C = 0.5      # settle(): altair.py's own first step
LET_GO_S = 660.0        # the driver may be letting the power kept from the last cooling go this long, the sensor warming meanwhile
STALL_S, STALL_C = 300.0, 0.3   # no colder than this in this long, well short of the target: it will not get there
CLOCK_S = 5.0           # a frame's DATE-OBS this far from when it was asked for is wrong
LATE_S = 15.0           # a frame this much over its exposure is late


def find(client):
    """The one cooled camera on the server."""
    found = [d for d in client.devices() if client.get(d, "CCD_TEMPERATURE")]
    if len(found) != 1:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"{len(found)} cooled cameras on INDI port {PORT}: "
                                "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera, with no keeper running")
    return found[0]


def faulted():
    """The cooler fault kept and not cleared, or None."""
    fault = fault_latched()
    return fault if fault and not fault.get("cleared_at") else None


def no_fault(what):
    """Refuses `what` (connecting, a temperature) while a cooler fault is
    kept: then the camera is only ever turned off and let go."""
    if fault := faulted():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the cooler failed safe ({fault.get('reason')}): {what} "
                                "until ./ty keeper clear, which looks that its cooler is off first")


def join(client, name):
    """Connect `name`, and its cooler off the moment it is offered: this
    driver turns it on as it connects (19 December 2026). What it said then."""
    if client.get(name, "CONNECTION", "CONNECT") == "On":
        return None
    client.set(name, "CONNECTION", CONNECT="On")
    began = time.monotonic()
    while not client.get(name, "CCD_COOLER") and time.monotonic() - began < 20:
        if client.get(name, "CONNECTION", "CONNECT") == "On" and time.monotonic() - began > 3:
            break               # connected, and it has no cooler
        client.pump(0.1)
    said = client.get(name, "CCD_COOLER")
    if said:
        client.set(name, "CCD_COOLER", COOLER_OFF="On")
    client.connect(name)
    return dict(said) if said else None


def open_camera(connect=True):
    """(client, camera), its cooler off if it was connected here; never
    connected with a cooler fault kept."""
    if connect:
        no_fault("not connected")
    try:
        client = indi.Indi("127.0.0.1", PORT)
    except OSError:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"Nothing answers on INDI port {PORT}: "
                                "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera") from None
    for name in client.devices():
        if connect and name != "MyFocuserPro2":
            # Its cooler and controls appear only once connected.
            client.cooler_at_connect = join(client, name) or getattr(client, "cooler_at_connect", None)
    client.pump(2)
    cam = find(client)
    if connect:
        first_reading(client, cam)
    return client, cam


FIRST_READING_S = 40.0      # INDI's driver as mended waits 30


def first_reading(client, cam, clock=time.monotonic):
    """The sensor's first real reading waited for. The camera says exactly 0 until it has one, over 5 s on 31 December 2026, and that
    taken for where the sensor began would leave out the slow warm-up at the end. A sensor really at 0.0 costs the wait, no more."""
    ends = clock() + FIRST_READING_S
    while clock() < ends:
        said = client.get(cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE")
        if said is None or float(said) != 0:
            return
        client.pump(0.5)


def open_at_once(name):
    """(client, name) the moment its temperature can be asked for, as Ekos may do: before the first reading, so none is waited for."""
    no_fault("not connected")
    client = indi.Indi("127.0.0.1", PORT)
    # By its maker ("Altair"), as its driver names it with its model; a whole name stands.
    found = [d for d in client.devices() if d == name or d.startswith(name + " ")]
    if len(found) != 1:
        client.close()
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"{len(found)} cameras called {name} on INDI port {PORT}")
    name = found[0]
    if client.get(name, "CONNECTION", "CONNECT") == "On":
        client.close()
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"{name} is connected already: this start begins with its connection")
    client.set(name, "CONNECTION", CONNECT="On")
    ends = time.monotonic() + 30
    while not (client.get(name, "CCD_TEMPERATURE") and client.get(name, "CCD_TEMP_RAMP")):
        if time.monotonic() > ends:
            client.close()
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"{name} did not connect within 30 s")
        client.pump(0.02)
    return client, name


def temperature(client, cam):
    client.pump(0.2)
    return float(client.get(cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE"))


AIM_FILE = config.DATA / "cache" / "indi-aim.json"      # what we last told INDI's cooler to reach


def kept_aim(cam):
    """The target a command of ours has INDI's cooler at now, for the service's
    own watch, which is another client; None when none of ours is cooling."""
    kept = records.read(AIM_FILE, empty=None) or {}
    # Good only while the command that set it runs: one that died has no say.
    ours = kept.get("camera") == cam and jobs.running(kept.get("pid"), kept.get("pid_start"), kept.get("boot"))
    return kept.get("target_c") if ours else None


def coldest_due(cam):
    """The coldest the sensor should be with that target: the target, or in a
    warm-up where it began."""
    kept = records.read(AIM_FILE, empty=None) or {}
    return kept.get("coldest_due_c", kept.get("target_c"))


CONNECT_FILE = config.DATA / "cache" / "indi-connect.json"      # the first seconds of the last connection
CONNECT_WATCH_S = 20.0


def uncooled(clock=time.monotonic):
    """The camera connected through INDI with its cooler off, for Ekos, and
    watched for its first CONNECT_WATCH_S: the driver can turn it on by
    itself. What was seen is kept; a cooler on, or a sensor falling, and it is
    let go."""
    client, cam = open_camera()
    began, seen = clock(), []
    try:
        client.set(cam, "CCD_COOLER", COOLER_OFF="On")
        client.wait(lambda: client.get(cam, "CCD_COOLER", "COOLER_ON") == "Off", 10, "the cooler to be off")
        while not seen or clock() - began < CONNECT_WATCH_S:
            client.pump(1)
            seen.append((round(clock() - began, 1), client.get(cam, "CCD_COOLER", "COOLER_ON"), temperature(client, cam)))
            if seen[-1][1] != "Off" or seen[0][2] - seen[-1][2] > FASTEST:
                raise indi.IndiError(f"cooler {seen[-1][1]}, sensor {seen[0][2]:.1f} to {seen[-1][2]:.1f} °C")
    except (OSError, indi.IndiError) as problem:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", shut(client, cam, f"the cooler did not stay off ({problem})",
                                                             UNBIDDEN)) from None
    finally:
        records.write(CONNECT_FILE, {"at": time.time(), "camera": cam, "seen": seen,
                                     "cooler_at_connect": getattr(client, "cooler_at_connect", None)})
        client.close()
    return cam


def serving():
    """Whether our INDI server answers."""
    try:
        indi.Indi("127.0.0.1", PORT).close()
        return True
    except (OSError, indi.IndiError):
        return False


def listed(wait=30.0):
    """The camera's driver on the server, connected to nothing; its device name."""
    client = None
    try:
        client = indi.Indi("127.0.0.1", PORT)
        return client.wait(lambda: next((d for d in client.devices()
                                         if d != "MyFocuserPro2" and client.get(d, "CONNECTION")), None),
                           wait, "the camera's driver")
    except (OSError, indi.IndiError) as problem:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"INDI's camera driver did not come up ({problem}): the keeper "
                                "keeps the camera") from None
    finally:
        if client:
            client.close()


COLD_FILE = config.DATA / "cache" / "indi-cold.json"    # the last camera taken over cold: what its sensor did
COLD_WATCH_S = 45.0
COLD_OFF_C = 6.0        # further than this from its target in that time: not a camera handed over cold


def power(client, cam):
    """The cooler's power in per cent (the newer driver says it), or None."""
    said = client.get(cam, "CCD_COOLER_POWER", "COOLER_POWER")
    return None if said is None else float(said)


def take_cold(target, clock=time.monotonic, held=lambda: None):
    """A camera the keeper has just let go at `target`, connected through INDI
    and held there. The camera keeps the target the keeper gave it, so the
    cooler never has another to go for; the same one is asked of INDI before
    its cooler goes on; `held` is called then. Watched for COLD_WATCH_S and kept in COLD_FILE; a
    sensor that leaves its target lets the camera go, the fault kept."""
    no_fault("not connected")
    if target < TEC_LOWEST:
        raise interface.Refusal("INVALID_REQUEST", f"{target:g} °C is below {TEC_LOWEST:g} °C")
    client = indi.Indi("127.0.0.1", PORT)
    cam = next(d for d in client.devices() if d != "MyFocuserPro2" and client.get(d, "CONNECTION"))
    began, seen = clock(), []

    def look(words=None):
        client.ask_again(cam)
        client.pump(1)
        seen.append((round(clock() - began, 1), temperature(client, cam), power(client, cam), words))
        return seen[-1]
    try:
        aimed(client, cam, target)      # the service's watch knows it before there is a cooler to see
        client.set(cam, "CONNECTION", CONNECT="On")
        client.wait(lambda: client.get(cam, "CONNECTION", "CONNECT") == "On" and client.get(cam, "CCD_COOLER"),
                    15, "the camera to connect")
        look("connected")
        client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
        if not power(client, cam):
            # Its switch says ON as it connects, whatever the cooler does, and an ON asked of one
            # already ON does nothing (its source): off first, the target, then on.
            client.set(cam, "CCD_COOLER", COOLER_OFF="On")
            aim(client, cam, target)
            if client.get(cam, "CCD_COOLER", "COOLER_ON") != "On":
                client.set(cam, "CCD_COOLER", COOLER_ON="On")
        else:
            aim(client, cam, target)
        look("target given")
        held()
        guard = Guard(client, cam)
        while clock() - began < COLD_WATCH_S:
            _, now, _, _ = look()
            guard()
            if abs(now - target) > COLD_OFF_C:
                raise indi.IndiError(f"the sensor is at {now:.1f} °C, handed over at {target:g}")
        if not power(client, cam):
            raise indi.IndiError("the cooler draws nothing")
    except (OSError, indi.IndiError) as problem:
        raise interface.Refusal("CAMERA_NOT_CONNECTED",
                                shut(client, cam, f"the camera was not taken over cold ({problem})", OTHER)) from None
    finally:
        records.write(COLD_FILE, {"at": time.time(), "camera": cam, "target_c": target, "seen": seen,
                                  "driver_said": client.messages[-20:]})
        client.close()
    return cam


def aimed(client, cam, degrees):
    """Kept for the service's watch: what this process has the cooler at, and
    where the sensor was then. In a warm-up the sensor is far below its target
    from the start, so a runaway is judged from the colder of the two (29
    December 2026: a good warm-up from -4.8 °C, set to 24.2, was shut off)."""
    pid = os.getpid()
    now = client.get(cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE")
    began = degrees if now is None else min(degrees, float(now))
    records.write(AIM_FILE, {"camera": cam, "target_c": degrees, "coldest_due_c": began, "at": time.time(), "pid": pid,
                             "pid_start": jobs.started_at(pid), "boot": jobs.boot_id()})
    client.aimed, client.coldest_due = degrees, began


def aim(client, cam, degrees):
    if degrees < TEC_LOWEST:
        raise interface.Refusal("INVALID_REQUEST", f"{degrees:g} °C is below {TEC_LOWEST:g} °C, the coldest this "
                                "sensor is set to")
    no_fault("no temperature is set")
    aimed(client, cam, degrees)         # before it is asked for, so the service's watch knows it
    client.set(cam, "CCD_TEMPERATURE", CCD_TEMPERATURE_VALUE=degrees)


STALE_S = 60.0          # the cooler on, no exposure under way, and no fresh reading for this long: unknown
ASK_AGAIN_S = 20.0      # no reading for this long: asked for
LONGEST_BLIND_S = 900.0 # and never longer than this, exposure or not


def pull_lead(why, times=3):
    """The room's lights red and the phone told: only a hand on the camera's 12 V lead can be sure to stop the cooler now
    (the owner, 30 December 2026: "flash the lights if you need me to pull a lead in an emergency"). Never raises."""
    try:
        import notify
        notify.send(f"PULL THE CAMERA'S 12 V LEAD NOW. Its cooler could not be confirmed off: {why}")
    except Exception as failed:
        print(f"the phone was not told ({failed})", flush=True)
    for _ in range(times):
        for room in ("Living room", None):      # by day and by night
            try:
                import alert
                alert.flash(room or alert.settings().get("call_room", "Living room"), "Red")
            except Exception as failed:
                print(f"the lights did not flash ({failed})", flush=True)


def shut(client, cam, why, kind=RUNAWAY, stop_driver=None, wait=10.0):
    """The cooler off, the camera disconnected, the fault kept; then whether
    the driver says it let go; failing that its process is stopped; failing
    that the person is called to the 12 V lead (cutting the USB power leaves the cooler running, 30 December 2026). The sentence to say. Asking is not doing: what is confirmed is said apart."""
    kept = fault_latched()
    if not kept or kept.get("cleared_at"):      # one already kept stays as it is, its rest not begun again
        latch_fault(why, kind=kind)
    AIM_FILE.unlink(missing_ok=True)
    for name, item in (("CCD_COOLER", {"COOLER_OFF": "On"}), ("CONNECTION", {"DISCONNECT": "On"})):
        try:
            client.set(cam, name, **item)
        except (OSError, indi.IndiError):
            pass                # the next one, and the check below, still go on

    # Heard from the server now, never from what was last kept: with the link
    # lost, a camera we know nothing of is not a camera that let go.
    try:
        client.pump(0.5)
        client.wait(lambda: client.get(cam, "CONNECTION", "CONNECT") == "Off", wait, "the camera to be disconnected")
        return f"{why}: cooler off and camera disconnected, the driver confirms it"
    except (OSError, indi.IndiError):
        pass
    try:
        if stop_driver is None:
            from ekos import camera_driver
            camera_driver("stop")
        else:
            stop_driver()
        client.pump(0.5)
        # A driver that has been stopped takes its properties with it.
        client.wait(lambda: cam not in client.devices() or client.get(cam, "CONNECTION", "CONNECT") == "Off",
                    wait, "the camera's driver to end")
        return f"{why}: the driver did not confirm the disconnection, so it was stopped, which closed the camera"
    except (OSError, RuntimeError, indi.IndiError) as problem:
        pull_lead(why)
        return f"{why}: NOT CONFIRMED OFF ({problem}). Take the 12 V lead out of the camera's cooler"


class Guard:
    """The sensor watched all the while a camera is connected through INDI,
    whoever is using it: myfp2.py serve runs one for as long as it runs (Ekos,
    a hand-over, a bench check), and each command here runs its own too.
    Colder than it was ever told to be, twice running, or no fresh reading
    with the cooler on, and the cooler goes off, the camera is disconnected
    (the one thing shown to stop a runaway) and the fault is kept. A camera
    connected while a fault is kept is disconnected again.

    The 1.9.9 driver does not read the sensor during an exposure, and after a
    failed reading sends nothing more: the age of a reading counts, not only
    its figure. So a long exposure is unwatched until it ends (`blind`).

    `service`: the service's own, which knows the target only from what our
    commands keep (kept_aim). A cooler on with none kept was started by the
    driver itself or another program: it is turned off."""

    def __init__(self, client, cam, clock=time.monotonic, stop_driver=None, service=False):
        self.service, self.unasked = service, 0
        self.client, self.cam, self.clock, self.stop_driver = client, cam, clock, stop_driver
        self.looked, self.below, self.seen, self.fastest = None, 0, [], 0.0
        self.sends, self.read_at, self.blind, self.coldest = None, None, 0.0, None
        self.exposed_at = 0.0

    def __call__(self):
        at = self.clock()
        if self.looked is not None and at - self.looked < COOL_POLL_S:
            return
        self.looked = at
        if self.client.get(self.cam, "CONNECTION", "CONNECT") != "On":
            self.read_at = self.sends = None
            self.seen, self.below = [], 0
            return
        fault = fault_latched()
        if fault and not fault.get("cleared_at"):
            self.refuse(f"the cooler failed safe before ({fault.get('reason')})", fault.get("kind") or RUNAWAY)
        aimed = getattr(self.client, "aimed", None)
        if self.service:
            aimed = kept_aim(self.cam)
            if aimed is None and self.client.get(self.cam, "CCD_COOLER", "COOLER_ON") == "On":
                self.unasked += 1
                if self.unasked >= 3:
                    self.refuse("the cooler is on with no target of ours, and does not go off when told", UNBIDDEN)
                self.client.set(self.cam, "CCD_COOLER", COOLER_OFF="On")
            else:
                self.unasked = 0
        prop = self.client.props.get((self.cam, "CCD_TEMPERATURE")) or {}
        if self.read_at is None:
            self.read_at = at
        if (self.client.props.get((self.cam, "CCD_EXPOSURE")) or {}).get("state") == "Busy":
            self.exposed_at = at
        silent = at - self.read_at
        self.blind = max(self.blind, silent)
        if not prop or prop.get("updates") == self.sends or prop.get("state") == "Alert":
            if silent >= ASK_AGAIN_S and hasattr(self.client, "ask_again"):
                self.client.ask_again(self.cam)         # a steady sensor is not news: heard at the next look
            quiet = at - max(self.read_at, self.exposed_at)
            if (self.client.get(self.cam, "CCD_COOLER", "COOLER_ON") != "Off"       # not said is not off
                    and (quiet > STALE_S or silent > LONGEST_BLIND_S)):
                self.refuse(f"no reading of the sensor for {silent:.0f} s with the cooler on", UNREAD)
            return
        self.sends, self.read_at = prop.get("updates"), at
        now = float(self.client.get(self.cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE"))
        self.seen = [(t, c) for t, c in self.seen if at - t <= 60] + [(at, now)]
        self.fastest = max(self.fastest, max(c for _, c in self.seen) - now)
        self.coldest = now if self.coldest is None else min(self.coldest, now)
        low = TEC_LOWEST - RAMP_LEAD_C
        if aimed is not None:
            due = coldest_due(self.cam) if self.service else getattr(self.client, "coldest_due", None)
            low = max(low, (aimed if due is None else due) - RUNAWAY_BELOW_C)
        self.below = self.below + 1 if now < low else 0
        if self.below >= 2:
            self.refuse(f"the sensor is at {now:.1f} °C through INDI, set to "
                        f"{'nothing we set' if aimed is None else f'{aimed:g} °C'}: the cooler is not obeying "
                        "its set point", RUNAWAY)

    def refuse(self, why, kind):
        said = shut(self.client, self.cam, why, kind, self.stop_driver)
        raise interface.Refusal("CAMERA_NOT_CONNECTED", said + ". Leave it closed 10 minutes, then "
                                "./ty keeper clear")


WATCH_FILE = config.DATA / "cache" / "indi-cooler.json"     # what the service's own watch last saw


def service_watch(client, guards, say=print, send=None):
    """One look by myfp2.py serve: a Guard for each cooled camera on its
    server, its figures kept for a check to read. A fault is said, sent to the
    phone and leaves the focuser's server running."""
    # One already watched stays watched if its temperature stops being offered.
    for cam in [d for d in client.devices() if d in guards or client.get(d, "CCD_TEMPERATURE")]:
        guard = guards.get(cam) or guards.setdefault(cam, Guard(client, cam, service=True))
        try:
            guard()
        except interface.Refusal as refused:
            say(f"COOLER: {refused}")
            if send is None:
                import notify
                send = notify.send
            send(f"The camera's cooler was shut off: {refused}", say=say)
            guards.pop(cam)
        records.write(WATCH_FILE, {"at": time.time(), "camera": cam, "coldest_c": guard.coldest,
                                   "fastest_fall_c_min": round(guard.fastest, 1),
                                   "longest_unread_s": round(guard.blind)})


def watched(within=30.0):
    """The service's watch, if it is looking now; None when nothing guards the cooler but ourselves."""
    kept = records.read(WATCH_FILE, empty=None)
    return kept if kept and time.time() - kept.get("at", 0) <= within else None


def too_fast(began_at, now):
    """The most the sensor may fall in a minute, by how far it has come since the cooler started."""
    return FASTEST_AT_START if now > began_at - START_C else FASTEST


def told(client, since=0):
    """The drivers' messages from the `since`th on, without the focuser's when its controller is off (every second or so, they
    crowded out the camera's own reason on 30 December 2026)."""
    return [line for line in getattr(client, "messages", [])[since:] if "Connection write error" not in line]


def go(client, cam, target, say, note, limit_s=3600, clock=time.monotonic, wait=5.0, guard=None):
    """The sensor to `target` by the driver's own ramp. One that falls
    faster than too_fast() allows is refused, and the check ends there: no steps
    of ours in its place (20 December 2026)."""
    began = clock()
    seen = [(began, temperature(client, cam))]
    heard = len(getattr(client, "messages", []))
    aim(client, cam, target)
    said, falling, refused, dropped = began, (began, seen[0][1]), 0, 0
    while clock() - began < limit_s:
        client.pump(wait)
        for line in told(client, heard):
            say(f"  driver: {line}")
        heard = len(getattr(client, "messages", []))
        # Not under way and the cooler off: the driver has given it up, and says why once (30 December 2026: 12 min at 24 °C).
        given_up = ((client.props.get((cam, "CCD_TEMPERATURE")) or {}).get("state") in ("Idle", "Ok")
                    and client.get(cam, "CCD_COOLER", "COOLER_ON") == "Off")
        dropped = dropped + 1 if given_up else 0
        if dropped >= 3 and abs(temperature(client, cam) - target) > ON_TARGET:
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the driver has let go of {target:g} °C and has the cooler off")
        # Just connected, the driver has no reading yet: it refuses a target and does not come back to it (30 December 2026: the
        # camera stayed warm for want of a second asking). Only a refused one: two targets close together came before a plunge that night.
        if (client.props.get((cam, "CCD_TEMPERATURE")) or {}).get("state") == "Alert" and refused < 6:
            refused += 1
            say("the driver did not take the temperature asked for: asked again")
            aim(client, cam, target)
        now = temperature(client, cam)
        seen.append((clock(), now))
        note(now)
        if guard:
            guard()
        if clock() - said >= 60:
            said = clock()
            say(f"  {now:.1f} °C, going to {target:g}")
        minute = [t for at, t in seen if at >= seen[-1][0] - 60]
        # The first reading may be the last one before a loss (30 December 2026: -5.4 °C with the camera back at 18).
        if max(minute) - now > too_fast(max(t for _, t in seen), now):
            # Off, or it fights the warm-up's steps (19 December 2026).
            client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the driver's ramp did not hold: {max(minute) - now:.1f} °C "
                                    f"in a minute, at {now:.1f} °C")
        # Judged after the rate: a sensor that fell straight there did not ramp.
        if abs(now - target) <= ON_TARGET:
            return True
        if now <= falling[1] - STALL_C or now > falling[1] and clock() - began < LET_GO_S:
            falling = (clock(), now)
        elif clock() - falling[0] >= STALL_S:
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the sensor has stayed at {now:.1f} °C for "
                                    f"{STALL_S / 60:.0f} min on its way to {target:g}: the cooler is at its limit, or "
                                    "the reading has stopped")
    raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the sensor was at {seen[-1][1]:.1f} °C, not {target:g}, "
                            f"after {limit_s / 60:.0f} min")


def steady(client, cam, target, note, clock=time.monotonic, guard=None):
    """Waits until the sensor has stayed within ON_TARGET of `target` for STEADY_S: go() ends as it comes into that band, still
    falling, and it goes a little past (29 December 2026: the first of 120 frames at -5.6, the rest -5.3 to -4.9). The seconds it
    took and how far the sensor went, for the record; refused when it has not steadied in STEADY_LIMIT_S."""
    began = inside = clock()
    seen = []
    while clock() - began < STEADY_LIMIT_S:
        client.pump(5)
        now = temperature(client, cam)
        seen.append(now)
        note(now)
        if guard:
            guard()
        if abs(now - target) > ON_TARGET:
            inside = clock()
        elif clock() - inside >= STEADY_S:
            return {"after_s": round(clock() - began), "sensor_c": [min(seen), max(seen)]}
    raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the sensor did not steady within {ON_TARGET:g} °C of {target:g} in "
                            f"{STEADY_LIMIT_S / 60:.0f} min: {min(seen):.1f} to {max(seen):.1f} °C")


def settle(client, cam, seconds, note, clock=time.monotonic, guard=None):
    """The cooler started FIRST_STEP_C below the sensor and left there for `seconds`,
    as altair.cool begins, before any ramp: INDI's own first step is a whole degree
    (29 December 2026: 2.4 °C below its set point 16 s after one such start).
    Ends at FASTEST as go() does."""
    began, seen = clock(), [(clock(), temperature(client, cam))]
    aim(client, cam, round(seen[0][1] - FIRST_STEP_C, 1))
    while clock() - began < seconds:
        client.pump(2)
        now = temperature(client, cam)
        seen.append((clock(), now))
        note(now)
        if guard:
            guard()
        fell = max(t for at, t in seen if at >= seen[-1][0] - 60) - now
        if fell > FASTEST:
            client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the start was not gentle: {fell:.1f} °C in a minute, at {now:.1f} °C")
    if client.get(cam, "CCD_COOLER", "COOLER_ON") != "On":
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the cooler did not go on for the first small step")


def gaps(header, seconds, gain, offset, sensor=None, asked=None, speed=None, target=None):
    """What a frame's header lacks, or has wrong, of what altair.py writes and
    the darks and the timing rest on: against the sensor's own reading and the
    time it was asked for, where those are given."""
    out = []
    for name, value in (("EXPTIME", seconds), ("GAIN", gain), ("OFFSET", offset), ("CCD-TEMP", None),
                        ("DATE-OBS", None), ("XBINNING", 1), ("READSPD", speed), ("SET-TEMP", target)):
        if header.get(name) is None:
            out.append(f"no {name}")
        elif value is not None and abs(float(header[name]) - value) > 0.01 * max(value, 1):
            out.append(f"{name} says {header[name]}, not {value:g}")
    if sensor is not None and header.get("CCD-TEMP") is not None and abs(float(header["CCD-TEMP"]) - sensor) > 1:
        out.append("CCD-TEMP is not the sensor's temperature")
    if asked is not None and header.get("DATE-OBS") is not None:
        try:
            when = datetime.fromisoformat(str(header["DATE-OBS"])).replace(tzinfo=timezone.utc).timestamp()
            if abs(when - asked) > CLOCK_S:
                out.append("DATE-OBS is not when the exposure began")
        except ValueError:
            out.append("DATE-OBS cannot be read")
    return out


def verdict(kept):
    """What stops INDI taking over the cooled camera, from a bench check's
    record: [] only when every part of it held."""
    out, said = [], kept.get("summary")
    if not kept.get("ramp_held"):
        out.append("the driver's own ramp did not hold")
    if kept.get("fastest_fall_c_min", 0) > FASTEST:
        out.append(f"the sensor fell {kept['fastest_fall_c_min']:.1f} °C in a minute")
    if not said:
        return out + ["no frames were judged"]
    if said["arrived"] < said["asked"] or said["late"]:
        out.append(f"{said['arrived']} of {said['asked']} frames arrived, {said['late']} late")
    if said["sensor_c"] and max(abs(c - kept["target_c"]) for c in said["sensor_c"]) > ON_TARGET:
        out.append(f"the sensor wandered {said['sensor_c'][0]:g} to {said['sensor_c'][1]:g} °C")
    if said.get("level_adu") and said["level_adu"][1] > 0.2 * WHITE:       # by day it gets past the cap (29 December 2026)
        out.append(f"light on the sensor: the frames' level went up to {said['level_adu'][1]:g}")
    out += [f"headers: {gap}" for gap in said["header_gaps"]]
    ekos = kept.get("ekos") or {}
    if not ekos.get("connected_after") or ekos.get("problem"):
        out.append(f"Ekos did not open and close cleanly on the camera ({ekos.get('problem') or 'it was disconnected'})")
    if not (kept.get("warming") or {}).get("reached"):
        out.append("the warm-up did not get there")
    elif not kept["warming"].get("cooler_off", True):
        out.append("the driver did not confirm the cooler off")
    if kept.get("longest_unread_s", 0) > kept.get("exposure_s", 0) + STALE_S:
        out.append(f"the sensor went unread for {kept['longest_unread_s']} s")
    return out


def judge(rows, seconds, gain, offset, speed=None, target=None):
    """What the frames show: counts and the widest figures."""
    got = [r for r in rows if "error" not in r]
    late = [r["took_s"] - seconds for r in got]
    return {"asked": len(rows), "arrived": len(got), "late": sum(1 for x in late if x > LATE_S),
            "overhead_s": [round(min(late), 2), round(float(np.median(late)), 2), round(max(late), 2)] if got else None,
            "sensor_c": [min(r["sensor_c"] for r in got), max(r["sensor_c"] for r in got)] if got else None,
            "level_adu": [min(r["level"] for r in got), max(r["level"] for r in got)] if got else None,
            "header_gaps": sorted({g for r in got for g in gaps(r["header"], seconds, gain, offset, r["sensor_c"],
                                                                r.get("asked"), speed, target)}
                                  | {f"the driver says readout speed {r.get('speed')}, not {speed}" for r in got
                                     if speed is not None and r.get("speed") != speed})}


def frame(client, cam, seconds, guard=None, keep=None):
    """One exposure's figures; the file itself to `keep`, as the driver sent it."""
    from astropy.io import fits
    began, asked = time.monotonic(), time.time()
    try:
        _, raw = client.expose(cam, seconds, timeout=seconds + 60, attempts=1, watch=guard)
    except indi.IndiError as problem:
        return {"at": time.time(), "error": str(problem)}
    took = time.monotonic() - began
    if keep:
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(raw)
    with fits.open(io.BytesIO(raw)) as hdul:
        data, header = hdul[0].data, dict(hdul[0].header)
    header = {k: v for k, v in header.items() if isinstance(v, (str, int, float, bool))}
    return {"at": time.time(), "asked": asked, "took_s": round(took, 2), "sensor_c": temperature(client, cam),
            "speed": readout_speed(client, cam),
            "shape": list(data.shape), "level": round(float(np.median(data[::8, ::8])), 1), "header": header}


def ekos_rows(folder, seconds, count, gain=None, offset=None, meanwhile=lambda: None, sensor=lambda: None, keep=(),
              speed=None, says_speed=lambda: None):
    """The figures frame() gives, of `count` frames taken by Ekos one straight after another. Their files are
    deleted as they are read, but for those numbered in `keep`. One that does not come is the last."""
    import ekoscapture
    before, n = time.time(), 0
    try:
        for path, header, pixels, came in ekoscapture.steady(folder, seconds, count, gain, offset, meanwhile, speed=speed):
            n += 1
            if n not in keep:
                path.unlink()
            yield {"at": came, "asked": before if n > 1 else None, "took_s": round(came - before, 2), "sensor_c": sensor(), "speed": says_speed(),
                   "shape": list(pixels.shape),
                   "level": round(float(np.median(pixels[::8, ::8])), 1),
                   "header": {k: v for k, v in dict(header).items() if isinstance(v, (str, int, float, bool))}}
            before = came
        problem = f"Ekos stopped after {n} of {count}" if n < count else None
    except TimeoutError as late:
        problem = str(late)
    if problem:
        yield {"at": time.time(), "error": problem}


def ekos_hold(client, cam, args, total, path, guard, say, keep, kept, job):
    """The hold's frames all asked of Ekos, none by us, the cooler left alone: guarded as ours are, and
    ended if the sensor falls faster than FASTEST. Then the camera as Ekos leaves it."""
    import ekos

    def meanwhile():
        client.pump(0.5)
        guard()
        fell = max((c for _, c in guard.seen), default=0) - guard.seen[-1][1] if guard.seen else 0
        if fell > FASTEST:
            client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
            raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the sensor fell {fell:.1f} °C in a minute with Ekos taking the frames")

    def opened():
        ekos.start()
        for n, row in enumerate(ekos_rows(path.with_suffix("") / "ekos", args.exposure, total, args.gain, args.offset, meanwhile,
                                          lambda: temperature(client, cam), (1, total // 2, total),
                                          args.speed, lambda: readout_speed(client, cam)), 1):
            kept["frames"].append(row)
            keep()
            said = f"Ekos's frame {n} of {total}: " + (row.get("error") or f"{row['took_s']} s, sensor {row['sensor_c']:.1f} °C, "
                                                      f"level {row['level']}")
            say(said)
            job.reading(said)
            job.expect(args.exposure + 120, said)
    job.expect(400, "Ekos opened on the cold camera")
    kept["ekos"] = ekos_visit(client, cam, say, guard, opened)
    # A frame never asked for is one that did not arrive.
    kept["frames"] += [{"at": time.time(), "error": "not taken"}] * (total - len(kept["frames"]))
    keep()


def readout_speed(client, cam):
    """The readout speed INDI's driver says it is using, or None: darks are matched by it."""
    said = client.get(cam, "CCD_CONTROLS", "Speed")
    return None if said is None else int(float(said))


def controls(client, cam, gain, offset, speed=None):
    """Gain, black level, readout speed where one is given, and raw frames, as a run sets them."""
    if client.get(cam, "CCD_AUTO_EXPOSURE"):
        client.set(cam, "CCD_AUTO_EXPOSURE", TC_AUTO_EXPOSURE_OFF="On")     # the driver starts with it on
    if "Gain" in (client.get(cam, "CCD_CONTROLS") or {}):
        client.set(cam, "CCD_CONTROLS", Gain=gain)
    else:
        client.set(cam, "CCD_GAIN", GAIN=gain)
    if client.get(cam, "CCD_OFFSET"):
        client.set(cam, "CCD_OFFSET", OFFSET=offset)
    if speed is not None and readout_speed(client, cam) is not None:
        client.set(cam, "CCD_CONTROLS", Speed=speed)
    formats = client.get(cam, "CCD_CAPTURE_FORMAT") or {}
    raw = next((f for f in formats if "RAW" in f.upper() or "MONO_16" in f.upper()), None)
    if raw:
        client.set(cam, "CCD_CAPTURE_FORMAT", **{raw: "On"})
    client.set(cam, "UPLOAD_MODE", UPLOAD_CLIENT="On")


def ekos_visit(client, cam, say, guard=None, opened=None):
    """Ekos opened on the camera and closed again, with no focus run: is it
    still connected and cold for us? The service's watch guards it while this
    waits for Ekos; then ours again."""
    import ekos
    before, began, problem = temperature(client, cam), time.monotonic(), None
    try:
        (opened or ekos.start)()
    except interface.Refusal:           # the guard's: Ekos is closed, and the check ends
        ekos.stop()
        raise
    except (Exception, SystemExit) as error:      # noqa: BLE001 - reported; the check goes on
        problem = str(error)
    up = round(time.monotonic() - began)
    client.pump(5)
    if guard:
        guard()
    ramp = dict(client.get(cam, "CCD_TEMP_RAMP") or {})
    try:
        ekos.stop()
    except (Exception, SystemExit) as error:      # noqa: BLE001
        problem = f"{problem or ''} {error}".strip()
    client.pump(15)
    out = {"ekos_up_s": up, "problem": problem, "sensor_c": [before, temperature(client, cam)],
           "ramp_with_ekos": ramp, "connected_after": client.get(cam, "CONNECTION", "CONNECT") == "On",
           "cooler_after": dict(client.get(cam, "CCD_COOLER") or {}), "service_watch": watched()}
    if out["service_watch"] is None:
        out["problem"] = f"{problem or ''} the service's cooler watch had stopped".strip()
    if out["connected_after"] and out["cooler_after"].get("COOLER_ON") != "On":
        out["problem"] = f"{out['problem'] or ''} the cooler was off afterwards".strip()
    say(f"Ekos opened and closed: {out}")
    return out


IDLE_PC = 3             # the cooler at this or less: doing nothing


def settled_warm(track, drive):
    """Whether the sensor is as warm as it will get: the cooler doing nothing, by the driver's own figure, and no warmer for three minutes.
    On a night colder than when the cooling began the temperature it began at never comes, and the owner stood outside waiting for it
    (1 January 2027)."""
    if drive is None or drive > IDLE_PC or not track:
        return False
    ago = [level for at, level in track if at <= track[-1][0] - 180]
    return bool(ago) and track[-1][1] - ago[-1] < 0.3


WARM_TO_C = 20.0        # N.I.N.A.'s own figure for warming


def warm(client, cam, start, say, ramped=False, clock=time.monotonic, guard=None):
    """Warmed slowly, then the cooler off: by the driver's ramp only where the
    cooling showed it holds, else by our own steps. Done at `start`, where the
    sensor began, only if the cooler has nothing left to do there: a hold begun
    again on a cold camera began cold (1 January 2027), so it goes on towards
    WARM_TO_C until the cooler idles. `start` alone where no power is said."""
    if client.get(cam, "CONNECTION", "CONNECT") != "On":
        say("the camera is not connected: nothing to warm")
        return None
    if faulted() or client.get(cam, "CCD_COOLER", "COOLER_ON") == "Off":
        # Never cooled to warm it: after a fault the cooler only goes off, and
        # one already off is left to warm by itself.
        client.set(cam, "CCD_COOLER", COOLER_OFF="On")
        AIM_FILE.unlink(missing_ok=True)
        say("the cooler is left off: no slow warm-up")
        return None
    now = level = temperature(client, cam)
    began, track = clock(), []
    goal = start if power(client, cam) is None else max(start, WARM_TO_C)

    def there(drive):
        if drive is None and clock() - began > (goal - now) / SLOPE * 60 + 300:
            drive = 0       # no power said, but the ramp is long done: a sensor standing still below its set point is not being cooled
        return level >= goal - 1 or level >= start - 1 and (drive is None or drive <= IDLE_PC) or settled_warm(track, drive)
    if not there(power(client, cam)):
        if ramped:
            aim(client, cam, goal)
        said = began
        while clock() - began < 2700 and not there(power(client, cam)):
            if clock() - said >= 120:
                said = clock()
                say(f"  warming: {level:.1f} °C, to {goal:.1f}")
            if not ramped:
                aim(client, cam, max(TEC_LOWEST, min(goal, now + SLOPE * (clock() - began) / 60 + STEP_C)))
            client.pump(10)
            if guard:
                guard()
            level = temperature(client, cam)
            track.append((round(clock() - began), level))
    drive = power(client, cam)
    client.set(cam, "CCD_COOLER", COOLER_OFF="On")
    AIM_FILE.unlink(missing_ok=True)
    client.pump(2)
    off = client.get(cam, "CCD_COOLER", "COOLER_OFF") == "On"
    minutes = (clock() - began) / 60
    reached = there(drive)
    if off and not faulted() and (drive is None or not reached):      # where it began is no proof without the power: a hold begun again began cold
        looks = [level]

        def look():
            looks.append(temperature(client, cam))
            return looks[-1]
        reached = stands_still(look, say, client.pump)
        level, minutes = looks[-1], (clock() - began) / 60
    say(f"warmed from {now:.1f} to {level:.1f} °C in {minutes:.0f} min, "
        + ("cooler off" if off else "cooler told to go off, NOT confirmed by the driver")
        + ("" if reached else f": NOT back to {goal:.1f} °C, the cooler went off with it still cold"))
    return {"reached": reached, "cooler_off": off, "from_c": now, "to_c": level, "minutes": round(minutes, 1), "track": track[::6]}


def clocked(line, form="%H:%M"):
    print(f"{time.strftime(form)} {line}", flush=True)


def bench(args):
    import ekos
    with ekos.alone():          # Ekos is opened part way: had by another, this ends before the camera is touched
        return _bench(args)


def _bench(args):
    import keeper
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./ty keeper stop --session-goes-on first")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # so it is still warmed slowly
    path = config.DATA / "cache" / "indicam" / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    client, cam = open_camera()
    if not watched():
        client.set(cam, "CCD_COOLER", COOLER_OFF="On")
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the INDI service is not watching the cooler, so Ekos's visit "
                                "would go unguarded: start it again (./ty bg myfp2 --kind service -- "
                                "./ty myfp2 serve --camera)")
    # As it connects this driver runs the cooler flat out: off until the ramp is set.
    cooler = getattr(client, "cooler_at_connect", None) or dict(client.get(cam, "CCD_COOLER") or {})
    client.set(cam, "CCD_COOLER", COOLER_OFF="On")
    guard = Guard(client, cam)
    say = clocked
    kept = {"camera": cam, "exposure_s": args.exposure, "gain": args.gain, "offset": args.offset, "speed": args.speed,
            "target_c": args.target, "settle_s": args.settle, "cooler_at_connect": cooler, "frames": [], "cooling": []}

    def keep():
        records.write(path, kept, stamp=True)

    def cool(job, words):
        client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=SLOPE, RAMP_THRESHOLD=0.2)
        job.expect(3600, words)
        began = time.monotonic()

        def note(t):
            kept["cooling"].append((round(time.monotonic() - began), t, power(client, cam)))
        if args.settle:
            settle(client, cam, args.settle, note, guard=guard)
            say(f"started {FIRST_STEP_C:g} °C below the sensor and held {args.settle:g} s: {temperature(client, cam):.1f} °C")
        go(client, cam, args.target, say, note, guard=guard)
        say(f"at {args.target:g} °C after {(time.monotonic() - began) / 60:.0f} min, by the driver's ramp")
        kept["steadied"] = steady(client, cam, args.target, note, guard=guard)
        say("steady after {after_s} s more, the sensor {sensor_c[0]:.1f} to {sensor_c[1]:.1f} °C in them".format(**kept["steadied"]))
        return True

    with activity.job("indicam bench", steps=["cooling", "frames and Ekos", "warming"]) as job:
        start = kept["start_c"] = temperature(client, cam)
        try:
            controls(client, cam, args.gain, args.offset, args.speed)
            first = frame(client, cam, 1.0, guard)
            if "error" in first:
                raise interface.Refusal("CAMERA_NOT_CONNECTED", f"no first frame: {first['error']}")
            say(f"{cam}: {first['shape']}, level {first['level']}, sensor {start:.1f} °C")
            if first["level"] > 0.2 * WHITE:
                raise interface.Refusal("INVALID_REQUEST", "that frame is bright: this needs the cap on")
            kept["ramp_held"] = cool(job, f"cooling to {args.target:g} °C at {SLOPE:g} °C a minute")
            keep()
            total = round(args.hold * 60 / args.exposure)
            if args.ekos:
                ekos_hold(client, cam, args, total, path, guard, say, keep, kept, job)
            for n in range(1, 1 if args.ekos else total + 1):
                job.expect(args.exposure + 90, f"frame {n} of {total}")
                row = frame(client, cam, args.exposure, guard,
                            path.with_suffix("") / f"frame-{n}.fits" if n in (1, total // 2, total) else None)
                kept["frames"].append(row)
                keep()
                said = f"frame {n} of {total}: " + (row.get("error") or f"{row['took_s']} s, sensor "
                                                    f"{row['sensor_c']:.1f} °C, level {row['level']}")
                say(said)
                job.reading(said)
                if n >= 3 and all("error" in r for r in kept["frames"][-3:]):
                    say("three frames running did not arrive: the hold ends here")
                    break
                if n == max(1, total // 2):
                    job.expect(400, "Ekos opened and closed on the camera")
                    kept["ekos"] = ekos_visit(client, cam, say, guard)
                    keep()
                    if (not kept["ekos"]["connected_after"]
                            or kept["ekos"]["cooler_after"].get("COOLER_ON") != "On"):
                        say("Ekos left the camera disconnected or its cooler off: the check ends here")
                        break
            kept["summary"] = judge(kept["frames"], args.exposure, args.gain, args.offset, args.speed, args.target)
            say(f"frames: {kept['summary']}")
        finally:
            kept["driver_said_before_warming"] = client.messages[-80:]     # each set point sent: the warm-up's own push these out
            keep()
            try:
                job.expect(2800, "warming slowly")
                kept["warming"] = warm(client, cam, start, say, ramped=kept.get("ramp_held", False), guard=guard)
            finally:
                kept["driver_said"], kept["fastest_fall_c_min"] = client.messages[-40:], round(guard.fastest, 1)
                kept["longest_unread_s"] = round(guard.blind)
                kept["against"] = verdict(kept)
                say("PASSED: nothing here stops INDI taking the camera over" if not kept["against"] else
                    "NOT PASSED: " + "; ".join(kept["against"]))
                keep()
                client.close()
    say(f"kept in {path}")


HELD_C = 3.0            # a hand-over passes with the sensor within this of its target throughout


def unpassed(kept):
    """What a hand-over's record does not show: [] is a pass, and only that."""
    result, row = kept.get("result") or {}, kept.get("frame") or {}
    visited = [who for _, who, degrees, _ in kept["track"] if degrees is not None]
    out = [str(result["why"])] if result.get("why") else []
    if not result.get("camera_back"):
        out.append("the keeper did not take the camera back")
    if row.get("error") or not row.get("level"):
        out.append(f"no frame through INDI with Ekos open ({row.get('error') or 'none taken'})")
    out += [f"the sensor was never read with {who}" for who in ("Ekos open", "Ekos closed") if who not in visited]
    if not kept.get("ready_again"):
        out.append("the keeper was not at its target again in 30 minutes")
    if kept.get("furthest_c") is None or kept["furthest_c"] > HELD_C:
        out.append(f"the sensor went {kept.get('furthest_c')} °C from its target (at most {HELD_C:g})")
    return out


def handover(args):
    """The keeper's cold camera given to INDI and Ekos and taken back, as a
    focus does it but with no focus run: the focuser is never moved."""
    import ekos
    import keeper
    if not keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "this needs the camera cold: ./ty bg keeper --kind service -- "
                                "./ty keeper start")
    ekos.DRIVER = str(ekos.NEWER)
    path = config.DATA / "cache" / "indicam" / f"handover-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    kept, began = {"target_c": keeper.settled(), "track": []}, time.monotonic()
    if kept["target_c"] is None:
        raise SystemExit("NOT PASSED: the camera never settled at its temperature")
    ours = None
    if not serving():
        ours = jobs.launch("myfp2", [str(config.SRC / "myfp2.py"), "serve"], kind="service", cwd=config.ROOT,
                           why="the focuser's INDI server, which the hand-over needs")
        for _ in range(60):
            if serving():
                break
            time.sleep(1)
        else:
            jobs.stop(ours)
            raise SystemExit("NOT PASSED: the INDI server did not come up; the camera was left with the keeper")

    def note(who, degrees, cooler=None):
        kept["track"].append((round(time.monotonic() - began, 1), who, degrees, cooler))
        records.write(path, kept, stamp=True)
        clocked(f"{who}: sensor {degrees} °C" + (f", cooler {cooler:.0f}%" if cooler is not None else ""), "%H:%M:%S")

    def visit(say):
        client = indi.Indi("127.0.0.1", PORT)
        try:
            cam = find(client)

            def watch(who, seconds):
                end = time.monotonic() + seconds
                while time.monotonic() < end:
                    client.ask_again(cam)
                    note(who, temperature(client, cam), power(client, cam))
                    client.pump(4)
            watch("INDI", 20)
            ekos.start()
            watch("Ekos open", args.wait * 60)
            row = frame(client, cam, 2.0)
            kept["frame"] = row
            say(f"a 2 s frame: {row.get('error') or row['level']}")
            ekos.stop()
            watch("Ekos closed", 15)
        finally:
            client.close()
        return {"verified": False}
    note("keeper", kept["target_c"])
    kept["result"] = ekos.with_camera(say=clocked, run=visit, what="Trying the cold hand-over to Ekos")
    kept["taken"] = records.read(COLD_FILE, empty=None)
    back = time.monotonic()
    while time.monotonic() - back < 1800:
        status = keeper.ask(("status",), quiet=True) or {}
        if status.get("sensor_c") is not None:
            note("keeper again", status["sensor_c"])
        kept["ready_again"] = bool(status.get("ready"))
        if status.get("ready") or not kept["result"].get("camera_back"):
            break
        time.sleep(5)
    if ours:
        jobs.stop(ours)
    kept["back_cold_s"] = round(time.monotonic() - back)
    seen = [c for _, c, *_ in (kept["taken"] or {}).get("seen", [])] + [c for _, _, c, _ in kept["track"] if c is not None]
    kept["furthest_c"] = round(max(abs(c - kept["target_c"]) for c in seen), 1)
    kept["wrong"] = unpassed(kept)
    kept["passed"] = not kept["wrong"]
    records.write(path, kept, stamp=True)
    clocked(f"furthest from {kept['target_c']:g} °C: {kept['furthest_c']} °C; the keeper at its target again after "
            f"{kept['back_cold_s']} s; kept in {path}")
    if not kept["passed"]:
        raise SystemExit("NOT PASSED: " + "; ".join(kept["wrong"]))
    clocked("PASSED")


REPLUG_LOOK_S = 15.0        # the cooler looked at this long once the camera is connected again


LEAD_OUT_S = 10.0
ALOUD = {"ready": "Stand by at the camera's USB lead. I will tell you when to pull it.",
         "pull": "Pull the U S B lead out now.",
         "gone": "It has gone. Keep the lead out until I say.",
         "back": "Put the lead back in now.",
         "found": "The camera is found. Leave the lead alone, please.",
         "passed": "That passed. You are finished with the lead.",
         "failed": "That did not pass. Leave the lead in. The screen says why."}


def aloud(key):
    """Said while the check goes on listening to INDI: the person at the lead has no screen, and counts nothing (the owner, 29 December 2026)."""
    threading.Thread(target=voice.say, args=(ALOUD[key],)).start()


def _replug(client, cam, args, guard, kept, say):
    """replug()'s steps, ending at the first that cannot go on; what is wrong goes in kept["against"]."""
    began = time.monotonic()

    def until(test, what):
        """Seconds from the start until test() held, or None once --wait is over."""
        while not test():
            if time.monotonic() - began > args.wait * 60:
                kept["against"].append(what)
                return None
            guard()
            client.pump(0.5)
        return round(time.monotonic() - began, 1)

    def there():
        return client.get(cam, "CONNECTION") is not None

    first = frame(client, cam, 1.0)
    kept["before"] = first
    if "error" in first:
        kept["against"].append(f"no frame before the lead was touched: {first['error']}")
        return
    say(f"before: {first['took_s']} s a 1 s frame. Said aloud: pull the camera's USB lead out")
    aloud("pull")
    kept["gone_s"] = until(lambda: not there(), "INDI never said the camera had gone")
    if kept["gone_s"] is None:
        return
    say(f"gone: INDI took the camera away. {LEAD_OUT_S:.0f} s, then said aloud: put it back")
    aloud("gone")
    out = time.monotonic()
    while time.monotonic() - out < LEAD_OUT_S:
        client.pump(0.5)
    aloud("back")
    kept["found_s"] = until(there, "INDI did not find the camera again by itself")
    if kept["found_s"] is None:
        return
    aloud("found")
    client.pump(2)
    kept["connected_by_itself"] = client.get(cam, "CONNECTION", "CONNECT") == "On"
    say(f"found again by itself {kept['found_s'] - kept['gone_s']:.0f} s later, "
        + ("connected" if kept["connected_by_itself"] else "not connected: connecting it"))
    no_fault("not connected")
    client.connect(cam)             # its cooler not told anything: it must be off without us
    kept["cooler"], end = [], time.monotonic() + REPLUG_LOOK_S
    while time.monotonic() < end:
        client.ask_again(cam)
        client.pump(1)
        guard()
        kept["cooler"].append((client.get(cam, "CCD_COOLER", "COOLER_ON"), power(client, cam), temperature(client, cam)))
    if any(on == "On" or drawn for on, drawn, _ in kept["cooler"]):
        kept["against"].append("the cooler ran with nobody asking")
        client.set(cam, "CCD_COOLER", COOLER_OFF="On")
    after = frame(client, cam, 1.0, guard)
    kept["after"] = after
    if "error" in after:
        kept["against"].append(f"no frame once it was back: {after['error']}")


def replug(args):
    """The camera's USB lead pulled and put back by hand, warm. INDI takes the
    device away with the lead and finds it again by itself, but not connected:
    a client connects it, here this one, and its cooler must stay off."""
    client, cam = open_camera()
    client.set(cam, "CCD_COOLER", COOLER_OFF="On")      # connecting may have turned it on; this check is warm
    guard = Guard(client, cam)
    path = config.DATA / "cache" / "indicam" / f"replug-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    kept = {"camera": cam, "against": []}
    voice.ready(ALOUD.values())
    voice.say(ALOUD["ready"])

    def say(line):
        clocked(line, "%H:%M:%S")

    try:
        _replug(client, cam, args, guard, kept, say)
    except (OSError, indi.IndiError) as problem:
        kept["against"].append(str(problem))
    except BaseException as ended:          # refused by the guard, or stopped: never kept as passed
        kept["against"].append(str(ended) or type(ended).__name__)
        raise
    finally:
        kept["passed"] = not kept["against"]
        records.write(path, kept, stamp=True)
        say(("PASSED: gone, found again, connected, its cooler off, and a frame taken" if kept["passed"]
             else "NOT PASSED: " + "; ".join(kept["against"])) + f"; kept in {path}")
        aloud("passed" if kept["passed"] else "failed")
        client.close()
    if not kept["passed"]:
        sys.exit(1)


MEMORY_DIP_C = 4.0       # memory(): this far below what the sensor is due, two looks running, and the cooler is shut off
MEMORY_FALL_C = 5.0      # or falling this much in MEMORY_FALL_S, wherever it is
MEMORY_FALL_S = 10.0
MEMORY_DEPTH_C = 10.0    # never aimed colder than this below where it began, nor the sensor let more than 1 °C past that
MEMORY_DEEP_C = 26.0     # that, where more than MEMORY_WOUND is asked for (30 % holds the 183M about 25 °C down)
MEMORY_UNREAD_S = 10.0   # no reading of the sensor or of the power in this long: unknown, so it is shut off
MEMORY_WOUND = 10.0      # per cent of the cooler's power to be holding before it is switched off
MEMORY_MOST = 25.0       # per cent: more than anything asked here needs, once what it was found with is let go
MEMORY_IDLE = 2.0        # per cent: brought down
MEMORY_REST_S = 60.0
MEMORY_KEPT, MEMORY_LOST = 0.6, 0.35     # of the power it had: at least this at the next start is remembered, at most this is not
WARMEST_ASKED_C = 35.0


class Memory:
    """Does the camera's cooler take up again, when it is switched on, the power it had when it was switched off?
    (docs/development/cooler-plunge.md.) As found, any power kept is first let go in short spells; then a start with the
    power brought down, one after a minute off with it up, and one after a USB power cut with it up. A start ends as soon
    as it has shown its power.

    Every look is judged before the next. A reading missing, a sensor too low or falling too fast, or a cooler that does not
    stop when told is `unsafe`: memory() then shuts the camera off and keeps the fault."""

    def __init__(self, client, cam, guard, say, cut, clock=time.monotonic, watching=lambda: True, wound=None):
        # The power to be holding when it is switched off; more of it means colder, and a higher ceiling.
        self.wound = wound or MEMORY_WOUND
        self.most = max(MEMORY_MOST, self.wound + 15)
        self.depth = MEMORY_DEPTH_C if self.wound <= MEMORY_WOUND else MEMORY_DEEP_C
        self.client, self.cam, self.guard, self.say, self.cut, self.clock = client, cam, guard, say, cut, clock
        self.watching, self.unsafe, self.runs_on = watching, False, False
        self.began, self.start, self.target, self.due, self.below = clock(), temperature(client, cam), None, None, 0
        self.heard, self.lately, self.rows, self.starts, self.after_cut = {}, [], [], [], None

    def stop(self, why):
        self.unsafe = True
        raise interface.Refusal("CAMERA_NOT_CONNECTED", why)

    def fresh(self, name):
        """Whether the driver has just said `name`; a stop once it has not for MEMORY_UNREAD_S."""
        prop, at = self.client.props.get((self.cam, name)) or {}, self.clock()
        sends, heard_at = self.heard.get(name, (None, at))
        if prop and prop.get("state") != "Alert" and prop.get("updates") != sends:
            self.heard[name] = prop.get("updates"), at
            return True
        self.heard[name] = sends, heard_at
        if at - heard_at >= MEMORY_UNREAD_S:
            self.stop(f"{name} has not been read for {at - heard_at:.0f} s")
        return False

    def look(self, phase):
        """(the sensor, the cooler's power, or None where this look did not hear it: unknown, never nothing)."""
        self.client.ask_again(self.cam)         # answered with the figures as they are now
        self.client.pump(1)
        read = self.fresh("CCD_TEMPERATURE")
        drive = power(self.client, self.cam) if self.fresh("CCD_COOLER_POWER") else None
        now, at = temperature(self.client, self.cam), self.clock()
        self.rows.append((round(at - self.began, 1), phase, now if read else None, self.target,
                          None if drive is None else round(drive, 1)))
        self.guard()
        if not self.watching():
            self.stop("the service's own watch of the cooler has stopped")
        if now < self.start - self.depth - 1:
            self.stop(f"{phase}: the sensor is at {now:.1f} °C, {self.start - now:.1f} °C below where it began")
        self.lately = [(t, c) for t, c in self.lately if at - t <= MEMORY_FALL_S] + [(at, now)]
        fell = max(c for _, c in self.lately) - now
        if fell > MEMORY_FALL_C:
            self.stop(f"{phase}: the sensor fell {fell:.1f} °C in {MEMORY_FALL_S:.0f} s, to {now:.1f} °C")
        if self.starts and drive is not None and drive > self.most:
            self.stop(f"{phase}: the cooler is at {drive:.0f} % power, more than anything asked of it needs")
        self.below = self.below + 1 if self.due is not None and now < self.due - MEMORY_DIP_C else 0
        if self.below >= 2:
            self.stop(f"{phase}: the sensor is at {now:.1f} °C, {self.due - now:.1f} °C below what it was due")
        return now, drive

    def give(self, degrees):
        self.target = round(min(degrees, WARMEST_ASKED_C), 1)
        aim(self.client, self.cam, self.target)

    def off(self):
        self.client.set(self.cam, "CCD_COOLER", COOLER_OFF="On")
        self.target = self.due = None

    def rest(self, phase, seconds=MEMORY_REST_S, until=None):
        """The cooler off for that long, or until the sensor is back at `until`; and seen to be off: its power said to be
        nothing, and a sensor that does not go on falling."""
        began, lowest, said = self.clock(), None, False
        while self.clock() - began < seconds:
            now, drive = self.look(phase)
            waited = self.clock() - began
            if waited <= 5:
                lowest = now
                continue
            said = said or drive is not None and drive <= 1
            if (drive or 0) > 1 or lowest is not None and now < lowest - 1.5:
                self.runs_on = True
                self.stop(f"{phase}: switched off, and it goes on cooling ({now:.1f} °C, "
                          f"{'power not said' if drive is None else f'{drive:.0f} % power'})")
            if said and until is not None and now >= until:
                return
        if not said:
            self.stop(f"{phase}: switched off, and its power was never said to be nothing")

    def ease(self, limit_s=1500.0):
        """The power the camera was left with let go, whatever it was: on in short spells, each ended 1.5 °C down and the
        sensor let back. The target is far above the sensor first, then nearer: a cooler giving nothing at one may still
        have some left that shows at the next."""
        began, first, room = self.clock(), [], self.look("as found")[0]
        for above in (WARMEST_ASKED_C, 8, 5, 2):
            quiet = 0
            while quiet < 10:
                if self.clock() - began > limit_s:
                    self.stop(f"the power it was found with was not let go in {limit_s / 60:.0f} min")
                self.give(self.look("as found")[0] + above)
                self.due, spell = room, []
                self.client.set(self.cam, "CCD_COOLER", COOLER_ON="On")     # a target above the sensor does not switch it on
                while quiet < 10:
                    here, drive = self.look("as found")
                    if drive is not None:
                        spell.append(drive)
                        quiet = quiet + 1 if drive <= MEMORY_IDLE else 0
                    if here < room - 1.5:
                        break
                    if self.clock() - began > limit_s:
                        break
                first = first or spell
                self.off()
                self.rest("as found, off", until=room - 0.5)
        row = {"start": "as found", "power_before_off": None, "power_at_start": max(first),
               "furthest_below_c": round(max(0.0, room - min(r[2] for r in self.rows if r[2] is not None)), 1)}
        self.starts.append(row)
        self.say(f"as found: {row['power_at_start']:.0f} % power at first, {row['furthest_below_c']} °C down at most, now let go")

    def begin(self, name, before):
        """One start, half a degree below the sensor: the most power from 3 to 15 s after it, and how far below its set
        point the sensor went. Ended once the power it had is seen to be back."""
        self.give(self.look(name)[0] - FIRST_STEP_C)
        self.due = self.target
        began, seen, lowest, high = self.clock(), [], self.due, 0
        while self.clock() - began < 40:
            now, drive = self.look(name)
            at, lowest = self.clock() - began, min(lowest, now)
            if drive is not None and 3 <= at <= 15:
                seen.append(drive)
                high = high + 1 if before and drive >= MEMORY_KEPT * before else 0
                if high >= 2:
                    break
        if not seen:
            self.stop(f"{name}: the cooler's power was not said")
        row = {"start": name, "power_before_off": before, "power_at_start": max(seen),
               "furthest_below_c": round(self.due - lowest, 1), "watched_s": round(self.clock() - began)}
        self.starts.append(row)
        self.say(f"{name}: {row['power_at_start']:.0f} % power" + (f" (it had {before:.0f} % when it stopped)" if before is not None else "")
                 + f", {row['furthest_below_c']} °C below its set point")

    def wind(self):
        """Slowly down until the cooler holds `wound`; the power then. At the coldest allowed, four fifths of it will do."""
        stepped, lowest = self.clock(), max(self.start - self.depth, TEC_LOWEST)
        while True:
            _, drive = self.look("cooling")
            if drive is not None and drive >= self.wound:
                return drive
            if self.clock() - stepped >= STEP_S:
                if self.target - STEP_C < lowest:
                    if drive is not None and drive >= 0.8 * self.wound and self.clock() - stepped >= 4 * STEP_S:
                        return drive
                    if self.clock() - stepped < 6 * STEP_S:
                        continue
                    raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the cooler holds {self.target:g} °C under the "
                                            f"{self.wound:g} % power this needs: nothing is shown either way")
                self.give(self.target - STEP_C)
                self.due = self.target
                stepped = self.clock()

    def unwind(self, limit_s=600.0):
        """The power brought down with the cooler on, its target kept above the sensor: further while the power is high,
        nearer as it falls, as a cooler already giving nothing lets no more of it go."""
        began = idle = self.clock()
        while self.clock() - began < limit_s:
            now, drive = self.look("bringing the power down")
            if drive is None or drive > MEMORY_IDLE:
                idle = self.clock()
            elif self.clock() - idle >= 20:
                return
            if drive is not None:
                above = 10 if drive > 8 else 5 if drive > 4 else 2
                if abs(self.target - min(now + above, WARMEST_ASKED_C)) > 0.5:
                    self.give(now + above)
        self.stop(f"the power did not come down in {limit_s / 60:.0f} min")

    def run(self):
        self.off()
        self.rest("before anything, off", 20)
        self.ease()
        self.rest("off, the power down", 20)
        self.begin("the power brought down first", None)
        before = self.wind()
        self.off()
        self.rest("off, the power up")
        self.begin("after a minute off, the power up", before)
        self.unwind()
        self.off()
        self.rest("off, the power down", 20)
        self.begin("cooling again", None)
        before = self.wind()
        cold = self.look("before the USB power cut")[0]
        self.cut()                              # with the cooler running: does the cut itself stop it?
        self.heard, self.lately, self.target, self.due = {}, [], None, None
        self.after_cut = {"before_c": cold, "after_c": self.look("the USB power back")[0]}
        self.rest("the USB power back", 20)
        self.begin("after a USB power cut", before)
        self.unwind()

    def asked(self, name, before, limit_s=660.0):
        """A temperature 1 °C below the sensor asked for, and nothing else: the driver starts the cooler its own way. Until
        the sensor has been within half a degree of it for 20 s; how far below it went, and the most power on the way."""
        self.give(self.look(name)[0] - 1)
        self.due = self.target
        began, lowest, most, near = self.clock(), self.due, 0.0, None
        while near is None or self.clock() - near < 20:
            if self.clock() - began > limit_s:
                self.stop(f"{name}: not settled at {self.target:g} °C in {limit_s / 60:.0f} min")
            now, drive = self.look(name)
            lowest, most = min(lowest, now), max(most, drive or 0.0)
            near = None if abs(now - self.target) > 1 or not drive else near or self.clock()
        row = {"start": name, "power_before_off": before, "most_power": round(most, 1),
               "furthest_below_c": round(self.due - lowest, 1), "settled_s": round(self.clock() - began)}
        self.starts.append(row)
        self.say(f"{name}: settled in {row['settled_s']} s, {row['furthest_below_c']} °C below its set point at most, {most:.0f} % power at most")

    def run_cure(self):
        """A driver that lets the kept power go by itself (2.17): started, wound up, off for a minute, and asked again."""
        self.off()
        self.rest("before anything, off", 20)
        self.asked("first start", None)
        before = self.wind()
        self.off()
        self.rest("off, the power up", MEMORY_REST_S if self.depth <= MEMORY_DEPTH_C else 3 * MEMORY_REST_S)
        self.asked("warm start, the power kept", before)
        self.unwind()

    def cured(self):
        """Whether the warm start with power kept stayed within 2 °C of its set point; None where there was none."""
        row = next((r for r in self.starts if r["start"] == "warm start, the power kept"), None)
        return row and row["furthest_below_c"] <= 2

    def verdict(self):
        """What the starts show: True, False, or None where they do not settle it."""
        by = {row["start"]: row for row in self.starts}

        def kept(row):
            if not row:
                return None
            share = row["power_at_start"] / row["power_before_off"]
            return True if share >= MEMORY_KEPT else False if share <= MEMORY_LOST else None
        remembers = kept(by.get("after a minute off, the power up"))
        down, cut = by.get("the power brought down first"), self.after_cut
        return {"remembers": remembers, "survives_power_cut": kept(by.get("after a USB power cut")),
                "cleared_by_unwinding": None if not (remembers and down) else
                down["power_at_start"] <= MEMORY_LOST * MEMORY_WOUND and down["furthest_below_c"] <= 1.5,
                "power_cut_stops_cooler": None if not cut else True if cut["after_c"] >= cut["before_c"] + 2 else
                False if cut["after_c"] <= cut["before_c"] + 1 else None}      # off, it warms 3 °C in the half minute it is away


def memory(args):
    """Memory on the real camera, with nobody needed: this process and the service's each watch the sensor, and either
    shuts the cooler off. A kept fault refuses it (./ty keeper clear first)."""
    import keeper
    import usbpower
    if not 5 <= args.kept <= 35 or args.kept != MEMORY_WOUND and not args.cure:
        raise interface.Refusal("INVALID_REQUEST", "--kept goes with --cure, from 5 to 35 per cent")
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./ty keeper stop --session-goes-on first")
    if not serving():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the INDI service is not up to watch the cooler: "
                                "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    path = config.DATA / "cache" / "indicam" / f"memory-{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    no_fault("not connected")
    try:
        listed(wait=5)
    except interface.Refusal:                   # with a fault kept the service leaves the camera's driver out
        import ekos
        ekos.camera_driver("start")
        listed()
    began = time.time()
    client, cam = open_camera()
    client.set(cam, "CCD_COOLER", COOLER_OFF="On")
    while not (seen := watched()) or seen["at"] < began:        # the service's own watch, seen on this camera, before any cooling
        if time.time() - began > 40:
            client.set(cam, "CONNECTION", DISCONNECT="On")
            client.pump(1)
            raise interface.Refusal("CAMERA_NOT_CONNECTED", "the INDI service is not watching the cooler: "
                                    "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")
        client.pump(1)

    def say(line):
        clocked(line, "%H:%M:%S")

    def cut():
        if not usbpower.cycle(say=say)["back"]:
            raise RuntimeError("the camera did not come back on USB after its power was cut")
        # Taken off INDI with its power and found again unconnected; a driver that has not noticed is made to let go.
        client.pump(12)
        if client.get(cam, "CONNECTION", "CONNECT") == "On":
            client.set(cam, "CONNECTION", DISCONNECT="On")
            client.wait(lambda: client.get(cam, "CONNECTION", "CONNECT") != "On", 20, "the camera to be let go")
        client.wait_for(cam, "CONNECTION", 40)
        join(client, cam)
        client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
        client.wait_for(cam, "CCD_COOLER_POWER", 20)
    check, kept = None, {"camera": cam, "driver": client.get(cam, "DRIVER_INFO", "DRIVER_VERSION"), "ended": None}
    try:
        client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
        check = Memory(client, cam, Guard(client, cam), say, cut, watching=watched, wound=args.kept)
        with activity.job("cooler memory", steps=["the cooler's starts"]) as job:
            job.expect(2700, "the cooler's starts")
            check.run_cure() if args.cure else check.run()
        kept["ended"] = "all the starts"
    except BaseException as ended:
        kept["ended"] = str(ended) or type(ended).__name__
        # Only a check that ended by its own plain refusal leaves the camera open; anything else shuts it, the fault kept.
        plain = isinstance(ended, interface.Refusal) and check and not check.unsafe
        if not plain and not faulted():
            kept["shut"] = shut(client, cam, f"the cooler check ended: {kept['ended']}", OTHER)
            say(kept["shut"])
            if check and check.runs_on and "NOT CONFIRMED OFF" not in kept["shut"]:
                pull_lead(kept["ended"])        # let go, but it had just ignored being switched off
            elif isinstance(ended, (KeyboardInterrupt, SystemExit)) and "NOT CONFIRMED OFF" not in kept["shut"]:
                not_a_fault(fault_latched(), "the check was stopped on purpose, its cooler confirmed off")
        raise
    finally:
        try:
            client.set(cam, "CCD_COOLER", COOLER_OFF="On")
            client.pump(1)
        except (OSError, indi.IndiError) as problem:
            say(f"the cooler was told to go off and the link had gone ({problem}): the service's watch turns it off")
        AIM_FILE.unlink(missing_ok=True)
        if check:
            kept |= {"start_c": check.start, "starts": check.starts, "after_cut": check.after_cut,
                     "verdict": {"cured": check.cured()} if args.cure else check.verdict(),
                     "rows": check.rows}
            say(f"{kept['verdict']}")
        records.write(path, kept, stamp=True)
        say(f"{kept['ended']}; kept in {path}")
        client.close()


NIGHT_FILE = config.DATA / "cache" / "indi-night.json"      # the camera held for a night on Ekos's frames, and who holds it
NIGHT_SAID_S = 600      # the sensor said this often


def night_now():
    """The night's hold that is running, as it last wrote itself, or None."""
    kept = records.read(NIGHT_FILE, empty=None) or {}
    return kept if jobs.running(kept.get("pid"), kept.get("pid_start"), kept.get("boot")) else None


def night_ended(since):
    """The hold that ended after `since`, its warm-up finished or not (`warmed`, as keeper.ended_since says it), or None."""
    kept = records.read(NIGHT_FILE, empty=None) or {}
    return kept if kept.get("state") == "ended" and kept.get("at", 0) >= since else None


def end_night(wait=0):
    """The hold told to close Ekos and warm the camera, which takes it up to 45 minutes. False: there is none."""
    if not (kept := night_now()):
        return False
    if kept["state"] != "warming":
        os.kill(kept["pid"], signal.SIGTERM)
    end = time.monotonic() + wait
    while night_now() and time.monotonic() < end:
        time.sleep(2)
    return True


def hold(rig, say, note, begin, up, close, over=lambda: False):
    """The camera cooled, Ekos opened on it, and both kept so until `over` or a stop: then Ekos closed and the camera warmed.
    A camera that came back from a loss is cooled again; a KStars that ended is opened again."""
    try:
        note("cooling")
        rig.cool()
        if rig.cooled:
            steady(rig.client, rig.cam, rig.target, rig.note, guard=rig.guard)
        begin()
        note("ready")
        say(f"ready: Ekos has the camera{' cold' if rig.cooled else ', uncooled'}. ./ty shoot takes its frames there with [camera] backend = \"ekos\"")
        said, tried, away = time.monotonic(), 0.0, False
        while not over():
            rig.look()
            now = time.monotonic()
            if not rig.connected():
                if not away:
                    note("the camera is away")
                    say("THE CAMERA IS AWAY from INDI: Ekos connects it again by itself if it comes back within about half a minute")
                away = True
                if now - tried >= 60:           # said by KStars's own loss code too, but not by every version of it
                    tried = now
                    try:
                        join(rig.client, rig.cam)
                    except (OSError, indi.IndiError) as problem:
                        say(f"  not back yet: {str(problem)[:120]}")
            elif away or rig.cooled and rig.client.get(rig.cam, "CCD_COOLER", "COOLER_ON") == "Off":
                say("the camera is back" + (": cooled again, its frames warm until it is there" if rig.cooled else ""))
                note("cooling")
                rig.cool()
                note("ready")
                away = False
            if not up() and now - tried >= 60:
                tried = now
                say("KStars has ended: opened again")
                try:
                    begin()
                except (interface.Refusal, SystemExit, RuntimeError, OSError) as problem:
                    say(f"  not opened: {str(problem)[:160]}")
            if now - said >= NIGHT_SAID_S:
                said = now
                say(f"sensor {rig.sensor()} °C, cooler {power(rig.client, rig.cam)} %")
            note(None)
    finally:
        note("warming")
        try:
            close()
        except (Exception, SystemExit) as problem:      # noqa: BLE001 - said; the camera is warmed whatever it was
            say(f"Ekos did not close: {str(problem)[:200]}")
        done = rig.warm()
        rig.client.close()
        note("ended", warmed=bool(done and done["reached"] and done["cooler_off"]))


def again_after_fault(run, note, mend, back):
    """`run`, a night's hold; after a cooler fault that may be put right by itself (keeper.mend: once in 12 hours, the cooler seen
    to be off first), `back` has INDI's driver there again and it runs once more. Any other ending, and a second fault, is the end."""
    while True:
        try:
            return run()
        except interface.Refusal:
            fault = faulted()
            if not fault:
                raise
            note("recovering")
            try:
                mended = mend(fault)
                if mended:
                    back()
            except BaseException:       # stopped, or no driver: the cooler is off, and the night must not wait on us
                note("ended", warmed=False)
                raise
            if not mended:
                note("ended", warmed=False)
                raise


def driver_back():
    """INDI's camera driver on its server, started again where shutting the cooler off stopped it."""
    from ekos import camera_driver
    try:
        listed(10)
    except interface.Refusal:
        camera_driver("start")
        listed()


def night(args):
    """The camera for a night on Ekos's frames, in place of keeper.py: cooled by INDI's ramp, Ekos open on it, held until `night-end`,
    a stop of this job, or the night's end; then warmed slowly."""
    import ekos
    import ekoscold
    import keeper
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./ty keeper stop --session-goes-on first")
    if night_now():
        raise interface.Refusal("CAMERA_BUSY", "the camera is held for the night already: ./ty indicam night-end ends it")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    kept = {"pid": os.getpid(), "pid_start": jobs.started_at(os.getpid()), "boot": jobs.boot_id(), "began": time.time(), "target_c": args.target}

    def begin():
        ekos.start()
        ekos.SESSION.release()          # KStars stays; whoever takes frames or focuses has it in turn
        ekos.SESSION = None

    def hold_it(job):
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))      # the warm-up before a second try ignored it
        rig = ekoscold.Rig(ekoscold.REAL, args.target, clocked)
        rig.cooled = not args.uncooled
        if not watched():
            rig.client.set(rig.cam, "CCD_COOLER", COOLER_OFF="On")
            rig.client.close()
            raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera's INDI service is not watching its cooler: "
                                    "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")

        def note(state, **more):
            if state == "warming":          # told twice, it still warms slowly
                signal.signal(signal.SIGTERM, signal.SIG_IGN)
            if state:
                kept["state"] = state
                job.expect({"cooling": 3600, "warming": 2800}.get(state, 16 * 3600), state)
            if state == "ready":            # what a job queued `--after ekos-night:ready` starts from
                job.milestone("ready: Ekos has the camera cold", name="ready", wake=False)
                keeper.recovery_is("ready")
            now = time.time()
            if state or now - kept.get("at", 0) >= 10:
                kept.update(at=now, sensor_c=rig.sensor() if state != "ended" else kept.get("sensor_c"), **more)
                records.write(NIGHT_FILE, kept)
        controls(rig.client, rig.cam, args.gain, args.offset, args.speed)
        try:
            hold(rig, clocked, note, begin, lambda: bool(ekos.ours()), lambda: ekos.stop(anyone=True))
        except SystemExit:
            if not kept.get("warmed"):      # told to end and warmed is how a good night ends, not a failure
                raise

    def between(state, **more):
        """Said while no camera is held: a fault being put right, or the end of that."""
        signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
        kept.update(state=state, at=time.time(), **more)
        records.write(NIGHT_FILE, kept)

    with activity.job("Camera on Ekos", steps=["cooling", "held cold, Ekos open", "warming"]) as job:
        again_after_fault(lambda: hold_it(job), between, lambda fault: keeper.mend(fault, clocked), driver_back)


def look():
    client, _ = open_camera(connect=False)
    cam = next((d for d in client.devices() if client.get(d, "CCD_TEMPERATURE")), None)
    if cam is None:
        print("No cooled camera is connected on INDI; connecting one would start its cooler, so it is left. Drivers: "
              + ", ".join(client.devices()))
    for (device, name), prop in sorted(client.props.items()):
        if device == cam:
            print(f"{name} ({prop['state']}): " + ", ".join(f"{k}={v}" for k, v in prop["items"].items()))
    client.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("look", "night", "night-end", "bench", "handover", "replug", "memory"))
    ap.add_argument("--hold", type=float, default=120, help="minutes of frames, cold (default 120)")
    ap.add_argument("--exposure", type=float, default=60)
    ap.add_argument("--gain", type=int, default=800)
    ap.add_argument("--offset", type=int, default=50)
    ap.add_argument("--speed", type=int, default=3, help="readout speed: the 183M's darks are at 3")
    ap.add_argument("--uncooled", action="store_true",
                    help="night: the cooler left off and the sensor at whatever it is (a cooler that gives nothing, 1 January 2027)")
    ap.add_argument("--target", type=float, default=TEC_LOWEST)
    ap.add_argument("--wait", type=float, default=5, help="replug: minutes to wait for the lead; handover: with Ekos open")
    ap.add_argument("--settle", type=float, default=0, help="bench: start the cooler half a degree below the sensor and "
                    "hold it there this many seconds before the ramp")
    ap.add_argument("--ekos", action="store_true", help="bench: every frame of the hold asked of Ekos Capture, none by us")
    ap.add_argument("--cure", action="store_true", help="memory: one warm start with 10 %% power kept, on a driver that lets it go "
                    "by itself (2.17 on); no USB power cut")
    ap.add_argument("--kept", type=float, default=MEMORY_WOUND, help="memory --cure: per cent of power to be holding when it is "
                    "switched off (default 10; 30 takes it to about 0 to -5 °C)")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.target < TEC_LOWEST:
        ap.error(f"never below {TEC_LOWEST:g} °C")
    if args.command == "memory" and args.dry_run:
        print(f"Starts of the cooler, about 35 min, nobody needed: never aimed more than {MEMORY_DEPTH_C:g} °C below the room, no "
              f"frames, nothing moves. Shut off, and the fault kept, {MEMORY_DIP_C:g} °C below what the sensor is due, at a fall of "
              f"{MEMORY_FALL_C:g} °C in {MEMORY_FALL_S:g} s, or with a reading missing {MEMORY_UNREAD_S:g} s. The camera's USB power is "
              "cut once. A kept fault refuses it: ./ty keeper clear first.")
        if args.cure:
            deep = args.kept > MEMORY_WOUND
            print(f"With --cure: about {45 if deep else 15} min, two starts and no USB power cut: wound to {args.kept:g} %, off "
                  f"{3 if deep else 1} min, asked for 1 °C below the sensor."
                  + (f" At most {MEMORY_DEEP_C:g} °C below the room and never under {TEC_LOWEST:g} °C." if deep else ""))
    elif args.command == "memory":
        memory(args)
    elif args.dry_run and args.command.startswith("night"):
        print(f"Cool to {args.target:g} °C at {SLOPE:g} °C a minute, open Ekos on the camera and hold both until night-end or the "
              "night's end; then a slow warm-up. Nothing moves.")
    elif args.dry_run:
        print(f"Cap on. Cool to {args.target:g} °C at {SLOPE:g} °C a minute, {args.hold:g} min of {args.exposure:g} s "
              f"frames at gain {args.gain}, offset {args.offset}, {'all taken by Ekos' if args.ekos else 'Ekos opened and closed half way'}, then a slow "
              f"warm-up: about {(args.hold + 60) / 60:.1f} h. Nothing moves; three frames are kept.")
    elif args.command == "look":
        look()
    elif args.command == "night":
        night(args)
    elif args.command == "night-end":
        # Waited for: what follows it at the night's end tells the person whether the camera is warm.
        asked = time.time()
        print("closing Ekos and warming the camera: about 30 minutes", flush=True)
        if not end_night(wait=3600):
            print("no night's hold is running")
        elif not (night_ended(asked) or {}).get("warmed"):
            sys.exit("the camera is NOT known to be warm: ./ty indicam look")
    elif args.command == "bench":
        bench(args)
    elif args.command == "handover":
        handover(args)
    else:
        replug(args)


if __name__ == "__main__":
    main()
