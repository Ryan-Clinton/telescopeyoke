"""The focuser's USB lead out and back in while its INDI server runs (myfp2.Lead)."""
import myfp2


class Client:
    def __init__(self):
        self.sent, self.at = [], "4671"

    def get(self, *_):
        return self.at

    def set(self, device, name, **items):
        self.sent.append((name, *items.values()))

    def connect(self, device):
        self.sent.append(("CONNECT",))


def test_it_is_connected_again_under_its_new_name(tmp_path):
    old, new, now, said, client = tmp_path / "ttyUSB1", tmp_path / "ttyUSB2", [0], [], Client()
    old.touch()
    lead = myfp2.Lead(str(old), clock=lambda: now[0], find=lambda: str(new) if new.exists() else None)

    def look():
        now[0] += 5
        return lead.look(client, say=lambda words, flush: said.append(words))
    assert not look() and not client.sent
    old.unlink()
    assert not look() and not look()                # gone, said once
    assert client.sent == [("CONNECTION", "On")] and len(said) == 1
    new.touch()
    client.at = "4700"
    assert look() and client.sent[-2:] == [("DEVICE_PORT", str(new)), ("CONNECT",)] and "was at 4671" in said[-1]
    assert not look() and len(said) == 2


def test_a_quick_pull_under_the_same_name_is_seen(tmp_path):
    port, now, client = tmp_path / "ttyUSB1", [0], Client()
    port.touch()
    lead = myfp2.Lead(str(port), clock=lambda: now[0], find=lambda: str(port))
    now[0] += 5
    lead.look(client)
    port.unlink()
    (tmp_path / "other").touch()                    # takes the old one's place on the disk
    port.touch()
    now[0] += 5
    assert lead.look(client, say=lambda *a, **k: None) and ("CONNECT",) in client.sent
