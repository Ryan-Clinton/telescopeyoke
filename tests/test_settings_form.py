"""The Settings screen on a fresh install: what it shows can be sent back, and a location saved (31 December 2026: it refused its own rows, so nothing could be)."""
import contextlib
import tomllib
import types

import pytest

import config
import console


def test_a_fresh_install_saves_its_location(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FILE", tmp_path / "config.toml")
    window = types.SimpleNamespace(jobs=console.Jobs(demo=False, mode="app"), reader=types.SimpleNamespace(lock=contextlib.nullcontext(), kept={}))
    got = console.Handler.save_settings(window, {"values": {"site.latitude": "54.86", "site.longitude": "-6.28", "stream.owner": ""}})
    site = tomllib.loads(config.FILE.read_text())["site"]
    assert (site["latitude"], site["longitude"]) == (54.86, -6.28) and got["saved"] == 2


def test_a_cameras_own_table_is_saved_by_its_dotted_name(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FILE", tmp_path / "config.toml")
    window = types.SimpleNamespace(jobs=console.Jobs(demo=False, mode="app"), reader=types.SimpleNamespace(lock=contextlib.nullcontext(), kept={}))
    console.Handler.save_settings(window, {"values": {"cameras.183m.tec_target": "-5"}})
    assert tomllib.loads(config.FILE.read_text())["cameras"]["183m"]["tec_target"] == -5


def test_a_setting_nothing_could_start_with_is_never_written(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "FILE", tmp_path / "config.toml")
    config.save({("site", "latitude"): 54.86})
    before = config.FILE.read_text()
    with pytest.raises(ValueError, match="left alone.*no camera profile"):
        config.save({("imaging", "camera"): "183m"})
    assert config.FILE.read_text() == before
    config.save({("cameras.183m", "model"): "183M", ("imaging", "camera"): "183m"})      # with its table, it is
    assert config._merged(config._read(config.FILE))["camera"]["name"] == "183m"


def test_a_camera_is_matched_by_its_model_whatever_is_put_round_it():
    cfg = {"cameras": {"183c": {}, "mine": {"model": "Altair AA183MPROTEC"}}}
    assert config.match_camera("TP AA183MPROTEC", cfg=cfg) == config.match_camera("AA183MPROTEC", cfg=cfg) == "mine"
    assert config.match_camera("Hypercam 183C", cfg=cfg) == "183c" and config.match_camera("GPCAM", cfg=cfg) is None


def test_the_usual_filter_names_are_read_as_the_ones_used_here():
    import sxwheel
    assert [config.filter_name(n) for n in ("Lum", "red", "H-alpha", "S2", "O-III", "ha", "V", "Clear")] == ["L", "R", "Ha", "SII", "OIII", "Ha", "V", "Clear"]
    cfg = config._merged({"filterwheel": {"filters": "Lum,Red,Green,Blue,H-alpha,,O3", "sets": "Lum,Red;H-alpha,O3"}})
    assert sxwheel.names(cfg) == ["L", "R", "G", "B", "Ha", "", "OIII"] and cfg["filterwheel"]["sets"] == "L,R;Ha,OIII"
    assert sxwheel.Wheel.position(None, "Lum", 7, sxwheel.names(cfg)) == sxwheel.Wheel.position(None, "L", 7, ["Lum"]) == 1
