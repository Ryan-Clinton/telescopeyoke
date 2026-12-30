"""A run refocuses itself only where the camera can go to Ekos cold."""
from types import SimpleNamespace

import camera
import ekos
import refocus


def test_on_with_the_driver_that_takes_the_camera_cold_and_off_with_any_other(monkeypatch):
    monkeypatch.setattr(camera, "kept", lambda: True)
    monkeypatch.setattr(refocus.config, "DEMO", False)
    monkeypatch.setattr(ekos, "driver_name", lambda: str(ekos.NEWER))
    assert refocus.blocked(SimpleNamespace()) is None
    assert refocus.blocked(SimpleNamespace(no_refocus=True)) and refocus.blocked(SimpleNamespace(hold=1))
    monkeypatch.setattr(ekos, "driver_name", lambda: "indi_altair_ccd")
    assert "warm" in refocus.blocked(SimpleNamespace())
    monkeypatch.setattr(camera, "kept", lambda: False)
    assert "keeper" in refocus.blocked(SimpleNamespace())


def test_on_where_ekos_takes_the_frames_with_no_keeper_and_no_hand_over(monkeypatch):
    monkeypatch.setattr(camera, "BACKEND", "ekos")
    monkeypatch.setattr(refocus.config, "DEMO", False)
    monkeypatch.setattr(camera, "kept", lambda: False)
    assert refocus.blocked(SimpleNamespace()) is None
    assert refocus.blocked(SimpleNamespace(hold=1))
