"""Filter changes in sequence through the real sxwheel.Wheel and filters.change,
against a pretend HID device speaking the wheel's two-byte protocol (as
INDI's indi-sx driver speaks it). The wheel was proven on the sky in November
2026 (docs/validation.md); this checks the code still sequences after the
scripts moved into scripts/ (qualification, 22 December 2026). INDI's
wheel simulator would test none of it: this rig's wheel is driven over HID,
not through INDI."""
import filters
import sxwheel


class PretendWheel:
    """Seven filters; a move reads 0 (turning) for two looks, then arrives."""
    def __init__(self):
        self.current, self.total, self.turning, self.target = 1, 7, 0, 1
        self.moves = []

    def open(self, vendor, product):
        assert (vendor, product) == (sxwheel.VENDOR, sxwheel.PRODUCT)

    def write(self, data):
        a, _b = data
        if a:
            self.target = a & ~sxwheel.SHORTER_WAY
            self.moves.append(self.target)
            self.turning = 2
        return 2

    def read(self, n, ms):
        if self.turning:
            self.turning -= 1
            if not self.turning:
                self.current = self.target
            return [0, self.total]
        return [self.current, self.total]

    def close(self):
        pass


class PretendHid:
    def __init__(self, wheel):
        self.wheel = wheel

    def device(self):
        return self.wheel

    @staticmethod
    def enumerate(vendor, product):
        return [{}]


def test_filters_change_in_sequence_through_the_real_wheel_code(monkeypatch, tmp_path):
    import config
    import usbguard
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(usbguard, "remember", lambda *a, **k: None)
    wheel = PretendWheel()
    monkeypatch.setattr(sxwheel, "_hid", lambda: PretendHid(wheel))
    monkeypatch.setattr(sxwheel, "names", lambda cfg=None: ["L", "R", "G", "B", "Ha", "OIII", "SII"])
    monkeypatch.setattr(sxwheel, "POLL", 0)
    monkeypatch.setattr(sxwheel.time, "sleep", lambda s: None)
    seen = []
    for wanted in ("L", "R", "G", "B", "L"):
        got = filters.change(wanted, say=lambda s: None, sleep=lambda s: None, where=tmp_path / "filters.json",
                             as_is=True)
        seen.append((wanted, got["position"], got["name"], wheel.current))
    assert [s[1] for s in seen] == [1, 2, 3, 4, 1]
    assert all(s[0] == s[2] for s in seen)
    assert wheel.moves == [2, 3, 4, 1]          # L to L is no move
    assert (tmp_path / "cache" / "sxwheel.lock").exists()     # one process at a time, through its claim


def test_on_windows_the_report_number_goes_first(monkeypatch):
    sent = []

    class Device(PretendWheel):
        def write(self, data):
            sent.append(list(data))
            return len(data)
    monkeypatch.setattr(sxwheel, "_claim", lambda: None)
    monkeypatch.setattr(sxwheel.Wheel, "_device", staticmethod(lambda hid: Device()))
    monkeypatch.setattr(sxwheel.config, "DEMO", False)
    for system, wanted in (("win32", [0, 0x81, 0]), ("linux", [0x81, 0])):
        monkeypatch.setattr(sxwheel.sys, "platform", system)
        sxwheel.Wheel.open(hid=object())._say(0x81)
        assert sent[-1] == wanted
