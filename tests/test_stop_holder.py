"""A stop reaches the mount while another command holds its port (12 December
2026, 18:07: a stop during home could not open the exclusive EQDIR lead)."""
import subprocess
import sys

import mount


class Fake:
    stopped = 0

    def __init__(self, port=None, watch=False, stopping=False):
        pass

    def stop(self):
        Fake.stopped += 1


def test_the_holder_is_told_to_stop_first(monkeypatch):
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"])
    try:
        monkeypatch.setattr(mount, "owner", lambda: {"pid": holder.pid})
        monkeypatch.setattr(mount, "Mount", Fake)
        said = []
        mount.stop_by_any_link(say=said.append)
        assert holder.wait(timeout=3) != 0          # ended by the signal
        assert Fake.stopped == 1 and "to stop" in said[0]
    finally:
        holder.kill()


def test_no_holder_sends_no_signal(monkeypatch):
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(mount, "Mount", Fake)
    monkeypatch.setattr(mount.os, "kill", lambda *a: (_ for _ in ()).throw(AssertionError("signalled")))
    mount.stop_by_any_link(say=lambda s: None)


def test_the_code_is_known():
    import interface
    assert "MOUNT_UNREACHABLE" in interface.ERRORS
