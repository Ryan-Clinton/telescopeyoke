"""The evening's list of bright new transients, from the Transient Name Server's daily list."""
from datetime import datetime, timezone

import brokers
import feeds

HEAD = ('"objid","name_prefix","name","ra","declination","type","source_group","discoverydate","discoverymag","reporters"')
LIST = ["2026-12-22 00:00:00\n", HEAD + "\n",
        '"1","AT","2026afvp","80.28","23.64","Nova","GEOTS","2026-12-18 09:38:55","10.3","A. Finder"\n',
        '"2","AT","2026old","80.28","23.64","CV","None","2026-11-01 09:38:55","11.0","A. Finder"\n',
        '"3","AT","2026dim","80.28","23.64","","ATLAS","2026-12-18 09:38:55","18.2","A. Finder"\n',
        '"4","FRB","20261218A","80.28","23.64","FRB","","2026-12-18 00:00:00","0","A. Finder"\n',
        '"5","SN","2026ros","10.0","41.0","SN Ia","None","2026-12-19 00:00:00","14.0","B. Finder"\n']


def test_only_bright_recent_and_not_on_the_supernova_list(monkeypatch):
    rows = feeds.read_tns(LIST, "2026-10-01")
    assert [r["id"] for r in rows] == ["AT 2026afvp", "AT 2026old", "SN 2026ros"]
    monkeypatch.setattr(brokers, "tns_settings", lambda: ("k", "1", "bot"))
    monkeypatch.setattr(feeds, "_cached", lambda key, hours, fetch: rows)
    now = datetime(2026, 12, 22, 18, tzinfo=timezone.utc)
    assert [r["id"] for r in feeds.transients(now, [{"id": "SN 2026ros"}])] == ["AT 2026afvp"]
    assert brokers.reported_as("at2026afvp", now)["ra"] == 80.28
