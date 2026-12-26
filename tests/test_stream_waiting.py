"""The waiting screen: the sky by the security camera while the kit is bagged (scopecam.waiting, SkyView)."""

import numpy as np
import pytest

import kitwatch
import stream
from broadcast import director, scopecam


@pytest.fixture
def asked(tmp_path, monkeypatch):
    monkeypatch.setattr(scopecam, "WAITING", tmp_path / "waiting.json")
    monkeypatch.setattr(director, "STATE_FILE", tmp_path / "broadcast.json")
    kit = {"state": "bagged"}
    monkeypatch.setattr(kitwatch, "status", lambda: kit)
    stream.waiting_screen("on", "0.3,0.05,0.8,0.5", say=lambda _: None)
    return kit


def test_only_while_bagged_and_asked_for(asked):
    assert scopecam.waiting()["crop"] == (0.3, 0.05, 0.8, 0.5)
    asked["state"] = "out"
    assert scopecam.waiting() is None
    asked["state"] = "bagged"
    stream.waiting_screen("off", say=lambda _: None)
    assert scopecam.waiting() is None


def test_the_director_waits_whatever_ran_last(asked, monkeypatch):
    monkeypatch.setattr(director, "gather", lambda *a: {})
    monkeypatch.setattr(director, "direct", lambda *a: {"scene": "end", "programme": "nebula", "updated": 1})
    assert director.update({}, 1)["programme"] == director.CLOUD
    asked["state"] = "out"
    assert director.update({}, 1)["programme"] == "nebula"


def test_a_lit_window_is_never_kept():
    view = scopecam.SkyView({"crop": (0, 0, 1, 1), "turn": 180, "feed": "main"})
    night = np.full((870, 1274, 3), 12, np.uint8)
    assert view.dark_sky(night) and view.brightened(night).mean() > 40
    window = night.copy()
    window[400:480, 600:660] = 250
    assert not view.dark_sky(window) and view.hides
    assert not view.dark_sky(night)             # not at once either: the camera may still be turning


def test_the_camera_starting_to_turn_is_held_back_and_a_star_is_not():
    view = scopecam.SkyView({"crop": (0, 0, 1, 1), "turn": 180, "feed": "main"})
    night = np.full((870, 1274, 3), 12, np.uint8)
    view.brightened(night)
    star = night.copy()
    star[300:304, 300:304] = 140
    assert view.dark_sky(star)
    glow = night.copy()
    glow[300:500, 1200:] = 60
    assert not view.dark_sky(glow) and view.mean is None


@pytest.mark.parametrize("crop", [None, "0,0,2,1", "0.5,0,0.4,1", "a,b,c,d"])
def test_a_bad_crop_is_refused(crop):
    with pytest.raises(SystemExit):
        stream.waiting_screen("on", crop)
