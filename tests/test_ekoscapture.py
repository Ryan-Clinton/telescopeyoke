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


def test_a_filter_dither_and_refocus_are_in_the_sequence_when_asked_for():
    root = ET.fromstring(ekoscapture.sequence([{"exposure": 60, "count": 5, "filter": "Ha", "dither": 3},
                                               {"exposure": 60, "count": 5}], "/a", refocus=45))
    first, second = root.findall("Job")
    assert (first.findtext("GuideDitherPerJob"), second.findtext("GuideDitherPerJob")) == ("3", "-1")
    assert "%F" in first.findtext("PlaceholderFormat") and "%F" not in second.findtext("PlaceholderFormat")
    assert (root.find("RefocusEveryN").get("enabled"), root.findtext("RefocusEveryN")) == ("true", "45")


def test_idle_between_two_jobs_is_not_the_end(monkeypatch):
    left = ["(1,)"]
    monkeypatch.setattr(ekoscapture, "call", lambda method, *args: left[0])
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.IDLE)
    assert not ekoscapture.ended()
    left[0] = "(0,)"
    assert ekoscapture.ended()
    left[0] = "(1,)"
    monkeypatch.setattr(ekoscapture, "status", lambda: ekoscapture.ABORTED)
    assert ekoscapture.ended()


class Ekos:
    """Takes what it is asked for at once; `stops`: rounds it aborts after one frame."""

    def __init__(self, monkeypatch, folder, stops=()):
        self.folder, self.stops, self.asked, self.state = folder, stops, [], ekoscapture.IDLE
        monkeypatch.setattr(ekoscapture, "load", self.load)
        monkeypatch.setattr(ekoscapture, "start", lambda: None)
        monkeypatch.setattr(ekoscapture, "until", lambda *args: True)
        monkeypatch.setattr(ekoscapture, "status", lambda: self.state)
        monkeypatch.setattr(ekoscapture, "call", lambda *args: "(0,)")
        monkeypatch.setattr(ekoscapture.time, "sleep", lambda s: None)
        monkeypatch.setattr(ekoscapture, "whole", lambda path: ({"FILTER": path.name[0]}, None))

    def load(self, path):
        jobs = [(j.findtext("Filter"), int(j.findtext("Count"))) for j in ET.parse(path).findall("Job")]
        self.asked.append(jobs)
        stopped = len(self.asked) in self.stops
        for band, count in jobs:
            for _ in range(1 if stopped else count):
                (self.folder / f"{band}{len(list(self.folder.iterdir())):03d}.fits").touch()
        self.state = ekoscapture.ABORTED if stopped else ekoscapture.COMPLETE


WANTED = [{"filter": "L", "exposure": 1, "accepted": 3}, {"filter": "R", "exposure": 1, "accepted": 2}]


def test_only_what_was_turned_down_is_asked_for_again(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "f")
    got = ekoscapture.take(WANTED, tmp_path / "f", lambda path, *read: path.name != "L001.fits", say=lambda line: None)
    assert ekos.asked == [[("L", 3), ("R", 2)], [("L", 1)]] and got == {"L": 3, "R": 2}


def test_a_sequence_that_was_aborted_stays_so_unless_told_to_go_on(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "a", stops=(1,))
    ekoscapture.take(WANTED, tmp_path / "a", lambda *args: True, say=lambda line: None)
    assert len(ekos.asked) == 1
    ekos = Ekos(monkeypatch, tmp_path / "b", stops=(1,))
    got = ekoscapture.take(WANTED, tmp_path / "b", lambda *args: True, go_on=lambda: True, say=lambda line: None)
    assert ekos.asked[1:] == [[("L", 2), ("R", 1)]] and got == {"L": 3, "R": 2}


def test_frames_nobody_keeps_are_not_asked_for_for_ever(monkeypatch, tmp_path):
    ekos = Ekos(monkeypatch, tmp_path / "f")
    assert ekoscapture.take(WANTED, tmp_path / "f", lambda *args: False, say=lambda line: None) == {"L": 0, "R": 0}
    assert len(ekos.asked) == ekoscapture.ROUNDS
