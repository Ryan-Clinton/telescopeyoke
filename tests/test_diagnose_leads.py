"""diagnose.leads: a blank main picture whose background matches the last
good run's points at the pointing, not the optics (8 December 2026)."""
import diagnose


def test_blank_like_last_good_points_at_pointing():
    main = {"median": 357.0, "spread": 9.5, "brightest_above_median": 10.0}
    guide = {"median": 3.0, "spread": 0.3, "brightest_above_median": 0.0}
    good = {"file": "/x/frames-20261207-231345/0000-start.npy", "median": 347.0}
    said = diagnose.leads(main, guide, good)
    assert any("Where the tube points" in s for s in said)
    assert not any("caps" in s for s in said)


def test_blank_unlike_last_good_keeps_the_old_lead():
    main = {"median": 3000.0, "spread": 9.5, "brightest_above_median": 10.0}
    guide = {"median": 3.0, "spread": 0.3, "brightest_above_median": 0.0}
    said = diagnose.leads(main, guide, {"file": "/x/f/0000-start.npy", "median": 347.0})
    assert not any("Where the tube points" in s for s in said)
