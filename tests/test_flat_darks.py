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


class Cam:
    """Gives the frames it is told: (cards changed, level)."""
    def __init__(self, *odd):
        self.odd = list(odd)

    def frame(self, seconds):
        cards, level = self.odd.pop(0) if self.odd else ({}, 80)
        return (np.full((64, 64), level, np.uint16),
                {"EXPTIME": seconds, "GAIN": 1500, "OFFSET": 80, "XBINNING": 1, "READSPD": 3, "SET-TEMP": -5.0,
                 "CCD-TEMP": (-5.1, "C"), **cards})


def gathered(cam, like=None, frames=8):
    return calibrate.gather(cam, 0.8, argparse.Namespace(frames=frames), like, say=lambda *a, **k: None)


@pytest.mark.parametrize("odd", [{"OFFSET": 50}, {"CCD-TEMP": -3.0}, {"CCD-TEMP": None}, {"XBINNING": 2}])
def test_one_unfit_frame_part_way_is_left_out(odd):
    frames, header, kept = gathered(Cam(({}, 80), ({}, 80), (odd, 80)))
    assert len(frames) == 8 and kept["NREFUSED"] == 1 and header["OFFSET"] == 80 and kept["TEMPMAX"] == -5.1


def test_settings_that_changed_part_way_make_no_master():
    with pytest.raises(interface.Refusal, match="OFFSET 50, not 80"):
        gathered(Cam(({}, 80), *[({"OFFSET": 50}, 80)] * 20))


def test_light_part_way_is_refused():
    with pytest.raises(interface.Refusal, match="bright"):
        gathered(Cam(({}, 80), ({}, 4000)))


def test_light_is_told_from_the_cameras_own_level_jump():
    """20 December 2026: 180 s darks at 47.8 and 50.7 counts by turns. The whole
    level jumping is the camera (21 November); light is uneven, or far more."""
    even = np.random.default_rng(1).normal(48, 3, (256, 256))
    lit = even + np.linspace(0, 3, 256)         # as faint, from one side
    def off(*frames):
        return calibrate.apart([calibrate.block_means(f) for f in frames])
    assert off(even, even + 2.9, even, even + 2.9, even + 2.9) == []
    assert off(even, even + 2.9, lit, even, even) == [2]
    assert off(even, even, even + 20, even, even) == [2]


def test_a_frame_of_another_size_than_the_dark_owed():
    with pytest.raises(interface.Refusal, match="64x64 pixels, not 128x64"):
        gathered(Cam(), like={"NAXIS1": 128, "NAXIS2": 64})


def test_light_in_one_corner_shows_in_the_evenness():
    dark = np.full((64, 64), 80.0)
    assert calibrate.evenness(dark) == 0
    dark[:16, :16] += 2
    assert calibrate.evenness(dark) == 2


def test_the_report_and_the_science_ask_the_same_matcher(library, tmp_path, monkeypatch):
    """A dark of the right settings and another size: the science refuses it,
    so the index and the jobs report say it is owed."""
    import os
    import jobs
    monkeypatch.setattr(calibrate.config, "DATA", tmp_path)
    folder = tmp_path / "183m" / "calibration"
    folder.mkdir(parents=True)
    monkeypatch.setattr(stacking, "library", lambda camera: folder)
    cards = {"INSTRUME": "183m", "TELESCOP": "183m", "FILTER": "L", "EXPTIME": 0.8, "GAIN": 1500, "OFFSET": 80,
             "XBINNING": 1, "READSPD": 3, "SET-TEMP": -5.0}
    fits.writeto(folder / f"{stacking.flat_stem(cards)}-v1.fits", np.ones((2, 2)), fits.Header(cards))
    fits.writeto(folder / f"{stacking.dark_stem(cards)}-v1.fits", np.ones((4, 4)), fits.Header(cards))
    calibrate.write_index()
    assert "--for-flats L" in jobs.calibration_owed()[0]
    dark = folder / f"{stacking.dark_stem(cards)}-v2.fits"
    fits.writeto(dark, np.ones((2, 2)), fits.Header(cards))
    os.utime(dark, (9e9, 9e9))
    assert "not known" in jobs.calibration_owed()[0]        # out of date is said, not passed over
    os.utime(dark, (1, 1))
    calibrate.write_index()
    assert jobs.calibration_owed() == []
