"""No focuser move ends past the drawtube's fully out stop (12 December 2026)."""
import pytest

import config
import focuser


@pytest.fixture(autouse=True)
def own_focuser(monkeypatch):
    """Our own focuser's firmware, whatever the rig's config.toml has."""
    monkeypatch.setattr(config, "hardware", lambda: {"focuser": {}})


class Link:
    """A Nano that answers every move as made."""
    sent = None

    def write(self, order):
        self.sent = order.decode().strip()
        self.answer = list(f"OK {int(self.sent[2:])}\n".encode())

    def read(self, n):
        return bytes([self.answer.pop(0)])


def test_refused_past_the_stop(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    (tmp_path / "cache").mkdir()
    focuser.set_zero("test")
    focuser.at_stop(-24000)
    link = Link()
    motor = focuser.Focuser(link, reversed=False)
    with pytest.raises(ValueError, match="fully out stop"):
        motor.move(-100)
    assert link.sent is None and focuser.position()["position"] == -24000
    motor.move(1000)
    motor.move(-800)
    assert focuser.position()["position"] == -23800
    with pytest.raises(ValueError):
        motor.move(-1)
    focuser.moved_by_hand()
    assert focuser.out_limit() is None and focuser.position()["position"] == -23800
    motor.move(-1)
