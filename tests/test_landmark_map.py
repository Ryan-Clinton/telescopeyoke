"""The landmark's map (8 December 2026): a look is placed by the looks on the
map with its own position withheld, by the strongest match; a blank look is
placed nowhere; positions are kept in scene pixels through the mapping's
rows (RA, Dec), as step and drive read it."""
import numpy as np
import pytest

import landmark


@pytest.fixture
def scene(tmp_path, monkeypatch):
    monkeypatch.setattr(landmark, "LOOKS", tmp_path)
    landmark._FEATURES.clear()
    rng = np.random.default_rng(3)
    big = np.zeros((900, 1400), np.float32)
    for _ in range(400):                      # windows, pipes and edges: blocks of light
        y, x = rng.integers(0, 880), rng.integers(0, 1380)
        big[y:y + rng.integers(4, 30), x:x + rng.integers(4, 30)] += rng.uniform(50, 255)
    led = np.array([700.0, 450.0])            # where the light is in the big scene
    looks = []
    for k, (x0, y0) in enumerate([(300, 200), (420, 230), (520, 300), (380, 120), (600, 250)]):
        f = f"look{k}_q.npz"
        np.savez(tmp_path / f, look=big[y0:y0 + 456, x0:x0 + 680])
        middle = np.array([x0 + 340, y0 + 228])
        looks.append({"file": f, "e": list(led - middle)})
    return big, led, looks


def test_withheld_look_is_placed(scene):
    big, led, looks = scene
    for entry in looks:
        got = landmark.map_locate("x", np.load(landmark.LOOKS / entry["file"])["look"], skip={entry["file"]},
                                  entries=looks)
        assert got is not None
        assert np.hypot(*(got["e"] - np.array(entry["e"]))) < 3


def test_new_look_between_them(scene):
    big, led, looks = scene
    x0, y0 = 460, 260
    got = landmark.map_locate("x", big[y0:y0 + 456, x0:x0 + 680], entries=looks)
    assert np.hypot(*(got["e"] - (led - [x0 + 340, y0 + 228]))) < 3
    assert got["agree"] == got["of"] and got["features"] >= 12


def test_blank_and_foreign_looks_placed_nowhere(scene):
    big, led, looks = scene
    assert landmark.map_locate("x", np.zeros((456, 680), np.float32), entries=looks) is None
    other = np.random.default_rng(9).uniform(0, 255, (456, 680)).astype(np.float32)
    assert landmark.map_locate("x", other, entries=looks) is None


def test_entry_degrees_and_pixels_agree():
    P = np.array([[-202.2, 440.2], [623.2, 404.5]])     # rows RA, Dec (8 December 2026)
    e = landmark.map_entry("f", (10.3, 39.1), (10.0, 39.0), P, "test")["e"]
    assert np.allclose(np.linalg.solve(P.T, e), [0.3, 0.1], atol=1e-3)


class World:
    """A pretend mount and camera over one scene: the picture is the scene
    where the axes point, through the mapping P (rows RA, Dec)."""
    P = np.array([[-202.2, 440.2], [623.2, 404.5]])

    def __init__(self, big, led_q, led_axes, at):
        self.big, self.led_q, self.led_axes = big, np.array(led_q), np.array(led_axes)
        self.ra, self.dec = at
        self.looks = 0

    def axes(self):
        return self.ra, self.dec

    def tracking(self, on):
        pass

    slack, lag = 0.0, 0.0

    def seek(self, axis, mark):
        if axis == landmark.mount.RA:
            self.ra = mark
        else:
            if mark != self.dec:
                self.lag = -self.slack if mark > self.dec else self.slack     # the tube short of the counts
            self.dec = mark

    def pulse(self, axis, rate, seconds, most=None):
        self.seek(axis, (self.ra if axis == landmark.mount.RA else self.dec) + rate * seconds / 3600)

    def watching(self):
        import contextlib
        return contextlib.nullcontext()

    def picture(self):
        self.looks += 1
        d = np.array([self.ra, self.dec + self.lag]) - self.led_axes
        cx, cy = np.round(self.led_q - d @ self.P).astype(int)
        q = np.zeros((456, 680), np.float32)
        y0, x0 = cy - 228, cx - 340
        ys, xs = slice(max(y0, 0), max(min(y0 + 456, self.big.shape[0]), 0)), \
            slice(max(x0, 0), max(min(x0 + 680, self.big.shape[1]), 0))
        q[ys.start - y0:ys.stop - y0, xs.start - x0:xs.stop - x0] = self.big[ys, xs]
        return np.kron(q, np.ones((4, 4), np.float32))


def _world(tmp_path, monkeypatch, kept_P=World.P, extra_light=None, slack=0.0):
    monkeypatch.setattr(landmark, "LOOKS", tmp_path)
    monkeypatch.setattr(landmark, "FOLDER", tmp_path / "landmarks")
    store = {"P": kept_P}
    monkeypatch.setattr(landmark, "axes_px", lambda: store["P"])
    monkeypatch.setattr(landmark, "keep_axes_px", lambda P, how: store.update(P=P))
    monkeypatch.setattr(landmark, "scan_ok", lambda ra, dec, lat: True)
    monkeypatch.setattr(landmark, "_show", lambda q, label: None)
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    landmark._FEATURES.clear()
    rng = np.random.default_rng(5)
    big = np.zeros((2000, 2600), np.float32)
    for _ in range(2500):
        y, x = rng.integers(0, 1980), rng.integers(0, 2580)
        big[y:y + rng.integers(3, 12), x:x + rng.integers(3, 12)] += rng.uniform(20, 60)
    led_q = (1300, 1000)
    big[996:1004, 1296:1304] = 60000.0                      # the LED, alone and bright
    led_axes = (100.0, 40.0)
    monkeypatch.setattr(landmark, "saved", lambda name: {"ra_axis_deg": led_axes[0] - 1.2,   # 1.2° off
                                                         "dec_axis_deg": led_axes[1]})
    world = World(big, led_q, led_axes, (0, 0))
    monkeypatch.setattr(landmark, "exposed", lambda cam, start=2.0: (world.picture(), 2.0, None))
    entries = []                                            # a map from an earlier night round the LED
    for k, (a, b) in enumerate([(0.0, 0.0), (0.5, 0.0), (-0.5, 0.0), (0.0, 0.4), (0.9, 0.3), (1.2, 0.0)]):
        world.ra, world.dec = led_axes[0] + a, led_axes[1] + b
        f = f"map{k}_q.npz"
        np.savez(tmp_path / f, look=landmark.quarter(world.picture()))
        entries.append(landmark.map_entry(f, (world.ra, world.dec), led_axes, World.P, "test"))
    monkeypatch.setattr(landmark, "map_file", lambda name: tmp_path / "map.json")
    (tmp_path / "map.json").write_text(__import__("json").dumps({"looks": entries}))
    if extra_light is not None:                             # another lamp, off the map's part of the scene
        y, x = extra_light
        big[y - 4:y + 4, x - 4:x + 4] = 60000.0
    world.slack = slack
    world.ra, world.dec = led_axes[0] - 1.2, led_axes[1]
    return world, led_axes


def _found(world, led_axes, **k):
    lines = []
    run = landmark.find_light("led", world, None, 52.0, start=(0, 0), focus=False, reach=(3.0, 1.0), lead=0.5, say=lines.append, **k)
    assert run["centred"] and run["verified"], lines
    assert abs(world.ra - led_axes[0]) < 0.3 and abs(world.dec - led_axes[1]) < 0.3
    return lines


def test_find_follows_the_map_to_a_light_out_of_view(tmp_path, monkeypatch):
    lines = _found(*_world(tmp_path, monkeypatch))
    assert any("the map" in ln for ln in lines)


def test_find_with_dec_turned_over_in_the_kept_mapping(tmp_path, monkeypatch):
    wrong = World.P * np.array([[1], [-1]])                 # 8 December 2026: Dec's way had turned over
    lines = _found(*_world(tmp_path, monkeypatch, kept_P=wrong))
    assert any("measured by" in ln for ln in lines)


def test_find_with_no_mapping_kept(tmp_path, monkeypatch):
    _found(*_world(tmp_path, monkeypatch, kept_P=None))


def test_find_passes_over_another_light(tmp_path, monkeypatch):
    world, led_axes = _world(tmp_path, monkeypatch, extra_light=(1528, 1057))   # where the first look sees it
    lines = _found(world, led_axes)
    assert any("not led" in ln for ln in lines)


def test_find_through_dec_slack(tmp_path, monkeypatch):
    _found(*_world(tmp_path, monkeypatch, slack=0.12))


def test_find_stops_on_the_mount_limits(tmp_path, monkeypatch):
    world, led_axes = _world(tmp_path, monkeypatch)

    def refuse(axis, mark):
        raise landmark.interface.Refusal("TARGET_BEYOND_HOUR_ANGLE_LIMIT", "limit")
    world.seek = refuse
    with pytest.raises(landmark.interface.Refusal) as why:
        landmark.find_light("led", world, None, 52.0, start=(0, 0), focus=False, reach=(3.0, 1.0), lead=0.5, say=lambda s: None)
    assert why.value.code_name == "TARGET_BEYOND_HOUR_ANGLE_LIMIT"


def test_find_gives_up_without_changing_anything(tmp_path, monkeypatch):
    monkeypatch.setattr(landmark, "LOOKS", tmp_path)
    monkeypatch.setattr(landmark, "axes_px", lambda: World.P)
    monkeypatch.setattr(landmark, "scan_ok", lambda ra, dec, lat: True)
    monkeypatch.setattr(landmark, "_show", lambda q, label: None)
    monkeypatch.setattr(landmark.time, "sleep", lambda s: None)
    monkeypatch.setattr(landmark, "map_file", lambda name: tmp_path / "none.json")
    monkeypatch.setattr(landmark, "saved", lambda name: {"ra_axis_deg": 10.0, "dec_axis_deg": 40.0})
    world = World(np.zeros((10, 10), np.float32), (0, 0), (50.0, 40.0), (10.0, 40.0))
    monkeypatch.setattr(landmark, "exposed", lambda cam, start=2.0: (world.picture(), 2.0, None))
    with pytest.raises(landmark.interface.Refusal, match="Nothing kept"):
        landmark.find_light("led", world, None, 52.0, start=(0, 0), focus=False, reach=(3.0, 2.0), most=6, say=lambda s: None)
    assert world.looks == 6
