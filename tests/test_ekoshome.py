"""ekoshome.py without KStars or kit: how True home's end is told, and what counts as passed."""
import time
from types import SimpleNamespace

import ekoshome
import ekosmount
import pytest

CHECKED = "Checked: home was 0.61° out in RA and 0.01° in declination, and is now {}° and {}° out."
DONE = "Done. The mount is parked at its true home."


@pytest.mark.parametrize("said, ends", [
    (DONE, True),
    ("Not measured, and home is as it was. Too few places solved", True),
    ("The mount did not answer in time; it was told to stop.", True),
    ("Stopped.", True),
    ("The telescope did not get to a place and solve there in 10 minutes; it was told to stop.", True),
    ("Stopped. Home is set, but not checked.", True),
    ("Home is 0.61° out in RA and 0.01° in declination, give or take 0.05°.", False),
    ("Measuring at 8 places.", False),
    ("Hour angle -4 h: out by 3.20° in hour angle, 2.40° in declination.", False),
    ("There. Setting home.", False),
    ("Home is set. Checking it.", False),
])
def test_what_ends_true_home(said, ends):
    assert bool(ekoshome.ENDS.match(said)) == ends


def test_its_own_line_ends_it_whatever_it_said_last():
    said, log = [], "[2026-12-28T20:00:00] INFO org.kde.kstars.ekos.align -  "
    assert ekoshome.heard(log + 'True home: "Home is set. Checking it."', said) is None
    assert ekoshome.heard(log + 'True home: "Home is set, but not checked. The mount is parked there."', said) is None
    assert ekoshome.heard(log + "True home ended: Ekos::TrueHomeRun::SET_NOT_CHECKED Ekos::TrueHomeRun::PARK_AT_HOME", said) == said[1]


@pytest.mark.parametrize("ra, dec, last, limit, good", [
    ("0.05", "0.01", DONE, ekoshome.LEFT_SIM, True),
    ("0.01", "0.06", DONE, ekoshome.LEFT_SIM, False),       # enough for the application, not for the pretend mount
    ("0.01", "0.06", DONE, ekoshome.LEFT, True),
    ("0.01", "0.16", DONE, ekoshome.LEFT, False),
    ("0.01", "0.01", "Home is set, but not checked.", ekoshome.LEFT, False),
])
def test_home_is_right_only_when_checked_and_near_enough(ra, dec, last, limit, good):
    assert ekoshome.passed([CHECKED.format(ra, dec), last], limit) is good
    assert not ekoshome.passed([last], limit) and not ekoshome.passed([], limit)


@pytest.mark.parametrize("hour", [0, 3.5, 12, 18, 23.9])
def test_the_pretend_site_is_at_midnight_whatever_the_time(monkeypatch, hour):
    now = time.struct_time((2026, 6, 21, int(hour), int(hour % 1 * 60), 0, 0, 172, 0))
    monkeypatch.setattr(ekoshome.time, "gmtime", lambda: now)
    site = ekoshome.night_site({"latitude": 51.5, "longitude": -2.0})
    there = (hour + site["longitude"] / 15) % 24
    assert site["latitude"] == 51.5 and -180 <= site["longitude"] <= 180 and min(there, 24 - there) < 0.05


@pytest.fixture
def run(monkeypatch, tmp_path):
    """True home with KStars's words given: what is kept, what is forgotten and what KStars is asked."""
    import indi
    import mount
    kept, forgotten, told = {}, [], []
    monkeypatch.setattr(mount, "plan_survey", lambda *a, **k: ([-4, -3, -2, -1, 1, 2, 3, 4], []))
    monkeypatch.setattr(mount, "forget_pointing", lambda: forgotten.append(1))
    monkeypatch.setattr(indi, "Indi", lambda **k: SimpleNamespace(wait_for=lambda *a: None, close=lambda: None))
    monkeypatch.setattr(ekoshome, "mount_now", lambda client: {"counts": (1, 2), "park": [5.0, 6.0]})
    monkeypatch.setattr(ekoshome, "tested", lambda: {"kstars": "one", "driver": "two"})
    monkeypatch.setattr(ekosmount, "keep", lambda path, result: kept.update({path.parent.name: dict(result)}))
    monkeypatch.setattr(ekoshome.time, "sleep", lambda s: None)

    def go(said, why=None, window=False, measure=False):
        def follow(session, scope, minutes, seen, done):
            for text in said:
                seen(f'True home: "{text}"')
            return why
        monkeypatch.setattr(ekosmount, "follow", follow)
        session = SimpleNamespace(home=tmp_path, live=SimpleNamespace(tell=lambda kind, **k: told.append(kind)),
                                  kstars=SimpleNamespace(poll=lambda: None))
        args = SimpleNamespace(dec=40, window=window, measure=measure, gain=1, exposure=2)
        good = ekoshome.true_home(session, SimpleNamespace(stop=lambda: None), {"latitude": 51}, None, args, lambda text: None)
        return good, kept["home-runs"], forgotten, told
    return go


def test_a_run_is_kept_with_what_was_tested(run):
    good, record, forgotten, told = run(["Home is set. Checking it.", CHECKED.format("0.02", "0.01"), DONE])
    assert good and record["passed"] and forgotten and "true_home_start" in told
    assert record["tested"] == {"kstars": "one", "driver": "two"} and record["before"]["counts"] == record["after"]["counts"] == (1, 2)


def test_cut_short_after_home_was_set_it_is_no_pass_and_the_old_errors_go(run):
    good, record, forgotten, told = run(["Home is set. Checking it."], why="KStars was closed")
    assert not good and not record["passed"] and forgotten and "true_home_stop" in told


def test_a_person_starts_it_in_the_window(run):
    good, _, forgotten, told = run(["Measured only: home is as it was."], window=True, measure=True)
    assert good and not forgotten and "true_home_start" not in told
