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

    def flat(band, seconds, offset=80):
        fits.writeto(tmp_path / f"flat-183m-{band}-v1.fits", np.zeros((2, 2)), fits.Header(
            {"FILTER": band, "EXPTIME": seconds, "GAIN": 1500, "OFFSET": offset, "READSPD": 3, "SET-TEMP": -5.0}))
    return flat


def ask(*bands):
    args = argparse.Namespace(for_flats=list(bands), gain=800, exposure=[2.0])
    settings = {"offset": 50, "tec_target": 0, "readout_speed": 3, "fan": "on"}
    calibrate.like_flats(args, settings)
    return args, settings


def test_the_darks_match_the_flats(library):
    library("L", 0.788481250734689)
    library("R", 3.6813582311893995)
    args, settings = ask("L", "R")
    assert args.exposure == [0.788481250734689, 3.6813582311893995] and args.gain == 1500
    assert settings == {"offset": 80, "tec_target": -5.0, "readout_speed": 3, "fan": "on"}


def test_flats_of_two_settings_or_none_are_refused(library):
    library("L", 0.8)
    library("R", 3.7, offset=50)
    with pytest.raises(interface.Refusal, match="do not share"):
        ask("L", "R")
    with pytest.raises(interface.Refusal, match="No flat in Ha"):
        ask("Ha")
