"""A focuser left at a landmark's focus since the last star focus goes back
in by the measured offset before stars are measured; anywhere else it is
left alone (12 December 2026)."""
import json
import sys
import types

import focus


def setup(tmp_path, monkeypatch, here, landmark_at, landmark_kept, star_time):
    (tmp_path / "landmarks").mkdir()
    (tmp_path / "landmarks" / "led.json").write_text(json.dumps(
        {"focus": {"position": landmark_at, "kept": landmark_kept}}))
    log = tmp_path / "focus-log.jsonl"
    log.write_text(json.dumps({"time": star_time, "position": 1693}) + "\n")
    monkeypatch.setattr(focus.config, "DATA", tmp_path)
    monkeypatch.setattr(focus, "FOCUS_LOG", log)
    moves = []

    class Motor:
        def move(self, steps):
            moves.append(steps)

        def close(self):
            pass

    fake = types.SimpleNamespace(position=lambda: {"position": here},
                                 Focuser=types.SimpleNamespace(open=lambda: Motor()))
    monkeypatch.setitem(sys.modules, "focuser", fake)
    monkeypatch.setattr(focus, "progress", lambda line: None)
    return moves


def test_left_at_the_led_goes_back_in(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, here=-19997, landmark_at=-19997, landmark_kept=200, star_time=100)
    focus.back_to_stars()
    assert moves == [focus.LANDMARK_TO_STARS]


def test_star_focus_since_the_landmark_is_left_alone(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, here=-19997, landmark_at=-19997, landmark_kept=100, star_time=200)
    focus.back_to_stars()
    assert moves == []


def test_away_from_the_landmark_focus_is_left_alone(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, here=-11735, landmark_at=-19997, landmark_kept=200, star_time=100)
    focus.back_to_stars()
    assert moves == []


def sharpened(tmp_path, name, best, when):
    folder = tmp_path / "cache" / "dec-lash"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}-sharpen.json").write_text(json.dumps({"best": best, "when": when}))


def test_left_at_a_sharpened_light_goes_back_in(tmp_path, monkeypatch):
    """14 December 2026: the LED's kept focus was days old, the sharpen run was not."""
    moves = setup(tmp_path, monkeypatch, here=-25300, landmark_at=-19997, landmark_kept=50, star_time=100)
    sharpened(tmp_path, "20261212-191950", -25300, 200)
    focus.back_to_stars()
    assert moves == [focus.LANDMARK_TO_STARS]


def test_restarted_after_the_move_in_is_left_alone(tmp_path, monkeypatch):
    """The move in was made, then the session or the autofocus stopped: no star focus logged."""
    moves = setup(tmp_path, monkeypatch, here=-17108, landmark_at=-19997, landmark_kept=50, star_time=100)
    sharpened(tmp_path, "20261212-182015", -17500, 150)       # an older run near here does not count
    sharpened(tmp_path, "20261212-191950", -25300, 200)
    focus.back_to_stars()
    assert moves == []


def test_star_focus_since_the_sharpen_is_left_alone(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, here=-25300, landmark_at=-19997, landmark_kept=50, star_time=300)
    sharpened(tmp_path, "20261212-191950", -25300, 200)
    focus.back_to_stars()
    assert moves == []


def test_unknown_position_is_left_alone(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, here=None, landmark_at=-19997, landmark_kept=200, star_time=100)
    sharpened(tmp_path, "20261212-191950", -25300, 200)
    focus.back_to_stars()
    assert moves == []


# The other way: sky to a light (17 December 2026: the LED was searched for
# with the drawtube at star focus, -16932, and nothing moved it out).

def tracked(tmp_path, monkeypatch, here, star_at, landmark_at=-19997, landmark_kept=50, star_time=100):
    """A focuser whose position follows its moves."""
    moves = setup(tmp_path, monkeypatch, here, landmark_at, landmark_kept, star_time)
    focus.FOCUS_LOG.write_text(json.dumps({"time": star_time, "position": star_at}) + "\n")
    where = {"at": here}

    class Motor:
        def move(self, steps):
            moves.append(steps)
            where["at"] += steps

        def close(self):
            pass

    fake = types.SimpleNamespace(position=lambda: {"position": where["at"]},
                                 Focuser=types.SimpleNamespace(open=lambda: Motor()))
    monkeypatch.setitem(sys.modules, "focuser", fake)
    return moves, where


def test_at_star_focus_goes_out_to_the_light(tmp_path, monkeypatch):
    moves, where = tracked(tmp_path, monkeypatch, here=-16932, star_at=-16932)
    focus.to_light_focus()
    assert moves == [-focus.LANDMARK_TO_STARS]
    assert where["at"] == -16932 - focus.LANDMARK_TO_STARS


def test_a_second_landmark_command_does_not_move_it_again(tmp_path, monkeypatch):
    moves, _ = tracked(tmp_path, monkeypatch, here=-16932, star_at=-16932)
    focus.to_light_focus()
    focus.to_light_focus()
    assert moves == [-focus.LANDMARK_TO_STARS]


def test_back_to_stars_after_the_move_out(tmp_path, monkeypatch):
    moves, where = tracked(tmp_path, monkeypatch, here=-16932, star_at=-16932)
    focus.to_light_focus()
    focus.back_to_stars()
    assert moves == [-focus.LANDMARK_TO_STARS, focus.LANDMARK_TO_STARS]
    assert where["at"] == -16932


def test_already_at_the_lights_focus_is_left_alone(tmp_path, monkeypatch):
    moves, _ = tracked(tmp_path, monkeypatch, here=-19997, star_at=-11735, landmark_at=-19997,
                       landmark_kept=200, star_time=100)
    focus.to_light_focus()
    assert moves == []


def test_a_rig_with_no_motor_focuser_is_left_to_the_hand(tmp_path, monkeypatch):
    moves = setup(tmp_path, monkeypatch, None, None, None, 100)
    focus.FOCUS_LOG.write_text(json.dumps({"time": 100, "ended_hfr": 2.4}) + "\n")     # focused by hand: no position
    monkeypatch.setitem(sys.modules, "focuser", types.SimpleNamespace(position=lambda: None))
    assert focus.to_light_focus()["moved"] == 0
    assert moves == []


def test_focus_unknown_is_refused_before_any_move(tmp_path, monkeypatch):
    import interface
    moves, _ = tracked(tmp_path, monkeypatch, here=-5000, star_at=-16932)
    try:
        focus.to_light_focus()
    except interface.Refusal as e:
        assert e.code_name == "FOCUS_UNKNOWN"
    else:
        raise AssertionError("not refused")
    assert moves == []


def test_landmark_pictures_call_it_first(monkeypatch):
    import argparse
    import landmark
    called = []
    monkeypatch.setattr(focus, "to_light_focus", lambda: called.append(1))
    monkeypatch.setattr(landmark, "listed", lambda: [])
    landmark.run(argparse.Namespace(command="list", dry_run=False, json=False))
    assert called == []
    for command in ("acquire", "scan", "find"):
        args = argparse.Namespace(command=command, dry_run=False)
        try:
            landmark.run(args)
        except Exception:
            pass        # stops later for want of arguments: only the order is tested
        assert called, command
        called.clear()


class Called(Exception):
    pass


def test_sky_frames_go_back_to_star_focus_first(tmp_path, monkeypatch):
    """shoot (and so patrol and the schedule) after the LED: star focus first."""
    import argparse
    import shoot
    # The rig's own focus log is not read: an Ekos focus there sent this down
    # the Ekos path (21 December 2026).
    monkeypatch.setattr(focus, "FOCUS_LOG", tmp_path / "none.jsonl")

    def stop():
        raise Called
    monkeypatch.setattr(focus, "back_to_stars", stop)
    try:
        shoot.run(argparse.Namespace(name="M31", blocks=None))
    except Called:
        return
    raise AssertionError("shoot.run did not go back to star focus first")


def test_sky_frames_refused_far_from_star_focus(tmp_path, monkeypatch):
    import interface
    tracked(tmp_path, monkeypatch, here=-5000, star_at=-16932)
    try:
        focus.ready_for_stars()
    except interface.Refusal as e:
        assert e.code_name == "FOCUS_UNKNOWN"
    else:
        raise AssertionError("not refused")


def test_sky_frames_after_the_light_go_back_and_pass(tmp_path, monkeypatch):
    moves, where = tracked(tmp_path, monkeypatch, here=-16932, star_at=-16932)
    focus.to_light_focus()
    focus.ready_for_stars()
    assert where["at"] == -16932


def test_sky_frames_near_star_focus_pass(tmp_path, monkeypatch):
    moves, _ = tracked(tmp_path, monkeypatch, here=-16700, star_at=-16932)
    focus.ready_for_stars()
    assert moves == []


def test_repeated_transitions_end_where_they_began(tmp_path, monkeypatch):
    moves, where = tracked(tmp_path, monkeypatch, here=-16932, star_at=-16932)
    for _ in range(3):
        focus.to_light_focus()
        focus.to_light_focus()          # a second landmark command
        focus.ready_for_stars()
        focus.ready_for_stars()         # a second sky command
    assert where["at"] == -16932
    assert moves == [-focus.LANDMARK_TO_STARS, focus.LANDMARK_TO_STARS] * 3


def ekos_setup(tmp_path, monkeypatch, here):
    """The myFocuserPro2 era: star focus from Ekos in the controller's counts."""
    log = tmp_path / "focus-log.jsonl"
    log.write_text(json.dumps({"time": 100, "ended_hfr": 2.3, "position": None, "engine": "ekos",
                               "indi_position": 12283}) + "\n")
    (tmp_path / "cache").mkdir()
    monkeypatch.setattr(focus.config, "DATA", tmp_path)
    monkeypatch.setattr(focus, "FOCUS_LOG", log)
    monkeypatch.setattr(focus, "progress", lambda line: None)
    state = {"count": here, "moves": []}

    class Motor:
        def move(self, steps):
            state["moves"].append(steps)
            state["count"] += round(steps * -3.125)

        def count(self):
            return state["count"]

        def close(self):
            pass

    monkeypatch.setitem(sys.modules, "ekos", types.SimpleNamespace(indi_count=lambda: state["count"],
                                                                   here=lambda: tmp_path))
    monkeypatch.setitem(sys.modules, "myfp2", types.SimpleNamespace(move_seconds=lambda steps: 164, IndiFocuser=types.SimpleNamespace(
        open=lambda: Motor())))
    return state


def test_light_focus_by_the_controllers_count_and_back(tmp_path, monkeypatch):
    state = ekos_setup(tmp_path, monkeypatch, here=12277)
    focus.to_light_focus()
    assert state["moves"] == [-focus.LANDMARK_TO_STARS] and state["count"] == 12277 + 25600
    assert focus.to_light_focus()["moved"] == 0          # already there: nothing more
    focus.ready_for_stars()                               # sky frames: back in first
    assert state["moves"][-1] == focus.LANDMARK_TO_STARS and state["count"] == 12277


def test_light_focus_refused_away_from_star_focus(tmp_path, monkeypatch):
    state = ekos_setup(tmp_path, monkeypatch, here=20000)
    try:
        focus.to_light_focus()
    except focus.interface.Refusal:
        pass
    else:
        raise AssertionError("moved from an unknown place")
    assert state["moves"] == []
