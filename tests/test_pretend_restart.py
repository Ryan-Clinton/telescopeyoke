"""The pretend handset switched off and on takes where the tube is as home."""
import argparse

import pytest

import config
import notify
import simulator
import skylinecheck


@pytest.fixture
def pretend(monkeypatch, tmp_path):
    kept = {"home": [1.2, -0.8]}
    monkeypatch.setattr(simulator, "sky", lambda: kept)
    monkeypatch.setattr(simulator, "set_sky", lambda **c: kept.update(c) or kept)
    return tmp_path / "handset.json"


@pytest.mark.parametrize("axes, out", [((358.8, 90.8), [0, 0]), ((0.0, 90.0), [1.2, -0.8]), ((30.0, 60.0), [31.2, -30.8])])
def test_a_restart_makes_where_the_tube_is_home(pretend, axes, out):
    scope = simulator.SimulatedHandset(state=pretend)
    scope.ra_axis, scope.dec_axis = axes
    scope._keep()
    assert simulator.restart_handset(pretend)["home"] == pytest.approx(out, abs=0.01)
    again = simulator.SimulatedHandset(state=pretend)
    assert (again.ra_axis, again.dec_axis, again.tracking) == (0.0, 90.0, False)


def test_a_pretend_message_does_not_blame_the_token(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(notify, "settings", lambda: ("t", "c"))
    monkeypatch.setattr(notify, "send", lambda *a, **k: 0)
    said = []
    assert notify.run(argparse.Namespace(test=False, text=["hello"]), say=said.append) == {"sent": 0}
    assert "messages nobody" in said[0]


def test_no_skyline_is_said(monkeypatch):
    monkeypatch.setattr(skylinecheck, "check", lambda night: {
        "night": "2026-12-30", "margin": 0, "min_altitude": 20, "skyline_points": 0, "sessions": [], "verdict": "every frame clear"})
    got = skylinecheck.run(argparse.Namespace(night="2026-12-30"), say=lambda s: None)
    assert got["verdict"].startswith("no skyline has been measured")


def test_cloud_brought_over_while_frames_are_counted_stays(monkeypatch, tmp_path):
    import threading
    monkeypatch.setattr(simulator, "_sky_file", lambda: tmp_path / "sky.json")
    counting = threading.Thread(target=lambda: [simulator.set_sky(frames=n) for n in range(60)])
    counting.start()
    for on in (True, False) * 10 + (True,):
        simulator.set_sky(cloud=on)
    counting.join()
    assert simulator.sky()["cloud"] is True and simulator.sky()["frames"] == 59
