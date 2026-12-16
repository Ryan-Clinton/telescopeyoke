"""One-way Dec guiding adds up north corrections all night by design: the
signed-correction limit does not end it; it still ends two-way guiding
(5 December 2026, M31 stopped at 10'). No hardware.

Run: python3 -m pytest tests/test_one_way_sum.py"""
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

COLS = {"west": [1.0, 0.0], "east": [-1.0, 0.0], "north": [0.0, 1.0], "south": [0.0, -1.0]}


def push_north_for_a_long_time(c):
    for _ in range(400):
        c.pulses([0.0, -2.0])      # the star south of the lock: wants north
        c.saturated = {"RA": (1, 0), "Dec": (1, 0)}


def test_one_way_north_is_not_stopped_by_its_sum():
    c = guider.Controller(COLS, one_way="north", exposure=2.0)
    push_north_for_a_long_time(c)
    assert abs(c.sent["Dec"]) > guider.CORRECTION_FAULT


def test_two_way_still_stopped_by_its_sum():
    c = guider.Controller(COLS, exposure=2.0)
    with pytest.raises(guider.Fault):
        push_north_for_a_long_time(c)


def test_restarts_allowed_until_they_come_too_often():
    hour = guider.RESTART_WINDOW_S
    assert guider.may_restart([], 0.0)
    assert guider.may_restart([0.0, 10.0, 20.0], 30.0)
    assert not guider.may_restart([0.0, 10.0, 20.0, 30.0], 40.0)
    assert guider.may_restart([0.0, 10.0, 20.0, 30.0], hour + 5.0)    # the old ones have aged out


class _Sup:
    """Just enough of a Supervisor for reengage_dec."""
    reengage_dec = guider.Supervisor.reengage_dec

    def __init__(self):
        self.active, self.launched_at, self.said, self.launches = True, -10_000.0, [], 0

    def say(self, line):
        self.said.append(line)

    def end_launched(self):
        pass

    def creep_off(self):
        pass

    def launch(self, timeout):
        self.launches += 1
        self.launched_at = -10_000.0
        self.active = True


def test_ra_only_is_measured_again_within_a_bound(tmp_path, monkeypatch):
    monkeypatch.setattr(guider, "CAL_FILE", tmp_path / "guide-cal.json")
    monkeypatch.setattr(guider, "load_calibration", lambda: {"dec_guided": False, "dec_rate": None})
    s = _Sup()
    for _ in range(5):
        s.reengage_dec()
    assert s.launches == guider.REENGAGES_PER_WINDOW


def test_dec_guided_is_left_alone(monkeypatch):
    monkeypatch.setattr(guider, "load_calibration", lambda: {"dec_works": "north", "dec_rate": 7.4})
    s = _Sup()
    s.reengage_dec()
    assert s.launches == 0


def test_one_way_dither_goes_the_way_the_guider_can_push(monkeypatch):
    import random
    monkeypatch.setattr(guider, "load_calibration",
                        lambda: {"dec_works": "north", "dec_guided": False,       # as ra_only() makes it
                                 "columns": {"west": [1.0, 0.0], "north": [0.0, 1.0]}})
    s = _Sup()
    s.order = lambda what, value: {"reason": "settled"}
    rng = random.Random(3)
    for _ in range(50):
        (dx, dy), _ = guider.Supervisor.dither(s, 7.0, rng)
        assert dy >= -1e-9


def test_south_only_sends_south_and_never_north():
    """Dec guided south only (6 December 2026): the star north of the lock
    is pushed back south; south of it, nothing is sent the other way."""
    c = guider.Controller(COLS, one_way="south", exposure=2.0)
    want_south, _ = c.pulses([0.0, 2.0])
    assert want_south[1] < 0
    want_north, _ = c.pulses([0.0, -2.0])
    assert want_north[1] == 0


def test_ra_only_dither_stays_on_ra(monkeypatch):
    import random
    monkeypatch.setattr(guider, "load_calibration",
                        lambda: {"dec_guided": False, "columns": {"west": [1.0, 0.0], "north": [0.0, 1.0]}})
    s = _Sup()
    s.order = lambda what, value: {"reason": "settled"}
    rng = random.Random(3)
    for _ in range(20):
        (dx, dy), _ = guider.Supervisor.dither(s, 7.0, rng)
        assert abs(dy) < 1e-9


def _wrong_side(monkeypatch, errors, way="north"):
    monkeypatch.setattr(guider, "load_calibration", lambda: {"dec_works": way, "dec_guided": False})
    s = _Sup()
    s.dec_one_way, s.exposure = None, 2.0
    launched = []
    s.launch = lambda limit: launched.append(limit)
    s.creep_off = lambda: None
    turned = [guider.Supervisor.dec_wrong_side(s, {"dec_err": e}, now=t) for t, e in errors]
    return turned, launched


def test_drift_against_one_way_turns_it_round_once(monkeypatch):
    errors = [(t, 10 + t / 30) for t in range(0, 1300, 20)]     # +10" growing to +53", north only
    turned, launched = _wrong_side(monkeypatch, errors)
    assert turned.count(True) == 1 and len(launched) == 1


def test_steady_offset_is_left_alone(monkeypatch):
    errors = [(t, 10.0 + (t % 40) / 20) for t in range(0, 1300, 20)]     # M31's steady +10"
    turned, _ = _wrong_side(monkeypatch, errors)
    assert not any(turned)


def test_error_it_can_push_is_left_alone(monkeypatch):
    errors = [(t, -10 - t / 30) for t in range(0, 1300, 20)]
    turned, _ = _wrong_side(monkeypatch, errors)
    assert not any(turned)


def test_turned_round_with_five_minute_frames(monkeypatch):
    """Errors read only between 300 s frames (G19): still judged."""
    monkeypatch.setattr(guider, "load_calibration", lambda: {"dec_works": "north", "dec_guided": False})
    s = _Sup()
    s.dec_one_way, s.exposure, s.science_s = None, 2.0, 300.0     # 2 s guide frames, 300 s science
    launched = []
    s.launch = lambda limit: launched.append(limit)
    s.creep_off = lambda: None
    turned = [guider.Supervisor.dec_wrong_side(s, {"dec_err": 15 + t / 20}, now=t) for t in range(0, 2000, 320)]
    assert turned.count(True) == 1


def test_small_drift_the_unguided_way_warned_by_frame_length(monkeypatch):
    monkeypatch.setattr(guider, "load_calibration", lambda: {
        "dec_works": "north", "dec_viable": True, "dec_needs": "south", "dec_drift_arcsec_s": 0.03})
    s = _Sup()
    s.dec_one_way, s.exposure, s.science_s = None, 2.0, 300.0
    guider.Supervisor.dec_outlook(s)
    assert any("9\"" in line for line in s.said)
    s.said, s.science_s = [], 60.0
    guider.Supervisor.dec_outlook(s)
    assert not s.said


def test_smear_warning_turns_sooner_with_fast_crossing(monkeypatch):
    monkeypatch.setattr(guider, "FAST_SLACK_RATE", 60.0)
    monkeypatch.setattr(guider, "load_calibration", lambda: {
        "dec_works": "north", "dec_viable": True, "dec_needs": "south", "dec_drift_arcsec_s": 0.03})
    s = _Sup()
    s.dec_one_way, s.exposure, s.science_s = None, 2.0, 60.0
    s.science_s = 300.0
    guider.Supervisor.dec_outlook(s)
    assert s.turn_soon
    launched = []
    s.launch = lambda limit: launched.append(limit)
    errors = [(t, 21 + t / 30) for t in range(0, 260, 20)]       # 260 s: under WRONG_SIDE_S, over a third of it
    turned = [guider.Supervisor.dec_wrong_side(s, {"dec_err": e}, now=t) for t, e in errors]
    assert turned.count(True) == 1 and not s.turn_soon


def test_wrong_side_reads_every_guide_frame_between_long_frames(monkeypatch):
    """With 300 s science frames, the guide frames during them are read from
    the log, so the turn comes within one science frame (G03)."""
    monkeypatch.setattr(guider, "load_calibration", lambda: {"dec_works": "north", "dec_guided": False})
    s = _Sup()
    s.dec_one_way, s.exposure, s.science_s, s.run = None, 2.0, 300.0, "r"
    launched = []
    s.launch = lambda limit: launched.append(limit)
    frames = [(1000.0 + t, 21 + t / 30) for t in range(0, 700, 2)]      # 2 s guide frames over 700 s
    s.guide_rows_since = lambda after: [f for f in frames if f[0] > after]
    s.dec_wrong_side = lambda state=None, now=None: guider.Supervisor.dec_wrong_side(s, state, now)
    assert s.dec_wrong_side() is True and len(launched) == 1
