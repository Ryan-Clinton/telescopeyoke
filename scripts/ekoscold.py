#!/usr/bin/env python3
"""A list run by Ekos's Scheduler on the cooled camera indoors, cap on (C9 in docs/development/ekos-sky-test.md).

  ./ty ekoscold sim                 the same run on INDI's pretend camera and wheel, in a network of its own
  ./ty ekoscold bench --dry-run     what the run on the real camera would do, and how long
  ./ty ekoscold bench               on the 183M and the filter wheel, after C7 and C8
  ./ty ekoscold starts --times 3    the cooler started again and again as a night starts it, each second kept; --exposing: while it
                                    takes pictures; --at-once: asked for before the camera's first reading, as Ekos may.
                                    A few minutes each, never far below the room (cooler-plunge.md)
  ./ty ekoscold hand                the filter wheel's driver with someone beside it, told aloud what to do (INDI asks for a person)
  ./ty ekoscold look FOLDER         a run's pictures opened again: whole, no two alike, and the good ones after each loss

The camera is cooled once, by INDI's own ramp (indicam.py), and a list with two filters is run twice:
  installed   by the KStars in use. The camera is disconnected in INDI, then its USB power is cut and given back; our own watch
              gives Ekos the list again. Then `ekosscheduler.py stop`, a new session, and `clear`.
  changed     by the KStars changed to connect a lost device itself (--changed), our watch left out: the same two losses.
After each loss the cooler may be off: the sensor is cooled again by the same ramp while Ekos goes on, and the frames taken warm are
turned down and taken again. At the end it is warmed slowly before KStars is closed. Every reading is kept in cache/ekoscold/.

KStars's profile here holds the camera and the wheel and no mount, so nothing in it can move the telescope, and the targets are
only names: no slew, focus, centring or guiding. Bench needs the camera's INDI service and no keeper:
    ./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera
"""
import argparse
import contextlib
import itertools
import json
import math
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path

import altair
import config
import ekos
import ekoscapture
import ekosmount
import ekospolar
import ekosscheduler as es
import indi
import indicam
import kstarsdev
import records
from interface import Refusal

PROFILE = "TY indoors"
KINDS = ("installed", "changed")
LOSSES = ("INDI", "power")              # disconnected in INDI; its USB power cut
COLD_C = 1.0                            # a frame this close to the target counts
UNSAID_S = 40                           # the driver has not said the camera is gone: disconnected by us, before the guard's 60 s
LONGEST_AWAY_S = 600                    # not back after this: the run ends
# INDI's names of the camera (KStars's label) and the wheel, and the wheel's program.
REAL = {"camera": "Altair", "wheel": "SX Wheel", "program": "indi_sx_wheel"}
PRETEND = {"camera": "CCD Simulator", "wheel": "Filter Simulator", "program": "indi_simulator_wheel"}


def here():
    return config.DATA / "cache" / "ekoscold"


def sim_home(kinds):
    """One KStars alone has a home of its own, so the two can run side by side."""
    return config.DATA / "cache" / "-".join(["ekoscold-sim", *(kinds if len(kinds) == 1 else [])])


# --- KStars -------------------------------------------------------------------

def set_profile(book, label, camera, wheel, name=PROFILE, focuser="--"):
    """The profile in KStars's database (KStars closed): the camera, the wheel (or "--"), no mount, and no focuser unless named."""
    with contextlib.closing(sqlite3.connect(book)) as db, db:
        for (old,) in db.execute("select id from profile where name=?", (name,)).fetchall():
            db.execute("delete from opticaltrainsettings where opticaltrain in (select id from opticaltrains where profile=?)", (old,))
            for table, column in (("driver", "profile"), ("opticaltrains", "profile"), ("profilesettings", "profile"), ("profile", "id")):
                db.execute(f"delete from {table} where {column}=?", (old,))
        profile = db.execute("insert into profile (name, host, port, autoconnect, guidertype, indihub, portselector, driversource) "
                             "values (?, 'localhost', ?, 1, 0, 0, 0, 'system')", (name, indicam.PORT)).lastrowid
        for device, role in ((label, "CCD"), (wheel, "Filter"), (focuser, "Focuser")):
            if device != "--":
                db.execute("insert into driver (label, role, profile) values (?, ?, ?)", (device, role, profile))
        train = db.execute("insert into opticaltrains (profile, name, mount, dustcap, lightbox, scope, reducer, rotator, focuser, "
                           "filterwheel, camera, guider) values (?, 'Primary', '--', '--', '--', 'Sample Guide 300@F/6.0', 1.0, '--', "
                           "?, ?, ?, '--')", (profile, focuser, wheel, camera)).lastrowid
        db.execute("insert into profilesettings (profile, settings) values (?, ?)",
                   (profile, json.dumps({str(n): train for n in range(7)}).encode()))


def prepare(home, label, camera, wheel):
    """KStars's own home for this, apart from the one a person uses."""
    inside = home / ".var/app" / ekos.APP
    stars = Path(".var/app") / ekos.APP / "data/kstars/astrometry"
    (home / stars).mkdir(parents=True, exist_ok=True)
    for kept in (ekospolar.HOME / stars).glob("index-*.fits"):     # not used here, but fetched where missing
        if not (home / stars / kept.name).exists():
            os.link(kept, home / stars / kept.name)
    ekospolar.prepare(config.example()["site"], home)
    ekos.keep_drivers(inside / "config/kstarsrc")
    with open(inside / "config/kstarsrc", "a", encoding="utf-8") as kept:
        kept.write(es.settings())
    book = inside / "data/kstars/userdb.sqlite"
    if not book.exists():
        made = ekospolar.HOME / ".var/app" / ekos.APP / "data/kstars/userdb.sqlite"
        if not made.exists():
            raise Refusal("INVALID_REQUEST", "the pretend KStars has no profile yet: ./ty ekoscapture sim makes it, then this again")
        shutil.copyfile(made, book)
    set_profile(book, label, camera, wheel)


class Kstars:
    """The installed KStars or the changed one, on our profile; closed as ekospolar.Kstars is."""

    def __init__(self, kind, home, say):
        # As ekospolar.sealed gives it: a home of its own, and Flatpak's programs from the person's.
        env = {k: v for k, v in os.environ.items() if not k.startswith("XDG_") or k == "XDG_RUNTIME_DIR"}
        env.setdefault("FLATPAK_USER_DIR", str(Path.home() / ".local/share/flatpak"))
        env["HOME"] = str(home)
        command = (ekosmount.kstars(home, sim=True) if kind == "changed" else
                   ["flatpak", "run", "--no-documents-portal", "--env=QT_QPA_PLATFORM=offscreen", "--nosocket=pulseaudio",
                    "--nodevice=all", f"--filesystem={home}", ekos.APP])
        if kind == "changed":           # the list and its frames are outside its home
            command.insert(command.index("build") + 1, f"--filesystem={config.DATA}")
        else:
            command.insert(-1, f"--filesystem={config.DATA}")
        ekospolar.keep_log(home)
        with open(home / "kstars.log", "w") as log:
            self.kstars = subprocess.Popen(command, stdout=log, stderr=log, env=env, cwd=home)
        try:
            ekos.open_ekos(self.kstars)
            ekos.connect(PROFILE)
            ekoscapture.until(lambda: ekos.get("Ekos", "indiStatus") == 2, 90, "Ekos to have the camera and the wheel")
            ekoscapture.until(lambda: ekos.get("Ekos", "ekosStatus") == 2, 60, "Ekos to be ready")
        except BaseException:
            self.close()
            raise
        say(f"the {kind} KStars is open on the camera and the wheel")

    def close(self):
        ekospolar.Kstars.close(self)


# --- the camera ---------------------------------------------------------------

class Rig:
    """The camera on our INDI server, watched and cooled by us, whoever asks for its frames."""
    cooled = True       # False: the cooler left off, nothing waited for (indicam.py night --uncooled)
    cards = True        # its frames say their readout speed and set temperature: the Altair driver from 2.14 on

    def __init__(self, names, target, say, stop_driver=None, at_once=False):
        self.names, self.target, self.say, self.kept = names, target, say, []
        self.client, self.cam = indicam.open_at_once(names["camera"]) if at_once else indicam.open_camera()
        self.guard = indicam.Guard(self.client, self.cam, stop_driver=stop_driver)
        self.looked, self.start = 0.0, 0.0 if at_once else indicam.temperature(self.client, self.cam)      # 0: one_start has it

    def connected(self):
        return self.client.get(self.cam, "CONNECTION", "CONNECT") == "On"

    def sensor(self):
        said = self.client.get(self.cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE")
        return None if said is None else float(said)

    def speed(self):
        return indicam.readout_speed(self.client, self.cam)

    def note(self, *_):
        self.kept.append((round(time.time(), 1), self.connected(), self.sensor(), indicam.power(self.client, self.cam)))

    def look(self):
        self.client.pump(0.3)
        self.guard()
        if time.monotonic() - self.looked >= 5:
            self.looked = time.monotonic()
            self.note()

    def cool(self):
        """To the target by INDI's own ramp, from wherever the sensor is; the camera connected first if nothing has it."""
        if not self.connected():
            indicam.join(self.client, self.cam)
        self.client.wait_for(self.cam, "CCD_TEMPERATURE", 20)       # they come a moment after the connection
        indicam.first_reading(self.client, self.cam)
        if not self.cooled:
            self.client.set(self.cam, "CCD_COOLER", COOLER_OFF="On")
            return
        self.client.set(self.cam, "CCD_TEMP_RAMP", RAMP_SLOPE=indicam.SLOPE, RAMP_THRESHOLD=0.2)
        began, was = time.monotonic(), indicam.temperature(self.client, self.cam)
        indicam.go(self.client, self.cam, self.target, self.say, self.note, guard=self.guard)
        self.say(f"at {self.target:g} °C, from {was:.1f}, after {(time.monotonic() - began) / 60:.0f} min")

    def disconnect(self):
        self.client.set(self.cam, "CONNECTION", DISCONNECT="On")

    def warm(self):
        if not self.cooled:
            self.client.set(self.cam, "CCD_COOLER", COOLER_OFF="On")
            return {"reached": True, "cooler_off": True}
        return indicam.warm(self.client, self.cam, self.start, self.say, ramped=True, guard=self.guard)

    def cut_power(self):
        """The camera's USB power cut and given back while we go on watching; the thread that does it."""
        import usbpower

        def cut():
            try:
                usbpower.cycle(say=self.say)
            except Exception as problem:        # noqa: BLE001 - said, and the camera then stays away
                self.say(f"its USB power could not be cut: {problem}")
        thread = threading.Thread(target=cut)
        thread.start()
        return thread

    def fifo(self):
        import myfp2
        return myfp2.here() / "indi.fifo"

    def wheel(self, action):
        with open(self.fifo(), "w") as pipe:
            pipe.write(f"{action} {self.names['program']}\n")

    def wheel_again(self, filters):
        """The wheel's driver started again. The camera's socket on the hub carries the wheel too, and INDI's SX driver goes on writing
        to the wheel that went: no filter could be changed for 24 minutes, until this (30 December 2026)."""
        for action in ("stop", "start"):
            self.wheel(action)
            self.client.pump(3)
        self.name_filters(filters)
        self.say("the wheel's driver started again: the wheel lost its power with the camera")

    def wheel_back(self):
        """Who connected the wheel again after its driver said it was gone: Ekos, or we now."""
        wheel, by = self.names["wheel"], "Ekos"
        for _ in range(4):
            if self.client.get(wheel, "CONNECTION", "CONNECT") == "On":
                break
            by = "us"
            self.client.set(wheel, "CONNECTION", CONNECT="On")
            ends = time.monotonic() + 15
            while time.monotonic() < ends and self.client.get(wheel, "CONNECTION", "CONNECT") != "On":
                self.look()
        else:
            by = "nobody"
        self.say(f"the wheel was connected again by {by}")
        return by

    def name_filters(self, filters):
        """The wheel connected, and told what its places hold: Ekos asks for a filter by name."""
        wheel = self.names["wheel"]
        self.client.wait_for(wheel, "CONNECTION", 20)
        self.client.connect(wheel)
        places = self.client.wait_for(wheel, "FILTER_NAME", 20)["items"]
        said = {f"FILTER_SLOT_NAME_{n}": name or str(n) for n, name in enumerate(filters, 1)}
        self.client.set(wheel, "FILTER_NAME", **{place: name for place, name in said.items() if place in places})


class PretendRig(Rig):
    """INDI's pretend camera. A power cut takes the device away from INDI and brings it back unconnected, its cooler off, as the real
    driver does (2.12)."""
    cards = False

    def fifo(self):
        return Path(os.environ["HOME"]) / "indi.fifo"         # the seal's own home

    def name_filters(self, filters):
        self.client.wait_for(self.names["wheel"], "CONNECTION", 20)
        self.client.connect(self.names["wheel"])        # it has names of its own

    def cut_power(self):
        def cut():
            for action, wait in (("stop", 8), ("start", 0)):
                with open(self.fifo(), "w") as pipe:
                    pipe.write(f"{action} indi_simulator_ccd\n")
                time.sleep(wait)
        thread = threading.Thread(target=cut)
        thread.start()
        return thread


# --- the run --------------------------------------------------------------------

class Losses:
    """The camera lost each way in turn while Ekos works, then connected again by whoever does that, and cooled again by us."""

    def __init__(self, rig, target, clock=time.monotonic, bands=()):
        self.rig, self.target, self.clock, self.bands, self.all = rig, target, clock, bands, []

    def __call__(self, night):
        self.rig.look()
        now = self.clock()
        lost = self.all[-1] if self.all and "cold" not in self.all[-1] else None
        if lost is None:
            good = sum(n for n, _ in night.tally(self.target).values())
            if len(self.all) < len(LOSSES) and good >= 2 * (len(self.all) + 1):
                self.lose(LOSSES[len(self.all)], now)
                self.all[-1]["stalls"] = night.stalls
        elif "gone" not in lost:
            if not self.rig.connected():
                lost["gone"] = now
            elif now - lost["at"] > UNSAID_S:
                self.rig.say(f"INDI's driver has not said in {UNSAID_S} s that the camera is gone: disconnected by us")
                lost.update(unsaid=True, gone=now)
                self.rig.disconnect()
        elif "back" not in lost:
            if self.rig.connected():
                lost.update(back=now, back_at=time.time(), by="our watch" if night.stalls > lost["stalls"] else "KStars itself")
                self.rig.say(f"the camera is connected again, {now - lost['gone']:.0f} s after")
                if lost["how"] == "power" and self.bands is not None:
                    self.rig.wheel_again(self.bands)
                self.rig.cool()
                if lost["how"] == "power" and self.bands is None:       # a mended driver of the wheel's: Ekos had the ramp's time for it
                    lost["wheel_by"] = self.rig.wheel_back()
                lost["cold"] = True
                night.moved = time.monotonic()      # nobody looked for frames while it cooled
            elif now - lost["gone"] > LONGEST_AWAY_S:
                raise es.Lost

    def lose(self, how, now):
        self.rig.say("the camera is disconnected in INDI" if how == "INDI" else "the camera's USB power is cut")
        lost = {"how": how, "at": now}
        self.all.append(lost)
        if how == "INDI":
            self.rig.disconnect()
            lost["gone"] = now
        else:
            lost["thread"] = self.rig.cut_power()

    def close(self):
        for lost in self.all:
            if lost.get("thread"):
                lost["thread"].join()


def judging(rig, say, bits):
    """A frame is good when the sensor was at its target and set to it (a frame begun in the ramp's last step matches no dark): with the
    cap on there is nothing else to judge. `bits`: each file's depth, gain, offset, binning, start, the readout speed INDI says as it is
    judged and the one the file says: a camera connected again comes back with its driver's own (29 December 2026: gain 100 where 800
    was asked)."""
    def of(name):
        def judge(path, header, pixels):
            at, bits[path] = header.get("CCD-TEMP"), (
                *(header.get(key) for key in ("BITPIX", "GAIN", "OFFSET", "XBINNING", "DATE-OBS")), rig.speed(), header.get("READSPD"))
            aim = header.get("SET-TEMP")
            good = (at is not None and abs(float(at) - rig.target) <= COLD_C
                    and (not rig.cards or aim is not None and abs(float(aim) - rig.target) < 0.05))
            say(f"  {name}: {path.name}, {header.get('FILTER')}, sensor {at} °C{f', set to {aim}' if rig.cards else ''}{'' if good else ': turned down'}")
            return good
        return judge
    return of


def agrees(night):
    """Whether night.json and the files say the same: every file judged, none missing."""
    return all({p.name for p in ekoscapture.frames(night.frames(job))} == set(night.judged.get(job["name"], {})) for job in night.jobs)


def pictures(paths, pretend=False):
    """What is wrong with these files as pictures, [] when nothing: each opened whole and of one size, not all one value, not full,
    and no two with the same pixels, as a camera handing over its last picture again would give. Not that last one of the `pretend`
    camera: its noise begins the same sequence again each time its driver starts (30 December 2026)."""
    import hashlib

    import numpy as np
    from astropy.io import fits
    wrong, sizes, seen = [], set(), {}
    for path in paths:
        try:
            pixels = np.asarray(fits.getdata(path))
        except (OSError, TypeError, ValueError) as why:
            wrong.append(f"{path.name}: not read ({why})")
            continue
        sizes.add(pixels.shape)
        if pixels.min() == pixels.max():
            wrong.append(f"{path.name}: every pixel is {pixels.min()}")
        elif np.median(pixels) >= 65000:
            wrong.append(f"{path.name}: full")
        same = seen.setdefault(hashlib.sha256(pixels.tobytes()).digest(), path)
        if same is not path and not pretend:
            wrong.append(f"{path.name}: the same picture as {same.name}")
    return wrong + ([f"sizes {sorted(sizes)}"] if len(sizes) > 1 else [])


def good_ones(folder):
    """The files a list's night.json counts as good."""
    judged = records.read(folder / "night.json", empty={}).get("judged", {})
    good = {(target, name) for target, files in judged.items() for name, (_, ok) in files.items() if ok}
    return [p for p in ekoscapture.frames(folder) if (p.parent.name, p.name) in good]


def look(folder, say=print):
    """The good pictures of a run that has ended, from what it kept. [what is wrong]."""
    from datetime import datetime, timezone

    from astropy.io import fits
    sensor = json.loads((folder / "record.json").read_text())["sensor"]
    lost = [now[0] for was, now in zip(sensor, sensor[1:], strict=False) if was[1] and not now[1]]
    wrong, every = [], []
    for book in sorted(folder.rglob("night.json")):
        good, name = good_ones(book.parent), book.parent.relative_to(folder)
        wrong += [f"{name}: {what}" for what in pictures(good)] + ([] if good else [f"{name}: no good picture"])
        every += [datetime.fromisoformat(fits.getheader(p)["DATE-OBS"]).replace(tzinfo=timezone.utc).timestamp() for p in good]
        say(f"{name}: {len(good)} good pictures")
    for at, until in zip(lost, [*lost[1:], float("inf")], strict=True):
        when, came = time.strftime("%H:%M:%S", time.gmtime(at)), sum(at < t < until for t in every)
        say(f"after the loss of {when}, before the next: {came}")
        wrong += [] if came else [f"no good picture after the loss of {when}"]
    return wrong


def order(word, folder):
    """`ekosscheduler.py stop` or `clear`, as a person or another session gives it."""
    return subprocess.run([sys.executable, str(Path(es.__file__).resolve()), word, str(folder)], timeout=180).returncode == 0


def part(kind, rig, folder, bands, args, check):
    """One KStars and its list."""
    def frames(counts):
        return [{"filter": band, "exposure": args.exposure, "count": n, "gain": args.gain, "offset": args.offset, "speed": args.speed} for band, n in counts]
    # Close to the pole, so up at any hour; no step but the frames.
    first, second, third = ({"name": name, "ra": 38, "dec": 89, "steps": [], "frames": frames(counts)} for name, counts in
                            (("first", [(bands[0], 6), (bands[1], 3)]), ("second", [(bands[0], 4)]), ("third", [(bands[0], 4)])))
    losses, bits = Losses(rig, first, bands=None if args.wheel_driver else bands), {}

    def session(jobs, folder=folder):
        return es.Night(folder, jobs, judging(rig, rig.say, bits), PROFILE, horizon=False, say=rig.say,
                        stall=150 if kind == "installed" else 7200)

    night = session([first, second])
    try:
        got = night.run(losses, timeout=args.longest * 3600)
    except es.Lost:
        got = None
    finally:
        losses.close()
    for how in LOSSES:
        lost = next((one for one in losses.all if one["how"] == how), {})
        after = [p for p in good_ones(folder) if p.stat().st_mtime > lost.get("back_at", 1e12)]     # those taken warm are no proof
        what = f"{kind}, {'disconnected in INDI' if how == 'INDI' else 'its power cut'}"
        if how == "power":
            check(f"{what}: INDI's driver said the camera was gone", lost and not lost.get("unsaid"))
        check(f"{what}: connected again, cold again, and good frames came", lost.get("cold") and after,
              f"by {lost['by']} in {lost['back'] - lost['gone']:.0f} s, {len(after)} frames" if "back" in lost else "not back" if lost else "not come to")
    if got is None:
        return
    if kind == "changed":
        check("changed: our watch never gave the list again", not night.stalls, f"{night.stalls} times")
    check(f"{kind}: every count met", not any(night.owed(job) for job in night.jobs), got)
    check(f"{kind}: night.json and the files agree", agrees(night))
    if kind == "installed":         # a list of its own: the other can be over by the time the camera is cold again
        stopped(rig, lambda jobs: session(jobs, folder / "stop"), third, folder / "stop", args, check)
    check(f"{kind}: every frame in 16 bits, after the losses too", {b[0] for b in bits.values()} == {16},
          sorted({str(b[0]) for b in bits.values()}))
    check(f"{kind}: every frame unbinned, and no two of one exposure",
          {b[3] for b in bits.values()} == {1} and len({b[4] for b in bits.values()}) == len(bits), f"{len(bits)} frames")
    spoiled = pictures(good_ones(folder), args.command == "sim")
    check(f"{kind}: every good frame is a whole picture of its own", not spoiled, "; ".join(spoiled))
    check(f"{kind}: every file on disk was looked at", set(bits) == set(ekoscapture.frames(folder)))
    if args.command == "bench":     # the pretend camera has no such controls: its frames say 90, whatever is asked
        check(f"{kind}: every frame at the gain and offset asked, after the losses too",
              {b[1:3] for b in bits.values()} == {(args.gain, args.offset)}, sorted({f"{b[1]} and {b[2]}" for b in bits.values()}))
        check(f"{kind}: the readout speed asked, by the driver and by every file, after the losses too",
              {b[5:] for b in bits.values()} == {(args.speed, args.speed)}, sorted({f"{b[5]} and {b[6]}" for b in bits.values()}))


def stopped(rig, session, target, folder, args, check):
    """A list stopped by command part way, asked for again by a new session, then let go on by `clear`."""
    did = []

    def meanwhile(night):
        rig.look()
        if not did and any(good for good, _ in night.tally(target).values()):
            did.append(order("stop", folder))
    night = session([target])
    night.run(meanwhile, timeout=1800)
    had, end = len(ekoscapture.frames(night.frames(target))), time.monotonic() + args.exposure + 30
    while time.monotonic() < end:
        rig.look()
    again = session(None)
    again.run(lambda _: rig.look(), timeout=120)
    now = len(ekoscapture.frames(night.frames(target)))
    check("stopped by command: no frame came, nor by a new session", did == [True] and now == had and again.owed(target)
          and again.stopped() and es.status() in (es.IDLE, es.ABORTED), f"{had} frames, then {now}; {again.stopped()}")
    cleared = order("clear", folder)
    night = session(None)
    night.run(lambda _: rig.look(), timeout=1800)
    check("cleared by command, it went on to its count", cleared and not night.owed(target) and agrees(night), night.tally(target))


def fastest(kept):
    """(fall, rise): the most °C the sensor changed within a minute, the camera connected all through it."""
    fall = rise = 0.0
    for n, (at, on, now, _) in enumerate(kept):
        for then, was_on, was, _ in reversed(kept[:n]):
            if at - then > 60 or not (on and was_on) or None in (now, was):
                break
            fall, rise = max(fall, was - now), max(rise, now - was)
    return round(fall, 1), round(rise, 1)


def run(rig, home, bands, args, say):
    """The whole of it: [what went wrong]."""
    wrong, results, began = [], [], time.monotonic()
    out = here() / (time.strftime("%Y%m%d-%H%M%S") + ("-sim-" + "-".join(args.kstars) if args.command == "sim" else ""))
    out.mkdir(parents=True, exist_ok=True)

    def keep():
        records.write(out / "record.json", {"camera": rig.cam, "target_c": rig.target, "start_c": rig.start, "checks": results,
                                            "sensor": rig.kept, "driver_said": indicam.told(rig.client)[-200:]}, stamp=True)

    def check(what, ok, detail=""):
        results.append([what, bool(ok), str(detail)])
        if not ok:
            wrong.append(what)
        say(f"{'ok  ' if ok else 'FAIL'} {what}{f': {detail}' if detail != '' else ''}")
        keep()

    kstars = None
    rig.wheel("start")
    try:
        rig.name_filters(bands)
        prepare(home, rig.names["camera"], rig.cam, rig.names["wheel"])
        indicam.controls(rig.client, rig.cam, args.gain, args.offset, args.speed)
        first = indicam.frame(rig.client, rig.cam, 1.0, rig.guard)
        if "error" in first:
            raise Refusal("CAMERA_NOT_CONNECTED", f"no first frame: {first['error']}")
        if rig.cards and "READSPD" not in first["header"]:
            raise Refusal("CAMERA_NOT_CONNECTED", "this camera driver's frames do not say their readout speed, so no dark can be matched "
                                                  "to them: it needs the Altair driver 2.14 (docs/development/offering-to-indi.md)")
        if first["level"] > 0.2 * indicam.WHITE:
            raise Refusal("INVALID_REQUEST", "that frame is bright: this needs the cap on")
        for kind in args.kstars:
            rig.cool()
            kstars = Kstars(kind, home, say)
            part(kind, rig, out / kind, bands, args, check)
            if kind != args.kstars[-1]:
                kstars.close()
                kstars = None
                rig.look()
                say(f"KStars closed: the camera is {'still connected' if rig.connected() else 'disconnected'}")
    finally:
        # Warmed before KStars is closed, as closing it can disconnect the camera.
        try:
            if kstars:
                with contextlib.suppress(RuntimeError, TimeoutError, subprocess.TimeoutExpired):
                    es.stop()
            warmed = rig.warm()
            if rig.kept and rig.connected():        # else it was never cooled, or the guard has shut it off
                check("warmed slowly, the cooler off", warmed and warmed["reached"] and warmed["cooler_off"],
                      f"{warmed['minutes']} min" if warmed else "")
            fall, rise = fastest(rig.kept)
            # The whole run, its starts included; go() holds the rest of each ramp to indicam.FASTEST.
            check(f"never more than {indicam.FASTEST_AT_START:g} °C colder within a minute", fall <= indicam.FASTEST_AT_START, f"{fall} °C")
            say(f"the most it warmed within a minute, the losses included: {rise} °C")
        finally:
            if kstars:
                kstars.close()
            rig.wheel("stop")
            keep()
            rig.client.close()
    say(f"{(time.monotonic() - began) / 60:.0f} minutes; kept in {out}")
    return wrong


def let_go(client, camera):
    """The camera closed in INDI, its cooler off, before its USB power is cut."""
    if client.get(camera, "CONNECTION", "CONNECT") == "On":
        client.set(camera, "CCD_COOLER", COOLER_OFF="On")
        client.set(camera, "CONNECTION", DISCONNECT="On")
        client.wait(lambda: client.get(camera, "CONNECTION", "CONNECT") == "Off", 20, f"{camera} to be disconnected")


def fresh(maker, say, cycle=None):
    """The camera closed, its USB power cut and given back, before it is opened, so it begins as a camera just plugged in. No
    protection from a plunge: starts after a USB power cut plunged too, where the cooler had last been cut off cold
    (docs/development/cooler-plunge.md)."""
    import usbpower
    indicam.no_fault("its USB power is not cut and it is not connected")
    client = indi.Indi("127.0.0.1", indicam.PORT)
    try:
        found = [d for d in client.devices() if d.startswith(maker + " ")]
        if len(found) != 1:
            raise Refusal("CAMERA_NOT_CONNECTED", f"{len(found)} {maker} cameras on the INDI service: "
                                                  "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")
        name = found[0]
        let_go(client, name)
        if not (cycle or usbpower.cycle)(say=say)["back"]:
            raise Refusal("CAMERA_NOT_CONNECTED", "the camera did not come back on USB after its power was cut")
        client.pump(12)             # the driver sees it go and come back
        client.wait_for(name, "CONNECTION", 30)
    finally:
        client.close()


START_LIMIT_S = 300.0       # a start that has given no target by then has not cooled: the driver's own limit is 600
RAMP_SEEN_S = 75.0          # and watched this long after it, over one step of the ramp


def heated(rig, minutes, clock=time.monotonic):
    """The sensor made warmer than it settles before a start, as it was at the one that never cooled (30 December 2026, 16:48): pictures
    one after another with the cooler off. {"from_c", "to_c", "minutes"}."""
    client, cam, ends = rig.client, rig.cam, clock() + minutes * 60
    client.wait(lambda: rig.sensor() is not None, 30, "the sensor's temperature")
    first = rig.sensor()
    while clock() < ends:
        if (client.props.get((cam, "CCD_EXPOSURE")) or {}).get("state") != "Busy":
            client.set(cam, "CCD_EXPOSURE", CCD_EXPOSURE_VALUE=0.1)
        client.pump(0.5)
        rig.guard()
    client.set(cam, "CCD_ABORT_EXPOSURE", ABORT="On")
    rig.say(f"pictures for {minutes:g} min with the cooler off: the sensor from {first} to {rig.sensor()} °C")
    return {"from_c": first, "to_c": rig.sensor(), "minutes": minutes}


def one_start(rig, exposing=0, clock=time.monotonic):
    """The camera connected and its target asked for at once, as Ekos does, then every half second kept until its ramp has been
    seen or START_LIMIT_S is up. The driver gives the target once the kept power is gone, and says so."""
    client, cam, began, rows, said = rig.client, rig.cam, clock(), [], []
    heard, given, step = len(client.messages), None, None
    unread = rig.sensor() == 0          # what the camera says until its first real reading
    client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=indicam.SLOPE, RAMP_THRESHOLD=0.2)
    indicam.aim(client, cam, rig.target)
    while clock() - began < (START_LIMIT_S if given is None else given + RAMP_SEEN_S):
        exposure = client.props.get((cam, "CCD_EXPOSURE")) or {}
        if exposing and exposure.get("state") != "Busy":
            client.set(cam, "CCD_EXPOSURE", CCD_EXPOSURE_VALUE=exposing)
        client.pump(0.5)
        rig.guard()
        at = round(clock() - began, 1)
        for line in indicam.told(client, heard):
            said.append((at, line))
            rig.say(f"  {at:.0f} s, driver: {line}")
            if given is None and (told := re.search(r"Set CCD temperature to (-?[\d.]+)", line)):
                given, step = at, float(told[1])
        heard = len(client.messages)
        rows.append((at, rig.sensor(), (client.props.get((cam, "CCD_TEMPERATURE")) or {}).get("state"),
                     client.get(cam, "CCD_COOLER", "COOLER_ON"), indicam.power(client, cam)))
        if not rig.start:       # opened at once: where the warm-up at the end goes back to
            rig.start = rig.sensor() or 0.0
    if exposing:
        client.set(cam, "CCD_ABORT_EXPOSURE", ABORT="On")
    known = [(at, now) for at, now, *_ in itertools.dropwhile(lambda row: not row[1], rows) if now is not None]
    begun = known[0][0] if known else math.inf
    # the reading its first target was given from: the last one before it
    given_from = next((now for at, now in reversed(known) if given is not None and at <= given), None)
    fall = max((was - now for n, (at, now) in enumerate(known) for then, was in known[:n] if at - then <= 60), default=0.0)
    return {"exposing_s": exposing, "given_after_s": given, "first_c": known[0][1] if known else None,
            "lowest_c": min((now for _, now in known), default=None), "fastest_fall_c_min": round(fall, 1),
            "cooled": given is not None and rows[-1][2:4] == ("Busy", "On"), "asked_unread": unread,
            "read_after_s": known[0][0] if known else None, "first_target_c": step, "given_from_c": given_from,
            "sent_unread": (given is not None and given < begun) or any(at < begun and used for at, *_, used in rows),
            "driver_said": said, "rows": rows}


STEP_BELOW_C = 3.0          # a first target further below the sensor than this is no gentle start: the ramp's step is 1, a reading jumps 1.3


def at_once_wrong(got):
    """Why a start asked for before the camera's first reading does not show what it should; "" when it does."""
    if not got["asked_unread"]:
        return "the camera had given a reading before it was asked: not shown"
    if got["sent_unread"]:
        return "the cooler was used, or a target given, before the first reading"
    if got["first_target_c"] is None or got["given_from_c"] is None:
        return "no target was given"
    if got["first_target_c"] < got["given_from_c"] - STEP_BELOW_C:
        return f"its first target was {got['first_target_c']} °C with the sensor at {got['given_from_c']}"
    return ""


def starts(args):
    """Start after start on the real camera, its USB power cut before each. [what went wrong]."""
    import activity
    import keeper
    if keeper.running() or ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the keeper or KStars has the camera: close it first")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    out, kept, wrong = here() / (time.strftime("%Y%m%d-%H%M%S") + "-starts"), [], []
    mine = ekos.only_one()
    try:
        with activity.job("ekoscold starts", steps=[f"start {n}" for n in range(1, args.times + 1)]) as job:
            def say(line):
                indicam.clocked(line)
                job.reading(str(line))
            for n in range(1, args.times + 1):
                fresh(REAL["camera"], say)
                rig = Rig(REAL, args.target, say, at_once=args.at_once)
                try:
                    if not indicam.watched():
                        raise Refusal("CAMERA_NOT_CONNECTED", "the camera's INDI service is not watching its cooler")
                    before = {"heated": heated(rig, args.heat)} if args.heat else {}
                    got = {**before, **one_start(rig, args.exposure if args.exposing else 0)}
                finally:
                    heard = len(rig.client.messages)
                    warmed = rig.warm() or {}
                    for line in (ended := indicam.told(rig.client, heard)):
                        say(f"  at the end, driver: {line}")
                    rig.client.close()
                kept.append({"driver": rig.client.get(rig.cam, "DRIVER_INFO", "DRIVER_VERSION"), **got,
                             "most_power": max((row[4] or 0 for row in got["rows"]), default=0),
                             "cooler_off": bool(warmed.get("cooler_off")), "driver_said_at_end": ended})
                records.write(out / "record.json", {"camera": rig.cam, "target_c": args.target, "starts": kept}, stamp=True)
                late = at_once_wrong(got) if args.at_once else ""
                good = got["cooled"] and got["fastest_fall_c_min"] <= indicam.FASTEST_AT_START and not late and kept[-1]["cooler_off"]
                if args.at_once:
                    say(f"first reading {got['read_after_s']} s after it was asked; first target {got['first_target_c']} °C "
                        f"from {got['given_from_c']} °C{': ' + late if late else ''}")
                say(f"{'ok  ' if good else 'FAIL'} start {n}, driver {kept[-1]['driver']}: from {got['first_c']} °C, target given after "
                    f"{got['given_after_s']} s, lowest {got['lowest_c']} °C, at most {got['fastest_fall_c_min']} °C in a minute, "
                    f"at most {kept[-1]['most_power']:.1f}% power, cooler {'off' if kept[-1]['cooler_off'] else 'NOT confirmed off'} at the end")
                wrong += [] if good else [f"start {n}"]
    finally:
        mine.release()
    return wrong


WHEEL_BACK_S = 60.0         # its first turn after power on, and the turn back, are within this


def wheel_cut(client, wheel, place, turning, cut, say, clock=time.monotonic):
    """The wheel sent to a place, its USB power cut there or on the way, and nothing done for it: whether its driver brings it back
    to that place by itself, or says it is gone and brings it back once connected again as Ekos would. Every change is kept."""
    began, rows, said, heard = clock(), [], [], len(client.messages)

    def seen():
        slot = client.props.get((wheel, "FILTER_SLOT")) or {}
        return client.get(wheel, "CONNECTION", "CONNECT"), client.get(wheel, "FILTER_SLOT", "FILTER_SLOT_VALUE"), slot.get("state")

    def watch(seconds, until=lambda: False):
        nonlocal heard
        ends = clock() + seconds
        while clock() < ends and not until():
            client.pump(0.25)
            at = round(clock() - began, 1)
            for line in indicam.told(client, heard):
                said.append((at, line))
                say(f"  {at:.0f} s, driver: {line}")
            heard = len(client.messages)
            if not rows or rows[-1][1:] != seen():
                rows.append((at, *seen()))

    def there():
        on, slot, state = seen()
        return on == "On" and state == "Ok" and slot is not None and float(slot) == place
    names = dict((client.props.get((wheel, "FILTER_NAME")) or {}).get("items") or {})
    client.set(wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=place)
    watch(0.5 if turning else 30, (lambda: False) if turning else there)
    before, thread = seen(), cut()
    marked, away, tries = round(clock() - began, 1), False, 0
    while thread.is_alive():
        watch(0.5)

    def noticed():
        """Said to be in place all along proves nothing: the driver has to have said something of its wheel."""
        return away or any(at >= marked and "wheel" in line.lower() for at, line in said)
    watch(WHEEL_BACK_S, lambda: seen()[0] == "Off" or (there() and noticed()))
    if seen()[0] == "Off":
        away = True
        say("  the driver says the wheel is gone: connected again, as Ekos would")
        for tries in (1, 2, 3):
            client.set(wheel, "CONNECTION", CONNECT="On")
            watch(WHEEL_BACK_S / 2, there)
            if there():
                break
    watch(5)
    after = dict((client.props.get((wheel, "FILTER_NAME")) or {}).get("items") or {})
    return {"place": place, "turning": turning, "before": before, "cut_at_s": marked, "said_gone": away, "connected_again_tries": tries, "noticed": noticed(),
            "in_place": there(), "names_kept": bool(names) and names == after, "driver_said": said, "rows": rows}


ANSWERED = re.compile(r"-> \{ (\d+), (\d+) \} (-?\d+) after (\d+) ms")        # the mended driver's own word for each answer

UNWELL = re.compile("does not answer|has no filters")


def wheel_healthy(client, wheel, say, standing=60.0, clock=time.monotonic):
    """A wheel with nothing done to it: every place both ways, then standing still, and how long it took over each answer. The driver
    gives it one second, and a healthy one that needs more would be taken for lost."""
    for name, on in (("DEBUG", {"ENABLE": "On"}), ("LOGGING_LEVEL", {"LOG_DEBUG": "On"}), ("DEBUG_LEVEL", {"DBG_DEBUG": "On"})):
        client.set(wheel, name, **on)
    heard, turns = len(client.messages), []
    top = client.limits(wheel, "FILTER_SLOT", "FILTER_SLOT_VALUE")
    for way in ("UNIDIRECTIONAL", "BIDIRECTIONAL"):
        client.set(wheel, "MOVEMENT", **{way: "On"})
        for place in (*range(1, int(top[1]) + 1), 4, 1):
            began, ends = clock(), clock() + 30
            client.set(wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=place)
            while clock() < ends:
                client.pump(0.25)
                slot = client.props.get((wheel, "FILTER_SLOT")) or {}
                if slot.get("state") == "Ok" and float(client.get(wheel, "FILTER_SLOT", "FILTER_SLOT_VALUE")) == place:
                    break
            else:
                say(f"  filter {place} not reached in 30 s, {way.lower()}")
                place = None
            turns.append({"way": way.lower(), "place": place, "took_s": round(clock() - began, 1)})
    ends = clock() + standing
    while clock() < ends:
        client.pump(1)
    client.set(wheel, "DEBUG", DISABLE="On")
    lines = client.messages[heard:]
    took = [int(found[4]) for found in map(ANSWERED.search, lines) if found]
    return {"turns": turns, "answers": len(took), "longest_answer_ms": max(took, default=None),
            "said_not_to_answer": sum(bool(UNWELL.search(line)) for line in lines),
            "good": bool(took) and all(one["place"] for one in turns) and not any(map(UNWELL.search, lines))}


def wheel(args):
    """The real wheel's driver through its USB power cut: standing still, turning, and away for longer. [what went wrong]."""
    import activity
    import keeper
    import sxwheel
    import usbpower
    if keeper.running() or ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the keeper or KStars has the camera, whose USB power is the wheel's: close it first")
    indicam.no_fault("its USB power is not cut")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    rig = Rig.__new__(Rig)          # its wheel alone: the camera is not opened
    rig.names, wrong, kept = dict(REAL, program=str(args.wheel_driver or REAL["program"])), [], []
    out, mine = here() / (time.strftime("%Y%m%d-%H%M%S") + "-wheel"), ekos.only_one()
    try:
        with activity.job("ekoscold wheel", steps=["healthy", "standing", "turning", "away 30 s"]) as job:
            def say(line):
                indicam.clocked(line)
                job.reading(str(line))
            rig.say, rig.client = say, indi.Indi("127.0.0.1", indicam.PORT)
            for camera in [d for d in rig.client.devices() if d.startswith(REAL["camera"] + " ")]:
                if (indicam.power(rig.client, camera) or 0) > 0:
                    raise Refusal("CAMERA_NOT_CONNECTED", "the camera is being cooled: its USB power is not cut")
                let_go(rig.client, camera)
            rig.wheel("start")
            try:
                rig.name_filters(sxwheel.names())
                rig.client.pump(3)
                well = wheel_healthy(rig.client, rig.names["wheel"], say)
                say(f"{'ok  ' if well['good'] else 'FAIL'} healthy: {len(well['turns'])} turns and a minute standing; {well['answers']} answers, "
                    f"the longest {well['longest_answer_ms']} ms; said not to answer {well['said_not_to_answer']} times")
                wrong += [] if well["good"] else ["healthy"]
                for name, place, turning, off in (("standing", 3, False, usbpower.OFF_S), ("turning", 6, True, usbpower.OFF_S),
                                                  ("away 30 s", 4, False, 30)):
                    def cut(off=off):
                        thread = threading.Thread(target=lambda: usbpower.cycle(off=off, say=say))
                        thread.start()
                        return thread
                    say(f"{name}: to filter {place}, then its USB power cut for {off:g} s")
                    got = wheel_cut(rig.client, rig.names["wheel"], place, turning, cut, say)
                    kept.append({"case": name, "off_s": off, **got})
                    records.write(out / "record.json", {"driver": rig.names["program"], "version": rig.client.get(
                        rig.names["wheel"], "DRIVER_INFO", "DRIVER_VERSION"), "sha256": sha256(rig.names["program"]), "healthy": well, "cuts": kept}, stamp=True)
                    good = got["noticed"] and got["in_place"] and got["names_kept"]
                    say(f"{'ok  ' if good else 'FAIL'} {name}: the loss noticed: {got['noticed']}; said gone: {got['said_gone']}; back on filter "
                        f"{place}: {got['in_place']}; names kept: {got['names_kept']}")
                    wrong += [] if good else [name]
            finally:
                rig.wheel("stop")
                rig.client.close()
    finally:
        mine.release()
    return wrong


HAND_WAIT_S = 180.0         # for a person to pull a lead or put it back


class Hand:
    """The wheel's driver through what INDI asks a person to see and hear (their AGENTS.md, 5.3): each step is said aloud, the hands
    are noticed from the driver's own answers, and nothing has to be typed. `say(line, aloud)`."""

    def __init__(self, client, wheel, say, restart, clock=time.monotonic):
        self.client, self.wheel, self.say, self.restart, self.clock = client, wheel, say, restart, clock
        self.kept, self.began, self.heard = [], clock(), len(client.messages)

    def seen(self):
        slot = self.client.props.get((self.wheel, "FILTER_SLOT")) or {}
        return (self.client.get(self.wheel, "CONNECTION", "CONNECT"), self.client.get(self.wheel, "FILTER_SLOT", "FILTER_SLOT_VALUE"),
                slot.get("state"))

    def on(self, place=None):
        on, slot, state = self.seen()
        return on == "On" and state == "Ok" and slot is not None and place in (None, float(slot))

    def until(self, true, seconds):
        ends = self.clock() + seconds
        while not true():
            if self.clock() > ends:
                return False
            self.client.pump(0.25)
        return True

    def names(self):
        return dict((self.client.props.get((self.wheel, "FILTER_NAME")) or {}).get("items") or {})

    def connection(self, on):
        self.client.set(self.wheel, "CONNECTION", **{"CONNECT" if on else "DISCONNECT": "On"})

    def step(self, name, good, **figures):
        lines = self.client.messages[self.heard:]
        self.heard = len(self.client.messages)
        self.kept.append({"step": name, "at_s": round(self.clock() - self.began, 1), "passed": bool(good), **figures,
                          "now": self.seen(), "driver_said": lines})
        self.say(f"{'ok  ' if good else 'FAIL'} {name}", False)
        return good

    def turns(self):
        """Every place, both ways of turning: a person hears it start and stop."""
        for way in ("UNIDIRECTIONAL", "BIDIRECTIONAL"):
            self.client.set(self.wheel, "MOVEMENT", **{way: "On"})
            top = self.client.limits(self.wheel, "FILTER_SLOT", "FILTER_SLOT_VALUE")
            places = [*range(1, int(top[1]) + 1), 1] if way == "BIDIRECTIONAL" else [3, 1]
            self.say(f"The wheel will turn {len(places)} times. Listen for each.", True)
            took = []
            for place in places:
                began = self.clock()
                self.client.set(self.wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=place)
                if not self.until(lambda place=place: self.on(place), 30):
                    break
                took.append(round(self.clock() - began, 1))
                self.client.pump(2)
            self.step(f"turned to each place, {way.lower()}", len(took) == len(places), places=places, seconds=took)

    def quiet(self, name, do, place):
        """Connected without a turn: the driver says where the wheel stands, and it is not to be heard."""
        self.say("The wheel should stay quiet now, for ten seconds.", True)
        self.client.pump(3)
        before = self.names()
        do()
        self.until(lambda: self.on(), 40)
        self.client.pump(7)
        self.step(name, self.on(place) and self.names() == before, place=place)

    def again(self):
        """Connected again, as often as it takes a person to put the lead back."""
        ends = self.clock() + HAND_WAIT_S
        while not self.on() and self.clock() < ends:
            self.connection(True)
            self.until(self.on, 12)

    def lead(self, name, short):
        """The wheel's lead pulled by hand: put back at once, or left out until the driver says the wheel is gone. Where it stands
        afterwards is kept, not judged: that is the wheel's doing, and the driver has only to say it."""
        names, place = self.names(), 5 if short else 2
        self.client.set(self.wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=place)
        self.until(lambda: self.on(place), 30)
        self.say("Pull out the wheel's U S B lead now." + ("" if short else " Leave it out until I say."), True)
        out = self.until(lambda: not self.on(), HAND_WAIT_S)
        if short:
            self.say("Put it back in now.", True)
            self.until(lambda: self.on() or self.seen()[0] == "Off", HAND_WAIT_S)
            slow = self.seen()[0] == "Off"          # out for more than the driver's 30 seconds
            if slow:
                self.again()
            self.step(name, out and self.on() and self.names() == names, asked=place, noticed=out, said_gone=slow)
            return
        gone = out and self.until(lambda: self.seen()[0] == "Off", 60)
        self.step(name + ": said to be gone", gone, noticed=out)
        self.connection(True)
        refused = self.until(lambda: any("not connected" in line for line in self.client.messages[self.heard:]), 20)
        self.step("connecting with the lead out is refused, the driver still there", refused and self.seen()[0] == "Off")
        self.say("Put it back in now.", True)
        self.again()
        self.step("the lead back in: connected again", self.on() and self.names() == names, asked=place)

    def run(self):
        self.turns()
        self.client.set(self.wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=4)
        self.until(lambda: self.on(4), 30)

        def reconnect():
            self.connection(False)
            self.until(lambda: self.seen()[0] == "Off", 10)
            self.connection(True)
        self.quiet("disconnected and connected again: no turn", reconnect, 4)
        self.client.set(self.wheel, "CONFIG_PROCESS", CONFIG_SAVE="On")

        def restarted():
            self.restart()
            self.client.set(self.wheel, "CONFIG_PROCESS", CONFIG_LOAD="On")
        # INDI saves the filter with the settings and asks for it again as they are loaded, for every wheel: the same one here.
        self.quiet("settings saved, the driver started again, settings loaded: names kept, no turn", restarted, 4)
        self.lead("the lead out and in", short=True)
        self.lead("the lead left out", short=False)
        self.say("Last one. The wheel will turn once.", True)
        self.client.set(self.wheel, "FILTER_SLOT", FILTER_SLOT_VALUE=1)
        self.step("turned afterwards", self.until(lambda: self.on(1), 30))
        self.say("Finished. Thank you.", True)
        return [one["step"] for one in self.kept if not one["passed"]]


def hand(args):
    """The real wheel's driver with a person beside it. [what went wrong]."""
    import activity
    import host
    import keeper
    import sxwheel
    if keeper.running() or ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the keeper or KStars has the camera and the wheel: close it first")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    rig = Rig.__new__(Rig)          # its wheel alone: the camera is not opened
    rig.names = dict(REAL, program=str(args.wheel_driver or REAL["program"]))
    out, mine = here() / (time.strftime("%Y%m%d-%H%M%S") + "-hand"), ekos.only_one()
    try:
        with activity.job("ekoscold hand") as job:
            def say(line, aloud=False):
                indicam.clocked(line)
                job.reading(str(line))
                if aloud:
                    host.speak(line)
                    if rig.client:
                        rig.client.pump(1 + len(line) / 14)     # said before what it tells of begins
            rig.say, rig.client = say, indi.Indi("127.0.0.1", indicam.PORT)

            def restart():
                rig.wheel("stop")
                rig.client.wait(lambda: rig.names["wheel"] not in rig.client.devices(), 15, "the wheel's driver to end")
                rig.wheel("start")
                rig.client.wait_for(rig.names["wheel"], "CONNECTION", 20)
                rig.client.connect(rig.names["wheel"], 45)
            rig.wheel("start")
            try:
                rig.name_filters(sxwheel.names())
                rig.client.pump(3)
                trial = Hand(rig.client, rig.names["wheel"], say, restart)
                try:
                    return trial.run()
                finally:
                    records.write(out / "record.json", {"driver": rig.names["program"], "version": rig.client.get(
                        rig.names["wheel"], "DRIVER_INFO", "DRIVER_VERSION"), "sha256": sha256(rig.names["program"]),
                        "steps": trial.kept}, stamp=True)
            finally:
                rig.wheel("stop")
                rig.client.close()
    finally:
        mine.release()


def sha256(program):
    import hashlib
    return hashlib.sha256(Path(shutil.which(program) or program).read_bytes()).hexdigest()


def answers(open_wheel, seconds=25.0, clock=time.monotonic, sleep=time.sleep):
    """What the wheel answers every half second from now on, only asked: [(seconds, filter, how many filters)], None while it is not on
    USB. Opened plainly: sxwheel's own opening would switch the hub's port for a wheel it does not find."""
    began, out, device = clock(), [], None
    while clock() - began < seconds:
        at = round(clock() - began, 1)
        try:
            device = device or open_wheel()
            device.write([0, 0])
            said = device.read(2, 500)
            out.append((at, *([int(b) for b in said[:2]] if len(said) >= 2 else [None, None])))
        except (OSError, ValueError):
            device = None
            out.append((at, None, None))
        sleep(0.5)
    if device:
        device.close()
    return out


SWITCH_WATCH_S = 60.0


def switch_wrong(rows, said):
    """What is not so in a camera only connected, with no temperature asked for: [words]. `rows`: (s, cooler off?, its state, power, sensor)."""
    wrong = []
    if not rows:
        return ["the cooler's switch was never told"]
    if on := [at for at, off, *_ in rows if off is not True]:
        wrong.append(f"the cooler told as on, first at {on[0]:.0f} s")
    if odd := sorted({str(state) for _, _, state, *_ in rows if state not in ("Idle", "Ok")}):
        wrong.append(f"its switch's state {', '.join(odd)}")
    if used := [power for *_, power, _ in rows if power]:
        wrong.append(f"the cooler drew {max(used):.1f}%")
    if not any(sensor for *_, sensor in rows):
        wrong.append("the sensor's temperature was never given")
    if twice := sorted({line for line in said if said.count(line) > 1}):
        wrong.append(f"the driver said twice: {'; '.join(twice)}")
    return wrong


def switch(args, clock=time.monotonic):
    """The camera connected and nothing asked of it, as plugged in and again after its USB power is cut: its cooler has to be told as
    off throughout and draw nothing. On 1 January 2027 a driver that held it twice told it as on, and two starts passed."""
    import keeper
    if keeper.running() or ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the keeper or KStars has the camera: close it first")
    if not indicam.watched():
        raise Refusal("CAMERA_NOT_CONNECTED", "the camera's INDI service is not watching its cooler")
    if args.after_fault:
        try:
            if cleared := altair.clear_fault():
                indicam.clocked(f"the kept cooler fault cleared on the owner's word ({cleared.get('reason')})")
        except altair.CameraError as problem:
            raise Refusal("CAMERA_NOT_CONNECTED", str(problem)) from None
    indicam.no_fault("not connected")
    looks, wrong, mine = [], [], ekos.only_one()
    try:
        for when in ("as it is", "after a USB power cut"):
            if looks:
                fresh(REAL["camera"], indicam.clocked)
            client = indi.Indi("127.0.0.1", indicam.PORT)
            camera = None
            try:
                found = [d for d in client.devices() if d.startswith(REAL["camera"] + " ")]
                if len(found) != 1:
                    raise Refusal("CAMERA_NOT_CONNECTED", f"{len(found)} {REAL['camera']} cameras on the INDI service")
                camera, rows, heard, began = found[0], [], len(client.messages), clock()
                client.set(camera, "CONNECTION", CONNECT="On")
                while clock() - began < SWITCH_WATCH_S:
                    client.pump(0.5)
                    if client.props.get((camera, "CCD_COOLER")):
                        sensor = client.get(camera, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE")
                        rows.append((round(clock() - began, 1), client.get(camera, "CCD_COOLER", "COOLER_OFF") == "On",
                                     client.props[(camera, "CCD_COOLER")].get("state"), indicam.power(client, camera),
                                     None if sensor is None else float(sensor)))
                said = indicam.told(client, heard)
                for line in said:
                    indicam.clocked(f"  driver: {line}")
                bad = switch_wrong(rows, said)
                looks.append({"when": when, "rows": rows, "driver_said": said, "wrong": bad})
                sensors = [row[4] for row in rows if row[4]]
                indicam.clocked(f"{'FAIL' if bad else 'ok  '} {when}: " + ("; ".join(bad) or f"cooler off and 0% for {len(rows)} readings, "
                                f"the sensor {sensors[0]:.1f} to {sensors[-1]:.1f} °C"))
            finally:
                if camera:
                    let_go(client, camera)
                client.close()
            if bad:
                wrong.append(when)
                break
        return wrong
    finally:
        records.write(here() / (time.strftime("%Y%m%d-%H%M%S") + "-switch") / "record.json", {"looks": looks}, stamp=True)
        mine.release()


def firstturn(args):
    """The turn the wheel makes as its power comes on, and where that ends, from filter 4 and from 6, with no driver asking it for one.
    It judges nothing: []."""
    import keeper
    import sxwheel
    import usbpower
    if keeper.running() or ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the keeper or KStars has the camera, whose USB power is the wheel's: close it first")
    if args.after_fault:
        try:
            if cleared := altair.clear_fault():
                indicam.clocked(f"the kept cooler fault cleared on the owner's word ({cleared.get('reason')})")
        except altair.CameraError as problem:
            raise Refusal("CAMERA_NOT_CONNECTED", str(problem)) from None
    indicam.no_fault("its USB power is not cut")
    client, kept, mine = indi.Indi("127.0.0.1", indicam.PORT), [], ekos.only_one()

    def plainly():
        device = sxwheel._hid().device()
        device.open(sxwheel.VENDOR, sxwheel.PRODUCT)
        return device
    try:
        devices = client.devices()
        if REAL["wheel"] in devices:
            raise Refusal("CAMERA_NOT_CONNECTED", "INDI has the wheel's driver open, and would ask it for a filter")
        for camera in [d for d in devices if d.startswith(REAL["camera"] + " ")]:
            if (indicam.power(client, camera) or 0) > 0:
                raise Refusal("CAMERA_NOT_CONNECTED", "the camera is being cooled: its USB power is not cut")
            let_go(client, camera)
        try:
            with sxwheel.Wheel.open() as one:       # given back to the kernel first, where INDI's driver has left it without
                indicam.clocked(f"before any cut: filter {one.status()[0]}")
        except sxwheel.WheelError as problem:
            indicam.clocked(f"{problem} Its USB power is cut once first")
            usbpower.cycle(say=indicam.clocked)
            answers(plainly)
        for place in (4, 6):
            with sxwheel.Wheel.open() as one:
                one.move(place)
            indicam.clocked(f"on filter {place}; its USB power cut")
            usbpower.cycle(say=indicam.clocked)
            said = answers(plainly)
            kept.append({"from": place, "answers": said})
            for n, (at, *now) in enumerate(said):
                if not n or now != list(said[n - 1][1:]):
                    indicam.clocked(f"  {at:.1f} s: {'not on USB' if now[0] is None else f'filter {now[0]} of {now[1]}'}")
        records.write(here() / (time.strftime("%Y%m%d-%H%M%S") + "-firstturn") / "record.json", {"cuts": kept}, stamp=True)
    finally:
        mine.release()
        client.close()
    return []


def bench(args):
    import activity
    import keeper
    import sxwheel
    if keeper.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./ty keeper stop --session-goes-on first")
    if ekos.running():
        raise Refusal("CAMERA_NOT_CONNECTED", "KStars is open: close it first")
    names = sxwheel.names()
    if not {"L", "R"} <= set(names):
        raise Refusal("INVALID_REQUEST", "the wheel's filters are not named in config.toml ([filterwheel] filters)")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # stopped as a job, it is still warmed slowly
    mine = ekos.only_one()
    try:
        with activity.job("ekoscold bench", steps=["the list on the cooled camera"]) as job:
            job.expect(args.longest * 3600, "the list on the cooled camera")

            def say(line):
                indicam.clocked(line)
                job.reading(str(line))
            fresh(REAL["camera"], say)
            rig = Rig(dict(REAL, program=str(args.wheel_driver or REAL["program"])), args.target, say)
            # The service watches a cooler only once the camera is connected, so it is asked after that (29 December 2026).
            if not indicam.watched():
                rig.client.set(rig.cam, "CCD_COOLER", COOLER_OFF="On")
                rig.client.close()
                raise Refusal("CAMERA_NOT_CONNECTED", "the camera's INDI service is not watching its cooler: "
                                                      "./ty bg myfp2 --kind service -- ./ty myfp2 serve --camera")
            return run(rig, here() / "kstars-home", names, args, say)
    finally:
        mine.release()


def sim(args):
    """Inside the seal: a server on the same port as the real one, and none of the real camera's records touched."""
    home = sim_home(args.kstars)
    altair.FAULT_FILE = str(home / "cooler-fault.json")
    indicam.AIM_FILE, indicam.WATCH_FILE = home / "indi-aim.json", home / "indi-cooler.json"
    (home / "cooler-fault.json").unlink(missing_ok=True)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    fifo = home / "indi.fifo"
    if not fifo.exists():
        os.mkfifo(fifo)

    def stop_driver():
        with open(fifo, "w") as pipe:
            pipe.write("stop indi_simulator_ccd\n")
    with open(home / "indiserver.log", "w") as log:
        server = subprocess.Popen(["indiserver", "-p", str(indicam.PORT), "-u", str(home / "indi.sock"), "-f", str(fifo),
                                   "indi_simulator_ccd"], stderr=log)
    try:
        time.sleep(2)
        rig = PretendRig(PRETEND, args.target, indicam.clocked, stop_driver)
        return run(rig, home, [ekoscapture.WHEEL_L, ekoscapture.WHEEL_R], args, indicam.clocked)
    finally:
        server.terminate()
        server.wait(10)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["bench", "sim", "look", "starts", "wheel", "hand", "firstturn", "switch"])
    parser.add_argument("--wheel-driver", type=Path, help="bench, wheel, hand: this program for the wheel, and not started again after a power cut")
    parser.add_argument("--times", type=int, default=3, help="starts: how many")
    parser.add_argument("--exposing", action="store_true", help="starts: pictures taken from the first moment")
    parser.add_argument("--at-once", action="store_true", help="starts: the target asked for as the camera connects, before its first reading")
    parser.add_argument("--heat", type=float, default=0, metavar="MIN", help="starts: so many minutes of pictures with the cooler off before each, "
                        "so it begins warmer than it settles")
    parser.add_argument("folder", type=Path, nargs="?", help="look: the run's folder in cache/ekoscold")
    parser.add_argument("--kstars", choices=KINDS, action="append", help="this KStars alone (default: both, one after the other)")
    parser.add_argument("--changed", type=Path, default=Path(os.environ.get("KSTARS_APP") or kstarsdev.HOME / "app-reconnect"),
                        help="where the changed KStars was put by kstarsdev.py install")
    parser.add_argument("--exposure", type=float, help="seconds a frame (bench 30, sim 4)")
    parser.add_argument("--gain", type=int, default=800)
    parser.add_argument("--offset", type=int, default=50)
    parser.add_argument("--speed", type=int, default=3, help="readout speed: the 183M's darks are at 3")
    parser.add_argument("--target", type=float, help=f"°C (bench {altair.TEC_LOWEST:g}, sim -2)")
    parser.add_argument("--longest", type=float, default=4, help="hours one list may take before it is given up")
    parser.add_argument("--after-fault", action="store_true", help="firstturn, switch: the kept cooler fault cleared first, on the owner's word")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    if args.at_once and args.heat:
        parser.error("--at-once is a start from the connection: not with --heat")
    if args.command == "look":
        if not (args.folder and (args.folder / "record.json").exists()):
            parser.error("look needs a run's folder, with its record.json")
        wrong = look(args.folder)
        print("PICTURES GOOD" if not wrong else f"NOT GOOD: {'; '.join(wrong)}")
        sys.exit(1 if wrong else 0)
    pretend = args.command == "sim"
    args.kstars = list(dict.fromkeys(args.kstars or KINDS))
    args.exposure = args.exposure or (4 if pretend else 30)
    args.target = args.target if args.target is not None else -2 if pretend else altair.TEC_LOWEST
    if args.target < altair.TEC_LOWEST:
        parser.error(f"never below {altair.TEC_LOWEST:g} °C")
    if "changed" in args.kstars and not (args.changed / "files").exists():
        parser.error(f"no changed KStars in {args.changed}: ./ty kstarsdev install puts one there, or --kstars installed")
    if args.wheel_driver and not os.access(args.wheel_driver, os.X_OK):
        parser.error(f"no program {args.wheel_driver}")
    if args.dry_run and args.command == "firstturn":
        print("The filter wheel turned to 4 and to 6, its USB power (the camera's and focuser's with it) cut for a few seconds at each, then only "
              "asked where it is. About two minutes; the camera is let go, no cooling.")
        return
    if args.dry_run and args.command == "switch":
        print("The camera connected and nothing asked of it, for a minute; its USB power cut (the wheel's and focuser's with it), and the same again. "
              "About three minutes; no cooling.")
        return
    if args.dry_run and args.command == "wheel":
        print("The filter wheel alone, the camera not opened: turned, and its USB power cut (the camera's and focuser's with it) standing, "
              "turning, and for 30 s. Before that every place both ways and a minute standing, each answer timed. About six minutes; no cooling.")
        return
    if args.dry_run and args.command == "hand":
        print("The filter wheel alone, the camera not opened, someone beside it: it turns to every place, stays quiet as it is connected, and "
              "its USB lead is pulled twice when the laptop says so. About five minutes; no cooling.")
        return
    if args.dry_run and args.command == "starts":
        print(f"{args.times} starts of the cooler, its USB power cut before each: asked for {args.target:g} °C at {indicam.SLOPE:g} °C a minute, "
              f"stopped {RAMP_SEEN_S:g} s after the target is given or at {START_LIMIT_S:g} s, then warmed. Nothing turns.")
        return
    if args.dry_run:
        print(f"Cap on. Cool to {args.target:g} °C at {indicam.SLOPE:g} °C a minute. KStars {', then '.join(args.kstars)}: 9 and 4 good frames "
              f"of {args.exposure:g} s each in two filters, the camera lost twice in each and cooled again. Then a slow warm-up. "
              "The wheel turns; no mount or focuser is in it.")
        return
    if pretend and os.environ.get("TY_POLAR_SEALED") != "1":
        os.environ.update(KSTARS_DEV=str(kstarsdev.HOME), KSTARS_APP=str(args.changed))
        sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), sim_home(args.kstars)))
    kstarsdev.APP = args.changed
    try:
        wrong = sim(args) if pretend else {"starts": starts, "wheel": wheel, "hand": hand, "firstturn": firstturn, "switch": switch, "bench": bench}[args.command](args)
    except (Refusal, RuntimeError, TimeoutError, subprocess.TimeoutExpired, OSError, indi.IndiError) as why:
        sys.exit(f"FAILED: {getattr(why, 'message', why)}")
    print("PASSED" if not wrong else f"NOT PASSED: {'; '.join(wrong)}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
