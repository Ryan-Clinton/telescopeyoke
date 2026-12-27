"""A sweep whose camera drops off the Wi-Fi: every picture is still taken, each from its right place."""
import argparse

import numpy as np
from PIL import Image

import reolink
import skysweep


class Cam:
    pan = tilt = calls = 0
    drops = ()

    def _tick(self):
        Cam.calls += 1
        if Cam.calls in Cam.drops:
            raise TimeoutError("timed out")

    def lights(self):
        return {"spotlight": 0, "ir": "Off"}

    def _call(self, *_):
        pass

    logout = _call

    def move(self, op, secs, speed=32):
        step = {"Left": (-secs, 0), "Right": (secs, 0), "Up": (0, secs), "Down": (0, -secs)}.get(op, (0, 0))
        try:
            self._tick()
        except TimeoutError:
            step = tuple(100 * s for s in step)         # the Stop was lost: it ran to its end
            raise
        finally:
            Cam.pan, Cam.tilt = min(max(Cam.pan + step[0], 0), 3), min(max(Cam.tilt + step[1], 0), 2)

    def snap(self, path):
        self._tick()
        Image.fromarray(np.full((120, 160), 20 + 50 * round(Cam.pan) + 15 * round(Cam.tilt), np.uint8)).save(path, "JPEG")


def views(folder, monkeypatch, drops):
    monkeypatch.setattr(reolink, "Camera", Cam)
    monkeypatch.setattr(reolink, "PTZ_LOCK", folder.parent / "steer.lock")
    monkeypatch.setattr(skysweep.time, "sleep", lambda s: None)
    monkeypatch.setattr(skysweep, "shift", lambda a, b: None)      # flat pictures: their grey says which view
    Cam.pan = Cam.tilt = Cam.calls = 0
    Cam.drops = drops
    folder.mkdir()
    skysweep.sweep(argparse.Namespace(pan_step=1, tilt_step=1, speed=32, settle=0, max_rows=6, max_cols=16, flip=False,
                                      prefix=""), folder)
    return {p.name: round(float(np.asarray(Image.open(p)).mean())) for p in folder.glob("*.jpg")}


def test_a_dropped_link_loses_no_picture_and_misplaces_none(tmp_path, monkeypatch):
    whole = views(tmp_path / "whole", monkeypatch, ())
    assert len(whole) == 12
    for n in range(1, 40):
        assert views(tmp_path / f"drop{n}", monkeypatch, (n,)) == whole, n
    assert views(tmp_path / "many", monkeypatch, (4, 5, 6, 15, 30, 31, 32, 33, 50)) == whole


def test_a_sweep_that_stopped_goes_on_from_its_last_picture(tmp_path, monkeypatch):
    whole = views(tmp_path / "whole", monkeypatch, ())
    folder = tmp_path / "half"
    views(folder, monkeypatch, ())
    for name in [n for n in whole if n >= "r1c02"]:
        (folder / name).unlink()
    monkeypatch.setattr(type(folder), "mkdir", lambda *a, **k: None)
    assert views(folder, monkeypatch, ()) == whole


def test_moving_cloud_at_the_travels_end_is_still_the_same_view(tmp_path, monkeypatch):
    for name, level in (("a", 100), ("b", 104)):
        Image.fromarray(np.full((120, 160), level, np.uint8)).save(tmp_path / name, "JPEG")
    for moved, same in (((0.0, 0.01), True), ((0.42, -0.1), False), (None, False)):
        monkeypatch.setattr(skysweep, "shift", lambda a, b, moved=moved: moved)
        assert skysweep.same_view(tmp_path / "a", tmp_path / "b") is same
