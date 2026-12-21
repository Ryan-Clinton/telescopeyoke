"""The Dec tests kept for the guider (mount.keep_dec_test, mount.dec_lash):
tonight's measured 168" engagement and ~570" reversal loss (5 December
2026) are kept, read back, and set aside after the drive is changed."""
import time

import mount


def run(monkeypatch, tmp_path, plus, minus):
    monkeypatch.setattr(mount, "DEC_TESTS", tmp_path / "dec-tests.jsonl")
    each = 11.2
    readings = [{"way": "plus", "pulse": i + 1, "moved_arcsec": v, "covers": 1} for i, v in enumerate(plus)]
    readings += [{"way": "minus", "pulse": i + 1, "moved_arcsec": v, "covers": 1} for i, v in enumerate(minus)]
    mount.keep_dec_test({"drift_arcsec_s": 0.0, "pulse_arcsec": each, "readings": readings}, 7.5, 1.5, "east")


def test_measured_slack_kept_and_used(monkeypatch, tmp_path):
    plus = [0.5] * 15 + [11.2] * 45            # engaged after 15 pulses: 168"
    minus = [-1.0] * 50 + [-5.0] * 10          # 100" of 672" arrived
    run(monkeypatch, tmp_path, plus, minus)
    lash = mount.dec_lash(300, 30)
    assert lash["side"] == "east"
    assert 560 < lash["lost_arcsec"] < 580
    import json
    kept = json.loads((tmp_path / "dec-tests.jsonl").read_text().splitlines()[-1])
    assert kept["ways"]["plus"]["engaged_after_arcsec"] == 168.0


def test_small_slack_not_used(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, [11.2] * 20, [-11.0] * 20)
    assert mount.dec_lash(300, 30) is None


def test_changed_drive_sets_tests_aside(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, [11.2] * 20, [-1.0] * 60)
    assert mount.dec_lash(300, 30) is not None
    mount.dec_changed("rebuilt")
    assert mount.dec_lash(300, 30) is None


def test_old_test_not_used(monkeypatch, tmp_path):
    run(monkeypatch, tmp_path, [11.2] * 20, [-1.0] * 60)
    monkeypatch.setattr(time, "time", lambda: 1e12)
    assert mount.dec_lash(300, 30) is None
