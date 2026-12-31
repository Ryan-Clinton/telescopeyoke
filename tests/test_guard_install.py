"""The guard goes in on the telescope's own install, its data in the checkout or apart, and nowhere else."""

import subprocess

import pytest

import config
import schedule
from interface import Refusal


def install(monkeypatch, tmp_path, data, home):
    asked = []
    monkeypatch.setattr(config, "ROOT", tmp_path / "checkout")
    monkeypatch.setattr(config, "HOME", home)
    monkeypatch.setattr(config, "DATA", data)
    monkeypatch.setattr(schedule.sys, "platform", "win32")
    schedule.install(say=lambda *_: None, run=lambda words, **_: asked.append(words) or subprocess.CompletedProcess(words, 0, "", ""))
    return asked


def test_a_fresh_install_with_its_data_apart_gets_its_guard(monkeypatch, tmp_path):
    apart = tmp_path / "data"
    assert install(monkeypatch, tmp_path, apart, apart)[0][1] == "/Create"


def test_an_install_with_its_data_in_the_checkout_does_too(monkeypatch, tmp_path):
    here = tmp_path / "checkout"
    assert install(monkeypatch, tmp_path, here, here)[0][1] == "/Create"


def test_the_demo_a_named_rig_and_ty_data_are_still_refused(monkeypatch, tmp_path):
    with pytest.raises(Refusal, match="own checkout"):
        install(monkeypatch, tmp_path, tmp_path / "checkout" / "demo", tmp_path / "checkout")
