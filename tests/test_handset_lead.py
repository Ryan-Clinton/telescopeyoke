"""The handset's lead is one command's at a time; a stop does not wait its turn."""
import os
import pty

import pytest
import serial

import interface
import mount

REAL = serial.Serial


@pytest.mark.skipif(os.name == "nt", reason="a pretend port is a Linux one")
def test_one_command_at_a_time_but_a_stop_goes_in(monkeypatch):
    monkeypatch.setattr(serial, "Serial", REAL)
    monkeypatch.setattr(mount, "HANDSET_WAIT_S", 0.3)
    monkeypatch.setattr(mount, "mount_settings", lambda: {"link": "handset", "serial_match": "x"})
    _, lead = pty.openpty()
    port = os.ttyname(lead)
    had = REAL(port, exclusive=True)
    asked = []
    monkeypatch.setattr(mount.Mount, "ask", lambda self, words: asked.append(words) or b"")
    with pytest.raises(interface.Refusal, match="open in another command"):
        mount.Mount(port)
    assert not asked
    with pytest.raises(interface.Refusal, match="not answering"):       # past the door: this pretend one says nothing
        mount.Mount(port, stopping=True)
    assert asked
    had.close()


@pytest.mark.skipif(os.name == "nt", reason="a pretend port is a Linux one")
def test_one_that_keeps_its_mount_lets_go_of_the_lead_between_moves(monkeypatch):
    monkeypatch.setattr(serial, "Serial", REAL)
    monkeypatch.setattr(mount, "HANDSET_WAIT_S", 0.3)
    far, lead = pty.openpty()
    long_run = mount.HandsetLead(os.ttyname(lead))
    with pytest.raises(interface.Refusal, match="open in another command"):
        mount.HandsetLead(os.ttyname(lead))
    long_run.let_go()
    mount.HandsetLead(os.ttyname(lead)).close()
    long_run.write(b"e")                    # and has it again when it asks
    assert os.read(far, 1) == b"e"
    long_run.close()
