"""stitch.py's choice of sessions and its crop; the joining is Siril's."""
import numpy as np
from astropy.io import fits

import config
import stitch


def test_largest_shared_rectangle():
    a, b = np.zeros((80, 160), bool), np.ones((80, 160), bool)
    a[16:64, 24:120] = a[40:80, :40] = True
    assert stitch.box([a, b]) == (16, 24, 48, 96)
    b[:, 80:] = False
    assert stitch.box([a, b]) == (16, 24, 48, 56)
    # A smaller rectangle that holds a panel's middle comes before a larger one that does not.
    assert stitch.box([a, b], points=[(10, 60)]) == (40, 0, 24, 80)


def test_a_small_gap_is_spanned_and_a_large_one_is_not():
    mask = np.ones((200, 200), bool)
    mask[:, :8] = mask[100:104, 100:104] = mask[20:60, 20:60] = False
    spanned = stitch.spanned(mask)
    assert spanned[100:104, 100:104].all() and not spanned[20:60, 20:60].any() and not spanned[:, :8].any()


def test_sessions_used_and_left_out(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)

    def session(stamp, **cards):
        folder = tmp_path / "frames" / "M33" / stamp
        folder.mkdir(parents=True)
        fits.writeto(folder / "final.fits", np.zeros((3, 4, 4), np.float32), fits.Header(cards))
        if "FILTER" not in cards:
            fits.writeto(folder / "light-0001.fits", np.zeros((4, 4), np.uint16), fits.Header({"BAYERPAT": "RGGB"}))
        return folder

    session("20261102-000000", EXPTIME=704.0, NFRAMES=44)
    session("20261104-000000", EXPTIME=2208.0, NFRAMES=138)
    session("20261105-000000", EXPTIME=2016.0, FILTER="L", TY_CALIB=False)
    session("20261106-000000", EXPTIME=3720.0, FILTER="L", TY_CALIB=True)
    session("20261106-120000", EXPTIME=3720.0, FILTER="L", INSTRUME="183m")
    (session("20261106-180000", EXPTIME=900.0) / "light-0001.fits").unlink()      # three identical planes: mono
    session("20261107-000000", EXPTIME=32.0)
    session("20261108-000000", EXPTIME=900.0, FILTER="R", TY_CALIB=True)
    (session("20261110-000000", EXPTIME=1440.0) / "restack.json").write_text('{"summary": {"median_residual_px": 7.1}}')
    (session("20261109-000000", EXPTIME=900.0) / "not-for-pictures").write_text("moisture patch")
    used, left = stitch.choose("M33", say=lambda _: None)
    assert [(u["session"], u["band"], u["frames"]) for u in used] == [
        ("M33/20261102-000000", "OSC", 44), ("M33/20261104-000000", "OSC", 138), ("M33/20261106-000000", "L", 1)]
    assert [u["calibration"] for u in used] == ["not recorded", "not recorded", "full"]
    why = {item["session"][4:12]: item["why"] for item in left}
    assert set(why) == {"20261105", "20261106", "20261107", "20261108", "20261109", "20261110"}
    assert "calibration" in why["20261106"] and why["20261109"] == "moisture patch"


def test_what_a_picture_covers():
    header = fits.Header({"CTYPE1": "RA---TAN", "CTYPE2": "DEC--TAN", "CRVAL1": 10.68, "CRVAL2": 41.27, "CRPIX1": 50,
                          "CRPIX2": 50, "CDELT1": -0.01, "CDELT2": 0.01})
    places = {"M31": [10.68, 41.27], "M31-P1": [9.12, 40.71]}
    assert stitch.covered(header, np.ones((100, 100), bool), places) == ["M31"]
    unseen = np.ones((100, 100), bool)
    unseen[45:55, 45:55] = False
    assert stitch.covered(header, unseen, places) == []


def test_a_picture_kept_back_leaves_the_other_whole(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(stitch, "fields", lambda name: ["M31-P1", "M31"])
    monkeypatch.setattr(stitch.records, "write", lambda path, record, **_: path.write_text(stitch.json.dumps(record)))
    for made in ("mosaics", "web", "work"):
        (tmp_path / made).mkdir()
    used = [{"session": f"M31/{band}", "band": band, "minutes": 10.0, "frames": 40, "calibration": "full", "made": 1.0}
            for band in ("OSC", "L")]

    def join(when, lrgb):
        monkeypatch.setattr(stitch.time, "time", lambda: when)
        for kind, covers in (("OSC", ["M31-P1", "M31"]), ("LRGB", lrgb)):
            (tmp_path / "work" / f"picture-{kind}.jpg").write_text(f"{kind} {when}")
            (tmp_path / "work" / f"covers-{kind}.json").write_text(stitch.json.dumps({"covers": covers, "uncovered_px": 0}))
            (tmp_path / "work" / f"finish-{kind}.ssf").write_text("")
        for band in ("OSC", "L"):
            fits.writeto(tmp_path / "work" / f"{band}.fits", np.ones((4, 4)), overwrite=True)
        return stitch.publish("M31", tmp_path / "work", used, [], [], say=lambda _: None)

    assert join(100, ["M31-P1", "M31"])["published"] == {"OSC": 100, "LRGB": 100}
    second = join(200, ["M31"])
    assert second["published"] == {"OSC": 200, "LRGB": 100} and set(second["kept_back"]) == {"LRGB"}
    web, linear = tmp_path / "web", {b: fits.getheader(tmp_path / "mosaics" / f"M31-{b}.fits") for b in ("OSC", "L")}
    assert (web / "M31-mosaic-OSC.jpg").read_text() == "OSC 200" and (web / "M31-mosaic-LRGB.jpg").read_text() == "LRGB 100"
    assert (linear["OSC"]["TY_JOIN"], linear["L"]["TY_JOIN"]) == (200, 100)
    assert (linear["OSC"]["STACKCNT"], linear["OSC"]["LIVETIME"]) == (40, 600)


def test_join_waits_for_the_patrols_stacks_and_the_join_before(monkeypatch):
    import jobs
    seen = {}
    monkeypatch.setattr(jobs, "look_all", lambda: [{"id": "old", "name": "stitch-M33", "phase": "running"},
                                                  {"id": "gone", "name": "stitch-M33", "phase": "done"},
                                                  {"id": "other", "name": "stitch-M31", "phase": "running"}])
    monkeypatch.setattr(jobs, "launch", lambda name, command, **kw: seen.update(kw, name=name) or "new")
    assert stitch.later("M33", ["finish"]) == "new"
    assert seen["after"] == ["finish:ended", "old:ended"]


def test_a_released_patrol_hands_on_its_pictures_job(tmp_path, monkeypatch):
    import jobs
    import patrol
    monkeypatch.setattr(config, "DEMO", False)
    monkeypatch.setattr(jobs, "launch", lambda name, command, **kw: f"id-{name}")
    begun = []
    patrol.finish_later(tmp_path / "M33" / "20261220-200000", say=lambda _: None, begun=begun)
    assert begun == ["id-finish-M33"]
