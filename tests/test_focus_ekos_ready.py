"""Once Ekos sets star focus, sky frames need its focus verified and the
focuser still near it, in the controller's own counts (R13-01)."""
import json

import pytest

import ekos
import focus
import interface

STAR = {"time": 1000.0, "engine": "ekos", "indi_position": 14371, "position": None}


@pytest.fixture
def last(monkeypatch, tmp_path):
    monkeypatch.setattr(ekos, "here", lambda: tmp_path)

    def put(**run):
        (tmp_path / "last-focus.json").write_text(json.dumps(run))
    return put


def test_near_ekos_focus_is_ready(monkeypatch, last):
    last(began_at=900.0, verified=True)
    monkeypatch.setattr(ekos, "indi_count", lambda: 14500)
    focus.ekos_ready(STAR)


@pytest.mark.parametrize("count, run", [(16000, {"began_at": 900.0}),                       # moved away
                                        (14371, {"began_at": 2000.0, "verified": False}),   # a newer run unverified
                                        (None, {"began_at": 900.0})])                       # not readable
def test_unknown_focus_is_refused(monkeypatch, last, count, run):
    last(**run)
    monkeypatch.setattr(ekos, "indi_count", lambda: count)
    with pytest.raises(interface.Refusal, match="No sky frames"):
        focus.ekos_ready(STAR)
