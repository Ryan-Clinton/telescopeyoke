"""ekoshome.py without KStars or kit: how True home's end is told, and what counts as passed."""
import contextlib
import time
from types import SimpleNamespace

import ekoshome
import ekosmount
import pytest
from interface import Refusal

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
    kept, forgotten, told, closed = {}, [], [], []
    monkeypatch.setattr(mount, "plan_survey", lambda *a, **k: ([-4, -3, -2, -1, 1, 2, 3, 4], []))
    monkeypatch.setattr(mount, "HOME_FILE", tmp_path / "none.json")
    monkeypatch.setattr(mount, "forget_pointing", lambda: forgotten.append(1))
    monkeypatch.setattr(indi, "Indi", lambda **k: SimpleNamespace(wait_for=lambda *a: None, close=lambda: closed.append(1)))

    def mount_now(client):
        if closed:
            raise OSError(9, "Bad file descriptor")         # the real one, 29 December 2026
        return {"counts": (1, 2), "park": [5.0, 6.0]}
    monkeypatch.setattr(ekoshome, "mount_now", mount_now)
    monkeypatch.setattr(ekoshome, "tested", lambda: {"kstars": "one", "driver": "two"})
    monkeypatch.setattr(ekosmount, "keep", lambda path, result: kept.update({path.parent.name: dict(result)}))
    monkeypatch.setattr(ekoshome.time, "sleep", lambda s: None)

    def go(said, why=None, window=False, measure=False, put_out=None, when_clear=False):
        def follow(session, scope, minutes, seen, done):
            if when_clear and done():
                return why
            for text in next(said) if when_clear else said:
                seen(f'True home: "{text}"')
            return why
        monkeypatch.setattr(ekosmount, "follow", follow)
        session = SimpleNamespace(home=tmp_path, live=SimpleNamespace(tell=lambda kind, **k: told.append(kind)),
                                  kstars=SimpleNamespace(poll=lambda: None))
        args = SimpleNamespace(dec=40, window=window, put_out=put_out, measure=measure, when_clear=when_clear, cloud=None, gain=1, exposure=2)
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


def test_it_waits_for_a_fresh_look_with_stars(monkeypatch, tmp_path):
    import skycam
    monkeypatch.setattr(skycam, "PLAIN_LOOK", tmp_path / "look.json")
    now, open_ = ekoshome.time.time(), SimpleNamespace(kstars=SimpleNamespace(poll=lambda: None))
    looks = iter([("cloud", now), ("clear", now - 3600), ("patchy", now)])
    waited = []

    def wait(_):
        sky, at = next(looks)
        waited.append(sky)
        skycam.records.write(skycam.PLAIN_LOOK, {"t": at, "sky": sky, "words": sky})
    assert ekoshome.until_clear(open_, lambda text: None, wait) is None and waited == ["cloud", "clear", "patchy"]
    assert "closed" in ekoshome.until_clear(SimpleNamespace(kstars=SimpleNamespace(poll=lambda: 0)), lambda text: None, wait)


def test_clouded_out_it_waits_and_tries_again_with_kstars_open(run, monkeypatch):
    since = []
    monkeypatch.setattr(ekoshome, "until_clear", lambda session, say, since=0, seen=since: seen.append(since))
    tries = iter([["Not measured, and home is as it was. Too few places solved: 2 on the east side"],
                  ["Home is set. Checking it.", CHECKED.format("0.02", "0.01"), DONE]])
    good, record, _, told = run(tries, when_clear=True)
    assert good and told.count("true_home_start") == 2 and since[0] == 0 < since[1]
    assert len(record["clouded"]) == 1 and "Too few" not in " ".join(record["said"])


class Eqmod:
    """EQMod's park, park position and home, in counts; `misses`: how far from the place asked for a park ends."""

    def __init__(self, misses=0):
        self.at, self.misses, self.went, self.homes = [8388608.0, 9532608.0], misses, [], 0
        self.props = {("EQMod Mount", "TELESCOPE_PARK"): {"state": "Ok", "items": {"PARK": "On", "UNPARK": "Off"}},
                      ("EQMod Mount", "TELESCOPE_PARK_POSITION"): {"state": "Ok", "items": {"PARK_RA": 1.0, "PARK_DEC": 2.0}},
                      ("EQMod Mount", "TELESCOPE_HOME"): {"state": "Ok", "items": {"SET": "Off"}},
                      ("EQMod Mount", "STEPPERS"): {"state": "Ok", "items": {"RASteps360": 4576000, "DESteps360": 4576000}}}

    def pump(self, seconds):
        pass

    def get(self, device, name, element):
        if name == "CURRENTSTEPPERS":
            return self.at[element.startswith("DE")]
        return self.props.get((device, name), {"items": {}})["items"].get(element)

    def set(self, device, name, **items):
        if name == "TELESCOPE_HOME":
            self.homes, self.at = self.homes + 1, [8388608.0, 9532608.0]
            self.props[device, "TELESCOPE_PARK_POSITION"]["items"].update(PARK_RA=self.at[0], PARK_DEC=self.at[1])
        elif name == "TELESCOPE_PARK":
            self.props[device, name]["items"] = {"PARK": "Off", "UNPARK": "Off", **items}
            if "PARK" in items:
                self.at = [x + self.misses for x in self.props[device, "TELESCOPE_PARK_POSITION"]["items"].values()]
                self.went.append(tuple(self.at))
        elif (device, name) in self.props:
            self.props[device, name]["items"].update(items)


SCOPE = SimpleNamespace(still_allowed=lambda: None, stopped_if_it_fails=contextlib.nullcontext)


def test_home_is_put_out_by_the_counts_and_the_slack_is_taken_up():
    client = Eqmod()
    out = ekoshome.put_out(client, SCOPE, {"latitude": 51}, 0.5, -0.5, lambda text: None)
    assert out == pytest.approx([0.5, -0.5], abs=1e-4) and client.homes == 1
    first, last = client.went
    assert first[0] < 8388608 - 6300 and last[0] == 8388608 + 6356      # past it to the east, then west to it
    assert last[1] == 9532608 - 6356


def test_home_is_left_alone_when_it_cannot_be_put_out_as_asked():
    client = Eqmod(misses=400)
    with pytest.raises(Refusal):
        ekoshome.put_out(client, SCOPE, {"latitude": 51}, 0.5, 0.5, lambda text: None)
    assert not client.homes and client.props["EQMod Mount", "TELESCOPE_PARK_POSITION"]["items"] == {"PARK_RA": 1.0, "PARK_DEC": 2.0}
    away = Eqmod()
    away.at[0] += 5000
    for client, by in ((away, (0.5, 0.5)), (Eqmod(), (3, 0)), (Eqmod(), (0, 0))):
        with pytest.raises(Refusal):
            ekoshome.put_out(client, SCOPE, {"latitude": 51}, *by, lambda text: None)
        assert not client.went and not client.homes


@pytest.mark.parametrize("said, good", [
    (["Hour angle 1 h: no plate solve.", "Going back to the 1 place that was missed."], True),
    (["Hour angle 1 h: no plate solve.", "Going back to the 1 place that was missed.", "1 place is left out."], False),
    (["Hour angle 1 h: no plate solve."], False), ([], False)])
def test_a_clouded_run_has_to_go_back_and_leave_nothing_out(said, good):
    assert ekoshome.went_back(said, lambda text: None) is good


def test_a_refusal_to_park_ends_it_at_once():
    """Something else is slewing: no waiting for a park that will not come, and the park position is given back."""
    client = Eqmod()
    done = client.set

    def refuses(device, name, **items):
        done(device, name, **items)
        if "PARK" in items:
            client.props[device, name].update(state="Alert", updates=1, items={"PARK": "Off", "UNPARK": "On"})
    client.set = refuses
    with pytest.raises(Refusal, match="refused to park"):
        ekoshome.put_out(client, SCOPE, {"latitude": 51}, 0.5, 0.5, lambda text: None, timeout=5)
    assert not client.homes and client.props["EQMod Mount", "TELESCOPE_PARK_POSITION"]["items"] == {"PARK_RA": 1.0, "PARK_DEC": 2.0}


def test_what_it_found_is_read_with_its_signs():
    assert ekoshome.found_out(["Home is -0.61° out in RA and 0.01° in declination, give or take 0.03°."]) == [-0.61, 0.01, 0.03]
    assert ekoshome.found_out(["Measuring at 8 places."]) is None


@pytest.mark.parametrize("found, good", [([0.53, -0.46, 0.03], True), ([0.5, -0.65, 0.03], False), ([-0.53, 0.46, 0.03], False), (None, False)])
def test_what_was_left_before_counts_with_what_was_put_out(found, good):
    result = {"left_before": {"ra": 0.03, "dec": -0.02}, "put_out": [0.5, -0.5], "found": found}
    assert ekoshome.as_put_out(result, 0.1, lambda text: None) is good
    assert result["should_find"] == pytest.approx([0.53, -0.52])


def test_home_is_put_out_only_from_one_that_was_measured(run):
    with pytest.raises(Refusal):
        run([DONE], put_out=[0.5, 0.5])
