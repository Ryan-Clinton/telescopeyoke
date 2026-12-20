"""ekoscapture.py's sequence file and its stop, without KStars."""
import xml.etree.ElementTree as ET

import pytest

import ekoscapture


def test_a_sequence_never_steers_the_cooler_and_keeps_its_settings():
    text = ekoscapture.sequence([{"exposure": 60, "count": 5, "filter": "L", "gain": 800, "offset": 50},
                                 {"exposure": 0.5, "count": 2, "type": "Dark"}], "/a/b & c")
    first, second = ET.fromstring(text).findall("Job")
    assert "Temperature>" not in text.replace("RefocusOnTemperatureDelta", "")
    assert [first.findtext(k) for k in ("Exposure", "Count", "Type", "Filter", "FITSDirectory")] \
        == ["60", "5", "Light", "L", "/a/b & c"]
    assert {v.get("name"): v.findtext("OneElement") for v in first.iter("PropertyVector")} \
        == {"CCD_CONTROLS": "800", "CCD_OFFSET": "50"}
    assert second.find("Filter") is None and not list(second.iter("PropertyVector"))


def test_stop_aborts_and_a_suspended_sequence_is_not_stopped(monkeypatch):
    asked = []
    monkeypatch.setattr(ekoscapture, "call", lambda method, *args: asked.append(method))
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.SUSPENDED)
    with pytest.raises(TimeoutError):
        ekoscapture.stop(timeout=0.1)
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.ABORTED)
    ekoscapture.stop(timeout=0.1)
    assert asked == ["abort", "abort"]
