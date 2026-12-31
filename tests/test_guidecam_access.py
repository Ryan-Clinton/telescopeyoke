"""A guide camera this user may not open is said to be that (31 December 2026: its library said only E_FAIL)."""
import os

import pytest

import guidecam


@pytest.mark.skipif(os.name != "posix" or os.geteuid() == 0, reason="permissions are not refused to root")
def test_a_guide_camera_shut_to_this_user_is_found(tmp_path):
    usb, dev = tmp_path / "sys", tmp_path / "dev"
    for name, product, num in (("1-2", "0b2a", 4), ("1-3", "0d8c", 9)):
        (usb / name).mkdir(parents=True)
        for f, v in (("idVendor", "16d0"), ("idProduct", product), ("busnum", "1"), ("devnum", str(num))):
            (usb / name / f).write_text(v + "\n")
        (dev / "001").mkdir(parents=True, exist_ok=True)
        (dev / "001" / f"{num:03d}").touch()
    (usb / "1-2:1.0").mkdir()               # an interface: it has no idVendor
    (dev / "001" / "009").chmod(0)          # another camera's is not this one's business
    assert guidecam.shut_out(usb, dev) is None
    (dev / "001" / "004").chmod(0o444)
    assert guidecam.shut_out(usb, dev) == dev / "001" / "004"
    assert guidecam.shut_out(tmp_path / "none", dev) is None
