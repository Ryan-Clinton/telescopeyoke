"""The night planner (docs/night-planner.md), on pretend dates
: no telescope, no network, nothing written outside tmp_path."""
import copy
import json
from datetime import date, datetime, timedelta, timezone

import pytest

import config
import interface
import nightplan
import records
import schedule
import tonight
from planning import nightpage, nightreport

DAY = date(2026, 12, 20)
NOON = datetime(2026, 12, 20, 12, tzinfo=timezone.utc)
UTC = timezone.utc


def t(hour, minute=0, day=20):
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


@pytest.fixture(scope="module")
def cfg():
    c = copy.deepcopy(config.example())
    c["site"].update(latitude=55.0, longitude=-6.5, timezone="Europe/London")
    c["horizon"] = {"min_altitude": 20, "margin": 0, "skyline": []}
    c["guider"] = {}
    return c


@pytest.fixture(scope="module")
def ctx(cfg):
    return nightreport.Context(cfg, DAY, NOON)


def star(ctx, id="m31", **more):
    """M31 that night: up from dark until after midnight."""
    row = dict(id=id, name=id.upper(), kind="patrol", source="a test", question="what is new", ra=10.68, dec=41.27,
               minutes=30, least=10, command=f"./shoot.py {id} --minutes 30")
    return nightreport.candidate(ctx, **{**row, **more})


def report(ctx, rows, made=NOON):
    cond = {"sunset": t(16), "sunrise": t(8, 50, 21), "darkness": {"level": "astronomical", "start": t(18, 20), "end": t(6, 30, 21)},
            "skyline": {"doubts": []},
            "moon": {"illumination": 86, "rise": None, "set": None,
                     "hours": [{"time": t(19), "altitude_deg": 47.6, "ra": 40.0, "dec": 20.0}]}}
    r = {"evening": "2026-12-20", "made": made, "site": {"name": "Test", "timezone": "Europe/London"}, "later_night": False,
         "conditions": cond, "candidates": rows, "sources": [{"name": "a feed", "state": "missing", "from": None, "why": "down"}],
         "costs": None, "inputs": {}, "facts": nightplan.digest({})}
    return json.loads(json.dumps(r, default=nightreport.plain))


def brief(*targets, also=()):
    return {"facts": nightplan.digest({}), "replaces": None, "assessment": "Bright Moon until dawn.", "night": ["The Moon is up."], "changes": [{"when": "An hour only", "do": "M31."}], "also": list(also),
            "targets": [dict(candidate=c, name=c.upper(), what="a galaxy", why=["because"], previous=["nothing yet"], needs=["an hour"],
                             short={"why": "it is high", "done": "nothing", "needs": "an hour"}) for c, _, _ in targets],
            "schedule": [dict(candidate=c, name=c.upper(), start=s, minutes=m, note="first") for c, s, m in targets]}


# --- the report ---

def test_every_clear_spell_is_given():
    hours = [{"time": t(18) + timedelta(hours=i)} for i in range(8)]
    ok = {h["time"] for i, h in enumerate(hours) if i in (0, 1, 4, 5, 6)}
    found = tonight.spells(hours, lambda h: h["time"] in ok)
    assert [(s["from"], s["to"]) for s in found] == [(t(18), t(20)), (t(22), t(1, day=21))]


def test_a_skyline_in_the_way_makes_two_windows(cfg):
    cut = copy.deepcopy(cfg)
    night = nightreport.Context(cut, DAY, NOON, later=False).night
    _, _, az = night.stretches(79.12, 34.36)
    i = int(abs(night.unix - t(23).timestamp()).argmin())
    middle = float(az[i])
    cut["horizon"]["skyline"] = [{"az": 0, "alt": 20}, {"az": middle - 12, "alt": 20}, {"az": middle - 11, "alt": 89},
                                 {"az": middle + 11, "alt": 89}, {"az": middle + 12, "alt": 20}, {"az": 359, "alt": 20}]
    c = nightreport.Context(cut, DAY, NOON)
    row = star(c, "ic405", ra=79.12, dec=34.36)
    assert len(row["windows"]) == 2
    gap = row["windows"][0][1] - timedelta(minutes=20)
    wrong = nightplan.check(brief(("ic405", f"{gap:%H:%M}", 30)), report(c, [row]))
    assert wrong and "is outside" in wrong[0]


def test_behind_the_skyline_is_said(cfg):
    shut = copy.deepcopy(cfg)
    shut["horizon"]["skyline"] = [{"az": 0, "alt": 89}, {"az": 180, "alt": 89}, {"az": 359, "alt": 89}]
    assert star(nightreport.Context(shut, DAY, NOON))["state"] == "behind the skyline"
    assert star(nightreport.Context(cfg, DAY, NOON))["state"] == "possible"


def test_midnight_and_the_clocks_changing():
    r = {"evening": "2026-10-24", "site": {"timezone": "Europe/London"}}       # they go back at 02:00 that night
    a, b = nightplan.moment("23:30", r), nightplan.moment("03:00", r)
    assert (b.timestamp() - a.timestamp()) / 3600 == 4.5


def test_an_event_too_short_cannot_be_a_step(ctx):
    late = (t(0, day=21), t(6, day=21), t(3, day=21), {"what": "an eclipse"})
    c = star(ctx, event=late, least=300)
    assert c["state"] == "too short"
    assert nightplan.check(brief(("m31", "00:00", 300)), report(ctx, [c]))


def test_one_source_failing_never_loses_the_rest(cfg, monkeypatch):
    def down(*_):
        raise OSError("no route")
    monkeypatch.setattr(nightreport, "programmes", down)
    monkeypatch.setattr(nightreport, "pictures_wanted", lambda ctx: [])
    rep = tonight.build(config.example(), DAY, offline=True, demo=True)
    monkeypatch.setattr(tonight, "build", lambda *a, **k: rep)
    r = nightreport.gather(config.example(), DAY, demo=True, now=NOON)
    records.check(r, "nightplan")
    assert any(s["state"] == "missing" and "no route" in s["why"] for s in r["sources"])


def test_no_forecast_is_fetched(monkeypatch):
    from planning import demo

    def asked(*_a, **_k):
        raise AssertionError("the planner asked for the weather")
    monkeypatch.setattr(demo, "weather", asked)
    assert tonight.build(config.example(), demo=True, weather=False)["weather"] is None
    seen = {}

    def build(*_a, **k):
        seen.update(k)
        raise OSError("stop here")
    monkeypatch.setattr(tonight, "build", build)
    with pytest.raises(OSError):
        nightreport.gather(config.example(), demo=True, now=NOON)
    assert seen["weather"] is False


# --- pictures ---

def test_a_filter_never_shot_shows_nothing_and_what_is_wanted(tmp_path):
    from planning import pictures
    p = {"target": "IC 405", "filters": {"OIII": {"add_minutes": [180, 240]}, "Ha": {"more": True}}}
    rows = {r["filter"]: r for r in pictures.progress(p, tmp_path)}
    assert rows["OIII"]["added"] == 0 and rows["OIII"]["wanted"] == "3 to 4 hours more"
    assert rows["Ha"]["wanted"] == "more, no amount set" and rows["Ha"]["state"] == "wanted"


def test_colours_are_a_step_each_and_a_run_marked_out_does_not_count(ctx, tmp_path, monkeypatch):
    from datetime import date
    from planning import pictures
    aim = {"target": "IC 405", "aim": "RGB", "since": date(2026, 12, 15), "sky": "1", "filters": {"RGB": {"add_minutes": 60}}}
    monkeypatch.setattr(pictures, "aims", lambda: [aim])
    rows = nightreport.pictures_wanted(ctx)
    assert [r["name"] for r in rows] == ["IC 405 in R", "IC 405 in G", "IC 405 in B"]
    assert all("--blocks" not in r["command"] and "--minutes 20" in r["command"] for r in rows)
    assert pictures.sky_of("IC405") == "1" and pictures.sky_of("M31") == "rbf"
    run = tmp_path / "frames" / "IC405" / "20261217-000825"
    run.mkdir(parents=True)
    monkeypatch.setattr(pictures, "_band", lambda s: "OIII")
    (run / "restack.json").write_text(json.dumps({"summary": {"total_exposure_s": 1800}}))
    assert pictures.kept_since("IC 405", aim["since"], tmp_path) == {"OIII": 30}
    (run / "not-for-pictures").write_text("aimed 26' east")
    assert pictures.kept_since("IC 405", aim["since"], tmp_path) == {}


# --- the briefing ---

def test_targets_that_fit_only_without_their_overheads_are_refused(ctx):
    r = report(ctx, [star(ctx), star(ctx, "m33", ra=23.46, dec=30.66)])
    assert any("over M33" in w for w in nightplan.check(brief(("m31", "19:00", 30), ("m33", "19:31", 20)), r))
    assert not nightplan.check(brief(("m31", "19:00", 30), ("m33", "19:50", 20)), r)


def test_a_briefing_is_checked_then_shown(ctx, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(nightplan, "inputs", dict)
    r = report(ctx, [star(ctx), star(ctx, "m33", ra=23.46, dec=30.66)])
    path = tmp_path / "brief.json"
    path.write_text(json.dumps(brief(("m99", "19:00", 30))))
    with pytest.raises(interface.Refusal, match="m99 is not in tonight's facts"):
        nightplan.publish(path, r)
    assert not (tmp_path / "cache").exists()
    b = brief(("m31", "19:00", 30))
    assert any("not among the targets" in w for w in nightplan.check({**b, "targets": []}, r))
    path.write_text(json.dumps(brief(("m31", "19:00", 30), also=[{"candidate": "m33", "why": "The <Moon> is close."}])))
    page = nightpage.page(r, nightplan.publish(path, r))
    assert "Bright Moon until dawn." in page and "The &lt;Moon&gt; is close." in page and page.index("M31") < page.index("What else there is")
    assert "it is high" in page[page.index("<table>"):page.index("</table>")] and "<img" not in page
    assert "<b>19:00</b> to 19:" in page and "Not far from the Moon" in page and "Best time" in page
    assert "not written yet" in nightpage.page(r, None)


@pytest.fixture
def asked_for(tmp_path, monkeypatch):
    """What is asked of the telescope, to be changed under a briefing."""
    now = {"the picture aim for M33": "a", "the request for ssy-1": "b"}
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(nightplan, "inputs", lambda: dict(now))
    return now


def put(tmp_path, r, **more):
    path = tmp_path / "brief.json"
    path.write_text(json.dumps({**brief(("m31", "19:00", 30)), "facts": r["facts"], **more}))
    return nightplan.publish(path, r)


def facts(ctx, now):
    return report(ctx, [star(ctx)]) | {"inputs": dict(now), "facts": nightplan.digest(now)}


def test_a_changed_aim_or_request_marks_the_page(ctx, tmp_path, asked_for):
    r = facts(ctx, asked_for)
    b = put(tmp_path, r)
    assert nightplan.outdated(r, b, NOON) == [] and "out of date" not in nightpage.page(r, b)
    asked_for.update({"the picture aim for M33": "c", "the request for ssy-2": "d"})
    del asked_for["the request for ssy-1"]
    why = nightplan.outdated(r, b, NOON)
    assert why == ["the request for ssy-2 is new", "the picture aim for M33 has changed", "the request for ssy-1 is gone"]
    assert "out of date" in nightpage.page(r, b, why) and "The request for ssy-2 is new" in nightpage.page(r, b, why)
    # Fresh facts under the old words do not clear it, which is how it was missed.
    assert nightplan.outdated(facts(ctx, asked_for), b, NOON) == why
    assert nightplan.outdated(r, b, t(12, day=21)) == ["that night is over"]


def test_a_briefing_from_before_this_is_out_of_date(ctx, asked_for):
    assert nightplan.outdated(facts(ctx, asked_for), {"written": "2026-12-20T11:32+00:00"}, NOON)
    assert nightplan.outdated(facts(ctx, asked_for), None, NOON) == []


def test_an_older_session_cannot_overwrite_a_newer_briefing(ctx, tmp_path, asked_for):
    old = facts(ctx, asked_for)
    first = put(tmp_path, old)
    second = put(tmp_path, old, replaces=first["written"])
    for stale in (None, first["written"]):
        with pytest.raises(interface.Refusal, match="replaces"):
            put(tmp_path, old, replaces=stale)
    asked_for["the request for ssy-2"] = "d"
    with pytest.raises(interface.Refusal, match="has changed since the facts"):
        put(tmp_path, old, replaces=second["written"])
    new = facts(ctx, asked_for)
    with pytest.raises(interface.Refusal, match="written from facts"):
        put(tmp_path, new, facts=old["facts"], replaces=second["written"])
    assert records.read(nightplan.folder("2026-12-20") / "briefing.json") == second


def test_the_real_aims_and_requests_are_watched(tmp_path, monkeypatch):
    import askedfor
    import obligations
    from planning import pictures
    monkeypatch.setattr(pictures, "FILE", config.ROOT / "programmes" / "pictures" / "aims.toml")     # the author's own
    (tmp_path / "requests").mkdir()
    one = tmp_path / "requests" / "ssy-1.json"
    one.write_text("{}")
    monkeypatch.setattr(askedfor, "folder", lambda cfg=None: tmp_path)
    monkeypatch.setattr(obligations, "open_ones", lambda: [{"what": "M31 again", "why": "short", "until": "2026-12-22"}])
    was = nightplan.inputs()
    assert {"the request for ssy-1", "the picture aim for M33", "the programme m31-novae", "the follow-up: M31 again"} <= set(was)
    one.write_text('{"g": 12}')
    assert [k for k, v in nightplan.inputs().items() if was[k] != v] == ["the request for ssy-1"]


def test_the_server_marks_it_as_it_is_opened(ctx, tmp_path, asked_for, monkeypatch):
    import functools
    import threading
    from http.server import ThreadingHTTPServer
    import serve
    monkeypatch.setattr(nightplan, "datetime", type("Clock", (datetime,), {"now": classmethod(lambda c, tz=None: NOON.astimezone(tz))}))
    r = facts(ctx, asked_for)
    records.write(nightplan.folder(r["evening"]) / "report.json", r)
    b = put(tmp_path, r)
    (tmp_path / "web").mkdir()
    monkeypatch.setattr(serve.Handler, "log_message", lambda *a: None)
    web = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(serve.Handler, directory=str(tmp_path / "web")))
    threading.Thread(target=web.serve_forever, daemon=True).start()
    try:
        assert nightplan.served(b["written"], web.server_port) is True
        assert nightplan.served("another", web.server_port) is False
        asked_for["the request for ssy-2"] = "d"
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{web.server_port}/planning.html") as got:
            assert "The request for ssy-2 is new" in got.read().decode()
    finally:
        web.shutdown()
        web.server_close()


def test_fill_never_offers_a_star_asked_for(monkeypatch):
    from planning import programmeplan
    window = [t(18, 20), t(23)]
    ours = {"programme": "m31-novae", "field": "M31", "minutes": 20, "command": "./patrol.py m31-novae", "window": window}
    theirs = {"programme": "ssy-1", "field": "SSY", "minutes": 20, "command": "./shoot.py ssy-1", "window": window, "request": "them"}
    monkeypatch.setattr(programmeplan, "discovery_tonight", lambda *a, **k: [theirs, ours])
    assert [o["id"] for o in schedule.offers()] == ["m31-novae"]


# --- the kit ---

def test_the_kit_outside_and_set_up_is_ready_to_begin(monkeypatch):
    import readiness
    state = {"outside": "ok", "clock": "ok", "camera": "ok", "focus": "ok", "polar": "ok", "home": "ok", "imaging": "NOT"}
    for k in state:
        monkeypatch.setattr(readiness, f"check_{k}", lambda *a, k=k, **kw: {"check": k, "state": state[k], "detail": k})
    monkeypatch.setattr(readiness, "waivers", lambda *a, **k: {})
    assert readiness.stage(cooled=True)["stage"] == "ready"
    state["focus"] = "NOT"
    got = readiness.stage(cooled=True)
    assert got["stage"] == "setting up" and [c["check"] for c in got["left"]] == ["focus"]
    state["outside"] = "NOT"
    assert readiness.stage(cooled=True)["stage"] == "indoors"


@pytest.mark.parametrize("camera, waits", [({"cooled": True}, False), ({"cooled": True, "tec_target": -5}, True), ({"cooled": False, "tec_target": -5}, False)])
def test_a_cooled_camera_nothing_here_cools_does_not_hold_the_night(monkeypatch, camera, waits):
    import readiness
    for k in ("outside", "clock", "camera", "focus", "polar", "home", "imaging"):
        monkeypatch.setattr(readiness, f"check_{k}", lambda *a, k=k, **kw: {"check": k, "state": "NOT" if k == "camera" else "ok", "detail": k})
    monkeypatch.setattr(readiness, "waivers", lambda *a, **k: {})
    monkeypatch.setattr(readiness.config, "hardware", lambda: {"camera": camera})
    assert readiness.stage()["ready"] is not waits


def test_a_picture_in_progress_left_out_is_refused(ctx):
    """Every picture in progress that can be seen is a target or under also
    (21 December 2026)."""
    r = report(ctx, [star(ctx), star(ctx, "picture-m33-l", kind="picture in progress", ra=23.46, dec=30.66)])
    assert any("picture-m33-l" in w for w in nightplan.check(brief(("m31", "19:00", 30)), r))
    named = brief(("m31", "19:00", 30), also=[{"candidate": "picture-m33-l", "why": "M31 first tonight."}])
    assert not any("picture-m33-l" in w for w in nightplan.check(named, r))
