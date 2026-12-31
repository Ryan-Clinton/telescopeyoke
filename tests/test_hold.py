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


def held(looks, home=(True, ""), stop=(True, ""), then=lambda now: None, obeys=True):
    """hold() on a pretend clock: why it ended, what it did, and after how many hours. `looks`: the mount at each look, the last for ever,
    or what to ask for it, until a command that says it worked has it still. `then`: called as time passes."""
    clock, did, stopped = [0.0], [], [False]
    given = looks if callable(looks) else (lambda rest: lambda: rest.pop(0) if len(rest) > 1 else rest[0])(list(looks))

    def look():
        return at("stopped") if stopped[0] else given()
    if not nightorder.left():
        moved_by_a_chat()

    def do(*words):
        did.append(words[1])
        got = home if words[1] == "home" else stop
        stopped[0] = got[0] and obeys
        return got

    def sleep(seconds):
        clock[0] += seconds
        then(clock[0])
        assert clock[0] < 1e6, "it never ended"
    why = nightorder.hold(say=lambda *_: None, sleep=sleep, clock=lambda: clock[0], do=do, look=look)
    return why, did, clock[0] / 3600


@pytest.fixture
def inside(night, monkeypatch):  # noqa: F811
    """Well inside every limit, with nobody else at the mount."""
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now, ahead=0, low_too=True: None)
    night["told"].clear()
    return night


def test_left_tracking_it_is_sent_home(inside, monkeypatch):
    _, did, hours = held([at()])
    assert did == ["home"] and 2 <= hours < 2.2 and "sent home" in inside["told"][0] and nightorder.left()["closed"]
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now, ahead=0: "it is only 19 degrees up")
    moved_by_a_chat(2.0)
    _, did, hours = held([at()], home=(False, "locked"))
    assert did == ["home", "stop"] and hours < 0.1 and "stopped where it is" in inside["told"][1]


@pytest.mark.parametrize("asked, least", [(6, 6), (0.5, 0.5), (None, 2)])
def test_it_stays_as_long_as_was_asked(inside, asked, least):
    nightorder.watched(lambda *a, **k: {}, hours=asked)
    _, did, hours = held([at()])
    assert did == ["home"] and least <= hours < least + 0.2 and f"for {least:g} hours" in inside["told"][0]


def test_one_that_cannot_be_stopped_is_never_called_safe(inside):
    """Tried at every look for as long as it takes, told again as time passes, kept as an open fault; and over only when it is seen still."""
    now, seen = [0.0], []

    def then(clock):
        now[0] = clock
        if clock == 10 * 3600:
            seen.append((dict(nightorder.left()), nightorder.state()["telescope_not_stopped"], len(inside["told"])))
    _, did, hours = held(lambda: None if now[0] < 20 * 3600 else at("stopped"), stop=(False, ""), then=then)
    kept, said, told = seen[0]
    assert not kept.get("closed") and "could not be stopped" in said and 4 <= told <= 7
    assert set(did) == {"stop"} and len(did) > 400 and 20 <= hours < 20.1
    assert "COULD NOT BE STOPPED" in inside["told"][0] and "is still now" in inside["told"][-1]
    assert nightorder.left()["closed"] and "telescope_not_stopped" not in nightorder.state()


def test_a_command_that_says_it_worked_is_not_believed_until_the_telescope_is_still(inside):
    now = [0.0]
    _, did, hours = held(lambda: at() if now[0] < 4 * 3600 else at("stopped"), obeys=False, then=lambda clock: now.__setitem__(0, clock))
    assert set(did) == {"home"} and len(did) > 20 and hours >= 4 and "COULD NOT BE STOPPED" in inside["told"][0]


def test_one_that_answers_again_is_watched_on(inside):
    now = [0.0]
    _, did, hours = held(lambda: None if now[0] < 1800 and now[0] > 300 else at(), stop=(False, ""), then=lambda clock: now.__setitem__(0, clock))
    assert did[-1] == "home" and 2 <= hours < 2.2 and any("answers again" in t for t in inside["told"])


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


def test_still_it_is_left_alone(inside):
    assert held([at("slewing"), at("stopped")])[1] == [] and nightorder.left()["closed"]


@pytest.mark.parametrize("moved", [at(ra=6.0), at(dec=42.0)])
def test_pointing_somewhere_else_is_not_somebody_having_it(inside, monkeypatch, moved):
    """It may be a person at the handset, and may be a fault. It is not sent home for want of asking, and it is watched on, to a limit."""
    limited = {}
    monkeypatch.setattr(nightorder, "past_a_limit", lambda seen, ahead=0, low_too=True: limited.update(low=low_too) or limited.get("why"))
    now = [0.0]

    def then(clock):
        now[0] = clock
        if clock > 6 * 3600:
            limited["why"] = "it is 7.6 hours from the meridian"
    _, did, hours = held(lambda: at() if now[0] < 600 else moved, then=then)
    assert did == ["stop"] and hours > 6 and limited["low"] is False
    assert "somewhere else" in inside["told"][0] and "stopped where it is" in inside["told"][-1] and len(inside["told"]) == 2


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


def test_somebody_elses_job_keeps_it(inside):
    now = [0.0]

    def then(clock):
        now[0] = clock
        inside["jobs"] = [job("test", "/x/ty mount findhome")] if 600 <= clock < 5 * 3600 else []
    seen = lambda: at("stopped") if now[0] > 20 * 3600 else at(ra=5.0 if now[0] < 900 else 9.0)
    assert held(seen, then=then)[1] == [] and nightorder.left()["closed"]


def test_somebody_taking_darks_does_not_end_the_watch(inside):
    """The camera is theirs for an hour. The telescope a chat left tracking is still tracking."""
    def then(clock):
        inside["jobs"] = [job("darks", "/x/ty calibrate dark")] if 1000 <= clock < 4600 else []
    _, did, hours = held([at()], then=then)
    assert did == ["home"] and 3.2 <= hours < 3.4


def test_a_kept_fault_is_not_mended_by_starting_again(inside):
    moved_by_a_chat(problem="nothing has been asked of it, and it could not be stopped", silent=False)
    _, did, hours = held([at()])
    assert did == ["home"] and hours < 0.1 and not any("answers again" in t for t in inside["told"])


def test_another_program_with_the_lead_is_not_an_alarm_at_once(inside):
    now = [0.0]
    _, did, _ = held(lambda: None if now[0] < 3600 else at("stopped"), stop=(False, "The EQDIR lead is open in another command"),
                     then=lambda clock: now.__setitem__(0, clock))
    assert set(did) == {"stop"} and not inside["told"]


def test_limits_that_cannot_be_worked_out_do_not_leave_it_tracking(inside, monkeypatch):
    def broken(*_):
        raise interface.Refusal("CONFIG_INVALID", "config.toml")
    monkeypatch.setattr(nightorder, "past_a_limit", broken)
    _, did, hours = held([at()])
    assert did == ["home"] and hours < 0.3


def failing(*_):
    raise OSError("x")


def test_a_watch_that_only_ever_fails_stops_it_and_tells(inside, monkeypatch):
    monkeypatch.setattr(nightorder, "homing", failing)
    _, did, hours = held([at()])
    assert did == ["stop"] and hours < 0.3 and "has been stopped" in inside["told"][0] and nightorder.left()["closed"]
    inside["told"].clear()                  # a night's run is not stopped for a fault of the watch's own: told, and stopped once it is over
    moved_by_a_chat(2.0)
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7 if h < 3 else None)
    assert did == ["stop"] and 3 <= hours < 3.1 and "MAY NOT BE STOPPED" in inside["told"][0]


def test_and_tells_when_it_cannot_be_stopped_or_kept(inside, monkeypatch):
    """A full disk keeps nothing. The phone is still told."""
    now, write = [0.0], nightorder.records.write
    moved_by_a_chat()

    def then(clock):
        now[0] = clock
        monkeypatch.setattr(nightorder.records, "write", failing if 60 < clock < 6 * 3600 else write)
    held(lambda: at() if now[0] < 6 * 3600 else at("stopped"), home=(False, ""), stop=(False, ""), then=then)
    assert any("NOT BE STOPPED" in t for t in inside["told"][:1]) and "still now" in inside["told"][-1]


def by_hours(monkeypatch, inside, runner=lambda h: None, mount_at=lambda h: at(), limit=lambda h: None, jobs_at=lambda h: [], owner=lambda h: None, **more):
    """hold() with what goes on around it given by the hour."""
    now = [0.0]
    monkeypatch.setattr(schedule, "runner", lambda: runner(now[0]))
    monkeypatch.setattr(schedule, "load", lambda: {"steps": []})
    monkeypatch.setattr(nightorder, "past_a_limit", lambda seen, ahead=0, low_too=True: limit(now[0]))
    monkeypatch.setattr(mount, "owner", lambda: owner(now[0]))

    def then(clock):
        now[0] = clock / 3600
        inside["jobs"] = jobs_at(now[0])
    return held(lambda: mount_at(now[0]), then=then, **more)


def test_a_night_that_gives_up_leaves_it_watched(inside, monkeypatch):
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7 if h < 3 else None)
    assert did == ["home"] and 5 <= hours < 5.2
    moved_by_a_chat(2.0)                    # and one that parks it ends the watch, seen still
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7 if h < 3 else None, mount_at=lambda h: at() if h < 2.9 else at("stopped"))
    assert did == [] and 3 <= hours < 3.2 and nightorder.left()["closed"]


def test_a_night_ended_without_parking_is_sent_home_at_once(inside, monkeypatch):
    """Not in its first quarter of an hour: the night's own end is parking it then."""
    now = [0.0]
    monkeypatch.setattr(schedule, "night_ended_since", lambda t: now[0] >= 3 and (t < 1e6 or now[0] < 3.25))
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7 if h < 3 else None, mount_at=lambda h: now.__setitem__(0, h) or at())
    assert did == ["home"] and 3.2 < hours < 3.4


def test_a_paused_night_of_a_chats_is_looked_at_and_not_let_go(inside, monkeypatch):
    """Still while it is paused, it is about to go on. Pointed by the chat meanwhile, it is brought in before a limit."""
    nightorder.records.write(nightorder.RUNNING, {"plan": "x", "started": 1.0, "by": "a chat"})
    monkeypatch.setattr(schedule, "lent", lambda: True)
    monkeypatch.setattr(nightorder, "current", lambda now=None: {"plan": "x"} if schedule.runner() else None)
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7 if h < 3 else None, mount_at=lambda h: at("stopped"))
    assert did == [] and hours >= 3
    moved_by_a_chat(2.0)
    _, did, hours = by_hours(monkeypatch, inside, runner=lambda h: 7, limit=lambda h: "it is low" if h > 1 else None)
    assert did == ["home"] and hours < 1.1


def test_a_fault_is_tried_again_while_a_chat_takes_pictures(inside, monkeypatch):
    moved_by_a_chat(problem="it could not be stopped", silent=False)
    _, did, hours = by_hours(monkeypatch, inside, jobs_at=lambda h: [job("chat-take-calibration-frames", "/x/ty calibrate bias")])
    assert did == ["home"] and hours < 0.1


@pytest.mark.parametrize("has_it", [
    {"runner": lambda h: 7 if h < 6 else None}, {"jobs_at": lambda h: [job("darks", "/x/ty calibrate dark")] if h < 6 else []},
    {"jobs_at": lambda h: [job("chat-take-picture", "/x/ty snap")] if h < 6 else []}, {"owner": lambda h: {"pid": 1} if h < 6 else None}])
def test_whatever_has_it_a_limit_is_kept(inside, monkeypatch, has_it):
    """Past one at two looks running, it is stopped where it is and the phone told; the one that has it goes on, and so does the watch."""
    stopped = []
    _, did, hours = by_hours(monkeypatch, inside, limit=lambda h: stopped.append(h) or "it is 7.6 hours from the meridian" if h > 1 else None, **has_it)
    assert did == ["stop"] and 1.03 <= stopped[-1] < 1.15 and "stopped where it is" in inside["told"][0]


def test_a_fault_is_not_mended_by_a_chats_own_job(inside, monkeypatch):
    moved_by_a_chat(problem="it could not be stopped", silent=False)
    _, did, _ = by_hours(monkeypatch, inside, jobs_at=lambda h: [job("chat-take-picture", "/x/ty snap")] if h < 1 else [])
    assert did == ["home"] and not any("answers again" in t for t in inside["told"])


def test_past_a_limit_a_busy_lead_is_told_at_once(inside, monkeypatch):
    busy = (False, "The EQDIR lead is open in another command")
    _, did, _ = by_hours(monkeypatch, inside, mount_at=lambda h: at() if h < 1 else at("stopped"), limit=lambda h: "it is low", home=busy, stop=busy)
    assert did[:2] == ["home", "stop"] and "COULD NOT BE STOPPED" in inside["told"][0]


def test_setting_the_handsets_clock_is_not_somebody_moving_it(inside, monkeypatch):
    """Its own RA jumps by what the clock was out. Where the axes are does not."""
    monkeypatch.setattr(nightorder.config, "DEMO", True)
    monkeypatch.setattr(mount, "true_sidereal", lambda site: 100.0)
    _, did, _ = by_hours(monkeypatch, inside, mount_at=lambda h: {**at(ra=5.0 if h < 1 else 5.4), "ra_axis_deg": 30.0, "dec_axis_deg": 40.0})
    assert did == ["home"]


def test_a_park_that_fails_part_way_is_not_somebody_elses_move(inside, monkeypatch):
    _, did, _ = by_hours(monkeypatch, inside, mount_at=lambda h: at(ra=5.0 if h < 1 else 9.0),
                         jobs_at=lambda h: [job("park", "/x/ty emergency-park")] if 0.98 < h < 1.05 else [])
    assert did == ["home"]


def test_nothing_new_is_asked_of_one_with_a_fault(night):  # noqa: F811
    number = plan("M33")
    moved_by_a_chat(problem="it could not be stopped")
    for ask in (lambda: nightorder.start(number), lambda: nightorder.no_fault()):
        with pytest.raises(interface.Refusal, match="stop_mount"):
            ask()
    assert not night["launched"]
    (nightorder.FOLDER / "left.json").write_text("{")          # one that cannot be read may have had a fault in it
    with pytest.raises(interface.Refusal):
        nightorder.no_fault()


def test_the_guard_never_gives_up_a_fault_and_tells_when_it_cannot_start_it(night, monkeypatch):  # noqa: F811
    monkeypatch.setattr(jobs, "find", lambda name: None)
    launched = []
    moved_by_a_chat(nightorder.time.time() - 13 * 3600, problem="it could not be stopped")
    assert nightorder.guard_again(lambda *a, **k: launched.append(a), lambda: None) and launched
    moved_by_a_chat(nightorder.time.time() - 60)
    night["told"].clear()
    for _ in range(2):
        with pytest.raises(OSError):
            nightorder.guard_again(lambda *a, **k: failing())
    assert len(night["told"]) == 1 and "could not be started" in night["told"][0]
    with pytest.raises(interface.Refusal, match="could not be started again"):
        nightorder.no_fault()
    assert nightorder.guard_again(lambda *a, **k: launched.append(a))
    nightorder.no_fault()


def test_indoors_is_not_believed_as_a_move_begins(inside, monkeypatch):
    import chattools
    moved_by_a_chat(nightorder.time.time())
    monkeypatch.setattr(schedule, "mount_state", lambda: at("stopped"))
    with pytest.raises(interface.Refusal, match="stop_mount"):
        chattools.allowed("record_where_telescope_is", {"where": "indoors"})
    nightorder.brought_in()
    assert not nightorder.left().get("closed")


def test_a_chat_cannot_end_its_own_watch_by_saying_it_is_indoors(inside, monkeypatch):
    import chattools
    moved_by_a_chat()
    for seen in (at(), None):
        monkeypatch.setattr(schedule, "mount_state", lambda: seen)
        with pytest.raises(interface.Refusal, match="stop_mount"):
            chattools.allowed("record_where_telescope_is", {"where": "indoors"})
    nightorder.brought_in(at)               # and at the computer, not while the mount says it is turning
    assert not nightorder.left().get("closed")
    monkeypatch.setattr(schedule, "mount_state", lambda: at("stopped"))
    chattools.allowed("record_where_telescope_is", {"where": "indoors"})
    nightorder.brought_in()
    assert nightorder.left()["closed"]


def test_nothing_but_home_is_asked_of_one_that_could_not_be_stopped(night):  # noqa: F811
    moved_by_a_chat(problem="it could not be stopped")
    with pytest.raises(interface.Refusal, match="go_home"):
        nightorder.watched(lambda *a, **k: {"already": False})
    nightorder.watched(lambda *a, **k: {"already": False}, going_home=True)
    assert nightorder.left()["problem"]


def test_a_paused_night_does_not_have_it(inside, monkeypatch):
    monkeypatch.setattr(schedule, "runner", lambda: 7)
    monkeypatch.setattr(schedule, "load", lambda: {"steps": [], "paused": {"runner": 7}})
    monkeypatch.setattr(nightorder, "past_a_limit", lambda now, ahead=0: "it is 7.6 hours from the meridian")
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
    assert held([at(ra=9.0)] * 900 + [at("stopped")])[1] == [] and "somewhere else" in inside["told"][0]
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
    moved_by_a_chat(nightorder.time.time() - 13 * 3600)         # switched off since, it does not answer: not watched, and not called safe either
    assert not nightorder.hold_again(launch, lambda: None) and not nightorder.left().get("closed") and len(launched) == 1
    assert nightorder.hold_again(launch, at) and len(launched) == 2
    schedule.ENDED.write_text(str(nightorder.time.time()))          # written before the park, which may have failed: the mount is asked
    moved_by_a_chat(nightorder.time.time() - 60)
    assert nightorder.hold_again(launch, at)
    assert not nightorder.hold_again(launch, lambda: at("stopped")) and nightorder.left()["closed"]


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


def test_it_is_brought_home_before_a_limit_and_not_at_it(monkeypatch):
    """The sky turns 2.5 degrees in ten minutes: well inside at the moment, past it by then."""
    monkeypatch.setattr(nightorder.config, "DEMO", True)
    monkeypatch.setattr(mount, "refuse_near_sun", lambda *_: None)
    lst = mount.true_sidereal(nightorder.config.example()["site"])
    for hours, soon in ((7.4, True), (7.2, False)):
        now = at(ra=((lst / 15 - hours) % 24), dec=80.0)
        assert nightorder.past_a_limit(now) is None
        assert ("about to be 7.6 hours" in (nightorder.past_a_limit(now, nightorder.AHEAD_S) or "")) is soon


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


def test_one_kept_from_seeing_it_says_so(inside, monkeypatch):
    """Something else has the mount and its lead for hours: never silent, and nothing is stopped for it."""
    _, did, _ = by_hours(monkeypatch, inside, mount_at=lambda h: None if h < 6 else at("stopped"), owner=lambda h: {"pid": 1} if h < 6 else None)
    assert did == [] and "has not answered for an hour" in inside["told"][0] and 2 <= len(inside["told"]) <= 6


@pytest.mark.parametrize("why, most", [("it is 7.6 hours from the meridian", 0.2), ("it is only 12 degrees up", 0.5)])
def test_what_could_harm_it_waits_for_nobody(inside, monkeypatch, why, most):
    hours = {}

    def do_at(h):
        return None if hours.get("stopped") else why
    clocks = []
    monkeypatch.setattr(nightorder.Hold, "stopped_for", lambda self, w, now, who: clocks.append(now / 3600) or hours.update(stopped=True))
    by_hours(monkeypatch, inside, limit=do_at, owner=lambda h: {"pid": 1}, mount_at=lambda h: at("stopped") if h > 2 else at())
    assert clocks and clocks[0] <= most and (("only" in why) == (clocks[0] > 0.15))


@pytest.mark.parametrize("elsewhere", [True, False])
def test_one_near_the_sun_is_told_and_not_stopped_where_it_would_come_nearer(inside, monkeypatch, elsewhere):
    moved_by_a_chat(**({"elsewhere": True} if elsewhere else {}))
    _, did, _ = by_hours(monkeypatch, inside, limit=lambda h: "it is near the Sun", owner=lambda h: None if elsewhere else {"pid": 1},
                         mount_at=lambda h: at("stopped") if h > 2 else at())
    assert did == [] and "come nearer" in inside["told"][0]


def test_a_chats_own_near_the_sun_that_cannot_go_home_is_told_and_not_stopped(inside, monkeypatch):
    moved_by_a_chat()
    _, did, _ = by_hours(monkeypatch, inside, limit=lambda h: "it is near the Sun", home=(False, "the motion is locked"), mount_at=lambda h: at("stopped") if h > 2.5 else at())
    assert did and all("stop" not in one for one in did)
    assert 2 <= sum("could not be sent home" in words for words in inside["told"]) <= 3


def test_one_no_chat_pointed_that_is_switched_off_is_no_alarm(inside):
    moved_by_a_chat(elsewhere=True)
    _, did, _ = held([at(), None])
    assert did == [] and len(inside["told"]) == 1 and "switched it off" in inside["told"][0] and nightorder.left()["closed"]


def test_one_that_no_chat_pointed_is_watched_too(night, monkeypatch):  # noqa: F811
    import kitwatch
    begun = []
    launch = lambda *words, **more: begun.append(words)
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "out"})
    assert not nightorder.watch_any(launch, lambda: at("stopped")) and not nightorder.watch_any(launch, lambda: None) and not begun
    assert nightorder.watch_any(launch, at) and begun == [("hold", "nightorder", "hold")] and nightorder.left()["elsewhere"]
    assert not nightorder.watch_any(launch, at)                 # one is enough
    nightorder.let_go(nightorder.left()["at"])
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in"})
    assert not nightorder.watch_any(launch, at)


def test_only_what_could_harm_it_stops_one_no_chat_pointed(monkeypatch):
    monkeypatch.setattr(mount, "where", lambda target, site: (10.0, 40.0, 12.0))
    monkeypatch.setattr(mount, "refuse_near_sun", lambda *a: None)
    assert "12 degrees up" in nightorder.past_a_limit(at()) and nightorder.past_a_limit(at(), 0, False) is None
