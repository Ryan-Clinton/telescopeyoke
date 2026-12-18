"""products.py's rain scoring: our radar's call,
timed from the radar's picture and for the rain's own spell, against rain
seen at the segments' own times; no credit for a call not made."""
import json
import time
from datetime import datetime, timezone

import config
import products

T0 = (int(time.time()) // 3600 - 3) * 3600       # on the hour, 3 h ago


def _iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")


def _score(tmp_path, monkeypatch, radar, wet_quarters, made=None):
    monkeypatch.setattr(config, "DATA", tmp_path)
    (tmp_path / "cache").mkdir(exist_ok=True)
    monkeypatch.setattr(products, "FORECASTS", tmp_path / "cache" / "f.jsonl")
    products.FORECASTS.write_text(json.dumps({"t": made if made is not None else T0 - 60, "radar": radar}) + "\n")
    seen = [{"t": T0 + 900 * k + 400, "at": _iso(T0 + 900 * k + 300), "kind": "rain", "source": "radar",
             "yes": k in wet_quarters} for k in range(8)]
    (tmp_path / "cache" / "sky_seen.jsonl").write_text("".join(json.dumps(s) + "\n" for s in seen))
    lines = products.rain_lines(1)
    return {"our radar": next((x for x in lines if x.startswith("rain, our radar against the radar")), "")}, lines


def _radar(**kw):
    return {"picture_at": _iso(T0 - 1200), "rain_here": False, "fresh": True, **kw}


def test_short_shower_from_an_old_picture(tmp_path, monkeypatch):
    # picture 20 min before the forecast; rain 50 min after the picture = the third quarter; 10 min long
    r, _ = _score(tmp_path, monkeypatch, _radar(arrives_min=50, lasts_min=10, speed_kmh=40), {2})
    assert "1 wet called wet, 0 missed, 0 false alarms, 7 dry called dry" in r["our radar"]


def test_sustained_rain(tmp_path, monkeypatch):
    r, _ = _score(tmp_path, monkeypatch, _radar(arrives_min=50, lasts_min=None, speed_kmh=40), set(range(2, 8)))
    assert "6 wet called wet, 0 missed, 0 false alarms, 2 dry called dry" in r["our radar"]


def test_rain_already_here(tmp_path, monkeypatch):
    r, _ = _score(tmp_path, monkeypatch, _radar(rain_here=True, lasts_min=50), {0, 1})   # 20 min before + 50: two quarters
    assert "2 wet called wet" in r["our radar"] and "0 false alarms" in r["our radar"]


def test_no_call_gets_no_credit(tmp_path, monkeypatch):
    for bad in ({"error": "down"}, _radar(stale=True), _radar(fresh=False), _radar(nearest_km=20)):
        r, lines = _score(tmp_path, monkeypatch, bad, set())
        assert not r["our radar"] and any("unjudged" in x for x in lines)


def test_no_credit_for_rain_before_the_forecast(tmp_path, monkeypatch):
    # forecast had at 12:14-like (14 min into the first quarter): that quarter's rain is not its to call
    r, _ = _score(tmp_path, monkeypatch, _radar(rain_here=True, lasts_min=10), {0}, made=T0 + 840)
    assert "0 wet called wet" in r["our radar"] and "0 missed" in r["our radar"]


def test_rain_here_going_unknown_is_no_call(tmp_path, monkeypatch):
    r, lines = _score(tmp_path, monkeypatch, _radar(rain_here=True), {0, 7})
    assert not r["our radar"] and any("unjudged" in x for x in lines)


def test_station_judges_only_its_own_quarter(tmp_path, monkeypatch):
    radar = _radar(arrives_min=None, speed_kmh=40,
                   station={"at": _iso(T0 + 3600 + 60), "weather_code": 15})
    _, lines = _score(tmp_path, monkeypatch, radar, set())
    st = next(x for x in lines if x.startswith("rain, our radar against the station"))
    assert st.startswith("rain, our radar against the station: 1 quarter-hours") and "1 missed" in st


def test_cloud_mask_paired_and_nearest(monkeypatch):
    """The auditor's case: a right recent prediction, a wrong older one, and a
    look with none of ours: both judged on the one look they share, 1/1 each."""
    import clouds
    at = T0
    monkeypatch.setattr(clouds, "_looks", lambda since: [{"t": at + 60, "kind": "clear", "yes": True},
                                                         {"t": at + 3600 + 60, "kind": "clear", "yes": True}])
    rows = {clouds.HORIZONS: [{"t": at, "picture": _iso(at - 540), "now_clear": False, "code": "x"},
                              {"t": at, "picture": _iso(at - 60), "now_clear": True, "code": "x"}],
            clouds.CLOUDMASK: [{"t": at, "scan_end": _iso(at), "site": "clear"},
                               {"t": at, "scan_end": _iso(at + 3600), "site": "clear"}]}
    monkeypatch.setattr(clouds, "_rows", lambda path, last=None: rows.get(path, []))
    assert clouds.cloudmask_lines(1) == ["Cloud Mask against our own call (code x), the same 1 looks: "
                                         "Cloud Mask 1 right, ours 1 right"]
