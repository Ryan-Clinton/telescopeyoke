"""EQMod started again on a mount left on, away from home (indimount.counts_kept): only on counts that are its own."""
import time

import pytest

import config
import direct
import indimount
import kitwatch
import mount

ON = ["StartMotors() : Motors already initialized"]
AWAY = (8378792.0, 9658432.0)


@pytest.fixture
def set_up(tmp_path, monkeypatch):
    kit = {"state": "in", "since": 1.0}
    monkeypatch.setattr(indimount, "SET_UP", tmp_path / "cache" / "eqmod-set-up.json")
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(kitwatch, "status", lambda path=None: kit)
    indimount.set_up_from_home()
    return kit


def test_its_own_counts_on_a_board_left_on_stand(set_up):
    assert indimount.counts_kept(ON, AWAY)


@pytest.mark.parametrize("spoil", [
    lambda kit: indimount.SET_UP.unlink(),
    lambda kit: indimount.SET_UP.write_text("{"),
    lambda kit: indimount.set_up_from_home(time.time() - 25 * 3600),
    lambda kit: indimount.set_up_from_home(time.time() + 3600),
    lambda kit: kit.update(since=time.time() + 1)])
def test_without_the_record_or_with_the_kit_carried_since_they_do_not(set_up, spoil):
    spoil(set_up)
    assert not indimount.counts_kept(ON, AWAY)


def test_a_board_switched_off_since_does_not(set_up):
    assert not indimount.counts_kept([], AWAY)
    assert not indimount.counts_kept(ON, (indimount.POWER_ON, indimount.POWER_ON))


@pytest.mark.parametrize("on, stands", [(True, True), (False, False)])
def test_only_setting_the_board_up_directly_forgets_them(set_up, on, stands):
    board = direct.Board.__new__(direct.Board)
    board.status, board.ask = lambda axis: {"ready": on}, lambda *a: ""
    board.ready()
    assert indimount.counts_kept(ON, AWAY) is stands


@pytest.mark.parametrize("first, tried", [("indi", ["indi", "eqdir"]), ("wifi", ["wifi", "handset"])])
def test_a_stop_goes_by_the_lead_when_the_server_has_gone(monkeypatch, first, tried):
    seen = []

    class Way:
        def __init__(self, *a, **k):
            seen.append(mount.LINK_OVERRIDE)
            if len(seen) == 1:
                raise mount.Refusal("MOUNT_NOT_CONNECTED", "gone")

        def stop(self):
            pass
    monkeypatch.setattr(mount, "Mount", Way)
    monkeypatch.setattr(mount, "mount_settings", lambda: {"link": first})
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(mount, "eqmod_serving", lambda: None)
    mount.stop_by_any_link(say=lambda *_: None)
    assert seen == tried


def test_a_stop_with_no_home_known_is_a_stop(capsys):
    class Lead:
        state = {"home": None}

    class Scope:
        s = Lead()

        def state(self):
            raise mount.Refusal("HANDSET_NOT_SET_UP", "no home")
    assert mount.stopped_state(Scope()) is None and "Stopped" in capsys.readouterr().out
