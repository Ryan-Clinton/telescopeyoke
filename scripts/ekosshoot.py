#!/usr/bin/env python3
"""`ty shoot` as it runs a real night, on Ekos's frames, with every device pretend.

    ./ty ekosshoot --part guided        PHD2 guiding, dithering and settling
    ./ty ekosshoot --part moves         dithers by GoTo, a re-centre with a plate solve
    ./ty ekosshoot --part drift         a target that slips away in the pictures, and is gone back to
    ./ty ekosshoot --part filters       filters in turn, the focuser moved by each one's offset
    ./ty ekosshoot --part refocus       stars that widen part way: Ekos focuses again and the run goes on
    ./ty ekosshoot --part meridian      a target followed across the meridian
    ./ty ekosshoot --part ends          cloud and its frames taken again; told to stop; killed, and the next run after it
    ./ty ekosshoot --part darks         calibrate.py's darks through Ekos, found by the frames that need them
    ./ty ekosshoot --part others        every other command that wants a picture of the sky
    ./ty ekosshoot --part tests         polar alignment, video and the camera's own tests: each works, or is refused in words
    ./ty ekosshoot --part night         the camera held cold as `indicam.py night` holds it, and lost in the middle of a run
    ./ty ekosshoot --part fault         its cooler runs away in the night: put right once by itself, a second time left shut

Not the demo: shoot.py, mount.py, focus.py, filters.py and phd2.py run with settings of their own (TY_HOME) as an owner's
would, `backend = "ekos"` among them. INDI's simulators are the mount, camera and focuser, PHD2 guides that mount by that
camera's guide chip, ASTAP solves its pictures, and so a dither, a knock or a flip is seen in the frames themselves. Only the
filter wheel is ours (WHEEL). All of it is inside ekospolar.sealed. The parts can run side by side.
"""
import argparse
import contextlib
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import config
import ekos
import ekoscapture
import ekospolar
import indi
import phd2

MOUNT, CAMERA, FOCUSER = ekospolar.MOUNT, ekospolar.CAMERA, "Focuser Simulator"
PLAIN = "IC444"                          # beside it, and no cluster
TARGET, RA = "M35", 92.25               # opposite the Sun in winter, and full of stars
PARTS = {"guided": -1, "moves": -1, "filters": -1, "refocus": -1, "meridian": -0.05, "ends": -1, "darks": -1, "others": -1, "tests": -1, "night": -1, "drift": -1, "fault": -1}   # its hour angle, h
BEST = 36700                            # the pretend focuser's sharpest
OFFSET = 40                             # half-steps from L's focus to Ha's
SCALE = -3.125                          # the focuser's counts in a half-step, as on the owner's rig

# The Starlight Xpress wheel as sxwheel.py meets it, a second and a half to turn.
WHEEL = '''import json, os, time
AT = os.environ["TY_PRETEND_WHEEL"]
def _kept():
    try:
        return json.load(open(AT))
    except (OSError, ValueError):
        return {"at": 1, "until": 0}
def enumerate(*_):
    return [{}]
class device:
    def open(self, *_):
        pass
    def close(self):
        pass
    def write(self, order):
        if order[0]:
            json.dump({"at": order[0] & 15, "until": time.time() + 1.5}, open(AT, "w"))
        return len(order)
    def read(self, *_):
        kept = _kept()
        return [0 if time.time() < kept["until"] else kept["at"], 7]
'''


def home_of(part):
    return config.DATA / "cache" / f"ekosshoot-{part}"


def instance_of(part):
    """PHD2's, one for each part: its display is everybody's, the seal's or not."""
    return 5 + list(PARTS).index(part)


def settings(site, port):
    """config.toml for the pretend rig."""
    return f"""[site]
name = "Pretend"
latitude = {site["latitude"]}
longitude = {site["longitude"]}
elevation_m = 0
timezone = "UTC"
[scope]
aperture_mm = 50
focal_length_mm = 300
[camera]
backend = "ekos"
[cameras.sim]
bit_depth = 16
pixel_size_um = 5.2
width = 1280
height = 1024
mono = true
cooled = true
[trains.sim]
camera = "sim"
filterwheel = true
[imaging]
camera = "sim"
gain = 300
[filterwheel]
filters = "L,R,G,B,Ha,SII,OIII"
[mount]
link = "indi"
indi_device = "{MOUNT}"
[focuser]
backend = "indi"
indi_port = 7624
indi_device = "{FOCUSER}"
indi_scale = {SCALE}
[guider]
backend = "phd2"
phd2_address = "127.0.0.1:{port}"
phd2_profile = "Pretend"
"""


def guide_profile():
    """PHD2 on the same pretend mount, by the pretend camera's guide chip."""
    return dict(phd2.rig_profile("127.0.0.1:7624"), **{
        "/profile/1/name": (1, "Pretend"),
        "/profile/1/camera/LastMenuChoice": (1, f"INDI Camera [{CAMERA}]"), "/profile/1/scope/LastMenuChoice": (1, f"INDI Mount [{MOUNT}]"),
        "/profile/1/indi/INDIcam": (1, CAMERA), "/profile/1/indi/INDIcam_ccd": (3, 1), "/profile/1/indi/INDImount": (1, MOUNT),
        "/profile/1/frame/focalLength": (3, 300), "/profile/1/camera/pixelsize": (4, 5.2),
        "/profile/1/guider/StarMinHFD": (4, 1.0)})     # the pretend star is as small as PHD2's usual 1.5, and with no air to move it stays refused


class Seen(threading.Thread):
    """What the pretend devices did and when, from INDI alone: exposures, and each time the mount or the focuser moved."""
    JUMP = 20 / 3600                    # degrees between two looks: a GoTo, never a guide pulse

    def __init__(self):
        super().__init__(daemon=True)
        self.client, self.over = indi.Indi(), threading.Event()
        self.exposures, self.moves, self.focuser, self.sides = [], [], [], []

    def run(self):
        last = place = None
        for device, name in ((CAMERA, "CCD_EXPOSURE"), (MOUNT, "EQUATORIAL_EOD_COORD"), (FOCUSER, "ABS_FOCUS_POSITION")):
            self.client.wait_for(device, name, 20)
        while not self.over.is_set():
            self.client.pump(0.05)
            now = time.time()
            busy = self.client.props.get((CAMERA, "CCD_EXPOSURE"), {}).get("state") == "Busy"     # none while it is disconnected
            if busy and (not self.exposures or self.exposures[-1][1]):
                self.exposures.append([now, None])
            elif not busy and self.exposures and not self.exposures[-1][1]:
                self.exposures[-1][1] = now
            at = self.client.get(MOUNT, "EQUATORIAL_EOD_COORD")
            at = float(at["RA"]) * 15, float(at["DEC"])
            if last and math.hypot((at[0] - last[0] + 180) % 360 - 180, at[1] - last[1]) > self.JUMP:
                self.moves.append(now)
            last = self.at = at
            count = float(self.client.get(FOCUSER, "ABS_FOCUS_POSITION", "FOCUS_ABSOLUTE_POSITION"))
            if place is not None and count != place:
                self.focuser.append((now, count))
            place = count
            side = "west" if self.client.get(MOUNT, "TELESCOPE_PIER_SIDE", "PIER_WEST") == "On" else "east"
            if not self.sides or self.sides[-1][1] != side:
                self.sides.append((now, side))

    def during(self, times, since=0.0):
        """How many of `times` fall inside an exposure (a quarter of a second allowed at each end)."""
        return sum(1 for at in times if at >= since
                   and any(a + 0.25 < at < (b or time.time()) - 0.25 for a, b in self.exposures))


class Rig:
    """One part's pretend observatory and what runs on it."""

    def __init__(self, part, say=print):
        self.part, self.home, self.say, self.wrong, self.began = part, home_of(part), say, [], time.monotonic()
        self.data = self.home / "rig"
        self.port = phd2.PORT + instance_of(part) - 1
        self.log = self.home / "shoot.log"
        self.env = dict(os.environ, TY_HOME=str(self.data), JOBS_MACHINE=str(self.home / "machine"), TY_NO_WATCH="1", PYTHONUNBUFFERED="1",
                        TY_PRETEND_WHEEL=str(self.home / "wheel.json"), PYTHONPATH=str(self.home / "pretend"))
        for name in ("TY_DEMO", "TY_RIG", "TY_DATA", "TY_CAMERA", "TY_EKOS_FRAMES"):
            self.env.pop(name, None)
        self.guider = self.ekos = self.seen = None

    def __enter__(self):
        try:
            if self.part in ("guided", "meridian"):
                self.guider, _ = phd2._hidden_phd2(instance_of(self.part), guide_profile(), f"ekosshoot-phd2-{instance_of(self.part)}")
            self.ekos = ekospolar.Simulated(self.say, home=self.home)
            self.sky = self.ekos.indi
            # In focus from the start. For the refocus its stars widen as the owner's do, HFR doubled some 140 counts out.
            self.sky.set(CAMERA, "SIM_FOCUSING", SIM_FOCUS_POSITION=BEST, SIM_FOCUS_MAX=450 if self.part == "refocus" else 100000, SIM_SEEING=16)
            self.sky.set(CAMERA, "CCD_GAIN", GAIN=0)        # at its own 90 the noise is taken for stars
            self.sky.set(FOCUSER, "ABS_FOCUS_POSITION", FOCUS_ABSOLUTE_POSITION=BEST)
            self.sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_SATURATION=6)
            self.clear = self.sky.get(CAMERA, "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG")
            self.seen = Seen()
            self.seen.start()
            site = json.loads((self.home / "site.json").read_text())
            import mount
            self.ekos.goto(mount.true_sidereal(site) / 15 + 1, 40)      # somewhere else: the run finds its own target
            return self
        except BaseException:
            self.__exit__()
            raise

    def __exit__(self, *_):
        if self.seen:
            self.seen.over.set()
        if self.ekos:
            with contextlib.suppress(ekos.EkosError):
                ekoscapture.call("abort", "Primary")
            self.ekos.close()
        if self.guider:
            phd2._end(self.guider)

    def step(self, what, ok, detail=""):
        if not ok:
            self.wrong.append(what)
        self.say(f"{(time.monotonic() - self.began) / 60:5.1f} min  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail else ''}")

    def text(self):
        return self.log.read_text(errors="replace") if self.log.exists() else ""

    def ty(self, script, *args, meanwhile=None, limit=600):
        """One of our commands as a night starts it: (exit, what it said). `meanwhile(process)` runs beside it."""
        with open(self.log, "w", encoding="utf-8") as out:
            going = subprocess.Popen([sys.executable, str(config.SRC / script), *map(str, args)], stdout=out,
                                     stderr=subprocess.STDOUT, env=self.env)
            try:
                if meanwhile:
                    meanwhile(going)
                going.wait(limit)
            finally:
                if going.poll() is None:
                    going.terminate()
                    going.wait(60)
        text = self.text()
        self.say("\n".join("            | " + line[:200] for line in text.splitlines()[-40:]))
        return going.returncode, text

    def shoot(self, *args, meanwhile=None, limit=600, target=TARGET):
        """A run of the target: (exit, what it said, its frames' log, their headers in order)."""
        from astropy.io import fits
        before = set((self.data / "frames").glob("*/*"))
        code, text = self.ty("shoot.py", target, "--exposure", 8 if self.part == "guided" else 4, "--no-restack", "--no-live", *args, meanwhile=meanwhile, limit=limit)
        folders = sorted(set((self.data / "frames").glob("*/*")) - before)
        rows, heads = [], []
        for folder in folders:
            rows += json.loads((folder / "frames.json").read_text()) if (folder / "frames.json").exists() else []
            for path in sorted(folder.glob("light-*.fits")):
                with fits.open(path) as kept:
                    heads.append((path, dict(next(h.header for h in kept if h.header.get("NAXIS")))))
        return code, text, rows, heads

    def taken(self, count, going, limit=300):
        """Waits until the run has judged `count` frames, or has ended."""
        ekoscapture.until(lambda: going.poll() is not None or sum(self.text().count(word) for word in ("ACCEPT", "REJECT")) >= count,
                          limit, f"{count} frames")

    def places(self, heads, target=TARGET):
        """Where each kept frame really points, by a plate solve of it: [(degrees east of the target, north, turned)]."""
        import mount
        import numpy as np
        import solve
        from astropy.io import fits
        target = mount.find_target(target)
        out = []
        for path, _ in heads:
            with fits.open(path) as kept:
                pixels = np.asarray(next(h.data for h in kept if h.header.get("NAXIS")))
            found = solve.astap(pixels, target["ra"], target["dec"], 5, 1.017, 60)
            out.append(found and ((found["ra"] - target["ra"]) * math.cos(math.radians(target["dec"])), found["dec"] - target["dec"],
                                  found["rotation"]))
        return out

    def still(self, since=0.0):
        """Nothing moved during an exposure since then."""
        self.step("the mount never moved during an exposure", not (n := self.seen.during(self.seen.moves, since)) and self.seen.moves,
                  f"{len(self.seen.moves)} looks found it moving, {n} of them in an exposure")
        self.step("nor the focuser", not (n := self.seen.during([at for at, _ in self.seen.focuser], since)), n)


def apart(a, b):
    """Arcminutes between two places."""
    return math.hypot(a[0] - b[0], a[1] - b[1]) * 60


def guided(rig):
    began = time.time()
    code, text, rows, heads = rig.shoot("--guide", "--dither", 3, "--dither-size", 30, "--frames", 10, "--no-refocus", limit=900)
    rig.step("ten guided frames", code == 0 and len(heads) >= 9, f"{len(heads)} kept, exit {code}")
    rig.step("each says it was guided, and by what", heads and all(h.get("GUIDED") is True and "PHD2" in str(h.get("GUIDER")) for _, h in heads),
             [h.get("GUIDED") for _, h in heads])
    rig.step("PHD2 covered each whole frame", heads and all((h.get("GUIDECOV") or 0) > 0.7 for _, h in heads),
             [h.get("GUIDECOV") for _, h in heads])
    rig.step("each began settled", heads and all(h.get("GUIDESET") is True for _, h in heads))
    rig.step("dithered through PHD2", text.count("settled in") >= 2, f"{text.count('settled in')} times")
    places = rig.places(heads)
    moved = [apart(a, b) * 60 for a, b in zip(places, places[1:]) if a and b]
    rig.step("the dithers are in the pictures, and nothing else is", sum(12 < m < 45 for m in moved) >= 2 and sum(m > 6 for m in moved) <= 4,
             f"arcseconds between frames {[round(m, 1) for m in moved]}")
    rig.still(began)


def moves(rig):
    began = time.time()
    code, text, rows, heads = rig.shoot("--dither", 3, "--frames", 9, "--no-refocus")
    rig.step("nine frames", code == 0 and len(rows) >= 9, f"{len(rows)} taken, {len(heads)} kept, exit {code}")
    places = rig.places(heads)
    moved = [round(apart(a, b), 2) for a, b in zip(places, places[1:]) if a and b]
    rig.step("dithered by GoTo with the camera kept open, and it is in the pictures", text.count("dithering:") >= 2
             and sum(m > 0.3 for m in moved) == text.count("dithering:"), f"arcminutes between frames {moved}")
    rig.still(began)

    began = time.time()
    code, text, rows, heads = rig.shoot("--recentre", 3, "--frames", 7, "--no-refocus")
    rig.step("re-centred with a plate solve every three frames", code == 0 and text.count("plate solve: camera and frame") >= 3,
             f"{text.count('plate solve: camera and frame')} solves, exit {code}")
    rig.still(began)


def drift(rig):
    def knock(going):
        for after in (3, 6):
            rig.taken(after, going)
            ra, dec = rig.seen.at           # where it is now: the other client's word is as old as its last call
            rig.say("            the telescope slips 10' in Dec")
            rig.slips.append(time.time())
            rig.ekos.goto(ra / 15, dec + 1 / 6)
    rig.slips = []
    began = time.time()
    code, text, rows, heads = rig.shoot("--frames", 14, "--no-refocus", meanwhile=knock, target=PLAIN)
    places = [p for p in rig.places(heads, PLAIN) if p]
    drifts = [int(n) for n in re.findall(r"drifted (\d+)% of the frame", text)]
    rig.step("the drift is in the pictures, was seen by the run and put right", code == 0 and any(n > 20 for n in drifts)
             and any(math.hypot(*p[:2]) * 60 > 4 for p in places), f"drifts of {drifts}% said, exit {code}")
    rig.step("the last frames are on the target again", places and all(math.hypot(*p[:2]) * 60 < 4 for p in places[-2:]),
             f"arcminutes from it {[round(math.hypot(*p[:2]) * 60, 1) for p in places]}")
    # A slip is no move of ours: it may well fall in an exposure.
    ours = [at for at in rig.seen.moves if at > began and not any(slip - 1 < at < slip + 6 for slip in rig.slips)]
    rig.step("no move of ours fell in an exposure", ours and not rig.seen.during(ours), f"{len(ours)} looks found it moving, {rig.seen.during(ours)} "
             f"in an exposure; seconds after the slips {[[round(at - slip, 1) for slip in rig.slips] for at in ours if rig.seen.during([at])]}")


def filters_in_turn(rig):
    began = time.time()
    code, text, rows, heads = rig.shoot("--blocks", "L:1,Ha:1,L:1", "--no-refocus", limit=900)
    names = [h.get("FILTER") for _, h in heads]
    order = [name for i, name in enumerate(names) if not i or names[i - 1] != name]
    rig.step("L, then Ha, then L again, each named by the wheel", code == 0 and order == ["L", "Ha", "L"], f"{names}, exit {code}")
    rig.step("their positions with them", heads and all(h.get("FILTPOS") == {"L": 1, "Ha": 5}[h["FILTER"]] for _, h in heads))
    counts = [count for at, count in rig.seen.focuser if at > began]
    start = BEST
    rig.step("the focuser went by Ha's offset and came back", counts and any(abs(c - start - OFFSET * SCALE) < 2 for c in counts)
             and abs(counts[-1] - start) < 2, f"from {start:g}: {[f'{c - start:+g}' for c in counts[-12:]]}")
    rig.still(began)


def refocus(rig):
    log = rig.data / "cache" / "focus-log.jsonl"
    began = time.time()

    def creep(going):
        rig.taken(6, going)
        at = float(rig.sky.get(FOCUSER, "ABS_FOCUS_POSITION", "FOCUS_ABSOLUTE_POSITION"))
        rig.say(f"            the focus creeps, from {at:g}")
        rig.crept = time.time()
        rig.sky.set(FOCUSER, "ABS_FOCUS_POSITION", FOCUS_ABSOLUTE_POSITION=at - 170)
    code, text, rows, heads = rig.shoot("--frames", 24, meanwhile=creep, limit=1200)
    rig.step("the stars' widening was seen", "focusing again: the stars have widened" in text)
    rig.step("Ekos focused, in the KStars that takes the frames", "focus: better" in text, next((line for line in text.splitlines() if "focus: " in line), ""))
    widths = [row.get("fwhm") for row in rows if row.get("fwhm")]
    rig.step("and the run went on, sharp again", code == 0 and len(rows) >= 24 and widths[-1] < 1.15 * widths[0],
             f"widths {[round(w, 1) for w in widths]}, exit {code}")
    ours = [at for at, _ in rig.seen.focuser if at > began and not rig.crept - 1 < at < rig.crept + 15]
    rig.step("the focuser moved only between frames of the run", ours, f"{len(ours)} moves; log {log.exists()}")


def meridian(rig):
    code, text, rows, heads = rig.shoot("--guide", "--recentre", 12, "--frames", 40, "--no-refocus", limit=1500)
    sides = [side for _, side in rig.seen.sides]
    rig.step("followed across the meridian to its count", code == 0 and len(rows) >= 40, f"{len(rows)} taken, exit {code}")
    rig.step("the re-centre after the meridian swung the tube over", len(sides) >= 2 and sides[-1] != sides[-2], sides)
    places = rig.places(heads[:2] + heads[-2:])
    rig.step("the pictures turned with it, and are on the target", all(places) and abs(abs(places[0][2] - places[-1][2]) - 180) < 5
             and math.hypot(*places[-1][:2]) * 60 < 5, places)
    # INDI's simulator now and then gives a picture its guide chip's exposure (docs/development/offering-to-indi.md): such a one can't be judged.
    known = [h for _, h in heads if h["EXPTIME"] == 4]
    rig.step("guided on both sides", len(known) > 30 and all(h.get("GUIDED") is True for h in known), f"{len(known)} of {len(heads)} with their own exposure in the header")
    rig.still()


def ends(rig):
    def cloud(going):
        rig.taken(4, going)
        rig.sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=3)
        rig.say("            the pretend cloud is over")
        rig.taken(7, going)
        rig.sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=rig.clear)
        rig.say("            and gone")
    code, text, rows, heads = rig.shoot("--accepted", 8, "--minutes", 6, "--no-refocus", meanwhile=cloud)
    good, bad = (sum(row["accepted"] is on for row in rows) for on in (True, False))
    rig.step("frames under cloud turned down and taken again", code == 0 and good in (8, 9) and bad >= 2, f"{good} accepted, {bad} not, exit {code}")

    def told(going):
        rig.taken(3, going)
        subprocess.run([sys.executable, str(config.ROOT / "ty"), "run", "stop"], env=rig.env, capture_output=True)
    code, text, rows, heads = rig.shoot("--frames", 40, "--no-refocus", meanwhile=told)
    time.sleep(8)
    rig.step("told to stop: it ends, and Ekos with it", len(rows) < 12 and "told to stop" in text and ekoscapture.status() in ekoscapture.STOPPED,
             f"{len(rows)} taken, exit {code}")

    for how, name in ((signal.SIGTERM, "stopped as a job"), (signal.SIGKILL, "killed")):
        def end(going, how=how):
            rig.taken(3, going)
            going.send_signal(how)
        code, text, rows, heads = rig.shoot("--frames", 40, "--no-refocus", meanwhile=end)
        time.sleep(8)
        busy = ekoscapture.status() not in ekoscapture.STOPPED
        if how == signal.SIGTERM:
            rig.step(f"{name}: Ekos takes nothing more", not busy, f"exit {code}")
        code, text, rows, heads = rig.shoot("--frames", 4, "--no-refocus")
        rig.step(f"{name}: the next run takes its own frames", code == 0 and len(rows) == 4,
                 f"Ekos was {'still exposing' if busy else 'stopped'}; {len(rows)} taken, exit {code}")


def darks(rig):
    code, text = rig.ty("calibrate.py", "dark", "--exposure", 4, "--gain", 300, "--frames", 3)
    kept = sorted((rig.data).rglob("dark-4s-*.fits"))
    rig.step("darks taken by Ekos, and their master made", code == 0 and kept, f"{[p.name for p in kept]}, exit {code}")
    code, text, rows, heads = rig.shoot("--frames", 3, "--no-refocus")
    ask = subprocess.run([sys.executable, "-c", "import sys; sys.path.insert(0, sys.argv[1])\nimport stacking\nfrom astropy.io import fits\n"
                          "head = fits.getheader(sys.argv[2], 1)\nprint(stacking.MatchedCalibration(4, 300, header=head).masters)",
                          str(config.SRC), str(heads[0][0])], env=rig.env, capture_output=True, text=True)
    rig.step("the frames find it", "dark-4s" in ask.stdout, (ask.stdout + ask.stderr[-300:]).strip())


def others(rig):
    """Each other command that wants a picture of the sky, through the same door as shoot.py."""
    rig.ty("mount.py", "goto", TARGET)
    for name, args, sign in (
            ("snap.py", ("--exposure", 2), "saved"), ("solve.py", ("--near", TARGET, "--exposure", 2), "RA"),
            ("mount.py", ("sync",), "really at"), ("focus.py", ("--check",), "Focus now"), ("corners.py", ("--exposure", 4), "corner"),
            ("collimation.py", ("--frames", 1), "star"), ("liveview.py", ("--every", 3, "--exposure", 1, "--minutes", 0.2), ""),
            ("skywatch.py", ("--every", 5, "--until", time.strftime("%H:%M", time.localtime(time.time() + 120))), "stars")):
        began, frames = time.time(), len(rig.seen.exposures)
        code, text = rig.ty(name, *args, limit=180)
        took = len(rig.seen.exposures) - frames
        rig.step(f"{name} {' '.join(map(str, args))}", code == 0 and sign.lower() in text.lower() and took and "Traceback" not in text,
                 f"{took} exposures in {time.time() - began:.0f} s, exit {code}")
        rig.step("  and Ekos is left idle", ekoscapture.status() in ekoscapture.STOPPED)
    code, text = rig.ty("lucky.py", "capture", TARGET, "--frames", 20, limit=60)
    rig.step("video refused in words, not a crash", code != 0 and "needs the camera through" in text and "Traceback" not in text, f"exit {code}")


def tests(rig):
    """The commands that also move the mount, or want more of a camera than a picture."""
    at = rig.sky.get(MOUNT, "EQUATORIAL_EOD_COORD")
    rig.ekos.goto(float(at["RA"]), 88.5)        # near the pole, as the tube stands at home
    for name, args, limit in (("polaralign.py", ("--step", 25), 400), ("polaris.py", ("find",), 300), ("calibrate.py", ("bias", "--frames", 3), 120),
                              ("camera_test.py", ("--timing",), 200), ("camera_test.py", ("--gain-sweep",), 200), ("darktest.py", ("--frames", 2, "--long", 2), 60),
                              ("planet.py", ("Jupiter", "--frames", 5), 60), ("moon.py", ("--frames", 5, "--no-stack"), 60), ("horizon.py", ("--daylight",), 60)):
        frames = len(rig.seen.exposures)
        code, text = rig.ty(name, *args, limit=limit)
        rig.step(f"{name} {' '.join(map(str, args))}", "Traceback" not in text or (name == "horizon.py" and "the camera failed its exposures" in text),
                 f"{len(rig.seen.exposures) - frames} exposures, exit {code}")      # the skyline by day asks 2 ms, under the pretend camera's shortest
        rig.step("  and Ekos is left idle", ekoscapture.status() in ekoscapture.STOPPED)


def night(rig):
    """The camera held as a night holds it (`indicam.py night`), a run on it, the camera lost part way and cooled again, and a run after."""
    import altair
    import ekoscold
    import indicam
    altair.FAULT_FILE = str(rig.home / "cooler-fault.json")
    (rig.home / "cooler-fault.json").unlink(missing_ok=True)
    indicam.PORT, indicam.STEADY_S = 7624, 20.0
    indicam.AIM_FILE, indicam.WATCH_FILE, indicam.NIGHT_FILE = (rig.home / f"indi-{name}.json" for name in ("aim", "cooler", "night"))
    camera = ekoscold.PretendRig(ekoscold.PRETEND, 0, rig.say)
    camera.target = round(camera.start) - 2         # two minutes at the ramp's 1 °C a minute
    states, over, got = [], threading.Event(), []

    def lose(going):
        rig.taken(3, going)
        rig.say("            the camera is disconnected in INDI")
        rig.sky.set(CAMERA, "CONNECTION", DISCONNECT="On")

    def runs():
        try:
            ekoscapture.until(lambda: "ready" in states, 900, "the camera to be cold")
            got.append(rig.shoot("--frames", 12, "--no-refocus", "--no-recentre", meanwhile=lose, limit=900))
            ekoscapture.until(lambda: states[-1] == "ready", 600, "the camera to be cold again")
            got.append(rig.shoot("--frames", 3, "--no-refocus", "--no-recentre"))
        finally:
            over.set()
    going = threading.Thread(target=runs)
    going.start()
    indicam.hold(camera, rig.say, lambda state, **_: state and states.append(state), lambda: None, lambda: True, lambda: None, over.is_set)
    going.join()
    rig.step("cooled, held, cooled again after the loss, warmed", states.count("ready") == 2 and states[-2:] == ["warming", "ended"], states)
    for name, (code, _, rows, heads), count in zip(("the run went on over the loss", "a run after it"), got, (12, 3)):
        rig.step(name, code == 0 and len(rows) == count, f"{len(rows)} taken, exit {code}; sensor {[h.get('CCD-TEMP') for _, h in heads]}")
    rig.step("the last run's frames were all cold", len(got) == 2 and got[1][3]
             and all(abs(h["CCD-TEMP"] - camera.target) <= 0.5 for _, h in got[1][3]))


def fault(rig):
    """The cooler runs away in the middle of a night with nobody there: the guard shuts it off, the night puts it right once by
    itself (keeper.mend, with the pretend camera's own power cut and look), cools it again and the frames go on. A second is left shut."""
    import altair
    import ekoscold
    import indicam
    import keeper
    from interface import Refusal
    altair.FAULT_FILE, keeper.RECOVERY = str(rig.home / "cooler-fault.json"), rig.home / "cooler-recovery.json"
    for left in (Path(altair.FAULT_FILE), keeper.RECOVERY):
        left.unlink(missing_ok=True)
    altair.FAULT_REST_S, indicam.PORT, indicam.STEADY_S = 20, 7624, 20.0
    indicam.AIM_FILE, indicam.WATCH_FILE, indicam.NIGHT_FILE = (rig.home / f"indi-{name}.json" for name in ("aim", "cooler", "night"))
    states, over, got, told, target, kinds = [], threading.Event(), [], [], [], []

    class Look:
        """The pretend camera looked at with its cooler off, in the place of the maker's library."""
        def __enter__(self):
            self.client, self.cam = indi.Indi("127.0.0.1", indicam.PORT), CAMERA
            indicam.join(self.client, self.cam)
            self.client.pump(2)
            return self

        def __exit__(self, *_):
            self.client.set(self.cam, "CONNECTION", DISCONNECT="On")
            self.client.close()

        def temperature(self):
            return indicam.temperature(self.client, self.cam)

        def tec_power(self):
            return (0.0, 0.0) if self.client.get(self.cam, "CCD_COOLER", "COOLER_ON") == "Off" else (0.3, 0.05)

    look, altair.COOLER_REST_S = altair.seen_off, 5.0
    altair.seen_off = lambda sleep=time.sleep: look(sleep, Look)

    def reset(say=print):
        cams[-1].cut_power().join()
        time.sleep(3)
        return True
    keeper.reset, cams = reset, []

    def hold():
        camera = ekoscold.PretendRig(ekoscold.PRETEND, 0, rig.say)
        cams.append(camera)
        target.append(round(camera.start) - 2)      # from where it is each time: two minutes, not twenty
        camera.target = target[-1]

        def note(state, **_):
            if state:
                states.append(state)
                if state == "ready":
                    keeper.recovery_is("ready")
        indicam.hold(camera, rig.say, note, lambda: None, lambda: True, lambda: None, over.is_set)

    def run_away():
        rig.say("            the cooler goes for 12 degrees colder than it was told")
        rig.sky.set(CAMERA, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)      # at once, as the real one fell, not by the ramp
        rig.sky.set(CAMERA, "CCD_TEMPERATURE", CCD_TEMPERATURE_VALUE=target[-1] - 12)

    def runs():
        try:
            ekoscapture.until(lambda: "ready" in states, 900, "the camera to be cold")
            got.append(rig.shoot("--frames", 3, "--no-refocus", "--no-recentre"))
            run_away()
            ekoscapture.until(lambda: states.count("ready") == 2, 900, "the camera to be put right and cold again")
            got.append(rig.shoot("--frames", 3, "--no-refocus", "--no-recentre"))
            run_away()
            ekoscapture.until(lambda: states[-1] == "stays shut", 300, "the second fault to end it")
        finally:
            over.set()
    going = threading.Thread(target=runs)
    going.start()
    try:
        indicam.again_after_fault(hold, lambda state, **_: states.append(state), lambda kept: kinds.append(kept["kind"]) or keeper.mend(kept, rig.say, tell=told.append),
                                  indicam.driver_back)
    except Refusal as why:
        states.append("stays shut")
        rig.say(f"            {why.message}")
    going.join()
    kept = altair.fault_latched() or {}
    rig.step("both were kept as runaways", kinds == [altair.RUNAWAY] * 2, kinds)
    rig.step("the first runaway put right and the camera cold again", states.count("ready") == 2 and states.count("recovering") == 2, states)
    rig.step("the second within 12 hours left shut, the phone told", states[-1] == "stays shut" and kept.get("kind") == altair.RUNAWAY
             and not kept.get("cleared_at") and "stays off" in told[-1], told)
    for name, cold, (code, _, rows, heads) in zip(("frames before it", "frames after it"), target, got):
        rig.step(name, code == 0 and len(rows) == 3 and all(abs(h["CCD-TEMP"] - cold) <= 0.5 for _, h in heads),
                 f"{len(rows)} taken, exit {code}; sensor {[h.get('CCD-TEMP') for _, h in heads]}")
    rig.step("both runs were made", len(got) == 2)


RUNS = {"guided": guided, "moves": moves, "filters": filters_in_turn, "refocus": refocus, "meridian": meridian, "ends": ends, "darks": darks, "others": others, "tests": tests, "night": night, "drift": drift, "fault": fault}


def prepare(part):
    """The part's own home, its settings and what its rig already knows, before the seal closes round it."""
    home, site = home_of(part), ekospolar.sky_at(config.example()["site"], RA + PARTS[part] * 15)
    ekoscapture.prepare_night(site, home, instance_of(part))
    display = f":{90 + instance_of(part)}"
    if not any(f"Xvfb {display} " in line for line in subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout.splitlines()):
        Path(f"/tmp/.X{display[1:]}-lock").unlink(missing_ok=True)      # left by a run that was stopped
    data = home / "rig"
    shutil.rmtree(data, ignore_errors=True)
    (data / "cache").mkdir(parents=True)
    (home / "pretend").mkdir(exist_ok=True)
    (home / "pretend" / "hidraw.py").write_text(WHEEL)
    (home / "wheel.json").unlink(missing_ok=True)
    (home / "site.json").write_text(json.dumps(site))
    (data / "config.toml").write_text(settings(site, phd2.PORT + instance_of(part) - 1))


def run(part, say=print):
    with Rig(part, say) as rig:
        know = ("import sys, time; sys.path.insert(0, sys.argv[1])\nimport filepaths, filters, json\n"
                f"filters.save({{'focused_for': {{'filter': 'L', 'when': time.time()}}, 'measurements': [{{'filter': 'Ha', 'offset': {OFFSET}, "
                "'night': f'2026-12-0{n}', 'approach': 'in', 'temperature_c': 5} for n in (1, 2, 3)]})\n"
                "log = filepaths.focus_log(); log.parent.mkdir(parents=True, exist_ok=True)\n"
                "log.write_text(json.dumps({'time': time.time() - 1800, 'hfr': 2.0, 'ended_hfr': 2.0, 'position': None}) + '\\n')\n")
        subprocess.run([sys.executable, "-c", know, str(config.SRC)], env=rig.env, check=True)
        RUNS[part](rig)
        return rig.wrong


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--part", choices=list(PARTS), required=True)
    args = parser.parse_args()
    if os.environ.get("TY_POLAR_SEALED") != "1":
        prepare(args.part)
        sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home_of(args.part)))
    from interface import Refusal
    try:
        wrong = run(args.part)
    except (Refusal, RuntimeError, TimeoutError, subprocess.SubprocessError, OSError) as why:
        sys.exit(f"FAILED: {getattr(why, 'message', why)}")
    print("PASSED" if not wrong else f"NOT PASSED: {'; '.join(wrong)}", flush=True)
    sys.exit(1 if wrong else 0)


if __name__ == "__main__":
    main()
