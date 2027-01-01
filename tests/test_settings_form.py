"""The application's Settings form: every row of config.SETTINGS has to draw, as one that does not empties the whole page."""
import json

import config
import console


def test_every_setting_reaches_the_form():
    """31 December 2026 to 1 January 2027: one row's limits were (1, 7.5), and nobody could put their location in."""
    got = console.Reader(False, "app").settings()
    assert [(f["section"], f["key"]) for f in got["fields"]] == [s[:2] for s in config.SETTINGS]
    json.dumps(got)


def test_the_meridians_limit_keeps_its_limits():
    row = config.setting("mount", "hour_angle_measured")
    assert row[5] == {"min": 1, "max": 7.5, "optional": True}
    assert all(isinstance(r[-1], dict) for r in (*config.SETTINGS, *(r for rows in config.PROFILE_SETTINGS.values() for r in rows)))
