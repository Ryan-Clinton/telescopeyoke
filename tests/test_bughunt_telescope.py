"""The bug hunt's lab beside the telescope: it knows when the telescope is in use, and keeps its folder small."""
import json
import os
import time

import bughunt
import keeper
import mount
import schedule


def test_every_way_the_telescope_is_in_use(monkeypatch):
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(schedule, "running_step", lambda: None)
    monkeypatch.setattr(schedule, "busy", lambda: False)
    monkeypatch.setattr(keeper, "in_use", lambda: None)
    assert bughunt.telescope() is None
    for place, name, value in [(mount, "owner", {"what": "ekosmount.py home"}), (schedule, "running_step", {"name": "M31"}),
                               (schedule, "busy", True), (keeper, "in_use", "a job has the camera")]:
        with monkeypatch.context() as m:
            m.setattr(place, name, lambda value=value: value)
            assert bughunt.telescope()


def test_waiting_is_for_steady_freedom_not_a_gap(monkeypatch):
    clock, looks = [0.0], iter(["x", None, "x", None, None, None, None])
    monkeypatch.setattr(bughunt.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(bughunt.time, "sleep", lambda s: clock.__setitem__(0, clock[0] + s))
    monkeypatch.setattr(bughunt, "telescope", lambda: next(looks))
    bughunt.wait_for_telescope(steady=40, every=20)
    assert clock[0] == 100          # free from the look at 60 s, so begun at 100


def test_only_archives_nothing_rests_on_are_taken_out(tmp_path, monkeypatch):
    monkeypatch.setattr(bughunt, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(bughunt, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(bughunt, "PRIVATE", tmp_path / "private.jsonl")
    for name, age, came in [("old", 40, None), ("base", 40, None), ("cited", 40, "base"), ("week", 7, None), ("new", 0, None)]:
        folder = bughunt.RUNS / name
        folder.mkdir(parents=True)
        (folder / "record.json").write_text(json.dumps({"from": came}))
        (folder / "out.tar").write_bytes(b"x" * 100)
        os.utime(folder / "out.tar", (time.time() - age * 86400,) * 2)
    bughunt.LEDGER.write_text(json.dumps({"id": "B1", "by": "lab", "status": "reproduced", "run": "cited"}) + "\n")
    assert bughunt.tidy() == ["old"]
    monkeypatch.setattr(bughunt, "KEEP_GB", 350 / bughunt.GB)
    assert bughunt.tidy() == ["week"]
    assert all((bughunt.RUNS / n / "record.json").exists() for n in ("old", "week"))
