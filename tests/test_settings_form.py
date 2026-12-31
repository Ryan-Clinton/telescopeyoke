"""The Settings screen on a fresh install: what it shows can be sent back, and a location saved (31 December 2026: it refused its own rows, so nothing could be)."""
import contextlib
import tomllib
import types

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
