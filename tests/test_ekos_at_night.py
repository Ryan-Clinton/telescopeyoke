"""A command that needs a KStars of its own while `indicam.py night` has the camera: only the KStars changes (1 January 2027: it would have
turned the cooler off at -5 °C and stopped the camera's driver)."""
import sys

import pytest

import ekos
import indicam


@pytest.fixture
def night(monkeypatch, tmp_path):
    """The night's hold, as its file says it, and what was done, in order."""
    held = {"state": "ready", "taking": 0, "done": []}
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "said_file", lambda: tmp_path / "said.jsonl")
    monkeypatch.setattr(ekos.activity, "set_", lambda *a, **k: None)
    monkeypatch.setattr(ekos.activity, "clear", lambda *a, **k: None)
    monkeypatch.setattr(indicam, "night_now", lambda: {"state": held["state"]})
    monkeypatch.setattr(ekos, "get", lambda module, name: 2 if module == "Ekos" else held["taking"])
    monkeypatch.setattr(ekos, "_stop", lambda: held["done"].append("the night's closed"))
    monkeypatch.setattr(ekos, "ours", lambda: [(1, "1")])
    monkeypatch.setattr(ekos, "camera_driver", lambda action: pytest.fail("the camera's driver was touched"))
    monkeypatch.setattr(indicam, "uncooled", lambda: pytest.fail("the cooler was touched"))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    return held


def test_only_the_kstars_changes_and_the_nights_comes_back(night):
    result = ekos.with_camera(say=lambda s: None, run=lambda say: night["done"].append("run") or {}, at_night=True)
    assert night["done"] == ["the night's closed", "run"] and result["night_back"] is True and "why" not in result


def test_the_nights_comes_back_after_a_run_that_fails(night):
    result = ekos.with_camera(say=lambda s: None, run=lambda say: sys.exit("KStars did not come up"), at_night=True)
    assert result["night_back"] is True and "did not come up" in result["why"]


@pytest.mark.parametrize("state, taking, at_night", [("ready", 0, False), ("ready", 3, True), ("cooling", 0, True)])
def test_otherwise_everything_is_left_as_it_is(night, state, taking, at_night):
    night.update(state=state, taking=taking)
    result = ekos.with_camera(say=lambda s: None, run=lambda say: pytest.fail("run"), at_night=at_night)
    assert night["done"] == [] and result["why"] and "night_back" not in result
