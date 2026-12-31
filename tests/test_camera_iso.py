"""A DSLR through INDI's gphoto driver: the gain asked for is its ISO, set and seen to be set."""

import pytest

import camera
from interface import Refusal


class Dslr:
    """INDI's client as far as Camera.iso uses it."""
    def __init__(self, takes=True):
        labels = ["Auto", "100", "320", "800", "1600", "2000", "3200"]
        self.takes = takes
        self.props = {("Nikon", "CCD_ISO"): {"items": {f"ISO{i}": "Off" for i in range(len(labels))},
                                             "meta": {f"ISO{i}": {"label": one} for i, one in enumerate(labels)}}}

    def get(self, device, name, element):
        return self.props[(device, name)]["items"][element]

    def set(self, device, name, **items):
        if self.takes:
            self.props[(device, name)]["items"].update(items)

    def wait(self, test, timeout, what):
        if not test():
            raise camera.IndiError(what)


def nikon(**how):
    cam = object.__new__(camera.Camera)
    cam.name, cam.client = "Nikon", Dslr(**how)
    return cam


def test_the_iso_asked_for_is_set():
    cam = nikon()
    assert cam.iso(2000) == 2000
    assert cam.client.get("Nikon", "CCD_ISO", "ISO5") == "On"


def test_an_iso_it_has_not_got_is_refused_with_the_nearest():
    with pytest.raises(Refusal, match="no ISO 1500; the nearest is 1600"):
        nikon().iso(1500)


def test_a_look_nobody_chose_a_gain_for_takes_the_nearest():
    assert nikon().iso(camera.DEFAULT_GAIN) == 320


def test_a_camera_that_does_not_take_it_is_never_labelled_with_it():
    with pytest.raises(Refusal, match="did not take ISO 2000"):
        nikon(takes=False).iso(2000)
