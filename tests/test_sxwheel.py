"""The filter wheel's USB: given back to the kernel when INDI has left it with no driver on it."""
import struct
import sys

import pytest

import sxwheel

pytestmark = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux's USB")


def usb(tmp_path, vendor="1278", driver=False):
    device = tmp_path / "sys" / "1-4.3"
    face = device / "1-4.3:1.0"
    face.mkdir(parents=True)
    for name, text in (("idVendor", vendor), ("idProduct", "0920"), ("busnum", "1"), ("devnum", "67")):
        (device / name).write_text(text + "\n")
    (face / "bInterfaceNumber").write_text("00\n")
    if driver:
        (face / "driver").mkdir()
    node = tmp_path / "dev" / "001" / "067"
    node.parent.mkdir(parents=True)
    node.touch()
    asked = []
    given = sxwheel.give_back(tmp_path / "sys", tmp_path / "dev", lambda file, call, what: asked.append((file.name, call, what)),
                              sleep=lambda s: None)
    return given, asked, node


def test_a_wheel_with_no_driver_on_it_is_given_back(tmp_path):
    given, asked, node = usb(tmp_path)
    [(name, *rest)] = asked
    assert given and str(name) == str(node) and rest == [0xC0105512, struct.pack("iiP", 0, 0x5517, 0)]


def test_a_wheel_in_use_is_left_alone(tmp_path):
    assert usb(tmp_path, driver=True)[:2] == (False, [])


def test_another_device_is_left_alone(tmp_path):
    assert usb(tmp_path, vendor="16d0")[:2] == (False, [])


def test_the_wheel_is_opened_once_given_back(monkeypatch):
    """And its hub's port is not tried: that is the camera's too."""
    back = []

    class Hid:
        class device:
            def open(self, vendor, product):
                if not back:
                    raise OSError("open failed")

        @staticmethod
        def enumerate(vendor, product):
            return []
    monkeypatch.setattr(sxwheel, "give_back", lambda hid: back.append(1) or True)
    import usbguard
    monkeypatch.setattr(usbguard, "recover", lambda *a, **k: pytest.fail("the hub's port was tried"))
    assert isinstance(sxwheel.Wheel._device(Hid), Hid.device)
