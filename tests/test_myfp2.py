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


class FakeIndi:
    """The driver: reports Ok with a count that reaches the target, or (stuck)
    Ok at once with the count left where it was, as 1.9.9 does when the
    serial exchange fails."""

    def __init__(self, at=20000, stuck=False, pumps=0):
        self.at, self.stuck, self.sent, self.pumps, self.going = at, stuck, [], pumps, None
        self.props = {(myfp2.DEVICE, "ABS_FOCUS_POSITION"): {"state": "Ok"}}

    def pump(self, s):
        # As the real driver: Busy while it moves, the new count and Ok only
        # after some reads of what it sent.
        if self.going is not None:
            self.left -= 1
            if self.left <= 0:
                self.at, self.going = self.going, None
                self.props[(myfp2.DEVICE, "ABS_FOCUS_POSITION")]["state"] = "Ok"

    def ask_again(self, device):
        pass

    def get(self, device, name, element=None):
        return {"ABS_FOCUS_POSITION": str(self.at), "FOCUS_MAX": "40000"}[name]

    def set(self, device, name, **items):
        self.sent.append((name, items))
        if name == "ABS_FOCUS_POSITION" and not self.stuck:
            if self.pumps:
                self.going, self.left = items["FOCUS_ABSOLUTE_POSITION"], self.pumps
                self.props[(myfp2.DEVICE, "ABS_FOCUS_POSITION")]["state"] = "Busy"
            else:
                self.at = items["FOCUS_ABSOLUTE_POSITION"]


def clock():
    t = [0.0]

    def tick():
        t[0] += 10
        return t[0]
    return tick


def test_indi_move_converts_our_steps_and_keeps_our_position(tmp_path, monkeypatch):
    import records
    monkeypatch.setattr(myfp2.config, "DATA", tmp_path)
    records.write(tmp_path / myfp2.focuser.POSITION_FILE, {"position": -16932})
    f = myfp2.IndiFocuser(FakeIndi(pumps=4), -3.125, reference=[-16932, 20000])
    f.move(-64, clock=clock())                  # our 64 half-steps out: 200 of its counts up
    assert f.client.at == 20200
    assert records.read(tmp_path / myfp2.focuser.POSITION_FILE)["position"] == -16996


def test_a_move_whose_last_counts_the_driver_did_not_say_is_seen_to_arrive(tmp_path, monkeypatch):
    monkeypatch.setattr(myfp2.config, "DATA", tmp_path)
    fake = FakeIndi(pumps=3)
    said = [0]
    plain = fake.get
    fake.get = lambda d, n, e=None: str(fake.at - (0 if said[0] else 5)) if n == "ABS_FOCUS_POSITION" and fake.at != 20000 else plain(d, n, e)
    fake.ask_again = lambda device: said.__setitem__(0, 1)
    f = myfp2.IndiFocuser(fake, -3.125)
    f.move(-64, clock=clock())
    assert fake.at == 20200 and said == [1]


def test_indi_move_not_reached_is_stopped_and_forgotten(monkeypatch):
    forgot = []
    monkeypatch.setattr(myfp2.focuser, "forget_position", lambda: forgot.append(True))
    f = myfp2.IndiFocuser(FakeIndi(stuck=True), -3.125)
    with pytest.raises(RuntimeError, match="did not reach"):
        f.move(100, clock=clock())
    assert forgot and ("FOCUS_ABORT_MOTION", {"ABORT": "On"}) in f.client.sent


def test_indi_link_lost_mid_move_forgets(monkeypatch):
    forgot = []
    monkeypatch.setattr(myfp2.focuser, "forget_position", lambda: forgot.append(True))
    client = FakeIndi()

    def gone(*a, **k):
        raise OSError("INDI server closed the connection")
    client.set = gone
    with pytest.raises(OSError):
        myfp2.IndiFocuser(client, -3.125).move(100, clock=clock())
    assert forgot


def test_position_follows_the_controller_when_another_program_moved_it(monkeypatch):
    client = FakeIndi(at=20200)                 # Ekos moved it 200 counts out
    monkeypatch.setattr(myfp2.config, "hardware", lambda: {"focuser": {"indi_reference": [-16932, 20000]}})
    monkeypatch.setattr(myfp2.IndiFocuser, "open", classmethod(lambda cls, *a: cls(client, -3.125)))
    client.close = lambda: None
    assert myfp2.live_position({"position": -16932})["position"] == -16996


def test_indi_move_outside_travel_sends_nothing():
    f = myfp2.IndiFocuser(FakeIndi(at=100), -3.125)
    with pytest.raises(ValueError):
        f.move(100)
    assert f.client.sent == []


def test_flashing_forgets_our_count(tmp_path, monkeypatch):
    forgot = []
    monkeypatch.setattr(myfp2, "here", lambda: tmp_path)
    monkeypatch.setattr(myfp2.focuser, "position", lambda: {"position": -17058, "zero": "x"})
    monkeypatch.setattr(myfp2.focuser, "forget_position", lambda: forgot.append(True))
    myfp2.keep_and_forget_position()
    assert forgot and (tmp_path / "position-before-myfp2.json").exists()


def test_a_forgotten_position_is_not_made_again_by_a_move(tmp_path, monkeypatch):
    monkeypatch.setattr(myfp2.config, "DATA", tmp_path)
    myfp2.IndiFocuser(FakeIndi(pumps=3), -3.125, reference=[-16932, 20000]).move(-64, clock=clock())
    assert not (tmp_path / myfp2.focuser.POSITION_FILE).exists()


@pytest.mark.parametrize("steps, at", [(1, 19997), (-1, 20003)])
def test_a_move_of_a_few_counts_is_made_and_seen_to_arrive(tmp_path, monkeypatch, steps, at):
    """The driver says nothing of so small a change until it is asked: refused until 1 January 2027, and a filter a count or two from L's with it."""
    monkeypatch.setattr(myfp2.config, "DATA", tmp_path)
    fake = FakeIndi(pumps=3)
    plain, asked = fake.get, []
    fake.get = lambda d, n, e=None: "20000" if n == "ABS_FOCUS_POSITION" and not asked else plain(d, n, e)
    fake.ask_again = asked.append
    myfp2.IndiFocuser(fake, -3.125).move(steps, clock=clock())
    assert fake.at == at and asked


@pytest.mark.parametrize("fitted, said, taken", [
    (True, "7.44", 7.44), (True, "20.00", None), (True, None, None), (True, "-127", None), (False, "7.44", None)])
def test_the_temperature_is_only_a_fitted_probes(monkeypatch, fitted, said, taken):
    monkeypatch.setattr(myfp2.config, "hardware", lambda: {"focuser": {"temperature_probe": fitted}})

    class Client:
        def pump(self, s):
            pass

        def get(self, *names):
            assert names == (myfp2.DEVICE, "FOCUS_TEMPERATURE", "TEMPERATURE")
            return said
    assert myfp2.IndiFocuser(Client(), -3.125).temperature() == taken


def test_the_probe_is_turned_on_in_the_checked_firmware_only():
    assert myfp2.with_probe("a\n//#define TEMPERATURE_PROBE 1\nb\n") == "a\n#define TEMPERATURE_PROBE 1\nb\n"
    with pytest.raises(SystemExit):
        myfp2.with_probe("nothing here\n")


def test_status_asks_the_server_that_holds_the_lead(monkeypatch, capsys):
    """31 December 2026: it opened the lead under the running server, and ended in a traceback."""
    class Served:
        device, client = "MyFocuserPro2", type("C", (), {"get": staticmethod(lambda *a: 40000)})
        count, busy, close = (lambda self: 9788), (lambda self: False), (lambda self: None)
    monkeypatch.setattr(myfp2.IndiFocuser, "open", classmethod(lambda cls: Served()))
    monkeypatch.setattr(myfp2, "Link", lambda port=None: (_ for _ in ()).throw(AssertionError("opened the lead")))
    myfp2.status()
    assert "position: 9788" in capsys.readouterr().out
