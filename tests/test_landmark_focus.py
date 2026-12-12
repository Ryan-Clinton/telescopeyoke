"""The search's focus keeps track of the focuser: a sharp view is left
alone, a sweep that finds nothing better goes back, a stopped sweep goes
back to where it began, and each place's good focus is kept and reused.
A pretend focuser and camera: the picture is sharp near BEST and blurs
with distance from it (9 December 2026)."""
import sys
import types

import numpy as np
import pytest
from scipy.ndimage import gaussian_filter

import camera
import config
import landmark

BEST = -9600
TEXTURE = np.random.default_rng(1).uniform(1000, 3000, (240, 320))


class Rig:
    def __init__(self, at, stop_after=None):
        self.at, self.moves, self.stop_after = at, 0, stop_after

    def module(self):
        rig = self

        class Motor:
            def move(self, steps):
                rig.at += steps                       # counted, as the Nano confirms each move
                rig.moves += 1
                if rig.stop_after is not None and rig.moves == rig.stop_after:
                    rig.stop_after = None
                    raise KeyboardInterrupt

            def close(self):
                pass
        return types.SimpleNamespace(position=lambda: {"position": rig.at}, out_limit=lambda: None,
                                     Focuser=types.SimpleNamespace(open=lambda full=False: Motor()))

    def frame(self, exposure):
        sigma = 0.3 + abs(self.at - BEST) / 400
        return gaussian_filter(TEXTURE, sigma), {}


@pytest.fixture
def rig(tmp_path, monkeypatch):
    def make(at, stop_after=None):
        r = Rig(at, stop_after)
        monkeypatch.setitem(sys.modules, "focuser", r.module())
        monkeypatch.setattr(config, "DATA", tmp_path)
        monkeypatch.setattr(landmark, "LASH", tmp_path / "lash")
        monkeypatch.setattr(landmark, "_show", lambda q, label: None)
        monkeypatch.setattr(camera, "luminance", lambda m: np.asarray(m, float))
        monkeypatch.setattr(landmark, "exposed", lambda cam, start=0.002, longest=2.0:
                            (np.asarray(r.frame(0)[0], float), 0.1, None))
        (tmp_path / "cache").mkdir(exist_ok=True)
        return r
    return make


def test_sweep_finds_focus(rig):
    r = rig(-6500)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=6000, whole=True, say=lambda s: None)
    assert abs(r.at - BEST) <= 100
    assert r.moves < 30                               # a climb, not the whole span (49 coarse places)


def test_stopped_sweep_goes_back_to_where_it_began(rig):
    r = rig(-6500, stop_after=4)
    with pytest.raises(KeyboardInterrupt):
        landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=6000, whole=True, say=lambda s: None)
    assert r.at == -6500


def test_sweep_that_finds_nothing_better_goes_back(rig):
    r = rig(BEST)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=300, step=100, fine=50, whole=True,
                     say=lambda s: None)
    assert r.at == BEST


def test_good_focus_kept_per_place_and_reused(rig):
    r = rig(BEST)
    landmark.keep_good_focus(80.0, (319.8, 35.6))
    r.at = -15200
    landmark.keep_good_focus(90.0, (321.3, 38.6))
    assert landmark.good_focus_for((319.9, 35.5)) == BEST
    assert landmark.good_focus_for((321.2, 38.5)) == -15200
    r.at = -2000
    cam = types.SimpleNamespace(frame=r.frame)
    assert landmark.focus_to_good(cam, 30.0, (319.8, 35.6), say=lambda s: None)
    assert r.at == BEST


def test_sharp_view_scores_above_blurred(rig):
    r = rig(BEST)
    sharp = landmark.sharpness(landmark.quarter(r.frame(0)[0]), whole=True)
    r.at = BEST + 6000
    blurred = landmark.sharpness(landmark.quarter(r.frame(0)[0]), whole=True)
    assert sharp > landmark.SHARP_ENOUGH > blurred


def test_flat_both_ways_sweeps_wide_instead_of_marching(rig, monkeypatch):
    # Far out, where a step changes nothing: the old climb went one way on
    # a guess (the wrong way here) to the end of the span.
    r = rig(BEST + 2500)
    sharp = Rig.frame

    def frame(self, exposure):
        if abs(self.at - BEST) > 1800:                # a plateau: no slope to follow
            return gaussian_filter(TEXTURE, 6.0), {}
        return sharp(self, exposure)
    monkeypatch.setattr(Rig, "frame", frame)
    said = []
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=3000, whole=True, say=said.append)
    assert any("wide sweep" in s for s in said)
    assert abs(r.at - BEST) <= 100


def test_each_picture_kept_with_its_focuser_place(rig):
    r = rig(-6500)
    out = landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=6000, whole=True, say=lambda s: None)
    kept = sorted(landmark.Path(out["frames"]).glob("*.npz"))
    assert len(kept) == len(out["readings"]) > len(out["scores"])      # a second look never replaces the first
    z = np.load(kept[0])
    assert int(z["position"]) == out["readings"][0]["position"] == -6500 and z["look"].dtype == np.float16


def test_a_pipe_in_a_few_parts_of_an_empty_view_is_found(rig, monkeypatch):
    # 12 December 2026: the pipe filled 4 of the 16 parts and the median of them never moved.
    r = rig(BEST + 900)
    grain = np.random.default_rng(2)

    def frame(self, exposure):
        out = np.full(TEXTURE.shape, 2000.0)
        out[:60, :] = gaussian_filter(TEXTURE, 0.3 + abs(self.at - BEST) / 400)[:60, :]
        return out + grain.normal(0, 60, out.shape), {}
    monkeypatch.setattr(Rig, "frame", frame)
    out = landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=lambda s: None, keep=False)
    assert abs(r.at - BEST) <= 200 and out["confirmed"]


def test_a_light_coming_on_is_noticed_and_measured_again(rig, monkeypatch):
    r = rig(BEST + 900)
    looks = []

    def frame(self, exposure):
        looks.append(self.at)
        contrast = 1.0 if len(looks) > 12 else 0.3    # on part way through the fine pass
        return 2000 + contrast * (gaussian_filter(TEXTURE, 0.3 + abs(self.at - BEST) / 400) - 2000), {}
    monkeypatch.setattr(Rig, "frame", frame)
    said = []
    out = landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=said.append, keep=False)
    assert abs(r.at - BEST) <= 100 and out["confirmed"]


def test_a_scene_that_keeps_changing_is_not_called_confirmed(rig, monkeypatch):
    r = rig(BEST + 300)
    n = [0]

    def frame(self, exposure):
        n[0] += 1
        return 2000 + 1.1 ** n[0] * 0.05 * (gaussian_filter(TEXTURE, 0.3 + abs(self.at - BEST) / 400) - 2000), {}
    monkeypatch.setattr(Rig, "frame", frame)
    said = []
    out = landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=said.append, keep=False)
    assert not out["confirmed"] and any("scene changed" in s for s in said)


@pytest.mark.parametrize("off", [0, 450, 1100])
def test_pictures_stay_within_the_span(rig, off):
    r = rig(BEST + off)
    out = landmark.sharpen(types.SimpleNamespace(frame=r.frame), span=600, whole=True, say=lambda s: None, keep=False)
    assert all(abs(x["position"] - (BEST + off)) <= 600 for x in out["readings"])


# Real scenes. A kept sharpen run (cache/dec-lash/sharpen-frames/STAMP/) is
# replayed exactly: each move is served the picture taken nearest that place.
# Until one exists, a real look from 9 December (the sharpest kept) stands
# in, with the defocus made up: a real scene, a pretend focuser.

REAL = config.ROOT / "cache"


class Replay(Rig):
    def __init__(self, folder, at):
        super().__init__(at)
        self.looks = {int(np.load(f)["position"]): np.load(f)["look"].astype(float) for f in sorted(folder.glob("*.npz"))}

    def frame(self, exposure):
        near = min(self.looks, key=lambda p: abs(p - self.at))
        return np.kron(self.looks[near], np.ones((4, 4))), {}


def _replay_sets():
    # Runs wide enough to say something about the wide sweep: not nudge()'s, a few hundred half-steps.
    def reach(folder):
        places = [int(f.stem.split("_")[-1]) for f in folder.glob("*.npz")]
        return max(places) - min(places) if len(places) >= 5 else 0
    return sorted(p for p in (REAL / "dec-lash" / "sharpen-frames").glob("*") if reach(p) >= 1500)


@pytest.mark.skipif(not _replay_sets(), reason="no sharpen run with its pictures kept yet")
@pytest.mark.parametrize("off", [0, 400, 1500, -2500])
def test_replay_of_kept_runs(rig, monkeypatch, off):
    for folder in _replay_sets()[-3:]:
        looks = {p: landmark.sharpness(look, whole=True) for p, look in Replay(folder, 0).looks.items()}
        best = max(looks, key=looks.get)
        if looks[best] < landmark.SHARP_ENOUGH:
            continue                                  # a run that never saw focus says nothing
        r = rig(best + off)
        rp = Replay(folder, best + off)
        monkeypatch.setitem(sys.modules, "focuser", rp.module())
        landmark.sharpen(types.SimpleNamespace(frame=rp.frame), span=3000, whole=True, say=lambda s: None, keep=False)
        assert abs(rp.at - best) <= 500, (folder.name, off, rp.at, best)
        del r


def _real_look():
    looks = sorted((REAL / "landmark-looks").glob("*_find_q.npz"))[-60:]
    if not looks:
        return None
    best = max((np.load(f)["look"].astype(float) for f in looks), key=lambda q: landmark.sharpness(q, whole=True))
    return best[:120, :160] if landmark.sharpness(best, whole=True) >= landmark.SHARP_ENOUGH else None


SCENE = _real_look()


@pytest.fixture
def real(rig, monkeypatch):
    def make(at, far=None, stop_after=None):
        r = rig(at, stop_after)
        full = np.kron(SCENE, np.ones((4, 4)))

        def frame(self, exposure):
            out = gaussian_filter(full, 0.3 + abs(self.at - BEST) / 400)
            if far is not None:                       # the right quarter further off: a nearer thing in view
                out[:, 3 * out.shape[1] // 4:] = gaussian_filter(full, 0.3 + abs(self.at - far) / 400)[
                    :, 3 * out.shape[1] // 4:]
            return out, {}
        monkeypatch.setattr(Rig, "frame", frame)
        return r
    return make


@pytest.mark.skipif(SCENE is None, reason="no sharp real look kept")
@pytest.mark.parametrize("start", [BEST + 300, BEST - 2000, BEST + 2800])
def test_real_scene_from_near_and_far(real, start):
    r = real(start)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=lambda s: None, keep=False)
    assert abs(r.at - BEST) <= 200


@pytest.mark.skipif(SCENE is None, reason="no sharp real look kept")
def test_real_scene_near_and_far_things_focus_where_most_is(real):
    r = real(BEST + 1200, far=BEST + 2000)
    landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=lambda s: None, keep=False)
    assert abs(r.at - BEST) <= 200


@pytest.mark.skipif(SCENE is None, reason="no sharp real look kept")
def test_real_scene_stopped_part_way(real):
    r = real(BEST + 1500, stop_after=3)
    with pytest.raises(KeyboardInterrupt):
        landmark.sharpen(types.SimpleNamespace(frame=r.frame), whole=True, say=lambda s: None, keep=False)
    assert r.at == BEST + 1500
