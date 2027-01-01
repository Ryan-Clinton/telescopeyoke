"""A night's computer is not to go to sleep, and its person is told where Windows may restart it."""
import shutil
import subprocess
import sys
import time

import pytest

import doctor
import host

ASKS = "import sys; sys.path.insert(0, 'scripts'); import host, time; print(host.stay_awake('a test of it'), flush=True); time.sleep(60)"


def holds():
    return "a test of it" in subprocess.run(["systemd-inhibit", "--list", "--no-pager"], capture_output=True, text=True).stdout


@pytest.mark.skipif(not shutil.which("systemd-inhibit") or subprocess.run(["systemd-inhibit", "--list"], capture_output=True).returncode != 0, reason="no systemd to ask")
def test_sleep_is_held_off_while_it_runs_and_not_after_it_is_killed():
    one = subprocess.Popen([sys.executable, "-c", ASKS], stdout=subprocess.PIPE, text=True)
    try:
        assert one.stdout.readline().strip() == "True"
        assert any(holds() or time.sleep(0.2) for _ in range(25))
    finally:
        one.kill()
        one.wait()
    assert any(not holds() or time.sleep(0.2) for _ in range(25))


def test_a_restart_that_may_come_is_a_warning_and_elsewhere_nothing_is_said(monkeypatch):
    monkeypatch.setattr(doctor, "_demo", lambda: False)
    monkeypatch.setattr(host, "may_restart", lambda: "Windows may restart")
    assert doctor.check_restarts() == (doctor.WARN, "Windows may restart")
    monkeypatch.setattr(host, "may_restart", lambda: None)
    monkeypatch.setattr(host, "WINDOWS", False)
    assert doctor.check_restarts() is None
