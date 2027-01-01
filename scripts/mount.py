#!/usr/bin/env python3
"""Drive the mount through the SynScan handset's serial port.

    ./ty mount status     where it is pointing, and whether it is moving
    ./ty mount nudge      from home, tip the tube 5° and bring it back: the
                          smallest move there is, for someone standing beside
                          the mount to see that it really turns
    ./ty mount settime    give the handset this computer's date, time and the
                          site's position, so they need not be typed on its
                          keypad: press ENTER through its start-up screens to
                          the main menu first. Moves nothing.
    ./ty mount zenith     point straight up and hold there (tracking off)
    ./ty mount goto M81   point at a catalogue object and track it
    ./ty mount goto M81 --solve   ...then photograph the sky, work out the real
                          aim, and correct it until the object is centred
    ./ty mount point 225 10   point at compass bearing 225°, 10° up, and hold
    ./ty mount drift      measure how fast the aim is sliding in Dec and set
                          the Dec motor creeping the other way to cancel it
    ./ty mount compensate measure the polar axis, say how to fix it, and
                          meanwhile cancel the drift it causes. After this,
                          every GoTo starts with the creep its part of the sky
                          needs. It slews about 25° twice to take its measure.
    ./ty mount pointing   go to eight hour angles, four each side of the
                          meridian, plate-solve at each and say how far out
                          the aim is: is one correction for each side enough?
                          The tube swings over the pole once.
    ./ty mount findhome   after polar alignment: plate-solve at eight hour angles,
                          four each side of the meridian, in one run, and work
                          out from them where the home position really is.
                          The tube swings over the pole once.
    ./ty mount truehome   drive to the home position findhome has just found,
                          for the two joints to be marked there. Then switch
                          the handset off and on with the mount on its marks,
                          and run findhome again to see what is left. Without
                          a handset it records that place as home itself.
    ./ty mount sync       photograph the sky where it is now, work out the real
                          aim, and remember the error for later GoTos. Do this
                          once after setting up, on any patch of stars.
    ./ty mount home       back to the home position (pointing at the pole)
    ./ty mount stop       stop all motion now

The handset must be switched on and past its start-up screens. "Home" means
where the mount sat when the handset was powered on, which the handset reads
as RA axis 0° and Dec 90°.

Until you have logged out and back in since being added to the dialout group,
run it as:  sudo -u $USER -g dialout ./ty mount zenith

Add --demo to any command to try it against a simulated mount with nothing
plugged in:  ./ty mount --demo goto M27
"""
import argparse
import atexit
import contextlib
import os
import functools
import json
import math
import signal
import sys
import threading
import time
STARTED = time.monotonic()   # for the jog's timings: from the process starting, imports and all
from pathlib import Path

import serial

import activity
import config
import filepaths
import records
import host
import tracking
from interface import Refusal, emit, run as answer
from planning.targets import (LAST_SOLVE, PLANETS, STARS, find_target, last_solve,  # noqa: F401
                              location, offset_target, true_sidereal, wrap)
from watch import Watching

ROOT = config.ROOT
# How far the handset's idea of sidereal time is from the true one, in degrees.
# Its clock and location are wrong, so every GoTo is corrected by this. It
# holds until the handset is switched off.
CLOCK_FILE = filepaths.HANDSET_CLOCK
MIN_ALTITUDE = 20
# Furthest from the meridian a GoTo may point, in hours. Beyond 6 h the
# counterweight is above the tube, which is normal for this kind of mount;
# what matters is where the tube, the camera and its lead meet a tripod leg.
# It was 5.75 h from 3 October 2026, the first night, after a collision whose
# cause was the handset clipped to the wrong leg, and was never measured. On
# 2 November 2026 the clearance test (point --clearance-test), the person
# beside the mount, went to 6.0, 6.5, 7.0 and 7.5 h each side at Dec +40°
# (32° down to 21° up): the camera, its lead and the counterweights stayed
# clear of the legs at every step, the counterweights 22 cm away at the
# closest. With the 20° floor, nothing further round is any lower. It stays
# here in the code as the most any mount is given (AGENTS.md). It was
# measured on one tube, mount and tripod: max_hour_angle() is what holds here.
# Not the only place the tube can meet a leg: on 12 November 2026 the back
# of the tube (183M, wheel) caught the north leg at Dec +40°, east of the
# pier, between hour angles -2 and -1 h, the tube half an inch too far back
# in its rings, and the RA clutch slipped about 50° unnoticed
# (docs/nights/2026-11-11/mount-collision.md).
MAX_HOUR_ANGLE = 7.5
UNMEASURED_HOUR_ANGLE = 6.0     # where nobody has measured it: the counterweight never above the tube


@functools.cache
def max_hour_angle():
    """This mount's limit: what its owner measured ([mount] hour_angle_measured), never past MAX_HOUR_ANGLE."""
    if config.DEMO:
        return MAX_HOUR_ANGLE       # the pretend mount is the one it was measured on
    said = (config.hardware().get("mount") or {}).get("hour_angle_measured")
    good = isinstance(said, (int, float)) and not isinstance(said, bool) and said > 0
    return min(MAX_HOUR_ANGLE, float(said)) if good else UNMEASURED_HOUR_ANGLE


SUN_DISTANCE = 40        # degrees, while the Sun is up
SUN_PATH = 20            # degrees a slew keeps from it on its way
COUNTS_RIGHT = 2.0       # degrees between the stars and the counts within which nothing has slipped (as JUMP)
# The clearance test may go this far, and no further, to find where it is.
# 9 h from 3 December 2026 (the owner watching): a light 18.6 m away low in
# the north-east, 8.4 h out, for measuring the Dec slack under cloud. That
# night the owner looked at it out there (east side, 6.9 to 8.4 h, Dec +24°
# to +37°, bearings 42° to 64° and 6° to 15° up): no trouble with the tube,
# the mount or the counterweights. Not yet a reason to move MAX_HOUR_ANGLE.
CLEARANCE_TEST_HOURS = 9.0
# While this file exists, nothing that moves the mount will run. Its contents
# say why. Delete it only once the cause has been dealt with.
LOCK_FILE = ROOT / "MOTION_LOCKED"


def motion_locked():
    """Why nothing may move, or None: the MOTION_LOCKED file's words, or a
    ROOT that is not the checkout (config.ROOT_PROBLEM: its lock cannot be
    checked). Every route to motion asks this, the guider's pulses and
    EQMod's start included; stopping never does."""
    if config.ROOT_PROBLEM:
        return config.ROOT_PROBLEM
    try:
        return LOCK_FILE.read_text(encoding="utf-8").strip() or "MOTION_LOCKED is there"
    except FileNotFoundError:
        return None
    except OSError as problem:
        return f"MOTION_LOCKED could not be read ({problem})"
# Pointing error found by plate solving, carried into later GoTos.
POINTING_FILE = filepaths.POINTING
# Which process is commanding the mount: one at a time. The first to move it
# holds it until that process ends, and its children (a patrol's GoTos and
# imaging runs, a run's guiding) hold it through TY_MOUNT_OWNER, which it
# passes down. Anyone else's move is refused with MOUNT_IN_USE; stopping
# never asks. A process that has ended holds nothing, so a crash never
# leaves the mount held.
OWNER_FILE = config.DATA / "cache" / "mount-owner.json"
OWNER_ENV = "TY_MOUNT_OWNER"


def _command_of(pid):
    """A process's command words where they can be read (Linux), else None."""
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            return [w.decode(errors="replace") for w in f.read().split(b"\0") if w]
    except OSError:
        return None


def owner():
    """The record of the process holding the mount, or None when none does."""
    try:
        held = records.read(OWNER_FILE)
    except ValueError:
        return None
    if not held or not host.alive(held.get("pid")) or host.given_again(held["pid"], OWNER_FILE):
        return None
    words = _command_of(held["pid"])
    if words is not None and held.get("argv") and words != held["argv"]:
        return None      # that process number has been given to another since
    return held


LINKS = ("handset", "wifi", "eqdir", "alpaca", "indi", "nina")


def link(to=None):
    """Say, or change, how the mount is reached ([mount] link in config.toml),
    through config.save (comments kept, a backup, read back). A change is
    refused while another command holds the mount: it keeps the link it
    opened, and two links at once is what the hold is there to stop. The
    next command opens the new link; the lead is swapped by hand first."""
    now = config.load()["mount"].get("link", "handset")
    if to is None:
        print(f"mount link: {now}")
        return 0
    if to not in LINKS:
        print(f"mount link: {to!r} is not one of {', '.join(LINKS)}", file=sys.stderr)
        return 2
    held = owner()
    if held and held.get("pid") != os.getpid():
        print(f"MOUNT_IN_USE: {held.get('what', 'another command')} holds the mount; "
              "stop it first (./ty mount stop always works)", file=sys.stderr)
        return 1
    if to != now:
        config.save({("mount", "link"): to})
        (config.DATA / "cache" / "eqmod-set-up.json").unlink(missing_ok=True)      # another way in may set the board up anew
    print(f"mount link: {now} -> {to}; the next command opens it. Then ./ty mount status")
    return 0


class Held(Refusal):
    """MOUNT_IN_USE from claim(): another command is moving the mount and this
    one never did, so its own clean-up has nothing to stop (Mount.stop)."""


def claim(what=None):
    """Hold the mount for this process and its children, or refuse with
    MOUNT_IN_USE when another process holds it."""
    mine = os.environ.get(OWNER_ENV)
    with records.locked(OWNER_FILE):
        held = owner()
        if held and (held["pid"] == os.getpid() or str(held["pid"]) == mine):
            return
        if held:
            since = time.strftime("%H:%M", time.localtime(held.get("since", 0)))
            raise Held("MOUNT_IN_USE", f"The mount is being commanded by {held.get('what', 'another command')} "
                       f"(process {held['pid']}, since {since}): let it finish or stop it first. "
                       "./ty mount stop always works.")
        what = what or " ".join([Path(sys.argv[0]).name, *sys.argv[1:]])
        records.write(OWNER_FILE, {"pid": os.getpid(), "argv": _command_of(os.getpid()),
                                   "what": what, "since": time.time()}, indent=None)
    os.environ[OWNER_ENV] = str(os.getpid())
    atexit.register(_release, os.getpid())


def release():
    """Let go of the mount now, for a long-lived process that moves it only
    now and then and gives way to others between (the live view's Moon)."""
    if os.environ.get(OWNER_ENV) == str(os.getpid()):
        del os.environ[OWNER_ENV]
    _release(os.getpid())


def _release(pid):
    """Let go of the mount on the way out, if this process still holds it."""
    try:
        with records.locked(OWNER_FILE):
            held = records.read(OWNER_FILE)
            if held and held.get("pid") == pid:
                OWNER_FILE.unlink()
    except (OSError, ValueError):
        pass


CENTRED = 2 / 60  # degrees; close enough to stop correcting
FRAME_TRIES = 3   # pictures tried for one plate solve before the camera counts as gone
# What has been learned about the drift, and the Dec creep now running.
DRIFT_FILE = filepaths.DRIFT_MODEL
# What `pointing` found, for looking at afterwards.
SURVEY_FILE = config.DATA / "cache" / "pointing_survey.json"
HOME_FILE = config.DATA / "cache" / "home_fit.json"      # what `findhome` found, for `truehome`
HOME_FRESH = 2 * 3600     # seconds a home measurement may be acted on
# Each findhome keeps its frames, messages and fit here, one folder a run,
# accepted or not, so a bad measurement can be looked at afterwards.
HOME_RUNS = config.DATA / "cache" / "findhome"
# The places a findhome has solved so far, kept as each is solved, so that a
# run cut short by cloud is finished by visiting only the places it lacks
# (as polar alignment keeps its looks; the owner, 21 December 2026). Used
# again only while home, the declination and the deployment are unchanged.
HOME_PARTIAL = HOME_RUNS / "partial.json"
# From the last accepted findhome, the parts a new home leaves alone (the
# tube's squareness, the polar axis), for `findhome --check`. Set aside by a
# polar alignment run, which may follow a turn of the bolts.
GEOMETRY_FILE = config.DATA / "cache" / "home_geometry.json"
GEOMETRY_FRESH = 6 * 3600   # seconds: a night's session, the tripod untouched
# Hours from the meridian for `findhome --check`: two each side are enough
# for two unknowns with figures to spare (8 for 2).
CHECK_HOURS = (-3.0, -1.0, 1.0, 3.0)
# Degrees: home this close counts as right (the second findhome of 17
# October 2026 found 0.19° and 0.05°; the aim is a tenth).
HOME_RIGHT = 0.1
# How uncertain the home found would be with a random error of 1° in each
# plate solve, from the places' geometry alone (home_leverage: a figure
# for conditioning, not a bound): 0.9 with the eight places at Dec +40°,
# 1.5 with six, 2.7 with two a side, 6 with four inside an hour of the
# meridian. Past this the places cannot tell the home errors from the rest
# of the model, however well they fit it (six places at two hour angles
# fit a wrong home exactly).
HOME_LEVERAGE = 3.0
# Degrees: truehome counts as there when both axes read this close to the
# measured home. Under twice the seek's last stop (0.03°); the motor
# board's own moves land within a few counts.
ARRIVED = 0.05
# Degrees: within one side the aim's error changes smoothly from place to
# place (tan(dec) times the polar error per radian of hour angle: 0.4° an
# hour at Dec +40° with the axis 2° out). A bigger jump is a clutch
# slipping or the tube held, not geometry (12 November 2026: a 15° move
# showed 3.4°).
JUMP = 2.0
# Degrees: the model fits when the places sit this close to it. A first
# figure, from made-up solves; to be set from the first real run's residuals.
HOME_FITS = 0.15
# Degrees: leaving any one place out must not move the answer by more than
# this, or it rests on that one place.
HOME_SWAY = 0.1
# Hours from the meridian, for `pointing` and `findhome`: four each side, so
# that one place can be doubted and the answer still checked against the rest.
SURVEY_HOURS = (-4.0, -3.0, -2.0, -1.0, 1.0, 2.0, 3.0, 4.0)
SURVEY_DEC = 40.0
# A first GoTo that misses by less than this still has the target in the
# frame, which is two thirds of a degree tall on the 150P with the 183C.
ENOUGH = 0.25
SETTLE = 10       # seconds to wait after a slew before photographing: the skyline survey of
                  # 17 October 2026 found the tube steady after 2 s half the time, 26 s at worst
# The surveys (findhome, pointing) need a picture that solves, not stars
# landing to the arcsecond, so they wait only this long and then let the
# picture say whether the tube has settled (still_swinging), up to the
# worst seen: a 1 s frame at 0.73"/px trails visibly long before its
# position is wrong by anything the 0.15° fit would notice.
# 0: the 17 October skyline survey's 1,098 looks were steady at the first
# moment it could tell (1.7-2.0 s, two pictures) 97% of the time, and on 19
# November 2 of about 27 survey pictures taken 2 s after a slew were trailed.
# A trailed picture costs about 3 s to take again; the wait cost 2 s a place.
SETTLE_LEAST = 0
# After the tube changes sides RA tracks through its slack before the tube follows: 65, 95 and about 120 s, three of three on 1 January 2027 (the
# last by plate solves, with every lead sound), the guide star running off at the sky's own rate, and PHD2 never settled.
# The correction after it turned RA back into its slack again (03:12), and at 04:19, with no swing at all, one of 15' moved the tube by 1.7'.
# EQMod runs through that slack itself (`takes_up_slack`, [mount] ra_slack), for Ekos's slews as for ours, so it is left to it, and the sky is
# asked whether RA follows, which takes two pictures when it does. On a link with nothing of the kind, or where the stars show the tube standing
# still all the same, RA is backed off and comes at it again from the east (from_behind), as the surveys' places have since 22 November (SLACK_LEAD).
SIDE_SETTLE = 240       # the longest looked for, seconds: RA tracks a degree in it, more than any slack, so a tube still standing is not turning
DRIVER_SETTLE = 60      # the same where the driver has taken the slack up: nothing is left to wait for
RA_SLACK = 0.5          # degrees of RA that may be lost in the gears after a reversal: 0.3 to 0.4 measured (11 December 2026)
SETTLE_MOST = 26
# Degrees short of a side's first survey place to go first, so that every
# place is reached moving west, as tracking turns the RA gears. 22 November
# 2026: the same places read 0.3° apart in hour angle by the way they were
# reached, and the first after a reversal up to 0.7° out, with round stars.
SLACK_LEAD = 1.5
# Degrees nearer the pole to go first, so that every place is reached with the
# Dec gears turning the same way. 29 December 2026: the aim was put right by a
# few hundredths of a degree between places, inside the gears' slack (240 to
# 327", 13 December), and the tube did not follow: RA home read 0.07° from
# all the places and 0.12° without the first of each side.
DEC_LEAD = 0.5
# Median roundness of the stars below which a picture counts as trailed: a
# first figure. The 183M's settled 2 s frames of 18 November 2026 read 0.81
# to 0.94 in the middle of the frame, and one 4 s frame 0.56. A trail as
# long as a star is wide reads about 0.83, twice as long 0.59, and this is
# about 2.6 star widths (some 8" on the 183M in a 1 s frame): the tube
# still swinging, not seeing. Fewer stars than this and it is not judged.
SETTLED_ROUND = 0.5
LONGER_SOLVE = 4.0   # seconds: a survey place that does not solve at 1 s is tried once at this
SETTLE_STARS = 5
if config.DEMO:
    import os
    SETTLE = 0 if os.environ.get("TY_DEMO_FAST") == "1" else 2
    SETTLE_LEAST = min(SETTLE_LEAST, SETTLE)

# Raw axis angles, in degrees, as the handset's "z" query reports them.
HOME_RA_AXIS = 0.0
HOME_DEC_AXIS = 90.0
JOG_MAX = 10.0    # degrees: the most `jog` moves one axis
NUDGE = 5.0       # degrees the tube is tipped by `nudge`
# RA axis angle at which the tube is on the meridian.
MERIDIAN_RA_AXIS = 90.0

RA, DEC = 16, 17            # axis ids for fixed-rate slews
POSITIVE, NEGATIVE = 36, 37
# SynScan firmware from which "z" reportedly answers the precise Az/Alt, as the
# Celestron protocol and Sky-Watcher's protocol v3.3 define it, and no longer
# the raw axis angles this file reads it as (a 4.39.21 release note, seen only
# quoted: docs/research/mount-protocols-2026-10-20.md). The author's handset
# is 3.35. A newer one is refused until it has been checked.
Z_CHANGED = (4, 39, 21)
PULSE_RATE = 30.0           # arcsec/s: the fastest move of the photometric hold (twice sidereal)
SLACK_TEST_RATES = (7.5, 30.0, 60.0, 120.0, 300.0, 600.0)   # "/s dectest --rate may use: 30 was used on the fixed light on 4 December
                                              # 2026; faster ones are being tried, in turn, on the sky (6 December)
BACK_TO_BACK_S = 540.0      # seconds between two dectests' ends for the second's first leg to count as a reversal
PREDICT_SHARE = 0.75        # of the smallest measured reversal sent blind before looking: never past engagement
SLACK_TEST_STEP = 30.0      # arcsec a dectest pulse moves at speed, so the slack is measured to about that
PULSE_LONGEST = 10.0        # seconds: its longest; a bigger miss is re-centred by GoTo instead
# Fixed-rate stages for closing in on an axis angle: (rate 1-9, stop within °).
STAGES = ((8, 2.0), (6, 0.25), (4, 0.03))
SLEW_TIMEOUT = 150
ARRIVAL_TOLERANCE = 1.0  # degrees: a GoTo whose read-back position stops further off has not arrived (it allows a survey's uncaught-up slew)
# Commands that send the tube away from whatever it was aimed at (not to a
# named object): the stream stops naming a target (director.py).
TEST_MOVES = ("nudge", "jog", "directions", "dectest")   # tests of the drive: test mode while they run
AWAY = ("zenith", "home", "point", "pointing", "findhome", "truehome", "directions")


def handset_firmware(raw):
    """(major, minor, patch) from a handset's answer to "V" when it is the
    newer six hexadecimal digits ("042507#" for 4.37.07); None for the older
    two-byte answer (below version 4) or anything else."""
    body = raw[:-1] if raw.endswith(b"#") else raw
    if len(body) == 6:
        try:
            return tuple(int(body[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return None
    return None


def _interrupted(number, frame):
    raise KeyboardInterrupt


def stop_on_termination():
    """From here on SIGTERM and SIGHUP stop this process as Ctrl+C does.
    A slew is a motor left turning until the process says stop; killed by
    a signal Python does not handle (Claude Code's interrupt, a closed
    terminal), it never would. As KeyboardInterrupt, every script's own
    `except BaseException: scope.stop()` runs on the way out, and nothing
    takes it for an ordinary refusal (shoot.py carries on past SystemExit).
    A handler a script set itself (guider.py, focus.py) or an ignored
    signal (nohup) is left as it is. Windows ends a process without a
    signal it can catch: there, Ctrl+C, and the console's own stop."""
    if threading.current_thread() is not threading.main_thread():
        return
    for name in ("SIGTERM", "SIGHUP"):
        number = getattr(signal, name, None)
        if number is not None and signal.getsignal(number) == signal.SIG_DFL:
            signal.signal(number, _interrupted)


def _axes_or_none(mount):
    """The axis angles for a recording's notes, or None: a failed read never
    spoils a move or its stop."""
    try:
        return [round(x, 2) for x in mount.axes()]
    except Exception:       # noqa: BLE001
        return None


def top_speeds(settings):
    """[mount] max_slew (both axes) and max_slew_dec (Dec alone), in degrees
    a second, as direct.Board takes them; none set, the board's own speeds."""
    import direct
    both = settings.get("max_slew")
    return {direct.RA: both, direct.DEC: settings.get("max_slew_dec", both)}


HANDSET_WAIT_S = 10     # how long a command waits for another to finish with the handset's lead: longer than one question of its state


class HandsetLead:
    """The handset's lead, one command's at a time, as an EQDIR lead is (direct.Serial): two would read each other's answers. One that has it
    for hours lets go between its moves, and has it again as it next asks. A stop does not wait for its turn."""

    def __init__(self, port, stopping=False):
        self.port, self.alone = port, not stopping and not host.WINDOWS
        self.link = None
        self._open()

    def _open(self):
        import serial
        until = time.monotonic() + HANDSET_WAIT_S
        while True:
            try:
                self.link = serial.Serial(self.port, 9600, timeout=2, **({"exclusive": True} if self.alone else {}))
                return
            except serial.SerialException as problem:
                if "exclusively lock" not in str(problem):
                    raise
                if time.monotonic() >= until:
                    raise Refusal("MOUNT_IN_USE", f"The handset's lead ({self.port}) is open in another command: {problem}") from problem
                time.sleep(0.1)

    def let_go(self):
        if self.link:
            self.link.close()
            self.link = None

    close = let_go

    def __getattr__(self, name):            # what is asked of the port itself: opened again if it was let go
        if name.startswith("_") or name == "link":
            raise AttributeError(name)
        if self.link is None:
            self._open()
        return getattr(self.link, name)


class Mount:
    @property
    def slew_timeout(self):
        """How long a GoTo may take: with a top speed on an axis (direct.py),
        half a turn at it and a minute over."""
        top = getattr(getattr(self.s, "board", None), "top", None)
        return max(SLEW_TIMEOUT, 180 / min(top.values()) + 60) if top else SLEW_TIMEOUT

    def __init__(self, port=None, watch=True, demo=False, handset=None, stopping=False):
        """`demo` drives a simulated handset; `handset` supplies one directly
        (anything with the serial port's write/read_until interface).
        `stopping`: opened only to send a stop, so the checks of whether the
        handset is set up and supported, which are for moving, never refuse it."""
        stop_on_termination()
        self.demo = demo or handset is not None or config.DEMO
        # Read now, refused at the first move (self.may_move): stop and
        # status need no site, so a missing or example one never stops them.
        self.site_set = self.demo or own_site_set()
        self.recording = None   # folder to keep each solve frame and message in
        # A simulated mount has no camera behind it, except in the full demo,
        # which has a pretend camera and sky to solve.
        self.can_solve = not self.demo or (config.DEMO and handset is None)
        # The webcam photographs the scope during real moves only when the
        # settings turn it on ([webcam] enabled and watch_moves, both off
        # unless set: 19 October 2026). Its light comes on for each picture,
        # which is no help beside a telescope in the dark, so TY_NO_WATCH=1
        # also stops it for any script.
        watch = watch and host.webcam_on("watch_moves") and not os.environ.get("TY_NO_WATCH")
        self.watching = Watching if watch and not self.demo else contextlib.nullcontext
        if self.demo:
            import simulator
            quick = os.environ.get("TY_DEMO_FAST") == "1"
            board_at = os.environ.get("TY_DEMO_BOARD")
            if handset is None and board_at:
                # direct.py on a pretend motor board, starting at these axis
                # angles ("RA,Dec" in degrees): to try a change to the Wi-Fi
                # adapter's code before it goes near the mount.
                self.s = simulator.direct_demo(board_at, slew_seconds=0.0 if quick else 2.0,
                                               top=top_speeds(mount_settings()))
                # The clock the real link is given, so the pretend board picks
                # the side of the meridian as the real one does (it had a
                # sidereal time of 0, and put a -1 h place on the west side).
                demo_site = config.example()["site"]
                self.s.sidereal = lambda: true_sidereal(demo_site)
            else:
                self.s = handset or simulator.SimulatedHandset(slew_seconds=0.0 if quick else 2.0,
                                                               state=simulator.handset_state())
            if handset is None:
                simulator.DEMO_SCOPE = self
        elif mount_settings().get("link") == "alpaca":
            # Through ASCOM Alpaca: the mount's own driver, on this computer
            # or another, knows the sky as the handset does; alpaca.py
            # answers the handset's commands from it (docs/mounts.md).
            import alpaca
            site = (config.load() if self.site_set else config.example())["site"]
            self.s = alpaca.AlpacaHandset(alpaca.client_from(mount_settings()), lambda: true_sidereal(site),
                                          int(mount_settings().get("alpaca_dec_sign", -1)),
                                          (site["latitude"], site["longitude"]),
                                          bool(mount_settings().get("alpaca_trust_site", False)))
        elif mount_settings().get("link") == "nina":
            # Through N.I.N.A., which has the mount and the camera both (docs/development/nina.md): a centring is its own to do.
            import alpaca
            import ninanight
            site = (config.load() if self.site_set else config.example())["site"]
            self.can_solve = False
            driver = ninanight.Driver()
            self.s = alpaca.AlpacaHandset(driver, lambda: true_sidereal(site), site=(site["latitude"], site["longitude"]),
                                          trust_site=bool(mount_settings().get("alpaca_trust_site", False)))
            self.s.centre, self.s.moving = ninanight.centre, driver.moving
        elif mount_settings().get("link") == "indi":
            # Through INDI's EQMod driver, which owns the port so PHD2 can
            # guide through it too; indimount.py answers the handset's
            # commands (docs/development/phd2-plan.md, section 2).
            import indi
            import indimount
            site = (config.load() if self.site_set else config.example())["site"]
            host_name, _, port_text = str(mount_settings().get("indi_address", "127.0.0.1:7624")).rpartition(":")
            try:
                server = indi.Indi(host_name or "127.0.0.1", int(port_text))
            except OSError as e:
                raise Refusal("MOUNT_NOT_CONNECTED",
                                        f"No INDI server at {host_name or '127.0.0.1'}:{port_text} ({e.strerror or e}): "
                                        "[mount] link is \"indi\", so EQMod must be running: ./ty indimount serve") from None
            self.s = indimount.IndiHandset(server,
                                           lambda: true_sidereal(site),
                                           mount_settings().get("indi_device", indimount.DEVICE),
                                           (site["latitude"], site["longitude"]),
                                           int(mount_settings().get("indi_dec_sign", 1)))
        elif mount_settings().get("link", "handset") != "handset":
            # No handset: the Wi-Fi adapter or an EQDIR lead reaches the motor
            # board, and direct.py does the handset's part.
            import direct
            settings = mount_settings()
            # The example's site only when there is none of its own, and then
            # may_move refuses everything but stop: the clock is never used.
            site = (config.load() if self.site_set else config.example())["site"]
            self.s = direct.DirectHandset(direct.Board(direct.open_link(settings, port), top_speeds(settings)),
                                          lambda: true_sidereal(site))
        else:
            # The handset's lead is recognised by its USB adapter's name.
            match = mount_settings()["serial_match"]
            asked = port
            # One lead of the handset's kind, or a refusal naming them: never
            # the first of two (two telescopes on one computer).
            port = port or host.one_serial_port(match, "handset") or host.serial_fallback()
            if not host.WINDOWS and (port is None or not Path(port).exists()):
                # Dropped off USB (15 November 2026: the hub it hangs from went
                # at 20:00): the hub port tried again from here, not by a hand.
                import usbguard
                usbguard.recover("handset", say=lambda *a, **k: print(*a, file=sys.stderr, **k))
                port = asked or host.one_serial_port(match, "handset") or host.serial_fallback()
            if port is None:
                seen = ", ".join(f"{device} ({name})" for device, name in host.serial_ports())
                raise Refusal("HANDSET_NOT_ANSWERING",
                              f"No serial port matches \"{match}\" (serial_match under "
                              f"[mount] in config.toml). Ports seen: {seen or 'none'}. "
                              "Plug in the handset's lead, or name the port with --port.")
            try:
                self.s = HandsetLead(port, stopping)
            except serial.SerialException:
                raise Refusal("MOUNT_NOT_CONNECTED", f"The handset's lead is not there ({port} cannot be "
                              "opened). Plug it in at both ends.")
        if self.ask(b"Kx") != b"x#":
            if stopping:
                try:
                    self.stop()         # sent all the same: silence is not proof that it does not hear
                except (Exception, SystemExit):     # noqa: BLE001 - the refusal below is the news
                    pass
            raise Refusal("HANDSET_NOT_ANSWERING", "The handset is not answering. Is it on "
                          "and past its start-up screens?")
        if not host.WINDOWS:
            try:
                import usbguard
                usbguard.remember("handset")      # where it is, for recover() if it drops later
            except Exception:      # noqa: BLE001 - keeping its place never stops the mount
                pass
        if stopping:
            return
        # The handset answers even while still on its version screen, where it
        # has not read the mount's gearing and moves by the wrong amounts. Its
        # clock shows the default year 2022 until someone sets it up.
        clock = self.ask(b"h")
        if len(clock) == 9 and clock[5] == 22:
            raise Refusal("HANDSET_NOT_SET_UP",
                          "The handset has not been set up since power-on (its date is "
                          "still the default). Press ENTER through its start-up screens "
                          "to the main menu, entering today's date.")
        firmware = handset_firmware(self.ask(b"V"))
        if firmware is not None and firmware >= Z_CHANGED:
            raise Refusal("HANDSET_NOT_SUPPORTED",
                          f"This handset's firmware is {'.'.join(str(v) for v in firmware)}. From "
                          f"{'.'.join(str(v) for v in Z_CHANGED)} the handset reportedly answers the "
                          "question this program reads the axis angles with (z) with altitude and "
                          "azimuth instead, which would put home and the limits in the wrong place. "
                          "Not supported until checked: see docs/mounts.md, and please report it.")

    def record(self, folder):
        """Keep every plate-solve frame and progress message from now on, for
        replay.py to turn into an animation."""
        self.recording = Path(folder)
        self.recording.mkdir(parents=True, exist_ok=True)
        (self.recording / "steps.json").write_text("[]", encoding="utf-8")

    def say(self, text):
        """Print a progress message, and note it in the recording if any."""
        print(text, flush=True)
        if self.recording:
            steps = json.loads((self.recording / "steps.json").read_text(encoding="utf-8"))
            frames = len(list(self.recording.glob("frame-*.jpg")))
            steps.append({"text": text, "frame": frames, "time": time.time()})
            records.write((self.recording / "steps.json"), steps)

    def ask(self, command):
        try:
            self.s.reset_input_buffer()
            self.s.write(command)
            return self.s.read_until(b"#", 64)
        except (OSError, serial.SerialException):
            # 7 October 2026: a lead knocked out in the middle of a move home.
            # Nothing more can be sent, a stop included.
            raise Refusal("MOUNT_NOT_CONNECTED", "The handset's lead has come out in the middle of a command. "
                          "Nothing can be sent to the mount, not even a stop: if a motor is still turning, "
                          "switch the mount off at the mount. Then plug the lead back in.")

    def _pair(self, command):
        # The handset occasionally drops a reply while it is busy; ask again.
        for _ in range(4):
            reply = self.ask(command)
            if len(reply) == 18:
                return [int(x, 16) / 2**32 * 360 for x in reply[:-1].decode().split(",")]
            time.sleep(0.5)
        raise Refusal("HANDSET_NOT_ANSWERING", "The handset stopped answering position queries.")

    def radec(self):
        """Sky position (RA, Dec) in degrees, as the handset believes it.
        Dec signed: the handset counts every angle 0 to 360, so -20 came out
        as 340, which steering and jog then took for +90 (19 December 2026)."""
        ra, dec = self._pair(b"e")
        return ra, wrap(dec)

    def axes(self):
        """Raw (RA axis, Dec axis) angles in degrees; each read kept with its
        time while a move is recorded (movesound.py: `trace`)."""
        found = self._pair(b"z")
        if getattr(self, "trace", None):
            self.trace(found)
        return found

    def slewing(self):
        """Whether a GoTo is still under way. A reply that is neither yes nor
        no (none in the serial timeout, or garbled) is asked again, never
        taken for "stopped": a move taken as ended while the motors still
        turn has the next command, or the first frame, start mid-slew."""
        for _ in range(4):
            reply = self.ask(b"L")
            if reply[:1] in (b"0", b"1"):
                return reply[:1] == b"1"
            time.sleep(0.25)
        raise Refusal("HANDSET_NOT_ANSWERING", "The handset stopped saying whether the mount is still moving.")

    @contextlib.contextmanager
    def stopped_if_it_fails(self):
        """A move that fails part way (one axis started and the next command
        refused, a reply lost) is stopped on its way out, as far as anything
        still reaches the mount, whoever called it and whatever they catch."""
        try:
            yield
        except BaseException:
            self.move_failed = True
            try:
                self.stop()
            except (Exception, SystemExit):     # a Refusal is a SystemExit; the first error is raised
                pass
            raise

    def state(self):
        """'slewing', 'tracking' or 'stopped', by asking and by watching both
        axes for a moment: tracking turns RA at the sky's rate (Dec may creep
        with it). Any other turning of either axis is "slewing"."""
        if hasattr(self.s, "moving"):
            return self.s.moving()
        if self.slewing():
            return "slewing"
        first = self.axes()
        time.sleep(1.5)
        ra, dec = (wrap(b - a) * 3600 / 1.5 for a, b in zip(first, self.axes()))   # arcseconds per second
        if 8 < ra < 25 and abs(dec) < CREEPING:
            return "tracking"
        return "slewing" if max(abs(ra), abs(dec)) > STILL else "stopped"

    def at_home(self):
        if hasattr(self.s, "at_home"):
            return self.s.at_home()        # an Alpaca driver's own home or park
        ra_axis, dec_axis = self.axes()
        return abs(wrap(HOME_RA_AXIS - ra_axis)) < 0.3 and abs(HOME_DEC_AXIS - dec_axis) < 0.3

    # --- motion -------------------------------------------------------------

    def may_move(self):
        """Every movement goes through here first (rate, tracking, creep,
        pulse, GoTo, the handset's clock and place): whichever command asks,
        none moves the real mount on the example site or none, or past the
        lock file. Stopping (a zero rate, tracking off, stop) never comes here."""
        if config.ROOT_PROBLEM:
            raise Refusal("MOTION_LOCKED", f"Not moving: {config.ROOT_PROBLEM}.")
        if motion_locked():
            raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
        import moved
        doubt = None if self.demo else moved.doubt()     # the real mount's doubt, never the demo's
        if doubt:
            # A person may still move it (to find the stars again); nothing
            # unattended does. Moving does not clear it: only pointing found
            # again does (moved.suspect).
            if os.environ.get("TY_SCHEDULED"):
                raise Refusal("MOUNT_NOT_MOVING", f"Not moved unattended: the mount's counts are in doubt {doubt}. "
                              "A plate solve synced (./ty mount sync) or home recorded (./ty mount sethome) clears it.")
            if not getattr(self, "doubt_said", False):      # once a command, not at every step
                self.say(f"Note: where the tube points is in doubt {doubt}.")
                self.doubt_said = True
        if not self.demo or config.DEMO:
            # A simulated handset inside a real command (a plan's dry run)
            # moves nothing real, so it holds nothing; the full demo does,
            # under demo/, to be tried there.
            claim()
        if not self.site_set:
            raise Refusal("SITE_NOT_SET", "config.toml has no location of its own (missing, unreadable or "
                                          "still the example's): set your own latitude and longitude "
                                          "before the mount is used. Stop still works.")

    def still_allowed(self):
        """Asked again and again while a move runs: the lock made after it
        began ends it too (the caller's stopped_if_it_fails stops the motors).
        Until 19 December 2026 it only kept new moves from starting."""
        if motion_locked():
            raise Refusal("MOTION_LOCKED", "Motion was locked during the move: "
                          f"{motion_locked()}")

    def rate(self, axis, direction, rate):
        if rate:
            self.may_move()
        self.ask(bytes([ord("P"), 2, axis, direction, rate, 0, 0, 0]))

    def stop(self):
        """Every way the mount can be moving, stopped. Each part is tried
        whichever of the others fails, and the first failure is raised after
        all of them, so one refused command never leaves a motor running.

        Called to clean up after this command was itself refused the mount
        (Held), it sends nothing: what is moving is the other command's. 28
        December 2026: a queued `mount home`, refused during the emergency
        park, stopped the park. A stop somebody asks for is never inside
        that refusal, so it always goes out."""
        if isinstance(sys.exc_info()[1], Held):
            return
        # The Dec creep is the handset's other kind of rate (mode 3): whether
        # a fixed rate of 0 also ends it is not known, so it is ended itself,
        # as home() does before a seek. Tracking goes off too, as without a
        # handset it always has: a tube caught on a leg is not driven on at
        # the sidereal rate. The next GoTo turns it on again.
        parts = [lambda: self.ask(b"M")]       # cancel any GoTo
        parts += [lambda axis=axis, way=way: self.rate(axis, way, 0) for axis in (RA, DEC)
                  for way in (POSITIVE, NEGATIVE)]
        parts += [lambda: self.dec_creep(0), lambda: self.tracking(False)]
        first = None
        for part in parts:
            try:
                part()
            except (Exception, SystemExit) as error:    # a Refusal is a SystemExit
                first = first or error
        if first:
            raise first
        # Sent is not stopped: a reply lost in the serial timeout reads as
        # nothing. Stopped is the mount saying no GoTo is under way, within
        # a few seconds of slowing down; anything else is said as unknown.
        until = time.monotonic() + STOP_CONFIRM_S
        while self.slewing():
            if time.monotonic() > until:
                raise Refusal("HANDSET_NOT_ANSWERING", f"Stop was sent, and {STOP_CONFIRM_S:g} s later the mount "
                              "still says it is moving. Switch the mount off at the mount if it is.")
            time.sleep(0.25)

    def tracking(self, on):
        # Mode 2 is equatorial tracking, 0 is off.
        if on:
            self.may_move()
        self.ask(b"T" + bytes([2 if on else 0]))

    def dec_creep(self, rate):
        """Turn the Dec axis steadily at `rate` arcseconds per second
        (positive raises the axis readout); 0 stops it. The handset takes the
        rate in quarter-arcsecond steps, so the rate actually set is returned."""
        steps = min(round(abs(rate) * 4), 0xFFFF)
        if steps:
            self.may_move()
        self.ask(bytes([ord("P"), 3, DEC, 6 if rate >= 0 else 7, steps >> 8, steps & 0xFF, 0, 0]))
        return math.copysign(steps / 4, rate) if steps else 0.0

    def axis_rate(self, axis, rate):
        """Turn one axis steadily at `rate` arcseconds per second (positive
        raises the axis readout); 0 stops it. For steering up, down, left or
        right (steer.py), which turns both axes at once in any proportion,
        as the fixed rates cannot. Quarter-arcsecond steps; the rate set is
        returned."""
        steps = min(round(abs(rate) * 4), 0xFFFF)
        if steps:
            self.may_move()
        self.ask(bytes([ord("P"), 3, axis, 6 if rate >= 0 else 7, steps >> 8, steps & 0xFF, 0, 0]))
        return math.copysign(steps / 4, rate) if steps else 0.0

    def let_go(self):
        """The lead free for another command (guiding and imaging take
        turns on it) until this one next asks the mount something."""
        let_go = getattr(self.s, "let_go", None)
        if let_go:
            let_go()

    def pulse(self, axis, rate, seconds, creep=0.0, most=PULSE_RATE):
        """Turn one axis at `rate` arcseconds per second (sign is direction)
        for `seconds`, then put it back: tracking on again for RA, the Dec
        creep it had for Dec. For the photometric hold's small moves
        (shoot.py --hold): at most PULSE_RATE for PULSE_LONGEST seconds.

        Whether the handset adds a variable RA rate to its tracking or
        replaces tracking with it is not known for this mount, so nothing
        relies on either: the hold measures what a pulse does to the frames
        before it uses one, and tracking is switched on again after each."""
        if motion_locked():
            raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
        self.may_move()
        # `most` above PULSE_RATE only for the Dec slack test at speed
        # (dectest --rate), never above SLACK_TEST_RATES' largest.
        most = min(most, max(SLACK_TEST_RATES))
        rate = max(-most, min(most, rate))
        seconds = max(0.0, min(PULSE_LONGEST, seconds))
        steps = min(round(abs(rate) * 4), 0xFFFF)
        try:
            self.ask(bytes([ord("P"), 3, axis, 6 if rate >= 0 else 7, steps >> 8, steps & 0xFF, 0, 0]))
            time.sleep(seconds)
        finally:
            if axis == RA:
                self.ask(bytes([ord("P"), 3, RA, 6, 0, 0, 0, 0]))
                self.tracking(True)
            else:
                self.dec_creep(creep)
        return rate * seconds

    def west(self):
        """True with the tube swung over the pole, as for targets west of
        the meridian (the Dec axis reads past 90°)."""
        return over_pole(self.axes()[1])

    def aim(self, hour_angle, dec, site, offset, error=None, west=None):
        """Slew to a true hour angle and Dec (degrees), corrected by the
        plate-solved pointing error of the side of the pole the tube really
        comes over. The side is first guessed from the hour angle (or given
        as `west`, with its `error`); the handset picks its own side near the
        meridian, so after the slew the axes are read, and if the tube came
        over the other side it is sent again with that side's correction.
        Returns (west, error, steady): the side it is on, the correction it
        was aimed with, and False if the side changed again on the second
        slew, when the aim cannot be trusted. 3 November 2026: with the two
        sides' corrections +15.6° and -14.3° in Dec (home not set), looks due
        south took the east correction with the tube over the west side, and
        were aimed about 30° low."""
        west = hour_angle > 0 if west is None else west
        error = load_pointing_error(west) if error is None else error
        for attempt in range(2):
            self.goto((true_sidereal(site) + offset - (hour_angle - error[0])) % 360, dec - error[1])
            came = self.west()
            if came == west:
                return west, error, True
            if attempt == 1:
                # On `came`'s side, aimed with the other side's correction:
                # said as it is, never to be added to or kept.
                return came, error, False
            if load_pointing_error(came) == list(error):
                # Both sides' corrections alike (none measured since the
                # handset was set up, both zero): the aim stands as it is.
                return came, error, True
            west, error = came, load_pointing_error(came)
            self.say(f"  the tube came over the {side_name(came)} side: aiming again with that "
                     f"side's correction ({error[1]:+.1f}° in Dec); it may swing over the pole again")

    def drift_model(self, site):
        """What has been learned about the drift since the handset was set up;
        anything older belongs to a different setting-up and is forgotten."""
        model = tracking.Model(DRIFT_FILE, latitude=site["latitude"])
        if model.path.exists() and CLOCK_FILE.exists():
            saved = json.loads(model.path.read_text(encoding="utf-8")).get("saved", 0)
            if saved < json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["saved"]:
                model.forget()
        return model

    def true_hour_angle(self, site):
        """Where the mount is aimed, as an hour angle in degrees, allowing
        for the handset's clock and the pointing error found by plate solving."""
        offset = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        error = load_pointing_error(self.west())
        return wrap(true_sidereal(site) + offset - self.radec()[0]) + error[0]

    def apply_drift_correction(self, site):
        """Start the Dec motor creeping against the drift expected where the
        mount now points, from the drift model. Does nothing if the model
        knows nothing about this part of the sky."""
        if not CLOCK_FILE.exists():
            return None
        if not getattr(self.s, "can_creep", True):
            return None     # a mount whose driver cannot turn Dec that slowly (Alpaca, no MoveAxis): no creep
        model = self.drift_model(site)
        expected = model.predict(self.true_hour_angle(site))
        if expected is None:
            return None
        model.creep = self.dec_creep(tracking.creep_for(expected, self.west()))
        model.save()
        return expected

    def measure_drift(self, site, solves=4, gap=30):
        """Plate-solve several times, `gap` seconds apart, and fit a line
        through them. Returns how fast the aim is sliding across the sky as
        (east-west, Dec, uncertainty in Dec), in arcseconds per second, or
        None if the sky could not be solved. Zero means perfect tracking."""
        error = load_pointing_error(self.west())
        hint_ra = true_sidereal(site) - self.true_hour_angle(site)
        found = self.where_really(hint_ra, wrap(self.radec()[1]) + error[1], radius=20)
        if not found:
            return None
        fixes = [found]
        for _ in range(solves - 1):
            time.sleep(gap)
            found = self.where_really(fixes[-1]["ra"], fixes[-1]["dec"], radius=5)
            if found:   # a passing cloud costs one point, not the measurement
                fixes.append(found)
        if len(fixes) < 2:
            return None
        # A perfectly tracked aim keeps the same sky coordinates.
        seconds = [(f["when"] - fixes[0]["when"]).sec for f in fixes]
        shrink = math.cos(math.radians(fixes[0]["dec"]))
        east_west, _ = tracking.line_fit(
            seconds, [wrap(f["ra"] - fixes[0]["ra"]) * shrink * 3600 for f in fixes])
        dec, sigma = tracking.line_fit(seconds, [f["dec"] * 3600 for f in fixes])
        return east_west, dec, sigma

    def cancel_drift(self, site, rounds=3):
        """Measure the Dec drift and set the Dec motor creeping against it,
        then measure again and refine. Each measurement of the natural drift
        is added to the drift model. Returns the last (residual, uncertainty)."""
        west = self.west()
        model = self.drift_model(site)
        creep = self.dec_creep(model.creep if model.creep is not None else 0.0)
        residual = sigma = None
        for attempt in range(rounds):
            drift = self.measure_drift(site)
            if drift is None:
                raise Refusal("PLATE_SOLVE_FAILED", "Could not plate-solve; drift not measured.")
            east_west, residual, sigma = drift
            sure = "" if sigma is None else f" ±{sigma:.2f}"
            natural = residual - tracking.creep_effect(creep, west)
            model.observe(self.true_hour_angle(site), wrap(self.radec()[1]), natural, sigma)
            wanted, decided = tracking.next_creep(creep, residual, sigma, west)
            creep = self.dec_creep(wanted)
            self.say(f"Dec drift {residual:+.2f}{sure} arcsec/s (east-west {east_west:+.2f}); "
                     f"creep {creep:+.2f}: {decided}")
            model.creep = creep
            model.save()
            if "left alone" in decided:
                break
            if attempt < rounds - 1:
                # The Dec gears have slack, so a new rate takes a while to bite.
                time.sleep(60)
        return residual, sigma

    def pointing_survey(self, site, hours=SURVEY_HOURS, dec=SURVEY_DEC, skyline=None, keep=True, for_home=False,
                        check=False, kept=None, on_row=None):
        """Go to each hour angle at one declination, as the handset believes
        them (no correction applied), plate-solve, and record how far out
        the aim really is. Returns pointing_summary()'s account, and keeps
        each side's average as that side's pointing error if `keep`
        (findhome keeps them only once its fit is accepted). Each place
        keeps how long its slew and its plate solve took."""
        spots, _ = plan_survey(site, hours, dec, skyline, for_home, check)     # refuses here, before anything moves
        if not CLOCK_FILE.exists():
            self.save_clock(site)
        offset = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        rows, last = list(kept or []), None
        done = {r["hour_angle_h"] for r in rows}
        if done:
            self.say("Kept from the last run: hour angles "
                     + ", ".join(f"{h:+g} h" for h in sorted(done)) + "; only the others are visited.")
        # East to west whichever side the tube starts on: an extra swing over
        # the pole (25-30 s) buys every place reached the same way round.
        for hours_out in spots:
            if hours_out in done:
                continue
            # Aimed so that the tube really lands on the place planned, which
            # the limits and the skyline were checked for: once a place has
            # solved, its error is taken off the GoTo (the other side's with
            # Dec reversed, as a GoTo borrows it). 19 November 2026: home
            # 14° out put every west place into the next-door house. The
            # errors measured are still the mount's own (actual less what
            # it believed), so the fit is unchanged. Not across the meridian:
            # the side is chosen by what the mount believes.
            ha_aim, dec_aim = hours_out * 15, dec
            side = "west" if hours_out > 0 else "east"
            seen = [r for r in rows if r["side"] == side]
            if rows:
                borrowed = seen or [dict(r, dec_error_deg=-r["dec_error_deg"]) for r in rows]
                ha_miss = sum(r["ha_error_deg"] for r in borrowed) / len(borrowed)
                dec_miss = sum(r["dec_error_deg"] for r in borrowed) / len(borrowed)
                if (ha_aim - ha_miss) * ha_aim > 0 and abs(ha_aim - ha_miss) > NEAR_MERIDIAN * 15:
                    ha_aim -= ha_miss
                dec_aim -= dec_miss
            began = time.monotonic()
            # Every place, not only a side's first: the Dec aim changes a
            # little from place to place, and either way.
            import polaralign
            short, above = ha_aim - SLACK_LEAD, dec_aim + DEC_LEAD
            height, _ = polaralign.to_altaz(polaralign.vector(short, above), site["latitude"])
            if not (short * ha_aim > 0 and abs(short) > NEAR_MERIDIAN * 15 and height >= MIN_ALTITUDE):
                short = ha_aim
            self.goto((true_sidereal(site) + offset - short) % 360, above, catch_up=False)
            self.goto((true_sidereal(site) + offset - ha_aim) % 360, dec_aim, catch_up=False)
            slewed = time.monotonic() - began
            self.tracking(True)
            time.sleep(SETTLE_LEAST)
            began = time.monotonic()
            west = over_pole(self.axes()[1])
            guess = load_pointing_error(west)
            sidereal = true_sidereal(site)
            ra_handset, dec_handset = self.radec()
            believed = wrap(sidereal + offset - ra_handset)
            hint = (sidereal - (believed + guess[0]), wrap(dec_handset) + guess[1])
            found = self.where_really(*hint, radius=40, wider=90,
                                      settle_until=began + SETTLE_MOST - SETTLE_LEAST)
            if not found:
                # Too few stars in 1 s through haze or in a sparse field
                # (19 November 2026: five to ten where solved frames had 20 or
                # more): one longer picture before the place is given up.
                self.say(f"hour angle {hours_out:+g} h: no plate solve at 1 s; trying {LONGER_SOLVE:g} s")
                found = self.where_really(*hint, radius=40, wider=90, exposure=LONGER_SOLVE)
            if not found:
                self.say(f"hour angle {hours_out:+g} h: no plate solve; left out")
                continue
            actual = where(found, site, found["when"])
            import moved
            if last and moved.solved(abs(hours_out * 15 - last[0]), abs(wrap(actual[0] - last[1])),
                                     f"pointing survey, hour angle {hours_out:+g} h"):
                self.stop()
                raise moved.refusal(turned=abs(hours_out * 15 - last[0]), what=f"After a move of {abs(hours_out * 15 - last[0]):.0f}° the sky is "
                                    "where it was.")
            last = (hours_out * 15, actual[0])
            row = {"hour_angle_h": hours_out, "side": side_name(west),
                   "measured_ha_h": round(actual[0] / 15, 4), "measured_dec_deg": round(actual[1], 3),
                   "ha_error_deg": round(wrap(actual[0] - believed), 3),
                   "dec_error_deg": round(actual[1] - wrap(dec_handset), 3),
                   "slew_s": round(slewed, 1), "settle_s": SETTLE_LEAST, "trailed_frames": found["trailed"],
                   "solve_s": round(time.monotonic() - began, 1)}
            before = next((r for r in reversed(rows) if r["side"] == row["side"]), None)
            if before:
                jump = math.hypot((row["ha_error_deg"] - before["ha_error_deg"]) * math.cos(math.radians(dec)),
                                  row["dec_error_deg"] - before["dec_error_deg"])
                if jump > JUMP:
                    # The move showed, but not as far as it was made: a clutch
                    # slipping, or the tube held. The axis readings no longer
                    # say where the tube is, so nothing more is measured.
                    self.stop()
                    raise moved.refusal(f"Between hour angles {before['hour_angle_h']:+g} h and {hours_out:+g} h "
                                        f"the aim's error jumped by {jump:.1f}°, where the geometry allows a few "
                                        "tenths: a clutch may have slipped, or something held the tube.")
            rows.append(row)
            if on_row:
                on_row(rows)
            self.say(f"hour angle {hours_out:+g} h ({rows[-1]['side']}): out by "
                     f"{rows[-1]['ha_error_deg']:+.2f}° in hour angle, {rows[-1]['dec_error_deg']:+.2f}° in Dec")
        if rows:
            # Where the time went, so that a faster survey starts from the real cost.
            self.say(f"Time over {len(rows)} places: slewing {sum(r['slew_s'] for r in rows):.0f} s, settling "
                     f"{sum(r['settle_s'] for r in rows):.0f} s, pictures and plate solves "
                     f"{sum(r['solve_s'] for r in rows):.0f} s ({sum(r['trailed_frames'] for r in rows)} pictures "
                     "taken again because the tube was still settling).")
        found = pointing_summary(rows)
        if keep:
            keep_pointing(found)
        found.update(rows=rows, dec_deg=dec, saved=time.time())
        SURVEY_FILE.parent.mkdir(parents=True, exist_ok=True)
        records.write(SURVEY_FILE, found)
        if keep:
            self.say(found["verdict"])
        return found

    def find_home(self, site, hours=SURVEY_HOURS, dec=SURVEY_DEC, skyline=None, check=False):
        """Measure where the home position really is. One uninterrupted run
        of plate solves either side of the meridian (pointing_survey), and a
        fit of home_fit()'s model to them. Nothing remembered from earlier is
        used. Returns the fit; only one that is accepted is kept for
        true_home(), and its places as the pointing errors. `check` is
        check_home() instead."""
        if check:
            return self.check_home(site, hours, dec, skyline)
        # Whatever was measured before is not to be acted on once a new
        # measurement has begun, whether or not this one finishes.
        if HOME_FILE.exists():
            HOME_FILE.replace(HOME_FILE.with_name("home_fit.previous.json"))
        run = HOME_RUNS / time.strftime("%Y%m%d-%H%M%S")
        if not self.recording:
            self.record(run)
        reference = list(home_reference())
        kept = kept_home_rows(reference, dec)

        def keep_partial(rows):
            records.write(HOME_PARTIAL, {"reference": reference, "dec_deg": dec, "saved": time.time(), "rows": rows})

        survey = self.pointing_survey(site, hours, dec, skyline, keep=False, for_home=True,
                                      kept=kept, on_row=keep_partial)
        found = home_fit(survey["rows"], dec)
        link, counts = home_reference()
        found.update(saved=time.time(), dec_deg=dec, rows=survey["rows"], goes_to=home_target(found),
                     link=link, home_counts=counts)
        records.write(run / "fit.json", found)
        if found["fits"] or len(survey["rows"]) >= len(hours or SURVEY_HOURS):
            # Only a run cut short is taken up again: the same places rejected once would be rejected for ever.
            HOME_PARTIAL.unlink(missing_ok=True)
        if found["fits"]:
            keep_pointing(survey)
            records.write(HOME_FILE, found)
            # The parts of the account that a new home leaves as they were,
            # for check_home() after truehome and the restart.
            records.write(GEOMETRY_FILE, {k: found[k] for k in (
                "tube_not_square_deg", "polar_p_deg", "polar_q_deg", "dec_deg", "saved", "link")})
        self.say(f"Home is out by {found['ra_home_error_deg']:+.2f}° on the RA axis and "
                 f"{found['dec_home_error_deg']:+.2f}° on the Dec axis"
                 + ("" if found["ra_home_sigma_deg"] is None else
                    f" (±{found['ra_home_sigma_deg']:.2f}° and ±{found['dec_home_sigma_deg']:.2f}°)")
                 + f". The {found['places']} places sit "
                 f"{found['rms_deg']:.2f}° from that account of them"
                 + ("" if found["sway_deg"] is None else
                    f", and leaving any one out moves home by at most {found['sway_deg']:.2f}°")
                 + (", which fits." if found["fits"] else
                    f". It is not acted on: {found['why_not']}. The mount will not be driven to a home "
                    "worked out from this."))
        for place in found["residuals"]:
            self.say(f"  hour angle {place['hour_angle_h']:+g} h ({place['side']}): {place['miss_deg']:.2f}° from it "
                     f"({place['ha_deg']:+.2f}° in hour angle, {place['dec_deg']:+.2f}° in Dec)")
        if found["left_out"]:
            gone = found["left_out"]
            self.say(f"  hour angle {gone['hour_angle_h']:+g} h was left out: it sits {gone['miss_deg']:.2f}° from "
                     "what the other places agree on. Look at that frame before trusting the rest.")
        if found["fits"]:
            size = math.hypot(found["ra_home_error_deg"], found["dec_home_error_deg"])
            self.say("That is close enough to mark as it stands." if size < 0.1 else
                     "Next: ./ty mount truehome --dry-run, then ./ty mount truehome, and mark both joints there.")
        return found

    def check_home(self, site, hours=None, dec=SURVEY_DEC, skyline=None):
        """After truehome (and the restart on the marks, with a handset):
        whether home is now right, from four places instead of eight. The
        tube's squareness and the polar axis are taken from the last
        accepted findhome, which a new home does not change; only the two
        home errors are found. A check, not a measurement: nothing is kept
        for truehome, and if the places do not agree with that account (the
        polar axis turned since, a bad solve) it says to run findhome."""
        geometry = load_geometry(dec)        # refuses here, before anything moves
        hours = CHECK_HOURS if hours is None or tuple(hours) == SURVEY_HOURS else hours
        run = HOME_RUNS / (time.strftime("%Y%m%d-%H%M%S") + "-check")
        if not self.recording:
            self.record(run)
        survey = self.pointing_survey(site, hours, dec, skyline, keep=False, for_home=True, check=True)
        found = home_check(survey["rows"], dec, geometry)
        found.update(saved=time.time(), dec_deg=dec, rows=survey["rows"])
        records.write(run / "check.json", found)
        self.say(f"With the tube's squareness and the polar axis from the findhome of "
                 f"{time.strftime('%H:%M', time.localtime(geometry['saved']))}, home is now out by "
                 f"{found['ra_home_error_deg']:+.2f}° on the RA axis and {found['dec_home_error_deg']:+.2f}° on "
                 f"the Dec axis; the {found['places']} places sit {found['rms_deg']:.2f}° from that account.")
        self.say(found["verdict"])
        return found

    def true_home(self):
        """Drive to the home position find_home() has just measured, by the
        axis readouts, and hold there with tracking off, for the joints to
        be marked. The handset still believes its old home until it is
        switched off and on with the mount on those marks."""
        plan = plan_true_home()          # refuses here, before anything moves
        if hasattr(self.s, "parked"):
            # EQMod parks itself at home, refuses the last small step, and takes no home from here (28 December 2026).
            raise Refusal("INVALID_REQUEST", "On EQMod home is set by True home in our own KStars: ./ty ekosmount home. Nothing moved.")
        target = plan["ra_axis_deg"], plan["dec_axis_deg"]
        # Home first, as ./ty mount home goes, then the small step from there:
        # every later setting of home by the marks is then approached the same way.
        self.home()
        with self.watching():
            if hasattr(self.s, "board"):
                # The board's own moves, as home makes: the fixed-rate seek
                # buzzed and stalled the motors on the Wi-Fi adapter.
                self.may_move()
                self.s.go_axes(*target, self.slew_timeout)
            else:
                # The seek's last stage can stop a little short or past: one
                # more try from there, then the readings decide.
                for _ in range(2):
                    self.seek(DEC, target[1])
                    self.seek(RA, target[0])
        self.tracking(False)
        ra_axis, dec_axis = self.axes()
        off = max(abs(wrap(ra_axis - target[0])), abs(dec_axis - target[1]))
        if off > ARRIVED:
            raise Refusal("SLEW_TIMED_OUT", f"The axes read RA {wrap(ra_axis):+.2f}°, Dec {dec_axis:.2f}°, "
                          f"{off:.2f}° from the measured home (RA {wrap(target[0]):+.2f}°, Dec {target[1]:.2f}°): "
                          "not there. Do not mark the joints. Run ./ty mount truehome again.")
        if hasattr(self.s, "board"):
            # Without a handset (direct.py) home is only where the motors were
            # recorded, so the measured home is recorded here and now: the
            # person asked for it (18 November 2026, after a clutch reset left
            # home 3.2° and 5.7° out and sethome had to be run by hand).
            counts = self.s.set_home()
            forget_pointing()
            self.say(f"At the measured home, and recorded as home (motor counts {counts[0]}, {counts[1]}). "
                     "The motors' counts say it is there; the sky has not yet said so (a slipping clutch "
                     "would not show in the counts). Check it with ./ty mount findhome --check (four places), "
                     "then mark both joints.")
            return
        self.say(f"At the measured home: the axes read RA {wrap(ra_axis):+.2f}°, Dec {dec_axis:.2f}°. Mark both "
                 "joints now. Then switch the handset off and on with the mount on its marks, press ENTER "
                 "through to the main menu, run ./ty mount settime, and check it with ./ty mount findhome "
                 "--check (four places): home should be within a tenth of a degree. If the tripod was moved, "
                 "polar-align and run ./ty mount findhome in full instead.")

    def compensate(self, site):
        """Wonky alignment mode: measure how far the polar axis is out, say
        how to fix it mechanically, then make the best of it as it stands by
        cancelling the drift it causes."""
        import polaralign
        self.say("Measuring the polar axis...")
        azimuth, altitude = polaralign.measure(self, site)
        model = self.drift_model(site)
        model.set_polar(azimuth, altitude)
        self.say(polaralign.describe(azimuth, altitude))
        self.say("Or leave it alone, and the drift it causes will be compensated.")
        expected = self.apply_drift_correction(site)
        self.say(f"Estimated Dec drift here: {expected:+.2f} arcsec/s. Compensating...")
        time.sleep(60)   # let the Dec gears take up their slack
        residual, sigma = self.cancel_drift(site, rounds=2)
        sure = "" if sigma is None else f" ±{sigma:.2f}"
        limit = tracking.exposure_limit(residual)
        self.say(f"Residual: {residual:+.2f}{sure} arcsec/s. Good for exposures of about "
                 f"{limit:.0f} s; the stacker's alignment deals with the slow turning "
                 "of the field that remains.")

    def both_to(self, ra_axis, dec_axis):
        """Both axes together to raw angles by the board's own moves, as home
        goes: True once there, False on a mount without them (a handset),
        where seek() is the way. From home to the LED by seek, one axis then
        the other, took 130 s; home itself takes about 20 (12 December 2026)."""
        if not hasattr(self.s, "board") or not hasattr(self.s, "go_axes"):
            return False
        with self.watching(), self.stopped_if_it_fails():
            self.may_move()
            self.tracking(False)
            self.dec_creep(0)
            self.s.go_axes(ra_axis % 360, dec_axis, self.slew_timeout)
        return True

    def seek(self, axis, target, turning=None, stages=STAGES):
        """Turn one axis to a raw angle with fixed-rate slews, steering by the
        axis readout rather than trusting the handset's GoTo. `turning` is
        called once, when the readout first moves."""
        with self.stopped_if_it_fails():
            self._seek(axis, target, turning, stages)

    def _seek(self, axis, target, turning=None, stages=STAGES):
        index = 0 if axis == RA else 1

        def error():
            self.still_allowed()
            return wrap(target - self.axes()[index])
        start = error()
        if abs(start) <= stages[-1][1]:
            return
        # Find which way reduces the error.
        direction = POSITIVE
        self.rate(axis, direction, 6)
        # Wait until the readout has actually moved: after creeping the other
        # way the gears take a moment to bite, and judging too early picks
        # the wrong direction.
        began = time.monotonic()
        while abs(error() - start) < 0.05 and time.monotonic() - began < 8:
            time.sleep(0.2)
        if turning:
            if abs(error() - start) < 0.05:
                self.rate(axis, direction, 0)
                raise Refusal("MOUNT_NOT_MOVING", "The axis readout did not move in 8 s: the motor is not "
                              "turning (power, its lead, or the drive).")
            turning()
        if abs(error()) > abs(start):
            self.rate(axis, direction, 0)
            direction = NEGATIVE
            time.sleep(0.5)             # the readout is a moment behind: let it come to rest before it is steered by
        for rate, close_enough in stages:
            # Stop when close, when the error changes sign (overshoot), or
            # when it starts growing: the Dec readout peaks at the pole, so
            # running past it looks like moving away again. Growing from where
            # this stage begins: the look for the way may have gone further off
            # than `start`, which ended the fast stage at once and left 20° of
            # RA to the slow one, over a minute (26 December 2026).
            best = abs(error())
            self.rate(axis, direction, rate)
            began = time.monotonic()
            while abs(e := error()) > close_enough and (e > 0) == (start > 0):
                best = min(best, abs(e))
                if abs(e) > best + 0.2:
                    break
                if time.monotonic() - began > self.slew_timeout:
                    self.rate(axis, direction, 0)
                    raise Refusal("SLEW_TIMED_OUT", "Axis did not arrive in time; stopped.")
            self.rate(axis, direction, 0)
            time.sleep(0.5)

    def goto(self, ra, dec, catch_up=True):
        """Handset GoTo to a sky position in degrees; waits until it stops.
        `catch_up` False, without a handset: no second move for the sky
        turned on during the slew (a survey measures from wherever the mount
        believes it is)."""
        self.may_move()
        with self.watching(), self.stopped_if_it_fails():
            direct = hasattr(self.s, "board")
            if direct and not catch_up:
                self.s.catch_up = 0      # read when the GoTo is sent, and put back at once
            try:
                answer = self.ask(f"r{encode(ra)},{encode(dec)}".encode())
            finally:
                if direct:
                    self.s.catch_up = 1
            if answer != b"#":
                raise Refusal("GOTO_REFUSED", "The handset refused the GoTo.")
            began = time.monotonic()
            # The lock before each look: the look itself closes the last gap
            # with a second move (direct.py).
            while self.still_allowed() or self.slewing():
                if time.monotonic() - began > self.slew_timeout:
                    self.stop()
                    raise Refusal("SLEW_TIMED_OUT", "GoTo did not finish in time; stopped.")
                if getattr(self, "trace", None):
                    self.axes()         # the counts with their time, for the recording (movesound.py)
                # A quarter of a second: a whole second's poll left up to a
                # second idle at the end of every slew (19 November 2026).
                time.sleep(0.25)
            # A stop is not an arrival (direct.py's _move_to says the same of
            # its counts): read back where the mount believes it stopped. It
            # proves the motors, not the tube; a plate solve proves that.
            got_ra, got_dec = self.radec()
            off = math.degrees(math.acos(max(-1.0, min(1.0,
                math.sin(math.radians(dec)) * math.sin(math.radians(got_dec))
                + math.cos(math.radians(dec)) * math.cos(math.radians(got_dec))
                * math.cos(math.radians(got_ra - ra))))))
            self.went = True        # it has moved the tube: a later refusal does not leave it where it was
            if off > ARRIVAL_TOLERANCE:
                raise Refusal("GOTO_NOT_ARRIVED", f"The mount stopped {off:.1f}° from where it was sent "
                                                  f"(RA {got_ra / 15:.2f} h, Dec {got_dec:+.1f}°); stopped.")
        if config.DEMO:
            import simulator
            simulator.recentred()    # the pretend sky is centred on wherever it was sent

    def handset_sidereal(self):
        """The handset's own sidereal time in degrees, from where it says it
        is pointing and where its RA axis actually is."""
        ra, _ = self.radec()
        ra_axis, dec_axis = self.axes()
        # RA axis angle past the meridian mark is the hour angle; with the
        # tube swung over the pole (Dec axis past 90°) it is half a turn on.
        hour_angle = ra_axis - MERIDIAN_RA_AXIS + (180 if 90 < dec_axis < 270 else 0)
        return (ra + hour_angle) % 360

    @activity.during("Parking", "at home")
    def home(self):
        self.may_move()     # first: tracking off and creep off reach a mount another command is moving
        self.tracking(False)
        self.dec_creep(0)   # a drift correction left running would fight the seek
        with self.watching(), self.stopped_if_it_fails():
            if hasattr(self.s, "go_home"):
                # No handset: the board's own moves (or an Alpaca driver's
                # own home), which start slowly. The
                # fixed-rate seek below starts a motor at 2.5°/s at once, and
                # on the Wi-Fi adapter (17 November 2026) the motors buzzed and
                # stalled: the RA axis turned 11° in two and a half minutes.
                self.may_move()
                self.s.still_allowed = self.still_allowed
                self.s.go_home(self.slew_timeout)
                return
            # Dec first, so the tube is up by the pole before the RA axis swings.
            self.seek(DEC, HOME_DEC_AXIS)
            self.seek(RA, HOME_RA_AXIS)

    def direct(self):
        """The stand-in for the handset when the mount is reached without
        one, or a refusal: these commands mean nothing with a real handset."""
        if not hasattr(self.s, "board"):
            raise Refusal("INVALID_REQUEST", "That is only for a mount reached without its handset "
                          "(link = \"wifi\" or \"eqdir\" under [mount] in config.toml). The handset "
                          "knows these things itself.")
        return self.s

    def set_home(self):
        """Record that the mount is at its home position now. Moves nothing."""
        counts = self.direct().set_home()
        forget_pointing()
        print(f"Home recorded at motor counts {counts[0]}, {counts[1]}. This holds until the mount "
              "is switched off or its clutches are loosened.")
        import moved
        if moved.cleared("home recorded with the tube at home"):
            print("The doubt about where the tube points is cleared: home is where a person put it.")

    def check_directions(self, ask=input):
        """Find out, with a person watching, which way the Dec motor turns:
        tip the tube 5° from home, ask which way it went, and put it back."""
        import direct
        hand = self.direct()
        if not self.at_home():
            raise Refusal("GOTO_REFUSED", "The direction check starts from the home position. Run "
                          "./ty mount home first (or ./ty mount sethome if it is already there).")
        board, step = hand.board, hand.board.counts(direct.DEC, 5)

        def turn(steps):
            board.ready()
            board.move(direct.DEC, steps)
            began = time.monotonic()
            while board.status(direct.DEC)["running"]:
                if time.monotonic() - began > 60:
                    board.halt(direct.DEC)
                    raise Refusal("SLEW_TIMED_OUT", "The Dec axis did not finish its 5° turn; stopped.")
                time.sleep(0.2)

        with self.watching():
            turn(step)
            try:
                # By compass, wherever the person stands: "right" and "clockwise"
                # saved this backwards on 22 November 2026.
                said = ask("The tube has tipped 5° away from the pole. Which side of the mount has its "
                           "open end gone to: EAST or WEST? [e/w] ").strip().lower()[:1]
            finally:
                turn(-step)     # back to home, whatever was answered
        if said not in ("e", "w"):
            raise Refusal("INVALID_REQUEST", "Answer e or w. The tube is back at home; nothing was recorded.")
        # At home, a Dec axis reading below 90° aims east of the pole. So if
        # counting up tipped the tube east, counting up lowers the reading.
        hand.set_dec_sign(-1 if said == "e" else 1)
        print("Recorded. GoTo is now allowed on this link.")

    def dec_test(self, site, rate=7.5, seconds=1.5, steps=12, gap=30, fast=False, minus_first=False):
        """The Dec drive measured on the main camera, no guide camera needed
        (20 November 2026: the guide scope's lens misted). Two plate solves
        `gap` seconds apart give the natural Dec drift; then `steps` pulses
        one way at `rate` arcsec/s for `seconds`, a plate solve after each,
        then as many the other way. Each solve's Dec, less the drift, says how
        far the tube really went: the pulses before it moves at all after a
        reversal are the slack, and a way that never moves is the fault of
        job 2 (docs/agents/owner-jobs.md). Returns the readings."""
        self.may_move()
        # Tracking on first: a refused command stops the motors, so a test
        # retried after a cloudy refusal ran untracked (20 November 2026).
        self.tracking(True)
        error = load_pointing_error(self.west())
        hint_ra = true_sidereal(site) - self.true_hour_angle(site)
        first = self.where_really(hint_ra, wrap(self.radec()[1]) + error[1], radius=20)
        if not first:
            raise Refusal("PLATE_SOLVE_FAILED", "Could not plate-solve here: no Dec test (cloud?).")
        time.sleep(gap)
        second = self.where_really(first["ra"], first["dec"], radius=5)
        if not second:
            raise Refusal("PLATE_SOLVE_FAILED", "The second plate solve failed: no Dec test (cloud?).")
        t0 = first["when"]
        span = (second["when"] - t0).sec
        drift = (second["dec"] - first["dec"]) * 3600 / span
        self.say(f"Natural Dec drift {drift:+.2f}\"/s over {span:.0f} s (north positive)")
        each = rate * seconds
        readings, last, since = [], second, ("start", 0)
        # minus_first: the reversal is into plus, so the slack is measured
        # that way too (G32: kept apart by direction).
        for way in ((-1, 1) if minus_first else (1, -1)):
            name = "plus" if way > 0 else "minus"
            self.say(f"{steps} pulses of {seconds:g} s at {rate:g}\"/s, motor {name} (about {each:.1f}\" each):")
            for k in range(1, steps + 1):
                # The motor's own count round each pulse: what it really
                # turned, apart from what was asked (at 120"/s a 0.25 s pulse
                # is short against the link's delays; 6 December 2026).
                count_before = self.axes()[1]
                self.pulse(DEC, way * rate, seconds, creep=0.0, most=rate if fast else PULSE_RATE)
                counted = round((self.axes()[1] - count_before) * 3600, 1)
                found = self.where_really(last["ra"], last["dec"], radius=5)
                if not found:
                    self.say(f"  {name} {k:2d}: no plate solve (motor counted {counted:+.1f}\")")
                    readings.append({"way": name, "pulse": k, "counted_arcsec": counted, "solved": False})
                    continue
                gone = (found["when"] - last["when"]).sec
                moved = (found["dec"] - last["dec"]) * 3600 - drift * gone
                # The pulses this reading covers: more than one after a failed
                # solve, and across the reversal when the last solve before it
                # failed (CAL-18): such a reading is kept as ambiguous.
                covers = k - since[1] if since[0] == name else k
                ambiguous = since[0] not in (name, "start") and since[1] < steps
                readings.append({"way": name, "pulse": k, "moved_arcsec": round(moved, 1), "covers": covers,
                                 "ambiguous": ambiguous, "counted_arcsec": counted,
                                 "dec_deg": found["dec"], "seconds": round((found["when"] - t0).sec, 1)})
                since = (name, k)
                self.say(f"  {name} {k:2d}: Dec moved {moved:+6.1f}\" (drift taken off); motor counted {counted:+.1f}\"")
                last = found
        for name in ("plus", "minus"):
            self.say(engaged_words(name, [r for r in readings if r["way"] == name], each))
        result = {"drift_arcsec_s": round(drift, 3), "pulse_arcsec": each, "readings": readings}
        keep_dec_test(result, rate, seconds, side_name(over_pole(self.axes()[1])), self.demo, commanded=steps,
                      reversal="plus" if minus_first else "minus")
        return result

    def halt_dec(self, board):
        """Dec stopped; a stop that meets a Wi-Fi drop is asked again, never left."""
        import direct
        for left in range(20, -1, -1):
            try:
                return board.halt(direct.DEC)
            except (Refusal, OSError):
                if not left:
                    raise
                time.sleep(0.5)

    def dec_gears(self, seconds=20.0, rate=30.0, rest=5.0, rounds=3):
        """For someone filming the Dec gears: steadily one way, a rest, the
        other way, `rounds` times, with the board's count said after each.
        No camera; ends near where it began."""
        import direct
        self.may_move()
        board = self.direct().board
        board.ready()
        dec_sign = self.s.state["dec_sign"] or 1
        for k in range(rounds):
            for way in (1, -1):
                began_at = board.position(direct.DEC)
                self.say(f"  round {k + 1} of {rounds}, {'plus' if way > 0 else 'minus'}: {seconds:g} s at {rate:g}\"/s")
                try:
                    board.turn(direct.DEC, dec_sign * way * rate / 3600)
                    time.sleep(seconds)
                finally:
                    self.halt_dec(board)
                self.say(f"    board moved {dec_sign * board.degrees(direct.DEC, board.position(direct.DEC) - began_at) * 3600:+.0f}\"")
                time.sleep(rest)

    def gear_film(self, site, pattern="++-+--+", speed=3, seconds=8.0, rest=4.0, log=None):
        """For the phone filming the Dec gears (gearcam.py): Dec turned at one
        fixed handset speed (3: 8x sidereal, about 120"/s at the axis, about
        24°/s at the motor's shaft) for `seconds`, once for each sign in
        `pattern`, with `rest` seconds still between: "++" is a start the same
        way as the last, "+-" a reversal. Every order and a reading of both
        axes every 0.1 s go to `log` (JSON lines, laptop monotonic and UTC
        clocks), so each start in the video can be set against its order.
        The furthest the pattern can reach both ways is checked against the
        limits first; any end stops Dec."""
        import json as _json
        from datetime import datetime as _dt, timezone as _tz
        if not set(pattern) <= {"+", "-"} or not pattern:
            raise Refusal("INVALID_REQUEST", "The pattern is a string of + and -.")
        reach = 0
        lo = hi = 0
        for c in pattern:
            reach += 1 if c == "+" else -1
            lo, hi = min(lo, reach), max(hi, reach)
        span = max(-lo, hi) * seconds * 15.04 * {1: 1, 2: 2, 3: 8, 4: 16}.get(speed, 0) / 3600
        if not span or span > 1.0:
            raise Refusal("INVALID_REQUEST", "Speed 1-4 only, and at most 1° of Dec from where it starts.")
        if not self.at_home():
            ra, dec = self.true_radec(site)
            for way in (1, -1):
                check_target({"ra": ra, "dec": max(-90.0, min(90.0, dec + way * span))}, site,
                             f"Dec {way * span:+.2f}° from here")
        self.may_move()
        out = open(log, "a") if log else None

        def note(event, **more):
            row = {"t": round(time.monotonic(), 4), "utc": _dt.now(_tz.utc).isoformat(), "event": event, **more}
            if out:
                out.write(_json.dumps(row) + "\n")
                out.flush()
            return row

        def watch(until, label):
            while time.monotonic() < until:
                a = self.axes()
                note("axes", ra=a[0], dec=a[1], phase=label)
                time.sleep(0.1)

        note("start", pattern=pattern, speed=speed, seconds=seconds, rest=rest)
        try:
            watch(time.monotonic() + rest, "still")
            for k, c in enumerate(pattern):
                way = POSITIVE if c == "+" else NEGATIVE
                kind = "first" if k == 0 else ("same" if c == pattern[k - 1] else "reversal")
                self.say(f"  {k + 1}/{len(pattern)}: Dec {c} for {seconds:g} s ({kind})")
                note("order", what="go", way=c, kind=kind, n=k)
                self.rate(DEC, way, speed)
                note("sent", what="go", way=c, n=k)
                watch(time.monotonic() + seconds, f"{k}{c}")
                note("order", what="stop", n=k)
                self.rate(DEC, way, 0)
                note("sent", what="stop", n=k)
                watch(time.monotonic() + rest, f"{k}rest")
        finally:
            self.rate(DEC, POSITIVE, 0)
            self.rate(DEC, NEGATIVE, 0)
            note("end")
            if out:
                out.close()

    def dec_counts(self, site, camera=True):
        """Where a Dec move is lost (1 December 2026, outside review of
        docs/nights/2026-12-01/dec-after-service.md): moves one way at guide rate,
        and four times it, then back, each with the board's
        own Dec count and a plate solve before and after. A count short of what
        was asked is the orders or the board; a full count with the tube short
        is the motor or the gears. Not through pulse(), which stops at 10 s.
        Moves at most half a degree; any end halts the axis."""
        import direct
        self.may_move()
        board = self.direct().board
        self.tracking(True)
        dec_sign = self.s.state["dec_sign"] or 1
        model, firmware = board.version()
        self.say(f"Board model {model}, firmware {firmware}; Dec {board.counts_per_turn[direct.DEC]} counts a turn, "
                 f"clock {board.clock[direct.DEC]}; RA {board.counts_per_turn[direct.RA]}, {board.clock[direct.RA]}")

        def sky(near=None):
            if not camera:
                return None
            for _ in range(2):
                if near:
                    found = self.where_really(near["ra"], near["dec"], radius=5)
                else:
                    found = self.where_really(true_sidereal(site) - self.true_hour_angle(site),
                                              wrap(self.radec()[1]) + load_pointing_error(self.west())[1], radius=20)
                if found:
                    return found
            raise Refusal("PLATE_SOLVE_FAILED", "Could not plate-solve: the Dec count test stopped (cloud?).")

        was = last = sky()
        drift = 0.0
        if camera:
            time.sleep(30)
            last = sky(was)
            drift = (last["dec"] - was["dec"]) * 3600 / (last["when"] - was["when"]).sec
        self.say(f"Natural Dec drift {drift:+.2f}\"/s")
        moves = [("take-up", 30.0, 10.0), ("7.5\"/s, 10 s", 7.5, 10.0), ("7.5\"/s, 60 s", 7.5, 60.0),
                 ("30\"/s, 15 s", 30.0, 15.0), ("30\"/s, 15 s again", 30.0, 15.0),
                 ("back, 30\"/s, 15 s", -30.0, 15.0), ("back, 30\"/s, 15 s again", -30.0, 15.0)]
        out = []
        for label, rate, seconds in moves:
            began_at, t = board.position(direct.DEC), time.monotonic()
            try:
                # No position moves: on 1 December 2026 one of 450" ran on 18 degrees
                # (cause unknown) and a time limit alone stopped it. The count is
                # watched as it turns.
                board.turn(direct.DEC, dec_sign * rate / 3600)
                most = board.counts(direct.DEC, (abs(rate) * seconds + 200) / 3600)
                while time.monotonic() - t < seconds:
                    time.sleep(0.25)
                    if abs(board.position(direct.DEC) - began_at) > most:
                        raise Refusal("SLEW_TIMED_OUT", "Dec went further than it was told: stopped.")
            finally:
                self.halt_dec(board)
            took, ended_at = time.monotonic() - t, board.position(direct.DEC)
            asked = rate * seconds
            board_moved = dec_sign * board.degrees(direct.DEC, ended_at - began_at) * 3600
            here, tube = sky(last), None
            if camera:
                tube = round((here["dec"] - last["dec"]) * 3600 - drift * (here["when"] - last["when"]).sec, 1)
            last = here
            out.append({"move": label, "asked_arcsec": asked, "counts": ended_at - began_at,
                        "board_arcsec": round(board_moved, 1), "seconds": round(took, 2), "tube_arcsec": tube})
            self.say(f"  {label:22} asked {asked:+7.1f}\"  board {board_moved:+7.1f}\" ({ended_at - began_at:+d} "
                     f"counts, {took:.1f} s)  tube " + ("not measured" if tube is None else f"{tube:+7.1f}\""))
        return out

    def nudge(self, degrees=NUDGE, hold=3):
        """From home, tip the tube `degrees` away from the pole on the Dec
        axis, hold, and bring it back. The counterweight bar does not move.
        For a person beside the mount to see and hear that it turns: the
        readout alone proves nothing (6 October 2026)."""
        if not self.at_home():
            raise Refusal("GOTO_REFUSED", "The nudge starts from the home position. Run ./ty mount home first.")
        with self.watching():
            self.seek(DEC, HOME_DEC_AXIS - degrees)
            reached = self.axes()[1]
            self.say(f"Tipped: the Dec axis reads {reached:.1f}°. Holding {hold} s, then back.")
            time.sleep(hold)
            self.seek(DEC, HOME_DEC_AXIS)
        if abs(reached - (HOME_DEC_AXIS - degrees)) > 0.5 or not self.at_home():
            import moved
            self.demo or moved.suspect(f"a nudge read {reached:.1f}° tipped and {self.axes()[1]:.1f}° back.")
            raise Refusal("SLEW_TIMED_OUT", f"The Dec axis read {reached:.1f}° when tipped and "
                          f"{self.axes()[1]:.1f}° afterwards; it should have read "
                          f"{HOME_DEC_AXIS - degrees:.0f}° and {HOME_DEC_AXIS:.0f}°.")
        self.say(f"Back at home. The mount says the tube tipped {degrees:g}° and returned: did it, and did "
                 "the motor sound? If not, switch the mount off and on.")

    def jog(self, axis, degrees, site, started, hold=2, back=True):
        """For the owner beside the mount: one axis only turns `degrees` (at
        most JOG_MAX) and back, by seek(), the same single-axis slews as the
        nudge: never a GoTo, so never a change of side. Both places the step
        could reach on the sky are checked against the altitude, Sun and
        hour-angle limits first. Says the seconds from the command's start
        to the axis readout first moving, then checks that axis reached its
        mark, the other stayed put, and it came back. The readouts are the
        motors' counts: the tube turning is what the person sees.
        3 December 2026: a slow Dec test kept the owner waiting two minutes
        in the cold and never visibly moved."""
        if self.at_home():   # its RA and Dec there are the pole's, not a place to step from
            if axis == "dec" and back:
                # Away from the pole and back is always within the limits: the
                # nudge, at the size asked for (3 December 2026, the owner: a
                # 10° Dec test from home).
                return self.nudge(abs(degrees), hold)
            raise Refusal("GOTO_REFUSED", "At home: jog dec tips Dec out and back from here (not --one-way); an RA jog or a one-way step starts anywhere else.")
        ra, dec = self.true_radec(site)
        for way in (1, -1):      # which sky way the axis turns depends on the side: check both
            to = {"ra": (ra + way * degrees) % 360, "dec": dec} if axis == "ra" else \
                {"ra": ra, "dec": max(-90.0, min(90.0, dec + way * degrees))}
            check_target(to, site, f"{axis} {way * degrees:+g}° from here")
        self.may_move()
        index = 0 if axis == "ra" else 1
        first = self.axes()
        mark = first[index] + degrees
        if index == 1 and abs(mark) > 90:     # the Dec readout peaks at the pole: step the other way
            degrees, mark = -degrees, first[index] - degrees
        say = lambda text: self.say(f"[{time.monotonic() - started:4.1f} s] {text}")
        say(f"{axis.upper()} {degrees:+g}°" + (" and back" if back else ", staying there") + ", one axis")
        with self.watching(), self.stopped_if_it_fails():     # whatever ends it, even Ctrl-C held
            self.seek(RA if index == 0 else DEC, mark, turning=lambda: say(f"{axis.upper()} turning"))
            there = self.axes()
            say(f"there: {axis.upper()} axis {wrap(there[index] - first[index]):+.2f}°, the other "
                f"{wrap(there[1 - index] - first[1 - index]):+.2f}°")
            faults = []
            if abs(wrap(there[index] - mark)) > 0.5:
                faults.append(f"it reached {wrap(there[index] - first[index]):+.2f}° of {degrees:+g}°")
            if abs(wrap(there[1 - index] - first[1 - index])) > 0.2:
                faults.append(f"the other axis moved {wrap(there[1 - index] - first[1 - index]):+.2f}°")
            if faults:     # judged before any further move: it stays where it stopped
                self.stop()
                import moved
                self.demo or moved.suspect(f"a {axis} jog: " + "; ".join(faults) + ".", stuck=True)
                raise Refusal("MOUNT_NOT_MOVING", "By the motor counts, " + "; ".join(faults) +
                              ". Stopped there, not sent back.")
            if not back:     # --one-way: steps through a stretch of the axis (3 December 2026)
                return
            say(f"{hold} s, then back")
            time.sleep(hold)
            self.seek(RA if index == 0 else DEC, first[index])
            back = self.axes()
        off = [abs(wrap(back[k] - first[k])) for k in (0, 1)]
        if max(off) > 0.2:
            import moved
            self.demo or moved.suspect(f"a {axis} jog came back {max(off):.2f}° off where it began.")
            raise Refusal("MOUNT_NOT_MOVING", f"By the motor counts it came back {off[0]:.2f}° off in RA "
                          f"and {off[1]:.2f}° in Dec from where it began.")
        say("back where it began, by the motor counts (the tube turning is what you see)")

    def zenith(self, site):
        # The handset's GoTo picks the correct side of the mount, but only
        # behaves predictably from the home position.
        if not self.at_home():
            self.home()
        self.goto(self.handset_sidereal(), site["latitude"])
        self.tracking(False)
        self.save_clock(site)

    def set_clock(self, site):
        """Give the handset this computer's date and time (as UTC, with no
        zone and no summer time, so there is nothing to get wrong) and the
        site's position, then measure its clock afresh. The handset must be
        at its main menu: this cannot press its keys. Moves nothing. Returns
        what the handset says its date and time are afterwards."""
        self.may_move()
        if hasattr(self.s, "set_site"):
            # An Alpaca driver keeps its own site and clock: given this
            # computer's, so its sky and the limits here agree.
            latitude, longitude = self.s.set_site(site["latitude"], site["longitude"])
            self.save_clock(site)
            far = abs(latitude - site["latitude"]) > 0.01 or abs(wrap(longitude - site["longitude"])) > 0.01
            self.say("The mount's driver has its site and clock from this computer."
                     + (f" It still says {latitude:.3f}°, {longitude:.3f}°: set the site in the driver itself."
                        if far else ""))
            return {"handset_time": None, "clock_offset_deg": 0.0, "clock_offset_before_deg": None}
        if hasattr(self.s, "board"):
            # No handset on this link (Wi-Fi adapter or EQDIR lead): the sums
            # use this computer's clock and site, so there is nothing to set.
            # The clock is still measured afresh, as after a handset's, so the
            # night starts from new pointing corrections either way.
            self.save_clock(site)
            self.say("No handset on this link: it uses this computer's clock and site, so there is "
                     "nothing to set. Pointing errors measured before this will be measured again.")
            return {"handset_time": None, "clock_offset_deg": 0.0, "clock_offset_before_deg": None}
        now = time.gmtime()
        if self.ask(bytes([ord("H"), now.tm_hour, now.tm_min, now.tm_sec, now.tm_mon, now.tm_mday,
                           now.tm_year % 100, 0, 0])) != b"#":
            raise Refusal("INVALID_REQUEST", "The handset did not take the date and time. Is it at its main menu?")

        def parts(angle):
            whole = round(abs(angle) * 3600)
            return [whole // 3600, whole // 60 % 60, whole % 60, 1 if angle < 0 else 0]     # south and west are 1
        if self.ask(b"W" + bytes(parts(site["latitude"]) + parts(site["longitude"]))) != b"#":
            raise Refusal("INVALID_REQUEST", "The handset took the time but not the position.")
        for _ in range(4):
            # A reply is read up to its closing "#", which is also the byte
            # for 35: at 35 minutes or seconds past, it comes back cut short.
            clock = self.ask(b"h")
            if len(clock) == 9:
                break
            time.sleep(1.1)
        else:
            raise Refusal("HANDSET_NOT_ANSWERING", "The handset took the time but would not read it back.")
        before = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"] if CLOCK_FILE.exists() else None
        self.save_clock(site)
        after = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        said = f"20{clock[5]:02d}-{clock[3]:02d}-{clock[4]:02d} {clock[0]:02d}:{clock[1]:02d}:{clock[2]:02d} UTC"
        self.say(f"The handset now says {said}. Its sidereal clock is {after:+.2f}° from the true one"
                 + (f" (it was {before:+.2f}°)." if before is not None else ".")
                 + " Pointing errors measured before this no longer apply and will be measured again.")
        return {"handset_time": said, "clock_offset_deg": round(after, 3),
                "clock_offset_before_deg": None if before is None else round(before, 3)}

    def true_radec(self, site):
        """radec() by the true sidereal time: a handset whose clock is wrong
        says an RA wrong by as much, and the limits judged from it were for
        another place on the sky (23 December 2026). Read afresh, not from
        the kept clock, so it holds for any link."""
        ra, dec = self.radec()
        return (ra - wrap(self.handset_sidereal() - true_sidereal(site))) % 360, dec

    def clear_of_sun(self, hour_angle, dec, site):
        """Refuse an aimed move whose way there, both axes turning at once, passes within SUN_PATH of the Sun while it is up. The place aimed
        at is held to SUN_DISTANCE before this. A move home is never refused: it is the way out."""
        sun = sun_place(site)
        if not sun:
            return
        ra_axis, dec_axis = self.axes()
        begin = (wrap(ra_axis) - MERIDIAN_RA_AXIS, (dec_axis + 90) % 360 - 90)      # Dec -10 on the west side is 190, not -170
        end = (hour_angle - 180, 180 - dec) if hour_angle > 0 else (hour_angle, dec)      # the west side: over the pole
        near = nearest_on_the_way(begin, end, sun)
        if near < min(SUN_PATH, apart(begin, sun) - 1):
            raise Refusal("TARGET_NEAR_SUN", f"The way there passes {near:.0f}° from the Sun; not slewing. Go home first, or wait.")

    def confirm(self, site):
        """Whether the counts say where the tube is, by the stars: a picture where it stands, plate-solved, against the axes. Moves nothing.
        A doubt (moved.suspect) that the stars disprove ends; one they bear out stands, with by how much."""
        import moved
        ra_axis, dec_axis = self.axes()
        over = 90 < dec_axis % 360 < 270
        dec = 180 - dec_axis if over else wrap(dec_axis)
        hour_angle = wrap(ra_axis - MERIDIAN_RA_AXIS + (180 if over else 0))
        if dec > 75:
            raise Refusal("INVALID_REQUEST", "Too near the pole for the stars to tell a slipped RA axis: it has to stand at a declination of 75° or less.")
        found = self.where_really((true_sidereal(site) - hour_angle) % 360, dec, radius=40)
        if not found:
            raise Refusal("PLATE_SOLVE_FAILED", f"Could not plate-solve: {getattr(self, 'unsolved', None) or 'cloud, too few stars, or out of focus'}. "
                          "Nothing is changed.")
        actual = where(found, site, found["when"])
        off = wrap(actual[0] - hour_angle), actual[1] - dec
        right = max(map(abs, off)) <= COUNTS_RIGHT
        moved.log({"by": "plate solve", "verdict": "counts right" if right else "counts wrong", "off_deg": [round(float(v), 2) for v in off]})
        ended = right and moved.stars_settle(COUNTS_RIGHT) and moved.cleared("the stars")
        still = "" if ended or not (right and moved.doubt()) else (" But the doubt was whether it turns, and so small a move would not show: it stands until "
                                                                    "somebody has seen it turn, and home or a sync is recorded.")
        self.say(f"The stars put the tube {off[0]:+.1f}° in hour angle and {off[1]:+.1f}° in Dec from the mount's own count: " + (
            "the count is right." + (" The doubt about it is over." if ended else still) if right else
            "THE COUNT IS WRONG. Home has to be recorded again with the tube there (./ty mount sethome)."))

    def save_clock(self, site):
        offset = wrap(self.handset_sidereal() - true_sidereal(site))
        CLOCK_FILE.parent.mkdir(exist_ok=True)
        records.write(CLOCK_FILE, {"offset_deg": offset, "saved": time.time()}, indent=None)

    def point(self, azimuth, altitude, site, clearance_test=False, behind_ok=False):
        """Aim at a fixed direction, e.g. a distant rooftop, and hold there."""
        if not CLOCK_FILE.exists():
            # Reading the handset's clock needs no movement, so do it now.
            self.save_clock(site)
        plan = plan_point(azimuth, altitude, site, clearance_test, behind_ok)
        offset = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        hour_angle, dec = plan["hour_angle_hours"] * 15, plan["dec_deg"]
        print(f"bearing {azimuth:.0f}°, {altitude:.0f}° up: hour angle "
              f"{hour_angle / 15:+.2f} h, Dec {dec:+.1f}° ({plan['side_note']})")
        self.clear_of_sun(hour_angle, dec, site)
        self.goto((true_sidereal(site) + offset - hour_angle) % 360, dec)
        self.tracking(False)

    @activity.during("Moving", "to {name}")
    def goto_target(self, name, site, solve=False, aim_off=(0.0, 0.0), behind_ok=False):
        """GoTo a catalogue object, and with `solve` centre it by plate
        solving. `aim_off` is arcminutes east and north of the object to aim
        at instead: shoot.py --dither aims a little off it between frames, so
        the camera's own pattern does not stay on the same stars."""
        if not CLOCK_FILE.exists():
            # Reading the handset's clock needs no movement, so do it now.
            self.save_clock(site)
        offset = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        plan = plan_goto(name, site, behind_ok)
        from broadcast import director
        # What the telescope is aimed at, for the stream (director.py): a
        # file only, never an error, and nothing about the move. A small
        # move about a target already reached (a dither, centring the Moon)
        # is not a new one.
        again = any(aim_off) and director.observing(name)
        if not again:
            director.aim(name)
        outcome = "failed"      # until the mount says it has arrived
        try:
            outcome = self._goto_target(name, site, solve, aim_off, plan, offset)
        finally:
            if not again or outcome == "failed":
                self.arrived(name, site, aim_off, outcome)
        return outcome          # "centred" only when a plate solve found the object in the middle

    def _goto_target(self, name, site, solve, aim_off, plan, offset):
        """goto_target's move: "reached" once the mount has arrived, or
        "centred" once a plate solve has found the object in the middle."""
        from broadcast import director
        target = find_target(name)
        if any(aim_off):
            # The place actually aimed at is held to the same limits as the
            # object: an aim-off is not bounded, so it is checked itself.
            target = offset_target(target, *aim_off)
            check_target(target, site, f"{target['id']} aimed {aim_off[0]:+.0f}' east, {aim_off[1]:+.0f}' north")
        if config.DEMO:
            import simulator
            from planning import pretendsky
            from planning import pretendmoon
            if target["id"] in pretendmoon.MAPS:
                pretendmoon.fetch(target["id"], say=self.say)
            else:
                pretendsky.fetch(target["id"], target["ra"], target["dec"], say=self.say, kind=target.get("kind") or "")
            simulator.set_sky(target=target["id"], aim=list(aim_off), aimed_at=time.time())     # the pretend sky shows this target
        hour_angle, altitude = plan["hour_angle_hours"] * 15, plan["altitude_deg"]
        self.say(f"{target['id']} {target['name']}: altitude {altitude:.0f}°, "
                 f"hour angle {hour_angle / 15:+.2f} h ({plan['side_note']})")
        self.clear_of_sun(hour_angle, where(target, site)[1], site)
        # Ask for the RA that puts the tube at the true hour angle, less the
        # pointing error measured by earlier plate solves.
        west, error = None, None
        last = None      # the miss before the last correction
        centring = solve and self.can_solve
        before = self.west() if centring else None
        in_gear = stuck = False
        by_driver = centring and getattr(self.s, "takes_up_slack", lambda: False)()
        for attempt in range(4 if solve else 1):
            hour_angle, dec, _ = where(target, site)
            # Corrected by the side the tube really came over, which is the
            # side any correction found below is kept for.
            began_at = wrap(self.axes()[0]) if centring else None
            west, error, steady = self.aim(hour_angle, dec, site, offset, error, west)
            loose = False           # whether RA may have ended in its slack
            if centring and steady:
                turned = wrap(self.axes()[0]) - began_at
                loose = turned < 0 or (turned < RA_SLACK and not in_gear)
                if loose and not by_driver:
                    west, error, steady = self.from_behind(target, site, offset, error, west)
                in_gear = True
            self.tracking(True)
            if not steady:
                # Its correction was for the other side: a miss measured now
                # would be added to the wrong side's and kept.
                self.say("  the tube changed sides again; aim left as it is, nothing kept")
                return "reached"
            self.apply_drift_correction(site)
            swung = before is not None and west != before
            if swung or (loose and by_driver):
                self.say(f"  {'the tube has changed sides' if swung else 'RA turned back'}: looking whether RA follows the sky")
                follows = self.until_following(target, DRIVER_SETTLE if by_driver else SIDE_SETTLE)
                if follows is False and by_driver:
                    self.say("  the mount's driver did not take RA's slack up")
                    by_driver = False
                    west, error, steady = self.from_behind(target, site, offset, error, west)
                    self.tracking(True)
                    if not steady:
                        self.say("  the tube changed sides again; aim left as it is, nothing kept")
                        return "reached"
                    follows = self.until_following(target)
                before = west
                if follows is False:
                    import moved
                    self.stop()
                    raise moved.refusal(f"RA tracked for {SIDE_SETTLE} s and the stars went by as if the tube stood still, for longer than its gears' slack lasts.")
            if solve and hasattr(self.s, "centre"):
                self.say("  N.I.N.A. is centring it by its own plate solving")
                self.s.centre(target)
            elif solve and not self.can_solve:
                print("  (demo: no camera, so no plate solve)")
            if not solve or not self.can_solve:
                return "reached"
            director.mark(name, "centring")
            # After a slew the gears take a while to bite again and the stars
            # streak, which the solver cannot handle. A short wait, then the
            # picture says whether the tube has settled (still_swinging),
            # up to the wait it used to make; and a second try if it fails.
            # Centring stops inside 2', so a tube that no longer trails a
            # 1 s frame lands well within it.
            time.sleep(SETTLE_LEAST)
            miss = self.measure_miss(target, site, settle_until=time.monotonic() + SETTLE - SETTLE_LEAST)
            if miss is None:
                time.sleep(SETTLE)
                miss = self.measure_miss(target, site)
            if miss is None:
                self.say("Could not plate-solve the frame; aim left uncorrected.")
                return "reached"
            self.say(f"  off by {miss[0] * 60:+.1f}' in hour angle, {miss[1] * 60:+.1f}' in Dec")
            if last is not None:
                import moved
                same = moved.unchanged(last, miss, f"GoTo {target['id']}")
                # One small correction may be lost in the gears (04:19, 1 January 2027: 15.2', the mount sound); two running are not.
                small, stuck = same and not stuck and math.hypot(*last) < RA_SLACK, same
                if small:
                    self.say("  that correction did not show: the gears' slack, or a mount that does not turn; once more to tell")
                elif same:
                    self.stop()
                    raise moved.refusal(turned=math.hypot(*last), what=f"A correction of {math.hypot(*last) * 60:.0f}' left the target "
                                        "exactly as far off as before.")
            last = miss
            if max(abs(miss[0]), abs(miss[1])) < CENTRED:
                self.say("  centred")
                return "centred"
            error = [error[0] + miss[0], error[1] + miss[1]]
            save_pointing_error(error, west)
        self.say("  still not centred after 4 tries")
        return "reached"

    def from_behind(self, target, site, offset, error, west):
        """RA backed off by more than its slack and the GoTo made again, so that it ends turning as the sky does and the tube is carried on
        from there, with nothing to track through. By a turn of the axis, not a GoTo short of it: near the meridian that would
        change sides. Left as it is where the place a little east is outside the limits."""
        lead = 2 * RA_SLACK
        if not getattr(self.s, "takes_a_speed", lambda: True)():
            self.say("  RA's slack is left: this mount's driver has no speed of ours to back off at")
            return west, error, True
        try:
            check_target(dict(target, ra=(target["ra"] + 1.5 * lead) % 360), site, f"{target['id']}, {lead:g}° short of it")
        except Refusal:
            self.say("  RA's slack is left: no room to come at it from the east")
            return west, error, True
        self.say("  coming at it again from the east, so RA's slack is taken up")
        from_, began = wrap(self.axes()[0]), time.monotonic()
        with self.stopped_if_it_fails():
            self.rate(RA, NEGATIVE, 7)
            while wrap(from_ - self.axes()[0]) < lead:
                self.still_allowed()
                if time.monotonic() - began > 15:
                    raise Refusal("SLEW_TIMED_OUT", "RA did not turn back to take up its slack; stopped.")
                time.sleep(0.1)
            self.rate(RA, NEGATIVE, 0)
        hour_angle, dec, _ = where(target, site)
        return self.aim(hour_angle, dec, site, offset, error, west)

    def until_following(self, target, most=SIDE_SETTLE):
        """Tracking, until two plate solves a few seconds apart show the tube going with the sky: in RA's slack the motor turns and the
        tube does not, and the picture's RA climbs at the sky's rate. True once it follows, False when the last pictures of `most` seconds
        show it standing still, None when they do not tell (cloud). No motion of its own."""
        began, last, rate = time.monotonic(), None, None
        while time.monotonic() - began < most:
            found, now = self.where_really(target["ra"], target["dec"]), time.monotonic()
            if not found:
                last = rate = None
            elif last and now - last[1] >= 4:
                rate = wrap(found["ra"] - last[0]) * 3600 / (now - last[1]) / 15.04       # of the sky's own
                if abs(rate) < 0.15:
                    self.say(f"  RA follows the sky, after {now - began:.0f} s")
                    return True
            if found:
                last = found["ra"], now
            time.sleep(6)
        still = rate is not None and 0.5 < rate < 1.5
        self.say(f"  the stars show the tube standing still after {most} s" if still else f"  whether RA follows the sky could not be seen in {most} s")
        return False if still else None

    def arrived(self, name, site, aim_off, outcome):
        """Tell the stream (director.py) how a GoTo to `name` ended: an
        arrival is "reached" only if the mount's own reading of where it
        points is within director.NEAR_DEG of the object, else "off". Reads
        the mount, never moves it, and is never an error."""
        try:
            from broadcast import director
            miss = None
            if outcome == "reached":
                try:
                    miss = self.distance_from(offset_target(find_target(name), *aim_off), site)
                except Exception:        # an unanswered read: the arrival stands unchecked
                    miss = None
                if miss is not None and miss > director.NEAR_DEG:
                    outcome = "off"
            director.mark(name, outcome, confirmed={"centred": "plate solve"}.get(outcome) or (
                "mount" if outcome == "reached" and miss is not None else None), miss_deg=miss)
        except Exception:                # the GoTo's own outcome, or its error, goes on regardless
            pass

    def distance_from(self, target, site):
        """Degrees on the sky between where the mount says it points (allowing
        for its clock and the plate-solved pointing error) and `target`."""
        hour_angle, dec, _ = where(target, site)
        pointing = load_pointing_error(self.west())
        here_ha, here_dec = self.true_hour_angle(site), wrap(self.radec()[1]) + pointing[1]
        return math.hypot(wrap(here_ha - hour_angle) * math.cos(math.radians(dec)), here_dec - dec)

    def where_really(self, ra_hint, dec_hint, radius=30, exposure=1.0, wider=None, settle_until=None):
        """Photograph the sky and plate-solve it. Returns the J2000 position
        of the frame centre as {"ra", "dec"} in degrees, or None. With
        `wider`, a frame that does not solve within `radius` is searched again
        out to `wider` degrees: the same picture, not a new one. With
        `settle_until` (a time.monotonic()), a frame whose stars are trailed,
        the tube still swinging from the slew, is taken again a second later
        until they are round or that time comes: the frame itself says the
        tube has settled, and no fixed wait is needed. The answer then says
        how many frames were trailed (`trailed`)."""
        began = time.monotonic()
        import solve as solver
        import numpy as np
        from scipy import ndimage
        from camera import Camera, luminance
        import snap
        # Short exposure at high gain: after a slew the stars drift for a
        # while, and streaked stars do not solve.
        from astropy.time import Time
        from indi import IndiError
        # The camera sometimes sends no frame, on both drivers (21 October
        # 2026: a polar check lost at its third picture). Open it afresh and
        # take the picture again before giving up.
        trailed, binned, switching = 0, 1, 0.0
        # A narrowband filter lets through too few stars in a short frame to
        # solve (19 November 2026: two GoTos to NGC 281 in Ha found no
        # solution, then solved at once in L). L goes in for the solve frames
        # and the filter that was in goes back; a filter not put back stops
        # its run's frames anyway (shoot.in_the_path).
        restore = narrowband_in_path()
        if restore:
            import filters
            filters.turn_wheel(filters.DEFAULT, say=lambda line: print(f"  for the plate solve: {line}", flush=True))
        try:
            while True:
                for attempt in range(FRAME_TRIES):
                    try:
                        with Camera(gain=2000) as cam:
                            mosaic, binned, switching = solve_frame(cam, exposure)
                        break
                    except IndiError:
                        if attempt == FRAME_TRIES - 1:
                            raise
                        print(f"{time.strftime('%H:%M:%S')} the camera sent no picture; trying again", flush=True)
                if settle_until is None or time.monotonic() >= settle_until or not still_swinging(luminance(mosaic)):
                    break
                trailed += 1
                print(f"{time.strftime('%H:%M:%S')} the stars are trailed: still settling; another picture", flush=True)
                time.sleep(1)
        finally:
            if restore:
                filters.turn_wheel(restore, say=lambda line: print(f"  after the plate solve: {line}", flush=True))
        when = Time.now()
        framed = time.monotonic()
        snap.publish(mosaic, kind="plate-solve frame", detail=f"{exposure:g} s")
        if self.recording:
            count = len(list(self.recording.glob("frame-*.jpg")))
            snap.publish(mosaic, self.recording / f"frame-{count + 1:02d}.jpg")
        # Hot pixels look like stars to the solver: only a pixel far brighter
        # than every one of its eight neighbours (which a star never is) is
        # put back to their median. A median filter over the whole frame did
        # this on 4 November 2026 and blurred the 183M's small, sharp stars so
        # far that each solve took 107 s; the same frame unfiltered took 0.3 s.
        image = luminance(mosaic).astype(np.float32)
        ring = np.ones((3, 3), bool)
        ring[1, 1] = False
        brightest = ndimage.maximum_filter(image, footprint=ring, mode="nearest")
        noise = 1.4826 * float(np.median(np.abs(image[::4, ::4] - np.median(image[::4, ::4])))) or 1.0
        hot = image > brightest + 5 * noise
        if hot.any():
            # The median of the eight, worked out at the hot pixels only (the
            # upper of the middle two, as ndimage's median filter takes): the
            # same picture, in 0.09 s where filtering the whole 183M frame
            # took 1.9 s on every solve (checked on 18 November's frames).
            ys, xs = np.nonzero(hot)
            edged = np.pad(image, 1, mode="edge")
            around = np.sort(np.stack([edged[ys + 1 + dy, xs + 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                                       if dy or dx]), axis=0)
            image[ys, xs] = around[4]
        prepared = time.monotonic()
        found = solver.solve(image, ra_hint, dec_hint, radius)
        if not found and wider:
            found = solver.solve(image, ra_hint, dec_hint, wider)
        # Where the time went, for every plate solve (4 November 2026: a polar
        # check took minutes and nothing said which part).
        print(f"{time.strftime('%H:%M:%S')} plate solve: camera and frame {framed - began:.1f} s"
              + (f" ({binned}x{binned} binned, {switching:.1f} s of it switching the binning)" if binned > 1 else "")
              + ", "
              f"preparing {prepared - framed:.1f} s, solving {time.monotonic() - prepared:.1f} s"
              f"{'' if found else ', no solution'}", flush=True)
        # Why not, from the picture itself, so the next step is the right one
        # (7 December 2026: a polar check's first picture had doughnuts, the
        # refusal said "cloud", and the focus was not checked).
        self.unsolved = None if found else unsolved_why(image, binned)
        if self.unsolved:
            print(f"{time.strftime('%H:%M:%S')} plate solve: {self.unsolved}", flush=True)
        if found and binned > 1:
            # The solver's scale and cd are per pixel of the binned picture;
            # put them back on the unbinned frame's 2x2 pixels, as every solve
            # before binning, so onboard's scale check, the drift assist's
            # shifts (the stacker's pixels) and mosaic all read them as before
            # (solve.py does the same for its own coarse retry).
            found["scale"] /= binned
            if "cd" in found:
                found["cd"] = [[v / binned for v in row] for row in found["cd"]]
            found["binning"] = binned
        if found:
            found["when"] = when  # solving can take a while; the sky moves on
            found["trailed"] = trailed
            # Kept for shoot.py's drift assist, which needs to know which way
            # up the camera is.
            (config.DATA / "cache").mkdir(exist_ok=True)
            # With the camera and light path it was made through, so a solve
            # by one camera is never read as another's scale or orientation
            # (last_solve). Read after the frame: opening the camera is what
            # tells the settings which camera is in use.
            camera, focal = config.light_path()
            records.write(LAST_SOLVE, {k: found[k] for k in ("ra", "dec", "rotation", "scale", "cd", "binning") if k in found}
                          | {"camera": camera, "focal_mm": focal, "saved": time.time()}, indent=None)
        return found

    def sync(self, site):
        """Measure the pointing error where the scope is now and store it."""
        offset = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
        ra_handset, dec_handset = self.radec()
        sidereal = true_sidereal(site)
        believed_ha = wrap(sidereal + offset - ra_handset)
        found = self.where_really(sidereal - believed_ha, wrap(dec_handset), radius=40)
        if not found:
            raise Refusal("PLATE_SOLVE_FAILED",
                          f"Could not plate-solve: {getattr(self, 'unsolved', None) or 'cloud, too few stars, or out of focus'}.")
        actual = where(found, site, found["when"])
        error = [wrap(actual[0] - believed_ha), actual[1] - wrap(dec_handset)]
        # Dec axis past 90° means the tube is over the pole, on the west side.
        save_pointing_error(error, west=over_pole(self.axes()[1]))
        print(f"really at RA {found['ra'] / 15:.4f} h, Dec {found['dec']:+.2f}° (J2000); "
              f"the mount was out by {error[0]:+.1f}° in hour angle, {error[1]:+.1f}° in Dec")
        import moved
        if moved.cleared("plate solve"):
            print("The doubt about where the tube points is cleared: the stars say where it is.")

    def measure_miss(self, target, site, settle_until=None):
        """Photograph the sky and return how far the real aim is from the
        target, as (hour angle, Dec) in degrees, or None if it cannot tell."""
        found = self.where_really(target["ra"], target["dec"], settle_until=settle_until)
        if not found:
            return None
        actual = where({"ra": found["ra"], "dec": found["dec"]}, site)
        wanted = where(target, site)
        return wrap(actual[0] - wanted[0]), actual[1] - wanted[1]


def direction(azimuth, altitude, site):
    """(hour angle, declination) in degrees for a compass bearing and height,
    refusing anything near the Sun while it is up."""
    import sky  # noqa: F401
    from astropy import units as u
    from astropy.coordinates import AltAz, HADec, SkyCoord, get_sun
    from astropy.time import Time
    now, here = Time.now(), location(site)
    frame = AltAz(obstime=now, location=here)
    spot = SkyCoord(az=azimuth * u.deg, alt=altitude * u.deg, frame=frame)
    sun = get_sun(now).transform_to(frame)
    if sun.alt.deg > -1 and spot.separation(sun).deg < SUN_DISTANCE:
        raise Refusal("TARGET_NEAR_SUN", f"That is within {SUN_DISTANCE}° of the Sun; not slewing.")
    hadec = spot.transform_to(HADec(obstime=now, location=here))
    return hadec.ha.deg, hadec.dec.deg


def sun_place(site):
    """The Sun's (hour angle, Dec) in degrees while it is up, or None."""
    from astropy.coordinates import AltAz, HADec, get_sun
    from astropy.time import Time
    now, here = Time.now(), location(site)
    sun = get_sun(now)
    if sun.transform_to(AltAz(obstime=now, location=here)).alt.deg <= -1:
        return None
    seen = sun.transform_to(HADec(obstime=now, location=here))
    return seen.ha.deg, seen.dec.deg


def apart(one, other):
    """Degrees between two places given as (hour angle, Dec). A Dec past 90 is over the pole, as the axis counts it."""
    (h1, d1), (h2, d2) = (tuple(map(math.radians, place)) for place in (one, other))
    cosine = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(h1 - h2)
    return math.degrees(math.acos(max(-1.0, min(1.0, cosine))))


def nearest_on_the_way(begin, end, sun):
    """The least distance from the Sun, both axes turning until each has arrived: at one speed, and with either at half the other's."""
    turns = [b - a for a, b in zip(begin, end)]
    near = 180.0
    for speeds in ((1, 1), (1, 0.5), (0.5, 1)):
        steps = int(max(abs(t) / speed for t, speed in zip(turns, speeds))) + 1
        near = min(near, *(apart([a + math.copysign(min(i * speed, abs(t)), t) for a, t, speed in zip(begin, turns, speeds)], sun)
                           for i in range(steps + 1)))
    return near


def refuse_near_sun(hour_angle, dec, site):
    """A GoTo by name is held to the same 40° from the Sun as a point by
    bearing (direction()): Venus by day or a thin Moon at dusk is in the
    catalogue like anything else."""
    import sky  # noqa: F401
    from astropy import units as u
    from astropy.coordinates import AltAz, HADec, SkyCoord, get_sun
    from astropy.time import Time
    now, here = Time.now(), location(site)
    spot = SkyCoord(ha=hour_angle * u.deg, dec=dec * u.deg, frame=HADec(obstime=now, location=here))
    sun = get_sun(now).transform_to(AltAz(obstime=now, location=here))
    if sun.alt.deg > -1 and spot.transform_to(sun.frame).separation(sun).deg < SUN_DISTANCE:
        raise Refusal("TARGET_NEAR_SUN", f"That is within {SUN_DISTANCE}° of the Sun; not slewing.")


STILL = 3.0              # arcsec/s: an axis turning no faster than this reads as still (state)
CREEPING = 60.0          # arcsec/s: the most Dec creeps or is guided at while the mount counts as tracking
STOP_CONFIRM_S = 6.0     # seconds a stopped GoTo may take to slow down before the stop is doubted
NEAR_MERIDIAN = 0.33     # hours from the meridian inside which the handset's choice of side is not to be relied on


def _plan(hour_angle, dec, altitude, label, limit=None):
    """The checks every aimed move must pass, and what the move would involve.
    Raises a Refusal if it must not be made; needs no hardware. `limit` is
    the hour-angle limit for this move: only the clearance test passes one."""
    if motion_locked():
        raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
    limit = max_hour_angle() if limit is None else limit
    if abs(hour_angle) > limit * 15:
        raise Refusal("TARGET_BEYOND_HOUR_ANGLE_LIMIT",
                      f"{label} is {abs(hour_angle) / 15:.2f} h from the meridian, beyond the "
                      f"{limit} h limit; not slewing.")
    west = hour_angle > 0
    # From the plan alone the side the mount is on now is not known: a west
    # target is a swing over the pole only from the east side (18 October
    # 2026: the warning stopped a short move on the west side).
    warnings = ["The tube goes to the west side: it swings over the pole if it is on the east side now."] if west else []
    # The handset chooses the side by its own clock and pointing, which can be
    # a couple of degrees from the truth: on 13 October 2026 a target 0.14 h
    # east of the meridian was reached with the tube swung over the pole.
    if abs(hour_angle) < NEAR_MERIDIAN * 15 and not west:
        warnings = ["This is within 20 minutes of the meridian, where the handset may choose either "
                    "side: the tube may swing over the pole."]
    return {
        "would_move": True, "safe": True,
        "altitude_deg": round(float(altitude), 1), "dec_deg": round(float(dec), 2),
        "hour_angle_hours": round(float(hour_angle) / 15, 3),
        "pier_side": "west" if west else "east",
        "side_note": "west: a swing over the pole if it is on the east side now" if west else "east",
        "warnings": warnings,
    }


def plan_goto(name, site, behind_ok=False):
    """What a GoTo to a catalogue object would do, checked against the limits,
    without moving anything. Behind the house or the tree it is refused
    (2-3 December 2026: Capella, M33, M81 and home, one after another, all
    behind the house): `behind_ok`, a person's --behind, only says it."""
    target = find_target(name)
    plan = check_target(target, site, target["id"])
    hidden = behind(plan["hour_angle_hours"] * 15, plan["dec_deg"], plan["altitude_deg"], site)
    if hidden:
        if not behind_ok:
            raise Refusal("TARGET_BEHIND_SKYLINE", f"{target['id']} is {hidden} Not slewing (--behind to go anyway).")
        plan = dict(plan, warnings=plan.get("warnings", []) + [f"{target['id']} is {hidden}"])
    return dict(plan, target=target["id"], name=target.get("name", ""))


def check_target(target, site, label):
    """The altitude, Sun and hour-angle limits for one place on the sky (a
    catalogue entry, or one moved by an aim-off), as _plan's plan."""
    hour_angle, dec, altitude = where(target, site)
    if altitude < MIN_ALTITUDE:
        raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT", f"{label} is only {altitude:.0f}° up; not slewing.")
    refuse_near_sun(hour_angle, dec, site)
    return _plan(hour_angle, dec, altitude, label)


def behind(hour_angle, dec, altitude, site, az=None):
    """What the settings say stands in front of a place in the sky, as words,
    or None. The house and the tree are noted in [horizon]; a GoTo behind one
    is refused unless a person says --behind, since the note may be rough."""
    if config.DEMO or not config.FILE.exists():
        return None
    import horizon
    lat, ha, d = math.radians(site["latitude"]), math.radians(hour_angle), math.radians(dec)
    if az is None:
        az = math.degrees(math.atan2(-math.cos(d) * math.sin(ha),
                                     math.sin(d) * math.cos(lat) - math.cos(d) * math.cos(ha) * math.sin(lat))) % 360
    top = horizon.in_the_way(config.load().get("horizon", {}), az)
    if altitude <= top:
        return (f"at bearing {az:.0f}°, {altitude:.0f}° up, where the view is noted as blocked "
                f"up to {top:.0f}°: expect no stars there.")
    return None


def not_on_sky(site=None, port=None):
    """Why a frame taken now would not see the sky, as words, or None when
    the tube points at open sky. Reads the mount only, moves nothing. At
    home (the pole, across the house), below the altitude limit, or behind
    the skyline noted in [horizon]; a mount that cannot be read is an
    unknown pointing, said as such. For every frame meant to find stars:
    snap.py, focus.py (3 December 2026: with the owner outside seeing the
    brighter stars, the agent photographed home, found no stars and went to
    take a longer exposure of the same house, the third time in a day)."""
    import moved
    doubt = moved.doubt()
    if doubt:
        # The counts are what is in doubt: the skyline judged from them proves nothing.
        return (f"the mount's counts are in doubt {doubt}. Say where the tube really points, or find it "
                "again: home recorded with the tube there (./ty mount sethome), or ./ty solve then "
                "./ty mount sync on stars.")
    try:
        site = site or (config.example() if config.DEMO else config.load())["site"]
        mount = Mount(port, watch=False)
        if mount.at_home():
            return ("the tube is at home, pointing at the pole across the house. Point it at open sky "
                    "first: ./ty polaralign --clearest names the field furthest from what is in the way, then ./ty mount goto it.")
        ra, dec = mount.true_radec(site)
    except Exception as error:      # noqa: BLE001 - any failure to read is an unknown pointing
        return f"where the tube points is unknown ({getattr(error, 'message', error)}); read ./ty mount status first."
    hour_angle, dec, altitude = where({"ra": ra, "dec": dec}, site)
    if altitude < MIN_ALTITUDE:
        return f"the tube points only {altitude:.0f}° up."
    blocked = behind(hour_angle, dec, altitude, site)
    return f"the tube points {blocked}" if blocked else None


def plan_point(azimuth, altitude, site, clearance_test=False, behind_ok=False):
    """What pointing at a compass bearing and height would do, without moving.
    Behind the measured skyline it is refused, as plan_goto; the skyline
    survey and a landmark, which look at what is in the way, pass
    `behind_ok`. With `clearance_test`, past the hour-angle limit up to
    CLEARANCE_TEST_HOURS, to find with a person watching where the tube
    really meets the tripod, as low as any pointing (3 December 2026, the
    owner: the 20° floor had no reason behind it for a watched move; GoTos,
    plans and runs keep it)."""
    if not 2 <= altitude <= 89:
        raise Refusal("ALTITUDE_OUT_OF_RANGE", "Altitude must be between 2° and 89°.")
    hour_angle, dec = direction(azimuth, altitude, site)
    plan = _plan(hour_angle, dec, altitude, "That", CLEARANCE_TEST_HOURS if clearance_test else None)
    hidden = behind(hour_angle, dec, altitude, site, az=azimuth % 360)
    if hidden:
        if not behind_ok:
            raise Refusal("TARGET_BEHIND_SKYLINE", f"That is {hidden} Not slewing (--behind to go anyway).")
        plan["warnings"] = plan.get("warnings", []) + [f"That is {hidden}"]
    if clearance_test and abs(hour_angle) > max_hour_angle() * 15:
        plan["warnings"] = plan.get("warnings", []) + [
            f"Clearance test: {abs(hour_angle) / 15:.2f} h from the meridian, past the {max_hour_angle():g} h limit."]
    return dict(plan, azimuth_deg=azimuth)


def plan_survey(site, hours=SURVEY_HOURS, dec=SURVEY_DEC, skyline=None, for_home=False, check=False):
    """The hour angles `pointing` would go to, east side first so that the
    tube swings over the pole only once, checked against the limits, the
    Sun and what is known to be in the way. Returns (hours, notes); raises a
    Refusal if fewer than two are left on either side, or, `for_home`, if
    the places left cannot tell where home is (home_leverage). Needs no
    hardware."""
    import polaralign
    spots, notes = [], []
    if len(set(hours)) < len(hours):
        notes.append("Each hour angle is visited once: a place seen again adds nothing to the geometry.")
    for hours_out in sorted(set(hours)):
        altitude, azimuth = polaralign.to_altaz(polaralign.vector(hours_out * 15, dec), site["latitude"])
        _plan(hours_out * 15, dec, altitude, f"Hour angle {hours_out:+g} h")     # the lock and the hour-angle limit
        if altitude > 0:
            direction(azimuth % 360, altitude, site)        # refuses anywhere near the Sun while it is up
        if altitude < MIN_ALTITUDE:
            notes.append(f"Hour angle {hours_out:+g} h is only {altitude:.0f}° up there; left out.")
            continue
        if skyline:
            import horizon
            top = horizon.in_the_way(skyline, azimuth % 360)
            if altitude < top + polaralign.CLEAR:
                notes.append(f"Hour angle {hours_out:+g} h (bearing {azimuth % 360:.0f}°, {altitude:.0f}° up) is "
                             f"behind something that reaches {top:.0f}°; left out.")
                continue
        spots.append(hours_out)
    for name, side in (("east", [h for h in spots if h < 0]), ("west", [h for h in spots if h > 0])):
        if len(side) < 2:
            raise Refusal("INVALID_REQUEST", f"Fewer than two places are left to look at on the {name} side, "
                          "which is too few to say anything: " + " ".join(notes) + " Try another --dec or "
                          "other --hours.")
    if for_home:
        leverage = home_leverage([{"hour_angle_h": h, "side": "east" if h < 0 else "west"} for h in spots], dec,
                                 fixed=check)
        if leverage > HOME_LEVERAGE:
            raise Refusal("INVALID_REQUEST", f"These places cannot tell where home is: a random error of 1° in "
                          f"each plate solve would leave home uncertain by about {leverage:.1f}°, and it needs under "
                          f"{HOME_LEVERAGE:g}°. Spread them further from the meridian, or use more (the eight by "
                          "default).")
        notes.append(f"From these places, a random error of 1° in each plate solve would leave home uncertain "
                     f"by about {leverage:.1f}°.")
    if any(h > 0 for h in spots):
        notes.append("The tube will swing over the pole between the east side and the west, "
                     "and once more first if it starts on the west side.")
    return spots, notes


def pointing_summary(rows, enough=ENOUGH):
    """What a pointing survey showed, for each side of the meridian: the
    average error, how far any one place sits from that average (`spread`),
    and how the error changes with hour angle. One correction for a side is
    enough when its spread is under `enough` degrees."""
    import numpy as np
    sides = {}
    for name in ("east", "west"):
        here = [r for r in rows if r["side"] == name]
        if not here:
            continue
        ha, dec = np.array([r["ha_error_deg"] for r in here]), np.array([r["dec_error_deg"] for r in here])
        hours = np.array([r["hour_angle_h"] for r in here])
        spread = float(max(np.abs(ha - ha.mean()).max(), np.abs(dec - dec.mean()).max()))
        side = {"places": len(here), "ha_error_deg": round(float(ha.mean()), 3),
                "dec_error_deg": round(float(dec.mean()), 3), "spread_deg": round(spread, 3),
                "enough": bool(len(here) >= 2 and spread <= enough)}
        if len(here) >= 3:
            side["ha_error_per_hour"] = round(float(np.polyfit(hours, ha, 1)[0]), 3)
            side["dec_error_per_hour"] = round(float(np.polyfit(hours, dec, 1)[0]), 3)
        sides[name] = side
    judged = [s for s in sides.values() if s["places"] >= 2]
    if not judged:
        verdict = "Too few places solved to say whether one correction for each side is enough."
    elif all(s["enough"] for s in judged):
        verdict = (f"One correction for each side is enough: no place is more than {enough:g}° from its "
                   "side's average. Each side's average has been kept as its pointing error.")
    else:
        worst = max(judged, key=lambda s: s["spread_deg"])
        verdict = (f"One correction for each side is not enough: on one side the error changes by up to "
                   f"{worst['spread_deg']:.2f}° from place to place. Each side's average has been kept, "
                   "which is the best one figure can do; a correction that changes with hour angle would do better.")
    return {"sides": sides, "one_correction_per_side_is_enough": bool(judged and all(s["enough"] for s in judged)),
            "verdict": verdict}


def home_fit(rows, dec):
    """Where the home position really is, from a pointing survey's rows
    ({"hour_angle_h", "side", "ha_error_deg", "dec_error_deg"}) at one
    declination. The handset takes the place it was switched on at for home:
    RA axis 0°, Dec axis 90°. If the mount was really `a` and `e` degrees
    from there, every axis reading is out by that much ever after, and a
    plate solve at a place of hour angle h shows, in degrees,

        hour angle error =  a  +  s c / cos(dec)  -  tan(dec) (p cos h + q sin h)
        Dec error        =  s e               +  p sin h  -  q cos h

    where s is +1 on the east side and -1 on the west, with the tube swung
    over the pole: a Dec axis that reads wrong moves the aim one way on one
    side and the other way on the other. c is the tube not being square to
    the Dec axis, which also changes sides; p and q are what is left of the
    polar axis's error, which changes smoothly with hour angle. Places at
    several hour angles on both sides tell the five apart, by least squares.
    The answer is only as good as `rms_deg`, how far the places sit from it."""
    import numpy as np

    def fit(rows):
        """(the five answers, rms) for some of the rows."""
        model = home_model(rows, dec)
        seen = np.array([v for row in rows for v in (row["ha_error_deg"], row["dec_error_deg"])])
        answer = np.linalg.lstsq(model, seen, rcond=None)[0]
        return answer, float(np.sqrt(np.mean((model @ answer - seen) ** 2)))

    def miss(row, answer):
        """How far one place sits from the account: in hour angle, in Dec, and on the sky."""
        ra, dec_error, cone, p, q = answer
        s, h = (1.0 if row["side"] == "east" else -1.0), math.radians(row.get("measured_ha_h", row["hour_angle_h"]) * 15)
        here = row.get("measured_dec_deg", dec)
        shrink, slope = math.cos(math.radians(here)), math.tan(math.radians(here))
        in_ha = row["ha_error_deg"] - (ra + s * cone / shrink - slope * (p * math.cos(h) + q * math.sin(h)))
        in_dec = row["dec_error_deg"] - (s * dec_error + p * math.sin(h) - q * math.cos(h))
        return {"hour_angle_h": row["hour_angle_h"], "side": row["side"], "ha_deg": round(float(in_ha), 3),
                "dec_deg": round(float(in_dec), 3), "miss_deg": round(float(math.hypot(in_ha * shrink, in_dec)), 3)}

    def enough(rows, limit=HOME_LEVERAGE):
        """Two different places on each side and five in all, laid out so
        that they tell home apart from the rest of the model. A place left
        out in turn needs only that they tell the five apart at all: one
        that leaves them weakly placed shows as sway (17 October 2026's
        seven places, which found home, read 3.1 without their -3 h)."""
        sides = {name: len({r["hour_angle_h"] for r in rows if r["side"] == name}) for name in ("east", "west")}
        leverage = home_leverage(rows, dec)
        return (min(sides.values()) >= 2 and len(rows) >= 5
                and math.isfinite(leverage) and leverage <= limit), sides

    ok, sides = enough(rows)
    if not ok:
        raise Refusal("PLATE_SOLVE_FAILED", f"Too few places solved to find home: {sides['east']} on the east "
                      f"side and {sides['west']} on the west. It needs two on each and five in all, spread so "
                      f"that a random 1° error in each solve would leave home uncertain by under "
                      f"{HOME_LEVERAGE:g}° (these: {home_leverage(rows, dec):.1f}°).")
    answer, rms = fit(rows)
    used, left_out = rows, None
    # One bad place (a solve on the wrong stars, a gust) can spoil an account
    # the rest agree on, and with only a few places the fit bends towards it,
    # so the rms alone may not show it. Try leaving each out in turn; take
    # the best, but only if the others then fit and that one place sits far
    # from what they say. Never more than one.
    def without_each(rows):
        """The fit with each place left out in turn: [(rms, which, answer, the rest)]."""
        trials = []
        for i in range(len(rows)):
            rest = rows[:i] + rows[i + 1:]
            if enough(rest, limit=math.inf)[0]:
                trial, trial_rms = fit(rest)
                trials.append((trial_rms, i, trial, rest))
        return trials

    trials = without_each(rows)
    if trials:
        trial_rms, i, trial, rest = min(trials, key=lambda t: t[0])
        apart = miss(rows[i], trial)
        if trial_rms <= HOME_FITS and apart["miss_deg"] > max(2 * HOME_FITS, 4 * trial_rms):
            answer, rms, used, left_out = trial, trial_rms, rest, apart
    ra, dec_error, cone, p, q = (float(v) for v in answer)
    # Does the answer stand on all the places, or on one? Leave each out and
    # see how far home moves. With too few places to try that, it cannot be
    # told, and the answer is not acted on.
    again = without_each(used)
    sway = (max(max(abs(float(t[2][0]) - ra), abs(float(t[2][1]) - dec_error)) for t in again)
            if len(again) == len(used) else None)
    # The polar part judged the same way (PA-06): how far p and q move with
    # one place left out, and their least-squares uncertainty below.
    polar_sway = (max(math.hypot(float(t[2][3]) - p, float(t[2][4]) - q) for t in again)
                  if len(again) == len(used) else None)
    # How far out home is says nothing about whether the measurement is
    # sound: home is where it is (17 October 2026, 10.7° out by eye). Only
    # the places' agreement decides.
    believable = rms <= HOME_FITS and sway is not None and sway <= HOME_SWAY
    # How sure the two home errors are: the places' scatter about the fit
    # carried through their geometry (the usual least-squares figure).
    # With no figures to spare it cannot be said.
    model, spare = home_model(used, dec), 2 * len(used) - 5
    sigma = (np.sqrt(np.diag(np.linalg.inv(model.T @ model)))[:2] * rms * math.sqrt(2 * len(used) / spare)
             if spare > 0 else None)
    return {"ra_home_error_deg": round(ra, 3), "dec_home_error_deg": round(dec_error, 3),
            "ra_home_sigma_deg": None if sigma is None else round(float(sigma[0]), 3),
            "dec_home_sigma_deg": None if sigma is None else round(float(sigma[1]), 3),
            "leverage": round(home_leverage(used, dec), 2),
            "tube_not_square_deg": round(cone, 3), "polar_error_left_deg": round(math.hypot(p, q), 3),
            "polar_p_deg": round(p, 4), "polar_q_deg": round(q, 4),
            "polar_sigma_deg": None if spare <= 0 else round(float(np.hypot(*(
                np.sqrt(np.diag(np.linalg.inv(model.T @ model)))[3:5] * rms * math.sqrt(2 * len(used) / spare)))), 3),
            "polar_sway_deg": None if polar_sway is None else round(polar_sway, 3),
            "rms_deg": round(rms, 3), "sway_deg": None if sway is None else round(sway, 3),
            "places": len(used), "fits": bool(believable),
            "why_not": None if believable else (
                f"the places sit {rms:.2f}° from it, and it needs {HOME_FITS:g}°" if rms > HOME_FITS else
                "too few places to check it by leaving each out" if sway is None else
                f"leaving one place out moves it {sway:.2f}°, and it needs {HOME_SWAY:g}°"),
            # An rms can hide one bad place among good ones: each place's own miss, for looking at.
            "residuals": [miss(row, answer) for row in used], "left_out": left_out}


def narrowband_in_path():
    """The filter in the light path when it is not in L's parfocal set (Ha,
    SII, OIII), as the wheel confirms it; None otherwise, with no wheel, or
    when it cannot be read. Never raises."""
    try:
        import filters
        if not filters.wheel_in_train():
            return None
        import sxwheel
        here = sxwheel.confirmed()
        if not here:
            return None
        name = here[1]
        return name if name not in filters.sets()[0] else None
    except (Exception, Refusal) as problem:
        print(f"  (the filter in the light path not read: {problem})", flush=True)
        return None


def unsolved_why(image, binned=1):
    """What a picture that did not solve shows, in words: no stars, stars out
    of focus (against the usual best), or sharp stars (then the hint or too
    few). None when it cannot be judged; never raises."""
    try:
        import numpy as np
        import focus
        hfr, stars = focus.measure_stars(np.asarray(image, dtype=np.float32))
        if not stars:
            return "no stars in the picture: cloud, or something in the way"
        if hfr is None:
            return "one star only: thin cloud or haze, or a sparse field"
        usual = focus.usual_best() / (focus.arcsec_per_pixel() * binned)
        if hfr > 3 * usual:
            return (f"the stars are out of focus ({stars} stars, HFR {hfr:.1f} px against a usual {usual:.1f}): "
                    "focus first, ./ty focus --auto")
        return f"{stars} stars in focus (HFR {hfr:.1f} px): too few, or the hint too far out"
    except Exception:    # noqa: BLE001 - a reason not found must not hide the refusal
        return None


def solve_frame(cam, exposure):
    """One plate-solve frame: binned (camera.PROFILES["solve"]) on a mono
    camera, a quarter of the data down the lead, and the camera put back on
    the full sensor afterwards whatever happens, as every other script
    expects to find it (the keeper's camera included). A colour camera is
    not binned: its pattern would be mixed. Returns (frame, binning used,
    seconds spent switching), the switching kept apart so the night shows
    whether binning pays for itself."""
    from camerainfo import PROFILES
    mono = getattr(cam, "mono", False) or config.DEMO
    # Judged here, not in the camera's process: a keeper started with
    # another setting would otherwise bin all the same.
    if not mono or PROFILES["solve"] == 1:
        return cam.frame(exposure)[0], 1, 0.0
    began = time.monotonic()
    try:
        binned = cam.use("solve")
    except Exception as failed:      # noqa: BLE001 - an older keeper without the profile: unbinned, as before
        print(f"{time.strftime('%H:%M:%S')} plate solve: not binned ({failed})", flush=True)
        return cam.frame(exposure)[0], 1, 0.0
    switching = time.monotonic() - began
    try:
        mosaic = cam.frame(exposure)[0]
    finally:
        if binned > 1:
            began = time.monotonic()
            cam.use("imaging")
            switching += time.monotonic() - began
    return mosaic, binned, switching


def still_swinging(lum):
    """Whether a picture's stars are trailed: the tube still moving from a
    slew. The middle 1024 pixels square only, to keep it quick; the median
    roundness of its brightest stars (1 round, falling as they trail).
    With too few stars to judge (cloud, a sparse field) it is taken as
    settled: the solve says whether the picture is any use."""
    import stacking
    h, w = lum.shape
    middle = lum[max(0, h // 2 - 512):h // 2 + 512, max(0, w // 2 - 512):w // 2 + 512]
    import numpy as np
    stars = stacking.find_stars(middle, limit=30)
    return len(stars) >= SETTLE_STARS and float(np.median(stars[:, 4])) < SETTLED_ROUND


def home_model(rows, dec):
    """home_fit()'s equations for these places, two rows each: what each of
    the five unknowns does to the hour-angle error and to the Dec error."""
    import numpy as np
    shrink, slope = math.cos(math.radians(dec)), math.tan(math.radians(dec))
    model = []
    for row in rows:
        s = 1.0 if row["side"] == "east" else -1.0
        # Where the place really was, by its plate solve, when kept: the
        # survey's aims are put right by the pointing error, so the planned
        # hour angle and Dec can be degrees from where the tube stood (PA-07).
        h = math.radians(row.get("measured_ha_h", row["hour_angle_h"]) * 15)
        here = row.get("measured_dec_deg", dec)
        shrink, slope = math.cos(math.radians(here)), math.tan(math.radians(here))
        model.append([1, 0, s / shrink, -slope * math.cos(h), -slope * math.sin(h)])
        model.append([0, s, 0, math.sin(h), -math.cos(h)])
    return np.array(model)


def home_leverage(rows, dec, fixed=False):
    """How uncertain the home found from these places would be (the larger
    of the two axes) if each plate solve had a random, independent error of
    1°: their geometry alone, before anything is measured. A figure for
    conditioning, not a bound: an error shared by every solve (the camera's
    angle, flexure, a wrong axis reading) is not in it. Infinite when the
    places cannot tell the unknowns apart at all, as six places at two hour
    angles cannot. `fixed`: only the two home errors are unknown, the rest
    taken from an earlier fit (check_home)."""
    import numpy as np
    if not rows:                # a whole survey under cloud: no places, so no leverage
        return math.inf
    model = home_model(rows, dec)[:, :2] if fixed else home_model(rows, dec)
    unknowns = model.shape[1]
    if len(model) < unknowns or np.linalg.matrix_rank(model) < unknowns:
        return math.inf
    return float(np.sqrt(np.diag(np.linalg.inv(model.T @ model)))[:2].max())


def home_check(rows, dec, geometry):
    """The two home errors from places measured after a new home, with the
    tube's squareness and the polar axis held at what `geometry` (an
    accepted home_fit) found; how far the places sit from that account; and
    a verdict. Agreement is judged as home_fit judges it (HOME_FITS)."""
    import numpy as np
    sides = {name: len({r["hour_angle_h"] for r in rows if r["side"] == name}) for name in ("east", "west")}
    if min(sides.values()) < 2 or not math.isfinite(home_leverage(rows, dec, fixed=True)):
        raise Refusal("PLATE_SOLVE_FAILED", f"Too few places solved to check home: {sides['east']} on the east "
                      f"side and {sides['west']} on the west. It needs two on each.")
    model = home_model(rows, dec)
    seen = np.array([v for row in rows for v in (row["ha_error_deg"], row["dec_error_deg"])])
    seen = seen - model[:, 2:] @ np.array([geometry["tube_not_square_deg"], geometry["polar_p_deg"],
                                           geometry["polar_q_deg"]])
    answer = np.linalg.lstsq(model[:, :2], seen, rcond=None)[0]
    rms = float(np.sqrt(np.mean((model[:, :2] @ answer - seen) ** 2)))
    ra, dec_error = (float(v) for v in answer)
    agrees, right = rms <= HOME_FITS, max(abs(ra), abs(dec_error)) <= HOME_RIGHT
    verdict = ("The places do not agree with the earlier account of the tube and the polar axis (the bolts "
               f"turned since, or a bad solve): {rms:.2f}° where it needs {HOME_FITS:g}°. Nothing is settled; "
               "run ./ty mount findhome." if not agrees else
               f"Home is right, within the {HOME_RIGHT:g}° aimed for." if right else
               f"Home is still more than {HOME_RIGHT:g}° out. Run ./ty mount findhome for a full measurement "
               "before moving it again.")
    return {"ra_home_error_deg": round(ra, 3), "dec_home_error_deg": round(dec_error, 3), "rms_deg": round(rms, 3),
            "places": len(rows), "agrees": agrees, "home_right": bool(agrees and right), "verdict": verdict}


def load_geometry(dec):
    """The last accepted findhome's tube and polar axis, for check_home, or a
    refusal: none, from another declination, from a different link, or
    older than a night's session."""
    try:
        geometry = json.loads(GEOMETRY_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise Refusal("INVALID_REQUEST", "No accepted findhome to check against (a polar alignment since sets it "
                      "aside, as the bolts may have turned). Run ./ty mount findhome.")
    if time.time() - geometry["saved"] > GEOMETRY_FRESH or geometry["dec_deg"] != dec \
            or geometry["link"] != home_reference()[0]:
        raise Refusal("INVALID_REQUEST", f"The last accepted findhome is more than {GEOMETRY_FRESH // 3600} hours "
                      f"old, at another declination (it was at {geometry['dec_deg']:+g}°), or on another link. "
                      "Run ./ty mount findhome.")
    return geometry


def forget_home_measurement():
    """The polar axis may just have been turned: a home measured before is
    of a mount that may no longer stand that way, so it is set aside, and
    so is the account `findhome --check` would use."""
    for gone in (HOME_FILE, GEOMETRY_FILE):
        if gone.exists():
            gone.replace(gone.with_name(gone.stem + ".previous.json"))


def home_target(found):
    """The axis readings where a home measurement puts home."""
    return {"ra_axis_deg": round(wrap(HOME_RA_AXIS - found["ra_home_error_deg"]), 3),
            "dec_axis_deg": round(HOME_DEC_AXIS - found["dec_home_error_deg"], 3)}


def kept_home_rows(reference, dec):
    """The places an unfinished findhome solved, if home, the declination
    and the deployment are as they were: else none."""
    try:
        kept = json.loads(HOME_PARTIAL.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    import readiness
    if kept.get("reference") != reference or kept.get("dec_deg") != dec \
            or float(kept.get("saved") or 0) < readiness.since("home", time.time())[0]:
        return []
    return kept.get("rows") or []


def home_reference():
    """(the link, the motor counts home is recorded at) as they are now,
    from the files alone. A handset keeps its home to itself (None): only
    its clock being set again says it was restarted. Without one, home is
    the counts direct.py recorded, which a sethome, a truehome or the board
    switched off and on changes."""
    import os
    board = os.environ.get("TY_DEMO_BOARD") if config.DEMO else None
    if not board and (config.DEMO or mount_settings().get("link", "handset") == "handset"):
        return "handset", None
    import direct
    state = filepaths.DEMO_DIRECT_MOUNT if config.DEMO else direct.STATE_FILE
    try:
        return "direct", json.loads(state.read_text(encoding="utf-8")).get("home")
    except (OSError, ValueError):
        return "direct", None


def keep_pointing(survey):
    """Keep each side's average error from a pointing survey as that side's pointing error."""
    for name, side in survey["sides"].items():
        save_pointing_error([side["ha_error_deg"], side["dec_error_deg"]], west=name == "west")


def forget_pointing():
    """Home has just been recorded somewhere else (direct.py): every axis
    reading has moved by the difference, and a pointing error or home
    measured against the old one would be added to a home already moved. A
    findhome broken off before it goes too: EQMod counts home the same
    wherever it is set, so its places would be taken for the new home's."""
    for gone in (POINTING_FILE, HOME_FILE, HOME_PARTIAL):
        gone.unlink(missing_ok=True)


def plan_true_home():
    """What `truehome` would do, from the home measurement in hand. Raises a
    Refusal if there is none, if it was made before the handset was last set
    up or more than two hours ago, or if its model did not fit: a move is
    only ever made on a measurement from this session. Needs no hardware."""
    if motion_locked():
        raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
    try:
        found = json.loads(HOME_FILE.read_text(encoding="utf-8"))
        since = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["saved"]
    except (OSError, ValueError, KeyError):
        raise Refusal("INVALID_REQUEST", "Home has not been measured this session. Run ./ty mount findhome first.")
    age = time.time() - found["saved"]
    if found["saved"] < since or age > HOME_FRESH:
        raise Refusal("INVALID_REQUEST", "The home measurement is from before the handset was last set up, or "
                      "more than two hours old. Run ./ty mount findhome again; nothing is moved on an old one.")
    # Home as it was recorded when this was measured, or it measured a home
    # that is no longer there. A handset's own restart cannot be seen from
    # here: settime after switching it on is what says so.
    if [found.get("link"), found.get("home_counts")] != list(home_reference()):
        raise Refusal("INVALID_REQUEST", "Home has been recorded again, or the link changed, since this was "
                      "measured (a sethome, a truehome, or the motor board switched off and on). Run "
                      "./ty mount findhome again; nothing is moved on an old one.")
    if not found.get("rows"):
        raise Refusal("INVALID_REQUEST", "The home measurement has no places to check it by. Run "
                      "./ty mount findhome again.")
    # Judged again from its own places, so a measurement is held to the rules
    # as they are now, and the move is made to what that judgement found.
    refit = home_fit(found["rows"], found["dec_deg"])
    if not refit["fits"]:
        raise Refusal("INVALID_REQUEST", f"The last home measurement is not acted on: "
                      f"{refit.get('why_not') or 'it did not fit'}. Run ./ty mount findhome again.")
    goes, kept = home_target(refit), found.get("goes_to")
    changed = (max(abs(wrap(goes["ra_axis_deg"] - kept["ra_axis_deg"])),
                   abs(goes["dec_axis_deg"] - kept["dec_axis_deg"])) if kept else 0.0)
    found = dict(found, ra_home_error_deg=refit["ra_home_error_deg"], dec_home_error_deg=refit["dec_home_error_deg"])
    return {"would_move": True, "safe": True, "ra_axis_deg": goes["ra_axis_deg"], "dec_axis_deg": goes["dec_axis_deg"],
            "measured_minutes_ago": round(age / 60),
            "warnings": [f"Goes home by the axis readouts, then {abs(found['dec_home_error_deg']):.2f}° on the Dec "
                         f"axis and {abs(found['ra_home_error_deg']):.2f}° on the RA axis, to where home was "
                         "measured to be, and holds there with tracking off. If the tube is on the west side "
                         "it comes back over the pole on the way, as for ./ty mount home. Without a handset "
                         "(the Wi-Fi adapter or EQDIR) it is then recorded as home, as ./ty mount sethome does.",
                         "The readings are the motors' own, so the gears' slack (a few arcminutes) is not in "
                         "them; findhome after the restart shows what is left."]
            + ([f"Worked out again from its places, home is {changed:.2f}° from where it was kept when "
                "measured: the fit has changed since. The new answer is the one used."] if changed > 0.01 else [])}


def use_demo_cache():
    """Keep the simulated mount's measurements apart from the real one's, and
    what it is doing and aimed at too: on 1 December 2026 a pretend GoTo became
    the live stream's target."""
    global CLOCK_FILE, POINTING_FILE, DRIFT_FILE
    from broadcast import director
    apart = config.DATA / "cache" / "demo"
    activity.FILE = apart / "activity.json"         # its other two files are kept beside it
    director.TARGET_FILE = apart / "target.json"
    CLOCK_FILE = config.DATA / "cache" / "demo_handset_clock.json"
    POINTING_FILE = config.DATA / "cache" / "demo_pointing.json"
    DRIFT_FILE = config.DATA / "cache" / "demo_drift_model.json"


def load_pointing_error(west):
    """(hour angle, Dec) error in degrees from the last plate solve, if it was
    measured since the handset's clock was. `west` says which side of the
    meridian the target is on. Each side keeps what was last measured on it.
    A side not yet measured borrows the other's with Dec reversed: the error
    comes mostly from the home position being set by eye, and a Dec-axis
    offset reverses when the tube swings over the pole. That is only a first
    guess. On 6 October 2026, with the polar axis 0.2° from the pole, the
    real mount was 5.8° out in Dec on the east side and 0.2° on the west,
    and every first GoTo across the meridian missed by 6°."""
    if POINTING_FILE.exists() and CLOCK_FILE.exists():
        saved = json.loads(POINTING_FILE.read_text(encoding="utf-8"))
        since = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["saved"]
        if saved.get("link", "native") != _pointing_link():
            return [0.0, 0.0]       # measured through the other backend
        here = saved.get("sides", {}).get(side_name(west))
        if here and here["saved"] > since:
            return list(here["error_deg"])
        if saved["saved"] > since:
            ha, dec = saved["error_deg"]
            return [ha, dec if saved["west"] == west else -dec]
    return [0.0, 0.0]


def pointing_measured(west):
    """Whether this side's pointing error was plate-solved on this side since
    the handset's clock was set, not borrowed from the other side's."""
    if not (POINTING_FILE.exists() and CLOCK_FILE.exists()):
        return False
    saved = json.loads(POINTING_FILE.read_text(encoding="utf-8"))
    since = json.loads(CLOCK_FILE.read_text(encoding="utf-8"))["saved"]
    here = saved.get("sides", {}).get(side_name(west))
    return bool(here) and here["saved"] > since and saved.get("link", "native") == _pointing_link()


def over_pole(dec_axis):
    """Whether the tube is swung over the pole (the west side), from the Dec
    axis: past 90° and short of 270°. The axis reads round to 360°, so a
    target south of the equator on the east side reads, say, 357°, which is
    not over the pole (3 November 2026: M2 at Dec -1° read as the west side,
    and its GoTo took the other side's correction)."""
    return 90 < dec_axis % 360 < 270


def side_name(west):
    return "west" if west else "east"


def save_pointing_error(error, west):
    """Keep the error for this side, and leave the other side's as it was."""
    sides = {}
    if POINTING_FILE.exists():
        kept = json.loads(POINTING_FILE.read_text(encoding="utf-8"))
        # The other backend's sides are dropped, never relabelled as this one's.
        if kept.get("link", "native") == _pointing_link():
            sides = kept.get("sides", {})
    now = time.time()
    sides[side_name(west)] = {"error_deg": list(error), "saved": now}
    # The newest is also kept at the top, as it always was.
    # Which link measured it: EQMod counts Dec from another zero than the
    # native links, so an error measured on one is not used on the other.
    records.write(POINTING_FILE, {"error_deg": list(error), "west": bool(west), "saved": now, "sides": sides,
                                  "link": _pointing_link()}, indent=None)


def _pointing_link():
    return "indi" if mount_settings().get("link") == "indi" else "native"


def where(target, site, when=None):
    """(hour angle, declination, altitude) in degrees, now or at the astropy
    Time `when`, as seen from the site with precession applied."""
    import sky  # noqa: F401
    from astropy import units as u
    from astropy.coordinates import AltAz, HADec, SkyCoord
    from astropy.time import Time
    now, here = when or Time.now(), location(site)
    coord = SkyCoord(ra=target["ra"] * u.deg, dec=target["dec"] * u.deg)
    hadec = coord.transform_to(HADec(obstime=now, location=here))
    altitude = coord.transform_to(AltAz(obstime=now, location=here)).alt.deg
    return hadec.ha.deg, hadec.dec.deg, altitude


def encode(degrees):
    return f"{int(round(degrees % 360 / 360 * 2**32)) & 0xFFFFFF00:08X}"


def snapshot(mount):
    """Where the mount is and what it is doing, as plain data."""
    ra, dec = mount.radec()
    ra_axis, dec_axis = mount.axes()
    return {"state": mount.state(), "at_home": mount.at_home(),
            "ra_hours": round(ra / 15, 4), "dec_deg": round(wrap(dec), 3),
            "ra_axis_deg": round(ra_axis, 2), "dec_axis_deg": round(dec_axis, 2),
            "pier_side": "west" if over_pole(dec_axis) else "east",
            "motion_locked": bool(motion_locked())}


def report(mount):
    now = snapshot(mount)
    state = "at home" if now["at_home"] else now["state"]
    print(f"{state}: RA {now['ra_hours']:.4f} h, Dec {now['dec_deg']:+.2f}°  "
          f"(axes: RA {now['ra_axis_deg']:.2f}°, Dec {now['dec_axis_deg']:.2f}°)")
    return now


def main():
    # Each line out as it is printed, so a log being tailed (a run left in
    # the background) shows progress, not nothing until the end
    # (18 November 2026: a guiding calibration's log stayed empty for 5 min).
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["status", "settime", "nudge", "zenith", "home", "stop", "goto", "point",
                                       "sync", "confirm", "drift", "compensate", "pointing",
                                       "findhome", "truehome",
                                       "sethome", "directions", "dectest", "jog", "link"])
    ap.add_argument("target", nargs="*",
                    help="object for goto (e.g. M81), or bearing and height for point")
    ap.add_argument("--port", help="serial port (default: found by the adapter name "
                                   "in config.toml)")
    ap.add_argument("--no-watch", action="store_true", help="skip the webcam pictures")
    ap.add_argument("--solve", action="store_true",
                    help="with goto: plate-solve and correct until centred")
    ap.add_argument("--demo", action="store_true",
                    help="use a simulated mount at the example site; nothing moves")
    ap.add_argument("--json", action="store_true",
                    help="answer in JSON on stdout (see schemas/)")
    ap.add_argument("--dry-run", action="store_true",
                    help="check the move against the limits and say what it would do; "
                         "nothing moves and no hardware is needed")
    ap.add_argument("--hours", type=float, nargs="+", default=list(SURVEY_HOURS), metavar="H",
                    help="with pointing and findhome: the hour angles to visit, in hours from the meridian (east is negative)")
    ap.add_argument("--dec", type=float, default=SURVEY_DEC, help="with pointing: the declination to visit them at")
    ap.add_argument("--check", action="store_true",
                    help="with findhome: after truehome, check home from four places, the tube and the polar "
                         "axis taken from the last accepted findhome; nothing is kept for truehome")
    ap.add_argument("--aim-off", type=float, nargs=2, default=[0.0, 0.0], metavar=("EAST", "NORTH"),
                    help="with goto: aim this many arcminutes east and north of the object, to centre "
                         "one plate solving cannot, such as the Moon (west and south are negative)")
    ap.add_argument("--record", metavar="FOLDER",
                    help="keep each plate-solve frame and message there, for replay.py to animate "
                         "(findhome keeps its own under cache/findhome/ unasked)")
    ap.add_argument("--rate", type=float, choices=SLACK_TEST_RATES, metavar="ARCSEC_S",
                    help="with dectest: the Dec motor's rate for each pulse, one of "
                         + ", ".join(f"{r:g}" for r in SLACK_TEST_RATES) + " (default 7.5, the guide rate)")
    ap.add_argument("--minus-first", action="store_true",
                    help="with dectest --rate: the minus leg first, so the reversal measured is into plus")
    ap.add_argument("--pulses", type=int, default=12, choices=range(4, 61), metavar="N",
                    help="with dectest: Dec pulses each way, 4 to 60 (12); each is about 11\"")
    ap.add_argument("--changed", metavar="WHY",
                    help="with dectest: the Dec drive was worked on; moves nothing, earlier tests stop counting")
    ap.add_argument("--counts", action="store_true",
                    help="with dectest: seven longer Dec moves instead, the motor board's own count and a plate "
                         "solve round each (at most half a degree or so)")
    ap.add_argument("--gears", action="store_true",
                    help="with dectest: no camera, Dec 20 s each way at 30\"/s three times, to film the gears")
    ap.add_argument("--film", metavar="PATTERN",
                    help="with dectest: Dec at a fixed speed once for each + or - (e.g. ++-+--+), resting "
                         "between, every order and axis reading logged, for gearcam.py to film")
    ap.add_argument("--film-log", metavar="FILE", help="with --film: where the orders go (JSON lines)")
    ap.add_argument("--film-speed", type=int, default=3, help="with --film: handset speed 1-4 (3)")
    ap.add_argument("--film-seconds", type=float, default=8.0, help="with --film: seconds of each run (8)")
    ap.add_argument("--behind", action="store_true",
                    help="with goto or point: go even where the skyline says the house or a tree is in the way")
    ap.add_argument("--one-way", action="store_true",
                    help="with jog: stay where the step ends instead of coming back, to step through a "
                    "stretch of the axis (not from home)")
    ap.add_argument("--clearance-test", action="store_true",
                    help=f"with point: go past the hour-angle limit, up to {CLEARANCE_TEST_HOURS:g} h, "
                         "to find with someone watching where the tube meets the tripod")
    args = ap.parse_args()
    if args.command == "dectest" and args.changed:
        # Nothing moves: the guider stops using the Dec tests made before now.
        dec_changed(args.changed)
        print(f"Dec drive marked changed ({args.changed}): earlier Dec tests are no longer used; "
              "run ./ty mount dectest --pulses 60 on a star to measure it again.")
        return
    if args.command == "link":
        sys.exit(link(args.target[0] if args.target else None))
    if args.clearance_test and args.command != "point":
        ap.error("--clearance-test goes with point only")
    stop_on_termination()

    args.demo = args.demo or config.DEMO
    if args.demo and not config.DEMO:
        if args.command in ("sync", "confirm", "drift", "compensate", "pointing", "findhome", "dectest") and not args.dry_run \
                and not (args.counts or args.gears or args.film):
            ap.error(f"{args.command} needs the real camera; there is no demo of it")
        if args.command in ("sethome", "directions"):
            ap.error(f"{args.command} is for a real mount reached without its handset")
        use_demo_cache()
        site = config.example()["site"]
    elif args.command in ("stop", "status") and not own_site_set():
        # Stop must work whatever state config.toml is in (missing, broken,
        # the example's); neither command needs to know where it is.
        site = config.example()["site"]
    else:
        site = config.load()["site"]
    if args.command == "goto" and not args.target:
        ap.error("goto needs a target, e.g. goto M81")
    if any(args.aim_off) and (args.command != "goto" or args.solve):
        ap.error("--aim-off goes with goto, without --solve, which centres the object itself")
    if args.command == "point" and len(args.target) != 2:
        ap.error("point needs a bearing and a height, e.g. point 225 10")

    if args.dry_run:
        sys.exit(dry_run(args, site))
    if args.json:
        from contextlib import redirect_stdout
        # The progress messages people read go to stderr, so stdout holds
        # exactly one JSON document.
        with redirect_stdout(sys.stderr):
            result = answer(f"mount.{args.command}", lambda: act(args, site))
        sys.exit(emit(result))
    act(args, site)


def dry_run(args, site):
    """Say what a command would do, as JSON or a sentence. Returns an exit code."""
    def plan():
        if args.command not in ("status", "stop") and not args.demo:
            refuse_example_site(site)
        if args.command == "goto":
            found = plan_goto(" ".join(args.target), site, args.behind)
            if any(args.aim_off):
                # The altitude, hour angle and side of the place aimed at,
                # which near the meridian can be the other side's.
                moved = offset_target(find_target(" ".join(args.target)), *args.aim_off)
                aimed = check_target(moved, site, f"{found['target']} aimed {args.aim_off[0]:+.0f}' east, "
                                                  f"{args.aim_off[1]:+.0f}' north")
                found = dict(found, **aimed, aim_off_arcmin=list(args.aim_off))
            return found
        if args.command == "point":
            return plan_point(float(args.target[0]), float(args.target[1]), site, args.clearance_test, args.behind)
        if args.command in ("status", "sync", "confirm", "drift", "stop"):
            return {"would_move": False, "safe": True, "warnings": []}
        if args.command == "settime":
            return {"would_move": False, "safe": True,
                    "warnings": ["Sets the handset's date, time and position from this computer. The handset "
                                 "must be at its main menu. Nothing moves.",
                                 nudge_step(config.example() if args.demo else None)]}
        if args.command == "truehome":
            return plan_true_home()
        if args.command == "findhome" and args.check:
            geometry = load_geometry(args.dec)
            hours = CHECK_HOURS if tuple(args.hours) == SURVEY_HOURS else args.hours
            spots, notes = plan_survey(site, hours, args.dec, config.load().get("horizon") if not args.demo else None,
                                       for_home=True, check=True)
            return {"would_move": True, "safe": True, "hour_angles_h": spots, "dec_deg": args.dec,
                    "warnings": [f"Slews to {len(spots)} places at Dec {args.dec:+g}°, plate-solving at each, and "
                                 "finds the two home errors with the tube and the polar axis as the findhome of "
                                 f"{time.strftime('%H:%M', time.localtime(geometry['saved']))} found them."] + notes}
        if args.command in ("pointing", "findhome"):
            spots, notes = plan_survey(site, args.hours, args.dec, config.load().get("horizon") if not args.demo else None,
                                       for_home=args.command == "findhome")
            return {"would_move": True, "safe": True, "hour_angles_h": spots, "dec_deg": args.dec,
                    "warnings": [f"Slews to {len(spots)} places at Dec {args.dec:+g}°, plate-solving at each."] + notes}
        if args.command == "sethome":
            return {"would_move": False, "safe": True,
                    "warnings": ["Records where the motors are now as the home position. Only "
                                 "right if the mount really is at home."]}
        if motion_locked():
            raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
        if args.command == "jog":
            jog_args(args.target)    # a malformed jog is refused here, not only when it runs
        notes = {"nudge": f"From home, tips the tube {NUDGE:g}° away from the pole on the Dec axis, holds "
                          "three seconds and brings it back. The counterweight bar does not move.",
                 "jog": "One axis a few degrees and back, the other axis left still; the limits are "
                        "checked against the mount's live position when it runs.",
                 "home": "Returns to the home position, by the axis readouts.",
                 "zenith": "Goes home if not there, then slews to straight up.",
                 "compensate": "Slews about 25° twice on the side of the meridian it is on, "
                               "then returns.",
                 "directions": "Tips the tube 5° from home on the Dec axis, asks which way it "
                               "went, and puts it back. Someone must be watching the mount.",
                 "dectest": "Dec 10 arcminutes one way and back, three times, 5 s between; no camera."
                            if args.gears else "Dec about 31 arcminutes one way in five moves, then 15 back, the board's count and a "
                            "plate solve round each." if args.counts else f"Stays where it is: two plate solves 30 s apart for the Dec drift, then "
                            f"{args.pulses} Dec pulses at {args.rate or 7.5:g}\"/s "
                            f"{'minus then plus' if getattr(args, 'minus_first', False) else 'plus then minus'} "
                            f"(about {SLACK_TEST_STEP if args.rate and args.rate != 7.5 else 11.2:g}\" each, "
                            f"{args.pulses * (SLACK_TEST_STEP if args.rate and args.rate != 7.5 else 11.2) / 60:.1f} "
                            "arcminutes at most), a main-camera plate solve after each."}
        return {"would_move": True, "safe": True, "warnings": [notes[args.command]]}

    result = answer(f"mount.{args.command}.dry_run", plan)
    if result["ok"]:
        result["warnings"] = result["data"].pop("warnings", [])
        result["data"].pop("side_note", None)
    if args.json:
        return emit(result)
    if not result["ok"]:
        print(f"Would refuse: {result['errors'][0]['message']}")
        return 1
    data = result["data"]
    if "altitude_deg" in data:
        print(f"Would slew to altitude {data['altitude_deg']:.0f}°, hour angle "
              f"{data['hour_angle_hours']:+.2f} h, on the {data['pier_side']} side.")
    else:
        print("Would move the mount." if data["would_move"] else "Would not move the mount.")
    for warning in result["warnings"]:
        print(f"Note: {warning}")
    return 0


def nudge_step(cfg=None):
    """What the setup routine does after settime: the motor check (the nudge),
    or straight on to focus when it is turned off ([mount] nudge_check)."""
    if (cfg or config.hardware())["mount"].get("nudge_check", True):
        return "Next in the setup routine: the motor check, ./ty mount nudge, with someone watching."
    return ("The motor check (the nudge) is off in the settings ([mount] nudge_check): after asking where "
            "it is clear, go straight to focus.")


def is_example_site(site):
    example = config.example()["site"]
    return (site["latitude"], site["longitude"]) == (example["latitude"], example["longitude"])


def own_site_set():
    """Whether config.toml has a location of its own: there, readable, and not
    the example's. Never raises: stop and status must work without one."""
    try:
        return config.FILE.exists() and not is_example_site(config.load()["site"])
    except (Exception, SystemExit):      # noqa: BLE001 - an unreadable file (or a bad spot name) is no site, not a crash
        return False


LINK_OVERRIDE = None    # set only by stop_by_any_link, for the one stop it sends
SERVING_ADDRESS = None  # indimount serve's own server, for that stop


def mount_settings():
    """[mount] from config.toml, or the example's when the file cannot be read:
    stop must reach the mount whatever state the file is in, and with no site
    of its own may_move refuses everything else."""
    try:
        found = dict(config.hardware()["mount"])
    except Exception:      # noqa: BLE001 - a broken file must not stop a stop
        found = dict(config.example()["mount"])
    if LINK_OVERRIDE:
        found["link"] = LINK_OVERRIDE
        if LINK_OVERRIDE == "indi" and SERVING_ADDRESS:
            found["indi_address"] = SERVING_ADDRESS
    return found


def eqmod_serving():
    """The INDI port of a running `indimount.py serve` (EQMod, which then owns
    the EQDIR lead), or None. Never any INDI server merely answering (Ekos, a
    simulator, another computer's mount)."""
    try:
        serving = json.loads((config.DATA / "cache" / "indimount-serving.json").read_text(encoding="utf-8"))
        # That process, and still the serve that wrote the mark (a reused
        # process number is not it); its own server's port, not the setting.
        words = _command_of(serving.get("pid"))
        if host.alive(serving.get("pid")) and words is not None and words == serving.get("argv") \
                and "serve" in words:
            return int(serving["port"])
    except (OSError, ValueError, AttributeError):
        pass
    return None


def stop_by_any_link(port=None, say=print):
    """Stop through the configured link, and if it cannot be opened, through
    each other link this rig has used (the handset lead, the Wi-Fi adapter):
    a stop must reach the mount whichever way it can be reached (5 December
    2026: the adapter dropped while the handset lead was in). Only a stop is
    ever sent this way; the configured link is not changed."""
    global LINK_OVERRIDE, SERVING_ADDRESS
    first = mount_settings().get("link", "handset")
    tried = []
    # The command holding the mount keeps its port open (the EQDIR lead is
    # opened exclusive), so this stop could not reach the motors while it ran
    # (12 December 2026, 18:07: a stop during home failed). It is told to stop
    # first: SIGTERM is its Ctrl+C (stop_on_termination), and its own
    # `except BaseException: scope.stop()` stops the motors on the way out.
    held = owner()
    if held and held.get("pid") not in (os.getpid(), None):
        try:
            os.kill(int(held["pid"]), signal.SIGTERM)
            say(f"told the command holding the mount (pid {held['pid']}) to stop")
            for _ in range(30):
                if not host.alive(held["pid"]):
                    break
                time.sleep(0.1)
        except (OSError, ValueError) as problem:
            tried.append(f"pid {held.get('pid')}: {problem}")
    ways = [first] + [x for x in ("handset", "wifi") if x != first]
    if first == "nina":         # it has the mount's lead itself, and nothing else here reaches that mount
        ways = ["nina"]
    if first == "indi":         # EQMod gone lets go of its lead, and the motors finish their move without it (31 December 2026)
        ways.insert(1, "eqdir")
    # EQMod started on this mount by `indimount.py serve` owns the EQDIR
    # port, so a stop on the eqdir link cannot open it: while serve's mark
    # names a live process, the INDI link is tried first, whatever the
    # configured link.
    if first != "indi" and (serving := eqmod_serving()):
        SERVING_ADDRESS = f"127.0.0.1:{serving}"
        ways.insert(0, "indi")
    for link_name in ways:
        LINK_OVERRIDE = link_name
        try:
            mount = Mount(port if link_name == first else None, watch=False, stopping=True)
            mount.stop()
            if link_name != first:
                say(f"stopped through the {link_name} link" + ("" if link_name == "indi" else f" (the {first} link did not answer)"))
            return mount
        except Refusal as problem:
            if problem.code_name == "GUIDER_NOT_STOPPED":
                raise           # the mount stopped; PHD2's state is the news, not another link
            tried.append(f"{link_name}: {problem}")
        except (Exception, SystemExit) as problem:    # noqa: BLE001 - try the next way in
            tried.append(f"{link_name}: {problem}")
        finally:
            LINK_OVERRIDE = None
    raise Refusal("MOUNT_UNREACHABLE", "No link reached the mount to stop it: " + "; ".join(tried))


DEC_TESTS = config.DATA / "cache" / "dec-tests.jsonl"


def engaged(mine, each):
    """(index of the first pulse from which three clean readings running
    moved the tube more than half a pulse the leg's own way, the motor's
    counted arcsec before it) or None. Clean: solved, one pulse, not across
    the reversal. The leg's way is the sign of its clean moves' median of
    the larger half, so a stray reading the wrong way is not engagement (G25)."""
    clean = [r for r in mine if r.get("solved", True) and r.get("covers") == 1 and not r.get("ambiguous")]
    big = sorted((r["moved_arcsec"] for r in clean), key=abs)[len(clean) // 2:]
    if not big:
        return None
    sign = 1 if sorted(big)[len(big) // 2] > 0 else -1
    for i in range(len(clean) - 2):
        run = clean[i:i + 3]
        # Three pulses in a row by number, not three clean readings with
        # failed ones dropped between (G28); against what the motor counted
        # where it was read, else what was asked.
        if [r["pulse"] for r in run] != list(range(run[0]["pulse"], run[0]["pulse"] + 3)):
            continue
        if all(sign * r["moved_arcsec"] > (abs(r.get("counted_arcsec") or 0) or each) / 2 for r in run):
            first = clean[i]["pulse"]
            counted = sum(abs(r.get("counted_arcsec") or 0) for r in mine if r["pulse"] < first)
            return first, counted
    return None


def engaged_words(name, mine, each):
    found = engaged(mine, each)
    if found is None:
        return f"Motor {name}: no three clean pulses running moved the tube the leg's way ({len(mine)} pulses)."
    first, counted = found
    return (f"Motor {name}: engaged from pulse {first}: slack about {(first - 1) * each:.0f}\" asked, "
            f"{counted:.0f}\" by the motor's count.")


def keep_dec_test(result, rate, seconds, side, demo=False, commanded=None, reversal="minus"):
    """Keep a dectest's summary for the guider and for later nights: for
    each way the pulses commanded and those measured (a pulse whose plate
    solve failed is missing, not counted as unmoved), the signed motion
    seen in that way's own direction, the engagement (sent before the tube
    first followed by over half a pulse that way) and the lost motion; with
    the side, rate and pulse. The lost motion is what the star showed:
    slack, slip or binding are not told apart. 5 December 2026: the results
    lived only in a log, and the guider rediscovered the slack every
    calibration."""
    if demo:
        return
    each = result["pulse_arcsec"]
    readings = result["readings"]
    solved = [r for r in readings if r.get("solved", True) and "moved_arcsec" in r]   # no KeyError on a failed solve
    # Plus's own direction on the sky, from what it did once moving; minus is the other way.
    plus_moves = [r["moved_arcsec"] for r in solved if r["way"] == "plus" and abs(r["moved_arcsec"]) > each / 2]
    sign = {"plus": 1.0 if sum(plus_moves) >= 0 else -1.0}
    sign["minus"] = -sign["plus"]
    ways = {}
    for name in ("plus", "minus"):
        mine = sorted((r for r in readings if r["way"] == name), key=lambda r: r["pulse"])
        sent_pulses = commanded or (max((r["pulse"] for r in mine), default=0))
        # A reading across the reversal (the last solve before it failed)
        # mixes both ways: left out of the figures (CAL-18).
        clean = [r for r in mine if r in solved and not r.get("ambiguous")]
        along = [sign[name] * r["moved_arcsec"] for r in clean]
        # Engagement as the run said it: three pulses in a row, against the
        # motor's count (engaged()), so the kept and shown figures agree.
        found = engaged(mine, each)
        first = found[0] if found else None
        arrived = sum(along)
        counted = [abs(r["counted_arcsec"]) for r in mine if r.get("counted_arcsec") is not None]
        # What was sent, by the motor's own count where it was read (each
        # clean reading covers its pulses' count: one each but after a gap).
        sent_clean = (sum(abs(r["counted_arcsec"]) for r in mine
                          if r.get("counted_arcsec") is not None
                          and (r in clean or (not r.get("solved", True) and any(
                              c["pulse"] > r["pulse"] for c in clean))))     # covered by a later solve only
                      if len(counted) == len(mine) else None)
        # The pulses the clean readings cover: a reading after a failed solve
        # holds the motion of every pulse since the last good one.
        covered = sum(r.get("covers", 1) for r in clean)
        ways[name] = {"commanded": sent_pulses, "measured": len(mine), "covered": covered,
                      "missing": sent_pulses - covered, "ambiguous": len(mine) - len(clean),
                      "sent_arcsec": round(each * sent_pulses, 1), "arrived_arcsec": round(arrived, 1),
                      "lost_arcsec": round(each * covered - arrived, 1),
                      "engaged_after_arcsec": round((first - 1) * each, 1) if first else None,
                      "counted_arcsec": round(sum(counted), 1) if counted else None,
                      "lost_counted_arcsec": round(sent_clean - arrived, 1) if sent_clean is not None else None,
                      "engaged_after_counted_arcsec": round(found[1], 1) if found else None}
    record = {"kind": "test", "when": time.time(), "date": time.strftime("%Y-%m-%d %H:%M"), "side": side,
              "rate_arcsec_s": rate, "pulse_s": seconds, "drift_arcsec_s": result["drift_arcsec_s"],
              "ways": ways, "reversal": reversal, "readings": readings}     # every pulse kept, for prediction
    DEC_TESTS.parent.mkdir(parents=True, exist_ok=True)
    with open(DEC_TESTS, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def dec_changed(why):
    """The Dec drive has been worked on: every dectest before now, and any
    guider calibration made before now, is no longer used."""
    DEC_TESTS.parent.mkdir(parents=True, exist_ok=True)
    with open(DEC_TESTS, "a", encoding="utf-8") as f:
        f.write(json.dumps({"kind": "changed", "when": time.time(), "date": time.strftime("%Y-%m-%d %H:%M"),
                            "why": why}) + "\n")


def _dec_records():
    try:
        return [json.loads(line) for line in DEC_TESTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    except (OSError, ValueError):
        return []


def dec_record_since(when):
    """The newest Dec record (a test or a change to the drive) made after
    `when` (unix seconds), or None: a guider calibration older than it is
    of a drive that has since been measured or changed (CAL-12)."""
    newer = [r for r in _dec_records() if r.get("when", 0) > when]
    return newer[-1] if newer else None


def dec_lash(limit, days, side=None):
    """The newest dectest after the last change to the drive, on `side`
    ("east"/"west") when given, as {"lost_arcsec", "when", "side"}, when its
    reversal lost over `limit` arcsec and it is under `days` old; else None."""
    rows = _dec_records()
    changed = max((r["when"] for r in rows if r.get("kind") == "changed"), default=0)
    tests = [r for r in rows if r.get("kind") == "test" and r["when"] > changed
             and (side is None or r.get("side") == side)]
    if not tests or time.time() - tests[-1]["when"] > days * 86400:
        return None
    last = tests[-1]
    lost = last["ways"][last["reversal"]]["lost_arcsec"]
    return {"lost_arcsec": lost, "when": last["date"], "side": last["side"]} if lost > limit else None


def dec_blind(side=None, motor="minus", rate=None, days=2.0, least=3):
    """Arcsec of Dec that a full reversal can be sent at speed without
    looking (the slack predicted), or None: the smallest engagement by the
    motor's count among the tests' reversals since the drive was last
    changed, on `side` when given, taken down to PREDICT_SHARE of it, and
    only with `least` such measurements under `days` old (6 December 2026).
    Only for a confirmed full reversal: gears already engaged, part
    engaged or unknown (after a GoTo) are crossed looking at every step.
    Kept apart by the motor's direction (`motor`, "plus"/"minus") and the
    test's rate (`rate`): a test's reversal is its second leg only, so
    "plus" has none until a test reverses into plus (G32)."""
    rows = _dec_records()
    changed = max((r["when"] for r in rows if r.get("kind") == "changed"), default=0)
    seen, before = [], None
    for r in rows:
        if r.get("kind") != "test":
            before = None
            continue
        fresh = r["when"] > changed and time.time() - r["when"] < days * 86400
        mine = fresh and (side is None or r.get("side") == side) and (rate is None or r.get("rate_arcsec_s") == rate)
        second = r.get("reversal", "minus")
        first = "plus" if second == "minus" else "minus"
        if mine and second == motor:
            got = r["ways"].get(motor, {}).get("engaged_after_counted_arcsec")
            if got:
                seen.append(got)
        # A test's first leg is a reversal too when the test before it, on
        # the same side, minutes before with nothing between, ended the other
        # way (BACK_TO_BACK_S); after a GoTo or a gap it is unknown, not used.
        if (mine and first == motor and before is not None and before.get("side") == r.get("side")
                and before.get("reversal", "minus") != first and r["when"] - before["when"] < BACK_TO_BACK_S):
            got = r["ways"].get(motor, {}).get("engaged_after_counted_arcsec")
            if got:
                seen.append(got)
        before = r
    if len(seen) < least:
        return None
    return round(PREDICT_SHARE * min(seen), 0)


def jog_args(target):
    """`jog dec 3` or `jog ra -2`: the axis and the degrees (3 when left out)."""
    if not target or target[0].lower() not in ("ra", "dec"):
        raise Refusal("GOTO_REFUSED", "jog AXIS [DEGREES]: AXIS is ra or dec, e.g. ./ty mount jog dec 3")
    try:
        degrees = float(target[1]) if len(target) > 1 else 3.0
    except ValueError:
        raise Refusal("GOTO_REFUSED", f"jog: {target[1]!r} is not a number of degrees") from None
    if len(target) > 2 or not 0 < abs(degrees) <= JOG_MAX:
        raise Refusal("GOTO_REFUSED", f"jog AXIS [DEGREES]: one axis, at most {JOG_MAX:g}° and not 0")
    return target[0].lower(), degrees


def refuse_example_site(site):
    """The limits (altitude, the meridian, the Sun) and the handset's time
    and place are worked out for the site: config.example.toml's, copied by
    the installer and never changed, would judge every move for Greenwich.
    The CLI says so before the port is opened; Mount.may_move holds it for
    every other command that moves the mount."""
    if is_example_site(site):
        raise Refusal("SITE_NOT_SET", "config.toml still has the example location: set your own "
                                      "latitude and longitude before the mount is used.")


def stopped_state(mount):
    """The state after a stop. Stopped is the answer: where it points cannot be said without a home (a stop over the lead of an
    EQMod that has died always finds none), and that is no failure of the stop."""
    if (getattr(mount.s, "state", None) or {}).get("home", True) is None:
        print("Stopped. No home is recorded, so where it is pointing is not known.")
        return None
    return report(mount)


def act(args, site):
    """Carry a command out on the mount (or the simulated one). Returns the
    mount's state afterwards."""
    if args.command not in ("status", "stop") and not args.demo:
        refuse_example_site(site)

    if args.command in ("nudge", "jog", "zenith", "home", "goto", "point", "compensate", "pointing", "findhome",
                        "truehome", "directions") and motion_locked():
        raise Refusal("MOTION_LOCKED", f"Motion is locked: {motion_locked()}")
    if args.command in AWAY + ("goto", "nudge", "jog", "compensate") and not sys.stdout.isatty() and not args.json:
        # Not a terminal: an agent reading it. Its lines are shown whole and
        # unfiltered (19 November 2026, a findhome's progress sat unseen
        # behind a grep; 3 December, a GoTo's behind grep and tail; the guard
        # now refuses both).
        print("(Each line is printed as it happens: read this command's output whole and unfiltered, "
              "never through grep, head, tail or a redirect.)", flush=True)

    if (args.command in TEST_MOVES or args.clearance_test) and not args.demo:
        # A test of the drive is never streamed: it takes the stream off air
        # for as long as it runs (3 December 2026, the owner).
        import testmode
        testmode.hold(f"mount.py {args.command}")
    if args.command == "stop" and not args.demo:
        return stopped_state(stop_by_any_link(args.port))
    mount = Mount(args.port, watch=not args.no_watch, demo=args.demo)
    if args.record:
        mount.record(args.record)
    if args.command in AWAY:
        from broadcast import director
        director.clear()        # the telescope leaves its target: the stream names none
    listening, outcome = None, "done"
    if not args.demo and not args.dry_run:
        # The move's sound, while a drive fault is being found (movesound.py on).
        import movesound
        if movesound.active() and args.command in movesound.MOVES:
            listening = movesound.start(args.command, _axes_or_none(mount))
            if listening:
                mount.trace = listening.mark
    try:
        if args.command == "stop":
            mount.stop()
        elif args.command != "status":
            if args.command == "settime":
                mount.set_clock(site)
            elif args.command == "nudge":
                mount.nudge()
            elif args.command == "jog":
                axis, degrees = jog_args(args.target)
                mount.jog(axis, degrees, site, STARTED, back=not args.one_way)
            elif args.command == "zenith":
                mount.zenith(site)
            elif args.command == "goto":
                if args.solve:      # its plate solve needs star focus (17 December 2026); no change to the move
                    import focus
                    focus.ready_for_stars()
                mount.goto_target(" ".join(args.target), site, solve=args.solve,
                                  aim_off=tuple(args.aim_off), behind_ok=args.behind)
            elif args.command == "point":
                mount.point(float(args.target[0]), float(args.target[1]), site, args.clearance_test, args.behind)
            elif args.command == "home":
                mount.home()
            elif args.command == "confirm":
                mount.confirm(site)
            elif args.command == "sync":
                mount.sync(site)
            elif args.command == "drift":
                mount.cancel_drift(site)
            elif args.command == "compensate":
                mount.compensate(site)
            elif args.command == "pointing":
                mount.pointing_survey(site, args.hours, args.dec, config.load().get("horizon"))
            elif args.command == "findhome":
                mount.find_home(site, args.hours, args.dec, config.load().get("horizon"), check=args.check)
            elif args.command == "truehome":
                mount.true_home()
            elif args.command == "sethome":
                mount.set_home()
            elif args.command == "directions":
                mount.check_directions()
            elif args.command == "dectest":
                if args.film:
                    mount.gear_film(site, args.film, args.film_speed, args.film_seconds, log=args.film_log)
                elif args.gears:
                    mount.dec_gears()
                elif args.counts:
                    mount.dec_counts(site, camera=not args.demo)
                else:
                    if args.rate and args.rate != 7.5:
                        # The slack crossed at speed (6 December 2026): each
                        # pulse about SLACK_TEST_STEP, a plate solve after it.
                        mount.dec_test(site, rate=args.rate, seconds=max(0.25, SLACK_TEST_STEP / args.rate),
                                       steps=args.pulses, fast=True, minus_first=args.minus_first)
                    else:
                        mount.dec_test(site, steps=args.pulses)
    except BaseException as error:
        # Never leave a motor running after an error or Ctrl+C.
        mount.stop()
        outcome = getattr(error, "code_name", None) or type(error).__name__
        raise
    finally:
        if listening:
            mount.trace = None
            listening.finish(_axes_or_none(mount), outcome)
    return stopped_state(mount) if args.command == "stop" else report(mount)


if __name__ == "__main__":
    main()
