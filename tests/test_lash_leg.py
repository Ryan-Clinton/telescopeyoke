"""A lash leg measured from the motor's counts (7 December 2026)."""
import landmark


def leg(moved, counts=33.0):
    return [{"move": k + 1, "counts_arcsec": -counts, "moved_arcsec": None if m is None else -m}
            for k, m in enumerate(moved)]


def test_dead_zone_partial_engagement_and_wrong_way():
    moved = [0, 0, -20, 0, 5, 10, 15, 33, 33, 33, 33]       # 20" the wrong way, then a soft take-up
    r = landmark.lash_leg(leg(moved), -1, 30.0)
    assert r["dead_moves"] == 4 and r["engaged_move"] == 8
    assert r["wrong_way_arcsec"] == 20.0
    assert r["lost_arcsec"] == 7 * 33 - (0 + 0 - 20 + 0 + 5 + 10 + 15)
    assert r["ratio"] == 1.0


def test_no_slack_and_never_engaging():
    assert landmark.lash_leg(leg([33] * 5), -1, 30.0)["lost_arcsec"] == 0
    never = landmark.lash_leg(leg([0, 2, None, 3]), -1, 30.0)
    assert never["engaged_move"] is None and never["unmatched"] == 1 and never["ratio"] is None
