"""ekos.py follows Ekos's D-Bus signals to a final state, and a run that does
not complete puts the focuser back where it began."""
import ekos

LINES = [
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((5,),)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newLog ('Capturing image...',)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newHFR (2.5, 20200)\n",
    "/KStars/Ekos/Focus: org.kde.kstars.Ekos.Focus.newStatus ((3,),)\n",
]


class Monitor:
    def __init__(self, *a, **k):
        self.stdout = iter(LINES)

    def terminate(self):
        pass


def test_follow_reads_points_and_stops_at_a_final_state(monkeypatch):
    monkeypatch.setattr(ekos.subprocess, "Popen", Monitor)
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    state, points, lines = ekos.follow(lambda: None, 60, say=lambda s: None)
    assert state == ekos.ABORTED and points == [(2.5, 20200)] and lines == ["Capturing image..."]


def test_a_failed_run_goes_back_to_its_start(monkeypatch, tmp_path):
    went = []
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)
    monkeypatch.setattr(ekos, "start", lambda: None)
    monkeypatch.setattr(ekos, "indi_count", lambda: 19950)
    monkeypatch.setattr(ekos, "focus_call", lambda *a: "")
    monkeypatch.setattr(ekos, "follow", lambda *a, **k: (ekos.FAILED, [], []))
    monkeypatch.setattr(ekos, "indi_go", lambda place: went.append(place) or True)
    monkeypatch.setattr(ekos.time, "sleep", lambda s: None)
    assert ekos.focus(say=lambda s: None)["returned"] and went == [19950]
