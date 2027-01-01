"""A planet is imaged only where the mount does not say it points somewhere else."""
import mount
import planet


def test_what_is_in_view_is_not_kept_as_a_planet_elsewhere(monkeypatch):
    monkeypatch.setattr(mount, "find_target", lambda name: {"ra": 120.0, "dec": 20.0})
    assert planet.elsewhere("Jupiter", {"ra_hours": 8.02, "dec_deg": 20.1}) is None
    assert 50 < planet.elsewhere("Jupiter", {"ra_hours": 3.8, "dec_deg": 24.1}) < 65
    assert planet.elsewhere("Jupiter", {"state": "unknown"}) is None        # no figures to compare


def test_a_telescope_whose_mount_does_not_answer_is_pointed_by_hand(monkeypatch):
    import schedule
    monkeypatch.setattr(schedule, "mount_state", lambda: None)
    assert planet.elsewhere("Jupiter") is None
