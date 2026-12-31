"""The demo's autofocus where Ekos's simulators cannot run: found from either side, from far out, and not at all under cloud."""
import pytest

import config
import focus
import interface
import simulator


@pytest.fixture
def sky(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(config, "DATA", tmp_path)
    import pretendkit
    monkeypatch.setattr(pretendkit.time, "sleep", lambda s: None)

    def check(_args):
        away = abs(simulator.sky()["focus"])
        cloud = simulator.sky()["cloud"]
        return {"hfr": None if cloud or away > 4.5 else round((1.0 + (0.45 * away) ** 2) ** 0.5, 2), "doughnut_px": None if cloud or away <= 4.5 else round(5 * away), "good": away < 1}
    monkeypatch.setattr(focus, "run_check", check)


@pytest.mark.parametrize("start", (-9, -4, -0.4, 0, 0.7, 3, 11))
def test_the_sweep_ends_in_focus(sky, start):
    simulator.set_sky(focus=start)
    found = focus.pretend_sweep(None, "a test")
    assert found["verified"] and abs(simulator.sky()["focus"]) < 0.5 and "not Ekos's" in found["note"]


def test_under_cloud_it_says_so_and_puts_the_focuser_back(sky):
    simulator.set_sky(focus=3, cloud=True)
    with pytest.raises(interface.Refusal, match="No stars"):
        focus.pretend_sweep(None, "a test")
    assert simulator.sky()["focus"] == 3
