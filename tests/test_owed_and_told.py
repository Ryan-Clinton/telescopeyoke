"""What the owner says of the kit is noticed;
a fault's kind says what it rules out."""
import importlib.util
from pathlib import Path

import pytest

import altair
import config
import diagnose

spec = importlib.util.spec_from_file_location("rig", Path(__file__).parent.parent / ".claude" / "hooks" / "rig.py")
rig = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rig)


@pytest.mark.parametrize("said, changed", [
    ("the security camera is plugged in", True), ("its all plugged in", True), ("the focuser's broken", True),
    ("i fitted the new lead", True), ("why is the camera cold?", False), ("is the mount moving", False)])
def test_what_the_owner_says_of_the_kit(said, changed):
    assert bool(rig.CHANGED.search(said)) is changed


def test_a_runaway_rules_out_the_lead(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(altair, "fault_latched", lambda: {"kind": altair.RUNAWAY})
    assert "not a lead" in diagnose.cooler()["which means"]
