#!/usr/bin/env python3
"""Our own KStars's bolt guide (kstarsdev.py) tried from end to end on the
simulators: a pretend mount whose polar alignment bolts have slack in them is
aligned by doing only what the guide says, as someone at the bolts would.

    ./ty boltsim                      the EQ3 of the guide's list, 42' west and 24' too high
    ./ty boltsim --learn              its learning program first
    ./ty boltsim --spoken             by its spoken numbers alone, "U 1.2 E 2.3" (--aloud to hear them)
    ./ty boltsim --voice "English (Scotland)"   only whether KStars still has that voice chosen after a restart
    ./ty boltsim --focus              the pretend focuser turned while Ekos says how large the stars are
    ./ty boltsim --settle             whether a motorised corrector brings the axis to the pole and stops there (--unturned: by
                                     INDI's simulators as they come, which move neither the tube nor the picture as a real mount does)
    ./ty boltsim --time-limit         only whether a correction stops at its time limit, for a KStars without the bolt guide
    ./ty boltsim --own-test PROGRAM   KStars's own test of a motorised correction (its test_ekos_pac_sim, as built from one branch)
    ./ty boltsim --corrector          whether the guide closes when a motorised corrector is switched on
    ./ty boltsim --lose-voice on      stop the speech service of the run that is going (its KStars uses no other); off starts it again
    ./ty boltsim --pictures          the two Speak boxes as they look, for the request to KStars, on a display nobody sees
    ./ty boltsim --triangle [--south] the triangle KStars draws, first as it stands and then with the tracking stopped for a minute; from the same
                                     latitude south, to see that it is the right way up there
    ./ty boltsim --window            KStars on this screen at the live numbers, to try its voices by hand until it is closed
    ./ty boltsim --rates -1.2 0.8     bolts that turn it otherwise than the list says

It runs shut off from the real INDI server and Ekos's settings (ekospolar.py's
seal), in a home folder of its own. No mount, no camera.
"""
import argparse
import contextlib
import ctypes
import fcntl
import json
import math
import os
import re
import shlex
import shutil
import signal
import sqlite3
import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import config
import ekosmount
import ekospolar
import kstarsdev
import kstarswindow
import skylineexport

HOME = ekospolar.HOME.with_name("boltsim")
LIBC = ctypes.CDLL(None)
LOST = "lost"           # in the speech service's folder: the service is stopped while it is there
MOUNT = "Sky-Watcher EQ3 / EQ3-2 / EQ3 Pro"
BOLTS = {"right bolt": ("az", 1), "left bolt": ("az", -1), "rear bolt": ("alt", 1), "front bolt": ("alt", -1)}
PARTS = {"": 0, "⅛": 1 / 8, "¼": 1 / 4, "⅜": 3 / 8, "½": 1 / 2, "⅝": 5 / 8, "¾": 3 / 4, "⅞": 7 / 8}
MOST_TURNS = 40
# Stars of about second magnitude round the sky, for the spoken focus: RA in hours, Dec.
BRIGHT = ((0.68, 56.5), (2.06, 42.3), (3.41, 49.9), (5.99, 44.9), (8.99, 48.0), (11.06, 56.4), (13.79, 49.3), (15.58, 26.7), (17.94, 51.5),
          (20.37, 40.3), (22.72, 30.2))


@contextlib.contextmanager
def speech(heard, home=None):
    """A speech service of the run's own, silent unless `heard`: the seal hides this computer's (until 27 December 2026
    KStars reached none in here, and a run passed on words that were only in its log)."""
    folder = (home or HOME) / "speech"
    shutil.rmtree(folder, ignore_errors=True)
    shutil.copytree("/etc/speech-dispatcher", folder / "conf")
    if not heard:
        with open(folder / "conf/speechd.conf", "a") as conf:
            conf.write('\nAudioOutputMethod "alsa"\nAudioALSADevice "null"\n')
    with open(folder / "conf/modules/espeak-ng.conf", "a") as conf:
        conf.write("\nDebug 1\n")          # for languages()
    socket, lost, over = folder / "s.sock", folder / LOST, threading.Event()

    def start():
        with open(folder / "said.txt", "a") as out:
            return subprocess.Popen(["speech-dispatcher", "-s", "-t", "0", "-c", "unix_socket", "-S", socket, "-P", folder / "pid",
                                     "-C", folder / "conf", "-L", folder], stdout=out, stderr=out,
                                    env=dict(os.environ, **({} if heard else {"PULSE_SERVER": "unix:/nonexistent"})),
                                    preexec_fn=lambda: LIBC.prctl(1, signal.SIGTERM))

    def tend():
        """The service, stopped for as long as the file `lost` is there. In one thread from start to end: it ends with the thread
        that started it."""
        service = start()
        while not over.wait(0.2):
            if service and lost.exists():
                service.terminate()
                service.wait(10)
                service = None
                socket.unlink(missing_ok=True)
            elif not service and not lost.exists():
                service = start()
        if service:
            service.terminate()
            service.wait(10)
    tending = threading.Thread(target=tend, daemon=True)
    tending.start()
    try:
        end = time.monotonic() + 15
        while not socket.exists():
            if time.monotonic() > end:
                sys.exit(f"the run's own speech service did not start: see {folder / 'said.txt'}")
            time.sleep(0.1)
        os.environ["SPEECHD_ADDRESS"] = f"unix_socket:{socket}"
        yield
    finally:
        over.set()
        tending.join(15)


def languages(say):
    """Whether what Ekos said was read as English: the words in its log are right in any language. On 28 December 2026 it read the
    numbers to the owner in another one at each start."""
    told = re.findall(r'Successfully set voice to "([^"]+)"', (HOME / "speech/espeak-ng.log").read_text(errors="replace"))
    good = bool(told) and all(language.startswith("en") for language in told)
    say(f"  {'ok  ' if good else 'FAIL'} read aloud as {', '.join(sorted(set(told))) or 'nothing the speech service noted'}")
    return good


def loses_voice(log, say):
    """The speech service stopped while Ekos speaks, and started again: said once in the log, and speaking again soon after."""
    lost = HOME / "speech" / LOST

    def lines(seconds, wanted=None):
        """KStars's log for this long, or until a line has `wanted`."""
        end, got = time.monotonic() + seconds, []
        while time.monotonic() < end and not (wanted and got and wanted in got[-1]):
            line = log.readline()
            if line.endswith("\n"):
                got.append(line)
            else:
                time.sleep(0.1)
        return got
    log.seek(0, 2)
    lost.touch()
    try:        # past the half minute after which it tries again: that failure is not to be said
        gone = sum("Text to speech failed" in line for line in lines(45))
    finally:
        lost.unlink()
    began = time.monotonic()
    log.seek(0, 2)
    back = any("Ekos says" in line for line in lines(45, "Ekos says"))
    took = time.monotonic() - began
    good = gone == 1 and back and took < 35         # half a minute, and a picture
    say(f"  {'ok  ' if good else 'FAIL'} the speech service stopped: its failure said {gone} times; started again: "
        + (f"speaking after {took:.0f} s" if back else "still silent after 45 s"))
    return good


def kstars(window=False):
    """The command that starts the KStars kstarsdev.py built, on the sealed network and D-Bus; `window` puts it on the X display."""
    app = HOME / ".var/app" / ekospolar.APP
    return ["flatpak", "build", "--die-with-parent", "--share=network", "--share=ipc", "--socket=session-bus",
            f"--filesystem={kstarsdev.HOME}", f"--filesystem={HOME}",
            *(["--env=QT_QPA_PLATFORM=xcb", "--socket=x11"] if window else ["--env=QT_QPA_PLATFORM=offscreen"]),
            "--env=LD_LIBRARY_PATH=/app/lib", "--env=GSCDAT=/app/share/GSC", f"--env=HOME={HOME}", f"--env=XDG_CONFIG_HOME={app / 'config'}",
            f"--env=SPEECHD_ADDRESS={os.environ['SPEECHD_ADDRESS']}",
            f"--env=XDG_DATA_HOME={app / 'data'}", f"--env=XDG_CACHE_HOME={app / 'cache'}", *kstarswindow.environment(),
            *(["--env=KDE_FULL_SESSION=true"] if kstarswindow.environment() else []),      # else Ekos opens at its smallest
            str(kstarsdev.APP), "kstars"]


class Bolts:
    """A mount's polar error (degrees, Ekos's signs) and the bolts that change it, `slack` turns loose."""

    def __init__(self, az, alt, az_rate, alt_rate, slack=0.2):
        self.error, self.rate = {"az": az, "alt": alt}, {"az": az_rate, "alt": alt_rate}
        self.slack, self.play = slack, {"az": 0.0, "alt": 0.0}

    def turn(self, bolt, turns):
        """Turn a bolt in (out when negative): the slack is taken up before the mount moves."""
        axis, way = BOLTS[bolt]
        was, turns = self.play[axis], turns * way
        self.play[axis] = min(self.slack, max(0.0, was - turns))
        self.error[axis] += self.rate[axis] * (turns - (was - self.play[axis]))

    def creep(self, bolt, way):
        """Turn a little at a time with an eye on the error, until it is gone (or five turns made)."""
        for _ in range(2500):
            if abs(self.error[BOLTS[bolt][0]]) < 1 / 60:
                break
            self.turn(bolt, 0.002 * way)

    def __str__(self):
        return f"azimuth {self.error['az'] * 60:+.1f}', altitude {self.error['alt'] * 60:+.1f}'"


def told(text):
    """What the guide's words ask for: "done", (bolt, way, turns) with turns None for "until it is
    gone", or None while it asks for nothing (it says to wait, or that it is measuring)."""
    if "Both are good" in text:
        return "done"
    if "Wait:" in text:
        return None
    got = re.search(r"Turn the (.+?) (anti|counter)?clockwise, (?:a little at a time|(\d*)([⅛¼⅜½⅝¾⅞]?) turns?)\.", text)
    if not got:
        return None
    little = got[3] is None
    return got[1], -1 if got[2] else 1, None if little else int(got[3] or 0) + PARTS[got[4]]


def heard(line):
    """What a line of KStars's log says was spoken: the axis's way to go in arcminutes, up and east
    positive ("up 1.2 west 2.3" is 1.2, -2.3), or None."""
    got = re.search(r'says: "(up|down),? ([\d.]+) (east|west),? ([\d.]+)"', line)
    return got and (float(got[2]) * (1 if got[1] == "up" else -1), float(got[4]) * (1 if got[3] == "east" else -1))


def by_ear(pretend, moved, hear, say):
    """Align by the spoken numbers alone, as someone at the bolts who sees no screen: up-down, then
    across, turning a bolt a bit and the other way if its number grew. Returns the turns made."""
    turns = 0
    for axis, bolts in ((0, ("front bolt", "rear bolt")), (1, ("left bolt", "right bolt"))):
        bolt, left = 0, hear()[axis]
        while abs(left) > 1.5 and turns < MOST_TURNS:
            pretend.turn(bolts[bolt], 0.5 if abs(left) > 45 else 0.25 if abs(left) > 20 else 0.1 if abs(left) > 8 else 0.03)
            moved()
            turns += 1
            now = hear()[axis]
            say(f"  {turns}. {bolts[bolt]}: hears {left:+.1f}, then {now:+.1f}")
            if abs(now) > abs(left) + 0.5 or now * left < 0:
                bolt = 1 - bolt
            left = now
    return turns


def asked(kind, payload):
    """A test for Live.wait(): the guide's words, once they ask for something."""
    if kind == "new_polar_state" and (ask := told(payload.get("message") or "")):
        return payload["message"], ask


def remembers(chosen, again, say=print):
    """Make these choices in KStars; or, started `again`, see whether they are still the ones made."""
    ekos = ekospolar.Simulated(say, HOME, kstars())
    try:
        if not again:
            ekos.live.tell("align_set_all_settings", **chosen)
        at = len(ekos.live.said)
        ekos.live.tell("align_get_all_settings")
        _, got = ekos.live.wait(lambda kind, payload: {k: payload[k] for k in chosen} if isinstance(payload, dict) and chosen.keys() <= payload.keys() else None,
                                20, at, "its settings")
        say(f"{'after a restart' if again else 'chosen'}: {got!r}")
        return 0 if got == chosen else 1
    finally:
        ekos.close()


def skyline_there(say=print):
    """Whether KStars, started on it, has the skyline that skylineexport.py wrote into its database."""
    ekos = ekospolar.Simulated(say, HOME, kstars())
    try:
        at = len(ekos.live.said)
        ekos.live.tell("artificial_horizon_get")
        _, regions = ekos.live.wait(lambda kind, payload: payload if kind == "artificial_horizon_get" else None, 20, at, "its horizons")
        wanted, got = json.loads((HOME / "skyline.json").read_text()), {r["name"]: r for r in regions}
        good = len(regions) == len(wanted) and all(
            name in got and got[name]["enabled"] == on and len(got[name]["points"]) == len(points)
            and all(abs((p["az"] - az + 180) % 360 - 180) < 0.01 and abs(p["alt"] - alt) < 0.01
                    for p, (az, alt) in zip(got[name]["points"], points)) for name, on, points in wanted)
        say(f"{'KStars has them' if good else 'NOT as written'}: {[(r['name'], r['enabled'], len(r['points'])) for r in regions]}")
        return 0 if good else 1
    finally:
        ekos.close()


def focusing(voice, say=print):
    """Turn the pretend focuser in from far out and through the best place while Ekos frames, and hear
    how large it says the stars are at each: smallest at the best place, and larger the further from it."""
    ekos = ekospolar.Simulated(say, HOME, kstars())
    try:
        focuser, place = "Focuser Simulator", "ABS_FOCUS_POSITION"
        ekos.indi.wait_for(focuser, place, 20)
        # As it comes the simulator's stars are 3.5" across on pixels of 3.6", too small for Ekos to find once sharp.
        # Here 12" at best and 240" at 30000 steps from it: 3 pixels and 65.
        best = 36700
        ekos.indi.set(ekospolar.CAMERA, "SIM_FOCUSING", SIM_FOCUS_POSITION=best, SIM_FOCUS_MAX=30000, SIM_SEEING=12)
        ekos.live.tell("focus_set_all_settings", focusExposure=1, focusSpeak=True, **({"ekosVoice": voice} if voice else {}))
        # At a bright star near the meridian: where the pretend mount happens to point there may be none bright enough to show
        # once its light is spread over a wide disc (27 December 2026: "no stars" far out, in one run of two).
        turning = (18.697374558 + 24.06570982441908 * (time.time() / 86400 - 10957.5)) % 24      # at Greenwich, the simulator's site
        ekos.goto(*min(BRIGHT, key=lambda star: abs((star[0] - turning + 12) % 24 - 12)))
        log, began, heard_at = open(HOME / "kstars.log", encoding="utf-8", errors="replace"), False, []
        for away in (30000, 20000, 12000, 6000, 0, -6000):
            ekos.indi.set(focuser, place, FOCUS_ABSOLUTE_POSITION=best + away)
            # Its count, too: the state is still Ok from before for a moment.
            ekos.indi.wait(lambda: ekos.indi.props[(focuser, place)]["state"] == "Ok" and
                           abs(float(ekos.indi.get(focuser, place, "FOCUS_ABSOLUTE_POSITION")) - best - away) < 1, 60, "the focuser")
            if not began:
                ekos.live.tell("focus_loop")
                began = True
            log.seek(0, 2)
            end, got = time.monotonic() + 45, []
            while len(got) < 2 and time.monotonic() < end:      # the first picture may be from while it moved
                line = log.readline()
                if not line.endswith("\n"):
                    time.sleep(0.1)
                elif said := re.search(r'Ekos says: "([^"]+)"', line):
                    got.append(said[1])
            heard_at.append(got[-1] if got else None)
            if away == 12000:       # as the sweep on the real focuser keeps one at each place
                kept = ekosmount.keep_picture(SimpleNamespace(home=HOME, live=ekos.live), best + away, {"at": time.time()},
                                              folder=HOME / "sweep-pictures")
                say(f"  a picture kept: {kept}")
            say(f"  {away:+6d} from the best place: {', '.join(got) or 'nothing said'}")
        voiced = languages(say) and loses_voice(log, say)
        ekos.live.tell("focus_stop")
        sizes = [float(words) if re.fullmatch(r"[\d.]+", words or "") else None for words in heard_at]
        good = kept and voiced and None not in sizes and sizes[:5] == sorted(sizes[:5], reverse=True) and sizes[5] > sizes[4]
        say("focus by ear works" if good else "focus by ear does NOT work")
        return 0 if good else 1
    finally:
        ekos.close()


def gives_way(live, say):
    """A motorised corrector (INDI's pretend one) switched on while the guide asks for a turn: the guide has to close, so that its
    motors and a hand on the bolts do not work against each other."""
    since = len(live.said)
    live.tell("option_set", options=[{"name": "pAHAutoPACCorrection", "value": True}])      # its box in the settings, applied
    live.wait(lambda kind, payload: True if kind == "new_polar_state" and payload.get("message") and not told(payload["message"])
              else None, 60, since, "anything but a turn")
    since = len(live.said)
    time.sleep(20)
    still = [payload["message"] for kind, payload in live.said[since:] if kind == "new_polar_state" and told(payload.get("message") or "")]
    say(f"  {'FAIL' if still else 'ok  '} the corrector switched on: {f'the guide still says {still[-1]!r}' if still else 'the guide closed, no more turns asked for'}")
    return not still


GIVES_UP_S = 60         # longer than gives_way() takes, so that the correction is still under way after it


def gives_up(ekos, say):
    """The corrector at work, and then pictures with no stars in them, as under cloud: the correction has to stop when its time is up,
    not go on for as long as such pictures come. (Swinging the mount off instead gave pictures on the way that solved, as an error of
    43 degrees, and KStars stopped for that: 28 December 2026.)"""
    log = HOME / "kstars.log"
    since = len(log.read_text(errors="replace"))
    ekos.indi.set(ekospolar.CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=0)
    until = time.monotonic() + GIVES_UP_S + 60
    while time.monotonic() < until and "PAC: Correction timeout" not in log.read_text(errors="replace")[since:]:
        time.sleep(1)
    said = log.read_text(errors="replace")[since:]
    unsolved, unclear = said.count("Refresh solver failed"), said.count("Could not estimate mount rotation")
    stopped = "PAC: Correction timeout" in said
    good = unsolved + unclear > 0 and stopped
    say(f"  {'ok  ' if good else 'FAIL'} {unsolved} pictures not solved and {unclear} that could not tell the error: the correction "
        f"{'stopped when its time was up' if stopped else 'did not stop'} ({GIVES_UP_S} s)")
    return good


def as_a_real_mount(site, ending, swings=True):
    """What INDI's simulators leave out as the corrector moves the axis: turning the base swings the tube in hour angle too (base_turn), and
    the camera's pictures turn. Without the first KStars, before any change of ours, took a mount 0.6' from the pole for 49' off, and
    ordered it away (28 December 2026, at dec 50, 70 degrees from the meridian). `swings` False: only the pictures turn, for a caller that
    swings the tube itself. KStars tells a bolt from the mount's own creep by that turn: without it a level turned 183' was
    never followed (29 December 2026)."""
    import indi
    import mount
    camera, scope, given, first, swung = indi.Indi(), indi.Indi(), None, None, None
    try:
        while not ending.is_set():
            scope.pump(0.1)
            west, low = (scope.get(ekospolar.MOUNT, "MOUNT_MODEL", name) for name in ("MM_MA", "MM_ME"))
            ra, dec = (scope.get(ekospolar.MOUNT, "EQUATORIAL_PE", name) for name in ("RA_PE", "DEC_PE"))
            if None in (west, low, ra, dec):
                continue
            first = float(west) if first is None else first
            if swings and swung != float(west):
                swung = float(west)
                scope.set(ekospolar.MOUNT, "MOUNT_MODEL", MM_IH=ekospolar.base_turn(first, swung, site["latitude"]), MM_MA=swung, MM_ME=float(low))
            east = -float(west) / 60 / math.cos(math.radians(site["latitude"]))
            turn = ekosmount.picture_turn(mount.true_sidereal(site) - float(ra) * 15, float(dec), east, -float(low) / 60, site["latitude"])
            if given is None or abs(turn - given) > 0.003:
                camera.set(ekospolar.CAMERA, "SIMULATOR_SETTINGS", SIM_ROTATION=ekosmount.PICTURE_WAY * turn)
                given = turn
            camera.pump(0.05)
    except (OSError, indi.IndiError):
        pass                        # the servers have been stopped
    finally:
        camera.close()
        scope.close()


SETTLED = 2             # arcminutes: what KStars is told to call aligned


def settles(live, say):
    """A motorised corrector left to work: KStars has to say it is aligned, and the pretend mount's own axis has to be there."""
    log = HOME / "kstars.log"
    since = len(log.read_text(errors="replace"))
    live.tell("option_set", options=[{"name": "pAHCorrectionTimeout", "value": 150}, {"name": "pAHSuccessThreshold", "value": SETTLED},
                                     {"name": "pAHAutoPACCorrection", "value": True}])
    until, said = time.monotonic() + 180, ""
    while time.monotonic() < until and not re.search("PAC: (Polar alignment successful|Correction timeout)", said):
        time.sleep(1)
        said = log.read_text(errors="replace")[since:]
    left = math.inf
    for old_ma, ma, old_me, me in re.findall(r"Applied PAC correction: MA (\S+) -> (\S+), ME (\S+) -> (\S+)", said):
        say(f"  a correction: the axis was {math.hypot(float(old_ma), float(old_me)):.1f}' from the pole, and is {(left := math.hypot(float(ma), float(me))):.1f}'")
    reached = "PAC: Polar alignment successful" in said
    good = reached and left <= SETTLED + 1
    say(f"  {'ok  ' if good else 'FAIL'} the correction {'ended aligned, by KStars' if reached else 'did not settle'}; the axis is really {left:.1f}' from the pole")
    return good


def own_test(program, threshold=None):
    """KStars's own test_ekos_pac_sim, with INDI's three simulators connected on the port it looks for them at."""
    program = Path(program).resolve()
    indexes = HOME / ".var/app" / ekospolar.APP / "data/kstars/astrometry"
    # The simulators get a home with nothing kept in it, and start on the filter the test asks for: from ours the camera
    # went back to its first filter as KStars connected, and the test stopped there (28 December 2026).
    clean = HOME / "own-test"
    shutil.rmtree(clean, ignore_errors=True)
    clean.mkdir(parents=True)
    # It points at the meridian at dec 80, so its stars go with the hour: at 12.8h there were too few for the indexes the other
    # runs use, and every picture failed; the next finer one is added.
    kept, indexes = indexes, clean / "astrometry"
    indexes.mkdir()
    for index in [*kept.glob("index-*.fits"), config.DATA / "cache/index-4107.fits"]:
        try:
            os.link(index, indexes / index.name)
        except OSError:         # kept on the other disk
            shutil.copyfile(index, indexes / index.name)
    inside = f"""HOME={shlex.quote(str(clean))} indiserver -p 7630 indi_simulator_telescope indi_simulator_ccd indi_simulator_pac 2>/dev/null &
        sleep 3
        for device in "Telescope Simulator" "CCD Simulator" "Alignment Correction Simulator"
        do indi_setprop -p 7630 "$device.CONNECTION.CONNECT=On"; done
        sleep 2
        indi_setprop -p 7630 "CCD Simulator.FILTER_SLOT.FILTER_SLOT_VALUE=8"
        {f"export PAC_TEST_THRESHOLD={threshold}" if threshold else ""}
        PAC_TEST_INDEX_DIR={shlex.quote(str(indexes))} {shlex.quote(str(program))}
        code=$?; kill %1; exit $code"""
    return subprocess.run([*kstars()[:-1], "bash", "-c", inside], cwd=HOME, timeout=2400).returncode


def speak_box(tabs, path, say):
    """The tabs this Speak box is in, brought to the front one inside the other, and Ekos's window as it is then."""
    try:
        for name in tabs:
            try:
                kstarswindow.show(name)
            except Exception:           # noqa: BLE001  no answer, as when a build has the laptop: once more
                time.sleep(10)
                kstarswindow.show(name)
        say(f"  picture: {kstarswindow.picture('Ekos - Simulators Profile', path)}")
    except Exception:
        kstarswindow.screen(path.with_name("failed.png"))
        raise


def align(pretend, learn, east=False, spoken=False, voice=None, window=False, corrector=False, pictures=False, settle=None, triangle=False, say=print):
    import mount
    site = dict(config.example()["site"], longitude=float(os.environ["TY_SIM_LONGITUDE"]), latitude=float(os.environ["TY_SIM_LATITUDE"]))   # as KStars was given it
    dec = math.copysign(50, site["latitude"])
    began = time.monotonic()
    ekos = ekospolar.Simulated(say, HOME, kstars(window))
    live = ekos.live

    def place(first=None):
        west = -pretend.error["az"] * 60 * math.cos(math.radians(site["latitude"]))
        zero = 0.0 if first is None else ekospolar.base_turn(first, west, site["latitude"])
        ekos.axis(west, -pretend.error["alt"] * 60, zero)
        return west
    ending = threading.Event()
    try:
        # As ekospolar.sim(): 10° from the meridian and away from it, so no step crosses it.
        way = 1 if east else -1
        ra = (mount.true_sidereal(site) + way * 10) / 15
        first = place()
        ekos.goto(ra, dec)
        say(f"  the pretend mount: {pretend}; its bolts have {pretend.slack} turn of slack")
        settings = {"pAHExposure": 2, "pAHRefreshAlgorithm": "Plate Solve", "kcfg_PAHAutoPACCorrection": False,
                    "pAHBoltMount": MOUNT, "pAHBoltHandsFree": spoken, "pAHBoltDials": False, "pAHSpeak": spoken,
                    **({"ekosVoice": voice} if voice else {}),
                    "pAHDirection": "East" if east else "West"}
        if settle == "turned" or not settle:
            threading.Thread(target=as_a_real_mount, args=(site, ending, settle == "turned"), daemon=True).start()
        _, error = ekospolar.measure(live, lambda n: ekos.goto(ra + way * n * ekospolar.STEP / 15, dec), settings, say)
        say(f"  Ekos measures {ekospolar.words(error)}")
        at = len(live.said)
        if corrector or settle:         # KStars has it on from the start
            live.tell("option_set", options=[{"name": "pAHAutoPACCorrection", "value": False}])
            time.sleep(1)
        live.tell("polar_refresh", value=2)
        if settle:
            live.wait(lambda kind, payload: payload if kind == "new_polar_state" and "updatedError" in payload else None, 60, at, "its first figures")
            if settle != "time limit":
                return 0 if settles(live, say) else 1
            live.tell("option_set", options=[{"name": "pAHCorrectionTimeout", "value": GIVES_UP_S}, {"name": "pAHSuccessThreshold", "value": 0.1},
                                             {"name": "pAHAutoPACCorrection", "value": True}])
            until = time.monotonic() + 60       # its time runs from the first order
            while time.monotonic() < until and "PAC: Commanding corrector" not in (HOME / "kstars.log").read_text(errors="replace"):
                time.sleep(1)
            return 0 if gives_up(ekos, say) else 1
        if pictures:
            live.wait(lambda kind, payload: payload if kind == "new_polar_state" and "updatedError" in payload else None, 60, at, "its first figures")
            speak_box(("Align", "Polar Alignment"), HOME / "pictures/speak-align.png", say)
            live.tell("polar_stop")
            time.sleep(3)
            live.tell("focus_set_all_settings", focusExposure=1, focusSpeak=True)
            live.tell("focus_loop")
            time.sleep(8)
            speak_box(("Focus",), HOME / "pictures/speak-focus.png", say)
            return 0
        if triangle:
            def figures(kind, payload):
                return payload if kind == "new_polar_state" and "updatedError" in payload else None
            where = "south" if dec < 0 else "north"
            live.wait(figures, 60, len(live.said), "its first figures")
            for _ in range(6):          # the triangle is as long as the error: 49' of a 76' picture
                live.tell("polar_set_zoom", scale=0.5)
            for name in ("tracking", "not-tracking"):
                if name == "not-tracking":
                    ekos.indi.set(ekospolar.MOUNT, "TELESCOPE_TRACK_STATE", TRACK_OFF="On")
                    time.sleep(60)
                _, now = live.wait(figures, 60, len(live.said), "its figures")
                say(f"  {name}: Ekos has azimuth {now['updatedAZError'] * 60:+.1f}', altitude {now['updatedALTError'] * 60:+.1f}'")
                speak_box(("Align", "Polar Alignment"), HOME / f"pictures/triangle-{where}-{name}.png", say)
            # A picture that can't be solved has no error, so a triangle over it would be another picture's.
            log = HOME / "kstars.log"
            since = len(log.read_text(errors="replace"))
            ekos.indi.set(ekospolar.CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=0)
            until = time.monotonic() + 60
            while (failed := log.read_text(errors="replace")[since:].count("Refresh solver failed")) < 2 and time.monotonic() < until:
                time.sleep(0.5)
            say(f"  no stars: {failed} pictures not solved")
            speak_box(("Align", "Polar Alignment"), HOME / f"pictures/triangle-{where}-unsolved.png", say)
            return 0 if failed > 1 else 1
        if window:
            say(f"KStars is open at the live numbers, Speak {'on' if spoken else 'not ticked'}. Close it to end")
            started_by = os.getppid()       # the job stopped: another parent, and KStars is closed below
            while ekos.kstars.poll() is None and os.getppid() == started_by:
                time.sleep(1)
            return 0
        if not spoken:          # the numbers alone need no bolt guide
            try:
                at, (text, ask) = live.wait(asked, 60, at, "its first instruction")
            except TimeoutError:
                say("  what it said instead: " + repr([p["message"] for kind, p in live.said[at:] if kind == "new_polar_state" and p.get("message")][-4:]))
                raise
        if corrector:
            # Aligned to KStars is within 30', which one correction reaches: it is to be kept at it.
            live.tell("option_set", options=[{"name": "pAHCorrectionTimeout", "value": GIVES_UP_S}, {"name": "pAHSuccessThreshold", "value": 0.1}])
            good = gives_way(live, say)
            return 0 if gives_up(ekos, say) and good else 1
        if learn:
            at = len(live.said)
            live.tell("polar_bolt_tune", value=True)
            at, (text, ask) = live.wait(asked, 60, at, "the first turn of its learning program")
        if spoken:
            log = open(HOME / "kstars.log", encoding="utf-8", errors="replace")

            def hear():
                """The third picture's numbers from now: the first may have been taken as the bolt turned."""
                log.seek(0, 2)
                end, got = time.monotonic() + 60, []
                while len(got) < 3:
                    if time.monotonic() > end:
                        sys.exit("Ekos said no numbers in 60 s")
                    line = log.readline()
                    if not line.endswith("\n"):
                        time.sleep(0.1)
                    elif numbers := heard(line):
                        got.append(numbers)
                return got[-1]
            turns = by_ear(pretend, lambda: place(first), hear, say)
            good = max(map(abs, pretend.error.values())) * 60 <= 4
            say(f"{'aligned' if good else 'NOT aligned'} by ear in {turns} turns, {time.monotonic() - began:.0f} s: {pretend}")
            return 0 if good else 1
        turns = 0
        while True:
            say(f"  {turns + 1}. {' / '.join(text.splitlines())}")
            if ask == "done" or turns == MOST_TURNS:
                break
            bolt, way, much = ask
            if much is None:
                pretend.creep(bolt, way)
            else:
                pretend.turn(bolt, way * much)
            place(first)
            turns += 1
            say(f"     turned: the mount is really at {pretend}")
            time.sleep(4)               # the picture being taken as the bolt turned is no judge of it
            at = len(live.said)
            live.tell("polar_bolt_turned")
            # A KStars built without the remote app's bolt orders keeps to its first instruction for ever (29 December 2026).
            live.wait(lambda kind, p: kind == "new_polar_state" and "Hands off" in (p.get("message") or ""), 20, at,
                      "word that a bolt was turned: this KStars may be built without the remote app's bolt orders")
            at, (text, ask) = live.wait(asked, 90, at, "what to do next")
        # 3' is the guide's own idea of good, 1' what its measuring may be out by.
        good = ask == "done" and max(map(abs, pretend.error.values())) * 60 <= 4
        say(f"{'aligned' if good else 'NOT aligned'} in {turns} turns, {time.monotonic() - began:.0f} s: {pretend}")
        return 0 if good else 1
    finally:
        ending.set()
        (HOME / "said.json").write_text(json.dumps([m for m in live.said if m[0] == "new_polar_state"], indent=1))
        ekos.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--azimuth", type=float, default=-42.0, help="arcminutes the axis is east of the pole")
    parser.add_argument("--altitude", type=float, default=24.0, help="arcminutes it is too high")
    parser.add_argument("--rates", type=float, nargs=2, default=(1.92, 1.5), metavar=("AZ", "ALT"),
                        help="degrees a turn of the bolts moves it")
    parser.add_argument("--east", action="store_true", help="east of the meridian, not west (another star field)")
    parser.add_argument("--learn", action="store_true", help="run the guide's learning program first")
    parser.add_argument("--spoken", action="store_true", help="go by the numbers it says aloud, and press nothing")
    parser.add_argument("--aloud", action="store_true", help="with --spoken: let this computer be heard saying it")
    parser.add_argument("--voice", metavar="NAME", help="the voice to choose; without --spoken, only see that KStars remembers it")
    parser.add_argument("--window", action="store_true", help="show KStars on this screen, able to speak, and leave it to be tried by hand")
    parser.add_argument("--pictures", action="store_true", help="only take pictures of the two Speak boxes")
    parser.add_argument("--focus", action="store_true", help="the pretend focuser turned by hand, and how large Ekos says the stars are")
    parser.add_argument("--skyline", action="store_true", help="whether KStars takes the measured skyline from ./ty skylineexport --kstars")
    parser.add_argument("--kept", action="store_true", help="only see that KStars remembers the bolt guide's mount and boxes after a restart")
    parser.add_argument("--again", action="store_true", help=argparse.SUPPRESS)      # the second start of --voice and --kept
    parser.add_argument("--corrector", action="store_true", help="only whether the guide closes when a motorised corrector is switched on")
    parser.add_argument("--settle", action="store_true", help="whether a motorised corrector brings the axis to the pole and stops there")
    parser.add_argument("--unturned", action="store_true", help="with --settle: INDI's simulators as they come")
    parser.add_argument("--time-limit", action="store_true", help="only whether a correction stops at its time limit")
    parser.add_argument("--triangle", action="store_true", help="pictures of the triangle KStars draws, tracking, not tracking and with no stars to solve")
    parser.add_argument("--south", action="store_true", help="with --triangle: from the same latitude south")
    parser.add_argument("--own-test", metavar="PROGRAM", help="run this build of KStars's own test_ekos_pac_sim")
    parser.add_argument("--threshold", type=int, metavar="ARCMIN", help="with --own-test: aligned within this. At its own 5 the first altitude "
                        "figure is on the edge of what KStars leaves alone, and the run goes either way; 8 is clear of it")
    parser.add_argument("--lose-voice", choices=["on", "off"], help="stop, or start again, the speech service of the run that is going")
    args = parser.parse_args()
    if args.lose_voice:
        lost = HOME / "speech" / LOST
        if not (HOME / "speech/s.sock").exists() and not lost.exists():
            sys.exit("no run is going: ./ty boltsim --window")
        sys.exit(lost.touch() if args.lose_voice == "on" else lost.unlink(missing_ok=True))
    if os.environ.get("TY_POLAR_SEALED") == "1":
        if args.skyline:
            sys.exit(skyline_there(lambda text: print(text, flush=True)))
        if args.own_test:
            sys.exit(own_test(args.own_test, args.threshold))
        if args.focus:
            sys.exit(focusing(args.voice, lambda text: print(text, flush=True)))
        if args.voice and not args.spoken:
            sys.exit(remembers({"pAHSpeak": True, "ekosVoice": args.voice}, args.again, lambda text: print(text, flush=True)))
        if args.kept:
            sys.exit(remembers({"pAHBoltMount": MOUNT, "pAHBoltHandsFree": True, "pAHBoltDials": True}, args.again,
                               say=lambda text: print(text, flush=True)))
        pretend = Bolts(args.azimuth / 60, args.altitude / 60, *args.rates)
        with kstarswindow.private(HOME) if args.pictures or args.triangle else contextlib.nullcontext():
            sys.exit(align(pretend, args.learn, args.east, args.spoken or args.pictures, args.voice, args.window or args.pictures or args.triangle,
                           args.corrector, args.pictures, "time limit" if args.time_limit else args.settle and ("unturned" if args.unturned else "turned"), args.triangle,
                           lambda text: print(text, flush=True)))
    if not (kstarsdev.APP / "files/bin/kstars").exists():
        sys.exit("our own KStars is not there yet: ./ty kstarsdev build, then ./ty kstarsdev install")
    HOME.mkdir(parents=True, exist_ok=True)
    alone = open(HOME / "run.lock", "w")        # the runs share this home: one at a time, held until this one ends
    try:
        fcntl.flock(alone, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("another pretend run is going: this one starts when it ends", flush=True)
        fcntl.flock(alone, fcntl.LOCK_EX)
    # KStars has the simulators keep their settings, so one run's were the next one's: a camera with its stars hidden gave two runs
    # an empty sky (28 December 2026). Each run starts from the simulators' own.
    for kept in (HOME / ".indi").glob("*Simulator_config.xml*"):
        kept.unlink()
    os.environ["KSTARS_DEV"] = str(kstarsdev.HOME)          # the sealed run has a home of its own
    site = config.example()["site"]
    if not (args.focus or args.skyline):
        last = 10 + 2 * ekospolar.STEP              # from the meridian to the third picture, which is then in Cassiopeia
        there = 150 if args.south else 0            # at dec -50 the stars are thick in Vela, 10h, and too few to solve at 0h
        site = ekospolar.sky_at(site, there + (-last if args.east else last))
        if args.south:
            site["latitude"] *= -1
        os.environ.update(TY_SIM_LONGITUDE=str(site["longitude"]), TY_SIM_LATITUDE=str(site["latitude"]))
    ekospolar.prepare(site, HOME)
    if args.pictures or args.triangle:       # wide enough for the whole row the box is in
        with open(HOME / ".var/app" / ekospolar.APP / "config/kstarsrc", "a") as settings:
            settings.write("\n[Ekos]\nEkosWindowWidth={}\nEkosWindowHeight={}\n".format(*((1400, 1250) if args.triangle else (1000, 850))))
    book = HOME / ".var/app" / ekospolar.APP / "data/kstars/userdb.sqlite"
    if (args.window or args.pictures or args.triangle) and book.exists():       # with only one profile Ekos opens a welcome wizard over everything
        with contextlib.closing(sqlite3.connect(book)) as db, db:
            if db.execute("select count(*) from profile").fetchone()[0] == 1:
                db.execute("insert into profile (name, host, port, autoconnect, guidertype, indihub, portselector, driversource) "
                           "values ('No wizard', 'localhost', 7624, 0, 0, 0, 0, 'system')")
    with contextlib.closing(sqlite3.connect(book)) if book.exists() else contextlib.nullcontext() as db:
        if db:
            with db:
                db.execute("delete from driver where label='Alignment Correction Simulator'")
                if args.corrector or args.settle or args.time_limit:
                    db.execute("insert into driver (label, role, profile) select 'Alignment Correction Simulator', 'Aux1', id from profile where name='Simulators'")
        elif args.corrector or args.settle or args.time_limit:
            sys.exit("run ./ty boltsim once first: KStars makes its profile then")
    if args.skyline:
        every = skylineexport.surveys() or sys.exit("no skyline has been measured")
        for _ in range(2):                  # the first is replaced
            skylineexport.into_kstars(book, every)
        (HOME / "skyline.json").write_text(json.dumps([(name, on, skylineexport.kstars_points(line, h)) for name, line, h, on in every]))
    with speech(args.aloud or args.window):
        failed = ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), HOME)
        if args.kept or (args.voice and not args.spoken and not args.focus):
            failed = failed or ekospolar.sealed([*sys.argv[1:], "--again"], Path(__file__).resolve(), HOME)
    sys.exit(failed)


if __name__ == "__main__":
    main()
