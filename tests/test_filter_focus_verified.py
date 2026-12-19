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


@pytest.mark.parametrize("result, wheel, kept", [
    ({"state": 1, "verified": True}, (5, "Ha"), "Ha"),                      # verified: the wheel's filter, unknown cleared
    ({"state": 1, "verified": True}, None, None),                           # the wheel confirms none
    ({"state": 1, "verified": False}, (5, "Ha"), None),                     # finished, its end not measured
    ({"state": 2, "verified": False, "returned": False}, (5, "Ha"), None),  # failed, not put back
    ({"state": 2, "verified": False, "returned": True}, (5, "Ha"), "L"),    # failed, back where it was
    ({"verified": False, "why": "the keeper kept the camera"}, (5, "Ha"), "L")])
def test_an_ekos_focus_sets_the_filter_it_focused_in(monkeypatch, tmp_path, result, wheel, kept):
    import focus
    import sxwheel
    where = tmp_path / "ff.json"
    monkeypatch.setattr(filters, "path", lambda cfg=None: where)
    monkeypatch.setattr(filters, "wheel_in_train", lambda cfg=None: True)
    monkeypatch.setattr(sxwheel, "confirmed", lambda hid=None, say=None: wheel)
    filters.set_focused("L")
    if kept == "Ha":
        filters.set_unknown("a move cut part way")
    focus.keep_filter_focus(result)
    now = filters.load()["focused_for"]
    assert now["filter"] == kept and bool(now.get("unknown")) == (kept is None)
