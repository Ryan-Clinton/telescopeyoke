#!/usr/bin/env python3
"""Our own KStars (kstarsdev.py) on the real mount and camera, for the two tools
built into its Ekos: the bolt guide and True home.

    ./ty ekosmount bolts       polar alignment: three pictures, our moves between them, then the
                               guide follows the bolts live and says each picture's numbers aloud,
                               "up 1.2 east 2.3"; until it is stopped, or --minutes
    ./ty ekosmount bolts --hands-off   the measurement alone: the night's polar check, kept for ./ty readiness
    ./ty ekosmount bolts --learn   first its learning program (half turns, which show how far a turn
                               moves this mount), then turns by amount; `./ty ekosmount turned` after
                               each one, `voice` and `quiet` for the spoken numbers, `learn` to learn again
    ./ty ekosmount bolts --still 10 --learn --fresh   to qualify a build (KSTARS_APP): first ten minutes with the bolts left
                               alone, which the numbers have to sit out; then the learning, what is known of the mount put aside
    ./ty ekosmount home        True home: measures where home really is, drives there, sets home
                               there and checks it (--measure: stop once measured)
    ./ty ekosmount goto M52    Ekos slews there and centres it by its own pictures; the limits, the Sun
                               and the skyline are checked here first (--sim takes several targets)
    ./ty ekosmount focus       focusing by ear: Ekos says how large the stars are, smaller as they
                               sharpen; --guide the guide scope's camera, --sweep the motor
                               through focus and back
    ./ty ekosmount bolts --sim (home --sim)   the same on a pretend mount, camera and sky:
                               EQMod in its own simulation, in ekospolar.py's sealed network

The mount is EQMod's (./ty indimount serve), the camera is handed to INDI as Ekos's
focus has it (ekos.with_camera). Every place is checked against the limits, the Sun
and the skyline before the first move; the motion lock stops KStars and the mount.
True home needs our EQMod, which can set home: `[mount] eqmod_driver` in config.toml.
"""
import argparse
import contextlib
import json
import math
import mmap
import os
import re
import shutil
import signal
import sqlite3
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

import bigwindows
import config
import ekos
import ekoshome
import ekospolar
import kstarsdev
import kstarswindow
import skylineexport
from interface import Refusal

EQMOD = "EQMod Mount"
PROFILE = "TY mount"
MOUNT_PORT, PORT = 7624, 7625           # indimount serve's server; the focuser's, which the camera joins
SCOPE = ("Sky-Watcher", "150P", 150)
SIM_DRIVER = kstarsdev.HOME / "indi-1.9.9/indi_eqmod_pretend"     # EQMod 1.2 on the libraries kept from INDI 1.9.9
SLACK_DRIVER = SIM_DRIVER.with_name("indi_eqmod_pretend_slack")      # the same with slack in its gears, and the cure our EQMod has for it
INDEXES = range(4107, 4113)             # for the 183M's 67' x 45' field: quads from 22'
# What the pretend mount is out by: home on each axis, then the polar axis east of the pole and too high, degrees.
PRETEND = (-3.2, 2.4, 0.5, -0.4)
PICTURE_WAY = 1                         # which way INDI's camera simulator counts its rotation


def home_folder(sim):
    # TY_SIM_NAME: a folder of its own for a run beside another.
    return (config.DATA / "cache" / ("ekosmount-sim" + os.environ.get("TY_SIM_NAME", "")) if sim else
            config.DATA / "cache/ekosmount")


def kstars(home, sim):
    """The command that starts our KStars: seen and heard, or in the simulator silent and
    offscreen (TY_SIM_WINDOW=1: on the X display it is given, to look at)."""
    app = home / ".var/app" / ekospolar.APP
    show = (["--env=QT_QPA_PLATFORM=xcb", "--socket=x11"] if sim and os.environ.get("TY_SIM_WINDOW") else
            ["--env=QT_QPA_PLATFORM=offscreen"] if sim else
            ["--socket=wayland", "--socket=x11", "--device=dri", "--filesystem=xdg-run/speech-dispatcher"])
    return ["flatpak", "build", "--die-with-parent", "--share=network", "--share=ipc", "--socket=session-bus", *show,
            *(kstarswindow.environment() if sim else []),
            f"--filesystem={kstarsdev.HOME}", f"--filesystem={home}", "--env=LD_LIBRARY_PATH=/app/lib",
            f"--env=HOME={home}", f"--env=XDG_CONFIG_HOME={app / 'config'}", f"--env=XDG_DATA_HOME={app / 'data'}",
            *([f"--env=SPEECHD_ADDRESS={os.environ['SPEECHD_ADDRESS']}"] if sim and "SPEECHD_ADDRESS" in os.environ else []),
            f"--env=XDG_CACHE_HOME={app / 'cache'}", str(kstarsdev.APP), "kstars"]


def set_profile(path, camera, camera_label, scope):
    """Our profile and its optical train in KStars's database (KStars closed). `scope`: (vendor,
    model, aperture, focal length)."""
    vendor, model, aperture, focal = scope
    db = sqlite3.connect(path)
    try:
        for (old,) in db.execute("select id from profile where name=?", (PROFILE,)).fetchall():
            for (train,) in db.execute("select id from opticaltrains where profile=?", (old,)).fetchall():
                db.execute("delete from opticaltrainsettings where opticaltrain=?", (train,))
            for table, column in (("driver", "profile"), ("opticaltrains", "profile"), ("profilesettings", "profile"),
                                  ("profile", "id")):
                db.execute(f"delete from {table} where {column}=?", (old,))
        profile = db.execute("insert into profile (name, host, port, autoconnect, guidertype, indihub, portselector, "
                             "driversource) values (?, 'localhost', ?, 1, 0, 0, 0, 'system')", (PROFILE, PORT)).lastrowid
        for label, role in ((EQMOD, "Mount"), (camera_label, "CCD")):
            db.execute("insert into driver (label, role, profile) values (?, ?, ?)", (label, role, profile))
        if not db.execute("select id from telescope where Vendor=? and Model=? and FocalLength=?",
                          (vendor, model, focal)).fetchone():
            db.execute("insert into telescope (Vendor, Aperture, Model, Type, FocalLength) values (?, ?, ?, 'Newtonian', ?)",
                       (vendor, aperture, model, focal))
        train = db.execute("insert into opticaltrains (profile, name, mount, dustcap, lightbox, scope, reducer, rotator, "
                           "focuser, filterwheel, camera, guider) values (?, 'Primary', ?, '--', '--', ?, 1.0, '--', '--', "
                           "'--', ?, '--')", (profile, EQMOD, f"{vendor} {model} {focal:g}@F/{focal / aperture:.1f}",
                                              camera)).lastrowid
        db.execute("insert into profilesettings (profile, settings) values (?, ?)",
                   (profile, json.dumps({str(n): train for n in range(7)}).encode()))
        db.commit()
    finally:
        db.close()


def prepare(site, home, sim, centring=False, guide=False):
    """KStars's own home for this: settings, star indexes, the profile."""
    app = home / ".var/app" / ekospolar.APP
    stars = app / "data/kstars/astrometry"
    stars.mkdir(parents=True, exist_ok=True)
    for n in INDEXES:                   # those another command fetched already
        path = stars / f"index-{n}.fits"
        for kept in (ekospolar.HOME / ".var/app" / ekospolar.APP / "data/kstars/astrometry" / path.name,
                     config.DATA / "cache" / path.name):
            if not path.exists() and kept.exists():
                try:
                    os.link(kept, path)
                except OSError:         # kept on another disk
                    shutil.copyfile(kept, path)
    ekospolar.prepare(site, home)
    ekos.keep_drivers(app / "config/kstarsrc")
    if centring:        # corrects by a second slew, never a sync: a sync would move the home EQMod holds
        with open(app / "config/kstarsrc", "a", encoding="utf-8") as settings:
            settings.write(f"\n[Align]\nAstrometryDifferentialSlewing=true\nAlignAccuracyThreshold={CENTRED}\n")
    book = app / "data/kstars/userdb.sqlite"
    if not book.exists():
        shutil.copy(Path(os.environ.get("TY_USERDB") or ekos.USERDB), book)
    if not sim:                         # KStars's own scheduler and True home keep above it too
        skylineexport.into_kstars(book, skylineexport.surveys())
    if sim:
        set_profile(book, "CCD Simulator", "CCD Simulator", ("Sample", "Guide", 50, 300))
    elif guide:
        import guider
        import phd2
        set_profile(book, phd2.GPCAM_DEVICE, "Altair", ("Orion", "Guide", 50, round(guider.FOCAL_MM)))
    else:
        import indicam
        set_profile(book, indicam.listed(), "Altair", (*SCOPE, round(config.focal_length())))


# --- the pretend mount, camera and sky ------------------------------------

def picture_turn(hour_angle, dec, east, high, latitude):
    """How far a camera's picture is turned, in degrees from north towards east, by the mount's axis being EAST of
    the pole and too HIGH; the place is where it really points. The sums of our EQMod's Pretend()."""
    import numpy as np
    h, d, lat, a = (math.radians(x) for x in (hour_angle, dec, latitude, east))

    def level(tilt):                    # from an axis at this height to north, up and east
        return np.array([[-math.sin(tilt), 0, math.cos(tilt)], [math.cos(tilt), 0, math.sin(tilt)], [0, -1, 0]])
    base = np.array([[math.cos(a), 0, -math.sin(a)], [0, 1, 0], [math.sin(a), 0, math.cos(a)]])
    up = level(lat).T @ base @ level(lat + math.radians(high)) @ np.array([0, 0, 1])    # towards the mount's own pole
    north = np.array([-math.sin(d) * math.cos(h), -math.sin(d) * math.sin(h), math.cos(d)])
    return math.degrees(math.atan2(up @ np.array([math.sin(h), -math.cos(h), 0]), up @ north))


class Pretend:
    """EQMod in simulation on the mount's port, and INDI's camera simulator beside it: the picture
    is of where the pretend mount really points (our EQMod's EQUATORIAL_PE, from the `sky` file)."""

    def __init__(self, home, site, say=print, slack=0, forgets=False):
        """`slack`: degrees of it in the RA gears, and EQMod told of it, as `indimount serve` tells the real one. `forgets`: EQMod
        as it is without our change, which forgets which way a GoTo went."""
        import indi
        import indimount
        import mount
        self.sky, self.site = home / "sky", site
        self.ending, self.turning = threading.Event(), None
        self.set(*PRETEND)
        (home / ".indi").mkdir(parents=True, exist_ok=True)
        (home / ".indi/ParkData.xml").unlink(missing_ok=True)
        camera, self.fifo = home / "camera", home / "fifo"
        camera.write_text("#!/bin/sh\nexec flatpak build --die-with-parent --share=network --env=LD_LIBRARY_PATH=/app/lib "
                          f"--env=GSCDAT=/app/share/GSC --filesystem={home} --env=HOME={home} '{kstarsdev.APP}' "
                          "indi_simulator_ccd\n")
        camera.chmod(0o755)
        if not self.fifo.exists():
            os.mkfifo(self.fifo)
        env = dict(os.environ, PRETEND_SKY=str(self.sky), PRETEND_SLACK=str(slack), **({"PRETEND_FORGETS": "1"} if forgets else {}))
        self.servers = [subprocess.Popen(["indiserver", "-p", str(port), "-u", str(home / f"{port}.sock"), *more], env=env,
                                         stdout=open(home / f"{port}.log", "w"), stderr=subprocess.STDOUT)
                        for port, more in ((MOUNT_PORT, [str(SLACK_DRIVER if slack else SIM_DRIVER)]), (PORT, ["-f", str(self.fifo), str(camera)]))]
        try:
            time.sleep(1.5)
            self.indi = client = indi.Indi(port=MOUNT_PORT)
            client.wait_for(EQMOD, "SIMULATION", 10)
            client.set(EQMOD, "DEVICE_AUTO_SEARCH", INDI_DISABLED="On")
            client.set(EQMOD, "DEVICE_PORT", PORT="/dev/null-no-mount")
            client.set(EQMOD, "SIMULATION", ENABLE="On")
            client.pump(0.5)
            if client.get(EQMOD, "SIMULATION", "ENABLE") != "On":
                sys.exit("EQMod would not go into simulation")
            place = site["latitude"], site["longitude"]
            hand = indimount.IndiHandset(client, lambda: mount.true_sidereal(site), site=place)
            hand.simulation_ok = True
            hand.set_site(*place)
            client.set(EQMOD, "POLLING_PERIOD", PERIOD_MS="250")
            if slack and not indimount.kept_slack(client, slack):
                sys.exit("the pretend EQMod would not take the slack")
            self.scope = mount.Mount(handset=hand, watch=False)
            say("  a pretend mount: home out by {:+.1f}° and {:+.1f}°, its axis {:+.2f}° east of the pole and "
                "{:+.2f}° too high".format(*PRETEND))
        except BaseException:
            self.close()
            raise

    def stars(self, wide=9, swings=False):
        """Stars some pixels across, as in a real picture: with no focuser beside it the simulator's are of
        two or three pixels in all, and KStars's live solver finds too few. `swings`: the picture upside down
        with the tube on the other side, as a real one; this camera is not told the side, and PHD2 was then steered by a picture that had not turned."""
        self.swings = swings
        import indi
        camera = indi.Indi(port=PORT)
        camera.wait_for("CCD Simulator", "SIM_FOCUSING", 20)
        camera.set("CCD Simulator", "SIM_FOCUSING", SIM_SEEING=wide)
        camera.pump(1)
        camera.close()
        self.turning = threading.Thread(target=self._turn_pictures, daemon=True)
        self.turning.start()

    def _turn_pictures(self):
        """The camera's pictures turned as the axis moves: by that our KStars tells a bolt from the mount's own movement
        in RA (27 December 2026: they never turned, so a bolt was taken for the mount moving and the guide stuck)."""
        import indi
        import mount
        camera, truth, given = indi.Indi(port=PORT), indi.Indi(port=MOUNT_PORT), None
        try:
            while not self.ending.is_set():
                truth.pump(0.5)
                ra, dec = (truth.get(EQMOD, "EQUATORIAL_PE", name) for name in ("RA_PE", "DEC_PE"))
                if ra is None or dec is None:
                    continue
                turn = picture_turn(mount.true_sidereal(self.site) - float(ra) * 15, float(dec), *self.now[2:],
                                    self.site["latitude"])
                if self.swings and truth.get(EQMOD, "TELESCOPE_PIER_SIDE", "PIER_EAST") == "On":
                    turn += 180
                if given is None or abs(turn - given) > 0.003:
                    camera.set("CCD Simulator", "SIMULATOR_SETTINGS", SIM_ROTATION=mount.wrap(PICTURE_WAY * turn))
                    given = turn
                camera.pump(0.05)
        except (OSError, indi.IndiError):
            pass                        # the servers have been stopped
        finally:
            camera.close()
            truth.close()

    def cloud(self, seconds, say):
        """No stars in the camera's pictures for this long, from now."""
        import indi

        def cover(faintest, word):
            camera = indi.Indi(port=PORT)
            camera.wait_for("CCD Simulator", "SIMULATOR_SETTINGS", 20)
            was = camera.get("CCD Simulator", "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG")
            camera.set("CCD Simulator", "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=faintest)
            camera.pump(1)
            camera.close()
            say(f"  the pretend cloud is {word}")
            return was
        before = cover(0, "over")
        threading.Timer(seconds, cover, (before, "gone")).start()

    def cloud_waited_out(self, session, error, say):
        """Whether the picture under the cloud was taken again until it cleared, and the other two kept."""
        log = (session.home / "kstars.log").read_text(errors="replace")
        failed, stopped = log.count("PAA: Solver failed"), log.count("PAA: Stopping")
        off = error["az"] - self.now[2] * 60, error["alt"] - self.now[3] * 60
        good = failed > 3 and not stopped and max(map(abs, off)) < 5
        say(f"  {'ok' if good else 'NO'}   {failed} pictures lost to cloud, given up {stopped} times; "
            f"the axis measured to {off[0]:+.1f}' and {off[1]:+.1f}'")
        return good

    def set(self, ra, dec, east, high):
        self.now = [ra, dec, east, high]
        part = self.sky.with_suffix(".part")
        part.write_text(f"{ra} {dec} {east} {high}\n")
        part.rename(self.sky)

    def close(self):
        self.ending.set()
        if self.turning:
            self.turning.join(5)
        for server in self.servers:
            server.terminate()
            server.wait(10)


# --- the two jobs ----------------------------------------------------------

GOAL = 3.0              # arcminutes in all: what the guide itself calls good
ORDERS = {"learn": ("polar_bolt_tune", {"value": True}), "turned": ("polar_bolt_turned", {}),
          "voice": ("align_set_all_settings", {"pAHSpeak": True, "ekosVoice": "English (Great Britain)"}), "quiet": ("align_set_all_settings", {"pAHSpeak": False})}


def order(home, word):
    """Leave a word for the guide that is running: the bolt was turned, learn the mount, speak or be quiet."""
    with open(home / "orders", "a", encoding="utf-8") as orders:
        orders.write(word + "\n")


def by_button(home, word):
    """The same as an order, or for a KStars that takes none (the guide as it is offered) its own button, pressed."""
    if built_with(ORDERS[word][0]):
        return order(home, word)
    for name in ("Align", "Polar Alignment"):
        kstarswindow.show(name)
    try:
        kstarswindow.press({"learn": "Learn my mount", "turned": "I have turned it"}[word])
    except Exception as error:      # noqa: BLE001
        # The press that ends it all is done but never answered. Whether it was is seen from what the guide says next, which is waited for.
        if "No such object path" not in str(error):
            raise


class Guide:
    """The guide's words as they change, and the orders left for it by another command."""

    def __init__(self, session, say):
        self.session, self.say, self.at, self.last, self.words = session, say, len(session.live.said), None, ""
        self.errors, self.asked = [], []        # (when, azimuth, altitude, in all: arcminutes), (when, words)
        self.lost = []                          # when a picture gave no figures
        self.slips = []                         # (when, how far the mount itself has moved in RA, arcminutes), as KStars logs it
        (session.home / "orders").write_text("")
        self.orders = open(session.home / "orders", encoding="utf-8")

    def look(self):
        for line in self.orders:
            if line.strip() in ORDERS:
                kind, payload = ORDERS[line.strip()]
                self.session.live.tell(kind, **payload)
        said = self.session.live.said
        while self.at < len(said):
            kind, payload = said[self.at]
            self.at += 1
            # Ekos's own figures: whether they are also spoken has nothing to do with the bolts. Less than none: a picture without.
            if kind == "new_polar_state" and payload.get("updatedError", 0) < 0:
                self.lost.append(round(time.time(), 1))
            if kind == "new_polar_state" and payload.get("updatedError", -1) >= 0:
                self.errors.append((round(time.time(), 1), *(round(payload[k] * 60, 2) for k in
                                                             ("updatedAZError", "updatedALTError", "updatedError"))))
            text = (payload.get("message") or "") if kind == "new_polar_state" else ""
            if not re.search(r"Turn the|Both are good|Hands off|No stars", text):
                continue
            self.words = text
            plain = re.sub(r"[\d.]+'|[\d.]+°", "", text)         # the figure to go changes with every picture
            if plain != self.last:
                self.last = plain
                self.asked.append((round(time.time(), 1), text))
                self.say("  " + " / ".join(text.splitlines()))


def built_with(word):
    """Whether the KStars that is run has this name in it: the piece offered to KStars has no orders of ours, and no voice."""
    with open(kstarsdev.APP / "files/bin/kstars", "rb") as file, mmap.mmap(file.fileno(), 0, access=mmap.ACCESS_READ) as inside:
        return inside.find(word.encode()) >= 0 or inside.find(word.encode("utf-16-le")) >= 0


def own_list(home):
    return home / ".var/app" / ekospolar.APP / "data/kstars/mypolaralignbolts.json"


def middle(errors, column):
    return statistics.median(e[column] for e in errors)


MOST_GAP_S = 60     # without a figure for longer, what they did meanwhile is not known


def sat_still(errors, say, minutes=0, lost=0):
    """Whether both figures stayed within 1' of where they began, by the middle of each five pictures, over at least `minutes`."""
    span = errors[-1][0] - errors[0][0] if errors else 0
    gap = max((b[0] - a[0] for a, b in zip(errors, errors[1:])), default=0)
    if len(errors) < 10 or span < minutes * 60 or gap > MOST_GAP_S:
        say(f"  FAIL the bolts left alone: {len(errors)} figures over {span / 60:.1f} of {minutes:g} min, the longest gap {gap:.0f} s, "
            f"{lost} pictures without one: too few to say")
        return False
    began = [middle(errors[:5], n) for n in (1, 2)]
    moved = [max((middle(errors[i:i + 5], n) - was for i in range(len(errors) - 4)), key=abs) for n, was in zip((1, 2), began)]
    worst = [max((e[n] - was for e in errors), key=abs) for n, was in zip((1, 2), began)]
    # A motorised corrector acts on single pictures, so one far out counts too: a camera's own scatter gives about 0.4'.
    good = max(map(abs, moved)) <= 1 and max(map(abs, worst)) <= 2
    say(f"  {'ok  ' if good else 'FAIL'} bolts left alone for {span / 60:.1f} min: the figures moved by {moved[0]:+.1f}' in azimuth, "
        f"{moved[1]:+.1f}' in altitude at most (single pictures {worst[0]:+.1f}', {worst[1]:+.1f}'; {len(errors)} of them, {lost} without figures)")
    return good


def stood_still(session, scope, guide, seen, say, minutes=1):
    """The mount not tracking for a minute, the bolts untouched: 15' of sky go by, and none of it may be taken for a turned bolt. On
    26 December 2026 the real one stood still for two after a slew, and the left-right figure ran from -12' to +34'."""
    def figures():
        """The middle of the next five pictures'."""
        since = len(guide.errors)
        follow(session, scope, 2, seen, lambda: guide.look() or len(guide.errors) >= since + 5)
        return [middle(guide.errors[since:], n) for n in (1, 2)] if len(guide.errors) >= since + 5 else None
    before = figures()
    was = middle(guide.slips[-5:], 1) if guide.slips else None
    since = len(guide.errors)
    scope.tracking(False)
    try:
        why = follow(session, scope, minutes, seen, lambda: guide.look())
    finally:
        scope.tracking(True)
    began, stopped = len(guide.slips), len(guide.errors) - since
    after = figures()
    if not before or not after or not stopped or why == "KStars was closed":
        say(f"  FAIL not tracking for a minute: too few pictures gave figures to say ({stopped} while it was stopped)")
        return False
    slip = abs(middle(guide.slips[began:], 1) - was) if guide.slips[began:] and was is not None else 0
    if not 12 * minutes <= slip <= 18 * minutes:        # Ekos's own measure, so that an order that did nothing is no pass
        say(f"  FAIL not tracking for a minute: by the pictures the mount fell {slip:.1f}' behind, not {15 * minutes:g}'. Nothing was tested")
        return False
    crept = [b - a for a, b in zip(before, after)]
    good = max(map(abs, crept)) <= 1
    say(f"  {'ok  ' if good else 'FAIL'} not tracking for {minutes:g} min ({slip:.1f}' behind by the pictures, {stopped} of them meanwhile), "
        f"bolts untouched: the figures moved by {crept[0]:+.1f}' and {crept[1]:+.1f}'")
    return good


def turns_made(guide, rates):
    """The turns asked for by amount once learning was over: what each should have moved the axis by (arcminutes: least, as when slack
    came first, and most) and what it did, by the picture each instruction was given on: the guide waits for two that agree."""
    import boltsim
    made, last = [], {}
    for n, (when, text) in enumerate(guide.asked):
        ask = boltsim.told(text)
        if not ask or ask == "done":
            continue
        (axis, sign), much = boltsim.BOLTS[ask[0]], ask[2]
        turned_back, last[axis] = last.get(axis) != sign * ask[1], sign * ask[1]
        rest = [(at, words) for at, words in guide.asked[n + 1:]]
        hands_off = next((at for at, words in rest if "Hands off" in words), rest[0][0] if rest else math.inf)
        ended = next((at for at, words in rest if at > hands_off), math.inf)
        column = 1 if axis == "az" else 2
        before = [e for e in guide.errors if e[0] <= when + 0.5][-1:]
        after = [e for e in guide.errors if hands_off < e[0] <= ended + 0.5][-1:]
        # One asked just before the learning began was never made.
        if text.startswith("Learning") or rest and rest[0][1].startswith("Learning") or much is None or axis not in rates or not before or not after:
            continue
        rate, slack = rates[axis]
        most = rate * much * 60
        made.append({"axis": axis, "turn": much, "least": round(max(0, most - slack * rate * 60 * turned_back), 1), "most": round(most, 1),
                     "moved": round(abs(middle(after, column) - middle(before, column)), 1)})
    return made


def judge(result, guide, home, args, say):
    """What a run on the bolts has shown, by Ekos's own figures and what the guide kept; not by whether anything was spoken."""
    good = []

    def check(ok, text):
        good.append(bool(ok))
        say(f"  {'ok  ' if ok else 'FAIL'} {text}")
    last = guide.errors[-5:]
    if last:
        az, alt, total = (middle(last, n) for n in (1, 2, 3))
        result["final"] = {"az": az, "alt": alt, "total": total}
        check(total <= GOAL, f"at the end {total:.1f}' from the pole in all (azimuth {az:+.1f}', altitude {alt:+.1f}')")
    else:
        check(False, "no figure came from Ekos while the bolts were followed")
    if args.learn:
        mine = own_list(home)
        now = next((m for m in json.loads(mine.read_text())["mounts"] if m["name"] == args.mount), {}) if mine.exists() else {}
        rates = {}
        for axis, short, name in (("azimuth", "az", "left-right"), ("altitude", "alt", "up-down")):
            this_run = [line for line in result["guide"] if "learned" in line and "not learned" not in line and f" {axis} " in line]
            each = now.get(axis, {}).get("degreesPerTurnEachWay") or []
            check(this_run and len(each) == 2, f"the {name} bolts " + (f"learned: {' and '.join(f'{abs(e):.2f}' for e in each)}° a turn, one "
                  "way and the other" if this_run and len(each) == 2 else "were NOT learned in this run"))
            if this_run and len(each) == 2:
                rates[short] = abs(now[axis]["degreesPerTurn"]), now[axis].get("slackTurns", 0)
        result["turns"] = turns_made(guide, rates)
        for short, name in (("az", "left-right"), ("alt", "up-down")):
            mine = [t for t in result["turns"] if t["axis"] == short]
            for t in mine:
                t["as_said"] = 0.75 * t["least"] <= t["moved"] <= 1.25 * t["most"]
            say(f"       {name} turns by amount: " + ("; ".join(f"{t['turn']:g} moved it {t['moved']:g}' ({t['least']:g} to {t['most']:g}' expected"
                f"{'' if t['as_said'] else ', NOT within a quarter'})" for t in mine) or "none was asked for"))
            if mine:
                check(any(t["as_said"] for t in mine), f"a {name} turn did what the guide said, within a quarter")
    result["passed"] = all(good)
    return all(good)


def put_back(aside, home, mount, say):
    """--fresh put what was known of the mount aside; a run that learned nothing in its place gives it back."""
    if aside and not learned(home, mount):
        aside.replace(own_list(home))
        say("  Nothing new was learned: what was known of the mount is back")


def learned(home, mount, listed=None):
    """What the guide's learning program found for this mount: a line for each axis, beside its list."""
    data = own_list(home)
    if not data.exists():
        return []
    listed = listed or kstarsdev.APP / "files/share/kstars/polaralignbolts.json"    # of the KStars that is run, not of the tree

    def axes(path):
        return next((m for m in (read(path) or {"mounts": []})["mounts"] if m["name"] == mount), {})
    mine, theirs, lines = axes(data), axes(listed), []
    for axis, name in (("altitude", "Up-down"), ("azimuth", "Left-right")):
        if rate := mine.get(axis, {}).get("degreesPerTurn"):
            known = theirs.get(axis, {})
            was = f"the list says {abs(known['degreesPerTurn']):.2f}°" if known.get("degreesPerTurn") else "the list has no figure"
            lines.append(f"{name} bolts ({known.get('thread', 'thread not known')}): {abs(rate):.2f}° a turn, {was}; "
                         f"{mine[axis].get('slackTurns', 0):.2f} of a turn of slack")
    return lines


def keep_reading(scope):
    """Take in what EQMod has sent us: left unread, two minutes of it fills the link, and its server then holds
    EQMod back for everyone, KStars too (26 December 2026: the pretend sky stood still under turning bolts)."""
    if client := getattr(scope.s, "c", None):
        client.pump(0.01)


def read(path):
    return json.loads(path.read_text()) if path.exists() else None


def follow(session, scope, minutes, seen, done=lambda: False):
    """KStars's log line by line into `seen` until done(); why it ended otherwise, or None."""
    end = time.monotonic() + minutes * 60
    while not done():
        scope.still_allowed()           # the motion lock
        keep_reading(scope)
        if session.kstars.poll() is not None:
            return "KStars was closed"
        if time.monotonic() > end:
            return f"{minutes:g} minutes were up"
        while (line := session.log.readline()).endswith("\n"):
            seen(line)
        time.sleep(0.2)
    return None


def camera_settings(args, pretend):
    return {} if pretend else {"alignBinning": "2x2", "alignGain": args.gain, "alignExposure": args.exposure}


PICTURE_S = 300     # seconds for one of the three to solve: our KStars waits out a cloud for 3.5 minutes, the others kept


# Degrees each turn to the east goes too far and comes back, so that it ends turning west, as tracking does. After
# a turn that ended east the tube stood still for nearly two minutes on 26 December 2026 while the motor took up
# 0.48 degrees of slack in RA, and the live guide read the drifting stars as the axis moving, 45' of it.
TAKE_UP = 1.0


def bolts(session, scope, site, skyline, args, say, pretend=None):
    """The three pictures, then the guide live until it is stopped."""
    import boltsim
    import mount
    import polaralign
    # Our KStars takes a picture that does not solve again, waiting longer each time. When it gives up, the
    # three are begun again from the first place, not the whole command (26 December 2026: the third had one
    # star, and the gap was lost).
    end = time.monotonic() + args.minutes * 60
    while True:
        hour_angle = mount.wrap(mount.true_sidereal(site) - scope.radec()[0])
        west = mount.over_pole(scope.axes()[1])
        planned = polaralign.positions(hour_angle, mount.wrap(scope.radec()[1]), west, site,
                                       args.step + TAKE_UP / 2, skyline)      # or refuses; the last a take-up further
        way = math.copysign(args.step, planned[1][0] - planned[0][0])
        settings = {"pAHExposure": args.exposure, "pAHRefreshAlgorithm": "Plate Solve", "kcfg_PAHAutoPACCorrection": False,
                    "kcfg_PAHAutoPark": False, "pAHBoltMount": args.mount, "pAHBoltHandsFree": not (args.learn or args.hands_off),
                    "pAHSpeak": not (args.learn or args.hands_off),
                    "pAHDirection": "West" if way > 0 else "East", **camera_settings(args, pretend)}
        turned = []

        def turn(n):
            if way < 0:                 # past it, then back the way it tracks
                polaralign.ra_only(scope, way - TAKE_UP)
                polaralign.ra_only(scope, TAKE_UP)
            else:
                polaralign.ra_only(scope, way)
            turned.append(way)
            if n == 2 and pretend and args.cloud:
                pretend.cloud(args.cloud, say)

        def meanwhile():
            scope.still_allowed()       # the motion lock
            keep_reading(scope)
        try:
            _, error = ekospolar.measure(session.live, turn, settings, say,
                                         timeout=PICTURE_S, step=round(abs(way)), meanwhile=meanwhile)
            break
        except TimeoutError as problem:
            session.live.tell("polar_stop")
            if time.monotonic() > end:
                raise
            say(f"  {problem}: cloud, or something in the way; starting the three pictures again")
            for back in turned:         # from the first place: every try turns the same way, further from the meridian
                polaralign.ra_only(scope, -back)
            time.sleep(3)
    say(f"  Ekos measures the axis: {ekospolar.words(error)} (+ is east, + is too high)")
    if not pretend:
        polaralign.keep_ekos(scope, site, error)
    if pretend and args.cloud:
        return pretend.cloud_waited_out(session, error, say)
    result = {"at": time.time(), "kstars": kstarsdev.installed(), "mount": args.mount, "latitude": site.get("latitude"), "measured": error,
              "numbers": [], "guide": [], "still": None, "known_before": read(own_list(session.home))}
    guide = Guide(session, say)
    session.live.tell("polar_refresh", value=args.exposure)

    def seen(line):
        if slip := re.search(r"the mount itself has moved (-?[\d.]+)' in RA", line):
            guide.slips.append((round(time.time(), 1), float(slip[1])))
        if "Bolt guide: learned" in line or "Bolt Guide:" in line:
            result["guide"].append(line.strip())
        if "Ekos says" in line:
            say("  " + line.split("says:")[-1].strip().strip('"'))
        if numbers := boltsim.heard(line):
            result["numbers"].append((round(time.time(), 1), *numbers))
    ordered = built_with(ORDERS["learn"][0])
    try:
        if args.still:
            say(f"  Hands off the bolts for {args.still:g} minutes")
            follow(session, scope, args.still + 2, seen, lambda: guide.look() or guide.errors and
                   guide.errors[-1][0] - guide.errors[0][0] >= args.still * 60)
            result["still"] = sat_still(guide.errors, say, args.still, len(guide.lost))
            result["stood_still"] = result["still"] and stood_still(session, scope, guide, seen, say)
            if not result["stood_still"]:
                result["ended"] = "the figures did not hold with the bolts left alone"
                say(f"  Stopped: {result['ended']}. Nothing is learned by them; what was known of the mount stays as it was.")
                return False
        if args.hands_off:
            result["ended"] = "hands off: the bolts are for another time"
            return True
        if args.learn and not built_with("pAHBoltMount"):
            say("  This KStars has no Bolt Guide: nothing to learn with")
        elif args.learn and (ordered or args.window):
            session.live.wait(boltsim.asked, 90, 0 if args.still else guide.at, "its first instruction")
            by_button(session.home, "learn")
        elif args.learn:
            say("  This KStars has only its own buttons: press Learn my mount in the Bolt Guide, and I have turned it after each turn.")
        if pretend and args.learn:
            return check_learning(session, scope, pretend, guide, args, result, seen, say)
        if pretend:
            return check_bolts(session, scope, pretend, guide, error, result, seen, say)
        say("  Following the bolts: the numbers are the way to go, in arcminutes. Close KStars or stop this job when done.")
        result["ended"] = follow(session, scope, args.minutes, seen, lambda: guide.look())
    finally:
        for line in learned(session.home, args.mount):
            say("  " + line)
        guide.look()
        if not pretend and guide.errors:        # where the bolts were left: the middle of the last five pictures
            polaralign.keep_ekos(scope, site, {"az": middle(guide.errors[-5:], 1), "alt": middle(guide.errors[-5:], 2)})
        if not pretend and built_with("pAHBoltMount") and not args.hands_off:      # here, as the run is ended by closing KStars or stopping the job
            judge(result, guide, session.home, args, say)
        elif not pretend or args.hands_off:     # Drift alone has no Bolt Guide to judge
            result["passed"] = bool(result["still"] and result.get("stood_still"))
        result.update(errors=guide.errors, lost=guide.lost, slips=guide.slips, asked=guide.asked, known_after=read(own_list(session.home)))
        if session.kstars.poll() is None:
            session.live.tell("polar_stop")
            time.sleep(2)
        keep(session.home / "last-bolts.json", result)
        if not pretend:                 # every one kept: the evidence for the request to KStars
            keep(session.home / "bolt-runs" / time.strftime("%Y%m%d-%H%M%S.json", time.localtime(result["at"])), result)
    return result["passed"]


def check_bolts(session, scope, pretend, guide, error, result, seen, say):
    """The simulator's: were the measurement and the live numbers right as the bolts were turned?"""
    cos = math.cos(math.radians(config.example()["site"]["latitude"]))
    ra, dec, east, high = pretend.now

    def near(az, alt, e, h):
        """Azimuth as a turn of the base, or on the sky."""
        return abs(alt - h * 60) < 1.5 and min(abs(az - e * 60 * k) for k in (1, cos)) < 1.5
    good = [near(error["az"], error["alt"], east, high)]
    say(f"  {'ok  ' if good[-1] else 'FAIL'} given {east * 60:+.0f}', {high * 60:+.0f}'")

    def figures():
        """Ekos's error by its next four pictures."""
        since = len(guide.errors)
        follow(session, scope, 1, seen, lambda: guide.look() or len(guide.errors) >= since + 4)
        return guide.errors[-1][1:3] if len(guide.errors) > since else (99, 99)
    for e, h in ((east / 2, high), (0.02, 0.03)):
        pretend.set(ra, dec, e, h)
        time.sleep(3)
        az, alt = figures()
        good.append(near(az, alt, e, h))
        say(f"  {'ok  ' if good[-1] else 'FAIL'} bolts turned to {e * 60:+.1f}', {h * 60:+.1f}': Ekos has {az:+.1f}', {alt:+.1f}'")
    # The mount stands still for a minute with the bolts untouched, as the real one did for two after its last slew on
    # 26 December 2026, when the left-right figure ran from -12' to +34'.
    before = guide.errors[-1][1:3] if guide.errors else (99, 99)
    pretend.indi.set(EQMOD, "TELESCOPE_TRACK_STATE", TRACK_OFF="On")
    try:
        follow(session, scope, 1, seen, lambda: guide.look())
    finally:
        pretend.indi.set(EQMOD, "TELESCOPE_TRACK_STATE", TRACK_ON="On")
    after = figures()
    crept = [b - a for a, b in zip(before, after)]
    good.append(max(map(abs, crept)) < 1)
    say(f"  {'ok  ' if good[-1] else 'FAIL'} not tracking for a minute (15'), bolts untouched: "
        f"the figures moved by {crept[0]:+.1f}' and {crept[1]:+.1f}'")
    return voice_agrees(guide, result, say) and all(good)


def voice_agrees(guide, result, say):
    """Where this KStars has the voice: whether its last words are Ekos's figures, as the way to go. Its own line, apart from the bolts'."""
    if not built_with("pAHSpeak"):
        return True
    if not result["numbers"] or not guide.errors:
        say("  FAIL the voice: nothing said (the bolts' results above do not depend on it)")
        return False
    at, up, over = result["numbers"][-1]
    _, az, alt, _ = min(guide.errors, key=lambda e: abs(e[0] - at))
    good = abs(up + alt) < 0.7 and abs(over + az) < 0.7     # from 10' it says whole ones
    say(f"  {'ok  ' if good else 'FAIL'} the voice: up {up:+.1f}, east {over:+.1f} for Ekos's {alt:+.1f}' and {az:+.1f}'")
    return good


SLIPS = (3, 9)          # turns of the learning, one on each pair of bolts


def check_learning(session, scope, pretend, guide, args, result, seen, say):
    """The simulator's: the learning program, the turns it then asks for, and the voice, all by the
    orders the real run takes, on bolts with slack that are turned only as it says."""
    import boltsim
    ra, dec, east, high = pretend.now
    rates = {"az": 1.7, "alt": 1.3}
    made = boltsim.Bolts(east, high, rates["az"], rates["alt"])
    turns, keep_words = 0, False
    follow(session, scope, 1, seen, lambda: guide.look() or guide.words.startswith("Learning"))
    while turns < boltsim.MOST_TURNS:
        if turns and not keep_words:
            guide.words = ""
        keep_words = False
        why = follow(session, scope, 2, seen, lambda: guide.look() or boltsim.told(guide.words))
        if why:
            say(f"  FAIL: {why}, with nothing asked for")
            return False
        if turns in SLIPS:
            scope.tracking(True)
        ask = boltsim.told(guide.words)
        if ask == "done":
            break
        bolt, way, much = ask
        if much is None:
            made.creep(bolt, way)
        else:
            made.turn(bolt, way * much)
        pretend.set(ra, dec, made.error["az"], made.error["alt"])
        turns += 1
        if turns in SLIPS:              # the mount stops tracking while this turn is measured: what is learned must not have it in
            scope.tracking(False)
        if args.try_it:
            say(f"     the pretend bolt is turned: press `I have turned it` ({made})")
            # Until they say so, or choose the other bolts: then those are turned.
            if follow(session, scope, args.minutes, seen, lambda: guide.look() or "Hands off" in guide.words or
                      (boltsim.told(guide.words) or ask)[0] != bolt):
                return False
            keep_words = "Hands off" not in guide.words
            continue
        time.sleep(4)                   # the picture being taken as the bolt turned is no judge of it
        guide.look()                    # what it said before is not its answer
        by_button(session.home, "turned")
        guide.last = None
    good = [max(map(abs, made.error.values())) * 60 <= 4]
    say(f"  {'ok  ' if good[-1] else 'FAIL'} aligned by its turns in {turns}: really {made}")
    lines = learned(session.home, args.mount)
    found = [float(re.search(r": ([\d.]+)° a turn", line)[1]) for line in lines]
    good.append(len(found) == 2 and abs(found[0] - rates["alt"]) < 0.1 and abs(found[1] - rates["az"]) < 0.1)
    say(f"  {'ok  ' if good[-1] else 'FAIL'} given {rates['alt']}° and {rates['az']}° a turn, 0.2 of slack")
    since = len(guide.errors)           # as a real one goes on for a while after the last turn
    follow(session, scope, 1, seen, lambda: guide.look() or len(guide.errors) >= since + 5)
    good.append(judge(result, guide, session.home, args, say))
    if args.try_it:
        follow(session, scope, args.minutes, seen, lambda: guide.look())      # theirs until they close KStars
        return all(good)
    order(session.home, "voice")
    pretend.set(ra, dec, 0.2, -0.15)
    time.sleep(4)
    since = len(guide.errors)
    follow(session, scope, 1, seen, lambda: guide.look() or len(guide.errors) >= since + 4)
    _, az, alt, _ = guide.errors[-1] if len(guide.errors) > since else (99,) * 4
    good.append(abs(alt + 9) < 2 and 5 < az < 13.5)
    say(f"  {'ok  ' if good[-1] else 'FAIL'} bolts then put at +12.0', -9.0': Ekos has {az:+.1f}', {alt:+.1f}'")
    return voice_agrees(guide, result, say) and all(good)


# Counts from where the focuser stands, out (+) first: the motor takes it in through focus. It ends going in, as Ekos does.
VOICE = "English (Great Britain)"       # named, or Ekos takes the first in the list, which is not English (28 December 2026)
SWEEP = (2400, 1600, 1000, 600, 300, 150, 0, -150, -300, -600, -1000)
FROM_OUT = 400
# How far from Ekos's own focus the smallest number may be: the distance between the places round it. 150 counts, about 0.12 mm, make a
# star some 9 pixels wider (20 December 2026: 135 pixels across, and 171 at 600 counts further out).
AGREES = 150
AIR = 1.2               # how many times the number before it one may be on the way to focus, for the air alone


def by_ear(session, scope, site, skyline, args, say, pretend=None):
    """Ekos frames and says how large the stars are, until stopped; or (--sweep) while the motor goes through focus and back."""
    settings = {"focusExposure": args.exposure, "focusGain": 400 if args.guide else args.gain}
    session.live.tell("focus_set_all_settings", focusSpeak=True, **settings)
    time.sleep(2)                           # its list of voices is made once it is told to speak: a voice named before that is lost
    session.live.tell("focus_set_all_settings", ekosVoice=VOICE)
    time.sleep(1)
    session.live.tell("focus_loop")
    result, heard = {"at": time.time(), "guide": args.guide, "settings": settings, "said": []}, []

    def seen(line):
        if got := re.search(r'Ekos says: "([^"]+)"', line):
            heard.append(got[1])
            result["said"].append((round(time.time(), 1), got[1]))
            if not args.sweep:
                say(f"  {got[1]}")
    try:
        if args.sweep:
            return sweep(session, scope, seen, heard, result, say)
        if args.out:
            put_out(args.out, session, scope, seen, heard, result, say)
        say("  Listen: smaller is sharper. Close KStars or stop this job when done.")
        result["ended"] = follow(session, scope, args.minutes, seen)
        return bool(heard)
    finally:
        if session.kstars.poll() is None:
            session.live.tell("focus_stop")
            time.sleep(1)
        keep(session.home / "last-focus-by-ear.json", result)
        if result.get("pictures"):      # beside them too: the next sweep replaces the other
            keep(Path(result["pictures"][0][1]).parent / f"{int(result['at'])}.json", result)


def put_out(away, session, scope, seen, heard, result, say):
    """The motor focuser `away` counts out, for a hand to bring back in by ear (the owner, 28 December 2026); nearer by 400 at a time where
    Ekos can say nothing. A hand on the knob makes the motor's count mean nothing, so the kept one is forgotten."""
    import filters
    import focuser
    began = ekos.indi_count()
    if began is None:
        raise RuntimeError("the motor focuser is not answering: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    if filters.wheel_in_train():
        filters.focus_moving("put out, for a hand to focus by ear")
    focuser.forget_position()
    result["began"] = began
    say(f"  the focuser was at {began}")
    while away > 0:
        if not ekos.indi_go(began + away):
            raise RuntimeError(f"the focuser did not reach {began + away}")
        follow(session, scope, 0.05, seen)          # what was being taken as it moved is no judge of the place
        heard.clear()
        follow(session, scope, 0.75, seen, lambda: len(heard) >= 2)
        if heard:
            result["out"] = away
            say(f"  {away} counts out, and it says {heard[-1]}. The knob is yours")
            return
        say(f"  {away} counts out: nothing it can measure; nearer")
        away -= 400
    raise RuntimeError("Ekos said nothing at any distance: cloud?")


def sweep(session, scope, seen, heard, result, say):
    import filters
    import focuser
    began = ekos.indi_count()
    if began is None:
        raise RuntimeError("the motor focuser is not answering: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
    wheel = filters.wheel_in_train()
    before = filters.focus_moving("a sweep to hear the spoken focus") if wheel else None
    result.update(began=began, places=[])
    try:
        for away in SWEEP:
            if not ekos.indi_go(began + away):
                raise RuntimeError(f"the focuser did not reach {began + away}")
            follow(session, scope, 0.05, seen)          # what was being taken as it moved is no judge of the place
            heard.clear()
            follow(session, scope, 0.75, seen, lambda: len(heard) >= 2)
            result["places"].append((began + away, heard[-1] if heard else None))
            # Taken just after, at the same place: not the very picture the number came from, which Ekos does not keep.
            picture = keep_picture(session, began + away, result)
            say(f"  {away:+5d} from the start: {', '.join(heard) or 'nothing said'}" + ("" if picture else "; no picture kept"))
    finally:
        back = ekos.indi_go(began + FROM_OUT) and ekos.indi_go(began)
        result["back"] = back
        if not back:
            focuser.forget_position()
        elif wheel:
            filters.focus_back(before)
        say(f"  the focuser is {'back at' if back else 'NOT confirmed back at'} {began}")
    good = falls_and_rises([words for _, words in result["places"]])
    say("the spoken numbers fall to focus and rise past it" if good else "the spoken numbers do NOT lead to focus")
    agrees = good and lands_with_ekos(result, say)
    missing = len(SWEEP) - len(result.get("pictures", []))
    if missing:
        say(f"NO picture kept at {missing} of the {len(SWEEP)} places")
    result.update(good=good, agrees=agrees, missing=missing)
    return good and agrees and back and not missing


def lands_with_ekos(result, say):
    """Whether the smallest number was said where Ekos's own focus of the last three hours had landed."""
    import focus
    size, best = min((float(words), place) for place, words in result["places"] if re.fullmatch(r"[\d.]+", words or ""))
    own = focus.last_star_focus() or {}
    place = own.get("indi_position")
    if place is None or not 0 <= result["at"] - own["time"] < 3 * 3600:
        say("there is NO focus of Ekos's own from the last three hours to compare with: ./ty focus --auto, then this again")
        return False
    good = abs(best - place) <= AGREES
    result.update(best=best, best_size=size, ekos_focus=place, ekos_hfr=own.get("ended_hfr"), off=best - place)
    say(f"the smallest, {size:g}, at {best}; Ekos's own focus at {place} with {own.get('ended_hfr')}: {best - place:+d} counts, "
        + ("the same place" if good else "NOT the same place"))
    return good


def keep_picture(session, place, result, seconds=60, folder=None):
    """One picture at this place of the focuser, kept with its count: real stars from far out to try the ring measure on. Ekos
    keeps none while it loops, so it stops for a single one, and goes on."""
    taken = session.home / ".var/app" / ekospolar.APP / "data/kstars/autofocus"
    before, end = set(taken.rglob("*.fits")), time.monotonic() + seconds
    session.live.tell("focus_stop")
    session.live.tell("focus_set_all_settings", maxFocusFrameFiles=100)     # the tab's own setting stands over kstarsrc's
    time.sleep(1)
    session.live.tell("focus_capture")
    new, size = None, -1
    while time.monotonic() < end:
        time.sleep(0.5)
        new = next(iter(set(taken.rglob("*.fits")) - before), None)
        if new and new.stat().st_size == size:          # written to its end
            break
        size = new.stat().st_size if new else -1
    session.live.tell("focus_loop")
    if not new:
        return None
    kept = (folder or config.DATA / "frames/focus-sweeps") / time.strftime("%Y%m%d", time.localtime(result["at"])) / \
        f"{int(result['at'])}-{place:05.0f}.fits"
    kept.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(new, kept)
    result.setdefault("pictures", []).append((place, str(kept)))
    return kept


def falls_and_rises(words):
    """Whether the sizes said on the way in fall to one smallest and rise from it, but for what the air does. Far out Ekos
    may measure nothing: those places come first or not at all."""
    sizes = [float(w) if re.fullmatch(r"[\d.]+", w or "") else None for w in words]
    while sizes and sizes[0] is None:
        sizes.pop(0)
    if len(sizes) < 4 or None in sizes:
        return False
    best = sizes.index(min(sizes))
    return 0 < best < len(sizes) - 1 and all(
        leg[0] > 1.5 * leg[-1] and all(nearer <= AIR * further for further, nearer in zip(leg, leg[1:]))
        for leg in (sizes[:best + 1], sizes[:best - 1:-1]))


CENTRED = 120           # arcseconds from the middle that Ekos accepts: as our own centring (at 60 the RA slack kept it correcting)
SLEW_S, CENTRE_S, START_S = 300, 300, 10
ALIGN, MOUNT = "Align", "Mount"
COMPLETE, FAILED, ABORTED = 1, 2, 3     # Ekos::AlignState


class Told:
    """What Ekos's modules say from now on, each line once, passed on and kept."""

    def __init__(self, say):
        self.say, self.lines = say, []
        self.seen = {module: len(ekos.log(module)) for module in (ALIGN, MOUNT)}

    def look(self):
        for module in self.seen:
            lines = ekos.log(module)
            for line in lines[self.seen[module]:]:
                self.lines.append({"at": time.time(), "module": module, "said": line})
                self.say(f"  Ekos {module.lower()}: {line}")
            self.seen[module] = len(lines)


def go_there(session, scope, site, target, args, say, pretend=None):
    """Ekos's slew to `target` (J2000 degrees) and its centring; True once Ekos has it in the middle.
    The caller has checked the place."""
    import mount
    told, began = Told(say), time.monotonic()
    say(f"Ekos goes to {target['id']}")         # broadcast/ekosfeed.py goes by it too

    def waiting(test, seconds, what):
        end = time.monotonic() + seconds
        while not (found := test()):
            scope.still_allowed()       # the motion lock
            keep_reading(scope)
            told.look()
            if session.kstars.poll() is not None:
                raise RuntimeError("KStars was closed")
            if time.monotonic() > end:
                raise TimeoutError(f"{what}: not in {seconds} s")
            time.sleep(0.5)
        told.look()
        return found
    session.live.tell("align_set_all_settings", alignAccuracyThreshold=CENTRED,
                      **({"alignExposure": 2} if pretend else camera_settings(args, pretend)))
    time.sleep(1)
    result = {"at": time.time(), "target": target["id"], "centred": False, "said": told.lines}
    try:
        hour_angle, dec, _ = mount.where(target, site)
        ra = (mount.true_sidereal(site) - hour_angle) % 360     # of today, as the mount counts
        if ekos.ask(MOUNT, "slew", ra / 15, dec) is not True:
            raise Refusal("GOTO_REFUSED", "Ekos refused the slew.")
        turning = time.monotonic()

        def ended():
            """Degrees from the place once it stands still: there, or still for START_S (it takes a moment to
            start, and one that never does has not arrived)."""
            nonlocal turning
            if scope.slewing():
                turning = time.monotonic()
                return None
            got_ra, got_dec = scope.radec()
            off = math.hypot(mount.wrap(got_ra - ra) * math.cos(math.radians(dec)), got_dec - dec)
            return (off,) if off <= mount.ARRIVAL_TOLERANCE or time.monotonic() - turning > START_S else None
        off, = waiting(ended, SLEW_S, "the slew")
        if off > mount.ARRIVAL_TOLERANCE:
            raise Refusal("GOTO_NOT_ARRIVED", f"The mount stopped {off:.1f}° from where Ekos sent it; stopped.")
        result["slew_s"] = round(time.monotonic() - began)
        say(f"  there in {result['slew_s']} s; centring")
        ekos.ask(ALIGN, "setTargetCoords", target["ra"] / 15, target["dec"])
        ekos.ask(ALIGN, "setSolverAction", 1)        # slew to target
        if ekos.ask(ALIGN, "captureAndSolve") is not True:
            raise RuntimeError("Ekos would not start its centring")
        ended = waiting(lambda: (now := ekos.get(ALIGN, "status")) in (COMPLETE, FAILED, ABORTED) and now,
                        CENTRE_S, "the centring")
        result["centred"] = ended == COMPLETE
    except BaseException:
        for module in (ALIGN, MOUNT):
            with contextlib.suppress(ekos.EkosError):
                ekos.ask(module, "abort")
        raise
    finally:
        result["seconds"] = round(time.monotonic() - began)
        keep(session.home / "last-goto.json", result)
    say(f"{target['id']}: {'centred by Ekos' if result['centred'] else 'NOT centred'} in {result['seconds']} s")
    return result["centred"]


def goto(session, scope, site, skyline, args, say, pretend=None):
    import mount
    good = []
    for name in args.target:
        target = mount.find_target(name)
        mount.check_target(target, site, target["id"])
        good.append(go_there(session, scope, site, target, args, say, pretend))
        if pretend:
            good.append(check_goto(pretend, target, site, say))
    return all(good)


def check_goto(pretend, target, site, say):
    """The simulator's: where the pretend tube really points, by its driver and not by Ekos."""
    import mount
    pretend.indi.pump(1)
    ra, dec = (float(pretend.indi.get(EQMOD, "EQUATORIAL_PE", name)) for name in ("RA_PE", "DEC_PE"))
    hour_angle, wanted, _ = mount.where(target, site)
    off = math.hypot(mount.wrap(mount.true_sidereal(site) - ra * 15 - hour_angle) * math.cos(math.radians(wanted)),
                     dec - wanted) * 60
    say(f"  {'ok  ' if off < 2 else 'FAIL'} the pretend tube is really {off:.1f}' from {target['id']}")
    return off < 2


def keep(path, result):
    import records
    records.write(path, result)


class Session(ekospolar.Kstars):
    """KStars on the mount and camera: EQMod joined to the camera's INDI server for as long as it runs. `also`: what else its home
    is given before it is opened (ekosscheduler.py's focuser, wheel and PHD2)."""

    def __init__(self, site, home, fifo, sim, say, centring=False, guide=False, also=lambda home: None):
        self.home, self.fifo, self.log, self.guide = home, fifo, None, guide
        prepare(site, home, sim, centring, guide)
        also(home)
        self.full_size = bigwindows.keep(("Ekos -", "Bolt Guide"))      # read from beside the telescope
        self._mount("start")
        try:
            super().__init__(kstars(home, sim), home, PROFILE, say)
        except BaseException:
            self._mount("stop")
            raise
        self.log = open(home / "kstars.log", encoding="utf-8", errors="replace")
        try:
            self._ready("CCD Simulator" if sim else "Altair GPCAM" if guide else "Altair")
        except BaseException:
            self.close()
            raise

    def _ready(self, camera, timeout=60):
        """Until Ekos has the camera and knows where the mount points: its polar alignment opens before
        either, and one started then ends at once with no more said (26 December 2026)."""
        end, wanted = time.monotonic() + timeout, {f'"{camera}': "the camera", f'"{EQMOD} is online': "the mount"}
        while wanted:
            line = self.log.readline()
            if line.endswith("\n"):
                wanted = {k: v for k, v in wanted.items() if not (k in line and " is online" in line)}
            elif time.monotonic() > end:
                raise TimeoutError(f"Ekos did not have {' and '.join(wanted.values())} in {timeout} s")
            else:
                time.sleep(0.2)

        def placed(kind, payload):
            return True if kind == "new_mount_state" and payload.get("ra") is not None else None
        self.live.wait(placed, timeout, what="where the mount points")
        time.sleep(2)

    def _mount(self, action):
        with open(self.fifo, "w") as pipe:
            pipe.write(f'{action} "{EQMOD}"@localhost:{MOUNT_PORT}\n')
            if self.guide:              # served beside the mount (indimount.py)
                import phd2
                pipe.write(f'{action} "{phd2.GPCAM_DEVICE}"@localhost:{MOUNT_PORT}\n')

    def close(self):
        super().close()
        if self.full_size:
            self.full_size.set()
        if self.log:
            self._mount("stop")


JOBS = {"bolts": bolts, "home": ekoshome.true_home, "goto": goto, "focus": by_ear}
DOING = {"bolts": "Polar alignment with Ekos's bolt guide", "home": "Finding true home with Ekos",
         "goto": "Slewing and centring with Ekos", "focus": "Focusing by ear with Ekos"}


def work(args, site, skyline, scope, fifo, say, pretend=None):
    """One job from KStars's start to its end; the mount stopped if it fails."""
    session = Session(site, home_folder(bool(pretend)), fifo, bool(pretend), say, args.command == "goto", args.guide)
    try:
        with scope.stopped_if_it_fails():
            return JOBS[args.command](session, scope, site, skyline, args, say, pretend)
    finally:
        session.close()


def pretend_night(home, say):
    """`indicam.py night` on the pretend camera, in a process of its own as the real one is: cold, with KDE's own KStars open on it. Its
    files are the pretend home's (held_for_the_night)."""
    import ekoscold
    import indicam
    import jobs
    import records
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    camera = ekoscold.PretendRig(ekoscold.PRETEND, 0, lambda line: say(f"  night: {line}"))
    camera.target = round(camera.start) - 2
    kept = {"pid": os.getpid(), "pid_start": jobs.started_at(os.getpid()), "boot": jobs.boot_id(), "target_c": camera.target, "opened": 0,
            "away": 0, "furthest": 0.0}

    def note(state, **more):
        if state:
            kept["state"] = state
        kept["away"] += state == "the camera is away"
        if kept["state"] == "ready":
            kept["furthest"] = max(kept["furthest"], abs(camera.sensor() - camera.target))
        kept.update(at=time.time(), cooler=camera.client.get(camera.cam, "CCD_COOLER", "COOLER_ON"), **more)
        records.write(indicam.NIGHT_FILE, kept)

    def begin():
        mine = ekos.only_one()
        try:
            with open(home / "night-kstars.log", "a") as log:
                kstars = subprocess.Popen(["flatpak", "run", "--no-documents-portal", "--env=QT_QPA_PLATFORM=offscreen", "--nosocket=pulseaudio",
                                           "--nodevice=all", f"--filesystem={home}", ekos.APP], stdout=log, stderr=log, start_new_session=True)
            ekos.keep_ours(kstars.pid)
            ekos.open_ekos(kstars)
            ekos.keep_ours(kstars.pid)
            ekos.connect(ekoscold.PROFILE)
            end = time.monotonic() + 60
            while ekos.get("Ekos", "ekosStatus") != 2:
                if time.monotonic() > end:
                    raise RuntimeError("the night's Ekos did not come up")
                time.sleep(1)
            kept["opened"] += 1
        finally:
            mine.release()
    indicam.hold(camera, lambda line: say(f"  night: {line}"), note, begin, lambda: bool(ekos.ours()), lambda: ekos.stop(anyone=True))


@contextlib.contextmanager
def held_for_the_night(home, say):
    """The pretend camera in a night's hold for the block, which is given a list: what became of the hold, each part right or not."""
    import multiprocessing

    import altair
    import ekoscold
    import indicam
    inside = home / "night"
    shutil.rmtree(inside, ignore_errors=True)
    inside.mkdir()
    altair.FAULT_FILE, indicam.STEADY_S = str(inside / "cooler-fault.json"), 20.0
    indicam.AIM_FILE, indicam.WATCH_FILE, indicam.NIGHT_FILE = (inside / f"indi-{name}.json" for name in ("aim", "cooler", "night"))
    ekos.here, ekos.said_file, ekos.shown = lambda: inside, lambda: inside / "said.jsonl", lambda what, told: contextlib.nullcontext(told)
    prepare(config.example()["site"], home, True)
    ekoscold.set_profile(home / ".var/app" / ekospolar.APP / "data/kstars/userdb.sqlite", "CCD Simulator", "CCD Simulator", "--")
    hold = multiprocessing.get_context("fork").Process(target=pretend_night, args=(home, say))
    hold.start()
    judged = []
    try:
        end = time.monotonic() + 900
        while (indicam.night_now() or {}).get("state") != "ready":
            if time.monotonic() > end or not hold.is_alive():
                raise RuntimeError("the pretend night never had its camera ready")
            time.sleep(1)
        yield judged
        time.sleep(3)                   # it writes itself at each look
        kept = indicam.night_now() or {}
        for what, good in (("the night's hold is up, its camera ready", kept.get("state") == "ready"),
                           ("its KStars was opened a second time, and is open", kept.get("opened") == 2 and bool(ekos.ours())),
                           ("the camera never left it", kept.get("away") == 0),
                           (f"its cooler is on, the sensor never more than {kept.get('furthest', 99):.1f}° from its target",
                            kept.get("cooler") == "On" and kept.get("furthest", 99) < 1)):
            say(f"  {'ok  ' if good else 'FAIL'} {what}")
            judged.append(good)
    finally:
        hold.terminate()
        hold.join(240)


def simulate(args, say):
    import mount
    site = config.example()["site"]
    if args.command == "home":
        site = ekoshome.night_site(site)
    elif args.command == "bolts":
        site = ekospolar.sky_at(site, 292)      # its third picture, 68 degrees on, is in Cassiopeia
    mount.stop_on_termination()         # stopped as a job, it still closes KStars and the servers
    import ctypes
    ctypes.CDLL(None).prctl(1, signal.SIGTERM)      # PR_SET_PDEATHSIG: the stop ends the seal round us, not us
    (home_folder(True) / ".var/app" / ekospolar.APP / "data/kstars/mypolaralignbolts.json").unlink(missing_ok=True)
    if args.command == "bolts" and args.learn and not args.try_it and not built_with(ORDERS["learn"][0]):
        args.window = True              # its buttons are pressed, on a display nobody sees
    pretend = Pretend(home_folder(True), site, say)
    try:
        pretend.stars()
        if args.command == "bolts":
            pretend.scope.goto((mount.true_sidereal(site) + 8) % 360, 58, catch_up=False)
        with kstarswindow.private(home_folder(True)) if args.window else contextlib.nullcontext():
            if args.held:
                done = []
                with held_for_the_night(home_folder(True), say) as judged:
                    result = ekos.with_camera(say, lambda say: done.append(work(args, site, None, pretend.scope, pretend.fifo, say, pretend)) or {},
                                              DOING[args.command], at_night=True)
                good = done == [True] and result.get("night_back") is True and all(judged)
            else:
                good = work(args, site, None, pretend.scope, pretend.fifo, say, pretend)
    finally:
        pretend.close()
    say("all as given" if good else "NOT as expected")
    return 0 if good else 1


def pretend_bolts(say, most=4):
    """The bolt guide on the pretend telescope: its polar axis measured on the pretend stars, somebody's hands on the bolts pretended, and measured
    again, until both are within what is good. Ekos's own guide, which follows each picture as a bolt turns, needs its KStars: --sim runs that."""
    import mount
    import polaralign
    import simulator
    mount.stop_on_termination()
    say("The pretend telescope has no Ekos guide: its axis is measured again after each turn of its pretend bolts.")
    for n in range(1, most + 1):
        found = polaralign.run(argparse.Namespace(step=20.0, dry_run=False))
        found = found[0] if isinstance(found, tuple) else found
        east, high = found["azimuth_deg"], found["altitude_deg"]
        say(f"  {n}: the axis is {abs(east) * 60:.0f}' {'east' if east > 0 else 'west'} of north and {abs(high) * 60:.0f}' too {'high' if high > 0 else 'low'}")
        if max(abs(east), abs(high)) * 60 <= polaralign.TARGET_ARCMIN:
            say("  Both are within what is good: the bolts are done.")
            return 0
        was = simulator.sky().get("polar") or simulator.POLAR_ERROR
        # As much as was measured, but for a tenth: hands never land on the figure.
        simulator.set_sky(polar=[round(was[0] - 0.9 * east, 3), round(was[1] - 0.9 * high, 3)])
        say("  Pretend hands turn both pairs of bolts by about that much.")
    say("  Not within what is good after these turns.")
    return 1


def real(args, say):
    import filters
    import mount
    import myfp2
    if config.DEMO:         # it would hand over the real camera, and Ekos would drive the real mount
        raise Refusal("DEMO_UNSUPPORTED", "Ekos drives the real mount and camera: --sim is its pretend run.")
    if mount.motion_locked():
        raise Refusal("MOTION_LOCKED", f"Motion is locked: {mount.motion_locked()}")
    if mount.eqmod_serving() != MOUNT_PORT:
        raise Refusal("MOUNT_NOT_CONNECTED", "EQMod is not up: ./ty bg indimount --kind service -- ./ty indimount serve")
    settings = config.load()
    site, skyline = settings["site"], settings.get("horizon")
    scope = mount.Mount()
    scope.may_move()                    # holds the mount for this command, or refuses
    if args.command == "home":          # refuses before the camera is touched
        mount.plan_survey(site, mount.SURVEY_HOURS, args.dec, skyline, for_home=True)
    if args.command == "goto":
        mount.plan_goto(args.target[0], site)       # the limits, the Sun and the skyline
    mount.stop_on_termination()
    good = []

    def run(say=say):
        good.append(work(args, site, skyline, scope, myfp2.here() / "indi.fifo", say))
        return {}
    if args.guide:                      # the main camera stays with its keeper
        if ekos.indi_count() is None:
            sys.exit("KStars's INDI server is not up: ./ty bg myfp2 --kind service -- ./ty myfp2 serve")
        if ekos.running():
            sys.exit("KStars is open: close it first")
        mine = ekos.only_one()
        try:
            run()
        finally:
            mine.release()
        return 0 if good[0] else 1
    # As our own centring: L for the pictures (Ha showed Ekos too few stars on 26 December 2026), then the filter
    # that was in goes back.
    restore = mount.narrowband_in_path() if args.command == "goto" else None
    if restore:
        filters.turn_wheel(filters.DEFAULT, say=lambda line: say(f"  for the plate solve: {line}"))
    try:
        result = ekos.with_camera(say, run, DOING[args.command], at_night=True)
    finally:
        if restore:
            filters.turn_wheel(restore, say=lambda line: say(f"  after the plate solve: {line}"))
    if result.get("why"):
        say(result["why"])
    if result["camera_back"] is False:
        say("THE CAMERA DID NOT GO BACK TO ITS KEEPER: see ./ty doctor")
    return 0 if good and good[0] and result.get("night_back") is not False else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=[*JOBS, *ORDERS])
    parser.add_argument("target", nargs="*", help="goto: where to")
    parser.add_argument("--sim", action="store_true", help="on a pretend mount, camera and sky")
    parser.add_argument("--try-it", action="store_true", help="bolts --learn --sim, in a window on this screen: the "
                        "pretend bolts are turned as it asks, and the person presses its buttons")
    parser.add_argument("--cloud", type=float, metavar="SECONDS", help="bolts --sim: cloud over the third picture for this "
                        "long, and stop once the three are measured; home --sim: once three places are measured, and it has to go back to those it hid")
    parser.add_argument("--mount", default="Sky-Watcher EQ3 / EQ3-2 / EQ3 Pro", help="bolts: the mount in the guide's list")
    parser.add_argument("--learn", action="store_true", help="bolts: its learning program first, silent until `voice`")
    parser.add_argument("--still", type=float, default=0, metavar="MINUTES", help="bolts: first this long with the bolts left alone, then a minute "
                        "with the mount not tracking; the figures must hold")
    parser.add_argument("--hands-off", action="store_true", help="bolts: the measurement alone, silent (--still: and that); it ends there, nothing learned or turned")
    parser.add_argument("--fresh", action="store_true", help="bolts --learn: what is known of the mount from before is put aside first")
    parser.add_argument("--step", type=float, default=30, help="bolts: degrees of RA between the pictures")
    parser.add_argument("--minutes", type=float, default=45, help="bolts: the longest it follows them")
    parser.add_argument("--exposure", type=float, default=2, help="seconds a picture")
    parser.add_argument("--gain", type=float, default=1500)
    parser.add_argument("--dec", type=float, default=40, help="home: the declination of its places")
    parser.add_argument("--measure", action="store_true", help="home: measure only; home stays as it is")
    parser.add_argument("--put-out", type=float, nargs=2, metavar=("RA", "DEC"), help="home: first set home wrong by these degrees, on "
                        "purpose, for True home to find (RA west +; at most 1). Ended before home is right again, it is run again without this")
    parser.add_argument("--when-clear", action="store_true", help="home: KStars opened now, and the run started when the security "
                        "camera's watch (./ty skycam watch, with no map) sees stars")
    parser.add_argument("--window", action="store_true", help="home: started by True Home's own button, by a person, or with --sim "
                        "by itself, with pictures of it: for a KStars without our commands")
    parser.add_argument("--guide", action="store_true", help="focus: the guide scope's camera, focused by hand")
    parser.add_argument("--sweep", action="store_true", help="focus: the motor goes out, in through focus and back")
    parser.add_argument("--out", type=int, default=0, metavar="COUNTS", help="focus: the motor first goes this far out, for a hand to bring it in")
    parser.add_argument("--held", action="store_true", help="with --sim: the pretend camera held cold for the night (indicam.py night), its "
                        "KStars open, and both so again afterwards")
    args = parser.parse_args()
    if args.held and not args.sim:
        parser.error("--held goes with --sim: on the real kit the night's hold is found by itself")
    if args.hands_off and (args.command != "bolts" or args.learn):
        parser.error("--hands-off goes with bolts, without --learn")
    if (args.guide or args.sweep) and args.command != "focus" or args.guide and args.sweep:
        parser.error("--guide and --sweep are focus's, one at a time: the motor is on the main telescope")
    if args.out and (args.command != "focus" or args.guide or args.sweep or not 0 < args.out <= 2400):
        parser.error("--out is focus's, on the main telescope, 2400 counts at most")
    if args.cloud and (not args.sim or args.command not in ("bolts", "home")):
        parser.error("--cloud is for bolts --sim and home --sim: the real sky brings its own")
    if args.command == "focus" and args.sim:
        parser.error("the pretend one is ./ty boltsim --focus")
    if (args.command == "goto") != bool(args.target) or (len(args.target) > 1 and not args.sim):
        parser.error("goto takes one target (several with --sim), the others none")

    def say(text):
        print(text, flush=True)
    aside = None
    if args.fresh and args.command == "bolts" and not args.sim and own_list(home_folder(False)).exists():
        mine = own_list(home_folder(False))
        aside = mine.rename(mine.with_name(time.strftime("mypolaralignbolts-%Y%m%d-%H%M%S.json")))
    if args.command in ORDERS:
        sys.exit(order(home_folder(args.sim), args.command))
    if config.DEMO and args.command == "bolts" and not args.sim:        # the pretend telescope's bolts are the simulators'
        import re

        import simulator
        if not (shutil.which("flatpak") and shutil.which("unshare") and shutil.which("indiserver") and kstarsdev.APP.exists()):
            sys.exit(pretend_bolts(say))
        done = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), *sys.argv[1:], "--sim"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                env={key: value for key, value in os.environ.items() if key != "TY_DEMO"})
        for line in done.stdout:
            if not ekospolar.desktop_noise(line):
                say(line.rstrip())
            if turned := re.search(r"bolts turned to ([-+][\d.]+)', ([-+][\d.]+)'", line):
                simulator.set_sky(polar=[round(float(n) / 60, 3) for n in turned.groups()])     # its axis is there from now on
        sys.exit(pretend_bolts(say) if done.wait() == ekospolar.UNSEALED else done.returncode)
    if not args.sim:
        try:
            code = real(args, say)
        finally:
            put_back(aside, home_folder(False), args.mount, say)
        sys.exit(code)
    if os.environ.get("TY_POLAR_SEALED") == "1":
        sys.exit(simulate(args, say))
    if args.try_it:
        os.environ["TY_SIM_WINDOW"] = "1"
    home = home_folder(True)
    home.mkdir(parents=True, exist_ok=True)
    prepare(config.example()["site"], home, True)       # what it fetches needs the network
    os.environ["KSTARS_DEV"] = str(kstarsdev.HOME)      # its home folder is another inside
    import boltsim
    with boltsim.speech(bool(args.try_it), home):       # words that no service takes are not in the log either
        failed = ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home)
    sys.exit(failed)


if __name__ == "__main__":
    main()
