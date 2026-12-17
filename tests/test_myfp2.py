"""myfp2.py's setup refuses a Nano that is not myFP2 and checks every setting
it sends; flashing forgets our own kept count."""
import pytest

import myfp2


class FakeLink:
    def __init__(self, name="DRV8825_M_MT_F_BT\r\n338", drop=None):
        self.name, self.drop, self.sent = name, drop, []
        self.state = {"1": "0"}

    def ask(self, number, value=""):
        if number == 4:
            if self.name is None:
                raise RuntimeError("no answer")
            return self.name
        return self.state.get(str(number), "?")

    def tell(self, number, value=""):
        self.sent.append(number)
        reads = {7: 8, 31: 0, 30: 29, 15: 43, 56: 55, 12: 11, 73: 74, 75: 76}
        if number in reads and number != self.drop:
            self.state[str(reads[number])] = str(value)

    def close(self):
        pass


def test_setup_takes_and_checks_every_setting(monkeypatch, capsys):
    monkeypatch.setattr(myfp2, "Link", lambda port=None: FakeLink())
    myfp2.setup()
    assert "position 20000" in capsys.readouterr().out


def test_a_setting_not_taken_fails(monkeypatch):
    monkeypatch.setattr(myfp2, "Link", lambda port=None: FakeLink(drop=75))
    with pytest.raises(SystemExit, match="backlash out"):
        myfp2.setup()


def test_our_firmware_is_sent_nothing(monkeypatch):
    link = FakeLink(name=None)
    monkeypatch.setattr(myfp2, "Link", lambda port=None: link)
    with pytest.raises(SystemExit):
        myfp2.setup()
    assert link.sent == []


def test_difference_sees_a_shift_more_than_noise():
    import numpy as np
    from scipy import ndimage
    rng = np.random.default_rng(1)
    scene = ndimage.gaussian_filter(rng.random((200, 200)) * 1000 + 1000, 3)
    same = scene + rng.normal(0, 1, scene.shape)
    assert myfp2.difference(scene, same) < myfp2.difference(scene, np.roll(scene, 4, axis=1))


def test_go_waits_until_still():
    class L:
        polls = iter(["1", "1", "0"])

        def tell(self, n, v=""):
            self.to = v

        def ask(self, n, v=""):
            return next(self.polls) if n == 1 else str(self.to)
    assert myfp2.go(L(), 20500, sleep=lambda s: None) == 20500


def test_flashing_forgets_our_count(tmp_path, monkeypatch):
    forgot = []
    monkeypatch.setattr(myfp2, "here", lambda: tmp_path)
    monkeypatch.setattr(myfp2.focuser, "position", lambda: {"position": -17058, "zero": "x"})
    monkeypatch.setattr(myfp2.focuser, "forget_position", lambda: forgot.append(True))
    myfp2.keep_and_forget_position()
    assert forgot and (tmp_path / "position-before-myfp2.json").exists()
