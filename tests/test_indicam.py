"""indicam.py's cooling and its reading of the frames, on a pretend driver."""
import numpy as np
import pytest

import indicam
import interface

CAM = "Cam"
CALL = indicam.pull_lead        # the real one: every test has it stubbed


@pytest.fixture(autouse=True)
def own_records(monkeypatch, tmp_path):
    monkeypatch.setattr(indicam, "AIM_FILE", tmp_path / "aim.json")
    monkeypatch.setattr(indicam, "WATCH_FILE", tmp_path / "watch.json")
    monkeypatch.setattr(indicam, "CONNECT_FILE", tmp_path / "connect.json")
    monkeypatch.setattr(indicam, "fault_latched", lambda: None)     # never this rig's own kept fault
    monkeypatch.setattr(indicam, "pull_lead", lambda why: None)     # nor the room's lights and the phone


class Cold:
    """The newer driver as its source has it: the cooler's switch says ON as it
    connects whatever the cooler does, an ON asked of one already ON does
    nothing, and a target above the sensor does not start it. The camera has
    its own held target and goes straight there."""

    def __init__(self, held, now, cooler=False):
        self.held, self.now, self.cooler, self.switch, self.t = held, now, cooler, True, 0.0
        self.connected, self.messages, self.props, self.did = False, [], {}, []

    def devices(self):
        return [CAM, "MyFocuserPro2"]

    def ask_again(self, device):
        self.props = {(CAM, "CCD_TEMPERATURE"): {"updates": self.t, "state": "Ok"}}

    def pump(self, seconds):
        self.t += seconds
        goal = self.held if self.cooler else 20.0
        step = min(abs(goal - self.now), 0.3 * seconds)
        self.now += step if goal > self.now else -step

    def wait(self, test, timeout, what):
        assert test(), what

    def get(self, device, name, element=None):
        on = {True: "On", False: "Off"}
        return {"CONNECTION": on[self.connected], "CCD_TEMPERATURE": str(self.now),
                "CCD_COOLER_POWER": "30" if self.cooler else "0",
                "CCD_COOLER": on[self.switch] if element == "COOLER_ON" else {"COOLER_ON": on[self.switch]}}.get(name)

    def set(self, device, name, **items):
        self.did.append((name, *items))
        if name == "CONNECTION":
            self.connected = "CONNECT" in items
        elif name == "CCD_COOLER":
            wanted = "COOLER_ON" in items
            if wanted != self.switch:
                self.switch = self.cooler = wanted
        elif name == "CCD_TEMPERATURE":
            if items["CCD_TEMPERATURE_VALUE"] < self.now:
                self.cooler = self.switch = True
            self.held = items["CCD_TEMPERATURE_VALUE"]

    def close(self):
        pass


@pytest.mark.parametrize("cooler, now", [(False, 0.8), (False, -0.3), (True, 0.0)])
def test_a_cold_camera_taken_over_stays_at_its_target(monkeypatch, tmp_path, cooler, now):
    d = Cold(held=0.0, now=now, cooler=cooler)
    monkeypatch.setattr(indicam.indi, "Indi", lambda *a: d)
    monkeypatch.setattr(indicam, "COLD_FILE", tmp_path / "cold.json")
    indicam.take_cold(0.0, clock=lambda: d.t)
    assert d.cooler and d.held == 0.0 and abs(d.now) < 0.5
    assert indicam.kept_aim(CAM) == 0.0         # so the service's watch leaves its cooler on
    seen = indicam.records.read(tmp_path / "cold.json")["seen"]
    assert max(abs(c) for _, c, _, _ in seen) < 3


def test_a_sensor_that_leaves_its_target_is_let_go(monkeypatch, tmp_path):
    d = Cold(held=0.0, now=0.5)
    d.set = lambda device, name, **items: setattr(d, "connected", "CONNECT" in items) if name == "CONNECTION" else None
    monkeypatch.setattr(indicam.indi, "Indi", lambda *a: d)
    monkeypatch.setattr(indicam, "COLD_FILE", tmp_path / "cold.json")
    said = []
    monkeypatch.setattr(indicam, "shut", lambda c, cam, why, kind: said.append(why) or why)
    with pytest.raises(interface.Refusal, match="not taken over cold"):
        indicam.take_cold(0.0, clock=lambda: d.t)
    assert said


class Driver:
    """A camera whose sensor falls at `rate` °C a minute, whatever ramp is set."""

    def __init__(self, rate, start=20.0):
        self.rate, self.t, self.now, self.goal, self.aims = rate, 0.0, start, start, []
        self.props = {}

    def pump(self, seconds):
        self.t += seconds
        self.now = max(self.goal, self.now - self.rate * seconds / 60)

    def get(self, device, name, element=None):
        return str(self.now)

    def set(self, device, name, **items):
        if name == "CCD_TEMP_RAMP":
            self.ramp = items["RAMP_SLOPE"]
            return
        self.goal = items["CCD_TEMPERATURE_VALUE"]
        self.aims.append(self.goal)


def test_the_cooler_starts_half_a_degree_down_and_is_left_there():
    d, seen = Cold(held=10.0, now=20.0), []        # as warm as its room, so it stands still until cooled
    d.switch = False
    indicam.settle(d, CAM, 60, seen.append, clock=lambda: d.t)
    assert d.held == 19.5 and d.cooler and min(seen) == pytest.approx(19.5) and d.t >= 60


def test_a_first_step_that_plunges_ends_the_check():
    d = Cold(held=10.0, now=18.0)
    d.switch = False
    d.set = lambda device, name, **items: setattr(d, "cooler", True) if name == "CCD_TEMPERATURE" else None    # held stays 10
    with pytest.raises(interface.Refusal, match="not gentle"):
        indicam.settle(d, CAM, 60, lambda t: None, clock=lambda: d.t)
    assert d.now > 14


def test_the_drivers_ramp_is_used_where_it_holds():
    d = Driver(rate=1.0)
    assert indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t) and d.aims == [-5]


def test_the_first_frame_waits_for_a_sensor_that_goes_a_little_past():
    d = Driver(rate=0)
    d.goal = -99
    after = lambda t: -5.6 if 20 < t < 100 else -5.0           # as on 29 December 2026
    d.get = lambda device, name, element=None: str(after(d.t))
    got = indicam.steady(d, CAM, -5, lambda t: None, clock=lambda: d.t)
    assert 215 <= got["after_s"] <= 225 and got["sensor_c"] == [-5.6, -5.0]
    d.get = lambda device, name, element=None: "-5.8"
    with pytest.raises(interface.Refusal, match="did not steady"):
        indicam.steady(d, CAM, -5, lambda t: None, clock=lambda: d.t)


def test_a_refused_target_is_asked_for_again_and_a_taken_one_is_not():
    d = Driver(rate=1.0)
    prop, take = {"state": "Alert"}, d.set
    d.props = {(CAM, "CCD_TEMPERATURE"): prop}

    def refuses_the_first(device, name, **items):
        take(device, name, **items)
        if name == "CCD_TEMPERATURE":
            if len(d.aims) == 1:
                d.goal = d.now
            else:
                prop["state"] = "Busy"
    d.set = refuses_the_first
    assert indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t) and d.aims == [-5, -5]


def test_a_ramp_that_does_not_hold_ends_the_check():
    d = Driver(rate=20.0)
    with pytest.raises(interface.Refusal, match="did not hold"):
        indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)
    assert d.aims == [-5] and d.t < 60 and d.ramp == 0      # no steps of ours; off, for the warm-up's


def test_never_below_the_floor():
    with pytest.raises(interface.Refusal):
        indicam.aim(Driver(1), CAM, -5.5)


def test_the_frames_judged():
    good = {"EXPTIME": 60.0, "GAIN": 800.0, "OFFSET": 50, "CCD-TEMP": -5.0, "DATE-OBS": "2026-12-19T23:00:00",
            "XBINNING": 1, "READSPD": 0, "SET-TEMP": -5.0}
    rows = [{"took_s": 61, "sensor_c": -5.0, "level": 200, "header": good},
            {"took_s": 80, "sensor_c": -4.9, "level": 201, "header": {**good, "GAIN": 100.0, "OFFSET": None}},
            {"error": "timed out"}]
    said = indicam.judge(rows, 60, 800, 50)
    assert (said["asked"], said["arrived"], said["late"]) == (3, 2, 1)
    assert said["header_gaps"] == ["GAIN says 100.0, not 800", "no OFFSET"]
    kept = {"target_c": -5, "ramp_held": True, "summary": said}
    assert not any("light" in x for x in indicam.verdict(kept))
    kept["summary"] = {**said, "level_adu": [87.0, float(indicam.WHITE)]}       # daylight past the cap, after a dark first frame
    assert any("light on the sensor" in x for x in indicam.verdict(kept))


def test_a_header_is_checked_against_the_sensor_and_the_clock():
    card = {"EXPTIME": 60.0, "GAIN": 800, "OFFSET": 50, "CCD-TEMP": 21.0, "DATE-OBS": "not a time"}
    said = indicam.gaps(card, 60, 800, 50, sensor=-5.0, asked=1797721943.0)
    assert {"CCD-TEMP is not the sensor's temperature", "DATE-OBS cannot be read", "no XBINNING", "no READSPD"} <= set(said)


def test_a_readout_speed_or_target_that_is_not_the_one_asked_is_named():
    card = {"EXPTIME": 60.0, "GAIN": 800, "OFFSET": 50, "CCD-TEMP": -5.0, "DATE-OBS": "2026-12-29T14:00:00", "XBINNING": 1,
            "READSPD": 0, "SET-TEMP": -5.0}
    row = {"took_s": 60.5, "sensor_c": -5.0, "level": 50, "header": card, "speed": 0}
    assert indicam.judge([row], 60, 800, 50, 3, 0.0)["header_gaps"] \
        == ["READSPD says 0, not 3", "SET-TEMP says -5.0, not 0", "the driver says readout speed 0, not 3"]
    assert indicam.judge([row], 60, 800, 50, 0, -5.0)["header_gaps"] == []


def test_a_fall_straight_to_the_target_is_no_ramp():
    d = Driver(rate=60.0)           # 5 °C in 5 s
    d.now = d.goal = 0.0
    with pytest.raises(interface.Refusal, match="did not hold"):
        indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)


def test_a_sensor_that_stops_short_is_said():
    class Stuck(Driver):
        def pump(self, seconds):
            super().pump(seconds)
            self.now = max(self.now, -0.9)
    d = Stuck(rate=1.0)
    with pytest.raises(interface.Refusal, match="stayed at -0.9"):
        indicam.go(d, CAM, -5, lambda s: None, lambda t: None, clock=lambda: d.t)


class Watched(Driver):
    """A connected camera as the guard sees it: its sends counted, its driver obeying or not."""

    def __init__(self, obeys=True):
        super().__init__(1.0)
        self.obeys, self.on, self.cooler, self.sent = obeys, "On", "On", []
        self.props = {(CAM, "CCD_TEMPERATURE"): {"updates": 1, "state": "Busy"}}

    def get(self, device, name, element=None):
        return {"CONNECTION": self.on, "CCD_COOLER": self.cooler}.get(name, str(self.now))

    def devices(self):
        return [CAM] if self.on else []

    def set(self, device, name, **items):
        self.sent.append(name)
        if name == "CONNECTION" and self.obeys:
            self.on = "Off"

    def wait(self, test, timeout, what=""):
        import indi
        if not test():
            raise indi.IndiError(f"timed out waiting for {what}")

    def look(self, guard, seconds=10, fresh=True):
        self.t += seconds
        self.props[(CAM, "CCD_TEMPERATURE")]["updates"] += fresh
        guard()


@pytest.fixture
def latched(monkeypatch):
    kept = []
    monkeypatch.setattr(indicam, "latch_fault", lambda why, kind: kept.append(kind))
    monkeypatch.setattr(indicam, "fault_latched", lambda: None)
    return kept


def test_a_sensor_colder_than_it_was_told_is_stopped(latched):
    d = Watched()
    guard = indicam.Guard(d, CAM, clock=lambda: d.t)
    d.aimed, d.now = 11.0, -8.8     # 19 November 2026
    d.look(guard)
    with pytest.raises(interface.Refusal, match="the driver confirms it"):
        d.look(guard)
    assert d.sent == ["CCD_COOLER", "CONNECTION"] and latched == [indicam.RUNAWAY]


@pytest.mark.parametrize("ends, said", [(True, "so it was stopped"), (False, "NOT CONFIRMED OFF")])
def test_a_driver_that_does_not_let_go_is_stopped(latched, ends, said):
    d = Watched(obeys=False)
    guard = indicam.Guard(d, CAM, clock=lambda: d.t, stop_driver=lambda: ends and setattr(d, "on", None))
    d.now = -8.8
    d.look(guard)
    with pytest.raises(interface.Refusal, match=said):
        d.look(guard)


def test_a_reading_that_stops_is_unknown_not_healthy(latched):
    d = Watched()
    guard = indicam.Guard(d, CAM, clock=lambda: d.t)
    d.look(guard)
    with pytest.raises(interface.Refusal, match="no reading of the sensor"):
        for _ in range(10):
            d.look(guard, fresh=False)
    assert latched == [indicam.UNREAD]


def test_an_exposure_goes_unread_and_is_counted(latched):
    d = Watched()
    guard = indicam.Guard(d, CAM, clock=lambda: d.t)
    d.look(guard)
    d.props[(CAM, "CCD_EXPOSURE")] = {"state": "Busy"}      # the driver does not read during one
    for _ in range(12):
        d.look(guard, fresh=False)
    d.props[(CAM, "CCD_EXPOSURE")] = {"state": "Ok"}
    d.look(guard)
    assert guard.blind == 130 and not latched


def test_a_camera_connected_with_a_fault_kept_is_let_go(latched, monkeypatch, tmp_path):
    monkeypatch.setattr(indicam, "WATCH_FILE", tmp_path / "watch.json")
    monkeypatch.setattr(indicam, "fault_latched", lambda: {"reason": "x", "kind": "runaway", "cleared_at": None})
    d, said = Watched(), []
    d.devices = lambda: [CAM]
    indicam.service_watch(d, {}, say=said.append, send=lambda text, say: said.append(text))
    assert d.on == "Off" and len(said) == 2 and indicam.watched()


def test_a_kept_fault_refuses_the_connection(monkeypatch):
    monkeypatch.setattr(indicam, "fault_latched", lambda: {"reason": "x", "cleared_at": None})
    with pytest.raises(interface.Refusal, match="failed safe"):
        indicam.open_camera()


def test_a_warm_up_that_goes_nowhere_does_not_pass():
    d = Driver(0.0)
    d.now = d.goal = -5.0
    d.get = lambda device, name, element=None: "On" if name == "CONNECTION" else "60" if name == "CCD_COOLER_POWER" else str(d.now)
    d.set = lambda *a, **k: None
    warming = indicam.warm(d, CAM, 20.0, lambda s: None, clock=lambda: d.t)
    assert not warming["reached"]
    assert "the warm-up did not get there" in indicam.verdict({"target_c": -5, "warming": warming, "ramp_held": True,
        "summary": {"asked": 1, "arrived": 1, "late": 0, "sensor_c": [-5, -5], "header_gaps": []}})


def test_the_image_is_the_camera_asked():
    import indi
    client = indi.Indi.__new__(indi.Indi)
    client.blobs, client._send = [], lambda xml: None
    client.set = lambda *a, **k: client.blobs.extend([("Guide", ".fits", b"g"), (CAM, ".fits", b"main")])
    client.pump = lambda s: None
    assert client.expose(CAM, 1.0) == (".fits", b"main")


def test_frames_of_another_program_are_matched_by_what_they_say(monkeypatch):
    import stacking
    assert stacking.matches({"GAIN": 800.0}, {"GAIN": 800}, ("GAIN",))
    assert not stacking.matches({"GAIN": 100}, {"GAIN": 800}, ("GAIN",))
    heads = {"warm": {"INSTRUME": "c", "CCD-TEMP": 21.0}, "cold": {"INSTRUME": "c", "CCD-TEMP": -5.1},
             "ours": {"INSTRUME": "c", "TY_ONTGT": True, "SET-TEMP": -5.0}, "unread": {"INSTRUME": "c"}}
    monkeypatch.setattr(stacking.fits, "getheader", lambda path, ext=0: heads[path])
    monkeypatch.setattr(stacking.config, "hardware", lambda: {"cameras": {"c": {"cooled": True, "tec_target": -5}}})
    assert stacking.on_target(list(heads), say=lambda s: None) == ["cold", "ours"]


def test_warming_is_stepped_where_the_ramp_did_not_hold():
    class Warming(Driver):
        def pump(self, seconds):
            self.t += seconds
            self.now = self.goal            # follows at once

        def get(self, device, name, element=None):
            return "On" if name == "CONNECTION" else str(self.now)

        def set(self, device, name, **items):
            if name == "CCD_TEMPERATURE":
                super().set(device, name, **items)
            else:
                self.off = items
    d = Warming(rate=1.0, start=-5.0)
    indicam.warm(d, CAM, 20.0, lambda s: None, ramped=False, clock=lambda: d.t)
    assert max(b - a for a, b in zip(d.aims, d.aims[1:])) <= indicam.STEP_C and d.off == {"COOLER_OFF": "On"}
    assert d.t > 20 * 60


def test_a_device_taken_away_takes_its_properties():
    from xml.etree.ElementTree import Element

    import indi
    client = indi.Indi.__new__(indi.Indi)
    client.props, client.messages = {(CAM, "CONNECTION"): {}, (CAM, "X"): {}, ("Other", "X"): {}}, []
    client._handle(Element("delProperty", device=CAM))
    assert list(client.props) == [("Other", "X")]


def test_the_services_watch_knows_the_target_our_command_set(latched):
    """Its client is not the one that asked: 20 December 2026's fall, 19.9 asked, 12.5 read."""
    asker, d = Watched(), Watched()
    asker.goal = 0
    indicam.aim(asker, CAM, 19.9)
    guard = indicam.Guard(d, CAM, clock=lambda: d.t, service=True)
    d.now = d.goal = 12.5
    d.look(guard)
    with pytest.raises(interface.Refusal, match="set to 19.9"):
        d.look(guard)
    assert not indicam.AIM_FILE.exists()


@pytest.mark.parametrize("service", [True, False])
def test_a_warm_up_is_judged_from_where_it_began(latched, service):
    """29 December 2026: -4.8 with the target at 24.2 was taken for a runaway and the cooler shut off."""
    d = Watched()
    d.now = -4.8
    indicam.aim(d, CAM, 24.2)
    guard = indicam.Guard(d, CAM, clock=lambda: d.t, service=service)
    for d.now in (-4.8, -5.1, -4.0, -2.0, 3.0):
        d.look(guard)
    assert not latched
    d.now = -10.5           # driven down instead of up: still stopped
    d.look(guard)
    with pytest.raises(interface.Refusal, match="set to 24.2"):
        d.look(guard)


def test_a_cooler_nobody_of_ours_started_is_turned_off(latched):
    d = Watched()
    guard = indicam.Guard(d, CAM, clock=lambda: d.t, service=True)
    d.look(guard)
    assert d.sent == ["CCD_COOLER"] and d.on == "On"
    d.look(guard)
    with pytest.raises(interface.Refusal, match="no target of ours"):
        d.look(guard)
    off = Watched()
    off.cooler = {"COOLER_ON": "Off"}
    off.get = lambda device, name, element=None: "Off" if name == "CCD_COOLER" else Watched.get(off, device, name)
    guard = indicam.Guard(off, CAM, clock=lambda: off.t, service=True)
    off.look(guard)
    assert off.sent == []


@pytest.mark.parametrize("known", ["On", None])
def test_a_lost_link_is_never_a_confirmed_shutdown(latched, known):
    import indi
    d = Watched()
    d.on = known

    def lost(*a, **k):
        raise indi.IndiError("INDI server closed the connection")
    d.set = d.pump = lost
    said = indicam.shut(d, CAM, "why", stop_driver=lambda: None)
    assert "NOT CONFIRMED OFF" in said and latched


def test_a_watched_camera_whose_temperature_goes_stays_watched(latched):
    d, said = Watched(), []
    indicam.aim(Driver(1.0), CAM, -5.0)
    guards = {CAM: indicam.Guard(d, CAM, clock=lambda: d.t, service=True)}
    d.look(guards[CAM])
    d.props.clear()
    real = Watched.get
    d.get = lambda device, name, element=None: None if name == "CCD_TEMPERATURE" else real(d, device, name)
    for _ in range(10):
        d.t += 10
        indicam.service_watch(d, guards, say=said.append, send=lambda text, say: None)
    assert any("no reading of the sensor" in line for line in said) and d.on == "Off"


def test_a_kept_fault_stops_every_temperature_and_the_warm_up(monkeypatch):
    monkeypatch.setattr(indicam, "fault_latched", lambda: {"reason": "x", "cleared_at": None})
    d = Watched()
    with pytest.raises(interface.Refusal, match="failed safe"):
        indicam.aim(d, CAM, 5.0)
    assert d.sent == [] and not indicam.AIM_FILE.exists()
    assert indicam.warm(d, CAM, 20.0, lambda s: None) is None
    assert d.sent == ["CCD_COOLER"]


def test_a_target_dies_with_the_command_that_set_it(monkeypatch):
    d = Driver(1.0)
    indicam.aim(d, CAM, 5.0)
    assert indicam.kept_aim(CAM) == 5.0
    monkeypatch.setattr(indicam.jobs, "running", lambda *a: False)
    assert indicam.kept_aim(CAM) is None


@pytest.mark.parametrize("fall, stays", [(0.0, True), (0.5, False)])
def test_the_first_seconds_connected_are_watched(monkeypatch, fall, stays):
    d = Watched()
    d.cooler = "Off"
    d.now, d.cooler_at_connect, d.close = 23.0, {"COOLER_ON": "On"}, lambda: None
    d.pump = lambda seconds: (setattr(d, "t", d.t + seconds), setattr(d, "now", d.now - fall * seconds))
    d.wait = lambda test, *a, **k: test()
    monkeypatch.setattr(indicam, "open_camera", lambda: (d, CAM))
    let_go = []
    monkeypatch.setattr(indicam, "shut", lambda *a, **k: let_go.append(a) or "let go")
    if stays:
        assert indicam.uncooled(clock=lambda: d.t) == CAM
    else:
        with pytest.raises(interface.Refusal, match="let go"):
            indicam.uncooled(clock=lambda: d.t)
    kept = indicam.records.read(indicam.CONNECT_FILE, empty=None)
    assert bool(let_go) is not stays and kept["seen"] and kept["cooler_at_connect"] == {"COOLER_ON": "On"}


@pytest.mark.parametrize("falls, came", [(0.5, 3), (4.0, 1)])
def test_ekos_takes_the_hold_and_a_fast_fall_ends_it(monkeypatch, tmp_path, falls, came):
    import argparse

    import ekos
    import ekoscapture
    calls, kept = [], {"frames": []}
    monkeypatch.setattr(ekos, "start", lambda: calls.append("start"))
    monkeypatch.setattr(ekos, "stop", lambda: calls.append("stop"))
    monkeypatch.setattr(indicam, "watched", lambda *a: 1.0)
    monkeypatch.setattr(indicam, "power", lambda *a: 50)

    class Cold(Driver):
        def get(self, device, name, element=None):
            return {"CCD_COOLER": {"COOLER_ON": "On"}, "CONNECTION": "On", "CCD_TEMP_RAMP": {}}.get(name, "-5.0")

    class Watch:
        seen = [(0, -5.0)]

        def __call__(self):
            pass

    def steady(folder, seconds, count, gain, offset, meanwhile, speed=None):
        for n in range(3):              # three of the four asked for
            Watch.seen = [(0, -5.0), (30, -5.0 - (falls if n else 0))]
            meanwhile()
            (tmp_path / f"{n}.fits").touch()
            yield tmp_path / f"{n}.fits", {"EXPTIME": 60.0}, np.zeros((16, 16)), 1000.0 + 61 * n
    monkeypatch.setattr(ekoscapture, "steady", steady)
    args = argparse.Namespace(exposure=60, gain=800, offset=50, speed=3)
    job = argparse.Namespace(expect=lambda *a: None, reading=lambda *a: None)

    def hold():
        indicam.ekos_hold(Cold(1), CAM, args, 4, tmp_path / "x.json", Watch(), lambda line: None, lambda: None, kept, job)
    if falls > indicam.FASTEST:
        with pytest.raises(interface.Refusal):
            hold()
        assert "ekos" not in kept
    else:
        hold()
        assert kept["ekos"]["connected_after"] and len(kept["frames"]) == 4 and "error" in kept["frames"][-1]
    assert calls == ["start", "stop"] and sum("error" not in row for row in kept["frames"]) == came


class Pulled:
    """A camera whose lead is pulled at 5 s and put back at 15, as INDI's hot-plug has it: the device goes, then comes
    back not connected. `silent`: a driver that never says so. `chases`: one whose cooler starts by itself."""

    def __init__(self, silent=False, chases=False, returns=True):
        self.t, self.silent, self.chases, self.returns, self.connected, self.did = 0.0, silent, chases, returns, True, []
        self.props, self.back = {}, False

    def pump(self, seconds):
        self.t += seconds
        if not self.silent and 5 <= self.t:
            self.back = self.returns and self.t >= 15
            if not self.back:
                self.connected = False

    def get(self, device, name, element=None):
        if not self.silent and self.t >= 5 and not self.back:
            return None
        on = "On" if self.chases and self.back and self.connected else "Off"
        said = {"CONNECTION": {"CONNECT": "On" if self.connected else "Off"}, "CCD_COOLER": {"COOLER_ON": on},
                "CCD_COOLER_POWER": {"COOLER_POWER": "21" if on == "On" else "0"},
                "CCD_TEMPERATURE": {"CCD_TEMPERATURE_VALUE": "21"}}.get(name)
        return said if element is None or said is None else said.get(element)

    def set(self, device, name, **items):
        self.did.append((name, *items))

    def connect(self, device):
        self.connected = True

    def ask_again(self, device):
        pass

    def close(self):
        pass


@pytest.mark.parametrize("how, wrong", [
    ({}, None), ({"silent": True}, "never said the camera had gone"),
    ({"returns": False}, "did not find the camera again"), ({"chases": True}, "cooler ran with nobody asking")])
def test_a_camera_pulled_and_put_back(monkeypatch, tmp_path, how, wrong):
    from types import SimpleNamespace
    cam = Pulled(**how)
    monkeypatch.setattr(indicam, "open_camera", lambda: (cam, CAM))
    monkeypatch.setattr(indicam, "Guard", lambda *a: lambda: None)
    monkeypatch.setattr(indicam.time, "monotonic", lambda: cam.t)
    monkeypatch.setattr(indicam.config, "DATA", tmp_path)
    monkeypatch.setattr(indicam, "frame", lambda *a, **k: {"took_s": 1.4})
    heard = []
    monkeypatch.setattr(indicam, "aloud", lambda key: heard.append((key, cam.t)))
    monkeypatch.setattr(indicam.voice, "ready", lambda phrases: True)
    monkeypatch.setattr(indicam.voice, "say", lambda words: True)
    if wrong:
        with pytest.raises(SystemExit):
            indicam.replug(SimpleNamespace(wait=1))
    else:
        indicam.replug(SimpleNamespace(wait=1))
    kept = indicam.records.read(next((tmp_path / "cache" / "indicam").glob("replug-*.json")))
    assert kept["passed"] == (wrong is None) and (wrong is None or wrong in kept["against"][0])
    said = dict(heard)
    assert heard[0][0] == "pull" and heard[-1][0] == ("failed" if wrong else "passed")
    if "back" in said:
        assert said["back"] - said["gone"] >= indicam.LEAD_OUT_S


class Remembering:
    """A camera whose controller adds up its error, as the 183M's figures fit (docs/development/cooler-plunge.md):
    `keeps` says whether switching off leaves the sum, `cut_clears` whether a USB power cut does. `fault` is what goes
    wrong from `at` seconds on."""
    room = 21.0
    runs_through = False                # the cooler on through a USB power cut, as the 183M's is

    def __init__(self, keeps=True, cut_clears=False, sum=0.0, fault=None, at=0.0):
        self.keeps, self.cut_clears, self.sum, self.fault, self.at = keeps, cut_clears, sum, fault, at
        self.t, self.now, self.aim, self.on, self.drive, self.sends = 0.0, self.room, 10.0, False, 0.0, 0
        self.props = {}

    def wrong(self, fault):
        return self.fault == fault and self.t >= self.at

    def ask_again(self, device):
        self.sends += 1
        for name in ("CCD_TEMPERATURE", "CCD_COOLER_POWER"):
            if not self.wrong(name):
                self.props[(CAM, name)] = {"updates": self.sends, "state": "Alert" if self.wrong("alert") else "Busy"}

    def pump(self, seconds):
        steps = max(1, round(seconds / 0.2))
        for _ in range(steps):
            self.t += seconds / steps
            error = self.now - self.aim
            if self.on:
                self.drive = 100.0 if self.wrong("runaway") else min(100.0, max(0.0, 0.85 * error + self.sum))
                if 0 < self.drive < 100:                # held while the output is at its stop
                    self.sum += 0.036 * error * seconds / steps
            else:
                self.drive = 0.0
            self.now += (self.room - 0.85 * self.drive - self.now) * seconds / steps / 18

    def get(self, device, name, element=None):
        return {"CCD_TEMPERATURE": str(self.now), "CCD_COOLER_POWER": str(self.drive)}.get(name)

    def set(self, device, name, **items):
        if name == "CCD_COOLER" and "COOLER_ON" in items:
            self.on = True
        elif name == "CCD_COOLER" and not self.wrong("off"):
            self.on = False
            if not self.keeps:
                self.sum = 0.0
        elif name == "CCD_TEMPERATURE":
            self.aim = items["CCD_TEMPERATURE_VALUE"]
            self.on = self.on or self.aim < self.now

    def cut(self):
        self.on = self.on and self.runs_through
        if self.cut_clears:
            self.sum = 0.0
        self.pump(20)
        self.on = False                 # joined again, and switched off as it is


def remembering(monkeypatch, d, **more):
    monkeypatch.setattr(indicam, "aim", lambda client, cam, degrees: client.set(cam, "CCD_TEMPERATURE", CCD_TEMPERATURE_VALUE=degrees))
    return indicam.Memory(d, CAM, lambda: None, print, d.cut, clock=lambda: d.t, **more)


@pytest.mark.parametrize("found", [0.0, 31.0])          # let go warm, or cut off cold as on 30 December 2026
@pytest.mark.parametrize("keeps, cut_clears, says", [
    (True, False, {"remembers": True, "survives_power_cut": True, "cleared_by_unwinding": True, "power_cut_stops_cooler": True}),
    (True, True, {"remembers": True, "survives_power_cut": False, "cleared_by_unwinding": True, "power_cut_stops_cooler": True}),
    (False, True, {"remembers": False, "survives_power_cut": False, "cleared_by_unwinding": None, "power_cut_stops_cooler": True})])
def test_the_coolers_memory_is_told_from_none(monkeypatch, keeps, cut_clears, says, found):
    d = Remembering(keeps, cut_clears, sum=found)
    check = remembering(monkeypatch, d)
    check.run()
    coldest = min(row[2] for row in check.rows)
    print(f"{d.t / 60:.0f} min, coldest {coldest:.1f}")
    assert check.verdict() == says and not check.unsafe and d.t < 2700
    assert coldest > d.room - indicam.MEMORY_DEPTH_C - 1


@pytest.mark.parametrize("fault, said", [
    ("CCD_COOLER_POWER", "CCD_COOLER_POWER has not been read"), ("CCD_TEMPERATURE", "CCD_TEMPERATURE has not been read"),
    ("alert", "has not been read"), ("off", "goes on cooling")])
def test_what_is_not_read_or_not_obeyed_ends_the_check_unsafe(monkeypatch, fault, said):
    d = Remembering(fault=fault, at=150.0)
    check = remembering(monkeypatch, d)
    with pytest.raises(interface.Refusal, match=said):
        check.run()
    assert check.unsafe and check.runs_on == (fault == "off")
    if fault == "CCD_COOLER_POWER":             # unknown, never taken for nothing
        assert all(row[4] is None for row in check.rows if row[0] > 152)


def test_a_plunge_ends_the_check_unsafe(monkeypatch):
    d = Remembering(fault="runaway", at=400.0)
    check = remembering(monkeypatch, d)
    with pytest.raises(interface.Refusal, match="fell|more than anything asked"):
        check.run()
    assert check.unsafe and check.rows[-1][0] - next(row[0] for row in check.rows if row[4] == 100) <= 5     # seconds


def test_more_power_than_was_ever_seen_kept_ends_safely(monkeypatch):
    d = Remembering(sum=60.0)           # 38 % is the most in the records
    check = remembering(monkeypatch, d)
    with pytest.raises(interface.Refusal, match="was not let go"):
        check.run()
    assert check.unsafe and min(row[2] for row in check.rows) > d.room - 6


def test_the_check_ends_when_the_services_watch_does(monkeypatch):
    d = Remembering()
    check = remembering(monkeypatch, d, watching=lambda: d.t < 60)
    with pytest.raises(interface.Refusal, match="own watch"):
        check.run()
    assert check.unsafe


def test_a_camera_nothing_closes_calls_for_its_lead(latched, monkeypatch):
    called = []
    monkeypatch.setattr(indicam, "pull_lead", called.append)
    assert "NOT CONFIRMED OFF" in indicam.shut(Watched(obeys=False), CAM, "a runaway", stop_driver=lambda: None)
    assert called == ["a runaway"]


def test_the_call_for_the_lead_goes_on_when_the_phone_or_a_light_fails(monkeypatch):
    lit = []

    def broken(*_, **__):
        raise OSError("no network")

    def flash(room, colour):
        lit.append(colour)
        raise OSError("bridge gone")
    monkeypatch.setattr("notify.send", broken)
    monkeypatch.setattr("alert.settings", lambda: {"call_room": "Room"})
    monkeypatch.setattr("alert.flash", flash)
    CALL("a runaway")
    assert lit == ["Red"] * 6        # two rooms, three times


def test_a_cooler_that_runs_through_the_power_cut_is_told(monkeypatch):
    d = Remembering()
    d.runs_through = True
    check = remembering(monkeypatch, d)
    check.run()
    assert check.verdict()["power_cut_stops_cooler"] is False and not check.unsafe


class Curing(Remembering):
    """A driver that lets the power go as it starts: the target above the sensor by each of `stages`, off for a moment
    1.5 °C down, then what was asked for. One stage of 20 °C reads nothing while 10 % is still kept."""
    stages = (10, 5, 2)
    letting, wanted, idle, resting = None, None, 0.0, False

    def set(self, device, name, **items):
        if name == "CCD_TEMPERATURE" and (not self.on or self.letting is not None):
            self.wanted = items["CCD_TEMPERATURE_VALUE"]
            if self.letting is None:
                self.letting, self.idle, self.on = self.now, 0.0, True
                self.left = list(self.stages)
                self.aim = self.letting + self.left[0]
            return
        if name == "CCD_COOLER":
            self.letting, self.resting = None, False
        super().set(device, name, **items)

    def pump(self, seconds):
        for _ in range(max(1, round(seconds / 0.2))):
            super().pump(0.2)
            if self.letting is None:
                continue
            if self.resting:
                self.resting = self.now < self.letting - 0.5
                self.on = not self.resting
            elif self.now < self.letting - 1.5:
                self.resting, self.on = True, False
            self.idle = self.idle + 0.2 if self.on and self.drive <= 0 else 0.0
            if self.idle >= 5:
                self.left.pop(0)
                self.idle, self.aim = 0.0, self.letting + self.left[0] if self.left else self.wanted
                self.letting = self.letting if self.left else None


class CuringOnce(Curing):
    stages = (20,)


class CuringTwice(Curing):
    stages = (20, 2)            # 2.18's


@pytest.mark.parametrize("driver, cured", [(Curing, True), (CuringTwice, True), (CuringOnce, False), (Remembering, False)])
def test_a_driver_that_lets_the_power_go_is_told_from_one_that_does_not(monkeypatch, driver, cured):
    d = driver()
    check = remembering(monkeypatch, d)
    check.run_cure()
    print(check.starts, round(d.t / 60))
    assert check.cured() is cured


class CuringBySteps(Curing):
    stages = (20, 14, 10, 7, 5, 3, 2)           # 2.19's


@pytest.mark.parametrize("driver, cured", [(CuringBySteps, True), (Remembering, False)])
def test_a_warm_start_with_much_power_kept(monkeypatch, driver, cured):
    d = driver()
    d.room = d.now = 20.0
    check = remembering(monkeypatch, d, wound=30.0)
    if cured:
        check.run_cure()
    else:                                       # shut off soon after it starts to fall
        with pytest.raises(interface.Refusal, match="fell|below what it was due"):
            check.run_cure()
    print(check.starts, round(d.t / 60), round(min(r[2] for r in check.rows), 1), round(d.now, 1))
    assert check.unsafe != cured and min(r[2] for r in check.rows) >= -6
    assert check.cured() is True if cured else d.now > 10


# The camera back at 18 °C after a loss, 30 December 2026, 15:31, the first reading still the last before it: driver 2.19 lets
# 38 % go, then cools.
BACK = [
    (-4, -5.4),
    (0, 17.3), (10, 17.5), (21, 18.4), (31, 17.0), (42, 17.1), (52, 18.8), (62, 17.4), (73, 16.9), (83, 17.3),
    (94, 18.4), (104, 17.9), (114, 18.8), (125, 19.0), (135, 19.1), (146, 19.4), (156, 20.5), (166, 20.1),
    (177, 20.1), (187, 19.7), (198, 18.4), (208, 18.7), (218, 17.7), (229, 17.2), (239, 17.7), (250, 16.7),
    (260, 16.8), (270, 16.0), (281, 15.3), (291, 15.0)]


@pytest.mark.parametrize("falls, held", [
    (BACK + [(301, 15.9), (320, 14.5), (400, 10.0)], True),
    ([(0, 22.6), (45, 19.9), (105, 19.0), (165, 18.0)], True),              # C9's start, 30 December 2026, at 3 % power
    ([(0, 21.0), (15, 16.0)], False),                                       # that night's plunge
    ([(n * 30, 15.0) for n in range(12)] + [(400, -5.0)], False),           # going nowhere, still told
    ([(0, 22.0), (300, 17.0), (600, 12.0), (640, 9.2)], False)])            # well under way, the closer limit
def test_a_start_that_wanders_is_told_from_a_plunge(monkeypatch, falls, held):
    clock, at = [0.0], iter(falls)
    now = [next(at)[1]]

    class Falls:
        props = {}

        def pump(self, seconds):
            clock[0], now[0] = next(at)

        def set(self, *a, **k):
            pass
    monkeypatch.setattr(indicam, "aim", lambda *a: None)
    monkeypatch.setattr(indicam, "temperature", lambda *a: now[0])

    def run():
        return indicam.go(Falls(), CAM, falls[-1][1], lambda line: None, lambda t: None, clock=lambda: clock[0])
    if held:
        assert run()
    else:
        with pytest.raises(interface.Refusal, match="did not hold|has stayed at"):
            run()


def test_a_target_the_driver_has_dropped_is_told_at_once_with_its_reason(monkeypatch):
    clock, said = [0.0], []

    class Gone:
        messages = ["[ERROR] Connection write error: x."]
        props = {(CAM, "CCD_TEMPERATURE"): {"state": "Idle"}}

        def pump(self, seconds):
            clock[0] += seconds
            self.messages = [*self.messages, "[ERROR] Connection write error: x.", *(["[ERROR] why"] if clock[0] == 5 else [])]

        def get(self, *a):
            return "Off"
    monkeypatch.setattr(indicam, "aim", lambda *a: None)
    monkeypatch.setattr(indicam, "temperature", lambda *a: 24.0)
    with pytest.raises(interface.Refusal, match="let go of -5"):
        indicam.go(Gone(), CAM, -5, said.append, lambda t: None, clock=lambda: clock[0])
    assert clock[0] == 15 and said == ["  driver: [ERROR] why"]


@pytest.mark.parametrize("comes, waited", [(6, 6), (0, 0), (None, 40)])
def test_a_first_reading_of_exactly_0_is_not_where_the_sensor_began(comes, waited):
    clock = [0.0]

    class Opening:
        def pump(self, seconds):
            clock[0] += seconds

        def get(self, *a):
            return "22.8" if comes is not None and clock[0] >= comes else "0"
    indicam.first_reading(Opening(), CAM, clock=lambda: clock[0])
    assert clock[0] == waited


def test_the_warm_up_ends_when_the_camera_gets_no_warmer():
    """1 January 2027: cooled from 20 °C, warmed on a night down to 4 °C: 20 never comes, and the owner was outside waiting for it."""
    class Colder(Driver):
        def pump(self, seconds):
            self.t += seconds
            self.now = min(4.0, self.now + 2.0 * seconds / 60)

        def get(self, device, name, element=None):
            return "On" if name == "CONNECTION" else str(self.drive if name == "CCD_COOLER_POWER" and self.now >= 4 else 40 if name == "CCD_COOLER_POWER" else self.now)
        def set(self, device, name, **items):
            pass
    for drive, most in ((0.0, 11), (30.0, 46)):           # still working at it: not as warm as it gets, so waited for as before
        d = Colder(0.0, start=-5.0)
        d.drive = drive
        got = indicam.warm(d, CAM, 20.0, lambda s: None, ramped=True, clock=lambda: d.t)
        assert got["minutes"] < most and got["reached"] is (drive == 0), got
        assert drive == 0 or got["minutes"] >= 45
