"""The evening's list of bright new transients, from the Transient Name Server's daily list."""
from datetime import datetime, timezone

import numpy as np
import pytest

import brokers
import feeds
import interface
import sky
import stacking
from tylib.skyframe import make

HEAD = ('"objid","name_prefix","name","ra","declination","type","source_group","discoverydate","discoverymag","reporters"')
LIST = ["2026-12-22 00:00:00\n", HEAD + "\n",
        '"1","AT","2026afvp","80.28","23.64","Nova","GEOTS","2026-12-18 09:38:55","10.3","A. Finder"\n',
        '"2","AT","2026old","80.28","23.64","CV","None","2026-11-01 09:38:55","11.0","A. Finder"\n',
        '"3","AT","2026dim","80.28","23.64","","ATLAS","2026-12-18 09:38:55","18.2","A. Finder"\n',
        '"4","FRB","20261218A","80.28","23.64","FRB","","2026-12-18 00:00:00","0","A. Finder"\n',
        '"5","SN","2026ros","10.0","41.0","SN Ia","None","2026-12-19 00:00:00","14.0","B. Finder"\n',
        '"6","AT","2026gal","339.27345","34.40977","","ATLAS","2026-12-20 00:00:00","17.3","C. Finder"\n']


def test_bright_ones_faint_ones_on_a_galaxy_and_nothing_known(monkeypatch):
    rows = feeds.read_tns(LIST, "2026-10-01")
    assert [r["id"] for r in rows] == ["AT 2026afvp", "AT 2026old", "SN 2026ros", "AT 2026gal"]
    monkeypatch.setattr(brokers, "tns_settings", lambda: ("k", "1", "bot"))
    monkeypatch.setattr(feeds, "_cached", lambda key, hours, fetch: rows if key == "tnsall" else [])
    now = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)
    monkeypatch.setattr(feeds, "near_galaxies", lambda: [])
    found = feeds.transients(now, [{"id": "SN 2026ros"}])
    assert [(r["id"], r["host"]) for r in found] == [("AT 2026afvp", None), ("AT 2026gal", "NGC 7331")]
    assert brokers.reported_as("at2026afvp", now)["ra"] == 80.28
    with pytest.raises(interface.Refusal, match="saturate"):
        monkeypatch.setattr(brokers, "keep_target", lambda *a: None)
        monkeypatch.setattr(brokers, "reported_as", lambda name: found[0])
        brokers.follow("AT 2026afvp", 10)


def test_t_crb_needs_two_bright_reports(monkeypatch):
    for mags, erupting in (([10.1, 10.2, 3.0], False), ([10.1, 4.0, 3.0], True)):
        monkeypatch.setattr(feeds, "_cached", lambda *a, m=mags: [[2461394.0 + i, x] for i, x in enumerate(m)])
        assert bool(feeds.t_crb()) is erupting


NOW = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)
YOUNG = {"id": "AT 2026y", "ra": 10.0, "dec": 60.0, "mag": 17.0, "type": "not classified", "discovered": "2026-12-22",
         "found_at": "2026-12-22 05:00:00", "host": "NGC 1", "near": {"name": "NGC 1", "mpc": 20, "kpc": 3, "absolute_mag": -14.5}}


def test_only_the_owners_rule_interrupts():
    def empty(days, limit):
        return lambda name, found: [(days, limit)]
    assert "likely supernova" in brokers.urgent(YOUNG, NOW, empty(1.0, 20.0))
    assert brokers.urgent(dict(YOUNG, mag=17.325), NOW, lambda *a: [(0.1, 17.4), (0.2, 18.0)])      # SN 2026aaiv
    assert "SN II" in brokers.urgent(dict(YOUNG, type="SN II"), NOW, empty(1.0, 20.0))
    assert brokers.urgent({"id": "T CrB", "mag": 3.0}, NOW)
    for t, before in ((dict(YOUNG, type="Nova"), empty(1.0, 20.0)), (dict(YOUNG, near=None), empty(1.0, 20.0)),
                      (dict(YOUNG, found_at="2026-12-19 05:00:00"), empty(1.0, 20.0)),
                      (YOUNG, empty(30.0, 20.0)), (YOUNG, empty(1.0, 17.2)), (YOUNG, lambda *a: []), (YOUNG, lambda *a: None)):
        assert brokers.urgent(t, NOW, before) is None


# The four of the year to 22 December 2026 as they were announced (place, magnitude), with GLADE+'s row for each galaxy.
FOUR = {"SN 2025aico": (16.86, 0.1, 25.2), "SN 2026dix": (16.2, 0.9, 14.8), "SN 2026kid": (16.62, 7.8, 20.8),
        "SN 2026aaiv": (17.325, 2.7, 19.8)}


def test_the_near_galaxy_rule_finds_the_years_four_and_not_a_nova_in_m31():
    for mag, kpc, mpc in FOUR.values():
        aside = np.degrees(kpc / 1000 / mpc)
        assert feeds.near_galaxy(100.0, 10.0 + aside, mag, [["G", 100.0, 10.0, mpc]])
    assert feeds.near_galaxy(10.65, 41.23, 17.4, [["M31", 10.68, 41.27, 0.78]]) is None
    assert feeds.near_galaxy(100.0, 10.1, 17.0, [["G", 100.0, 10.0, 20.0]]) is None      # 35 kpc out


def watched(monkeypatch, tmp_path, rounds_of_rows, whys, up=lambda *a: [(60.0, datetime(2026, 12, 22, 22), 90)]):
    """What the watch says over some rounds, each round's rows given."""
    answers, reasons = iter(rounds_of_rows), whys
    monkeypatch.setattr(brokers, "told_file", lambda: tmp_path / "told.json")
    monkeypatch.setattr(feeds, "transients", lambda now: next(answers))
    monkeypatch.setattr(brokers, "urgent", lambda t, now: reasons.get((t["id"], t["type"])))
    monkeypatch.setattr(brokers, "up_tonight", up)
    night = type("Night", (), {"dark": np.array([True]), "future": np.array([True])})()
    monkeypatch.setattr(sky, "Night", lambda cfg, now: night)
    said = []
    brokers.watch({}, said.append, sleep=lambda s: None, rounds=len(rounds_of_rows))
    return said


def test_a_classification_makes_it_urgent_later_and_a_restart_neither_repeats_nor_loses(monkeypatch, tmp_path):
    later = dict(YOUNG, id="SN 2026y", type="SN II")      # classified: the Server renames it
    whys = {("SN 2026y", "SN II"): "young"}
    assert watched(monkeypatch, tmp_path, [[YOUNG]], whys) == []                    # the first start: already listed
    said = watched(monkeypatch, tmp_path, [[YOUNG], [later], [later]], whys)        # restarted
    assert len(said) == 1 and said[0].startswith("URGENT")
    assert watched(monkeypatch, tmp_path, [[later]], whys) == []


def test_an_urgent_one_there_at_the_first_start_is_said(monkeypatch, tmp_path):
    assert len(watched(monkeypatch, tmp_path, [[YOUNG]], {("AT 2026y", "not classified"): "young"})) == 1


def test_one_below_the_horizon_is_said_when_it_can_be_seen(monkeypatch, tmp_path):
    looks = iter([[None], [(40.0, datetime(2026, 12, 22, 22), 60)]])
    said = watched(monkeypatch, tmp_path, [[], [YOUNG], [YOUNG]], {}, up=lambda *a: next(looks))
    assert len(said) == 1 and said[0].startswith("NEW TRANSIENT")


def test_the_watch_wakes_the_agent(monkeypatch, tmp_path):
    woke = []
    monkeypatch.setattr(brokers.jobs, "current", lambda: type("Job", (), {"milestone": lambda self, line: woke.append(line)})())
    assert watched(monkeypatch, tmp_path, [[YOUNG]], {("AT 2026y", "not classified"): "young"}) == woke


def test_a_picture_of_ours_counts_only_when_begun_before_the_discovery_and_deep_enough():
    frame = make(10.0, 41.0, 1.0, 0.7, (1, 0), (0, 1), "test")
    row = {"id": "AT 2026x", "ra": 10.1, "dec": 41.1, "mag": 17.0, "found_at": "2026-12-18 21:00:00"}
    stacks = [("M31", s, frame, limit) for s, limit in (
        ("20261216-200000", 17.4), ("20261215-200000", 16.0), ("20261101-200000", 18.0), ("20261220-200000", 18.0),
        ("20261218-200000", 18.0), ("20261218-220000", 18.0))]
    got = brokers.in_our_pictures([row], stacks, timezone.utc)
    assert [(p["session"], p["check_times"]) for p in got] == [("20261216-200000", False), ("20261218-200000", True)]


def test_coverage_counts_real_detections_and_finds_the_wait():
    lines = ["time,mjd,filter,mag,mag_err,mag_ul,flag,mjd_nerr,mjd_perr,source,observer",
             "2026-09-05T10:00:00,61288.4,atlas_o,14.1,0.1,,original,,,atlas,",
             "2026-09-01T10:00:00,61284.4,atlas_o,17.3,0.1,,original,,,atlas,",
             "2026-09-03T10:00:00,61286.4,ztf_g,,,19.0,ul,,,ztf,",
             "2026-09-04T10:00:00,61287.4,ztf_g,15.0,0.1,,bad,,,ztf,"]
    seen = brokers.judge_coverage(lines)
    assert seen["detections"] == 2 and set(seen["surveys"]) == {"atlas"}
    assert seen["gaps"][0]["days"] == 4.0 and seen["gaps"][0]["mag"] == [17.3, 14.1]


def test_an_urgent_one_classified_later_does_not_interrupt_again(monkeypatch, tmp_path):
    whys = {("AT 2026y", "not classified"): "young", ("SN 2026y", "SN II"): "young"}
    assert len(watched(monkeypatch, tmp_path, [[YOUNG], [dict(YOUNG, id="SN 2026y", type="SN II")]], whys)) == 1


def follow_with(monkeypatch, tmp_path, tonight):
    """--follow where an earlier night was measured; `tonight` is what the run leaves."""
    monkeypatch.setattr(brokers.config, "DATA", tmp_path)
    monkeypatch.setattr(brokers, "reported_as", lambda oid: {"id": oid, "ra": 10.0, "dec": 41.0, "mag": 14.7, "discovered": "2026-12-22"})
    monkeypatch.setattr(brokers, "keep_target", lambda *a: None)
    folder = tmp_path / "frames" / stacking.folder_name("AT 2026y")
    (folder / "20261220-200000").mkdir(parents=True)
    rows = [{"session": "20261220-200000", "in_picture": True, "mag": 14.2, "error": 0.02}]

    def run(args):
        new = folder / "20261222-200000"
        new.mkdir()
        (new / "session.json").write_text('{"exposure": 16}')
        (new / "frames.json").write_text('[{"accepted": true, "taken": 1797969616}, {"accepted": false, "taken": 1797979616}]')
        return {}
    said = []
    return brokers.follow("AT 2026y", 3, say=said.append, patrol_run=run, measure=lambda: rows + tonight)["measured"], said


def test_an_earlier_nights_figure_is_never_tonights(monkeypatch, tmp_path):
    measured, said = follow_with(monkeypatch, tmp_path, [])
    assert measured is None and said[-1].startswith("NOT MEASURED")


def test_a_figure_carries_its_own_time_and_band(monkeypatch, tmp_path):
    measured, said = follow_with(monkeypatch, tmp_path,
                                 [{"session": "20261222-200000", "in_picture": True, "mag": 15.1, "error": 0.03, "band": "V"}])
    assert (measured["mag"], measured["band"]) == (15.1, "V")
    assert measured["taken"]["middle"] == datetime.fromtimestamp(1797969608, timezone.utc).isoformat(timespec="seconds")
    assert "(V)" in said[-1]


def test_a_catalogue_that_is_down_is_said_in_words(monkeypatch):
    import types

    import requests

    def down(*a, **k):
        raise requests.HTTPError("500 for url", response=types.SimpleNamespace(status_code=500))
    monkeypatch.setattr(brokers, "search", down)
    args = types.SimpleNamespace(coverage=None, watch=False, follow=None, demo=True, days=None, unreported=False, brighter=17.5)
    with pytest.raises(interface.Refusal, match=r"did not answer \(500\)"):
        brokers.run(args)
