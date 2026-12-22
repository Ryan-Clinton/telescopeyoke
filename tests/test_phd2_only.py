"""PHD2 is the only guider (22 December 2026): nothing chooses the project's own."""
import pytest

import config
import guidecam
import guider
import phd2
import readiness


def test_the_supervisor_is_phd2_whatever_the_settings(monkeypatch):
    monkeypatch.setattr(config, "hardware", lambda *a, **k: {"guider": {}})
    assert isinstance(guider.supervisor(say=lambda *_: None), phd2.Supervisor)


@pytest.mark.parametrize("action", ["guide", "calibrate", "dectest"])
def test_the_old_guider_commands_refuse(action):
    with pytest.raises(SystemExit) as stop:      # no longer a command at all
        guidecam.main([action])
    assert stop.value.code == 2


def test_readiness_names_the_guider_and_wants_eqmod(monkeypatch):
    monkeypatch.setattr(config, "hardware", lambda *a, **k: {"mount": {"link": "eqdir"}})
    assert readiness.check_guider()["state"] == "NOT"
    monkeypatch.setattr(config, "hardware", lambda *a, **k: {"mount": {"link": "indi"}})
    assert "PHD2" in readiness.check_guider()["detail"]
