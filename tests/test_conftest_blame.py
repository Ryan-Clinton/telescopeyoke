"""conftest's check of the real install: a test's own write is caught, a running program's is not blamed on it."""
import conftest


def test_this_process_is_caught_writing(tmp_path, monkeypatch):
    monkeypatch.setattr(conftest, "_REAL", tmp_path.resolve())
    wrote = set()
    monkeypatch.setattr(conftest, "_WROTE", wrote)
    (tmp_path / "read.json").touch()
    wrote.clear()
    (tmp_path / "read.json").read_text()
    assert not wrote
    (tmp_path / "part").write_text("x")
    (tmp_path / "part").replace(tmp_path / "keeper.json")
    assert {"part", "keeper.json"} <= wrote


def test_who_is_blamed():
    live, other = "cache/keeper.json", "cache/schedules/plan.json"
    assert conftest._blame([live], set()) == ([], [live])
    assert conftest._blame([live], {live}) == ([live], [])
    assert conftest._blame([other], set()) == ([other], [])
