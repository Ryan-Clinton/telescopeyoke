"""A filter's focus offset is kept only from verified focus runs (a fitted
curve and a measured end); an unverified one marks the focus unknown, which
change() then refuses on until a focus run sets it again."""
import pytest

import filters
import interface


class Drive:
    moved = 0


def run(fit_ok=True, ended=1.8, best_at=0):
    return lambda drive: {"fit": {"ok": fit_ok}, "ended_hfr": ended, "best_at": best_at, "best_hfr": 1.8}


def test_an_unmeasured_end_keeps_no_offset(tmp_path):
    where = tmp_path / "ff.json"
    runs = iter([run()(None), run(ended=None, best_at=120)(None)])
    with pytest.raises(interface.Refusal):
        filters.measure_offset("Ha", Drive(), lambda d: next(runs), lambda name: None,
                               say=lambda *a: None, where=where)
    store = filters.load(where)
    assert store["measurements"] == [] and store["focused_for"]["unknown"]


def test_no_fit_proves_no_sets(tmp_path):
    where = tmp_path / "ff.json"
    with pytest.raises(interface.Refusal):
        filters.prove_all(Drive(), run(fit_ok=False), lambda name: None, names=["Ha"],
                          say=lambda *a: None, where=where)
    assert filters.load(where)["focused_for"]["unknown"]


def test_unknown_focus_refuses_a_filter_change(tmp_path):
    where = tmp_path / "ff.json"
    filters.set_unknown("a focus run whose end was not measured", where)
    with pytest.raises(interface.Refusal) as refused:
        filters.change("Ha", say=lambda *a: None, open_wheel=lambda: None, where=where)
    assert "not measured" in str(refused.value)
