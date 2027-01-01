"""The camera handed over cold, and a warm-up that can be called off.

17 December 2026: to free the 183M for Ekos the keeper was stopped, which
warmed the sensor for six minutes nobody could stop, a minute after the gap
arrived. These run on a pretend camera and clock.
"""
import threading

import altair
import keeper


class Handle:
    def __init__(self):
        self.temps, self.options = [], []

    def put_Temperature(self, v):
        self.temps.append(v)

    def put_Option(self, o, v):
        self.options.append((o, v))

    def get_Option(self, o):
        return dict(self.options).get(o, 1)


class Lib:
    HRESULTException = RuntimeError
    ALTAIRCAM_OPTION_TEC = 1


def camera():
    cam = object.__new__(altair.AltairCamera)
    cam.flags, cam.target, cam.level, cam.ambient = altair.TEC, 0.0, 0.0, 15.0
    cam._stepped, cam.held_since, cam.disobeying = 0.0, None, False
    cam.handle, cam.lib = Handle(), Lib()
    cam.temperature = lambda: 0.0
    return cam


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t

    def sleep(self, s):
        self.t += s


def test_cancel_keeps_the_cooler_on_and_the_target():
    cam, clock, cancel = camera(), Clock(), threading.Event()

    def sleep(s):
        clock.sleep(s)
        if clock.t >= 10:           # called off ten seconds in
            cancel.set()
    out = cam.warm_up(say=lambda _: None, sleep=sleep, clock=clock, cancel=cancel)
    assert out == "cancelled"
    assert cam.target == 0.0                      # cooling back to the night's target
    assert (Lib.ALTAIRCAM_OPTION_TEC, 0) not in cam.handle.options   # the cooler never turned off
    assert clock.t <= 11                          # within a second of the cancel


def test_cancel_after_some_steps_ramps_down_from_where_it_got():
    cam, clock, cancel = camera(), Clock(), threading.Event()

    def sleep(s):
        clock.sleep(s)
        if clock.t >= 90:
            cancel.set()
    assert cam.warm_up(say=lambda _: None, sleep=sleep, clock=clock, cancel=cancel) == "cancelled"
    assert cam.level > 0.0 and cam.target == 0.0  # the set point steps down from there by ramp()


def test_no_cancel_still_warms_and_turns_the_cooler_off():
    cam, clock = camera(), Clock()
    cam.warm_up(say=lambda _: None, sleep=clock.sleep, clock=clock, cancel=threading.Event())
    assert (Lib.ALTAIRCAM_OPTION_TEC, 0) in cam.handle.options and cam.target is None


def test_stop_waits_for_the_process_not_the_ping(monkeypatch):
    """A keeper warming does not answer a ping in time: stop must not call
    the camera closed while its process is still there."""
    checks = {"n": 0}

    def _alive():
        checks["n"] += 1
        return checks["n"] <= 3     # the process holds the camera for three looks
    monkeypatch.setattr(keeper, "running", lambda: checks["n"] == 0)   # the ping fails once warming
    monkeypatch.setattr(keeper, "_alive", _alive)
    monkeypatch.setattr(keeper, "ask", lambda *a, **k: "stopping")
    said = []
    assert keeper.stop(say=said.append, sleep=lambda s: None)
    assert checks["n"] >= 4 and said[-1].startswith("The camera is closed")


def test_messages_point_at_the_cold_handover():
    import inspect

    import camera as cammod
    text = inspect.getsource(cammod.Kept)
    assert "ty keeper stop first" not in text and "ty keeper release" in text


def test_cancel_keeps_a_zero_degree_set_point():
    """A warm-up from -3 °C cancelled at a 0 °C set point keeps 0 as the level
    (`0.0 or level` dropped it: the record and the cooler then disagree)."""
    cam, clock, cancel = camera(), Clock(), threading.Event()
    cam.target, cam.level = -3.0, -3.0
    cam.temperature = lambda: -3.0

    def sleep(s):
        clock.sleep(s)
        if clock.t >= 60:
            cancel.set()
    assert cam.warm_up(say=lambda _: None, sleep=sleep, clock=clock, cancel=cancel) == "cancelled"
    assert cam.level == 0.0 and cam.target == -3.0


class FakeClient:
    def __init__(self, state="Ok"):
        self.props, self.state, self.sent = {}, state, []

    def devices(self):
        return ["myFP2", "Altair AA183MPRO"]

    def connect(self, device):
        pass

    def wait_for(self, device, name):
        return {}

    def set(self, device, name, **items):
        self.sent.append(items)
        self.props[(device, name)] = {"state": self.state}

    def wait(self, test, timeout, what=""):
        import indi
        value = test()
        if not value:
            raise indi.IndiError(f"timed out waiting for {what}")
        return value


def handover(tmp_path, monkeypatch, **record):
    import time

    import myfp2
    import records
    path = tmp_path / "camera-handover.json"
    records.write(path, {"t": time.time(), **record}, indent=None)
    monkeypatch.setattr(keeper, "HANDOVER", path)
    monkeypatch.setattr(myfp2, "DEVICE", "myFP2")
    return myfp2, path


def test_the_target_is_set_before_the_cooler_goes_on(monkeypatch, tmp_path):
    """20 December 2026: the cooler went on first, chasing a target it had kept."""
    monkeypatch.setattr(altair.config, "DATA", tmp_path)
    monkeypatch.setattr(altair, "keep_ambient", lambda degrees: None)
    did = []

    class Held(Handle):
        target = -100

        def put_Temperature(self, v):
            self.target = v
            did.append(("target", v))

        def put_Option(self, o, v):
            did.append(("cooler", v))

        def get_Option(self, o):
            return 0 if o == Lib.ALTAIRCAM_OPTION_TEC else self.target

    cam = camera()
    cam.handle, cam.ambient = Held(), None
    cam.lib.ALTAIRCAM_OPTION_TECTARGET = 2
    cam.temperature = lambda: 20.0
    cam.cool(-5)
    assert did == [("target", 200), ("cooler", 1), ("target", int((20 - altair.RAMP_STEP_C) * 10))]


def test_a_cooler_on_by_itself_as_it_opens_is_stopped_first():
    """29 December 2026: after a power cut the 183M runs for its own 10 °C as it is opened."""
    import pytest

    class Running(Handle):
        def __init__(self, held, stops=True):
            super().__init__()
            self.on, self.held, self.stops = 1, held, stops

        def put_Option(self, o, v):
            super().put_Option(o, v)
            self.on = v if self.stops else self.on

        def get_Option(self, o):
            return {1: self.on, 2: self.held, 3: 20 * self.on, 4: 61}[o]

    def opened(held, now, stops=True, rests=None):
        cam = camera()
        said = iter(now) if isinstance(now, list) else None
        cam.handle, cam.temperature = Running(held, stops), lambda: now if said is None else next(said)
        for name, number in (("TECTARGET", 2), ("TEC_VOLTAGE", 3), ("TEC_VOLTAGE_MAX", 4)):
            setattr(cam.lib, f"ALTAIRCAM_OPTION_{name}", number)
        cam._stop_chasing(sleep=lambda s: rests.append(s) if rests is not None else None)
        return cam.handle.options

    assert opened(100, 21.0) == [(1, 0)]
    rests = []
    for says, rested in (([0.0, 0.0, 21.0, 21.0], True), ([0.0, 0.0, -0.3, -0.3], False), ([0.0] * 40, False)):
        rests.clear()
        assert opened(100, says, rests=rests) == [(1, 0)]       # the 0.0 as it opens, false or true
        assert (altair.COOLER_REST_S in rests) == rested
    assert opened(-50, -4.6) == []                  # handed over cold, at its target: left on
    assert opened(100, -0.4) == []                  # handed over cold, the camera back at its own 10 °C: left on
    with pytest.raises(altair.CameraError, match="does not stop"):
        opened(100, 21.0, stops=False)


def test_a_camera_opened_for_a_look_has_its_cooler_turned_off_and_rests_only_if_cooled():
    """It turns itself on for its own 10 °C: a warm sensor fell 11 °C in a minute of a dark (1 January 2027)."""
    for now, held, sent in ((21.0, 100, [(1, 0)]), (-4.6, -50, [])):        # warm: off; handed over cold: left on
        cam, rests, options = camera(), [], {1: 1, 2: held}
        wrote = []
        for name, number in (("TEC", 1), ("TECTARGET", 2)):
            setattr(cam.lib, f"ALTAIRCAM_OPTION_{name}", number)
        cam.handle = type("H", (), {"get_Option": lambda self, o: options[o],
                                    "put_Option": lambda self, o, v: (options.__setitem__(o, v), wrote.append((o, v)))})()
        cam.temperature = lambda: now
        cam._stop_chasing(sleep=rests.append, rest=False)
        assert wrote == sent and not rests
        cam._stop_chasing(sleep=rests.append) if sent else None
        assert rests == ([altair.COOLER_REST_S] if sent else [])


def test_the_cooler_stays_off_when_the_target_is_not_taken(monkeypatch, tmp_path):
    monkeypatch.setattr(altair, "OPENING_S", 1.0)
    import pytest
    monkeypatch.setattr(altair.config, "DATA", tmp_path)
    cam = camera()
    cam.lib.ALTAIRCAM_OPTION_TECTARGET = 2
    cam.handle.get_Option = lambda o: 0 if o == Lib.ALTAIRCAM_OPTION_TEC else -100      # whatever it is given
    cam.temperature = lambda: 20.0
    with pytest.raises(altair.CameraError, match="not turned on"):
        cam.cool(-5)
    cam.temperature = lambda: None
    with pytest.raises(altair.CameraError, match="not turned on"):
        cam.cool(-5)
    assert cam.handle.options == []


def test_the_false_zero_as_it_opens_is_not_the_sensors_temperature():
    """20 December 2026: 0.0 °C read at 22.8, and given to the cooler as its target."""
    cam = camera()
    for says, want in (([0.0, 0.0, 22.8, 22.7], 22.7), ([None, 22.8, 22.8], 22.8), ([0.0] * 20, 0.0), ([None] * 20, None)):
        readings = iter(says)
        cam.temperature = lambda: next(readings)
        assert cam._true_temperature(sleep=lambda s: None) == want


class Remembers:
    """The 183M's cooler as measured on 30 December 2026: it adds up its error, keeps the sum while off, and starts with it."""

    def __init__(self, room, sum=0.0, now=None, on=0):
        self.room, self.sum, self.now, self.on = room, sum, room if now is None else now, on
        self.held, self.volts, self.t, self.coldest, self.starts = 100, 0.0, 0.0, self.now, []

    def sleep(self, seconds):
        for _ in range(max(1, round(seconds / 0.1))):
            self.t += 0.1
            error = self.now - self.held / 10
            self.volts = min(6.1, max(0.0, 0.052 * error + self.sum)) if self.on else 0.0
            if 0 < self.volts < 6.1:
                self.sum += 0.0022 * error * 0.1
            warmed = 2.5 * min(1.0, self.t / 120)       # by being open: 24 to 26 °C in four minutes that morning
            self.now += (self.room + warmed - 14 * self.volts - self.now) * 0.1 / 18
            self.coldest = min(self.coldest, self.now)

    def put_Temperature(self, v):
        self.held = v

    def put_Option(self, o, v):
        if v and not self.on:
            self.starts.append(round(self.held / 10 - self.now, 1))
        self.on = v

    def get_Option(self, o):
        return {1: self.on, 2: self.held, 3: round(self.volts * 10), 4: 61}[o]


def cooled(monkeypatch, tmp_path, camera_, to=-5):
    monkeypatch.setattr(altair.config, "DATA", tmp_path)
    monkeypatch.setattr(altair, "keep_ambient", lambda degrees: None)
    cam = camera()
    cam.handle, cam.ambient, cam.temperature = camera_, None, lambda: round(camera_.now, 1)
    for name, number in (("TECTARGET", 2), ("TEC_VOLTAGE", 3), ("TEC_VOLTAGE_MAX", 4)):
        monkeypatch.setattr(cam.lib, f"ALTAIRCAM_OPTION_{name}", number, raising=False)
    waits = {"sleep": camera_.sleep, "clock": lambda: camera_.t}
    let_go, true, stop = cam._let_power_go, cam._true_temperature, cam._stop_chasing
    cam._let_power_go = lambda start: let_go(start, **waits)
    cam._true_temperature = lambda sleep=None: true(camera_.sleep)
    cam._stop_chasing = lambda: stop(camera_.sleep)
    cam.cool(to)
    return cam


def test_the_power_kept_from_the_last_cooling_is_let_go_first(monkeypatch, tmp_path):
    import pytest
    for room in (21.0, 5.0):                    # indoors, and a winter night colder than the camera's own 10 °C
        for on in (0, 1):                       # it may come on by itself as it is opened
            c = Remembers(room, sum=1.9, on=on)
            cooled(monkeypatch, tmp_path, c)
            c.sleep(60)
            print(room, on, round(c.t), round(c.coldest, 1), round(c.sum, 2))
            assert c.coldest > room - 5 and c.sum < 0.4 and c.on
    after = []
    for stages in (altair.LET_GO_ABOVE_C, (10.0,)):     # 10 % kept, which reads as nothing with the target far above the sensor
        with monkeypatch.context() as m:
            m.setattr(altair, "LET_GO_ABOVE_C", stages)
            some = Remembers(21.0, sum=0.6)
            cooled(m, tmp_path, some)
        some.coldest = some.now
        some.sleep(60)
        after.append(some.held / 10 - some.coldest)     # how far below its set point the start itself goes
    print([round(a, 1) for a in after])
    assert after[0] < 1.5 and after[1] > 2.5
    plain = Remembers(21.0)
    cooled(monkeypatch, tmp_path, plain)
    assert plain.t < 18 and plain.coldest > 20          # none kept: seconds
    cold = Remembers(21.0, sum=1.7, now=-4.6, on=1)
    cooled(monkeypatch, tmp_path, cold)
    assert cold.starts == [] and cold.t < 3             # handed over cold: left on, its power kept
    deaf = Remembers(21.0, sum=1.9)
    known = deaf.get_Option
    deaf.get_Option = lambda o: 1 / 0 if o == 3 and deaf.t > 3 else known(o)
    with pytest.raises(altair.CameraError, match="not read"):
        cooled(monkeypatch, tmp_path, deaf)
    assert not deaf.on
