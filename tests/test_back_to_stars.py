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
