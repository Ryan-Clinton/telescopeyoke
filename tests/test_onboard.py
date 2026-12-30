"""What onboarding finds and keeps: an Ekos profile read from KStars's own
file, whose sample telescope is never taken for the person's; and their
answers kept for the next session."""
import sqlite3
import sys
from contextlib import closing

import pytest

import config
import doctor
import interface
import newhardware
import onboard


@pytest.fixture
def book(tmp_path):
    path = tmp_path / "userdb.sqlite"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            create table profile (id, name);
            create table driver (id, label, role, profile);
            create table telescope (id, Vendor, Aperture, Model, Type, FocalLength);
            create table opticaltrains (id, profile, name, mount, scope, reducer, focuser, filterwheel, camera);
            insert into profile values (1, 'Simulators'), (2, 'Garden'), (3, 'New');
            insert into driver values (1, 'CCD Simulator', 'CCD', 1), (2, 'ZWO CCD', 'CCD', 2),
                                      (3, 'EQMod Mount', 'Mount', 2), (4, 'ZWO CCD', 'CCD', 3);
            insert into telescope values (1, 'Sample', 50.0, 'Guide', 'Refractor', 300.0),
                                         (2, 'Maker', 80.0, 'ED80', 'Refractor', 600.0);
            insert into opticaltrains values
                (1, 2, 'Primary', 'EQMod Mount', 'Maker ED80 600@F/7.5', 0.85, '--', '--', 'ZWO CCD ASI533MC'),
                (2, 3, 'Primary', '--', 'Sample Guide 300@F/6.0', 1.0, '--', '--', 'ZWO CCD ASI533MC');""")
        db.commit()
    return path


def test_ekos_profiles_and_the_sample_telescope(book, tmp_path):
    before = book.read_bytes()
    garden, new = onboard.ekos_profiles([book, tmp_path / "none.sqlite", book])     # the same one twice is one
    assert garden["profile"] == "Garden"
    train = garden["trains"][0]
    assert (train["aperture_mm"], train["focal_length_mm"], train["reducer"]) == (80, 600, 0.85)
    assert train["focuser"] is None and not train["sample"]
    assert new["trains"][0]["sample"] and new["trains"][0]["focal_length_mm"] is None
    assert book.read_bytes() == before


def test_an_unreadable_file_is_no_profile(tmp_path):
    bad = tmp_path / "userdb.sqlite"
    bad.write_text("not a database, and long enough to be looked at as one")
    assert onboard.ekos_profiles([bad]) == []


def test_answers_are_kept_beside_the_confirmations(tmp_path, monkeypatch):
    monkeypatch.setattr(onboard, "RECORD", tmp_path / "onboard.json")
    assert onboard.about() == {"goal": None, "experience": None}
    onboard.confirm("manual-focuser")
    onboard.tell(goal="planets")
    onboard.tell(experience="ekos")
    assert onboard.about() == {"goal": "planets", "experience": "ekos"}
    assert "manual-focuser" in onboard.kept()["confirmed"]
    with pytest.raises(interface.Refusal):
        onboard.tell(goal="everything")


def test_the_demo_says_nothing_of_the_real_kit(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    assert onboard.seen_here() == {"usb": [], "ekos": []}


def test_the_183m_is_known_by_its_own_number():
    found = newhardware.usb_inventory([{"usb": "16d0:0d8c", "name": "AA183MPROTEC"}], windows=False)
    assert found[0]["support"] == "proven: the Hypercam 183M"


def test_the_checks_run_before_the_installer(monkeypatch):
    """30 December 2026: a new computer has no numpy, and the first command ended in a traceback."""
    monkeypatch.setitem(sys.modules, "numpy", None)
    monkeypatch.delitem(sys.modules, "rain", raising=False)
    status, message = doctor.check_weather()
    assert status == doctor.WARN and "installer" in message


def test_the_sky_is_worked_out_past_the_end_of_the_earth_rotation_table():
    """30 December 2026: on a new Ubuntu 24.04 every GoTo ended in IERSRangeError."""
    import sky
    from astropy.time import Time
    assert abs(sky.Time("2045-01-01").delta_ut1_utc) < 0.9
    assert 0 <= Time("2045-01-01").sidereal_time("apparent", 0).deg < 360


def test_how_the_camera_is_read_is_never_a_question():
    example = {"camera": "183c", "pixel_size_um": 2.4, "backend": "indi"}
    done, _, _ = onboard.settings_step("camera", dict(example, camera="533mc", pixel_size_um=3.76), example, {})
    assert done
    assert not onboard.settings_step("camera", dict(example, camera="533mc"), example, {})[0]
