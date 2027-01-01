"""A frame back too soon, and a camera's clock that runs slow, are said for what they are (the 183C on Windows, 1 January 2027)."""
import altair
import camera_test


def test_a_frame_back_too_soon_names_the_readout_that_keeps_them():
    assert altair.came_early([], 2) == ""
    assert "after 1.5 s" in altair.came_early([1.5], 2) and "readout_speed = 0" in altair.came_early([1.5], 2)
    assert "readout_speed" not in altair.came_early([1.5], 0)       # at the slowest already


def test_a_clock_that_runs_slow_is_not_called_right():
    def said(pairs):
        return camera_test.timing_fit([{"asked_s": a, "cycle_s": c} for a, c in pairs])["verdict"]
    assert "more than it should" in said([(1, 1.78), (2, 3.05), (5, 6.87), (10, 13.20), (15, 19.55)])      # as measured
    assert "as it should" in said([(1, 1.6), (5, 5.6), (15, 15.6)])
    assert "or less" in said([(1, 0.9), (5, 3.5), (15, 9.9)])
