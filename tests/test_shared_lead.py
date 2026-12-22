"""Guiding and imaging taking turns on one EQDIR lead, and the guide pulses'
two paths kept apart: a pretend port (a pseudo-terminal), no mount."""
import os
import threading
import tty

import pytest

import direct
import interface


@pytest.fixture
def port():
    """A port that answers every question "="."""
    ours, theirs = os.openpty()
    tty.setraw(theirs)

    def answer():
        while True:
            try:
                os.read(ours, 64)
                os.write(ours, b"=\r")
            except OSError:
                return
    threading.Thread(target=answer, daemon=True).start()
    yield os.ttyname(theirs)
    os.close(theirs)


def test_a_command_waits_for_the_lead(port):
    guiding = direct.Serial(port)
    threading.Timer(0.2, guiding.let_go).start()
    assert direct.Serial(port).exchange(b":e1\r").startswith(b"=")


def test_held_is_refused_and_let_go_opens_again(port, monkeypatch):
    monkeypatch.setattr(direct, "PORT_WAIT_S", 0.1)
    guiding = direct.Serial(port)
    with pytest.raises(interface.Refusal, match="open in another"):
        direct.Serial(port)
    guiding.let_go()
    imaging = direct.Serial(port)
    with pytest.raises(interface.Refusal, match="open in another"):
        guiding.exchange(b":e1\r")
    imaging.let_go()
    assert guiding.exchange(b":e1\r").startswith(b"=")


class Scope:
    def __init__(self):
        self.did = []

    def tracking(self, on):
        self.did.append("tracking")

    def pulse(self, axis, rate, seconds, creep=0.0):
        self.did.append("pulse")
        if rate and self.fail:
            raise OSError("the lead")

    def let_go(self):
        self.did.append("let go")

    fail = False

