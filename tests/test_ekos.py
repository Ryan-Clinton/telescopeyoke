"""ekos.py follows Ekos's D-Bus signals to a final state within its time even
when D-Bus goes silent, and a run that does not complete puts the focuser back
where it began, or leaves its position unknown."""
import os

import ekos

LINES = [
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((5,),)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newLog ('Capturing image...',)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newHFR (2.5, 20200)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((3,),)\n",
]


def monitor(lines, close=True):
    """gdbus monitor: a real pipe with these lines in it, left open (silent) unless close."""
    read, write = os.pipe()
    os.write(write, "".join(lines).encode())
    if close:
        os.close(write)

    class Monitor:
        def __init__(self, *a, **k):
            self.stdout = os.fdopen(read, "r")

        def terminate(self):
            pass
    return Monitor


def test_follow_reads_points_and_stops_at_a_final_state(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor(LINES))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 60, say=lambda s: None)
    assert state == ekos.ABORTED and points == [(2.5, 20200)] and lines == ["Capturing image..."]


def test_a_silent_monitor_still_times_out(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", monitor(LINES[:2], close=False))
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 0.3, say=lambda s: None)
    assert state is None and lines == ["Capturing image..."]


def fake_run(monkeypatch, tmp_path, back):
    went, forgot = [], []
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 19950)
    monkeypatch.setattr(ekos, "indi_state", lambda: "Ok")
    monkeypatch.setattr(ekos, "focus_call", lambda *a: "")
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: (ekos.FAILED, [], []))
    monkeypatch.setattr(ekos, "indi_go", lambda place: went.append(place) or back)
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    import focuser
    monkeypatch.setattr(focuser, "forget_position", lambda: forgot.append(1))
    return ekos.focus(say=lambda s: None), went, forgot


def test_a_failed_run_goes_back_to_its_start(monkeypatch, tmp_path):
    result, went, forgot = fake_run(monkeypatch, tmp_path, back=True)
    assert result["returned"] and went == [19950] and not forgot


def test_a_return_that_fails_leaves_the_position_unknown(monkeypatch, tmp_path):
    result, went, forgot = fake_run(monkeypatch, tmp_path, back=False)
    assert not result["returned"] and forgot == [1]


def test_the_final_hfr_is_only_one_measured_where_it_ended(monkeypatch, tmp_path):
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 14371)
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: (ekos.COMPLETE, [(2.41, 14347)], []))
    monkeypatch.setattr(ekos, "history", lambda r: (_ for _ in ()).throw(AssertionError("kept unmeasured")))
    assert ekos.focus(say=lambda s: None)["hfr"] is None
