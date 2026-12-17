"""A pointing error measured through one backend is never used through the other."""
import json

import mount


def test_other_backends_sides_are_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(mount, "POINTING_FILE", tmp_path / "pointing.json")
    monkeypatch.setattr(mount, "CLOCK_FILE", tmp_path / "clock.json")
    (tmp_path / "clock.json").write_text(json.dumps({"saved": 0, "offset_deg": 0}))
    link = {"link": "eqdir"}
    monkeypatch.setattr(mount, "mount_settings", lambda: dict(link))
    mount.save_pointing_error([1.0, 2.0], west=True)
    mount.save_pointing_error([3.0, 4.0], west=False)
    link["link"] = "indi"
    assert mount.load_pointing_error(west=True) == [0.0, 0.0]
    mount.save_pointing_error([5.0, 6.0], west=False)      # east measured through EQMod
    assert mount.load_pointing_error(west=False) == [5.0, 6.0]
    assert not mount.pointing_measured(west=True)            # the native west side is gone
    assert mount.load_pointing_error(west=True) == [5.0, -6.0]   # borrowed from EQMod's east only
