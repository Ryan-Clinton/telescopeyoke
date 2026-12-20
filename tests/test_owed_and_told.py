"""Work owed is in the jobs report; what the owner says of the kit is noticed;
a fault's kind says what it rules out."""
import importlib.util
from pathlib import Path

import pytest

import altair
import config
import diagnose
import jobs

spec = importlib.util.spec_from_file_location("rig", Path(__file__).parent.parent / ".claude" / "hooks" / "rig.py")
rig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rig)


def test_a_flat_without_its_dark_is_work_owed(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    assert jobs.calibration_owed() == []
    (tmp_path / "calibration").mkdir()
    (tmp_path / "calibration" / "INDEX.md").write_text(
        "## 183m\n| L | 183m | 0.7 s | 20 | x | 4 | MISSING |\n| G | 183m | 5 s | 20 | x | 4 | yes |\n"
        "| R | 183m | 3 s | 20 | x | 4 | MISSING |\n")
    (owed,) = jobs.calibration_owed()
    assert "--for-flats L R" in owed


@pytest.mark.parametrize("said, changed", [
    ("the security camera is plugged in", True), ("its all plugged in", True), ("the focuser's broken", True),
    ("i fitted the new lead", True), ("why is the camera cold?", False), ("is the mount moving", False)])
def test_what_the_owner_says_of_the_kit(said, changed):
    assert bool(rig.CHANGED.search(said)) is changed


def test_a_runaway_rules_out_the_lead(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(altair, "fault_latched", lambda: {"kind": altair.RUNAWAY})
    assert "not a lead" in diagnose.cooler()["which means"]
