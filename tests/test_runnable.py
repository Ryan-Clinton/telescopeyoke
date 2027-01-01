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


def test_what_is_left_running_is_started_outside_the_session_where_windows_allows_it(monkeypatch):
    tried = []

    def popen(words, creationflags=0, **options):
        tried.append(bool(creationflags & 0x01000000))
        if tried[-1] and refuse:
            raise PermissionError(5, "Access is denied")
        return "started"
    monkeypatch.setattr(host, "WINDOWS", True)
    monkeypatch.setattr(host.subprocess, "Popen", popen)
    refuse = False
    assert host.left_running(["x"]) == "started" and tried == [True]
    refuse = True
    assert host.left_running(["x"]) == "started" and tried == [True, True, False]
