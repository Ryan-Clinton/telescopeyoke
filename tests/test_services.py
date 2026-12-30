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
    assert next(s for s in data["services"] if s["id"] == "radar")["state"] == "not here" and not data["rain_warning"]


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
    assert services.report()["rain_warning"]
    records.change(services.RECORD, lambda r: r["radar"].update(at="2026-01-01T00:00:00+00:00"), empty={})
    data = services.report()
    assert radar(data)["state"] == "old" and not data["rain_warning"] and radar(data)["next"]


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
