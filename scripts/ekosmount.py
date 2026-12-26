#!/usr/bin/env python3
"""Our own KStars (kstarsdev.py) on the real mount and camera, for the two tools
built into its Ekos: the bolt guide and True home.

    ./ty ekosmount bolts       polar alignment: three pictures, our moves between them, then the
                               guide follows the bolts live and says each picture's numbers aloud,
                               "U 1.2 E 2.3"; until it is stopped, or --minutes
    ./ty ekosmount home        True home: measures where home really is, drives there, sets home
                               there and checks it (--measure: stop once measured)
    ./ty ekosmount bolts --sim (home --sim)   the same on a pretend mount, camera and sky:
                               EQMod in its own simulation, in ekospolar.py's sealed network

The mount is EQMod's (./ty indimount serve), the camera is handed to INDI as Ekos's
focus has it (ekos.with_camera). Every place is checked against the limits, the Sun
and the skyline before the first move; the motion lock stops KStars and the mount.
True home needs our EQMod, which can set home: `[mount] eqmod_driver` in config.toml.
"""
import argparse
import json
import math
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import config
import ekos
import ekospolar
import kstarsdev
from interface import Refusal

EQMOD = "EQMod Mount"
PROFILE = "TY mount"
MOUNT_PORT, PORT = 7624, 7625           # indimount serve's server; the focuser's, which the camera joins
SCOPE = ("Sky-Watcher", "150P", 150)
SIM_DRIVER = kstarsdev.HOME / "eqmod/simbuild/indi_eqmod_telescope"
INDEXES = range(4107, 4113)             # for the 183M's 67' x 45' field: quads from 22'
# What the pretend mount is out by: home on each axis, then the polar axis east of the pole and too high, degrees.
PRETEND = (-3.2, 2.4, 0.5, -0.4)
# The last thing True home says, whichever way it ends.
ENDS = re.compile(r"Done\.|Stopped|Not measured|Measured only|No mount|This mount|The mount|The place at|"
                  r"The declination|That is|Not tried|Two places")


def home_folder(sim):
    return config.DATA / "cache" / ("ekosmount-sim" if sim else "ekosmount")


def kstars(home, sim):
    """The command that starts our KStars: seen and heard, or in the simulator offscreen and silent."""
    app = home / ".var/app" / ekospolar.APP
    show = (["--env=QT_QPA_PLATFORM=offscreen"] if sim else
            ["--socket=wayland", "--socket=x11", "--device=dri", "--filesystem=xdg-run/speech-dispatcher"])
    return ["flatpak", "build", "--share=network", "--share=ipc", "--socket=session-bus", *show,
            f"--filesystem={kstarsdev.HOME}", f"--filesystem={home}", "--env=LD_LIBRARY_PATH=/app/lib",
            f"--env=HOME={home}", f"--env=XDG_CONFIG_HOME={app / 'config'}", f"--env=XDG_DATA_HOME={app / 'data'}",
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


def prepare(site, home, sim):
    """KStars's own home for this: settings, star indexes, the profile."""
    app = home / ".var/app" / ekospolar.APP
    stars = app / "data/kstars/astrometry"
    stars.mkdir(parents=True, exist_ok=True)
    for n in INDEXES:                   # those another command fetched already
        path = stars / f"index-{n}.fits"
        for kept in (ekospolar.HOME / ".var/app" / ekospolar.APP / "data/kstars/astrometry" / path.name,
                     config.DATA / "cache" / path.name):
            if not path.exists() and kept.exists():
                os.link(kept, path)
    ekospolar.prepare(site, home)
    ekos.keep_drivers(app / "config/kstarsrc")
    book = app / "data/kstars/userdb.sqlite"
    if not book.exists():
        shutil.copy(Path(os.environ.get("TY_USERDB") or ekos.USERDB), book)
    if sim:
        set_profile(book, "CCD Simulator", "CCD Simulator", ("Sample", "Guide", 50, 300))
    else:
        import indicam
        set_profile(book, indicam.listed(), "Altair", (*SCOPE, round(config.focal_length())))


# --- the pretend mount, camera and sky ------------------------------------

class Pretend:
    """EQMod in simulation on the mount's port, and INDI's camera simulator beside it: the picture
    is of where the pretend mount really points (our EQMod's EQUATORIAL_PE, from the `sky` file)."""

    def __init__(self, home, site, say=print):
        import indi
        import indimount
        import mount
        self.sky = home / "sky"
        self.set(*PRETEND)
        (home / ".indi").mkdir(parents=True, exist_ok=True)
        (home / ".indi/ParkData.xml").unlink(missing_ok=True)
        camera, self.fifo = home / "camera", home / "fifo"
        camera.write_text("#!/bin/sh\nexec flatpak build --share=network --env=LD_LIBRARY_PATH=/app/lib "
                          f"--env=GSCDAT=/app/share/GSC --filesystem={home} --env=HOME={home} '{kstarsdev.APP}' "
                          "indi_simulator_ccd\n")
        camera.chmod(0o755)
        if not self.fifo.exists():
            os.mkfifo(self.fifo)
        env = dict(os.environ, PRETEND_SKY=str(self.sky))
        self.servers = [subprocess.Popen(["indiserver", "-p", str(port), "-u", str(home / f"{port}.sock"), *more], env=env,
                                         stdout=open(home / f"{port}.log", "w"), stderr=subprocess.STDOUT)
                        for port, more in ((MOUNT_PORT, [str(SIM_DRIVER)]), (PORT, ["-f", str(self.fifo), str(camera)]))]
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
            self.scope = mount.Mount(handset=hand, watch=False)
            say("  a pretend mount: home out by {:+.1f}° and {:+.1f}°, its axis {:+.2f}° east of the pole and "
                "{:+.2f}° too high".format(*PRETEND))
        except BaseException:
            self.close()
            raise

    def stars(self):
        """Stars some pixels across, as in a real picture: with no focuser beside it the simulator's are of
        two or three pixels in all, and KStars's live solver finds too few."""
        import indi
        camera = indi.Indi(port=PORT)
        camera.wait_for("CCD Simulator", "SIMULATOR_SETTINGS", 20)
        camera.set("CCD Simulator", "SIMULATOR_SETTINGS", SIM_SEEING=9, SIM_LIMITINGMAG=20)
        camera.pump(1)
        camera.close()

    def set(self, ra, dec, east, high):
        self.now = [ra, dec, east, high]
        part = self.sky.with_suffix(".part")
        part.write_text(f"{ra} {dec} {east} {high}\n")
        part.rename(self.sky)

    def close(self):
        for server in self.servers:
            server.terminate()
            server.wait(10)


# --- the two jobs ----------------------------------------------------------

def follow(session, allowed, minutes, seen, done=lambda: False):
    """KStars's log line by line into `seen` until done(); why it ended otherwise, or None."""
    end = time.monotonic() + minutes * 60
    while not done():
        allowed()                       # the motion lock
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


def bolts(session, scope, site, skyline, args, say, pretend=None):
    """The three pictures, then the guide live until it is stopped."""
    import boltsim
    import mount
    import polaralign
    hour_angle = mount.wrap(mount.true_sidereal(site) - scope.radec()[0])
    west = mount.over_pole(scope.axes()[1])
    planned = polaralign.positions(hour_angle, mount.wrap(scope.radec()[1]), west, site, args.step, skyline)   # or refuses
    way = planned[1][0] - planned[0][0]
    settings = {"pAHExposure": args.exposure, "pAHRefreshAlgorithm": "Plate Solve", "kcfg_PAHAutoPACCorrection": False,
                "kcfg_PAHAutoPark": False, "boltMount": args.mount, "boltSpeak": True,
                "pAHDirection": "West" if way > 0 else "East", **camera_settings(args, pretend)}
    _, error = ekospolar.measure(session.live, lambda n: polaralign.ra_only(scope, way), settings, say, step=round(abs(way)))
    say(f"  Ekos measures the axis: {ekospolar.words(error)} (+ is east, + is too high)")
    result = {"at": time.time(), "measured": error, "numbers": []}
    session.live.tell("polar_refresh", value=args.exposure)

    def seen(line):
        if "Bolt guide says" in line:
            say("  " + line.split("says:")[-1].strip().strip('"'))
        if numbers := boltsim.heard(line):
            result["numbers"].append((round(time.time(), 1), *numbers))
    try:
        if pretend:
            return check_bolts(session, scope, pretend, error, result, seen, say)
        say("  Following the bolts: the numbers are the way to go, in arcminutes. Close KStars or stop this job when done.")
        result["ended"] = follow(session, scope.still_allowed, args.minutes, seen)
    finally:
        if session.kstars.poll() is None:
            session.live.tell("polar_stop")
            time.sleep(2)
        keep(session.home / "last-bolts.json", result)
    return bool(result["numbers"])


def check_bolts(session, scope, pretend, error, result, seen, say):
    """The simulator's: were the measurement and the live numbers right as the bolts were turned?"""
    cos = math.cos(math.radians(config.example()["site"]["latitude"]))
    ra, dec, east, high = pretend.now

    def near(az, alt, e, h):
        """Azimuth as a turn of the base, or on the sky."""
        return abs(alt - h * 60) < 1.5 and min(abs(az - e * 60 * k) for k in (1, cos)) < 1.5
    good = [near(error["az"], error["alt"], east, high)]
    say(f"  {'ok  ' if good[-1] else 'FAIL'} given {east * 60:+.0f}', {high * 60:+.0f}'")
    for e, h in ((east / 2, high), (0.02, 0.03)):
        pretend.set(ra, dec, e, h)
        time.sleep(3)
        since = len(result["numbers"])
        follow(session, scope.still_allowed, 1, seen, lambda: len(result["numbers"]) >= since + 4)
        up, over = result["numbers"][-1][1:] if len(result["numbers"]) > since else (99, 99)
        good.append(near(-over, -up, e, h))
        say(f"  {'ok  ' if good[-1] else 'FAIL'} bolts turned to {e * 60:+.1f}', {h * 60:+.1f}': it says "
            f"up {up:+.1f}, east {over:+.1f}")
    return all(good)


def true_home(session, scope, site, skyline, args, say, pretend=None):
    import mount
    hours, notes = mount.plan_survey(site, mount.SURVEY_HOURS, args.dec, skyline, for_home=True)
    check, _ = mount.plan_survey(site, mount.CHECK_HOURS, args.dec, skyline, for_home=True, check=True)
    for note in notes:
        say("  " + note)
    result, over = {"at": time.time(), "said": []}, []
    session.live.tell("align_set_all_settings", **({"alignExposure": 2} if pretend else camera_settings(args, pretend)))
    time.sleep(2)

    def seen(line):
        if got := re.search(r'True home: "(.*)"', line):
            say("  " + got[1])
            result["said"].append(got[1])
            if ENDS.match(got[1]):
                over.append(got[1])
    session.live.tell("true_home_start", hours=hours, checkHours=check, dec=args.dec, measureOnly=args.measure)
    try:
        why = follow(session, scope.still_allowed, 40, seen, lambda: bool(over))
    except BaseException:
        session.live.tell("true_home_stop")
        time.sleep(1)
        raise
    finally:
        keep(session.home / "last-home.json", result)
    if why:
        if session.kstars.poll() is None:
            session.live.tell("true_home_stop")
        say(f"  Stopped: {why}")
        scope.stop()
        return False
    if args.measure:
        return over[0].startswith("Measured only")
    if any(said.startswith("Home is set") for said in result["said"]) and not pretend:
        mount.forget_pointing()         # the errors kept were the old home's
    now = re.search(r"is now ([\d.]+)° and ([\d.]+)°", " ".join(result["said"]))
    return over[0].startswith("Done") and bool(now) and max(float(now[1]), float(now[2])) < 0.15


def keep(path, result):
    import records
    records.write(path, result)


class Session(ekospolar.Kstars):
    """KStars on the mount and camera: EQMod joined to the camera's INDI server for as long as it runs."""

    def __init__(self, site, home, fifo, sim, say):
        self.home, self.fifo, self.log = home, fifo, None
        prepare(site, home, sim)
        self._mount("start")
        try:
            super().__init__(kstars(home, sim), home, PROFILE, say)
        except BaseException:
            self._mount("stop")
            raise
        self.log = open(home / "kstars.log", encoding="utf-8", errors="replace")

    def _mount(self, action):
        with open(self.fifo, "w") as pipe:
            pipe.write(f'{action} "{EQMOD}"@localhost:{MOUNT_PORT}\n')

    def close(self):
        super().close()
        if self.log:
            self._mount("stop")


def work(args, site, skyline, scope, fifo, say, pretend=None):
    """One job from KStars's start to its end; the mount stopped if it fails."""
    session = Session(site, home_folder(bool(pretend)), fifo, bool(pretend), say)
    try:
        with scope.stopped_if_it_fails():
            return (bolts if args.command == "bolts" else true_home)(session, scope, site, skyline, args, say, pretend)
    finally:
        session.close()


def simulate(args, say):
    import mount
    site = config.example()["site"]
    mount.stop_on_termination()         # stopped as a job, it still closes KStars and the servers
    pretend = Pretend(home_folder(True), site, say)
    try:
        pretend.stars()
        if args.command == "bolts":
            pretend.scope.goto((mount.true_sidereal(site) + 8) % 360, 58, catch_up=False)     # the Milky Way
        good = work(args, site, None, pretend.scope, pretend.fifo, say, pretend)
    finally:
        pretend.close()
    say("all as given" if good else "NOT as expected")
    return 0 if good else 1


def real(args, say):
    import mount
    import myfp2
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
    mount.stop_on_termination()
    good = []

    def run(say=say):
        good.append(work(args, site, skyline, scope, myfp2.here() / "indi.fifo", say))
        return {}
    result = ekos.with_camera(say, run)
    if result.get("why"):
        say(result["why"])
    if result["camera_back"] is False:
        say("THE CAMERA DID NOT GO BACK TO ITS KEEPER: see ./ty doctor")
    return 0 if good and good[0] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["bolts", "home"])
    parser.add_argument("--sim", action="store_true", help="on a pretend mount, camera and sky")
    parser.add_argument("--mount", default="Sky-Watcher EQ3 / EQ3-2 / EQ3 Pro", help="bolts: the mount in the guide's list")
    parser.add_argument("--step", type=float, default=30, help="bolts: degrees of RA between the pictures")
    parser.add_argument("--minutes", type=float, default=45, help="bolts: the longest it follows them")
    parser.add_argument("--exposure", type=float, default=2, help="seconds a picture")
    parser.add_argument("--gain", type=float, default=1500)
    parser.add_argument("--dec", type=float, default=40, help="home: the declination of its places")
    parser.add_argument("--measure", action="store_true", help="home: measure only; home stays as it is")
    args = parser.parse_args()

    def say(text):
        print(text, flush=True)
    if not args.sim:
        sys.exit(real(args, say))
    if os.environ.get("TY_POLAR_SEALED") == "1":
        sys.exit(simulate(args, say))
    home = home_folder(True)
    home.mkdir(parents=True, exist_ok=True)
    prepare(config.example()["site"], home, True)       # what it fetches needs the network
    os.environ["KSTARS_DEV"] = str(kstarsdev.HOME)      # its home folder is another inside
    sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home))


if __name__ == "__main__":
    main()
