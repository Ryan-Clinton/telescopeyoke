"""EQMod fixed-rate turns (indimount.IndiHandset._rate) against a fake INDI
client: a running axis is stopped and seen still on fresh reports before its
speed changes, a quiet driver is never taken for a still axis, a failed speed
change stops the mount, and a parked mount is refused, not unparked."""
import time

import pytest

import indimount
from interface import Refusal

DEV = indimount.DEVICE


class FakeClient:
    def __init__(self, props, reports=()):
        self.props = props
        self.reports = list(reports)    # DEStepsCurrent values EQMod sends, one per pump

    def pump(self, seconds):
        if self.reports:
            prop = self.props[(DEV, "CURRENTSTEPPERS")]
            prop["items"]["DEStepsCurrent"] = self.reports.pop(0)
            prop["updates"] = prop.get("updates", 0) + 1

    def get(self, device, name, element=None):
        prop = self.props.get((device, name))
        if prop is None:
            return None
        return prop["items"] if element is None else prop["items"].get(element)


def handset(props, reports=(), fail=None):
    hand = object.__new__(indimount.IndiHandset)
    hand.c, hand.device, hand.dec_sign = FakeClient(props, reports), DEV, 1
    hand.sent, hand.stops = [], 0

    def _set(name, **items):
        hand.sent.append((name, items))
        if name == fail:
            raise Refusal("GOTO_REFUSED", "no answer")
        if name_key(name) in props:
            props[name_key(name)]["items"].update(items)

    def _stop():
        hand.stops += 1
    hand._set, hand._stop = _set, _stop
    return hand


def test_a_refusal_is_seen_though_the_next_report_says_ok():
    """EQMod tracking: Alert, then the position report's Ok before anyone looked."""
    import xml.etree.ElementTree as ET

    import indi
    client = object.__new__(indi.Indi)
    client.props, client.messages, client.blobs = {}, ["Goto refused: past the limit"], []

    def says(state):
        client._handle(ET.fromstring(f'<setNumberVector device="{DEV}" name="EQUATORIAL_EOD_COORD" state="{state}"/>'))
    says("Ok")
    answers = ["Alert", "Ok"]
    client._send = lambda text: None
    client.pump = lambda seconds: [says(answers.pop(0)) for _ in list(answers)]
    hand = object.__new__(indimount.IndiHandset)
    hand.c, hand.device = client, DEV
    with pytest.raises(Refusal, match="past the limit"):
        hand._set("EQUATORIAL_EOD_COORD", RA="1", DEC="2")
    answers[:] = ["Busy"]
    hand._set("EQUATORIAL_EOD_COORD", RA="1", DEC="2")


def name_key(name):
    return (DEV, name)


def props(parked=False, running=False):
    return {(DEV, "TELESCOPE_PARK"): {"items": {"PARK": "On" if parked else "Off"}},
            (DEV, "TELESCOPE_MOTION_NS"): {"items": {"MOTION_NORTH": "On" if running else "Off",
                                                     "MOTION_SOUTH": "Off"}},
            (DEV, "CURRENTSTEPPERS"): {"items": {"DEStepsCurrent": "9532608"}, "updates": 1}}


def test_stale_cache_is_not_a_still_axis():
    hand = handset(props())       # EQMod sends nothing: the cache never changes
    with pytest.raises(Refusal):
        hand._wait_still(indimount.DEC, timeout=0.3)
    assert hand.stops == 1


def test_two_fresh_agreeing_reports_are_still():
    hand = handset(props(), reports=["9533000", "9532800", "9532800"])
    hand._wait_still(indimount.DEC, timeout=2)
    assert hand.stops == 0


def test_cached_report_is_not_one_of_the_two():
    hand = handset(props(), reports=["9532608"])    # the cache holds 9532608 already
    with pytest.raises(Refusal):
        hand._wait_still(indimount.DEC, timeout=0.5)


def test_ra_still_while_tracking():
    p = props()
    p[(DEV, "CURRENTSTEPPERS")]["items"]["RAStepsCurrent"] = "8388608"
    hand = handset(p)
    # Each fake report 0.2 s after the last, at the tracking rate (53 steps/s).
    hand.c.pump = lambda s, n=iter(range(1, 99)): time.sleep(s) or p[(DEV, "CURRENTSTEPPERS")].update(
        items={"RAStepsCurrent": str(8388608 + round(53 * s * next(n))), "DEStepsCurrent": "9532608"},
        updates=p[(DEV, "CURRENTSTEPPERS")]["updates"] + 1)
    hand._wait_still(indimount.RA, timeout=2)
    assert hand.stops == 0


def test_ra_slewing_is_not_still():
    p = props()
    p[(DEV, "CURRENTSTEPPERS")]["items"]["RAStepsCurrent"] = "8388608"
    hand = handset(p)
    hand.c.pump = lambda s, n=iter(range(1, 999)): time.sleep(s) or p[(DEV, "CURRENTSTEPPERS")].update(
        items={"RAStepsCurrent": str(8388608 + 5000 * next(n)), "DEStepsCurrent": "9532608"},
        updates=p[(DEV, "CURRENTSTEPPERS")]["updates"] + 1)
    with pytest.raises(Refusal):
        hand._wait_still(indimount.RA, timeout=0.5)


def test_running_axis_stopped_and_seen_still_before_speed_change():
    hand = handset(props(running=True), reports=["9533000"] * 6)
    hand._rate(indimount.DEC, -0.1)
    names = [name for name, _ in hand.sent]
    assert names.index("TELESCOPE_MOTION_NS") < names.index("SLEWSPEEDS")
    assert hand.sent[0] == ("TELESCOPE_MOTION_NS", {"MOTION_NORTH": "Off", "MOTION_SOUTH": "Off"})
    assert hand.sent[-1] == ("TELESCOPE_MOTION_NS", {"MOTION_SOUTH": "On"})


def test_failed_speed_change_stops_the_mount():
    hand = handset(props(), fail="SLEWSPEEDS")
    with pytest.raises(Refusal):
        hand._rate(indimount.DEC, 0.1)
    assert hand.stops == 1
    assert not any(items.get("MOTION_NORTH") == "On" for _, items in hand.sent)


def test_parked_mount_refused_not_unparked():
    hand = handset(props(parked=True))
    with pytest.raises(Refusal):
        hand._rate(indimount.DEC, 0.1)
    assert hand.sent == []


def test_home_when_parked_there_already_asks_the_driver_for_nothing(monkeypatch):
    hand = handset(props(parked=True))
    monkeypatch.setattr(hand, "axes", lambda: (0.0, 90.0), raising=False)
    hand.go_home(timeout=1)
    assert hand.sent == []


def test_a_park_stopped_by_something_else_is_said_at_once(monkeypatch):
    monkeypatch.setattr(indimount, "PARK_LOST_S", 0.1)
    p = props()
    hand = handset(p)
    hand._set = lambda name, **items: p[(DEV, "TELESCOPE_PARK")].update(state="Busy")
    looks = iter([None] * 5)
    hand.c.pump = lambda s: next(looks, 0) is None or p[(DEV, "TELESCOPE_PARK")].update(state="Idle")
    began = time.monotonic()
    with pytest.raises(Refusal, match="stopped before the mount was home"):
        hand.go_home(timeout=30)
    assert time.monotonic() - began < 2


class LimitsDriver(FakeClient):
    """EQMod's list of limits as scope-limits.cpp keeps it, or forgetting a point."""

    def __init__(self, forgets=None):
        super().__init__({})
        self.points, self.at, self.forgets = [], 0, forgets

    def wait_for(self, device, name, timeout=10):
        return {}

    def set(self, device, name, **items):
        self.props.setdefault((device, name), {"items": {}})["items"].update(items)
        if name == "HORIZONLIMITSMANAGE":
            self.points = []
        elif name == "HORIZONLIMITSPOINT" and items["HORIZONLIMITS_POINT_AZ"] != self.forgets:
            self.points.append(dict(items))
        elif name == "HORIZONLIMITSTRAVERSE":
            self.at = 0 if "HORIZONLIMITSLISTFIRST" in items else min(self.at + 1, len(self.points) - 1)
            self.props[(device, "HORIZONLIMITSPOINT")]["items"] = dict(self.points[self.at])


def test_eqmods_floor_is_read_back_and_a_lost_point_refused():
    indimount.kept_floor(LimitsDriver(), 20)
    with pytest.raises(Refusal, match="did not keep the 20"):
        indimount.kept_floor(LimitsDriver(forgets=180), 20)
