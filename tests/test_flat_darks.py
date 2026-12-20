"""calibrate.py dark --for-flats: the flat's own settings, not config.toml's."""
import argparse

import numpy as np
import pytest
from astropy.io import fits

import calibrate
import interface
import keeper
import stacking


@pytest.fixture
def library(monkeypatch, tmp_path):
    monkeypatch.setattr(keeper, "running", lambda: False)
    monkeypatch.setattr(stacking, "library", lambda camera: tmp_path)
    monkeypatch.setattr(stacking, "camera_from", lambda header=None: "183m")
    monkeypatch.setattr(calibrate.config, "hardware", lambda: {"train": {"name": "183m"}})

    def flat(band, seconds, offset=80, train="183m", v=1):
        cards = {"INSTRUME": "183m", "TELESCOP": train, "FILTER": band}
        fits.writeto(tmp_path / f"{stacking.flat_stem(cards)}-v{v}.fits", np.ones((2, 2)), fits.Header(
            {**cards, "XBINNING": 1, "EXPTIME": seconds, "GAIN": 1500, "OFFSET": offset, "READSPD": 3, "SET-TEMP": -5.0}))
    return flat


def dark(folder):
    cards = {"EXPTIME": 0.8, "GAIN": 1500, "OFFSET": 80, "XBINNING": 1, "READSPD": 3, "SET-TEMP": -5.0}
    fits.writeto(folder / f"{stacking.dark_stem(cards)}-v1.fits", np.zeros((2, 2)), fits.Header(cards))


def ask(*bands, frames=None):
    args = argparse.Namespace(for_flats=list(bands), for_frames=frames, gain=800, exposure=[2.0])
    settings = {"offset": 50, "tec_target": 0, "readout_speed": 3, "fan": "on"}
    return calibrate.like_owed(args, settings), args, settings


def test_the_darks_match_the_flats(library):
    library("L", 0.788481250734689)
    library("R", 3.6813582311893995)
    _, args, settings = ask("L", "R")
    assert args.exposure == [0.788481250734689, 3.6813582311893995] and args.gain == 1500
    assert settings == {"offset": 80, "tec_target": -5.0, "readout_speed": 3, "fan": "on"}


def test_flats_of_two_settings_or_none_are_refused(library):
    library("L", 0.8)
    library("R", 3.7, offset=50)
    with pytest.raises(interface.Refusal, match="do not share"):
        ask("L", "R")
    with pytest.raises(interface.Refusal, match="No flat in Ha"):
        ask("Ha")


def test_one_already_kept_is_not_taken_again(library, tmp_path):
    library("L", 0.8)
    dark(tmp_path)
    assert ask("L")[0] is False


def test_the_frames_say_what_they_need(library, tmp_path):
    """Their own dark, and that of the flat the science would use: the one on
    their light path, not the newest file."""
    library("L", 0.8)
    library("L", 9.9, train="other", v=2)
    frames = tmp_path / "session"
    frames.mkdir()
    light = {"INSTRUME": "183m", "TELESCOP": "183m", "FILTER": "L", "EXPTIME": 45.0, "GAIN": 1500, "OFFSET": 80,
             "XBINNING": 1, "READSPD": 3, "SET-TEMP": -5.0}
    for n in range(2):
        fits.writeto(frames / f"{n}.fits", np.zeros((2, 2)), fits.Header(light))
    _, args, _ = ask(frames=[str(frames)])
    assert args.exposure == [45.0, 0.8]


def test_a_frame_read_out_another_way_is_refused(library):
    library("L", 0.8)
    _, args, _ = ask("L")
    good = dict(args.need[0])
    calibrate.as_owed(args, good)
    with pytest.raises(interface.Refusal, match="XBINNING 2"):
        calibrate.as_owed(args, {**good, "XBINNING": 2})
