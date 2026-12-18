"""A focus marked unknown is refused by change() until a focus run sets it again."""
import pytest

import filters
import interface


def test_unknown_focus_refuses_a_filter_change(tmp_path):
    where = tmp_path / "ff.json"
    filters.set_unknown("a focus run whose end was not measured", where)
    with pytest.raises(interface.Refusal) as refused:
        filters.change("Ha", say=lambda *a: None, open_wheel=lambda: None, where=where)
    assert "not measured" in str(refused.value)
