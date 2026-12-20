"""A run that does not refocus itself still says when its focus is going."""
import refocus


def frames(widths):
    return [{"fwhm": w, "stars": 100, "roundness": 0.9} for w in widths]


def test_widening_is_told_once_and_stops_nothing(monkeypatch):
    monkeypatch.setattr(refocus, "last_focus", lambda now: (None, None))
    now, told = [0.0], []
    watch = refocus.Watch(read=lambda: None, clock=lambda: now[0], focusing=False, tell=told.append)
    log = frames([4.0] * 5 + [5.5] * 4)
    now[0] = refocus.AT_MOST_S + 1
    assert not watch.due(log) and not watch.why and len(told) == 1 and "widened" in told[0]
    now[0] += 60
    assert not watch.due(log) and len(told) == 1
    now[0] += refocus.AT_MOST_S
    assert not watch.due(log) and len(told) == 2


def test_steady_stars_and_cloud_say_nothing(monkeypatch):
    monkeypatch.setattr(refocus, "last_focus", lambda now: (None, None))
    monkeypatch.setattr(refocus, "keep_reading", lambda *a, **k: None)
    now, told = [0.0], []
    watch = refocus.Watch(read=lambda: 5.0, clock=lambda: now[0], focusing=False, tell=told.append)
    now[0] = refocus.AT_MOST_S + 1
    watch.due(frames([4.0] * 12))
    cloudy = frames([4.0] * 5 + [5.5] * 4)
    for f in cloudy[5:]:
        f["stars"] = 20
    now[0] *= 2
    watch.due(cloudy)
    assert told == []


def test_a_temperature_change_is_told(monkeypatch):
    monkeypatch.setattr(refocus, "last_focus", lambda now: (0.0, 8.0))
    monkeypatch.setattr(refocus, "keep_reading", lambda *a, **k: None)
    told = []
    watch = refocus.Watch(read=lambda: 4.0, clock=lambda: 5000.0, focusing=False, tell=told.append)
    assert not watch.due([]) and "8.0 to 4.0" in told[0]
