"""The map placing a look SIFT could not (17 December 2026): the pipe look
at 03:10, slightly blurred and banded, is placed by the agreement of the
map's best whole-scene matches; a look the map does not hold is not placed.
Uses this rig's own kept looks, so it is skipped where they are absent."""
from pathlib import Path

import numpy as np
import pytest

import landmark

REAL_CACHE = Path(__file__).resolve().parents[1] / "cache"     # the real install's, only read


@pytest.fixture(autouse=True)
def real_looks(monkeypatch):
    """This rig's own kept looks and map, read where they are (the tests' own
    data folder has none since 22 December 2026); nothing is written there."""
    monkeypatch.setattr(landmark, "LOOKS", REAL_CACHE / "landmark-looks")
    monkeypatch.setattr(landmark, "map_file", lambda name: REAL_CACHE / f"landmark-map-{name}.json")


PIPE = "20261217-031013_0.00_0.00_q.npz"
UNKNOWN = "20261217-032043_0.00_0.00_q.npz"     # past the windowsill: not in the map


def _look(f):
    p = landmark.LOOKS / f
    if not p.exists() or not landmark.map_file("led").exists():
        pytest.skip("this rig's kept looks are not here")
    return np.load(p)["look"].astype(np.float32)


def test_the_pipe_is_placed_where_the_led_was_found():
    got = landmark.map_place("led", _look(PIPE))
    assert got is not None and got["agree"] >= 3
    # the LED was found up and left of the pipe view's middle (11 December's
    # matches put it at about (-540, +110) quarter px)
    assert np.hypot(*(got["e"] - (-540, 110))) < 2 * landmark.TRUST


def test_a_view_the_map_does_not_hold_is_not_placed():
    assert landmark.map_place("led", _look(UNKNOWN)) is None
