"""A field shortened to its step's time is then started in it (16 December 2026: M31 and M33 were not, their steps left empty)."""
import pytest

import patrol

SLOW = {"move_s": {"median": 341, "n": 99}}      # the GoTo and solves as measured by 1 January 2027: 5.7 min, against the 2.5 assumed


@pytest.mark.parametrize("costs", [None, SLOW])
@pytest.mark.parametrize("budget", [45, 60, 85])
def test_a_field_shortened_to_its_step_fits_in_it(budget, costs):
    minutes = patrol.field_minutes(200, budget, costs)
    got_ready = 20                                # seconds
    assert patrol.room(60 * budget, got_ready, patrol.visit_minutes(minutes, costs))
    assert minutes > 0.6 * budget                 # and the time is used


def test_a_field_with_time_to_spare_keeps_its_own_minutes():
    assert patrol.field_minutes(30, 85, SLOW) == 30 and patrol.field_minutes(30, None, SLOW) == 30
