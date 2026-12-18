"""metoffice.py's replay scoring: one warning is either right or a false
alarm, never both, and the alarm's own 45-minute rule; coverage gaps are
unknown, never dry."""
import numpy as np

import metoffice

T = 1_800_000_000 // 900 * 900


def test_a_false_warning_is_not_credited_with_a_later_shower():
    # 00:05 warns of rain at 00:15; dry to 01:15; a separate shower at 01:30
    wet = {T + 900 * k: k >= 6 for k in range(-4, 10)}
    got = metoffice._score([(T + 300, True)], wet, [T + 5400])
    assert got["false_alarms"] == 1 and got["right"] == 0
    assert got["showers"][0]["lead_min"] is None


def test_a_right_warning_and_its_lead():
    wet = {T + 900 * k: k >= 3 for k in range(-4, 10)}
    got = metoffice._score([(T + 300, True), (T + 1200, True)], wet, [T + 2700])
    assert got["right"] == 2 and got["false_alarms"] == 0 and got["showers"][0]["lead_min"] == 40


def test_the_alarm_rule():
    assert metoffice._warns(0.2, None, T, T) is True                 # rain here now
    assert metoffice._warns(0.0, 45, T + 300, T) is True             # due 40 min after it was had
    assert metoffice._warns(0.0, 60, T + 300, T) is False            # due 55 min after: not yet
    assert metoffice._warns(None, None, T, T) is None                # nothing known


def test_unmeasured_is_unknown_not_dry():
    f = np.zeros((2 * metoffice.BOX_KM, 2 * metoffice.BOX_KM))
    assert metoffice._near(f) == 0.0
    f[metoffice.BOX_KM, metoffice.BOX_KM + 1] = np.nan
    assert metoffice._near(f) is None
