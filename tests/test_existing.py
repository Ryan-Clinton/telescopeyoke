"""What KStars/Ekos, INDI, N.I.N.A. and PHD2 keep of a person's equipment,
read from their files: two installations never mixed, what was never set
never passed on as set, and a change there noticed here."""
import json
import sqlite3
from contextlib import closing

import pytest

import existing
import onboard


def make(folder, focal=600.0, gain=120, in_use="Garden", place="CityName=Norwich\nLatitude=52.63\nLongitude=1.3\n"):
    folder.mkdir()
    book, settings = folder / "userdb.sqlite", folder / "kstarsrc"
    with closing(sqlite3.connect(book)) as db:
        db.executescript("""
            create table profile (id, name, host, guidertype);
            create table driver (id, label, role, profile);
            create table telescope (id, Vendor, Aperture, Model, Type, FocalLength);
            create table opticaltrains (id, profile, name, mount, scope, reducer, focuser, filterwheel, camera);
            create table opticaltrainsettings (id, opticaltrain, settings);
            create table filter (id, Vendor, Color, Offset, Exposure);
            create table horizons (id, name, label, enabled);
            create table horizon_1 (Az, Alt);
            insert into horizons values (1, 'horizon_1', 'Garden wall', 1);
            insert into horizon_1 values (0, 10), (90, 20);
            insert into profile values (1, 'Simulators', null, 0), (2, 'Garden', 'localhost', 1), (3, 'New', '10.0.0.9', 0);
            insert into driver values (1, 'CCD Simulator', 'CCD', 1), (2, 'ZWO CCD', 'CCD', 2),
                                      (3, 'EQMod Mount', 'Mount', 2), (4, 'ZWO CCD', 'CCD', 3);
            insert into telescope values (1, 'Sample', 50.0, 'Guide', 'Refractor', 300.0);
            insert into filter values (1, 'EFW', 'Lum', 0, 30.0), (2, 'EFW', 'Dual', 40, 120.0), (3, 'Another', 'Red', 0, 1.0);""")
        db.execute("insert into telescope values (2, 'Maker', 80.0, 'ED80', 'Refractor', ?)", [focal])
        db.execute("insert into opticaltrains values (1, 2, 'Primary', 'EQMod Mount', ?, 0.85, '--', 'EFW', 'ZWO CCD ASI533MC')",
                   [f"Maker ED80 {focal:.0f}@F/{focal / 80:.1f}"])
        db.execute("insert into opticaltrains values (2, 3, 'Primary', '--', 'Sample Guide 300@F/6.0', 1.0, '--', '--', 'ZWO CCD ASI533MC')")
        db.execute("insert into opticaltrainsettings values (1, 1, ?)",
                   [json.dumps({"0": {"captureGainN": gain, "captureOffsetN": -500, "cameraTemperatureN": -50}}).encode()])
        db.commit()
    settings.write_text(f"[Ekos]\nprofile={in_use}\n[Location]\n{place}[View]\nLatitude=1\n"
                        "[Scheduler]\nCameraWidth=3008\nCameraHeight=3008\nCameraPixelWidth=3.7599999904632568\n")
    return folder.name, book, settings


def test_a_profile_with_all_it_says(tmp_path):
    (tmp_path / "ZWO CCD ASI533MC_config.xml").write_text(
        "<INDIDriver><newNumberVector device='x' name='CCD_CONTROLS'><oneNumber name='Gain'>\n5\n</oneNumber>"
        "<oneNumber name='Offset'>70</oneNumber></newNumberVector></INDIDriver>")
    here, = existing.kstars([make(tmp_path / "one")], tmp_path)
    garden, new = here["profiles"]      # the simulators' is no one's
    assert (garden["profile"], garden["in_use"], garden["guiding"], garden["elsewhere"]) == ("Garden", True, "PHD2", None)
    assert (new["in_use"], new["elsewhere"]) == (False, "10.0.0.9")
    train, = garden["trains"]
    assert (train["aperture_mm"], train["focal_length_mm"], train["reducer"], train["camera"]) == (80, 600, 0.85, "ZWO CCD ASI533MC")
    # Ekos's own gain first; its offset and temperature were never set, so the driver's, and none.
    assert (train["gain"], train["offset"], train["temperature_c"]) == (120, 70, None)
    assert train["from_indi"] == ["offset"]
    assert [(f["name"], f["focus_offset"]) for f in train["filters"]] == [("Lum", 0), ("Dual", 40)]
    assert new["trains"][0]["sample"] and new["trains"][0]["focal_length_mm"] is None
    assert here["place"] == {"name": "Norwich", "latitude": 52.63, "longitude": 1.3}
    assert here["sensor"] == {"width": 3008, "height": 3008, "pixel_size_um": 3.76}
    assert here["skylines"] == [{"name": "Garden wall", "points": 2, "in_use": True}]


def test_two_installations_are_never_mixed(tmp_path):
    found = {"programs": existing.kstars([make(tmp_path / "flatpak"), make(tmp_path / "package", 400.0, 0, place="DST=EU\n")], tmp_path),
             "guiding": None}
    first, second = found["programs"]
    assert [x["which"] for x in (first, second)] == ["flatpak", "package"]
    assert (first["profiles"][0]["trains"][0]["focal_length_mm"], second["profiles"][0]["trains"][0]["focal_length_mm"]) == (600, 400)
    assert first["place"] and second["place"] is None       # never set there, and not lent by the other
    assert "ask which they use" in " ".join(existing.lines(found))
    assert existing.differences(found, {"focal_length_mm": 750}, {}) == []      # which is theirs is not plain: nothing is said


def test_a_telescope_changed_in_ekos_is_noticed(tmp_path):
    found = {"programs": existing.kstars([make(tmp_path / "one")], tmp_path), "guiding": None}
    camera = {"width": 3008, "height": 3008, "pixel_size_um": 3.76}
    assert existing.differences(found, {"focal_length_mm": 510}, camera) == []
    telescope, sensor = existing.differences(found, {"focal_length_mm": 750}, {**camera, "width": 5440})
    assert "750 mm here" in telescope and "510 mm (Primary)" in telescope and "3008 x 3008" in sensor


@pytest.mark.parametrize("text", ["DST=RU\n", "Latitude=here\nLongitude=1.3\n", "Latitude=95\nLongitude=0\n"])
def test_a_place_never_set_or_unreadable_is_none(tmp_path, text):
    settings = tmp_path / "kstarsrc"
    settings.write_text(f"[Location]\n{text}")
    assert existing.ekos_place(existing._settings(settings)) is None


def test_an_unreadable_file_is_said(tmp_path):
    bad = tmp_path / "bad.sqlite"
    bad.write_bytes(b"not a database, but long enough to be looked at as one" * 20)
    only, = existing.ekos_profiles(bad)
    assert "could not be read" in only["profile"] and only["trains"] == []


NINA = """<Profile xmlns="http://schemas.datacontract.org/2004/07/NINA.Profile"><LastUsed>{used}</LastUsed><Name>{name}</Name>
<AstrometrySettings><Latitude>52.6</Latitude><Longitude>1.3</Longitude></AstrometrySettings>
<CameraSettings><Gain>100</Gain><Id>ASCOM.X</Id><LastDeviceName>ZWO ASI533MM</LastDeviceName><PixelSize>3.76</PixelSize></CameraSettings>
<FilterWheelSettings><FilterWheelFilters xmlns:a="urn:x"><a:FilterInfo><a:_focusOffset>-12</a:_focusOffset><a:_name>Ha</a:_name>
<a:_position>1</a:_position></a:FilterInfo><a:FilterInfo><a:_name>L</a:_name><a:_position>0</a:_position></a:FilterInfo></FilterWheelFilters>
<Id>EFW</Id></FilterWheelSettings><FocuserSettings><Id>No_Device</Id></FocuserSettings>
<PlateSolveSettings><AstrometryAPIKey>secret</AstrometryAPIKey></PlateSolveSettings>
<TelescopeSettings><FocalLength>{focal}</FocalLength><FocalRatio>5</FocalRatio><Id>No_Device</Id><Name>Newt</Name></TelescopeSettings></Profile>"""


def test_nina_the_last_used_first_and_no_key_read(tmp_path):
    (tmp_path / "a.profile").write_text(NINA.format(used="2026-01-01T00:00:00", name="Old", focal="NaN"))
    (tmp_path / "b.profile").write_text(NINA.format(used="2026-12-01T00:00:00", name="Now", focal="750"))
    here, = existing.nina(tmp_path)
    assert [(p["profile"], p["in_use"]) for p in here["profiles"]] == [("Now", True), ("Old", False)]
    train, = here["profiles"][0]["trains"]
    assert (train["camera"], train["mount"], train["aperture_mm"], train["pixel_size_um"], train["offset"]) == ("ZWO ASI533MM", None, 150, 3.76, None)
    assert [f["name"] for f in train["filters"]] == ["L", "Ha"]
    assert here["profiles"][1]["trains"][0]["focal_length_mm"] is None
    assert "secret" not in json.dumps(here)


def test_phd2_from_its_newest_log_that_guided(tmp_path):
    (tmp_path / "PHD2_GuideLog_2026-12-02_200000.txt").write_text("PHD2 version 2.6.14\n")
    (tmp_path / "PHD2_GuideLog_2026-12-01_200000.txt").write_text(
        "Guiding Begins at 2026-12-01 20:10:00\nEquipment Profile = Garden\nPixel scale = 6.45 arc-sec/px, Binning = 1, Focal length = 120 mm\n"
        " Camera = ZWO ASI120MM Mini, gain = 95, pixel size = 3.8 um\nMount = EQMod Mount, connected\n")
    guiding = existing.phd2_guiding([tmp_path])
    assert (guiding["camera"], guiding["focal_length_mm"], guiding["pixel_size_um"], guiding["mount"], guiding["when"]) == (
        "ZWO ASI120MM Mini", 120, 3.8, "EQMod Mount", "2026-12-01")


def test_set_up_passes_it_on(monkeypatch):
    monkeypatch.setattr(existing, "report", lambda: {"programs": [], "guiding": {"when": "2026-12-01", "camera": "A", "focal_length_mm": None, "pixel_size_um": None}})
    data = onboard.report(check=False)
    assert data["kept_elsewhere"] == ["PHD2 last guided on 2026-12-01: A"] and data["differs"] == []


def drawn(tmp_path, *lines):
    book = tmp_path / "drawn.sqlite"
    with closing(sqlite3.connect(book)) as db:
        db.execute("create table horizons (id, name, label, enabled)")
        for n, (label, on, points) in enumerate(lines, 1):
            db.execute("insert into horizons values (?, ?, ?, ?)", (n, f"horizon_{n}", label, on))
            db.execute(f"create table horizon_{n} (Az, Alt)")
            db.executemany(f"insert into horizon_{n} values (?, ?)", points)
        db.commit()
    return book


def test_a_skyline_drawn_in_kstars_can_be_planned_by(tmp_path):
    from tylib.skyline import limit
    # Part of the way round, across north: open past its ends.
    book = drawn(tmp_path, ("Old", 0, [(0, 5), (90, 5)]), ("House", 1, [(300, 10), (350, 30), (20, 30), (40, 10)]))
    name, points = existing.skyline_points(book)
    assert name == "House"
    assert [round(float(v), 1) for v in limit(points, [320, 0, 30, 180, 250])] == [18.0, 30.0, 20.0, 0.0, 0.0]
    assert existing.skyline_points(book, "Old")[0] == "Old"


def test_a_skyline_right_round_is_kept_as_drawn(tmp_path):
    book = drawn(tmp_path, ("Wall", 1, [(az, 12 if az < 90 or az > 200 else 25) for az in range(0, 361, 10)]))
    points = existing.skyline_points(book)[1]
    assert len(points) == 36 and points[0] == {"az": 0.0, "alt": 12.0} and {p["alt"] for p in points} == {12.0, 25.0}


def test_two_skylines_switched_on_are_asked_about(tmp_path):
    with pytest.raises(ValueError, match="House"):
        existing.skyline_points(drawn(tmp_path, ("House", 1, [(0, 5), (90, 5)]), ("Wall", 1, [(0, 5), (90, 5)])))


def test_nina_installed_and_never_opened_is_said_on_windows_alone(tmp_path, monkeypatch):
    there = tmp_path / "N.I.N.A. - Nighttime Imaging 'N' Astronomy"
    there.mkdir()
    (there / "NINA.exe").touch()
    monkeypatch.setattr(existing.host, "WINDOWS", True)
    assert existing.nina_unopened({"programs": []}, tmp_path)
    assert not existing.nina_unopened({"programs": [{"program": "N.I.N.A."}]}, tmp_path)
    monkeypatch.setattr(existing.host, "WINDOWS", False)
    assert not existing.nina_unopened({"programs": []}, tmp_path)
