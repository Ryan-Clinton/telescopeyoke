"""With EQMod to own the EQDIR lead, the check never opens it."""
import pytest

import direct
import doctor
import indi
import mount


@pytest.fixture(autouse=True)
def no_port(monkeypatch):
    def opened(*a, **k):
        raise AssertionError("the motor board's port was opened")
    monkeypatch.setattr(direct, "Serial", opened)
    monkeypatch.setattr(doctor, "_demo", lambda: False)


def test_the_pretend_camera_unplugged_is_said(monkeypatch):
    """31 December 2026: a chat was told the camera was there while its lead was out."""
    import simulator
    monkeypatch.setattr(doctor, "_demo", lambda: True)
    for out, status in ((True, doctor.FAIL), (False, doctor.OK)):
        monkeypatch.setattr(simulator, "sky", lambda out=out: {"unplugged": out})
        assert doctor.check_camera()[0] == status


def test_before_eqmod_starts(monkeypatch):
    monkeypatch.setattr(doctor, "mount_link", lambda: "indi")
    monkeypatch.setattr(indi, "Indi", lambda *a: (_ for _ in ()).throw(ConnectionRefusedError()))
    status, said = doctor.check_handset()
    assert status == doctor.FAIL and "ty indimount serve" in said
    assert doctor.goto_blocked() == "EQMOD_NOT_RUNNING"


def test_once_eqmod_serves(monkeypatch):
    import config
    site = config.example()["site"]
    monkeypatch.setattr(config, "load", lambda: {"site": site})

    class Client:
        props = {"CONNECTION": {"CONNECT": "On"}, "EQUATORIAL_EOD_COORD": {}, "ON_COORD_SET": {},
                 "TELESCOPE_ABORT_MOTION": {},
                 "GEOGRAPHIC_COORD": {"LAT": site["latitude"], "LONG": site["longitude"] % 360}}

        def __init__(self, *a):
            pass

        def get(self, device, name, element=None):
            return self.props[name] if element is None else self.props[name].get(element)

        def wait_for(self, device, name, timeout=10):
            return self.props[name]

        def connect(self, device):
            assert self.get(device, "CONNECTION", "CONNECT") == "On"      # then indi.Indi.connect sends nothing

        def pump(self, seconds):
            pass

        def close(self):
            pass
    monkeypatch.setattr(doctor, "mount_link", lambda: "indi")
    monkeypatch.setattr(indi, "Indi", Client)
    assert doctor.check_handset()[0] == doctor.OK and doctor.goto_blocked() is None
    Client.props["CONNECTION"] = {"CONNECT": "Off"}
    assert doctor.check_handset()[0] == doctor.FAIL


def test_a_native_link_while_eqmod_has_the_lead(monkeypatch):
    monkeypatch.setattr(doctor, "mount_link", lambda: "eqdir")
    monkeypatch.setattr(mount, "eqmod_serving", lambda: 7624)
    status, said = doctor.check_handset()
    assert status == doctor.WARN and "EQMod" in said


def test_a_stop_goes_through_the_serve_that_has_the_lead(monkeypatch, tmp_path):
    """serve's mark counts only for that very process; then INDI comes first."""
    import json
    import os
    import config
    (tmp_path / "cache").mkdir()
    mark = tmp_path / "cache" / "indimount-serving.json"
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(mount, "owner", lambda: None)
    monkeypatch.setattr(mount, "_command_of", lambda pid: ["indimount.py", "serve"])
    monkeypatch.setattr(mount, "LINK_OVERRIDE", None)
    monkeypatch.setattr(mount, "SERVING_ADDRESS", None)
    tried = []

    class Scope:
        def __init__(self, *a, **k):
            tried.append((mount.LINK_OVERRIDE, mount.mount_settings().get("indi_address")))

        def stop(self):
            pass
    monkeypatch.setattr(mount, "Mount", Scope)
    monkeypatch.setattr(config, "hardware", lambda: {"mount": {"link": "eqdir"}})
    for argv, first in ((["indimount.py", "serve"], ("indi", "127.0.0.1:7631")), (["something", "else"], ("eqdir", None))):
        mark.write_text(json.dumps({"pid": os.getpid(), "port": 7631, "argv": argv}))
        tried.clear()
        mount.stop_by_any_link(say=lambda *a: None)
        assert tried == [first]
