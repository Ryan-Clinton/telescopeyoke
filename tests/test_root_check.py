"""The motion lock is found in config.ROOT, so a ROOT that is not the
checkout refuses every movement (22 December 2026), while stopping still
goes through."""
import pytest

import config
import mount


def test_the_checkout_is_recognised():
    assert config.ROOT_PROBLEM is None
    assert (config.ROOT / "ty").is_file() and (config.SRC / "config.py").is_file()


@pytest.fixture
def scope(pretend_time, monkeypatch):
    monkeypatch.setenv("TY_DEMO_BOARD", "0,90")
    return mount.Mount(demo=True)


def test_a_wrong_root_refuses_movement_and_still_stops(scope, monkeypatch):
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    with pytest.raises(mount.Refusal) as refused:
        scope.may_move()
    assert refused.value.code_name == "MOTION_LOCKED"
    scope.stop()
