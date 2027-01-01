"""A night through N.I.N.A.: what is put in the copy, what is refused, and the order things are asked in."""

import copy
import json
from datetime import datetime, timezone

import pytest

import config
import mount
import ninanight
from interface import Refusal

M33 = {"id": "M33", "ra": 23.46204, "dec": 30.66022}
SOUTH = {"id": "X", "ra": 0.001, "dec": -0.5}
FIELD = {"$type": "NINA.Sequencer.Container.DeepSkyObjectContainer, NINA", "Name": "Mine",
         "Target": {"$type": "NINA.Astrometry.InputTarget, NINA", "TargetName": "", "InputCoordinates": {"RAHours": 0}},
         "Items": {"$values": [
             {"$type": "NINA.Sequencer.SequenceItem.Platesolving.Center, NINA", "Name": "Center", "Inherited": True, "Coordinates": {"RAHours": 0}},
             {"$type": "NINA.Sequencer.SequenceItem.Imaging.TakeExposure, NINA", "ExposureTime": 60.0}]}}


def field(**changes):
    return {**copy.deepcopy(FIELD), **changes}


def test_the_target_goes_everywhere_the_pattern_points_and_the_pattern_is_left_alone():
    pattern = field()
    whole = ninanight.made(pattern, M33, 1.5)
    assert pattern == FIELD
    mine = next(n for n in ninanight.inside(whole) if ninanight.kind(n) == "DeepSkyObjectContainer")
    place = {"RAHours": 1, "RAMinutes": 33, "RASeconds": 50.89, "NegativeDec": False, "DecDegrees": 30, "DecMinutes": 39, "DecSeconds": 36.79}
    centre = mine["Items"]["$values"][0]
    assert mine["Target"]["InputCoordinates"] == centre["Coordinates"] == place
    assert centre["ErrorBehavior"] == ninanight.SKIP_THE_SET      # never exposures after a slew that failed
    assert "UnparkScope" in [ninanight.kind(n) for n in ninanight.inside(whole)]
    assert mine["Name"] == mine["Target"]["TargetName"] == "M33"
    once, limit = mine["Conditions"]["$values"]
    assert once["Iterations"] == 1 and (limit["Hours"], limit["Minutes"]) == (1, 30)
    assert ninanight.kind(whole) == "SequenceRootContainer"
    assert [ninanight.kind(n) for n in whole["Items"]["$values"][-1]["Items"]["$values"]] == ["ParkScope"]


def test_guiding_is_stopped_at_the_end_only_of_a_plan_that_guides():
    """N.I.N.A. asks on its screen whether to start at all, where a step wants a guider and none is connected."""
    guided = json.loads(json.dumps(FIELD))
    guided["Items"]["$values"].append({"$type": "NINA.Sequencer.SequenceItem.Guider.StartGuiding, N", "Name": "Start Guiding"})
    whole = ninanight.made(guided, M33, 1)
    assert [ninanight.kind(n) for n in whole["Items"]["$values"][-1]["Items"]["$values"]] == ["StopGuiding", "ParkScope"]


def test_a_whole_sequence_that_never_parks_is_refused():
    whole = {"$type": "NINA.Sequencer.Container.SequenceRootContainer, N", "Name": "Whole", "Items": {"$values": [field(), {"Items": {"$values": []}}]}}
    with pytest.raises(Refusal, match="does not park"):
        ninanight.made(whole, M33, 1)
    whole["Items"]["$values"][-1]["Items"]["$values"].append(dict(ninanight.LAST[1]))
    assert ninanight.made(whole, M33, 1)


def test_just_south_of_the_equator_keeps_its_sign():
    place = {"RAHours": 0, "DecDegrees": 0, "DecMinutes": 0, "DecSeconds": 0}
    ninanight.aim(place, SOUTH)
    assert place["NegativeDec"] and place["DecDegrees"] == 0 and place["DecMinutes"] == 30


def as_nina_reads(place):
    """N.I.N.A.'s InputCoordinates, filled box by box in the file's order."""
    south, dec = False, 0.0
    for name, value in place.items():
        if name == "NegativeDec":
            south = value
        elif name == "DecDegrees":
            dec = value
        elif name in ("DecMinutes", "DecSeconds"):
            dec += (-1 if south else 1) * value / (60 if name == "DecMinutes" else 3600)
    return -dec if south and dec > 0 else dec


@pytest.mark.parametrize("dec", [-5.38944, -0.5, 0.5, 69.0653])
def test_nina_reads_back_the_declination_that_was_meant(dec):
    place = {"RAHours": 0, "RAMinutes": 0, "RASeconds": 0, "DecDegrees": 0, "DecMinutes": 0, "DecSeconds": 0}
    ninanight.aim(place, {"ra": 10.0, "dec": dec})
    assert as_nina_reads(place) == pytest.approx(dec, abs=1e-5)


def test_a_sequence_that_nina_would_point_elsewhere_is_not_started(rig):
    state, pattern = rig
    state["place"] = {"RADegrees": M33["ra"], "Dec": M33["dec"] - 0.8}
    with pytest.raises(Refusal, match="would point at"):
        ninanight.start("M33", pattern, 1)
    assert state["asked"] == ["load"]


def test_a_pattern_that_never_points_is_refused():
    with pytest.raises(Refusal, match="never points"):
        ninanight.made(field(Items={"$values": [FIELD["Items"]["$values"][1]]}), M33, 1)


@pytest.mark.parametrize("step, words", [
    ({"$type": "a.SlewScopeToRaDec, N", "Inherited": False, "Coordinates": {}}, "points somewhere of its own"),
    ({"$type": "a.SlewScopeToAltAz, N", "Coordinates": {}}, "points somewhere of its own"),
    ({"$type": "a.WaitForTime, N", "Hours": 22}, "waits"),
    ({"$type": "a.WaitForTimeSpan, N", "Time": 3600}, "waits")])
def test_a_pattern_that_points_or_waits_of_its_own_is_refused(step, words):
    with pytest.raises(Refusal, match=words):
        ninanight.made(field(Items={"$values": [step]}), M33, 1)


def test_a_slew_in_a_set_of_its_own_is_refused_as_the_pictures_would_go_on_without_it():
    inner = {"$type": "a.SequentialContainer, N", "Items": {"$values": [copy.deepcopy(FIELD["Items"]["$values"][0])]}}
    with pytest.raises(Refusal, match="directly under the target"):
        ninanight.made(field(Items={"$values": [inner]}), M33, 1)


def test_one_target_and_no_more():
    with pytest.raises(Refusal, match="2 targets"):
        ninanight.made({"Items": {"$values": [field(), field()]}}, M33, 1)


def test_the_limits_hold_for_the_whole_time_not_only_the_start():
    site = config.example()["site"]
    evening = datetime(2026, 12, 31, 20, 0, tzinfo=timezone.utc)
    assert ninanight.checked(M33, site, 1, evening)["lowest_deg"] > mount.MIN_ALTITUDE
    with pytest.raises(Refusal) as refused:
        ninanight.checked(M33, site, 11, evening)
    assert refused.value.code_name in ("TARGET_BELOW_ALTITUDE_LIMIT", "TARGET_BEYOND_HOUR_ANGLE_LIMIT")


def test_near_the_sun_is_refused():
    site, midsummer = config.example()["site"], datetime(2026, 6, 21, 12, 0, tzinfo=timezone.utc)
    with pytest.raises(Refusal) as refused:
        ninanight.checked({"id": "by the Sun", "ra": 95.0, "dec": 30.0}, site, 0.5, midsummer)
    assert refused.value.code_name == "TARGET_NEAR_SUN"


@pytest.fixture
def rig(monkeypatch, tmp_path):
    """N.I.N.A. as far as ninanight asks it."""
    state = {"running": False, "open": [], "parked": False, "asked": []}

    def tree():
        place = {"Coordinates": state.get("place", {"RADegrees": M33["ra"], "Dec": M33["dec"]})}
        return [{"GlobalTriggers": []}, *({**place, "Name": n, "Status": "RUNNING" if state["running"] else "CREATED"} for n in state["open"])]

    def act(what, body=None, port=0, timeout=0):
        state["asked"].append(what)
        if what == "load":
            state["open"] = [json.loads(body)["Name"]]
        state["running"] = {"start": True, "stop": False}.get(what, state["running"])
        state["parked"] = state["parked"] or what == "park"
    monkeypatch.setattr(ninanight, "act", act)
    monkeypatch.setattr(ninanight, "KEPT", tmp_path / "nina")
    monkeypatch.setattr(ninanight, "waited", lambda asked, *_: asked())
    monkeypatch.setattr(ninanight, "checked", lambda *_: {"from": "", "to": "", "lowest_deg": 40.0})
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: tree() if what == "sequence" else {"AtPark": state["parked"]})
    monkeypatch.setattr(ninanight.nina, "report", lambda port=0: {
        "answers": True, "sequence": ninanight.nina.sequence(tree()), "equipment": {"camera": {"connected": True}, "mount": {"connected": True, "AtPark": state["parked"]},
                                          "guider": state.get("guider", {"connected": False})}})
    monkeypatch.setattr(ninanight, "ask_phd2", lambda what, port: state.get("phd2"))
    monkeypatch.setattr(mount, "own_site_set", lambda: True)
    monkeypatch.setattr(mount, "motion_locked", lambda: state.get("lock"))
    monkeypatch.setattr(config, "load", config.example)
    monkeypatch.setattr(config, "DEMO", False)
    (tmp_path / "p.json").write_text(json.dumps(FIELD), encoding="utf-8")
    return state, tmp_path / "p.json"


def test_a_night_started_stopped_and_parked(rig):
    state, pattern = rig
    assert ninanight.start("M33", pattern, 1)["started"]
    with pytest.raises(Refusal, match="running a sequence"):
        ninanight.start("M33", pattern, 1)
    assert ninanight.park()["parked"]
    assert state["asked"] == ["load", "start", "stop", "stop slew", "stop guiding", "park"]
    assert ninanight.start("M33", pattern, 1)["started"]        # ours is replaced without a word


def test_a_parked_mount_needs_an_unpark_in_the_persons_own_sequence(rig):
    state, pattern = rig
    state["parked"] = True
    pattern.write_text(json.dumps({"$type": "NINA.Sequencer.Container.SequenceRootContainer, N", "Name": "Whole",
                                   "Items": {"$values": [FIELD, dict(ninanight.LAST[1])]}}), encoding="utf-8")
    with pytest.raises(Refusal, match="Unpark"):
        ninanight.start("M33", pattern, 1)
    assert state["asked"] == []


def test_a_sequence_that_guides_needs_phd2s_own_equipment_connected(rig, monkeypatch):
    state, pattern = rig
    steps = [*FIELD["Items"]["$values"], {"$type": "NINA.Sequencer.SequenceItem.Guider.StartGuiding, N"}]
    pattern.write_text(json.dumps(field(Items={"$values": steps})), encoding="utf-8")
    with pytest.raises(Refusal, match="no guider"):
        ninanight.start("M33", pattern, 1)
    state["guider"] = {"connected": True, "Name": "PHD2"}

    state["phd2"] = False
    with pytest.raises(Refusal, match="its own camera and mount not connected"):
        ninanight.start("M33", pattern, 1)
    assert state["asked"] == []
    state["phd2"] = True
    assert ninanight.start("M33", pattern, 1)["started"]


def test_guiding_left_going_is_not_a_stop_but_the_mount_is_parked_all_the_same(rig):
    state, _ = rig
    state["phd2"] = "Guiding"
    with pytest.raises(Refusal, match="NOT STOPPED: PHD2 is still guiding"):
        ninanight.stop()
    with pytest.raises(Refusal, match="^Parked.*PHD2 is still guiding"):
        ninanight.park()
    assert state["asked"][-1] == "park"
    state["phd2"] = "Stopped"
    assert ninanight.park()["parked"]


def test_phd2_is_asked_where_nina_says_it_is(monkeypatch):
    class Link:
        def __init__(self, address):
            assert address == "localhost:4401"

        def call(self, method):
            return "Stopped"

        def close(self):
            pass
    monkeypatch.setattr(ninanight.nina, "phd2_address", lambda port: "localhost:4401")
    monkeypatch.setattr(ninanight.phd2, "Phd2", Link)
    assert ninanight.ask_phd2("get_app_state", 1888) == "Stopped"


def test_somebody_elses_sequence_is_not_replaced_unasked(rig):
    state, pattern = rig
    state["open"] = ["Theirs"]
    with pytest.raises(Refusal, match="did not put there"):
        ninanight.start("M33", pattern, 1)
    assert state["asked"] == []
    ninanight.start("M33", pattern, 1, replace=True)
    assert list(ninanight.KEPT.glob("before-*.json"))


def test_the_lock_stops_a_start_and_a_park_but_never_a_stop(rig):
    state, pattern = rig
    state["lock"] = "a person's hand is in it"
    for asked in (lambda: ninanight.start("M33", pattern, 1), ninanight.park):
        with pytest.raises(Refusal) as refused:
            asked()
        assert refused.value.code_name == "MOTION_LOCKED"
    assert "start" not in state["asked"] and "park" not in state["asked"]
    assert ninanight.stop() == {"stopped": True}
