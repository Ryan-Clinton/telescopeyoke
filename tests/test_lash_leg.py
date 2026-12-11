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


def test_a_missed_picture_leaves_the_loss_unknown_not_zero():
    r = landmark.lash_leg(leg([0, None, 10, 33, 33, 33]), -1, 30.0)
    assert r["lost_arcsec"] is None and r["lost_matched_arcsec"] == 33 + 23


def test_engagement_needs_a_count_and_an_upper_bound():
    assert landmark.lash_leg(leg([0, 0, 0], counts=0.0), -1, 30.0)["engaged_move"] is None
    assert landmark.lash_leg(leg([80, 80, 80]), -1, 30.0)["engaged_move"] is None     # 2.4x its count


def test_engagement_kept_lost_or_never_reached():
    """11 December 2026: catch then let go, and legs that never engage."""
    stable = landmark.lash_leg(leg([0, 0, 10, 33, 33, 33, 33, 33]), -1, 30.0)
    assert stable["engagement"] == "stable" and not stable["lost_is_lower_bound"]
    let_go = landmark.lash_leg(leg([0, 10, 33, 33, 33, 5, 2, 1, 33]), -1, 30.0)
    assert let_go["engagement"] == "unstable" and let_go["engaged_move"] == 3
    never = landmark.lash_leg(leg([0, 12, 20, 27, 15, 5, 1, 1]), -1, 30.0)   # the 02:42 shape
    assert never["engagement"] == "none" and never["lost_is_lower_bound"]
    assert landmark.lash_leg(leg([0, 0, 5]), -1, 30.0)["engagement"] == "short leg"
