"""An Ekos focus is measured once more with focus.py's own check (21 December 2026)."""
import types

import pytest

import ekos
import focus
import interface


def _run(monkeypatch, check):
    monkeypatch.setattr(focus.config, "DEMO", False)
    monkeypatch.setattr(ekos, "with_camera", lambda say: {"verified": True, "end": 14151, "hfr": 1.45,
                                                          "state": 2, "camera_back": True})
    monkeypatch.setattr(focus, "keep_filter_focus", lambda result: "L")
    monkeypatch.setattr(focus, "run_check", lambda args: check)
    monkeypatch.setitem(ekos.SETTINGS, "focusTicks", 100)
    monkeypatch.setattr(focus.records, "read", lambda *a, **k: {})
    return focus.run_ekos(types.SimpleNamespace(dry_run=False, port=7624))


def test_a_tight_sweep_only_near_focus(monkeypatch):
    assert [ekos.step_for(h) for h in (2.4, 3.5, None)] == [60, 100, 100]
    _run(monkeypatch, {"hfr": 2.4, "usual_hfr": 0.93, "doughnut_px": None})
    assert ekos.SETTINGS["focusTicks"] == 60
    assert focus.sweep_step(types.SimpleNamespace(step=80, dry_run=False)) == 80


def test_doughnuts_after_an_ekos_focus_refuse_it(monkeypatch):
    with pytest.raises(interface.Refusal) as no:
        _run(monkeypatch, {"hfr": None, "usual_hfr": 0.93, "doughnut_px": 48})
    assert "doughnuts 48" in str(no.value)


def test_stars_soft_from_seeing_alone_still_pass(monkeypatch):
    assert _run(monkeypatch, {"hfr": 2.57, "usual_hfr": 0.93, "doughnut_px": None})["kept"]
