"""The evening's list of bright new transients, from the Transient Name Server's daily list."""
from datetime import datetime, timezone

import numpy as np
import pytest

import brokers
import feeds
import interface
import sky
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
    monkeypatch.setattr(feeds, "_cached", lambda key, hours, fetch: rows if key == "tnslist" else [])
    now = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)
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


def test_the_watch_says_only_what_is_new(monkeypatch):
    first = {"id": "AT 1", "ra": 10.0, "dec": 80.0, "mag": 14.0, "type": "CV", "discovered": "2026-12-22", "host": None}
    answers = iter([[first], [first, dict(first, id="AT 2")]])
    monkeypatch.setattr(feeds, "transients", lambda now: next(answers))
    monkeypatch.setattr(brokers, "up_tonight", lambda *a: [(60.0, datetime(2026, 12, 22, 22), 90)])
    night = type("Night", (), {"dark": np.array([True]), "future": np.array([True])})()
    monkeypatch.setattr(sky, "Night", lambda cfg, now: night)
    said = []
    brokers.watch({}, said.append, sleep=lambda s: None, rounds=2)
    assert len(said) == 1 and "AT 2 " in said[0]


def test_a_picture_of_ours_from_just_before_counts_only_when_deep_enough():
    frame = make(10.0, 41.0, 1.0, 0.7, (1, 0), (0, 1), "test")
    row = {"id": "AT 2026x", "ra": 10.1, "dec": 41.1, "mag": 17.0, "discovered": "2026-12-18"}
    stacks = [("M31", "20261216-200000", frame, 17.4), ("M31", "20261215-200000", frame, 16.0),
              ("M31", "20261101-200000", frame, 18.0), ("M31", "20261220-200000", frame, 18.0)]
    assert [p["session"] for p in brokers.in_our_pictures([row], stacks)] == ["20261216-200000"]
