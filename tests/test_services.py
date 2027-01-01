"""The outside services: a key is tried before it is kept and never shown; a service that does not cover the site
says so; and nothing old or missing counts as an answer."""
import types

import jsonschema
import pytest

import config
import interface
import records
import services

SECRET = "sekrit-key-123"
LONDON = {"latitude": 51.4, "longitude": -0.3}


@pytest.fixture
def at_home(tmp_path, monkeypatch):
    monkeypatch.setattr(services, "RECORD", tmp_path / "services.json")
    monkeypatch.setattr(config, "FILE", tmp_path / "config.toml")
    monkeypatch.setattr(config, "DEMO", False)
    config.FILE.write_text(config.EXAMPLE.read_text(encoding="utf-8"), encoding="utf-8")
    config.save({("site", "latitude"): LONDON["latitude"], ("site", "longitude"): LONDON["longitude"]})
    monkeypatch.setattr(services, "site", lambda: LONDON)
    return tmp_path


def answers(monkeypatch, status, body):
    import requests
    asked = []

    def get(url, **kw):
        asked.append((url, kw))
        return types.SimpleNamespace(status_code=status, ok=status < 400, json=lambda: body)
    monkeypatch.setattr(requests, "get", get)
    return asked


def test_every_service_says_what_a_person_needs():
    kinds = {"none", "key", "sign-in", "own"}
    for s in services.items():
        assert s["account"] in kinds and s["where"] in ("world", "uk", "meteosat") and s["gives"], s
        assert s["id"] in services.TESTS or s.get("command"), f"{s['id']}: no way to try it"
        assert s["account"] == "none" or s.get("steps"), s
        assert s["account"] != "key" or (s["values"] and s["page"].startswith("https://") and s["kept"]), s


def test_a_key_is_kept_only_once_it_works_and_is_never_shown(at_home, monkeypatch):
    answers(monkeypatch, 403, {})
    refused = services.connect("meteosource", {"meteosource.key": SECRET})
    assert not refused["ok"] and not refused["saved"] and SECRET not in config.FILE.read_text()
    answers(monkeypatch, 200, {"hourly": {"data": [1, 2, 3]}})
    done = services.connect("meteosource", {"meteosource.key": f" {SECRET} "})
    assert done["saved"] and config._read(config.FILE)["meteosource"]["key"] == SECRET
    data = services.report()
    jsonschema.validate(data, records.schema("services"))
    assert next(s for s in data["services"] if s["id"] == "meteosource")["state"] == "ready"
    for text in (str(done), str(refused), str(data), services.RECORD.read_text()):
        assert SECRET not in text


def test_a_failure_never_repeats_the_address_which_holds_the_key(at_home, monkeypatch):
    import requests

    def get(url, **kw):
        raise requests.ConnectionError(f"GET {url}?key={SECRET} failed")
    monkeypatch.setattr(requests, "get", get)
    for name, given in (("meteosource", {"meteosource.key": SECRET}), ("telegram", {"telegram.token": SECRET})):
        answer = services.connect(name, given)
        assert not answer["ok"] and SECRET not in str(answer)


def test_only_a_services_own_settings_can_be_written(at_home):
    for given in ({"site.latitude": "0"}, {"meteosource.key": "a\nb"}, {"meteosource.key": ""}, {"meteosource.key": "x" * 500}):
        with pytest.raises(interface.Refusal):
            services.connect("meteosource", given)
    with pytest.raises(interface.Refusal):
        services.connect("radar", {})


def test_an_agent_is_told_the_person_does_it(monkeypatch):
    monkeypatch.setattr(services.sys, "stdin", types.SimpleNamespace(isatty=lambda: False))
    with pytest.raises(interface.Refusal, match="never into a conversation"):
        services.connect_here("meteosource")


def test_a_phone_needs_no_location(monkeypatch):
    monkeypatch.setattr(services, "site", lambda: None)
    states = {s["id"]: s["state"] for s in services.report()["services"]}
    assert states["open-meteo"] == "no site" and states["telegram"] != "no site" and states["hue"] != "no site"


def test_where_each_reaches():
    sydney, cape_town, new_york = ({"latitude": a, "longitude": o} for a, o in ((-33.9, 151.2), (-33.9, 18.4), (40.7, -74.0)))
    assert services.covers("uk", LONDON) and services.covers("meteosat", LONDON) and services.covers("meteosat", cape_town)
    for far in (sydney, new_york):
        assert not services.covers("uk", far) and not services.covers("meteosat", far) and services.covers("world", far)


def test_no_rain_warning_outside_its_cover_and_none_from_an_old_picture(at_home, monkeypatch):
    import rain
    monkeypatch.setattr(rain, "look", lambda at: {"stale": True, "picture": "12:00", "rain_here": False})
    assert "not known" in services.test("radar", {})["detail"]
    monkeypatch.setattr(services, "site", lambda: {"latitude": -33.9, "longitude": 151.2})
    assert not services.test("radar")["ok"]
    data = services.report()
    assert next(s for s in data["services"] if s["id"] == "radar")["state"] == "not here" and not data["rain_chain_tested"]


def test_an_old_copy_is_not_an_answer(at_home, monkeypatch):
    import feeds
    monkeypatch.setattr(feeds, "seeing", lambda *at: [1])
    monkeypatch.setitem(feeds.used, "7Timer ASTRO", {"state": "stale"})
    assert not services.test("7timer", {})["ok"]


def test_a_move_of_the_site_asks_again(at_home, monkeypatch):
    services.keep("airports", {"ok": True, "detail": "x"}, LONDON)
    state = lambda: next(s for s in services.report()["services"] if s["id"] == "airports")["state"]      # noqa: E731
    assert state() == "ready"
    monkeypatch.setattr(services, "site", lambda: {"latitude": 55.0, "longitude": -4.0})
    assert state() == "untried"


def test_a_failure_from_before_the_weather_tools_were_in_does_not_count(at_home, monkeypatch, tmp_path):
    """The set-up page said the rain radar did not answer, from a try while its tools were installing (31 December 2026)."""
    import os
    packages = tmp_path / "venv" / "lib" / "python3.14" / "site-packages"
    packages.mkdir(parents=True)
    python = tmp_path / "venv" / "bin" / "python"
    python.parent.mkdir()
    python.touch()
    monkeypatch.setattr(services, "WEATHER_PY", python)
    def state(): return next(s["state"] for s in services.report()["services"] if s["id"] == "radar")
    services.keep("radar", {"ok": False, "detail": "x"}, services.site())
    os.utime(packages, (4e9, 4e9))          # its packages arrived after the try
    assert state() == "untried"
    os.utime(packages, (1e9, 1e9))          # they were in already: the failure is the radar's own
    assert state() == "failed"
    services.keep("radar", {"ok": True, "detail": "x"}, services.site())
    os.utime(packages, (4e9, 4e9))
    assert state() == "ready"


def test_telegram_finds_the_chat_from_the_persons_message(at_home, monkeypatch):
    sent = []

    def telegram(token, method, **kw):
        sent.append((method, kw))
        return {"getMe": {"username": "scope_bot"}, "sendMessage": {},
                "getUpdates": [{"message": {"chat": {"id": 42, "type": "private"}}}]}[method]
    monkeypatch.setattr(services, "_telegram", telegram)
    assert services.connect("telegram", {"telegram.token": SECRET})["saved"]
    assert config._read(config.FILE)["telegram"] == {"token": SECRET, "chat": "42"} and sent[-1][1]["chat_id"] == "42"


def test_an_old_answer_no_longer_counts(at_home):
    services.keep("radar", {"ok": True, "detail": "x"}, LONDON)
    radar = lambda d: next(s for s in d["services"] if s["id"] == "radar")      # noqa: E731
    services.WEATHER_PY.exists() or pytest.skip("no weather environment here")
    assert services.report()["rain_chain_tested"]
    records.change(services.RECORD, lambda r: r["radar"].update(at="2026-01-01T00:00:00+00:00"), empty={})
    data = services.report()
    assert radar(data)["state"] == "old" and not data["rain_chain_tested"] and radar(data)["next"]


def test_the_sign_in_code_is_never_among_a_commands_words(at_home, monkeypatch):
    ran = []

    def run(words, **kw):
        ran.append(words)
        raise services.subprocess.TimeoutExpired(words, 60)
    monkeypatch.setattr(services.subprocess, "run", run)
    monkeypatch.setattr(services, "WEATHER_PY", config.EXAMPLE)
    with pytest.raises(interface.Refusal) as refused:
        services.sign_in(SECRET)
    assert SECRET not in str(ran) + str(refused.value)


def test_a_radar_without_a_nowcast_is_no_rain_warning(at_home, monkeypatch):
    import time

    import rain
    now = time.time()
    look = {"picture": "12:00", "picture_at": now, "age_min": 5, "rain_here": False, "series": [0.0], "arrives_in_min": None}
    monkeypatch.setattr(rain, "look", lambda at: look)
    good = services.test("radar", {})
    assert good["ok"] and [c["ok"] for c in good["checks"]] == [True, True, True]
    look.update(series=None, nowcast_error="pySTEPS failed")
    broken = services.test("radar", {})
    assert not broken["ok"] and [c["ok"] for c in broken["checks"]] == [True, False, False] and "no rain warning" in broken["detail"]
    look.update(series=[0.0], unknown_from_min=5)       # what is coming was not measured
    assert not services.test("radar", {})["ok"]


@pytest.mark.parametrize("lines, says, passed", [
    ([], "could not be asked", []),
    ([{"step": "sign-in", "ok": False, "kind": "HTTPError", "refused": True}], "run out", [False]),
    ([{"step": "sign-in", "ok": False, "kind": "ConnectionError", "refused": False}], "not be reached", [False]),
    ([{"step": "sign-in", "ok": True}], "no cloud mask", [True, False]),
    ([{"step": "sign-in", "ok": True}, {"step": "mask", "ok": False, "kind": "OSError"}], "no cloud mask", [True, False]),
    ([{"step": "sign-in", "ok": True}, {"step": "mask", "ok": True, "age": 20, "site": None}], "nothing of this site", [True, True, False]),
    ([{"step": "sign-in", "ok": True}, {"step": "mask", "ok": True, "age": 100, "site": "clear"}], "min old", [True, True, True]),
    ([{"step": "sign-in", "ok": True}, {"step": "mask", "ok": True, "age": 20, "site": "cloud"}], None, [True, True, True])])
def test_the_satellite_is_ready_only_once_a_mask_is_read_here(at_home, monkeypatch, lines, says, passed):
    import json
    from datetime import datetime, timedelta, timezone
    for row in lines:
        if "age" in row:
            row = row.update(scan_end=(datetime.now(timezone.utc) - timedelta(minutes=row["age"])).isoformat())
    out = "".join("CHECK " + json.dumps(r) + "\n" for r in lines)
    monkeypatch.setattr(services.subprocess, "run", lambda *a, **k: types.SimpleNamespace(stdout=out, stderr="", returncode=0))
    answer = services.test("eumetsat", {})
    assert [c["ok"] for c in answer["checks"]] == passed
    assert answer["ok"] == (says is None) and (says is None or says in answer["detail"])


def test_a_station_found_is_not_a_report_from_it(at_home, monkeypatch):
    import requests
    from datetime import datetime, timedelta, timezone
    taken = [datetime.now(timezone.utc)]
    reports = [[]]

    def get(url, **kw):
        body = [{"geohash": "gc", "area": "Kent"}] if url.endswith("nearest") else reports[0]
        return types.SimpleNamespace(status_code=200, ok=True, json=lambda: body)
    monkeypatch.setattr(requests, "get", get)
    ask = lambda: services.test("metoffice", {"metoffice.key": SECRET})      # noqa: E731
    assert not ask()["ok"] and "no report" in ask()["detail"]
    reports[0] = [{"datetime": taken[0].isoformat(), "temperature": 5.0}]
    assert ask()["ok"] and "5.0" in ask()["detail"]
    reports[0] = [{"datetime": (taken[0] - timedelta(hours=9)).isoformat(), "temperature": 5.0}]
    assert not ask()["ok"]
    reports[0] = [{"datetime": taken[0].isoformat()}]
    assert not ask()["ok"] and "empty" in ask()["detail"]


def test_a_test_does_not_make_the_sign_in_younger(at_home, monkeypatch):
    monkeypatch.setattr(config, "DATA", at_home)
    (at_home / "cache").mkdir()
    records.write(at_home / "cache" / "eumetsat-signin.json", {"at": "2026-12-22T16:33:00+00:00"})
    services.keep("eumetsat", {"ok": True, "detail": "x", "checks": []}, LONDON)
    row = next(s for s in services.report()["services"] if s["id"] == "eumetsat")
    assert row["signed_in"] == "2026-12-22T16:33:00+00:00"
