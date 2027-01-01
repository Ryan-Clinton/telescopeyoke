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


HERE = config.example()["site"]


@pytest.fixture
def rig(monkeypatch, tmp_path):
    """N.I.N.A. as far as ninanight asks it."""
    state = {"running": False, "open": [], "parked": False, "asked": []}

    def tree():
        place = {"Coordinates": state.get("place", {"RADegrees": M33["ra"], "Dec": M33["dec"]})}
        return [{"GlobalTriggers": []}, *({**place, "Name": n, "Status": "RUNNING" if state["running"] else "CREATED"} for n in state["open"])]

    def act(what, body=None, port=0, timeout=0, **values):
        state["asked"].append(what)
        state.setdefault("values", {})[what] = values
        if what == "load":
            state["open"] = [json.loads(body)["Name"]]
        state["running"] = {"start": True, "stop": False}.get(what, state["running"])
        state["parked"] = state["parked"] or what == "park"
    monkeypatch.setattr(ninanight, "act", act)
    monkeypatch.setattr(ninanight, "KEPT", tmp_path / "nina")
    monkeypatch.setattr(ninanight, "waited", lambda asked, *_: asked())
    monkeypatch.setattr(ninanight, "checked", lambda *_: {"from": "", "to": "", "lowest_deg": 40.0})
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: tree() if what == "sequence" else {
        "Connected": True, "Name": "Sim", "AtPark": state["parked"], "SiteLatitude": state.get("latitude", HERE["latitude"]), "SiteLongitude": HERE["longitude"]})
    monkeypatch.setattr(ninanight.nina, "report", lambda port=0: {
        "answers": True, "sequence": ninanight.nina.sequence(tree()), "equipment": {"camera": {"connected": True}, "mount": {"connected": True, "AtPark": state["parked"]},
                                          "guider": state.get("guider", {"connected": False})}})
    monkeypatch.setattr(ninanight, "ask_phd2", lambda what, port: state.get("phd2"))
    monkeypatch.setattr(mount, "own_site_set", lambda: True)
    monkeypatch.setattr(mount, "motion_locked", lambda: state.get("lock"))
    monkeypatch.setattr(config, "load", config.example)
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(ninanight, "own", lambda: True)
    (tmp_path / "p.json").write_text(json.dumps(FIELD), encoding="utf-8")
    return state, tmp_path / "p.json"


@pytest.mark.parametrize("latitude", [HERE["latitude"] - 3.5, None])
def test_a_mount_set_to_another_place_starts_no_night_and_is_not_called_ready(rig, monkeypatch, latitude):
    """1 January 2027: N.I.N.A.'s simulated mount was in Sussex for an owner in Belfast, and the check called it ready."""
    import doctor
    state, pattern = rig
    monkeypatch.setattr(doctor, "_demo", lambda: False)
    monkeypatch.setattr(doctor, "mount_link", lambda: "nina")
    assert doctor.goto_blocked() is None and doctor.check_handset()[0] == doctor.OK
    assert sum("through N.I.N.A." in said for _, said in doctor.run(offline=True)["mount"]) == 1
    state["latitude"] = latitude
    for begin in (lambda: ninanight.start("M33", pattern, 1), ninanight.start_as_it_is):
        with pytest.raises(Refusal, match="From N.I.N.A. to Mount") as refused:
            begin()
        assert refused.value.code_name == "GOTO_REFUSED"
    assert not {"load", "start"} & set(state["asked"])
    blocked = doctor.goto_blocked()
    assert blocked == ("SITE_DIFFERS" if latitude else "SITE_UNKNOWN") and "Astrometry" in doctor.goto_next(blocked)
    assert doctor.check_handset()[0] == doctor.WARN
    said = doctor.words({"planner": [], "mount": [doctor.check_handset()], "imaging": []})
    assert "Dec direction" not in said and "refused until this is done: in N.I.N.A." in said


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


def listed(**changes):
    return [{"GlobalTriggers": []}, {"Name": "M33_Container", "Status": "CREATED", "Triggers": [{"Name": "Dither", "Exposures": 0, "TargetExposures": 3}],
             "Items": [{"Name": "Take Exposure", "Status": "CREATED", "ExposureTime": 30, "Gain": 100, "ExposureCount": 0, **changes}]}]


def test_a_sequence_is_known_again_after_it_has_run_but_not_after_an_edit():
    mine = ninanight.mark(listed())
    ran = listed(Status="FINISHED", ExposureCount=40)
    ran[1]["Triggers"][0]["Exposures"] = 2
    assert ninanight.mark(ran) == mine
    dithered = listed()
    dithered[1]["Triggers"][0]["TargetExposures"] = 5
    for edited in (listed(ExposureTime=60), listed(Gain=101), listed(Filter="Ha"), dithered):
        assert ninanight.mark(edited) != mine


def test_an_edit_to_ours_is_the_persons_and_is_not_replaced_unasked(rig, monkeypatch):
    state, pattern = rig
    ninanight.start("M33", pattern, 1)
    ninanight.stop()
    before = ninanight.nina.ask
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: [*before(what, port), {"Name": "x", "Gain": 5}] if what == "sequence" else before(what, port))
    with pytest.raises(Refusal, match="did not put there"):
        ninanight.start("M33", pattern, 1)


def test_nothing_is_started_that_no_watch_would_stop(rig, monkeypatch):
    state, pattern = rig
    monkeypatch.setattr(ninanight, "own", lambda: False)
    for begun in (lambda: ninanight.start("M33", pattern, 1), lambda: ninanight.run("M33", pattern, 1), ninanight.start_as_it_is):
        with pytest.raises(Refusal, match="link"):
            begun()
    assert state["asked"] == []


def test_the_persons_own_sequence_is_started_and_nothing_else_done_to_it(rig, monkeypatch):
    state, _ = rig
    with pytest.raises(Refusal, match="No sequence is open"):
        ninanight.start_as_it_is()
    state["open"] = ["Theirs", "and another"]
    hidden = []

    def checked(place, site, hours, now=None):
        hidden.append(1)
        if len(hidden) < 4:
            raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT", "low")
    monkeypatch.setattr(ninanight, "checked", checked)
    assert ninanight.start_as_it_is()["started"] and state["asked"] == ["start"]        # low now, up later: theirs to wait for


def test_a_place_that_never_comes_up_is_refused(rig, monkeypatch):
    state, _ = rig
    state["open"] = ["Theirs"]

    def checked(*_):
        raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT", "low")
    monkeypatch.setattr(ninanight, "checked", checked)
    with pytest.raises(Refusal, match="never inside the limits"):
        ninanight.start_as_it_is()
    assert state["asked"] == []


def test_one_that_ends_without_parking_is_parked(rig, monkeypatch):
    state, _ = rig
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["a", "b"])
    report = ninanight.nina.report
    monkeypatch.setattr(ninanight.nina, "report", lambda port=0: {**report(port), "last_picture": None})
    state["running"], state["open"], looks = True, ["Theirs"], []

    def sleep(_):
        looks.append(1)
        state["running"] = len(looks) < 3
    assert ninanight.follow(say=lambda _: None, sleep=sleep)["parked"]
    assert state["asked"][-1] == "park" and len(looks) == 5


def test_stopped_from_outside_it_stops_the_sequence(rig, monkeypatch):
    state, pattern = rig
    monkeypatch.setattr(ninanight, "watched_over", lambda: None)

    def cut(*_):
        raise KeyboardInterrupt
    monkeypatch.setattr(ninanight, "follow", cut)
    with pytest.raises(KeyboardInterrupt):
        ninanight.run("M33", pattern, 1, say=lambda _: None)
    assert state["asked"] == ["load", "start", "stop", "stop slew", "stop guiding"]


MOUNT = {"Connected": True, "AlignmentMode": "GermanPolar", "EquatorialSystem": "JNOW", "RightAscension": 2.0, "Declination": 30.0, "SideOfPier": "pierEast",
         "AtPark": False, "Slewing": False, "CanSlew": True, "CanPark": True, "CanSetTrackingEnabled": True, "SiteLatitude": 54.6, "SiteLongitude": -5.9}


@pytest.fixture
def handset(rig, monkeypatch):
    import alpaca
    state, _ = rig
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: dict(
        MOUNT, AtPark=state["parked"], TrackingEnabled=state.get("values", {}).get("track", {}).get("mode") == ninanight.TRACK and not state.get("stuck")))
    monkeypatch.setattr(ninanight, "running", lambda port: state["running"])
    return state, alpaca.AlpacaHandset(ninanight.Driver(), lambda: 30.0, site=(54.6, -5.9))


def test_a_goto_is_ninas_in_j2000_and_never_over_a_sequence(handset):
    state, s = handset
    s._goto(30.0, 30.0)
    sent = state["values"]["slew"]
    assert 29.3 < float(sent["ra"]) < 29.8 and 29.8 < float(sent["dec"]) < 29.95        # 27 years of precession taken off
    assert state["values"]["track"] == {"mode": ninanight.TRACK}
    state["running"], state["asked"] = True, []
    with pytest.raises(Refusal, match="running a sequence"):
        s._goto(30.0, 30.0)
    assert "slew" not in state["asked"]


def test_a_stop_ends_the_sequence_and_home_is_ninas_park(handset):
    state, s = handset
    state["running"] = True
    s.write(b"M")
    assert state["asked"] == ["stop", "stop slew", "stop guiding"] and not state["running"]
    s.go_home(timeout=1)
    assert state["asked"][-1] == "park" and s.at_home()


def test_tracking_is_what_the_mount_says_and_not_what_the_plugin_says(handset, monkeypatch):
    state, s = handset
    act = ninanight.act

    def unsure(what, **values):
        act(what, **values)
        if what == "track":
            raise Refusal("INVALID_REQUEST", "N.I.N.A. refused 'track': no reason given")
    monkeypatch.setattr(ninanight, "act", unsure)
    s.write(b"T\x02")
    state["stuck"] = True
    with pytest.raises(Refusal, match="refused 'track'"):
        s.write(b"T\x02")


@pytest.mark.parametrize("said, state", [({"Slewing": True, "TrackingEnabled": True}, "slewing"), ({"TrackingEnabled": True}, "tracking"), ({}, "stopped")])
def test_whether_it_moves_is_the_drivers_word(monkeypatch, said, state):
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: {"Connected": True, **said})
    assert ninanight.Driver().moving() == state


@pytest.mark.parametrize("step", ["StartGuiding", "StopGuiding", "Dither"])
def test_any_guiding_step_needs_the_guider(step):
    whole = {"Items": {"$values": [{"$type": f"NINA.Sequencer.SequenceItem.Guider.{step}, NINA.Sequencer"}]}}
    assert "no guider" in ninanight.unready_to_guide(whole, {"connected": False}, 1888)


def test_a_question_left_open_is_named_when_a_load_is_refused(monkeypatch):
    class Line:
        def __init__(self, *_, **__): pass
        def request(self, *_, **__): pass
        def getresponse(self): return self
        def read(self): return b'{"Success": false, "Error": "Sequence is already running"}'
        def close(self): pass
    monkeypatch.setattr(ninanight.http.client, "HTTPConnection", Line)
    with pytest.raises(ninanight.interface.Refusal, match="open on N.I.N.A.'s screen"):
        ninanight.act("load", "{}")


def test_guiding_is_seen_in_the_plugins_listing_too():
    listing = [{"Name": "Targets_Container", "Items": [{"Name": "Start Guiding", "Status": "CREATED"}]}]
    assert ninanight.guides(listing) and "no guider" in ninanight.unready_to_guide(listing, {"connected": False}, 1888)
    assert ninanight.unready_to_guide([{"Name": "Take Exposure"}], {"connected": False}, 1888) is None


def test_nina_closed_and_opened_again_is_said_and_not_called_an_ending(monkeypatch):
    clock = [0.0]
    looks = iter([{"answers": True, "last_picture": None, "sequence": {"running": True}, "equipment": {"mount": {"connected": True}}}] + [{"answers": False}] * 6 +
                 [{"answers": True, "last_picture": None, "sequence": {"running": False}, "equipment": {"mount": {"connected": False}}}])
    monkeypatch.setattr(ninanight.nina, "report", lambda port: next(looks))
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["sequence: running"])
    monkeypatch.setattr(ninanight.time, "monotonic", lambda: clock[0])
    said = []
    with pytest.raises(ninanight.interface.Refusal, match="closed and opened again"):
        ninanight.follow(say=said.append, sleep=lambda s: clock.__setitem__(0, clock[0] + s))
    assert sum("does not answer" in s for s in said) == 1


@pytest.mark.parametrize("parked", [True, False])
def test_a_sequence_that_disconnects_its_equipment_at_the_end(monkeypatch, parked):
    looks = iter([{"answers": True, "last_picture": None, "sequence": {"running": True}, "equipment": {"mount": {"connected": True, "AtPark": parked}}},
                  {"answers": True, "last_picture": None, "sequence": {"running": False, "finished": 9}, "equipment": {"mount": {"connected": False}}}])
    monkeypatch.setattr(ninanight.nina, "report", lambda port: next(looks))
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["sequence: running"])
    follow = lambda: ninanight.follow(say=lambda _: None, sleep=lambda s: None)
    if parked:
        assert follow()["parked"]
    else:
        with pytest.raises(ninanight.interface.Refusal, match="not seen parked"):
            follow()


@pytest.mark.parametrize("when, left_alone", [(5, True), (-5, False)])
def test_following_ends_at_a_stop_and_does_not_park_unasked(monkeypatch, tmp_path, when, left_alone):
    monkeypatch.setattr(ninanight, "KEPT", tmp_path)
    looks = iter([True, False, False])
    monkeypatch.setattr(ninanight.nina, "report", lambda port: {"answers": True, "last_picture": None, "sequence": {"running": next(looks)},
                                                                "equipment": {"mount": {"connected": True, "AtPark": False}}})
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["sequence: running"])
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: {"AtPark": False})
    monkeypatch.setattr(ninanight, "waited", lambda test, *_: test())
    parked = []
    monkeypatch.setattr(ninanight, "park", lambda port: parked.append(port))
    ninanight.records.write(tmp_path / "stopped.json", {"at": ninanight.time.time() + when})
    done = ninanight.follow(say=lambda _: None, sleep=lambda s: None)
    assert done.get("stopped", False) == left_alone and bool(parked) != left_alone


@pytest.mark.parametrize("stuck, saved", [(False, 4), (True, 2)])
def test_a_run_is_over_when_its_pictures_are_saved(rig, monkeypatch, stuck, saved):
    """1 January 2027: N.I.N.A. had one of four on the disk when the run was called done. One that stops saving is not waited for for ever."""
    state, pattern = rig
    ask, report, kept, said = ninanight.nina.ask, ninanight.nina.report, [7], []
    monkeypatch.setattr(ninanight.nina, "report", lambda port=0: {**report(port), "last_picture": None})
    state["taken"] = 0
    monkeypatch.setattr(ninanight.nina, "ask", lambda what, port=0: kept[0] if what == "pictures" else
                        [*ask(what, port), {"Name": "4x5s_Container", "Items": [{"Name": "Take Exposure", "ExposureCount": state["taken"]}]}] if what == "sequence" else ask(what, port))
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["sequence: running"])
    ninanight.start("M33", pattern, 1)

    def sleep(_):
        if state["running"]:
            state.update(taken=4, running=False, parked=True)
        elif not (stuck and kept[0] == 9):
            kept[0] = min(11, kept[0] + 1)
    done = ninanight.follow(say=said.append, sleep=sleep)
    assert (done["taken"], done["saved"], done["parked"]) == (4, saved, True)
    assert sum("still saving" in s for s in said) == 1
    assert "3 picture(s) NEVER CAME" in ninanight.lines({**done, "never_came": 3})[0] and "NEVER" not in ninanight.lines(done)[0]
    assert ("leave N.I.N.A. open" if stuck else "Pictures saved: 4, all it took") in ninanight.lines(done)[0]


def test_a_camera_that_stops_giving_pictures_is_told_to_its_person_once(rig, monkeypatch):
    state, pattern = rig
    report, gone, sent = ninanight.nina.report, [0], []
    monkeypatch.setattr(ninanight.nina, "report", lambda port=0: {**report(port), "last_picture": None, "never_came": {"pictures": gone[0], "in_a_row": gone[0]}})
    monkeypatch.setattr(ninanight.nina, "lines", lambda now: ["sequence: running"])
    ninanight.start("M33", pattern, 1)

    def sleep(_):
        gone[0] += 1
        if gone[0] > 5:
            state.update(running=False, parked=True)
    ninanight.follow(say=lambda _: None, sleep=sleep, send=sent.append)
    assert len(sent) == 1 and "none of its last 3 pictures" in sent[0]
