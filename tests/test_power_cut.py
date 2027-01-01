"""The mount's power cut away from home: noticed, its place given back, and in doubt until the stars have said (indimount.Place)."""
import time

import pytest

import direct
import indimount
import moved
import simulator

AWAY = (9000000.0, 9900000.0)
HOME = (indimount.POWER_ON, indimount.POWER_ON + indimount.STEPS_360 / 4)
ON = (indimount.POWER_ON, indimount.POWER_ON)


class Client:
    def __init__(self, counts):
        self.props, self.n = {}, 0
        self.now(counts)

    def now(self, counts):
        self.n += 1
        self.counts = counts
        self.props[(indimount.DEVICE, "CURRENTSTEPPERS")] = {"updates": self.n}

    def get(self, device, name, element=None):
        return {"RAStepsCurrent": str(self.counts[0]), "DEStepsCurrent": str(self.counts[1])}.get(element, "On")


@pytest.fixture
def kept(tmp_path, monkeypatch):
    import kitwatch
    monkeypatch.setattr(indimount, "AXES", tmp_path / "mount-axes.json")
    monkeypatch.setattr(moved, "SUSPECT", tmp_path / "mount-suspect.json")
    monkeypatch.setattr(kitwatch, "status", lambda: {"since": time.time() - 3600})
    lead = tmp_path / "ttyUSB0"
    lead.touch()
    return lead


def test_a_board_switched_on_again_is_noticed_and_told_where_it_was(kept):
    client = Client(AWAY)
    place = indimount.Place(str(kept))
    place.look(client)
    client.now(ON)
    with pytest.raises(indimount.Lost):
        place.look(client)
    where = indimount.last_place()
    assert tuple(where["counts"]) == AWAY           # the switched-on reading was never kept
    board = simulator.SimulatedBoard()
    assert indimount.give_place_back(board, where, say=lambda *_: None)
    again = direct.Board(board)
    assert [again.position(a) for a in (direct.RA, direct.DEC)] == [round(x) for x in AWAY]
    assert all(again.status(a)["ready"] for a in (direct.RA, direct.DEC)) and not any(o[1] in "GHJ" for o in board.orders)
    assert moved.doubt() and moved.power_cut()
    assert moved.stars_settle(1) and moved.cleared("the stars") and not moved.doubt()


def test_a_board_left_on_keeps_its_own_count(kept):
    board = simulator.SimulatedBoard(start=(8500000, 9500000))
    for axis in (direct.RA, direct.DEC):
        direct.Board(board).ask("F", axis)
    assert not indimount.give_place_back(board, {"at": time.time(), "counts": list(AWAY)}, say=lambda *_: None)
    assert direct.Board(board).position(direct.RA) == 8500000 and not moved.doubt()


def test_what_a_dead_mounts_driver_repeats_is_not_kept(kept):
    client, now = Client(AWAY), [0]
    place = indimount.Place(str(kept), clock=lambda: now[0])
    place.look(client)
    at = indimount.last_place()["at"]
    now[0] += 60
    place.look(client)                              # no fresh reading
    assert indimount.last_place()["at"] == at


def test_a_pulled_lead_is_noticed(kept):
    client = Client(AWAY)
    place = indimount.Place(str(kept))
    place.look(client)
    kept.unlink()
    with pytest.raises(indimount.Lost):
        place.look(client)


@pytest.mark.parametrize("counts, carried", [(HOME, 3600), (AWAY, -60)])
def test_at_home_or_carried_since_there_is_nothing_to_give_back(kept, monkeypatch, counts, carried):
    import kitwatch
    indimount.Place(str(kept)).look(Client(counts))
    monkeypatch.setattr(kitwatch, "status", lambda: {"since": time.time() - carried})
    assert indimount.last_place() is None


def test_a_slew_through_the_switch_on_counts_is_not_a_power_cut(kept):
    client = Client((ON[0] + 20000, ON[1] + 20000))     # 1.6 degrees off a moment before
    place = indimount.Place(str(kept))
    place.look(client)
    client.now(ON)
    place.look(client)


def test_the_schedule_asks_the_stars_before_it_goes_on(kept):
    import schedule
    step, said, waited = {"label": "M106"}, [], []
    assert schedule.stars_confirm(step, said.append, look=pytest.fail)          # nothing in doubt: nothing asked
    moved.suspect("its power went", power=True)
    assert not schedule.stars_confirm(step, said.append, look=lambda: 1, sleep=waited.append) and waited
    assert schedule.stars_confirm(step, said.append, look=lambda: moved.cleared("the stars"), sleep=pytest.fail)
