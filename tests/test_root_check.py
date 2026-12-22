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


# Every other route to motion asks mount.motion_locked() too (22 December
# 2026): EQMod's start and PHD2's guide pulses, which reach the mount
# through INDI without Mount.may_move.

def test_a_wrong_root_is_a_lock_everywhere(monkeypatch):
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    assert mount.motion_locked() == "/x is not a TelescopeYoke checkout"


def test_eqmod_is_not_started_with_a_wrong_root(monkeypatch):
    import indimount
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    with pytest.raises(mount.Refusal) as refused:
        indimount.serve(say=lambda *a: None)
    assert refused.value.code_name == "MOTION_LOCKED"


def test_phd2_stops_guiding_with_a_wrong_root(monkeypatch):
    import phd2
    monkeypatch.setattr(config, "ROOT_PROBLEM", "/x is not a TelescopeYoke checkout")
    run = phd2.Supervisor(say=lambda *a: None)
    run.active = True
    with pytest.raises(phd2.Fault):
        run._unless_locked()
    assert run.active is False


def test_the_lock_file_words_are_the_reason(tmp_path, monkeypatch):
    lock = tmp_path / "MOTION_LOCKED"
    monkeypatch.setattr(mount, "LOCK_FILE", lock)
    assert mount.motion_locked() is None
    lock.write_text("rain coming\n")
    assert mount.motion_locked() == "rain coming"
