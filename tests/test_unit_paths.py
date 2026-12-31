"""Every systemd unit TelescopeYoke writes starts scripts that exist (25
December 2026: four installers still named the root's jobs.py, serve.py,
schedule.py and clouds.py after the scripts moved to scripts/, so a fresh
install, or a reinstall, would have written units that start nothing)."""
import re
from pathlib import Path

import config
import schedule
import serve
import stream


def scripts_named(text):
    return [Path(p) for p in re.findall(r"(/\S+\.py)\b", text)]


def test_the_page_and_the_stream_units_start_real_scripts():
    for text in (serve.unit(), stream.unit()):
        named = scripts_named(text)
        assert named and all(p.is_file() for p in named), named


def test_the_guard_and_satellite_units_start_real_scripts(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", config.ROOT)
    monkeypatch.setattr(config, "HOME", config.ROOT)
    schedule.install(say=lambda *a: None, run=lambda *a, **k: None, home=tmp_path)
    units = list((tmp_path / ".config" / "systemd" / "user").glob("*.service"))
    assert units
    for unit in units:
        named = scripts_named(unit.read_text())
        assert named and all(p.is_file() for p in named), (unit.name, named)


def test_the_page_is_capped():
    assert "MemoryMax=" in serve.unit()
