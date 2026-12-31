"""camera_setup's Windows driver step, on a made-up SDK zip: nothing is installed."""
import subprocess
import zipfile

import camera_setup


def sdk(path, names):
    with zipfile.ZipFile(path, "w") as z:
        for name in names:
            z.writestr(f"altaircamsdk/win/drivers/usb/{name}", name)
    return path


def test_the_64_bit_driver_is_taken_out_and_windows_asked_once(monkeypatch, tmp_path):
    monkeypatch.setattr(camera_setup, "vendor", lambda: tmp_path / "ven dor")
    ran = []
    zipped = sdk(tmp_path / "a.zip", [f"{bits}/{name}" for bits in ("x64", "x86") for name in camera_setup.DRIVER])
    assert camera_setup.put_driver_in(zipped, lambda words, **k: ran.append(words) or subprocess.CompletedProcess(words, 0))
    assert (tmp_path / "ven dor/driver/altaircam.inf").read_text() == "x64/altaircam.inf"
    assert len(ran) == 1 and "-Verb RunAs" in ran[0][-1] and "ven dor" in ran[0][-1]


def test_a_zip_with_no_driver_starts_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(camera_setup, "vendor", lambda: tmp_path)
    assert not camera_setup.put_driver_in(sdk(tmp_path / "a.zip", ["x86/altaircam.inf"]), lambda *a, **k: 1 / 0)
