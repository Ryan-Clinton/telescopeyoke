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


def test_nothing_in_view_is_hidden_and_a_turn_does_not_smear():
    view = scopecam.SkyView({"crop": (0, 0, 1, 1), "turn": 180, "feed": "main"})
    night = np.full((870, 1274, 3), 12, np.uint8)
    window = night.copy()
    window[200:600, 600:900] = 250
    view.brightened(night)
    assert view.useful(window) and view.brightened(window)[400, 700, 0] == 255      # shown at once
    assert view.brightened(night)[400, 700, 0] == 55                                # and gone at once


@pytest.mark.parametrize("crop", ["0,0,2,1", "0.5,0,0.4,1", "a,b,c,d"])
def test_a_bad_crop_is_refused(crop):
    with pytest.raises(SystemExit):
        stream.waiting_screen("on", crop)
