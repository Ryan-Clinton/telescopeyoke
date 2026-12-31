"""What onboarding finds and keeps: an Ekos profile read from KStars's own
file, whose sample telescope is never taken for the person's; and their
answers kept for the next session."""
import os
import sqlite3
import subprocess
import sys
import types
from contextlib import closing

import pytest

import config
import doctor
import host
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


def test_an_unreadable_file_is_said(tmp_path):
    bad = tmp_path / "userdb.sqlite"
    bad.write_text("not a database, and long enough to be looked at as one")
    only, = onboard.ekos_profiles([bad])
    assert "could not be read" in only["profile"] and not only["drivers"]


def test_the_place_set_in_kstars(tmp_path):
    never, ours = tmp_path / "never", tmp_path / "ours"
    never.write_text("[Location]\nDST=RU\n\n[View]\nLatitude=1\n")
    assert onboard.ekos_place([tmp_path / "none", never]) is None
    ours.write_text("[Location]\nCityName=Norwich\nLatitude=52.63\nLongitude=1.3\n[View]\nLatitude=1\n")
    assert onboard.ekos_place([never, ours]) == {"name": "Norwich", "latitude": 52.63, "longitude": 1.3}
    ours.write_text("[Location]\nLatitude=here\nLongitude=1.3\n")
    assert onboard.ekos_place([ours]) is None


def test_answers_are_kept_beside_the_confirmations(tmp_path, monkeypatch):
    monkeypatch.setattr(onboard, "RECORD", tmp_path / "onboard.json")
    assert onboard.about() == {"goal": None, "experience": None, "equipment": None}
    onboard.confirm("manual-focuser")
    onboard.tell(goal="planets")
    onboard.tell(experience="ekos")
    onboard.tell(equipment="EQM-35 with its handset")
    assert onboard.about() == {"goal": "planets", "experience": "ekos", "equipment": "EQM-35 with its handset"}
    assert "manual-focuser" in onboard.kept()["confirmed"]
    with pytest.raises(interface.Refusal):
        onboard.tell(goal="everything")


def test_the_demo_says_nothing_of_the_real_kit(monkeypatch):
    monkeypatch.setattr(config, "DEMO", True)
    assert onboard.seen_here() == {"usb": [], "ekos": [], "place": None, "running": []}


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


@pytest.mark.skipif(host.WINDOWS, reason="Windows refuses a second opener by itself")
def test_a_lead_is_asked_nothing_on_a_new_install_or_while_another_program_has_it(monkeypatch):
    """30 December 2026: the example's settings match any FTDI lead, and the check wrote to it: with Ekos
    driving a mount through that lead, its motor board would have been sent the handset's questions."""
    ours, theirs = os.openpty()
    port = os.ttyname(theirs)
    opened = []
    monkeypatch.setitem(sys.modules, "serial", types.SimpleNamespace(
        Serial=lambda *a, **k: opened.append(a) or (_ for _ in ()).throw(OSError("opened"))))
    monkeypatch.setattr(doctor, "find_serial_port", lambda: port)
    monkeypatch.setattr(doctor, "mount_link", lambda: "handset")
    monkeypatch.setattr(doctor, "check_site_for_moves", lambda: (doctor.FAIL, "the example's"))
    assert "not asked" in doctor.check_handset()[1] and doctor.handset_identity() == (None, None, None)
    monkeypatch.setattr(doctor, "check_site_for_moves", lambda: (doctor.OK, "their own"))
    other = subprocess.Popen([sys.executable, "-c", f"f = open({port!r}, 'rb+', buffering=0); print('has it', flush=True); input()"],
                             stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    try:
        other.stdout.readline()
        assert "has the mount's lead open" in doctor.check_handset()[1] and not opened
    finally:
        other.communicate(b"\n")
    doctor.check_handset()
    assert len(opened) == 1         # theirs, and free: asked as before
    os.close(ours)
    os.close(theirs)


def test_a_new_camera_in_the_same_profile_undoes_what_was_said_of_the_old(tmp_path, monkeypatch):
    cam = {"camera": "183c", "pixel_size_um": 2.4, "width": 5440, "height": 3648, "backend": "indi"}
    monkeypatch.setattr(onboard, "RECORD", tmp_path / "onboard.json")
    monkeypatch.setattr(onboard, "camera", lambda cfg=None: dict(cam))
    monkeypatch.setattr(onboard, "sessions", lambda: [(tmp_path, list(config.light_path()), {"train": None, "size": (5440, 3648)})])
    (tmp_path / "final.jpg").touch()
    for step in ("camera", "frame", "first-light", "manual-focuser"):
        onboard.confirm(step)

    def done():
        return {s["step"] for s in onboard.steps(check=False) if s["done"]}
    assert {"camera", "camera frame", "first light"} <= done()
    cam.update(pixel_size_um=3.76, width=3008, height=3008)
    assert not {"camera frame", "first light"} & done()
    assert "manual-focuser" in onboard.kept()["confirmed"]      # the focuser is the same one


def test_a_camera_alone_is_ready_without_a_mount():
    ok, bad = [(doctor.OK, "")], [(doctor.FAIL, "")]
    ready = doctor.ready({"planner": ok, "mount": bad, "camera": ok, "imaging": ok})
    assert ready["camera"] and ready["imaging"] and not ready["mount"] and not ready["goto"]


def test_what_is_said_is_kept_before_the_installer(tmp_path, monkeypatch):
    """30 December 2026: the library that checks records comes with the installer, and an agent cut off during
    the install left the next one nothing of what the person had said."""
    monkeypatch.setattr(onboard, "RECORD", tmp_path / "onboard.json")
    monkeypatch.setitem(sys.modules, "jsonschema", None)
    monkeypatch.setattr(onboard.importlib.util, "find_spec", lambda name: None)
    onboard.tell(goal="planets", equipment="a 130PDS")
    onboard.confirm("manual-focuser")
    assert onboard.about()["equipment"] == "a 130PDS" and "manual-focuser" in onboard.kept()["confirmed"]
