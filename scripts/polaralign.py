#!/usr/bin/env python3
"""Measure how far the mount's polar axis is from the pole, by plate solving.

    ./ty polaralign              measure, and say which way to move the mount
    ./ty polaralign --dry-run    say what it would do; nothing moves
    ./ty polaralign --step 10    smaller turns, to stay between a house and a tree
    ./ty polaralign --repeat 5   measure five times with the bolts left alone: how well does it repeat?
    ./ty polaralign --turned 0.5 -0.25   measure, and learn from the turns made since the last measurement:
                                 here the left azimuth bolt in half a turn, the front altitude bolt in a quarter

Centre the azimuth bolts before the first measurement, with the same length
of thread showing on each, so that there is room to go either way.
    ./ty polaralign --json       the answer as data
    ./ty polaralign --cross-check   measure, and compare with the last measurement made on the
                                 other side of the meridian: no advice if the two disagree

Start with the mount tracking a target well away from the pole, such as
after ./ty mount goto NAME --solve.

Photographs the sky at three positions that differ only by turning the RA
axis. The three aim points lie on a circle around wherever that axis really
points; the centre of the circle is the axis. Comparing it with the true pole
gives the correction, reported as how far to move the mount's azimuth
(left-right) and altitude (up-down) adjusters. Adjust, then run it again.

It slews the mount about 25° twice, staying on the side of the meridian it
is already on, and ends back where it started. Before anything moves, all
three positions are checked against the same limits as any other move, and
the motion lock is respected.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

import activity
import config
import interface
import filepaths
import records
import mount

STEP = 25.0  # degrees of RA-axis rotation between the three photographs
# The least a person may ask for. The solves are good to arcseconds, so a
# small turn still finds the axis; it is never more than STEP, which is as
# far as the positions have been tried on the real mount.
LEAST = 5.0
# Under this, three pictures are too close for a bolt turn to be trusted:
# 0.01° of Dec slack in the middle one reads as about 2.7° of polar error at
# 5°, 0.1° at 25° (5 December 2026: single 5° readings wandered by ~4°).
# The answer is still given, as a rough one; nothing is learned from it.
SHORT_STEP = 15.0
TRUSTED_SCATTER = 0.25   # degrees on the sky: repeats scattered more than this are not kept as the axis
# Seconds at most to wait after each turn before photographing: it waits
# mount.SETTLE_LEAST, then takes pictures until the stars are round. A GoTo elsewhere
# waits mount.SETTLE for the stars to stop creeping, so that they land where
# they were sent; here it does not matter where on its circle a photograph
# lands, only that it is on it, and a one-second frame does not streak.
SETTLE = 5
CLEAR = 3.0   # degrees a photograph must be above anything known to be in the way
# The last measurement's raw misses (where each picture really was against
# where the mount believed it aimed) and the Dec they were at, for home_hint().
LAST_AIMS = {"aims": [], "dec": None}
# Degrees the tube may be out of square to the Dec axis without saying so
# (findhome on 18 November 2026: 0.06°), and what the solves and the slack
# may add, when judging whether the misses say anything about home.
CONE_ALLOWED = 0.5
MISS_ALLOWED = 0.25


def home_hint(aims, dec, polar_total):
    """Whether this measurement's own pictures say the home position is out,
    with no move or picture of its own. On one side of the meridian the
    aim's miss is the RA axis's home error plus the tube's squareness over
    cos(dec) plus the polar error times tan(dec) at most, in hour angle; and
    the Dec axis's home error plus the polar error at most, in Dec. So what
    is left past the polar error just measured, and a generous allowance for
    the tube, is at least that much home error. One side cannot say more:
    it cannot tell the RA home from the tube, and only findhome's two sides
    find them. Returns (RA axis at least, Dec axis at least) in degrees, or
    None with too few pictures."""
    if len(aims) < 2 or dec is None:
        return None
    ha = sum(a[0] for a in aims) / len(aims)
    de = sum(a[1] for a in aims) / len(aims)
    cos_dec = max(math.cos(math.radians(dec)), 0.1)
    ra_least = abs(ha) - abs(math.tan(math.radians(dec))) * polar_total - CONE_ALLOWED / cos_dec - MISS_ALLOWED
    dec_least = abs(de) - polar_total - MISS_ALLOWED
    return max(ra_least, 0.0), max(dec_least, 0.0)
# The newest measurement, kept through a power cycle (the drift model is not):
# the bolts do not move when the handset is switched off. ./ty polaris looks
# less far when this says the axis is close, and `ty characterise` reports it.
POLAR_FILE = config.DATA / "cache" / "polar.json"      # the last trusted measurement
TRIED_FILE = config.DATA / "cache" / "polar_tried.json"     # the last one, trusted or not
MOST_REPEATS = 10
# What turning the bolts has been seen to do on this mount, learned from
# --turned. Nothing is assumed about which bolt moves the axis which way, or
# how far: mounts differ, and so does one mount under different loads.
BOLTS_FILE = config.DATA / "cache" / "polar_bolts.json"
# Degrees: further out in azimuth than this and the whole tripod is turned
# on the ground; the bolts have only a few degrees of travel. A first figure.
WHOLE_TRIPOD = 2.0
# Waits before each new try of a picture that saw no stars: about 3.5 minutes in all.
CLOUD_WAITS = (20, 30, 40, 60, 60)
# The newest measurement on each side of the meridian, for --cross-check.
SIDES_FILE = config.DATA / "cache" / "polar_sides.json"
# Degrees on the sky: two sides further apart than this are not measuring
# the same axis. On 13 October 2026 they were 3.8° apart (1.2° west and 0.5°
# low with the tube one way, 4.8° east and 0.2° high the other) because the
# handset was moving the Dec axis unseen; the axis was really about 3° out.
CROSS_WITHIN = 3600.0   # seconds: the other side's measurement used only this fresh
CROSS_LIMIT = 0.5   # degrees on the sky: two sides further apart are not one axis (PA-08; was 1.0)
# Good enough for guided frames, in arcminutes on each axis: the figures PHD2's
# own Guiding Assistant advises by (guiding_assistant.cpp: over 10 use a drift
# alignment, over 5 "could probably be improved"). It is also about the least
# a hand can turn here (an eighth of a turn moves the axis 10 to 15'). Until 19
# December 2026 the target was 1.25 degrees, from 16 s unguided frames.
TARGET_ARCMIN = 10.0
# The most the sky drifts in Dec for each arcminute the axis is out, "/min
# (Barrett's formula, as PHD2 uses it: error = 3.8197 x drift).
DRIFT_PER_ARCMIN = 1 / 3.8197
LEARN_WITHIN = 2 * 3600     # seconds: turns are matched to a measurement no older than this
# How the two bolts of each pair are told apart, and what a positive number
# of turns means. Left and right are as seen by the person at the bolts, in
# front of the mount on its north side, facing south (the owner's turns kept
# in the bolt history were made and named that way); the rear altitude bolt
# is the south one, the front the north one. "In" is clockwise.
PAIRS = {"azimuth": ("left", "right"), "altitude": ("rear", "front")}
VIEW = "standing in front of the mount at the bolts, facing south"
# The same azimuth bolts named by the side of the mount they are on, for
# words read by people not standing there (the live stream): facing south,
# the left one is on the east side.
SIDES = {"left": "east-side", "right": "west-side", "rear": "rear", "front": "front"}
# Where a polar alignment has got, for the live stream
# (onair.polar_stream_state): which picture is being taken, each
# round's error tonight, the newest advice and the drift it causes, or why
# a measurement failed. polar.json keeps only the newest measurement.
STREAM_FILE = filepaths.POLAR_STREAM
NIGHT_S = filepaths.POLAR_NIGHT_S


def vector(hour_angle, dec):
    """Unit vector in the Earth-fixed frame: z to the pole, x to the meridian."""
    h, d = math.radians(hour_angle), math.radians(dec)
    return np.array([math.cos(d) * math.cos(h), math.cos(d) * math.sin(h), math.sin(d)])


def axis_of(points):
    """The direction every one of three (hour angle, Dec) points is the same
    angle from, on the northern side: the axis they were turned about."""
    a, b, c = (vector(*p) for p in points)
    n = np.cross(b - a, c - a)
    n /= np.linalg.norm(n)
    return n if n[2] > 0 else -n


def to_altaz(v, latitude):
    """(altitude, azimuth east of north) in degrees of an Earth-fixed vector."""
    lat = math.radians(latitude)
    # Rotate from pole-and-meridian axes to up/north/east.
    up = v[2] * math.sin(lat) + v[0] * math.cos(lat)
    north = v[2] * math.cos(lat) - v[0] * math.sin(lat)
    east = -v[1]
    return math.degrees(math.asin(up)), math.degrees(math.atan2(east, north))


def positions(start_ha, dec, west, site, step=STEP, skyline=None):
    """The three (hour angle, Dec) positions to photograph, checked against
    the limits every aimed move must pass, and against what is known to be
    in the way (`skyline`, the settings' [horizon]). Raises a Refusal, before
    anything has moved, if any of them is out of bounds or behind something:
    on the first night out the third photograph was of a house, and then of
    a tree."""
    if dec > 75:
        raise interface.Refusal("INVALID_REQUEST",
                                "The telescope is pointing too near the pole for this: turning the RA "
                                "axis hardly moves the view. Go to a target lower down first, such as "
                                "./ty mount goto NAME --solve.")
    direction = 1 if west else -1
    spots = [(start_ha + direction * step * i, dec) for i in range(3)]
    for hour_angle, _ in spots:
        if abs(hour_angle) > mount.max_hour_angle() * 15:
            raise interface.Refusal("TARGET_BEYOND_HOUR_ANGLE_LIMIT",
                                    f"Turning {2 * step:.0f}° from here would reach {abs(hour_angle) / 15:.1f} h "
                                    f"from the meridian, beyond the {mount.max_hour_angle()} h limit. Start "
                                    "from a target nearer the meridian.")
        # The same 40° from the Sun as every other aimed move: by night it
        # never applies, but nothing stops this being run by day.
        mount.refuse_near_sun(hour_angle, dec, site)
        altitude = to_altaz(vector(hour_angle, dec), site["latitude"])[0]
        if altitude < mount.MIN_ALTITUDE:
            raise interface.Refusal("TARGET_BELOW_ALTITUDE_LIMIT",
                                    f"One of the three positions would be only {altitude:.0f}° up. Start "
                                    "from a higher target.")
        if skyline:
            import horizon
            azimuth = to_altaz(vector(hour_angle, dec), site["latitude"])[1] % 360
            top = horizon.in_the_way(skyline, azimuth)
            if altitude < top + CLEAR:
                turned = abs(hour_angle - start_ha)
                raise interface.Refusal("INVALID_REQUEST",
                                        f"After turning {turned:.0f}° the telescope would look at bearing "
                                        f"{azimuth:.0f}°, {altitude:.0f}° up, where the view is blocked up to "
                                        f"{top:.0f}°. Use a smaller --step, or start from a star on the other "
                                        "side of the meridian.")
    return spots


# Rich star fields for focusing (many stars, none glaring), richest first,
# to start the night from (4 November 2026: the Double Cluster was good for
# focus, but its polar turns ran into the house; one field should do both).
RICH_FIELDS = ["NGC 869", "M37", "NGC 7789", "M11", "M35", "M36", "M38", "M52", "NGC 663",
               "NGC 457", "M103", "M34", "M39", "M44",
               "M3", "M13", "M92"]       # globulars, for the spring: from 11:30 to 17:00 sidereal none of the others is up, and a setup waited for hours
FOCUS_ALTITUDE = 45.0   # degrees: lower, the air's blur spoils the focus reading


def where(site, skyline=None, sidereal=None, fields=None, find=None):
    """The rich fields where the night's setting up can both focus and run
    this polar check without moving on, best first: [{"field", "altitude",
    "hour_angle_h", "step"}]. Each is high enough to focus on, and its three
    polar positions pass positions() at the full step, or else the least
    that clears what is in the way. Reads only: nothing moves."""
    find = find or mount.find_target
    sidereal = mount.true_sidereal(site) if sidereal is None else sidereal
    out = []
    for rank, name in enumerate(fields or RICH_FIELDS):
        try:
            t = find(name)
        except interface.Refusal:          # not in the catalogue: skipped, never a crash
            t = None
        if not t:
            continue
        ha = mount.wrap(sidereal - t["ra"])
        # Near the meridian the handset may put the tube on either side, and
        # the check would turn the other way from the one judged here.
        if t["dec"] > 75 or abs(ha) > mount.max_hour_angle() * 15 or abs(ha) < mount.NEAR_MERIDIAN * 15:
            continue
        altitude, azimuth = to_altaz(vector(ha, t["dec"]), site["latitude"])
        if altitude < FOCUS_ALTITUDE:
            continue
        if skyline:
            import horizon
            if altitude < horizon.in_the_way(skyline, azimuth % 360) + CLEAR:
                continue
        for step in (STEP, 20.0, 15.0, LEAST):
            try:
                positions(ha, t["dec"], ha > 0, site, step, skyline)
            except interface.Refusal:
                continue
            out.append({"field": name, "altitude": round(float(altitude)), "hour_angle_h": round(ha / 15, 2),
                        "step": step, "rank": rank})
            break
    return sorted(out, key=lambda f: (f["step"] < STEP, f["rank"]))


LOOK_MARGIN = 10.0   # degrees: a look's field stands at least this far above the worst skyline reading near it


def clearest(site, skyline=None, sidereal=None, fields=None, find=None, toward=None):
    """The rich fields for a look at the sky (do the stars show at all?),
    clearest first: how far each stands above what is in the way at its
    bearing, the house and the skyline's highest readings included. Not the
    polar check's choice (where): a look has no turns to make room for, and
    with the pointing in doubt the margin is what matters (3 December 2026:
    NGC 663, picked for polar alignment, stood near the house's skyline
    while the mount's counts could not be trusted). The rich fields and
    the bright stars (planning.targets.STARS) both; one less than LOOK_MARGIN
    clear is left out, never just ranked lower. `toward`, a bearing the
    person says is clear, puts those within 45° of it first. Reads only."""
    from planning.targets import STARS
    find = find or mount.find_target
    sidereal = mount.true_sidereal(site) if sidereal is None else sidereal
    import horizon
    out = []
    for name in fields or RICH_FIELDS + sorted(STARS):
        try:
            t = find(name)
        except interface.Refusal:
            t = None
        if not t:
            continue
        ha = mount.wrap(sidereal - t["ra"])
        if abs(ha) > mount.max_hour_angle() * 15 or abs(ha) < mount.NEAR_MERIDIAN * 15:
            continue
        altitude, azimuth = to_altaz(vector(ha, t["dec"]), site["latitude"])
        if altitude < FOCUS_ALTITUDE and not (fields is None and name in STARS and altitude >= mount.MIN_ALTITUDE + 15):
            continue
        # The worst reading of the skyline near its bearing, not the settled one.
        worst = max(horizon.in_the_way(skyline or {}, (azimuth + d) % 360) for d in range(-20, 21, 5))
        for p in (skyline or {}).get("skyline") or []:
            if abs(mount.wrap(p["az"] - azimuth)) <= 20 and not p.get("open"):
                worst = max([worst, p["alt"]] + [r if isinstance(r, (int, float)) else r.get("alt", 0)
                                                 for r in p.get("readings", [])])
        if altitude - worst < LOOK_MARGIN:
            continue
        out.append({"field": name, "altitude": round(float(altitude)), "bearing": round(float(azimuth) % 360),
                    "margin": round(float(altitude - worst)), "hour_angle_h": round(ha / 15, 2)})
    near = (lambda f: abs(mount.wrap(f["bearing"] - toward)) > 45) if toward is not None else (lambda f: False)
    return sorted(out, key=lambda f: (near(f), -f["margin"]))


def told():
    """The stream file as it stands, or {}."""
    try:
        found = json.loads(STREAM_FILE.read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else {}
    except (OSError, ValueError):
        return {}


def tell(**changes):
    """Change the stream file. Never raises: a line for the stream not
    written is not worth a measurement failing over."""
    try:
        found = told()
        found.update(changes, pid=os.getpid(), updated=time.time())
        STREAM_FILE.parent.mkdir(parents=True, exist_ok=True)
        records.write(STREAM_FILE, found, indent=None)
    except Exception:
        pass


def rounds_tonight(now=None):
    """Tonight's measurements so far, oldest first: [{"total_deg", ...}]."""
    now = now or time.time()
    rounds = told().get("rounds") or []
    if rounds and now - rounds[-1].get("measured", 0) > NIGHT_S:
        return []
    return rounds


FAILED = {"PLATE_SOLVE_FAILED": "A picture could not be plate-solved: cloud, or something in the way. "
                                "Nothing was measured.",
          "MOUNT_NOT_MOVING": "The sky did not move between two pictures, so the mount may not have turned. "
                              "Nothing was measured."}


def measure(scope, site, step=STEP, skyline=None):
    """Photograph the sky at three RA-axis positions and return the polar
    axis's error as (degrees east of north, degrees too high). Slews about
    step degrees twice, away from the meridian, and returns to where it was.
    A measurement after another tonight is a recheck."""
    again = bool(rounds_tonight())
    tell(stage="measuring", picture=1, pictures=3, taken=0, recheck=again, words=None, ended=None,
         started=time.time())
    try:
        with activity.doing("Polar recheck" if again else "Polar check", f"three pictures {step:g}° apart"):
            found = _measure(scope, site, step, skyline)
    except interface.Refusal as refused:
        tell(stage="failed", words=FAILED.get(refused.code_name, "The measurement stopped before the third "
                                                                 "picture. Nothing was measured."), ended=time.time())
        raise
    except BaseException:
        tell(stage="failed", words="The measurement stopped before the third picture. Nothing was measured.",
             ended=time.time())
        raise
    tell(stage="measured", taken=3, ended=time.time())
    return found


def ra_only(scope, turn_deg):
    """Turn the RA axis alone by `turn_deg` of hour angle and track again:
    the fit takes it that only RA turned, and a GoTo moved the Dec axis a
    tenth of a degree or more each time (PA-02, 5 December 2026). The RA
    readout rises with the hour angle on either side of the meridian
    (direct.py's _axes_for), so the axis is turned by the same amount. The
    places were checked against the limits before the first move
    (positions()); seek steers by the readout and stops if it fails."""
    scope.may_move()
    start = scope.axes()[0]
    scope.seek(mount.RA, (start + turn_deg) % 360)
    scope.tracking(True)


def _measure(scope, site, step=STEP, skyline=None):
    offset = json.loads(mount.CLOCK_FILE.read_text(encoding="utf-8"))["offset_deg"]
    # No creep left from a drift correction: only the RA axis may turn.
    scope.dec_creep(0)

    def believed_hour_angle():
        return mount.wrap(mount.true_sidereal(site) + offset - scope.radec()[0])

    start_ha = believed_hour_angle()
    dec_handset = mount.wrap(scope.radec()[1])
    # Step away from the meridian, on the side the tube is already on. All
    # three positions are checked before the first move.
    planned = positions(start_ha, dec_handset, mount.over_pole(scope.axes()[1]), site, step, skyline)
    points = []
    aims = LAST_AIMS["aims"] = []
    LAST_AIMS["dec"] = dec_handset
    try:
        for i, (target_ha, _) in enumerate(planned):
            tell(picture=i + 1, taken=i)
            if i:
                ra_only(scope, target_ha - believed_hour_angle())
                time.sleep(min(mount.SETTLE_LEAST, SETTLE))
            # Tell the solver roughly where to look, then widen if needed:
            # where the handset believes it is, put right by the pointing
            # error last measured on this side. Without that the search
            # began 6° out on the real mount and one solve took a minute.
            error = mount.load_pointing_error(mount.over_pole(scope.axes()[1]))
            hint_ra = mount.true_sidereal(site) - (target_ha + error[0])
            hint_dec = dec_handset + error[1]
            # Trailed stars are taken again until round (mount.still_swinging),
            # up to the wait it used to make: the picture says when it settled.
            found = scope.where_really(hint_ra, hint_dec, radius=40, wider=90,
                                       settle_until=time.monotonic() + SETTLE - mount.SETTLE_LEAST if i else None)
            for wait in CLOUD_WAITS if not found else ():
                # Passing cloud: wait where it is and take this one picture again,
                # rather than throwing the others away (the owner, 16 December
                # 2026). Tracking keeps the axis still, so the point stays on the circle.
                why = getattr(scope, 'unsolved', None) or 'no stars'
                if "out of focus" in why:
                    # Waiting does not mend focus: on 21 December 2026 four
                    # tries were retried as "cloud passing?" over HFR 25 stars.
                    scope.say(f"position {i + 1}: {why}; not retried: waiting will not mend it")
                    break
                scope.say(f"position {i + 1}: {why}; "
                          f"trying this picture again in {wait} s (cloud passing?)")
                time.sleep(wait)
                found = scope.where_really(hint_ra, hint_dec, radius=40, wider=90)
                if found:
                    break
            if found:
                # Where it really pointed is the pointing error on this side:
                # kept, so the next picture's hint (read back above), tonight's
                # GoTos and the next run's first picture start close. 4 November
                # 2026: with a hint 6-7° out each solve spiralled out for about
                # 90 s; with a close one the same frame solved in 0.3 s.
                # In the same terms as a GoTo's correction (mount.py): the
                # solve, a J2000 position, turned into tonight's hour angle and
                # declination at the moment of the picture, against the handset's.
                west = mount.over_pole(scope.axes()[1])
                actual = mount.where(found, site, found["when"])
                aim = [mount.wrap(actual[0] - target_ha), actual[1] - mount.wrap(dec_handset)]
                mount.save_pointing_error(aim, west)
                aims.append(aim)        # the raw miss, for home_hint(); not the hint it was solved from
            if not found:
                if i:
                    # Not left pointing at whatever hid the stars.
                    scope.say("no stars here; going back to where it started")
                    ra_only(scope, start_ha - believed_hour_angle())
                raise interface.Refusal("PLATE_SOLVE_FAILED",
                                        f"Could not plate-solve at position {i + 1}: "
                                        f"{getattr(scope, 'unsolved', None) or 'cloud, or something in the way'}. "
                                        "Nothing was measured"
                                        + ("; the telescope is back where it started." if i else "."))
            ha, dec, alt = mount.where(found, site, found["when"])
            import moved
            if points and moved.solved(step, abs(mount.wrap(ha - points[-1][0])), f"polar alignment, position {i + 1}"):
                raise moved.refusal(turned=step, what=f"After a turn of {step:.0f}° the sky is where it was: hour angle "
                                    f"{points[-1][0] / 15:+.3f} h before, {ha / 15:+.3f} h now.")
            # The fit takes it that only the RA axis turned between the three,
            # and it is touchy: 0.01° on one picture's Dec moves the answer by
            # a third of a degree. The handset does not keep to that. A GoTo
            # to the Dec it has just reported moves the Dec axis by a tenth
            # of a degree or more (13 October 2026: 0.10° with the tube west
            # of the mount, 0.15° east, the size of precession since 2000),
            # which read as an axis 0.3° out on one side and 2.7° on the
            # other when it was 3° out on both. So the Dec axis's own
            # movement since the first picture is taken out of each Dec. With
            # the tube swung over the pole the sky's Dec falls as the axis
            # reading rises.
            dec_axis = scope.axes()[1]
            if not points:
                first_axis = dec_axis
            moved_by = (dec_axis - first_axis) * (-1 if mount.over_pole(dec_axis) else 1)
            points.append((ha, dec - moved_by))
            tell(taken=i + 1)
            scope.say(f"position {i + 1}: hour angle {ha / 15:+.3f} h, Dec {dec:+.2f}°, "
                      f"altitude {alt:.0f}°" + (f" (the Dec axis had moved {moved_by:+.3f}°, taken out)" if moved_by else ""))
        # Back to where it started.
        ra_only(scope, start_ha - believed_hour_angle())
    except BaseException:
        scope.stop()
        raise
    altitude, azimuth = to_altaz(axis_of(points), site["latitude"])
    return azimuth, altitude - site["latitude"]


def cross_check(here, there, latitude):
    """Whether two measurements, (azimuth, altitude) from opposite sides of
    the meridian with the bolts left alone, agree: (agree, how far apart in
    degrees on the sky, the azimuth and altitude between them). An error in
    the method shows up as a disagreement between the sides, which one side
    measured over and over never reveals."""
    shrink = math.cos(math.radians(latitude))
    gap = math.hypot((here[0] - there[0]) * shrink, here[1] - there[1])
    return gap <= CROSS_LIMIT, gap, (here[0] + there[0]) / 2, (here[1] + there[1]) / 2


def spread(runs, latitude):
    """How well measurements made with nothing changed agree: their middle
    as (azimuth, altitude) and their scatter about it, in degrees on the sky
    (one standard deviation; the azimuth shrunk by the cosine of the
    latitude, as a turn of the mount's base moves the axis that much)."""
    az, alt = np.array([r[0] for r in runs]), np.array([r[1] for r in runs])
    shrink = math.cos(math.radians(latitude))
    scatter = math.hypot(float(np.std(az * shrink, ddof=1)), float(np.std(alt, ddof=1)))
    return float(az.mean()), float(alt.mean()), scatter


def turns_in_words(turns):
    """A number of turns to the nearest quarter, as a person would say it;
    under three sixteenths, an eighth (5 December 2026: a quarter was asked
    where an eighth was enough)."""
    if abs(turns) < 0.1875:
        return "an eighth of a turn"
    quarters = max(1, round(abs(turns) * 4))
    whole, part = divmod(quarters, 4)
    bit = {0: "", 1: "a quarter", 2: "half", 3: "three quarters"}[part]
    if not whole:
        return {1: "a quarter of a turn", 2: "half a turn", 3: "three quarters of a turn"}[part]
    count = "one turn" if whole == 1 else f"{whole} turns"
    return count + (f" and {'a half' if part == 2 else bit}" if part else "")


def marks_in_words(marks):
    """A distance on the latitude scale as a person would read it: to the
    nearest quarter of a mark."""
    quarters = max(1, round(marks * 4))
    whole, part = divmod(quarters, 4)
    bit = {1: "a quarter", 2: "a half", 3: "three quarters"}.get(part)
    if not whole:
        return f"{bit} of a mark"
    return f"{whole} mark{'s' if whole > 1 else ''}" + (f" and {bit}" if bit else "")


def for_mount(azimuth, altitude, settings):
    """guidance() with what is known about this tripod and mount from the
    [mount] settings."""
    mount_cfg = settings.get("mount", {})
    return guidance(azimuth, altitude, mount_cfg.get("feet_apart_cm"), mount_cfg.get("tripod_cm_per_degree"),
                    mount_cfg.get("latitude_degrees_per_mark"))


def bolts():
    try:
        return json.loads(BOLTS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


LEAST_MOVED = 0.1      # degrees: under this a turn was not seen to move the axis (one reading scatters 0.06)


def judged(axis):
    """Every turn kept for this pair since its hardware last changed, oldest
    first, each with `says`: "counted", "not seen to move" or "wrong way" (against
    most of the others), and `reversed`: whether it went the other way from the turn
    before (None for the first). Judged afresh each time, so what is kept stays as
    it was measured."""
    kept = bolts()
    since = max([r["saved"] for r in kept.get("changes", []) if r["axis"] == axis], default=0)
    seen = [dict(o) for o in kept.get(axis, []) if o["saved"] >= since]
    moved = [o for o in seen if abs(o["moved_deg"]) >= LEAST_MOVED]
    votes = sum(1 if o["deg_per_turn"] > 0 else -1 for o in moved)
    last = None
    for o in seen:
        o["reversed"] = None if last is None else o["turns"] * last < 0
        last = o["turns"]
        o["says"] = ("not seen to move" if o not in moved else
                     "wrong way" if votes * o["deg_per_turn"] < 0 else "counted")
    return seen if votes else [dict(o, says="not seen to move" if o not in moved else "unsettled") for o in seen]


def tried_at():
    """When the axis was last measured, trusted or not (0 if never)."""
    try:
        return json.loads(TRIED_FILE.read_text(encoding="utf-8"))["measured"]
    except (OSError, ValueError, KeyError):
        return 0


def learned(axis, reversing=None):
    """What a turn of this pair of bolts does, from what has been seen:
    {"deg_per_turn" (the middle of what was seen; its sign says which bolt
    does which), "low", "high", "times", "last_turn", "after_reversal"}, or None if
    nothing has been seen, or what was seen does not agree on a direction. With
    `reversing` True or False, from turns of that kind alone where at least two
    were seen: one after a change of direction first takes up the slack (1
    November 2026: half turns moved it 0.96° carrying on, 0.54° after one)."""
    every = judged(axis)
    counted = [o for o in every if o["says"] == "counted"]
    if not counted:
        return None
    alike = [o for o in counted if reversing is not None and o["reversed"] is reversing]
    used = alike if len(alike) >= 2 else counted
    sizes = [o["deg_per_turn"] for o in used]
    return {"deg_per_turn": round(float(np.median(sizes)), 3), "low": round(min(map(abs, sizes)), 3),
            "high": round(max(map(abs, sizes)), 3), "times": len(sizes), "last_turn": every[-1]["turns"],
            "after_reversal": reversing if used is alike else None}


def learn(before, now, turned):
    """Keep what the turns made between two measurements did. `before` and
    `now` are {"azimuth_deg", "altitude_deg"} with whatever else is known of them;
    `turned` is (azimuth turns, altitude turns), positive for the left and the rear
    bolt going in. Every turn is kept, with both readings; whether it counts
    is judged()'s. Returns [(axis, that turn as judged)]. A turn of under an
    eighth, or a pair not touched, teaches nothing."""
    kept, axes = bolts(), []
    reading = ("azimuth_deg", "altitude_deg", "spread_deg", "measured")
    for axis, turns in zip(("azimuth", "altitude"), turned):
        if abs(turns) < 0.125:
            continue
        moved = now[f"{axis}_deg"] - before[f"{axis}_deg"]
        kept.setdefault(axis, []).append({
            "turns": turns, "moved_deg": round(moved, 3), "deg_per_turn": round(moved / turns, 3), "saved": time.time(),
            "before": {k: before[k] for k in reading if k in before}, "after": {k: now[k] for k in reading if k in now}})
        axes.append(axis)
    if axes:
        BOLTS_FILE.parent.mkdir(parents=True, exist_ok=True)
        records.write(BOLTS_FILE, kept)
    return [(axis, judged(axis)[-1]) for axis in axes]


def bolts_changed(axis, what, saved=None):
    """The bolts or the part they push on were repaired or replaced: the turns seen
    before are kept, and no longer used."""
    kept = bolts()
    kept.setdefault("changes", []).append({"axis": axis, "what": what, "saved": saved or time.time()})
    BOLTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    records.write(BOLTS_FILE, kept)


def guidance(azimuth, altitude, feet_apart_cm=None, cm_per_degree=None, degrees_per_mark=None):
    """What to do with your hands about a polar error (degrees east of north,
    degrees too high): for each of the two directions, which way the axis
    has to go, and either the bolts to turn and by about how much, if this
    mount's bolts have been learned, or how to find out. An azimuth error
    over WHOLE_TRIPOD is for turning the whole tripod on the ground, with
    how far that moves each foot: by `cm_per_degree` when it has been
    measured on this tripod, otherwise worked out from the feet's spacing.
    With `degrees_per_mark`, what a mark on the latitude scale is worth, an
    altitude error is also given in marks on that scale."""
    def pair(axis, error, towards):
        first, second = PAIRS[axis]
        out = {"error_deg": round(error, 2), "move": towards, "by_deg": round(abs(error), 2),
               "bolts": [first, second], "view": VIEW, "known": False}
        know = learned(axis)
        if know:
            # What a turn does depends on whether it carries on the way the
            # last one went or turns back against the slack.
            back = -error / know["deg_per_turn"] * know["last_turn"] < 0
            know = learned(axis, back)
            # Sized by the most a turn has ever moved it, so a turn that does more
            # than usual cannot carry it past the pole: on 1 November 2026 the
            # middle of 0.58 to 1.64° a turn asked for about 2 turns, a turn did
            # 2.22° that night, and 1.5 turns overshot by 1.8°. Short is a top-up.
            turns = -error / know["deg_per_turn"] * abs(know["deg_per_turn"]) / know["high"]
            goes_in = first if turns > 0 else second
            eases = second if turns > 0 else first
            least, most = abs(error) / know["high"], abs(error) / know["low"]
            out.update(known=True, turns=round(abs(turns), 2), tighten=goes_in, loosen=eases,
                       turns_least=round(least, 2), turns_most=round(most, 2), times_seen=know["times"],
                       deg_per_turn=abs(know["deg_per_turn"]), reverses=back,
                       words=f"Ease the {eases} bolt out (anticlockwise) first, then turn the {goes_in} bolt in (clockwise) about "
                             f"{turns_in_words(turns)}"
                             + (f": on this mount a turn has moved it between {know['low']:g}° and {know['high']:g}°, "
                                f"seen {know['times']} times." if know["times"] > 1 else
                                f": on this mount a turn moved it {abs(know['deg_per_turn']):g}°, seen once.")
                             + (" This goes back the other way from the last turn, so the first part may only take up slack."
                                if back else ""))
        else:
            out["words"] = (f"Which bolt moves the axis {towards} on this mount is not known yet. Ease the {second} "
                            f"bolt out (anticlockwise) a little and turn the {first} bolt in (clockwise) a quarter of a turn, then "
                            "measure again with --turned and it will be learned.")
        return out

    az = pair("azimuth", azimuth, "west" if azimuth > 0 else "east")
    az["whole_tripod"] = abs(azimuth) > WHOLE_TRIPOD
    if az["whole_tripod"]:
        # Seen from above, north round to west is anticlockwise.
        way = "anticlockwise" if azimuth > 0 else "clockwise"
        tripod = {"turn_deg": round(abs(azimuth), 1), "way": way}
        words = (f"That is more than the bolts have room for. Centre the azimuth bolts, then turn the whole tripod "
                 f"{abs(azimuth):.0f}° {way}, seen from above")
        if cm_per_degree:
            # Measured on this tripod, which beats the geometry: the feet slide and twist as they go.
            tripod["cm_at_each_foot"] = round(cm_per_degree * abs(azimuth), 1)
        elif feet_apart_cm:
            # Three feet at the corners of a triangle: each is this far from the middle.
            tripod["cm_at_each_foot"] = round(feet_apart_cm / math.sqrt(3) * math.radians(abs(azimuth)), 1)
        if "cm_at_each_foot" in tripod:
            words += (f": all three feet go the same way round the circle they stand on, each about "
                      f"{tripod['cm_at_each_foot']:g} cm along it (not one foot moved and the others left)")
        if feet_apart_cm:
            # Or keep one foot still (a washer glued down) and swing the other two
            # round it: each is a whole spacing from the pivot, so moves farther.
            tripod["cm_pivot_on_one_foot"] = round(feet_apart_cm * math.radians(abs(azimuth)), 1)
            words += (f". Or keep one foot still and swing the tripod round it: the other two feet each about "
                      f"{tripod['cm_pivot_on_one_foot']:g} cm {way}, seen from above")
        az.update(tripod=tripod, words=words + ". Then measure again.")
    alt = pair("altitude", altitude, "down" if altitude > 0 else "up")
    if degrees_per_mark:
        # The scale says the same thing whichever bolt does the work, which the
        # bolts cannot until they have been learned.
        alt["scale_marks"] = round(abs(altitude) / degrees_per_mark, 1)
        scale = (f"Move the axis {alt['move']} {abs(altitude):.1f}°: about {marks_in_words(alt['scale_marks'])} "
                 f"on the latitude scale, where a mark is about {degrees_per_mark:g}°.")
        alt["words"] = scale if not alt["known"] else scale + " " + alt["words"]
    return {"azimuth": az, "altitude": alt, "view": VIEW,
            "first": "Before the first measurement, centre the azimuth bolts: the same length of thread showing on "
                     "each, so there is room to go either way."}


def out_by(azimuth, altitude, latitude):
    """Each axis's error in arcminutes on the sky, and whether it is over
    TARGET_ARCMIN: {"azimuth": (arcmin, over), "altitude": (arcmin, over)}."""
    sizes = {"azimuth": abs(azimuth) * math.cos(math.radians(latitude)) * 60, "altitude": abs(altitude) * 60}
    return {axis: (round(size, 1), size > TARGET_ARCMIN) for axis, size in sizes.items()}


def keep_ekos(scope, site, error):
    """Ekos's own measurement (ekosmount.py bolts; arcminutes, azimuth as the turn of the base, + east and + too high)
    kept as ours is, so readiness, the drift model and the stream have it whichever measured it."""
    azimuth, altitude = error["az"] / 60, error["alt"] / 60
    total = math.hypot(azimuth * math.cos(math.radians(site["latitude"])), altitude)
    kept = {"azimuth_deg": round(azimuth, 3), "altitude_deg": round(altitude, 3), "total_deg": round(total, 3),
            "east_of_north": azimuth > 0, "too_high": altitude > 0, "measured": time.time(), "trusted": True,
            "drift_arcsec_min": round(total * 60 * DRIFT_PER_ARCMIN, 1), "by": "ekos"}
    scope.drift_model(site).set_polar(azimuth, altitude)
    mount.forget_home_measurement()         # a home measured before this may be of a mount since turned
    TRIED_FILE.parent.mkdir(parents=True, exist_ok=True)
    for path in (TRIED_FILE, POLAR_FILE):
        records.write(path, kept, indent=None)
    return kept


def stream_advice(guidance):
    """What to do, for people watching who are not standing behind the
    mount: turns said as clockwise or anticlockwise seen from above, or
    raise and lower; bolts by the side they are on, never left or right."""
    lines = []
    az, alt = guidance["azimuth"], guidance["altitude"]
    for name, pair in (("Azimuth", az), ("Altitude", alt)):
        if name == "Azimuth" and az.get("whole_tripod"):
            tripod = az["tripod"]
            words = f"Turn the whole tripod {tripod['turn_deg']:g}° {tripod['way']}, seen from above"
            if tripod.get("cm_at_each_foot"):
                words += f": about {tripod['cm_at_each_foot']:g} cm at each foot, all three the same way round"
            lines.append(words + ".")
            continue
        if name == "Azimuth":
            way = "anticlockwise" if az["move"] == "west" else "clockwise"
            words = f"Turn the mount {az['by_deg']:.1f}° {way}, seen from above, with the azimuth bolts"
        else:
            words = f"{'Lower' if alt['move'] == 'down' else 'Raise'} the polar axis {alt['by_deg']:.1f}°"
            if alt.get("scale_marks"):
                words += f" (about {marks_in_words(alt['scale_marks'])} on the latitude scale)"
        if pair.get("known"):
            words += (f": the {SIDES[pair['tighten']]} bolt in (clockwise) about {turns_in_words(pair['turns'])}, "
                      f"the {SIDES[pair['loosen']]} bolt eased out (anticlockwise) first")
        if not pair.get("worth_turning", True):
            words += " (within the target already)"
        lines.append(words + ".")
    return lines


def describe(azimuth, altitude):
    """The polar error in words, with what to do to the mount about it."""
    total = math.hypot(azimuth * math.cos(math.radians(55)), altitude)
    return (f"The polar axis is about {total:.1f}° from the pole.\n"
            f"  left-right: it points {abs(azimuth):.1f}° too far "
            f"{'east' if azimuth > 0 else 'west'} of north; swing the mount's north end "
            f"{abs(azimuth):.1f}° to the {'west' if azimuth > 0 else 'east'}\n"
            f"  up-down:    it points {abs(altitude):.1f}° too {'high' if altitude > 0 else 'low'}; "
            f"{'lower' if altitude > 0 else 'raise'} the axis by {abs(altitude):.1f}°")


def broadcast(result):
    """This measurement as a round of tonight's alignment, for the stream:
    "complete" when both axes are within the target, else "adjust", for a
    person to turn what the advice says; a rough one is never either, unless the
    whole tripod is to be turned."""
    if not result["trusted"] and not result["guidance"]["azimuth"].get("whole_tripod"):
        tell(stage="failed", words="Only a rough reading of the axis: it is measured again before any bolt is turned.",
             ended=time.time())
        return
    rounds = rounds_tonight() + [{"total_deg": result["total_deg"], "azimuth_deg": result["azimuth_deg"],
                                  "altitude_deg": result["altitude_deg"], "measured": result["measured"]}]
    guidance = result["guidance"]
    worth = [guidance[axis]["worth_turning"] for axis in ("azimuth", "altitude")]
    tell(stage="adjust" if any(worth) else "complete", rounds=rounds[-20:],
         azimuth_deg=result["azimuth_deg"], altitude_deg=result["altitude_deg"], total_deg=result["total_deg"],
         previous_total_deg=rounds[-2]["total_deg"] if len(rounds) > 1 else None,
         drift_arcsec_min=result["drift_arcsec_min"],
         worth_turning={axis: guidance[axis]["worth_turning"] for axis in ("azimuth", "altitude")},
         limit_deg=round(TARGET_ARCMIN / 60, 3), limit_arcmin=TARGET_ARCMIN,
         advice=stream_advice(guidance), words=None, ended=time.time())


def main():
    # Each line out as it is printed, so a log being tailed (a run left in
    # the background) shows progress, not nothing until the end
    # (18 November 2026: a guiding calibration's log stayed empty for 5 min).
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, ValueError):
        pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="say what it would do; no camera, no mount")
    ap.add_argument("--where", action="store_true",
                    help="the rich star field to start the night from: good to focus on and for this "
                         "check's turns, clear of what is in the way; nothing moves")
    ap.add_argument("--json", action="store_true", help="answer in JSON at the end")
    ap.add_argument("--step", type=float, default=STEP, metavar="DEG",
                    help=f"degrees to turn between photographs, {LEAST:.0f} to {STEP:.0f} (default {STEP:.0f}): "
                         "less when a house or a tree is in the way of the third")
    ap.add_argument("--turned", type=float, nargs=2, metavar=("AZ", "ALT"),
                    help="the turns made since the last measurement, to learn what a turn does on this mount: "
                         "the azimuth pair then the altitude pair, positive for the left bolt and the rear bolt "
                         f"going in (clockwise), {VIEW}; 0 for a pair not touched")
    ap.add_argument("--bolts-changed", nargs=2, metavar=("PAIR", "WORDS"),
                    help="azimuth or altitude, and what was repaired or replaced: the turns learned before it are "
                         "kept but no longer used; nothing is measured or moved")
    ap.add_argument("--cross-check", action="store_true",
                    help="compare with the last measurement from the other side of the meridian (in the last "
                         "two hours, bolts untouched since) and give no advice if the two disagree")
    ap.add_argument("--repeat", type=int, default=1, metavar="N",
                    help=f"measure N times (2 to {MOST_REPEATS}) without touching the bolts, and say how well "
                         "the answers agree")
    ap.add_argument("--toward", type=float, metavar="BEARING",
                    help="with --clearest: a compass bearing the person says is clear; fields within 45° first")
    ap.add_argument("--clearest", action="store_true",
                    help="the rich field furthest above what is in the way, for a look at the sky (do stars "
                         "show at all?), not for this check; nothing moves")
    args = ap.parse_args()
    if args.bolts_changed:
        pair, words = args.bolts_changed
        if pair not in PAIRS:
            ap.error("--bolts-changed is azimuth or altitude, then what was done")
        bolts_changed(pair, words)
        print(f"Noted. What a turn of the {pair} bolts does is learned afresh from the next one.")
        return 0
    if args.clearest:
        settings = config.load()
        found = clearest(settings["site"], settings.get("horizon"), toward=args.toward)
        if not found:
            print(f"Nothing in the list stands {LOOK_MARGIN:g}° clear of what is in the way now.")
            return 0
        for f in found[:4]:
            print(f"{f['field']}: {f['altitude']}° up at bearing {f['bearing']}°, {f['margin']}° above the "
                  "highest reading of what is in the way within 20° of it")
        print(f"  ./ty mount goto \"{found[0]['field']}\"")
        return 0
    if args.where:
        if args.json:
            ap.error("--where prints its own short text")
        settings = config.load()
        found = where(settings["site"], settings.get("horizon"))
        if not found:
            print("No rich field is high enough and clear for the polar turns now: focus on any rich field "
                  "and start the polar check from a star east of the meridian.")
            return 0
        best = found[0]
        print(f"Start from {best['field']}: {best['altitude']}° up, {abs(best['hour_angle_h']):.1f} h "
              f"{'west' if best['hour_angle_h'] > 0 else 'east'} of the meridian; focus there, then "
              "./ty polaralign" + (f" --step {best['step']:g}" if best["step"] < STEP else "") + " from the same place.")
        print(f"  ./ty mount goto \"{best['field']}\"")
        others = ", ".join(f"{f['field']} ({f['altitude']}°" + (f", step {f['step']:g}" if f["step"] < STEP else "")
                           + ")" for f in found[1:5])
        if others:
            print(f"Others: {others}")
        return 0
    return interface.main("polaralign.dry_run" if args.dry_run else "polaralign", lambda: run(args), args.json)


def run(args):
    if mount.motion_locked():
        raise interface.Refusal("MOTION_LOCKED",
                                f"Motion is locked: {mount.motion_locked()}")
    step = getattr(args, "step", STEP)
    if not LEAST <= step <= STEP:
        raise interface.Refusal("INVALID_REQUEST", f"--step is from {LEAST:.0f} to {STEP:.0f} degrees.")
    repeat = getattr(args, "repeat", 1)
    if not 1 <= repeat <= MOST_REPEATS:
        raise interface.Refusal("INVALID_REQUEST", f"--repeat is from 2 to {MOST_REPEATS}.")
    if not args.dry_run:
        import focus
        focus.ready_for_stars()       # star focus before the three pictures (17 December 2026)
    if args.dry_run:
        note = (f"Photographs the sky where the telescope is, slews {step:.0f}° away from the meridian and "
                f"photographs again, then another {step:.0f}°, and returns to where it started. The three "
                "positions are checked against the altitude and meridian limits before the first move."
                + (f" It does that {repeat} times over. Leave the bolts alone throughout." if repeat > 1 else ""))
        print(f"Would move the mount. {note}")
        centre = guidance(0.0, 0.0)["first"]
        return {"would_move": True, "safe": True, "step_deg": step, "repeat": repeat}, [note, centre]
    settings = config.load()
    site = settings["site"]
    scope = mount.Mount()
    if not mount.CLOCK_FILE.exists():
        scope.save_clock(site)      # reading the handset's clock moves nothing
    runs, scatter = [], None
    for n in range(repeat):
        if repeat > 1:
            print(f"Measurement {n + 1} of {repeat}. Leave the bolts alone.", flush=True)
        runs.append(measure(scope, site, step, settings.get("horizon")))
        if repeat > 1:
            az, alt = runs[-1]
            print(f"  {abs(az):.2f}° {'east' if az > 0 else 'west'} of north, {abs(alt):.2f}° too "
                  f"{'high' if alt > 0 else 'low'}", flush=True)
    azimuth, altitude = runs[0]
    if repeat > 1:
        azimuth, altitude, scatter = spread(runs, site["latitude"])
    turned = getattr(args, "turned", None)
    # Kept for each side, for a --cross-check from the other.
    side = "flipped" if mount.over_pole(scope.axes()[1]) else "normal"
    try:
        sides = json.loads(SIDES_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        sides = {}
    other = sides.get("normal" if side == "flipped" else "flipped")
    if turned and any(turned):
        other = None        # measured before the turns: it is a different axis now
    if other and time.time() - other.get("measured", 0) > CROSS_WITHIN:
        # Older than this, nobody can say the bolts and tripod stayed put
        # without a --turned (PA-08): measure the other side again.
        print(f"(The other side's measurement is {(time.time() - other['measured']) / 3600:.1f} h old: "
              "not compared with.)")
        other = None
    # Trusted only from turns long enough and, repeated, answers that agree
    # (5 December 2026: 5° readings wandered by 4° and fed the drift model,
    # the bolt record and the advice alike). An untrusted one is still said,
    # as rough, but changes nothing kept.
    trusted = step >= SHORT_STEP and (repeat == 1 or scatter is None or scatter <= TRUSTED_SCATTER)
    if turned and any(turned):
        sides = {}
    if trusted:
        sides[side] = {"azimuth_deg": azimuth, "altitude_deg": altitude, "measured": time.time()}
    SIDES_FILE.parent.mkdir(parents=True, exist_ok=True)
    records.write(SIDES_FILE, sides, indent=None)
    checked = None
    if getattr(args, "cross_check", False):
        if not other or time.time() - other["measured"] > LEARN_WITHIN:
            print("\nNo measurement from the other side of the meridian in the last hour with the bolts "
                  "untouched since, so nothing to check this one against. Leave the bolts alone, go to a "
                  "target on the other side (the tube swings over the pole) and run --cross-check there.")
        else:
            agree, gap, mid_az, mid_alt = cross_check((azimuth, altitude),
                                                      (other["azimuth_deg"], other["altitude_deg"]),
                                                      site["latitude"])
            checked = {"agree": agree, "apart_deg": round(gap, 2),
                       "other_side": {k: round(other[k], 2) for k in ("azimuth_deg", "altitude_deg")}}
            print(f"\nThe other side of the meridian measured {describe(other['azimuth_deg'], other['altitude_deg'])}"
                  f"\nThe two are {gap:.2f}° apart.")
            if not agree:
                print(f"That is more than {CROSS_LIMIT:.0f}°: they are not measuring the same axis, so something "
                      "in the measurement is wrong. No adjustment is advised. Check that nothing touched the "
                      "mount between them, and measure both sides again.")
                tell(stage="failed", words=f"The two sides of the meridian disagreed by {gap:.1f}°, so no "
                                           "adjustment is advised: both are measured again.", ended=time.time())
                return {"azimuth_deg": round(azimuth, 2), "altitude_deg": round(altitude, 2),
                        "cross_check": checked, "advice": None, "measured": time.time()}
            azimuth, altitude = mid_az, mid_alt
            print("They agree; the advice below is for the axis between them.")
    if trusted:
        # Keep it: the drift it causes can now be predicted anywhere in the sky.
        scope.drift_model(site).set_polar(azimuth, altitude)
    else:
        print("Not trusted (turns under "
              f"{SHORT_STEP:g}° or repeats scattered over {TRUSTED_SCATTER:g}°): the drift model and the "
              "bolt record are left as they were.")
    words = describe(azimuth, altitude)
    print("\n" + words)
    total = math.hypot(azimuth * math.cos(math.radians(site["latitude"])), altitude)
    result = {"azimuth_deg": round(azimuth, 2), "altitude_deg": round(altitude, 2), "total_deg": round(total, 2),
              "east_of_north": azimuth > 0, "too_high": altitude > 0, "advice": words, "measured": time.time(),
              "trusted": trusted, "drift_arcsec_min": round(total * 60 * DRIFT_PER_ARCMIN, 1)}
    if repeat > 1:
        result["spread_deg"] = round(scatter, 3)
    if checked:
        result["cross_check"] = checked
    # The pictures also say something about home, at no cost: a miss bigger
    # than the polar error and the tube can explain is home set wrong.
    hint = home_hint(LAST_AIMS["aims"], LAST_AIMS["dec"], total) if repeat == 1 else None
    if hint is not None:
        result["home_out_at_least_deg"] = {"ra_axis": round(hint[0], 2), "dec_axis": round(hint[1], 2)}
        if max(hint) > 0:
            out = " and ".join(f"{v:.1f}° on the {axis} axis" for axis, v in (("RA", hint[0]), ("Dec", hint[1]))
                               if round(v, 1) > 0)
            print(f"\nThe pictures also miss where the mount aimed by more than this polar error and the tube can "
                  f"explain: home looks out by at least {out or 'a little'}. Once the polar axis is done: "
                  "./ty mount findhome, and if it is accepted, ./ty mount truehome --dry-run, then "
                  "./ty mount truehome. (19 November 2026: at least 0.2° on Dec here; findhome found 0.52° "
                  "and 1.11°.)")
    # A home measured before this is of a mount that may have been turned
    # since, by the bolts or the tripod: set aside, never acted on.
    mount.forget_home_measurement()
    # What the turns made since the last measurement did, if they were given.
    if step < SHORT_STEP:
        print(f"Turns of {step:g}° are too short to trust this to a bolt turn: a little Dec slack reads as "
              "degrees of polar error. Rough only; ./ty mount findhome measures it from eight places.")
    if turned and any(turned) and trusted:
        try:
            before = json.loads(POLAR_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            before = None
        if (before and before.get("trusted", True) and time.time() - before.get("measured", 0) <= LEARN_WITHIN
                and before.get("measured", 0) >= tried_at()):
            for axis, turn in learn(before, result, turned):
                first, second = PAIRS[axis]
                per_turn = turn["deg_per_turn"]
                if turn["says"] == "counted":
                    print(f"Learned: a turn of the {axis} bolts moved the axis {abs(per_turn):.2f}° "
                          f"({first if per_turn > 0 else second} bolt in moves it "
                          f"{('east' if axis == 'azimuth' else 'up')}).")
                else:
                    print(f"The {axis} turn moved the axis {turn['moved_deg']:+.2f}°: {turn['says']}. Kept, not learned "
                          "from. The bolt may only have taken up slack or not bitten, the mount may still be settling, or "
                          "the other bolt of the pair went in; measure once more before the next turn.")
        else:
            print("Nothing learned from --turned: no trusted measurement in the last two hours, with none but this "
                  "since, to compare with.")
    result["guidance"] = for_mount(azimuth, altitude, settings)
    for axis, (arcmin, over) in out_by(azimuth, altitude, site["latitude"]).items():
        pair = result["guidance"][axis]
        pair.update(arcmin=arcmin, worth_turning=over)
        if not trusted and not pair.get("whole_tripod"):
            # A rough reading is enough to swing a tripod by, never to turn a bolt by.
            pair.update(known=False, worth_turning=False,
                        words=f"The {axis} reading is rough: measure again with --step 20 before turning a bolt.")
        elif arcmin < 1:        # finer than a bolt can be turned, or this can measure
            pair["words"] = f"{axis.capitalize()}: within 1' of the pole. Nothing to turn."
        elif not over:
            # The turn is still said: the person decides (20 November 2026).
            pair["words"] += f" ({arcmin:g}', within the {TARGET_ARCMIN:g}' that guided frames need: leave it.)"
        print("  " + pair["words"])
    print(f"  Left as it is, stars drift in Dec by up to {result['drift_arcsec_min']:g}\"/min.")
    print(f"  (Left and right: {VIEW}. Rear is the south bolt, front the north one.)")
    broadcast(result)
    kept = dict(result)
    kept.pop("guidance")
    if repeat > 1:
        result["runs"] = [{"azimuth_deg": round(az, 3), "altitude_deg": round(alt, 3)} for az, alt in runs]
        kept["repeats"] = repeat
        print(f"\nOver {repeat} measurements with nothing changed, the answers scatter by {scatter:.2f}° "
              "(one standard deviation). "
              + ("A turn of the bolts smaller than that cannot be told from the scatter."
                 if scatter < total else
                 "That is as large as the error itself: the axis is as close as this can measure."))
    # A single measurement keeps no scatter: an earlier --repeat's was of
    # another night's sky and mount (PA-08).
    kept.pop("advice")
    TRIED_FILE.parent.mkdir(parents=True, exist_ok=True)
    records.write(TRIED_FILE, kept, indent=None)
    if trusted:
        records.write(POLAR_FILE, kept, indent=None)
    print("Adjust and measure again, or leave it: the mount can cancel the drift it causes (./ty mount drift).")
    return result


if __name__ == "__main__":
    main()
