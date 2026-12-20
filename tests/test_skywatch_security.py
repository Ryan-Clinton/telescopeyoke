"""The security camera looks at the sky during the watch, then goes back."""
import pytest

import config
import readiness
import reolink
import skywatch


class Pretend:
    views = [{"id": 4, "name": "telescope"}, {"id": 5, "name": "sky"}]
    went = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def presets(self):
        return self.views

    def preset_goto(self, number):
        self.went.append(number)

    def snap(self, path):
        path.write_bytes(b"jpg")


@pytest.fixture
def cam(monkeypatch, tmp_path):
    monkeypatch.setattr(Pretend, "went", [])
    monkeypatch.setattr(reolink, "Camera", Pretend)
    monkeypatch.setattr(readiness, "check_streams", lambda ok: {"state": "unknown"})
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(skywatch.time, "sleep", lambda s: None)
    return Pretend


def test_to_the_sky_and_back_even_when_stopped(cam, tmp_path):
    with pytest.raises(SystemExit):
        with skywatch.SkyCamera() as sky:
            sky.look()
            sky.look()              # not due yet
            skywatch._stopped(15, None)
    assert cam.went == [5, 4]
    assert len(list((tmp_path / "gearcam" / "sky").iterdir())) == 1


def test_left_alone_on_air_or_without_the_framings(cam, monkeypatch):
    monkeypatch.setattr(cam, "views", [{"id": 4, "name": "telescope"}])
    with skywatch.SkyCamera() as sky:
        sky.look()
    monkeypatch.setattr(cam, "views", Pretend.views + [{"id": 5, "name": "sky"}])
    monkeypatch.setattr(readiness, "check_streams", lambda ok: {"state": "ok"})
    with skywatch.SkyCamera():
        pass
    assert cam.went == []


def test_camera_off_does_not_stop_the_watch(cam, monkeypatch):
    def off():
        raise SystemExit("the Reolink is not there")
    monkeypatch.setattr(reolink, "Camera", off)
    with skywatch.SkyCamera() as sky:
        sky.look()
