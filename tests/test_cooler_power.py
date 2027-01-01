"""The cooler's no-12 V checks (altair.AltairCamera.ramp), without a camera.

3 December 2026: twice the keeper closed the camera blaming the 12 V lead
when the sensor, carried out of the warm house, had cooled by itself to its
set point and the cooler rightly drew nothing. The camera reports only the
cooler's own output, never the 12 V: these say when nothing drawn counts.
"""
import pytest

import altair


class Clock:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def camera(degrees, level, share, ambient=15.0, target=-5.0):
    cam = object.__new__(altair.AltairCamera)
    cam.flags, cam.target, cam.level, cam.ambient = altair.TEC, target, level, ambient
    cam._stepped, cam.cooler_on_at = 0.0, 0.0
    cam.reading = {"degrees": degrees, "share": share}
    cam.temperature = lambda: cam.reading["degrees"]
    cam.tec_power = lambda: None if cam.reading["share"] == "none" else (0.0, cam.reading["share"])
    cam.obeying = lambda degrees: None
    cam.target_held = lambda: None
    cam._set_point = lambda level: None
    cam.failed = []

    def fail_safe(why, kind=None):
        cam.failed.append(why)
        raise altair.CameraError(why)
    cam.fail_safe = fail_safe
    return cam


def run(cam, clock, seconds, step=5.0):
    """ramp() every `step` seconds for `seconds`; the set point left where it is."""
    end = clock.t + seconds
    while clock.t < end:
        level = cam.level
        cam.ramp(clock)
        cam.level = level
        clock.t += step


def test_sensor_at_its_set_point_from_the_warm_house():
    cam, clock = camera(degrees=9.65, level=9.6, share=0.0), Clock()
    run(cam, clock, 400)
    assert cam.failed == []


def test_sensor_below_its_set_point_cooling_by_itself():
    cam, clock = camera(degrees=7.2, level=7.5, share=0.0, ambient=11.0), Clock()
    run(cam, clock, 400)
    assert cam.failed == []


def test_small_wobble_above_the_set_point():
    cam, clock = camera(degrees=5.4, level=5.0, share=0.0), Clock()
    run(cam, clock, 400)
    assert cam.failed == []


def test_lead_out_sensor_well_above_its_set_point():
    cam, clock = camera(degrees=8.0, level=4.0, share=0.0), Clock()
    with pytest.raises(altair.CameraError, match="may be out"):
        run(cam, clock, 400)


def test_no_power_reading_with_the_ramp_held_is_said_as_unread():
    cam, clock = camera(degrees=8.0, level=4.0, share="none"), Clock()
    with pytest.raises(altair.CameraError, match="has not said what it draws"):
        run(cam, clock, 400)
    assert "12 V" not in cam.failed[0] and not cam.cooler_unpowered(clock)


def test_powered_cooler_never_fails():
    cam, clock = camera(degrees=8.0, level=4.0, share=0.6), Clock()
    run(cam, clock, 400)
    assert cam.failed == []


def test_warm_up_says_each_step():
    """4 December 2026: the warm-up said nothing for seven minutes; now each
    step says the sensor's reading and keeps it for keeper.json."""
    class Handle:
        def put_Temperature(self, v):
            pass

        def put_Option(self, o, v):
            pass

        def get_Option(self, o):
            return 0

    class Lib:
        HRESULTException = RuntimeError
        ALTAIRCAM_OPTION_TEC = 1

    cam = camera(-5.0, -5.0, 0.1, ambient=4.0)
    cam.handle, cam.lib, cam.disobeying = Handle(), Lib(), False
    reads = iter(range(-5, 30, 3))
    cam.temperature = lambda: float(next(reads))
    lines = []
    assert cam.warm_up(say=lines.append, sleep=lambda s: None)
    steps = [line for line in lines if line.startswith("camera: warming: sensor")]
    assert len(steps) == 3 and "min left" in steps[-1]
    assert cam.warm_now is not None and cam.warm_finished
