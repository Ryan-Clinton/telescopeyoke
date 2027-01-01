"""A background job's command, as Windows can start it."""

import sys

import config
import host


def test_ty_and_a_script_are_given_to_python_on_windows_only():
    ty = [sys.executable, str(config.ROOT / "ty"), "rain"]
    assert host.runnable([".\\ty", "rain"], True) == host.runnable(["./ty", "rain"], True) == host.runnable([".\\ty.cmd", "rain"], True) == ty
    assert host.runnable(["scripts\\rain.py", "--json"], True) == [sys.executable, "scripts\\rain.py", "--json"]
    assert host.runnable(["powershell.exe", "-File", "x.ps1"], True) == ["powershell.exe", "-File", "x.ps1"]
    assert host.runnable(["./ty", "rain"], False) == ["./ty", "rain"]
