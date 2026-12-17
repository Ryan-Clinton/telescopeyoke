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


def test_upwind_words_follow_the_edge():
    low = lambda ident, bearing: {"name": ident, "id": ident, "km": 45, "from": "", "bearing": bearing,  # noqa: E731
                                  "covers": ["BKN"], "wind_from": 190, "wind_kt": 10}
    near = [low("BELFAST", 180), low("DERRY", 270)]
    assert "BELFAST 45 km  by its surface wind" in clouds.together("cloud", near)
    words = clouds.together("cloud", near, band={"axis": 160, "clear_side": 250})
    assert "upwind at DERRY 45 km  across" in words and "region at BELFAST" in words


def test_the_edge_s_own_movement():
    """An edge 60 km W coming 10 km each 10 minutes reads 60 km/h from the W."""
    v = _V()
    ys, xs = np.mgrid[0:v.height, 0:v.width]
    east = (xs - v.x) * v.kx
    masks = [(east < -(60 - 10 * k), v) for k in range(clouds.PICTURES)]
    move = clouds._edge_move(masks, {"clear_side": 270})
    assert move and abs(move[0] - 60) < 3 and abs(move[1]) < 1
    assert clouds._edge_move(masks[::-1], {"clear_side": 270}) is None          # going away


def test_night_microphysics_colours(tmp_path, monkeypatch):
    """Dark red (thick high), dark blue (thin cirrus) and black are high
    cloud; lilac clear sea and aqua low cloud are not."""
    import datetime as dt
    from PIL import Image
    colours = [(68, 2, 33), (40, 20, 120), (0, 0, 0), (120, 60, 165), (60, 200, 200)]
    rgb = np.zeros((20, 100, 3), np.uint8)
    for k, c in enumerate(colours):
        rgb[:, 20 * k:20 * k + 20] = c
    rgb[0, 0] = (1, 1, 1)                     # not an empty picture
    monkeypatch.setattr(clouds, "SAT_KEPT", tmp_path)
    monkeypatch.setattr(clouds, "_layer", lambda *a, **k: Image.fromarray(rgb))

    class V:
        box = (54.0, -7.0, 55.0, -6.0)
        width, height = 100, 20
    cold, thin = clouds.microphysics(V(), dt.datetime(2026, 12, 17, 23, 0, tzinfo=dt.timezone.utc), thin=True)
    assert [bool(cold[10, 20 * k + 10] | thin[10, 20 * k + 10]) for k in range(5)] == [True, True, True, False, False]
    assert [bool(cold[10, 20 * k + 10]) for k in range(5)] == [True, False, True, False, False]   # only cold changes a call
    assert clouds.microphysics(V(), dt.datetime(2026, 12, 17, 12, 0, tzinfo=dt.timezone.utc)) is None
