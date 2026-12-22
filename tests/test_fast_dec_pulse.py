"""Dec pulses at speed for dectest --rate (6 December 2026), on the pretend
mount through the pretend handset and the pretend motor board: the rate
asked for is the one sent, never above the largest allowed, and Dec comes
back to where it was."""
import os

import pytest

os.environ["TY_DEMO"] = "1"
import config  # noqa: E402
import mount  # noqa: E402


@pytest.fixture(autouse=True)
def _the_demo(monkeypatch):
    """The demo, set when the test runs: TY_DEMO above counts only if no test
    file before this one imported config (22 December 2026: after
    test_landmark_sweep, these tests read the owner's config.toml)."""
    monkeypatch.setattr(config, "DEMO", True)

SITE = config.example()["site"]
pytestmark = pytest.mark.usefixtures("pretend_time")


@pytest.fixture(params=["handset", "board"])
def scope(request, monkeypatch):
    if request.param == "board":
        monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    m = mount.Mount(None, watch=False, demo=True)
    m.goto_target("M31", SITE)       # up in the tests' sky (conftest.SKY_START)
    return m


def test_fast_pulses_go_and_come_back(scope):
    before = scope.axes()[1]
    there = scope.pulse(mount.DEC, 120, 0.25, most=120)
    back = scope.pulse(mount.DEC, -120, 0.25, most=120)
    assert there == pytest.approx(30.0) and back == pytest.approx(-30.0)
    assert abs(scope.axes()[1] - before) < 0.05


def test_never_above_the_largest_allowed(scope):
    assert scope.pulse(mount.DEC, 5000, 0.25, most=5000) == pytest.approx(max(mount.SLACK_TEST_RATES) * 0.25)


def test_ordinary_pulses_keep_their_cap(scope):
    assert scope.pulse(mount.DEC, 120, 1.0) == pytest.approx(mount.PULSE_RATE)


def test_engagement_from_clean_sustained_moves():
    rows = [{"pulse": k, "moved_arcsec": 0.5, "covers": 1, "counted_arcsec": 30} for k in range(1, 18)]
    rows.append({"pulse": 18, "moved_arcsec": -40, "covers": 2, "counted_arcsec": 30})     # two pulses: not clean
    rows.append({"pulse": 19, "solved": False, "counted_arcsec": 30})
    rows += [{"pulse": k, "moved_arcsec": -29.0, "covers": 1, "counted_arcsec": 30} for k in range(20, 30)]
    first, counted = mount.engaged(rows, 30.0)
    assert first == 20 and counted == 19 * 30


def test_no_engagement_from_a_stray_reading():
    rows = [{"pulse": k, "moved_arcsec": 0.3, "covers": 1} for k in range(1, 20)]
    rows[5]["moved_arcsec"] = 25.0
    assert mount.engaged(rows, 30.0) is None


def test_three_clean_must_be_three_in_a_row():
    rows = [{"pulse": k, "moved_arcsec": 0.2, "covers": 1, "counted_arcsec": 30} for k in range(1, 30)]
    for k in (18, 21, 24):
        rows[k - 1]["moved_arcsec"] = -29.0
    for k in (19, 20, 22, 23):
        rows[k - 1] = {"pulse": k, "solved": False, "counted_arcsec": 30}
    assert mount.engaged(rows, 30.0) is None


def test_kept_record_agrees_and_keeps_readings(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(mount, "DEC_TESTS", tmp_path / "t.jsonl")
    rows = [{"way": "plus", "pulse": k, "moved_arcsec": 29.0, "covers": 1, "counted_arcsec": 30} for k in range(1, 8)]
    rows += [{"way": "minus", "pulse": k, "moved_arcsec": 0.5, "covers": 1, "counted_arcsec": 30} for k in range(1, 4)]
    rows.append({"way": "minus", "pulse": 4, "solved": False, "counted_arcsec": 30})
    rows += [{"way": "minus", "pulse": k, "moved_arcsec": -29.0, "covers": 1, "counted_arcsec": 30} for k in range(5, 8)]
    mount.keep_dec_test({"pulse_arcsec": 30.0, "readings": rows, "drift_arcsec_s": 0.0}, 30, 1, "west", commanded=7)
    kept = json.loads((tmp_path / "t.jsonl").read_text())
    assert kept["ways"]["minus"]["engaged_after_arcsec"] == 120 and kept["ways"]["minus"]["engaged_after_counted_arcsec"] == 120
    assert len(kept["readings"]) == 14


def test_unsolved_pulses_at_the_end_not_counted_as_lost(tmp_path, monkeypatch):
    import json
    monkeypatch.setattr(mount, "DEC_TESTS", tmp_path / "t.jsonl")
    rows = [{"way": "plus", "pulse": k, "moved_arcsec": 29.0, "covers": 1, "counted_arcsec": 30} for k in range(1, 6)]
    rows += [{"way": "minus", "pulse": k, "moved_arcsec": -29.0, "covers": 1, "counted_arcsec": 30} for k in range(1, 4)]
    rows += [{"way": "minus", "pulse": k, "solved": False, "counted_arcsec": 30} for k in range(4, 7)]
    mount.keep_dec_test({"pulse_arcsec": 30.0, "readings": rows, "drift_arcsec_s": 0.0}, 30, 1, "west", commanded=6)
    kept = json.loads((tmp_path / "t.jsonl").read_text())
    assert kept["ways"]["minus"]["lost_counted_arcsec"] == pytest.approx(3.0)


def test_blind_slack_needs_three_reversals(tmp_path, monkeypatch):
    import json
    import time
    path = tmp_path / "t.jsonl"
    monkeypatch.setattr(mount, "DEC_TESTS", path)

    def row(got):
        return json.dumps({"kind": "test", "when": time.time(), "side": "west", "reversal": "minus",
                           "ways": {"minus": {"engaged_after_counted_arcsec": got}}})
    path.write_text(row(480) + "\n" + row(520) + "\n")
    assert mount.dec_blind("west") is None
    path.write_text(path.read_text() + row(500) + "\n")
    assert mount.dec_blind("west") == 360 and mount.dec_blind("east") is None


def test_blind_slack_kept_apart_by_direction_and_rate(tmp_path, monkeypatch):
    import json
    import time
    path = tmp_path / "t.jsonl"
    monkeypatch.setattr(mount, "DEC_TESTS", path)
    rows = [json.dumps({"kind": "test", "when": time.time(), "side": "west", "reversal": "minus", "rate_arcsec_s": 30.0,
                        "ways": {"minus": {"engaged_after_counted_arcsec": g}}}) for g in (480, 500, 520)]
    path.write_text("\n".join(rows) + "\n")
    assert mount.dec_blind("west", "minus", 30.0) == 360
    assert mount.dec_blind("west", "minus", 60.0) is None
    assert mount.dec_blind("west", "plus", 30.0) is None


def test_back_to_back_first_leg_counts_as_a_reversal(tmp_path, monkeypatch):
    import json
    import time
    path = tmp_path / "t.jsonl"
    monkeypatch.setattr(mount, "DEC_TESTS", path)
    now = time.time()

    def row(when, reversal, plus, minus):
        return json.dumps({"kind": "test", "when": when, "side": "west", "reversal": reversal, "rate_arcsec_s": 60.0,
                           "ways": {"plus": {"engaged_after_counted_arcsec": plus},
                                    "minus": {"engaged_after_counted_arcsec": minus}}})
    # Three plus-then-minus tests 5 min apart: each ends minus, so the next
    # one's plus leg is a reversal; the first's plus leg (after a GoTo) is not.
    path.write_text("\n".join([row(now - 600, "minus", 30, 530), row(now - 300, "minus", 470, 520),
                               row(now, "minus", 476, 540)]) + "\n")
    assert mount.dec_blind("west", "plus", 60.0, least=2) == round(0.75 * 470)
    assert mount.dec_blind("west", "plus", 60.0, least=3) is None
    assert mount.dec_blind("west", "minus", 60.0) == round(0.75 * 520)
    # Too far apart: the first leg is not counted.
    path.write_text("\n".join([row(now - 3600, "minus", 30, 530), row(now, "minus", 470, 520)]) + "\n")
    assert mount.dec_blind("west", "plus", 60.0, least=1) is None
