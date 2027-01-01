"""A run that begins out of focus is noticed from its first frames (refocus.soft_start)."""
import pytest

import refocus

PATH = ("183m", 750)


def frames(width, n, stars=300):
    return [{"fwhm": width, "stars": stars, "roundness": 0.92} for _ in range(n)]


@pytest.fixture
def watch(tmp_path, monkeypatch):
    monkeypatch.setattr(refocus, "widths", lambda: tmp_path / "start-widths.jsonl")
    monkeypatch.setattr(refocus, "last_focus", lambda now=None: (None, None))
    monkeypatch.setattr(refocus, "keep_reading", lambda *a, **k: None)
    return lambda **more: refocus.Watch(read=lambda: None, band="L", path=PATH, **more)


def good_runs(watch, n=3):
    for _ in range(n):
        assert not watch().due(frames(6.6, 5))


def test_the_run_that_began_at_17_px_is_focused(watch):
    good_runs(watch)
    run = watch()
    assert not run.due(frames(17, 1)) and run.due(frames(17, 2)) and "usually 6.6" in run.why


def test_a_usual_start_and_an_unknown_one_go_on(watch):
    assert not watch().due(frames(17, 2))            # nothing kept yet to go by
    good_runs(watch)
    assert not watch().due(frames(8.0, 2))


def test_cloud_is_not_a_soft_start(watch):
    good_runs(watch)
    assert not watch().due(frames(17, 4, stars=8))


def test_it_focuses_once_for_it(watch):
    good_runs(watch)
    run = watch()
    assert run.due(frames(17, 2))
    run.done(frames(17, 2))
    assert not run.due(frames(17, 6))


def test_a_run_that_does_not_focus_says_so(watch):
    good_runs(watch)
    said = []
    assert not watch(focusing=False, tell=said.append).due(frames(17, 2)) and len(said) == 1
