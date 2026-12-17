"""A cloud band clears when its edge passes, and the edge moves across the
band: the airport upwind is the one across it, not along it (17 December 2026)."""
import math
import time

import numpy as np

import clouds


class _V:
    """A 300 x 300 km map at 2 km a pixel, the site in the middle."""
    width = height = 150
    x = y = 75
    kx = ky = 2.0


def _mask(axis_deg, half_width_km):
    """Clear everywhere but a band through the site along `axis_deg`."""
    v = _V()
    ys, xs = np.mgrid[0:v.height, 0:v.width]
    east, north = (xs - v.x) * v.kx, (v.y - ys) * v.ky
    r = math.radians(axis_deg)
    across = east * math.cos(r) - north * math.sin(r)
    return np.abs(across) > half_width_km


def _wind(from_deg, kmh):
    r = math.radians(from_deg)
    return -kmh * math.sin(r), -kmh * math.cos(r)


def _airport(ident, bearing, km):
    return {"id": ident, "name": ident, "km": km, "bearing": bearing, "from": "", "says": "", "age_min": 0,
            "covers": None}


def test_band_picks_the_airport_across_it():
    band = clouds._band(_mask(20, 30), _V())
    assert band and abs(band["axis"] - 20) <= 3
    edge = clouds._across(band, _wind(225, 70))
    assert abs(math.hypot(*edge) - 70 * math.sin(math.radians(25))) < 3      # about 30, not 70
    found = [_airport("BELFAST", 180, 50), _airport("DERRY", 270, 42)]
    ups = clouds._airports_upwind(found, edge)
    assert [u["id"] for u in ups] == ["DERRY"]
    along = 42 * math.cos(math.radians(270 - 290))
    assert abs(ups[0]["reaches"] - time.time() - along / math.hypot(*edge) * 3600) < 120
    assert "NNE-SSW" in clouds._band_words(band, edge)


def test_a_lump_keeps_the_wind():
    v = _V()
    ys, xs = np.mgrid[0:v.height, 0:v.width]
    lump = np.hypot((xs - v.x) * v.kx, (ys - v.y) * v.ky) > 60
    assert clouds._band(lump, v) is None
    assert clouds._across(None, _wind(225, 70)) == _wind(225, 70)
    ups = clouds._airports_upwind([_airport("BELFAST", 180, 50), _airport("DERRY", 270, 42)], _wind(225, 70))
    assert {u["id"] for u in ups} == {"BELFAST", "DERRY"}


def test_an_edge_on_wide_cloud_is_a_band():
    """Cloud over all the map east of a NNE-SSW edge 40 km W: no band by
    its shape, but its edge facing the site runs NNE-SSW."""
    v = _V()
    ys, xs = np.mgrid[0:v.height, 0:v.width]
    east, north = (xs - v.x) * v.kx, (v.y - ys) * v.ky
    r = math.radians(20)
    clear = east * math.cos(r) - north * math.sin(r) < -40
    assert clouds._band(clear, v) is None
    edge = clouds._edge(clear, v)
    assert edge and abs(edge["axis"] - 20) <= 3 and abs(edge["km"] - 40) <= 5
    ups = clouds._airports_upwind([_airport("BELFAST", 180, 50), _airport("DERRY", 270, 42)],
                                  clouds._across(edge, _wind(225, 70)))
    assert [u["id"] for u in ups] == ["DERRY"]
