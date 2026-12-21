"""Guider calibration on a pretend guide camera whose Dec drive has the
slack measured on 5 December 2026 (north takes up ~170", a reversal loses
~570"): which pulses calibration sends, what it keeps, and that a failure
keeps the last good calibration. No camera, no mount."""
import numpy as np
import pytest

import guider


@pytest.fixture(autouse=True)
def no_real_mount(monkeypatch):
    """Never the real mount from a test: the fast crossing off and its mover
    refused unless a test puts in its own (6 December 2026: with the
    crossing on, a test reached for the mount's link)."""
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", None)

    def refuse():
        raise AssertionError("a test reached for the real mount")
    monkeypatch.setattr(guider, "fast_mover", lambda held=None: refuse() if guider.FAST_SLACK_RATE else None)

NOISE = np.random.default_rng(1)


class SlackyMount:
    """A star on a guide frame. RA follows at once; Dec through a slack of
    `lash` arcsec: the gear turns at the guide rate, the tube follows only
    once the gear has crossed the gap. `drift` is the star's own Dec drift,
    "/s along north."""

    def __init__(self, lash=570.0, north_engaged=170.0, rate=guider.GUIDE_RATE, drift=0.0, dec_dead=False):
        self.rate, self.lash, self.drift, self.dec_dead = rate, lash, drift, dec_dead
        self.gear = -north_engaged          # the tube moves north once the gear passes 0
        self.low, self.high = -lash, 0.0    # the gap the gear moves in without the tube
        self.tube_dec = 0.0                 # arcsec
        self.ra = 0.0
        self.t = 0.0
        self.pulses = []

    def pulse(self, direction, seconds):
        self.pulses.append(direction)
        amount = self.rate * seconds
        self.t += seconds
        if direction in ("west", "east"):
            self.ra += amount if direction == "west" else -amount
            return
        if self.dec_dead:
            return
        self.gear += amount if direction == "north" else -amount
        if self.gear > self.high:
            self.tube_dec += self.gear - self.high
            self.high, self.low = self.gear, self.gear - self.lash
        elif self.gear < self.low:
            self.tube_dec -= self.low - self.gear
            self.low, self.high = self.gear, self.gear + self.lash

    def timed_frame(self, seconds, gain=None):
        self.t += seconds
        x = 200 + self.ra / guider.SCALE
        y = 200 - (self.tube_dec + self.drift * self.t) / guider.SCALE
        yy, xx = np.mgrid[0:400, 0:400]
        frame = 20 + 150 * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 1.5 ** 2))
        return (frame + NOISE.normal(0, 2, frame.shape)).astype(np.float32), {"mid": self.t - seconds / 2}


@pytest.fixture
def kept(monkeypatch, tmp_path):
    monkeypatch.setattr(guider, "CAL_FILE", tmp_path / "guide-cal.json")
    monkeypatch.setattr(guider, "CAL_STEPS_FILE", tmp_path / "guide-cal-steps.json")
    monkeypatch.setattr(guider, "motion_check", lambda: None)
    return tmp_path / "guide-cal.json"


def calibrate(cam, **kw):
    return guider.calibrate(cam, 1.0, 40.0, False, say=lambda *_: None, **kw)


def test_known_slack_sends_no_south(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "2026-12-05", "side": side})
    cam = SlackyMount()
    cal = calibrate(cam)
    assert "south" not in cam.pulses
    assert cal["dec_works"] == "north" and cal["dec_mechanical"]["lost_arcsec"] == 569.0
    assert kept.exists()


def test_asked_north_only_sends_no_south(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cam = SlackyMount()
    cal = calibrate(cam, one_way="north")
    assert "south" not in cam.pulses and cal["dec_works"] == "north"


def test_south_tried_then_north_taken_up_again(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cam = SlackyMount()
    cal = calibrate(cam)
    assert "south" in cam.pulses and cal["dec_works"] == "north"
    last_south = max(i for i, p in enumerate(cam.pulses) if p == "south")
    after = cam.pulses[last_south + 1:]
    assert after and set(after) == {"north"}
    assert cam.gear >= cam.high - 1e-6      # engaged north again: the tube is at the gear


def test_skewed_north_is_still_guided(monkeypatch, kept):
    """North at 45 degrees to west: still guided north as measured, never
    Dec left unguided (the owner, 5 December 2026)."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    monkeypatch.setattr(SlackyMount, "timed_frame", lambda self, s, g=None: _skewed(self, s))
    cal = calibrate(SlackyMount())
    assert cal["dec_works"] in ("north", "south")      # guided one way, whichever the drift needs
    assert abs(cal["axes_apart_deg"] - 90) > 10


def _skewed(cam, seconds):
    cam.t += seconds
    d = cam.tube_dec / guider.SCALE
    x, y = 200 + cam.ra / guider.SCALE + 0.7 * d, 200 - 0.7 * d
    yy, xx = np.mgrid[0:400, 0:400]
    frame = 20 + 150 * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 1.5 ** 2))
    return (frame + NOISE.normal(0, 2, frame.shape)).astype(np.float32), {"mid": cam.t - seconds / 2}


def test_drift_north_is_guided_south(monkeypatch, kept):
    """A drift that needs south corrections: the slack is crossed once to
    the south side and Dec guided south only (6 December 2026, M31)."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cam = SlackyMount(drift=0.2)
    cal = calibrate(cam)
    assert cal["dec_works"] == "south" and cal["dec_viable"] is True
    first_south = cam.pulses.index("south")
    assert "north" not in cam.pulses[first_south:]
    assert cam.gear <= cam.low + 1e-6          # engaged south: the tube follows the gear
    s, n = cal["columns"]["south"], cal["columns"]["north"]
    assert abs(s[0] + n[0]) < 1e-9 and abs(s[1] + n[1]) < 1e-9
    assert s[1] > 0                            # south moves the star down the frame (y up)


def test_asked_north_stays_north_against_the_drift(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cal = calibrate(SlackyMount(drift=0.2), one_way="north")
    assert cal["dec_works"] == "north" and cal["dec_viable"] is False


def test_reuse_refused_after_the_drive_changed(monkeypatch, kept):
    import mount
    monkeypatch.setattr(mount, "DEC_TESTS", kept.parent / "dec-tests.jsonl")
    cal = {"made": "2026-12-05T18:00:00+00:00"}
    mount.dec_changed("rebuilt")
    cols, why = guider.reuse(cal, 40.0, False)
    assert cols is None and "changed" in why


class GoesDeadAfterSouth(SlackyMount):
    """South tried, and then Dec stops answering: re-engagement must fail."""

    def pulse(self, direction, seconds):
        if direction == "south":
            self.dec_dead_next = True
        elif direction == "north" and getattr(self, "dec_dead_next", False):
            self.dec_dead = True
        super().pulse(direction, seconds)


def test_reengagement_exhausted_fails_and_keeps_the_last(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    kept.write_text('{"made": "earlier", "good": true}')
    with pytest.raises(guider.Fault):
        calibrate(GoesDeadAfterSouth())
    assert '"good": true' in kept.read_text()


def test_one_way_verify_of_two_way_calibration_sends_no_south(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cal = calibrate(SlackyMount(lash=5.0, north_engaged=5.0))     # a drive that works both ways
    assert cal.get("dec_guided", True)
    cols, _ = guider.reuse(cal, 40.0, False)
    cam = SlackyMount(lash=5.0, north_engaged=5.0)
    ok, why = guider.verify(cam, 1.0, cal, cols, False, say=lambda *_: None, one_way="north")
    assert ok, why
    assert "south" not in cam.pulses and "north" in cam.pulses
    assert cal["dec_viable"] is True


def test_verify_rejudges_the_drift(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cal = calibrate(SlackyMount())
    assert cal["dec_viable"] is True
    cols, _ = guider.reuse(cal, 40.0, False)
    cam = SlackyMount(drift=0.2)
    ok, why = guider.verify(cam, 1.0, cal, cols, False, say=lambda *_: None)
    # The drift needs south: Dec turned round on the reuse, RA kept, no full calibration.
    assert ok, why
    assert cal["dec_works"] == "south" and cal["dec_viable"] is True
    assert cam.gear <= cam.low + 1e-6
    assert "north" not in cam.pulses[cam.pulses.index("south"):]


def test_supervisor_warns_of_dec_smear(monkeypatch, kept):
    kept.write_text('{"dec_viable": false, "dec_drift_arcsec_s": 0.2, "dec_viability": "drifts"}')
    said = []
    sup = guider.Supervisor(exposure=60, say=said.append)
    sup.dec_outlook()
    assert sup.dec_viable is False and any("12\"" in s for s in said)


def test_missing_solves_counted_by_the_pulses_they_cover(monkeypatch, tmp_path):
    import json
    import mount
    monkeypatch.setattr(mount, "DEC_TESTS", tmp_path / "dec-tests.jsonl")
    each = 11.2
    # Plus: pulse 2 failed, so pulse 3's reading holds two pulses' motion.
    plus = [{"way": "plus", "pulse": 1, "moved_arcsec": 11.2, "covers": 1},
            {"way": "plus", "pulse": 3, "moved_arcsec": 22.4, "covers": 2}]
    # Minus: the first reading crosses the reversal (plus's last solve failed): ambiguous.
    minus = [{"way": "minus", "pulse": 1, "moved_arcsec": 5.0, "covers": 1, "ambiguous": True},
             {"way": "minus", "pulse": 2, "moved_arcsec": -1.0, "covers": 1},
             {"way": "minus", "pulse": 3, "moved_arcsec": -1.0, "covers": 1}]
    mount.keep_dec_test({"drift_arcsec_s": 0.0, "pulse_arcsec": each, "readings": plus + minus},
                        7.5, 1.5, "east", commanded=3)
    ways = json.loads((tmp_path / "dec-tests.jsonl").read_text())["ways"]
    assert ways["plus"]["covered"] == 3 and abs(ways["plus"]["lost_arcsec"]) < 0.1
    assert ways["minus"]["ambiguous"] == 1 and ways["minus"]["covered"] == 2
    assert abs(ways["minus"]["lost_arcsec"] - (2 * each - 2.0)) < 0.1


def test_a_south_calibration_is_reused_south(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cal = calibrate(SlackyMount(drift=0.2))
    assert cal["dec_works"] == "south"
    cols, _ = guider.reuse(cal, 40.0, False)
    cam = SlackyMount(drift=0.2)
    ok, why = guider.verify(cam, 1.0, cal, cols, False, say=lambda *_: None)
    assert ok, why
    assert "north" not in cam.pulses[cam.pulses.index("south"):]


def test_slack_crossed_in_long_steps(monkeypatch, kept):
    """570" of slack crossed in 5 s steps until the star moves: far fewer
    frames than 1.5 s steps (6 December 2026)."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cam = SlackyMount(drift=0.2)
    frames = []
    real = cam.timed_frame
    cam.timed_frame = lambda s, g=None: (frames.append(1), real(s, g))[1]
    cal = calibrate(cam)
    assert cal["dec_works"] == "south"
    assert len(frames) < 120


def test_slack_crossing_is_capped_and_kept(monkeypatch, kept):
    """A Dec that never moves the star gets at most SLACK_MOST_S of pulses
    (G20), and each crossing is kept beside the calibration (G14)."""
    import json
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cam = SlackyMount(dec_dead=True)
    c = guider.Calibrator(cam, 1.0, None, lambda *_: None, None)
    c.where = (200.0, 200.0)
    assert guider.cross(c, "north", "test") is False
    rows = [json.loads(x) for x in (kept.parent / "dec-crossings.jsonl").read_text().splitlines()]
    assert rows[-1]["pulsed_s"] <= guider.SLACK_MOST_S and rows[-1]["moved"] is False


def test_turn_across_a_flip_is_not_turned_twice(monkeypatch, kept):
    """A Dec turn measured across the pier, with Dec negated by the flip, is
    kept in the calibration's own frame, so reuse() gives it back as
    measured (G22)."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cal = calibrate(SlackyMount())                  # east of the pier (west False), north
    cal["dec_after_flip"] = "negated"
    cols, _ = guider.reuse(cal, 40.0, True)         # used west of the pier
    ok, why = guider.verify(Flipped(drift=0.2), 1.0, cal, cols, True, say=lambda *_: None)
    assert ok, why
    assert cal["dec_works"] == "south"
    again, _ = guider.reuse(cal, 40.0, True)
    assert np.allclose(again["south"], cols["south"])


class Flipped(SlackyMount):
    """The same mount seen across the pier: the camera half round, so the
    picture is turned 180 degrees (RA and Dec both reversed on the frame)."""

    def timed_frame(self, seconds, gain=None):
        frame, info = SlackyMount.timed_frame(self, seconds, gain)
        return frame[::-1, ::-1].copy(), info


class NorthDead(SlackyMount):
    """North pulses never reach the tube; south does (G05)."""

    def pulse(self, direction, seconds):
        if direction == "north":
            self.pulses.append(direction)
            self.t += seconds
            return
        super().pulse(direction, seconds)


def test_north_dead_south_guided(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cal = calibrate(NorthDead())
    assert cal["dec_works"] == "south" and cal["dec_rate"] > 5


def test_small_sure_drift_chooses_its_way(monkeypatch, kept):
    """0.03"/s needing south (M31, 6 December 2026) is under 'negligible'
    but sure enough to choose south (G03)."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cal = calibrate(SlackyMount(drift=0.06))
    assert cal["dec_works"] == "south"


def _fast(monkeypatch, cam, rate=120.0):
    """The guider's fast crossing on the pretend mount: the mount's own move
    stood in for by the same gear model, at `rate`."""
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", rate)
    moves = []

    def mover(held=None):
        def move(way, seconds):
            moves.append((way, seconds))
            before = cam.gear
            cam.pulse(way, seconds * rate / cam.rate)
            return abs(cam.gear - before)
        return move
    monkeypatch.setattr(guider, "fast_mover", mover)
    return moves


def test_fast_crossing_turns_dec_south(monkeypatch, kept):
    import json
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cam = SlackyMount(drift=0.2)
    moves = _fast(monkeypatch, cam)
    cal = calibrate(cam)
    assert cal["dec_works"] == "south" and moves and {w for w, _ in moves} <= {"north", "south"}
    rows = [json.loads(x) for x in (kept.parent / "dec-crossings.jsonl").read_text().splitlines()]
    fast = [r for r in rows if r.get("fast_rate")]
    assert fast and all(r["counted_arcsec"] >= 0 for r in fast)
    south = [r for r in fast if r["way"] == "south"][-1]
    assert south["moved"] and south["steps"] <= 12            # 570" in 60" looks


def test_fast_crossing_takes_a_stop_first(monkeypatch, kept):
    cam = SlackyMount()
    moves = _fast(monkeypatch, cam)
    c = guider.Calibrator(cam, 1.0, None, lambda *_: None, None)
    c.where = (200.0, 200.0)

    def stop():
        raise guider.StopRequested({"order": "stop"})
    c.tick = stop
    with pytest.raises(guider.StopRequested):
        guider.cross(c, "south", "test")
    assert not moves


def test_fast_crossing_dead_dec_is_bounded(monkeypatch, kept):
    cam = SlackyMount(dec_dead=True)
    moves = _fast(monkeypatch, cam)
    c = guider.Calibrator(cam, 1.0, None, lambda *_: None, None)
    c.where = (200.0, 200.0)
    assert guider.cross(c, "south", "test") is False
    assert sum(s for _, s in moves) * 120 <= guider.SLACK_MOST_S * guider.GUIDE_RATE + 60


def test_north_dead_north_only_asked_stays_ra_only(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    cal = calibrate(NorthDead(), one_way="north")
    assert cal.get("dec_works") != "south"


def test_north_dead_slow_south_not_used(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: None)
    monkeypatch.setattr(guider, "SOUTH_SLOWEST", 5.0)          # any south rate counts as too slow
    cal = calibrate(NorthDead())
    assert cal.get("dec_works") != "south"


def test_fast_reversal_sends_the_predicted_slack_first(monkeypatch, kept):
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    monkeypatch.setattr(guider, "predicted_slack", lambda west, way: 400.0)
    cam = SlackyMount(drift=0.2)
    moves = _fast(monkeypatch, cam)
    cal = calibrate(cam)
    assert cal["dec_works"] == "south"
    assert any(abs(s * 120 - 400) < 1 for _, s in moves)          # one blind move of the predicted slack


def test_no_blind_move_after_a_failed_turn(monkeypatch, kept):
    calls = []
    monkeypatch.setattr(guider, "cross", lambda c, way, why, **kw: calls.append(kw.get("reversal")) or False)
    c = guider.Calibrator(SlackyMount(), 1.0, None, lambda *_: None, None)
    guider.engage(c, "north", 1.5, (0.0, 1.0), 5.0, 10, west=False, reversal=False)
    assert calls == [False]


def test_predicted_slack_motor_direction(monkeypatch):
    import mount
    seen = []
    monkeypatch.setattr(mount, "dec_blind", lambda side, motor, rate: seen.append((side, motor)) or 1)
    for west in (False, True):
        for way in ("north", "south"):
            guider.predicted_slack(west, way)
    # ST4 north turned the Dec motor plus west of the pier (6 December 2026);
    # east not measured, so nothing predicted there.
    assert seen == [("west", "plus"), ("west", "minus")]
    assert guider.predicted_slack(None, "north") is None


def test_fast_move_refused_falls_back_to_guide_pulses(monkeypatch, kept):
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", 120.0)

    def mover(held=None):
        def move(way, seconds):
            raise RuntimeError("MOUNT_IN_USE")
        return move
    monkeypatch.setattr(guider, "fast_mover", mover)
    cam = SlackyMount()
    c = guider.Calibrator(cam, 1.0, None, lambda *_: None, None)
    c.where = (200.0, 200.0)
    assert guider.cross(c, "north", "test") is True


REAL_FAST_MOVER = guider.fast_mover     # taken at import, before the fixture replaces it


def test_fast_mover_uses_the_guiders_own_mount(monkeypatch):
    """Over the mount's link the guider already holds the port: the fast
    crossing must use that mount, never open a second (16 December 2026)."""
    import mount

    class Held:
        def axes(self):
            return (0.0, 120.0)

        def let_go(self):
            pass

    def no_second(*a, **k):
        raise AssertionError("a second Mount was opened")
    monkeypatch.setattr(mount, "Mount", no_second)
    monkeypatch.setattr(guider, "PATH", "mount")
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", 120.0)
    assert REAL_FAST_MOVER(Held()) is not None


def _along_ra(cam, seconds):
    cam.t += seconds
    d = cam.tube_dec / guider.SCALE
    x, y = 200 + cam.ra / guider.SCALE + 0.99 * d, 200 - 0.1 * d
    yy, xx = np.mgrid[0:400, 0:400]
    frame = 20 + 150 * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 1.5 ** 2))
    return (frame + NOISE.normal(0, 2, frame.shape)).astype(np.float32), {"mid": cam.t - seconds / 2}


def test_north_along_ra_is_refused(monkeypatch, kept):
    """North moving the star along RA (16 December 2026: 1 degree apart, a
    runaway in 10 frames) is not a Dec calibration: RA only, said so."""
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    monkeypatch.setattr(SlackyMount, "timed_frame", lambda self, s, g=None: _along_ra(self, s))
    try:
        cal = calibrate(SlackyMount())
    except guider.Fault:
        return                      # refused outright is as good
    assert "dec_works" not in cal and cal.get("dec_guided") is False


def test_fast_mover_pulses_dec_on_the_held_mount(monkeypatch):
    """The mover returned sends one Dec move on the guider's own mount, the
    motor's way for north on this side, at FAST_SLACK_RATE for the time asked,
    and returns what the motor counted."""
    import mount

    class Held:
        def __init__(self):
            self.dec, self.sent = 120.0, []

        def axes(self):
            return (0.0, self.dec)

        def pulse(self, axis, rate, seconds, creep=0.0, most=None):
            self.sent.append((axis, rate, seconds))
            self.dec += rate * seconds / 3600

        def let_go(self):
            pass

    monkeypatch.setattr(mount, "Mount", lambda *a, **k: (_ for _ in ()).throw(AssertionError("second Mount")))
    monkeypatch.setattr(guider, "PATH", "mount")
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", 120.0)
    monkeypatch.setattr(guider, "motion_check", lambda: None)
    held = Held()
    move = REAL_FAST_MOVER(held)
    counted = move("north", 0.5)
    (axis, rate, seconds), = held.sent
    assert axis == mount.DEC and seconds == 0.5
    assert rate == guider.north_motor(True) * 120.0        # west of the pier (Dec past 90)
    assert abs(counted - 60.0) < 0.01


def _field(*stars):
    import numpy as np
    yy, xx = np.mgrid[0:80, 0:80]
    frame = 10 + np.random.default_rng(1).normal(0, 1.2, (80, 80))
    for x, y, peak in stars:
        frame = frame + peak * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * 1.1 ** 2))
    return np.clip(frame, 0, 255).astype("uint8")


def test_a_faint_neighbour_is_not_taken_for_a_second_guide_star():
    import math

    import guider
    for k in range(60):
        a = k * math.pi / 30
        for apart in (6, 7, 8, 9):
            frame = _field((40, 40, 150), (40 + apart * math.cos(a), 40 + apart * math.sin(a), 15))
            star, why = guider.follow(frame, (41, 40.5))
            assert star is not None, (apart, k, why)
            assert math.hypot(star.x - 40, star.y - 40) < 1


def test_two_real_stars_about_as_near_are_still_refused():
    import guider
    star, why = guider.follow(_field((35, 40, 120), (45, 40, 120)), (40, 40))
    assert star is None and "not guessing" in why


class FlippedMount(SlackyMount):
    """The same mount with the tube over to the other side of the pier: the
    guide camera turned half round, so a west pulse moves the star the other
    way on the frame."""

    def pulse(self, direction, seconds):
        swap = {"west": "east", "east": "west"}
        super().pulse(swap.get(direction, direction), seconds)


def test_across_the_pier_ra_is_kept_and_only_dec_measured(monkeypatch, kept):
    """A01: a one-way calibration east of the pier, then the tube west of it:
    RA comes from the old calibration turned round and checked with a few
    steps, not measured again; Dec is measured."""
    first = calibrate(SlackyMount(), one_way="north")
    assert not first["dec_guided"]
    assert guider.dec_limited_stale(first, True) == guider.PIER_STALE
    ra = guider.ra_across_pier(first, 40.0, True)
    assert ra is not None
    cam = FlippedMount()
    second = guider.calibrate(cam, 1.0, 40.0, True, say=lambda *_: None, one_way="north", ra=ra)
    assert cam.pulses.count("west") == guider.RA_CHECK_STEPS
    assert any("RA kept" in n for n in second["notes"])
    assert second["columns"]["north"] is not None


def test_across_the_pier_ra_that_does_not_check_is_measured(monkeypatch, kept):
    """The kept RA is only a guess until checked: a camera that did not turn
    (the side read wrong) has RA measured again in full."""
    first = calibrate(SlackyMount(), one_way="north")
    ra = guider.ra_across_pier(first, 40.0, True)
    cam = SlackyMount()                       # not turned: west goes the old way
    second = guider.calibrate(cam, 1.0, 40.0, True, say=lambda *_: None, one_way="north", ra=ra)
    assert cam.pulses.count("west") > guider.RA_CHECK_STEPS
    assert not any("RA kept" in n for n in second["notes"])


def test_same_side_or_two_way_calibration_keeps_no_ra(kept):
    first = calibrate(SlackyMount(), one_way="north")
    assert guider.ra_across_pier(first, 40.0, False) is None
    assert guider.ra_across_pier({**first, "dec_guided": True}, 40.0, True) is None


def test_a_check_lost_to_cloud_waits_and_checks_again():
    """A02: a check whose star vanished is tried again, not given up."""
    tries = []

    def check():
        tries.append(1)
        if len(tries) < 3:
            raise guider.Fault("The star was lost during calibration: no star in the window.")
        return True, "checked"
    assert guider.check_through_cloud(check, lambda: None, lambda *_: None, sleep=lambda s: None) == (True, "checked")
    assert len(tries) == 3


def test_a_check_lost_another_way_fails_at_once_and_faults_still_raise():
    tries = []

    def wandered():
        tries.append(1)
        raise guider.Fault("The star was lost during calibration: two stars about as near (1.0 and 1.2 px).")
    ok, why = guider.check_through_cloud(wandered, lambda: None, lambda *_: None, sleep=lambda s: None)
    assert not ok and len(tries) == 1

    def link():
        raise guider.Fault("the mount did not answer")
    with pytest.raises(guider.Fault):
        guider.check_through_cloud(link, lambda: None, lambda *_: None, sleep=lambda s: None)


def test_a_check_still_clouded_gives_up_after_its_tries():
    tries = []

    def cloud():
        tries.append(1)
        raise guider.Fault("The star was lost during calibration: no star in the window.")
    ok, _ = guider.check_through_cloud(cloud, lambda: None, lambda *_: None, sleep=lambda s: None)
    assert not ok and len(tries) == guider.CHECK_CLOUD_TRIES + 1


def test_a_rate_far_from_the_guide_rate_is_refused():
    """A09: 32-41"/s at a guide rate of 7.1 (16-17 December) is refused;
    10.8 (20 December) is kept."""
    guider.rate_plausible("RA", 10.8, 7.1)
    with pytest.raises(guider.Fault):
        guider.rate_plausible("RA", 32.5, 7.1)


def test_an_impossible_drift_does_not_choose_decs_way():
    """A04: 706"/min under cloud is not a drift."""
    assert guider.drift_sure({"dec_drift_arcsec_s": 0.05})
    assert not guider.drift_sure({"dec_drift_arcsec_s": 706 / 60})


def test_fast_crossing_carries_on_past_the_first_creep(monkeypatch, kept):
    """A03/A07: fast, the crossing goes on past the star's first movement
    until a step moves it at the fast rate, then the three-step rule confirms."""
    import json
    monkeypatch.setattr(guider, "mount_lash", lambda side: {"lost_arcsec": 569.0, "when": "x", "side": side})
    cam = SlackyMount(drift=0.2)
    _fast(monkeypatch, cam)
    calibrate(cam)
    rows = [json.loads(x) for x in (kept.parent / "dec-crossings.jsonl").read_text().splitlines()]
    fast = [r for r in rows if r.get("fast_rate") and r["moved"]]
    assert fast and all(r["engaged_fast"] for r in fast)
