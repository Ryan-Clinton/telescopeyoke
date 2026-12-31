"""A telescope a chat has left tracking (nightorder.hold): seen home in the end, and never taken out of anybody else's hands."""
import pytest

import interface
import jobs
import mount
import nightorder
import schedule
from test_nightorder import night, plan  # noqa: F401  (a fixture among them)


def moved_by_a_chat(at=1.0, **more):
    nightorder.records.write(nightorder.FOLDER / "left.json", {"at": at, **more})


def job(name, command, **more):
    return {"id": name, "name": name, "phase": "running", "command": command, **more}


def at(state="tracking", ra=5.0, dec=40.0):
    return {"state": state, "at_home": False, "ra_hours": ra, "dec_deg": dec}


def held(looks, home=(True, ""), stop=(True, ""), then=lambda now: None):
    """hold() on a pretend clock: why it ended, what it did, and after how many hours. `looks`: the mount at each look, the last for ever,
    or what to ask for it. `then`: called as time passes."""
    clock, did = [0.0], []
    looks = looks if callable(looks) else (lambda rest: lambda: rest.pop(0) if len(rest) > 1 else rest[0])(list(looks))
    if not nightorder.left():
        moved_by_a_chat()

    def do(*words):
        did.append(words[1])
        return home if words[1] == "home" else stop

    def sleep(seconds):
        clock[0] += seconds
        then(clock[0])
        assert clock[0] < 1e6, "it never ended"
    why = nightorder.hold(say=lambda *_: None, sleep=sleep, clock=lambda: clock[0], do=do, look=looks)
    return why, did, clock[0] / 3600


@pytest.fixture
def inside(night, monkeypatch):  # noqa: F811
    """Well inside every limit, with nobody else at the mount."""
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now: None)
    night["told"].clear()
    return night


def test_left_tracking_it_is_sent_home(inside, monkeypatch):
    _, did, hours = held([at()])
    assert did == ["home"] and 2 <= hours < 2.2 and "sent home" in inside["told"][0] and nightorder.left()["closed"]
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now: "it is only 19 degrees up")
    moved_by_a_chat(2.0)
    _, did, hours = held([at()], home=(False, "locked"))
    assert did == ["home", "stop"] and hours < 0.1 and "stopped where it is" in inside["told"][1]


def test_one_that_does_not_answer_is_stopped_or_said_to_the_phone_once(inside):
    _, did, hours = held([None])
    assert did == ["stop"] and hours < 0.3
    moved_by_a_chat(2.0)
    _, did, hours = held([None], stop=(False, ""))
    assert set(did) == {"stop"} and len(did) > 20 and hours < 2.5 and len(inside["told"]) == 2 and "Look at it" in inside["told"][1]


def test_one_that_never_stops_turning_is_seen_to(inside):
    _, did, hours = held([at("slewing")])
    assert did == ["home"] and 0.25 <= hours < 0.4


def test_another_command_moving_it_is_never_stopped(inside, monkeypatch):
    for said in ("The mount is being commanded by x", "The EQDIR lead is open in another command"):
        moved_by_a_chat(len(said))
        assert "stop" not in held([at(), at(), at("stopped")], home=(False, said))[1]
    asked = []
    monkeypatch.setattr(mount, "owner", lambda: asked.append(1) or ({"pid": 1} if len(asked) < 4 else None))
    moved_by_a_chat(3.0)
    assert held([at()])[1] == ["home"] and len(asked) == 4


def test_a_second_move_by_the_chat_is_watched_over_too(inside):
    """hold() has seen where the first went. The next is somewhere else: the chat's, and nobody else's."""
    now = [0.0]

    def then(clock):
        now[0] = clock
        if clock == 400:
            moved_by_a_chat(2.0)
    _, did, hours = held(lambda: at(ra=5.0 if now[0] < 400 else 9.0), then=then)
    assert did == ["home"] and 2.1 <= hours < 2.3


def test_it_does_not_end_as_a_chat_moves_the_telescope(inside):
    first = [at("stopped")]

    def look():
        if first:
            moved_by_a_chat(2.0)
            return first.pop()
        return at()
    assert held(look)[1] == ["home"]


@pytest.mark.parametrize("looks", [[at("slewing"), at("stopped")], [at(), at(ra=6.0)], [at(), at(dec=42.0)]])
def test_still_or_moved_by_somebody_it_is_left_alone(inside, looks):
    assert held(looks)[1] == [] and nightorder.left()["closed"]


@pytest.mark.parametrize("going", [
    [job("chat-measure-polar-alignment", "/x/ty polaralign --step 20")], [job("chat-look-around", "/x/ty landmark scan")],
    [job("chat-patrol-field", "/x/ty patrol m31-novae"), job("shoot-M31", "python3 /x/shoot.py M31", parent="chat-patrol-field")]])
def test_a_chats_own_job_is_known_whatever_it_runs(inside, going):
    inside["jobs"] = going
    assert nightorder.driver()[1] and nightorder.using()

    def then(clock):
        if clock == 4 * 3600:
            inside["jobs"] = []
    _, did, hours = held([at()], then=then)
    assert did == ["home"] and hours >= 6       # two hours from its end, not from its start
    inside["jobs"] = [*going, job("focus", "/x/ty focus --auto")]
    assert nightorder.driver() == ("focus (focus)", False)


def test_a_chats_work_that_moves_nothing_does_not_have_it(night):  # noqa: F811
    night["jobs"] = [job("chat-stack-run", "/x/ty restack M31")]
    assert nightorder.driver() == (None, False)


def test_somebody_elses_job_or_a_night_keeps_it(inside, monkeypatch):
    inside["jobs"] = [job("test", "/x/ty mount findhome")]
    why, did, _ = held([at()])
    assert "test" in why and not did
    inside["jobs"] = []
    monkeypatch.setattr(schedule, "runner", lambda: 7)
    moved_by_a_chat(2.0)
    why, did, _ = held([at()])
    assert "a night is running" in why and not did


def test_a_paused_night_does_not_have_it(inside, monkeypatch):
    monkeypatch.setattr(schedule, "runner", lambda: 7)
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [], "paused": {"runner": 7}})
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now: "it is 7.6 hours from the meridian")
    assert held([at()])[1] == ["home"]


def test_a_night_asked_for_that_never_starts_does_not_end_it(inside, monkeypatch):
    now = [0.0]
    monkeypatch.setattr(nightorder, "current", lambda at=None: {"plan": "x"} if now[0] < 60 else None)
    assert held([at()], then=lambda clock: now.__setitem__(0, clock))[1] == ["home"]


def test_it_waits_for_the_move_to_begin(inside):
    """The mount is still until the chat's job has it, and that is a moment after this has started."""
    now = [0.0]

    def then(clock):
        now[0] = clock
        inside["jobs"] = [job("chat-go-to", "/x/ty mount goto M31", phase="queued" if clock < 100 else "running")] if 40 <= clock < 300 else []
    assert held(lambda: at("stopped") if now[0] < 100 else at(), then=then)[1] == ["home"]


def test_a_move_too_quick_to_be_seen_is_still_the_chats(inside):
    now = [0.0]

    def then(clock):
        now[0] = clock
        if clock == 1000:
            moved_by_a_chat(2.0)
    assert held(lambda: at(ra=5.0 if now[0] < 1020 else 9.0), then=then)[1] == ["home"]


def test_started_again_it_knows_where_the_chat_left_the_telescope(inside):
    moved_by_a_chat(place=[75.0, 40.0])
    assert held([at(ra=9.0)])[1] == [] and nightorder.left()["closed"]
    moved_by_a_chat(2.0, place=[75.0, 40.0])
    assert held([at()])[1] == ["home"]


def test_a_fault_in_a_look_does_not_end_it(inside):
    problems = [OSError("x"), interface.Refusal("INVALID_REQUEST", "y")]

    def look():
        if problems:
            raise problems.pop()
        return at()
    assert held(look)[1] == ["home"]


def test_put_away_or_covered_it_is_stopped_and_not_turned(inside, monkeypatch):
    monkeypatch.setattr(nightorder.config, "DEMO", False)
    inside["state"] = "bagged"
    assert held([at()])[1] == ["stop"]


def test_the_guard_starts_it_again(night, monkeypatch):  # noqa: F811
    launched = []

    def launch(*words, kind):
        launched.append((*words, kind))
    monkeypatch.setattr(jobs, "find", lambda name: None)
    assert not nightorder.hold_again(launch)
    moved_by_a_chat(nightorder.time.time() - 60)
    assert nightorder.hold_again(launch) and launched == [("hold", "nightorder", "hold", "service")]
    moved_by_a_chat(closed=True)
    assert not nightorder.hold_again(launch)
    moved_by_a_chat(nightorder.time.time() - 13 * 3600)         # another evening's telescope is whoever's points it then
    assert not nightorder.hold_again(launch) and nightorder.left()["closed"] and len(launched) == 1


def test_nothing_is_moved_without_what_sees_it_home(night):  # noqa: F811
    def no(name, command, kind):
        nightorder.refuse("no", "INTERNAL_ERROR")
    with pytest.raises(interface.Refusal):
        nightorder.watched(no)
    moved_by_a_chat(closed=True)            # the last one is just ending: asked for again until it is a new one
    answers, asked = [{"already": False}, {"already": True}], []
    nightorder.watched(lambda *a, **k: asked.append(a) or answers.pop())
    assert len(asked) == 2 and not nightorder.left().get("closed")


@pytest.mark.parametrize("where, said", [((10, 40, 50), None), ((10, 40, 19), "up"), ((7.6 * 15, 80, 50), "meridian"), ((-7.6 * 15, 80, 50), "meridian")])
def test_the_limits_are_the_mounts_own(monkeypatch, where, said):
    monkeypatch.setattr(nightorder.config, "DEMO", True)
    monkeypatch.setattr(mount, "refuse_near_sun", lambda *_: None)
    monkeypatch.setattr(mount, "where", lambda *_: where)
    got = nightorder.past_a_limit(at())
    assert got is None if said is None else said in got


def test_nor_is_it_left_near_the_sun(monkeypatch):
    def near(*_):
        raise interface.Refusal("TARGET_NEAR_SUN", "x")
    monkeypatch.setattr(nightorder.config, "DEMO", True)
    monkeypatch.setattr(mount, "where", lambda *_: (10, 40, 50))
    monkeypatch.setattr(mount, "refuse_near_sun", near)
    assert "Sun" in nightorder.past_a_limit(at())


def test_a_handset_with_a_wrong_clock_does_not_hide_a_limit(monkeypatch):
    """Its RA is out by three hours. The axes say where the tube is."""
    monkeypatch.setattr(nightorder.config, "DEMO", True)
    turned = 7.7 * 15
    ra = (mount.true_sidereal(nightorder.config.example()["site"]) - turned) / 15 + 3
    now = {**at(ra=ra % 24, dec=80.0), "ra_axis_deg": mount.MERIDIAN_RA_AXIS + turned, "dec_axis_deg": 80.0}
    assert "7.7 hours from the meridian" in nightorder.past_a_limit(now)
