"""What polaralign.py learns from the bolts, and what a polar measurement may be
used for, with no mount and no camera."""
import json
import time

import pytest

import polaralign
import readiness
import tracking


@pytest.fixture
def kept(tmp_path, monkeypatch):
    for name in ("BOLTS_FILE", "POLAR_FILE", "TRIED_FILE", "STREAM_FILE"):
        monkeypatch.setattr(polaralign, name, tmp_path / f"{name}.json")
    return tmp_path


def turn(axis, turns, moved):
    """One turn of a pair of bolts that moved the axis by `moved`."""
    made = (turns, 0) if axis == "azimuth" else (0, turns)
    before = {"azimuth_deg": 0.0, "altitude_deg": 0.0}
    return polaralign.learn(before, {f"{axis}_deg": moved}, made)[0][1]


def test_a_turn_that_moved_nothing_is_kept_and_not_learned_from(kept):
    assert turn("azimuth", 0.25, 0.0)["says"] == "not seen to move"
    assert polaralign.learned("azimuth") is None
    turn("azimuth", 0.5, 0.9)
    found = polaralign.learned("azimuth")
    assert (found["times"], found["low"], found["deg_per_turn"]) == (1, 1.8, 1.8)
    assert len(polaralign.bolts()["azimuth"]) == 2


def test_two_turns_that_disagree_settle_nothing(kept):
    turn("altitude", 0.5, 1.0)
    turn("altitude", 0.5, -1.0)
    assert polaralign.learned("altitude") is None
    assert not polaralign.guidance(0.0, 0.5)["altitude"]["known"]


def test_a_turn_against_what_is_known_does_not_change_it(kept):
    for _ in range(3):
        turn("altitude", 0.5, 1.0)
    assert turn("altitude", 0.5, -1.4)["says"] == "wrong way"
    assert polaralign.learned("altitude")["deg_per_turn"] == 2.0


def test_the_first_turn_back_is_sized_from_turns_back(kept):
    """The half turns of 1 November 2026 (docs/calibration.md)."""
    for turns, moved in ((-0.5, -0.42), (0.5, 0.53), (0.5, 0.94), (0.5, 0.98), (-0.5, -0.55)):
        turn("azimuth", turns, moved)
    assert polaralign.learned("azimuth", reversing=False)["deg_per_turn"] == 1.92
    assert polaralign.learned("azimuth", reversing=True)["deg_per_turn"] == 1.08
    on, back = (polaralign.guidance(error, 0.0)["azimuth"] for error in (0.5, -0.5))
    assert not on["reverses"] and back["reverses"] and "slack" in back["words"]
    assert (on["tighten"], back["tighten"]) == ("right", "left") and back["turns"] > on["turns"]


def test_a_repair_retires_what_was_learned_and_keeps_it(kept):
    turn("altitude", 0.5, 1.0)
    polaralign.bolts_changed("altitude", "new rear bolt", saved=time.time() + 1)
    assert polaralign.learned("altitude") is None and len(polaralign.bolts()["altitude"]) == 1


def test_every_turn_is_kept(kept):
    for _ in range(20):
        turn("azimuth", 0.5, 0.9)
    assert len(polaralign.bolts()["azimuth"]) == 20


def test_a_rough_reading_is_never_shown_as_aligned(kept):
    polaralign.broadcast({"trusted": False, "guidance": {"azimuth": {}, "altitude": {}}})
    assert polaralign.told()["stage"] == "failed"


def test_the_target_is_phd2s_ten_arcminutes():
    assert polaralign.out_by(0.2, 0.2, 55) == {"azimuth": (6.9, False), "altitude": (12.0, True)}


@pytest.mark.parametrize("out, rough_since, state", [(0.1, False, "ok"), (4.0, False, "NOT"), (0.1, True, "NOT")])
def test_readiness_reads_the_size_and_the_trust(monkeypatch, out, rough_since, state):
    # Since 21 December 2026 each axis is judged on its own, and anything short of a trusted
    # measurement within 10' an axis since the kit went out holds up science (NOT, not unknown).
    import config
    now = time.time()
    monkeypatch.setattr(readiness, "_since_noon", lambda now: now - 3600)
    monkeypatch.setattr(config, "load", lambda *a, **k: {"site": {"latitude": 55.0}})
    monkeypatch.setattr(readiness, "_record", lambda name, key: (
        (now - 60, {"azimuth_deg": out, "altitude_deg": out / 2}) if name == "polar.json"
        else (now - (10 if rough_since else 60), {})))
    assert readiness.check_polar(now, {"state": "out", "since": now - 1800})["state"] == state


def test_old_drifts_go_when_the_axis_has_moved(tmp_path):
    model = tracking.Model(tmp_path / "drift.json", latitude=55)
    model.set_polar(1.0, 0.0)
    for ha in (-30, 30):
        model.observe(ha, 40, 0.3)
    model.set_polar(1.02, 0.0)
    assert model.predict(0) == pytest.approx(0.3, abs=0.05)      # the same axis: what was seen stands
    model.set_polar(0.0, 0.0)
    assert model.predict(0) == 0.0 and json.loads(model.path.read_text())["observations"] == []
