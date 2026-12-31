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


def test_the_pretend_guide_camera_gives_a_picture_to_look_at(tmp_path, monkeypatch):
    import config
    import guidecam
    import guider
    from PIL import Image
    monkeypatch.setattr(config, "DEMO", True)
    monkeypatch.setattr(guidecam, "FOLDER", tmp_path / "guide")
    monkeypatch.setattr(guider, "CAMERA_LOCK", tmp_path / "lock")
    monkeypatch.setattr(guider, "PID_FILE", tmp_path / "pid.json")
    guidecam.main(["snap", "--exposure", "0.1"])
    assert len(list((tmp_path / "guide").glob("guide-*.fits"))) == 1
    seen = Image.open(tmp_path / "guide" / "latest.jpg")
    assert seen.size == (1280, 960) and seen.getextrema()[1] > 200        # its stars show
