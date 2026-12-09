"""The Wi-Fi link rides through a short dropout for messages safe to repeat,
and never sends an order to start twice."""
import socket
import threading

import pytest

import direct
from interface import Refusal


def adapter(drop):
    """A pretend adapter on localhost that ignores the first `drop` packets."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind(("127.0.0.1", 0))
    seen = []

    def run():
        while True:
            try:
                msg, who = s.recvfrom(256)
            except OSError:
                return
            seen.append(msg)
            if len(seen) > drop:
                s.sendto(b"=010703\r", who)
    threading.Thread(target=run, daemon=True).start()
    return s, seen


def test_question_rides_through_dropout(monkeypatch):
    monkeypatch.setattr(direct, "RIDE_THROUGH", 2.0)
    s, seen = adapter(drop=5)
    link = direct.Udp("127.0.0.1", s.getsockname()[1], timeout=0.1)
    assert link.exchange(b":e1\r").startswith(b"=")
    assert len(seen) == 6
    s.close()


def test_start_order_sent_once(monkeypatch):
    monkeypatch.setattr(direct, "RIDE_THROUGH", 2.0)
    s, seen = adapter(drop=1)
    link = direct.Udp("127.0.0.1", s.getsockname()[1], timeout=0.1)
    with pytest.raises(Refusal):
        link.exchange(b":J1\r", again=False)
    assert len(seen) == 1
    s.close()


def test_gives_up_after_ride_through(monkeypatch):
    monkeypatch.setattr(direct, "RIDE_THROUGH", 0.5)
    s, seen = adapter(drop=10 ** 6)
    link = direct.Udp("127.0.0.1", s.getsockname()[1], timeout=0.1)
    with pytest.raises(Refusal):
        link.exchange(b":e1\r")
    assert 3 <= len(seen) <= 8
    s.close()
