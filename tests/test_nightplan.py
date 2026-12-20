"""The night planner (docs/night-planner.md, section 10), on pretend dates
and forecasts: no telescope, no network, nothing written outside tmp_path."""
import copy
import json
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

import config
import interface
import jobs
import nightplan
import objective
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
    return nightreport.Context(cfg, DAY, NOON, spells=[(t(19), t(21)), (t(23), t(2, day=21))])


def star(ctx, id="m31", **more):
    """M31 that night: up from dark until after midnight."""
    row = dict(id=id, name=id.upper(), kind="patrol", source="a test", question="what is new", ra=10.68, dec=41.27,
               minutes=30, least=10, command=f"./shoot.py {id} --minutes 30")
    return nightreport.candidate(ctx, **{**row, **more})


def report(ctx, rows, made=NOON):
    cond = {"sunset": t(16), "sunrise": t(8, 50, 21), "darkness": {"level": "astronomical", "start": t(18, 20), "end": t(6, 30, 21)},
            "verdict": "GO", "notes": [], "mean_cloud": 20, "hours": [], "now": None, "skyline": {"doubts": []},
            "moon": {"illumination": 86, "rise": None, "set": None, "hours": []},
            "spells": [{"from": a, "to": b} for a, b in ctx.spells or []]}
    r = {"evening": "2026-12-20", "made": made, "site": {"name": "Test", "timezone": "Europe/London"}, "later_night": False,
         "conditions": cond, "candidates": rows, "sources": [{"name": "a feed", "state": "missing", "from": None, "why": "down"}],
         "costs": None}
    return json.loads(json.dumps(r, default=nightreport.plain))


def plan(steps=(), fallbacks=(), left_out=(), objective_="Novae in M31"):
    return {"objective": objective_, "criteria": ["M31 searched to G 19"], "summary": "One patrol.",
            "steps": [dict(candidate=c, start=s, minutes=m, why="because") for c, s, m in steps],
            "fallbacks": [{"condition": None, "candidates": [], "do": "wait", **f} for f in fallbacks], "left_out": list(left_out)}


@pytest.fixture
def house(tmp_path, monkeypatch, ctx):
    """A data folder with tonight's report in it, and an agent's session."""
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "me")
    rows = [star(ctx), star(ctx, "m33", ra=23.46, dec=30.66), star(ctx, "ssy-1", asked_by="another project", kind="asked for")]
    records.write(tmp_path / "cache/nightplan/2026-12-20/report.json", report(ctx, rows), schema="nightplan")
    return tmp_path


def propose(tmp_path, **more):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps(plan(**more)))
    return nightplan.recommend(path, "2026-12-20", NOON)


# --- the report ---

def test_every_clear_spell_is_given():
    hours = [{"time": t(18) + timedelta(hours=i)} for i in range(8)]
    ok = {h["time"] for i, h in enumerate(hours) if i in (0, 1, 4, 5, 6)}
    found = tonight.spells(hours, lambda h: h["time"] in ok)
    assert [(s["from"], s["to"]) for s in found] == [(t(18), t(20)), (t(22), t(1, day=21))]


def test_a_candidate_is_cut_to_each_clear_spell(ctx):
    c = star(ctx)
    assert c["state"] == "possible" and len(c["in_clear"]) == 2
    r = report(ctx, [c])
    for start in ("19:05", "23:10"):
        assert not nightplan.check(plan([("m31", start, 20)]), r, NOON)[1]


def test_a_skyline_in_the_way_makes_two_windows(cfg):
    cut = copy.deepcopy(cfg)
    night = nightreport.Context(cut, DAY, NOON, later=False).night
    _, _, az = night.stretches(79.12, 34.36)
    i = int(abs(night.unix - t(23).timestamp()).argmin())
    middle = float(az[i])
    cut["horizon"]["skyline"] = [{"az": 0, "alt": 20}, {"az": middle - 12, "alt": 20}, {"az": middle - 11, "alt": 89},
                                 {"az": middle + 11, "alt": 89}, {"az": middle + 12, "alt": 20}, {"az": 359, "alt": 20}]
    c = nightreport.Context(cut, DAY, NOON, spells=[(t(18), t(6, day=21))])
    row = star(c, "ic405", ra=79.12, dec=34.36)
    assert len(row["windows"]) == 2
    gap = row["windows"][0][1] - timedelta(minutes=20)
    wrong = nightplan.check(plan([("ic405", f"{gap:%H:%M}", 30)]), report(c, [row]), NOON)[1]
    assert wrong and "outside its windows" in wrong[0]


def test_behind_the_skyline_is_not_the_same_as_cloud(cfg):
    shut = copy.deepcopy(cfg)
    shut["horizon"]["skyline"] = [{"az": 0, "alt": 89}, {"az": 180, "alt": 89}, {"az": 359, "alt": 89}]
    assert star(nightreport.Context(shut, DAY, NOON, spells=[(t(18), t(6, day=21))]))["state"] == "behind the skyline"
    assert star(nightreport.Context(cfg, DAY, NOON, spells=[]))["state"] == "not while clear"


def test_midnight_and_the_clocks_changing():
    r = {"evening": "2026-10-24", "site": {"timezone": "Europe/London"}}       # they go back at 02:00 that night
    a, b = nightplan.moment("23:30", r), nightplan.moment("03:00", r)
    assert (b.timestamp() - a.timestamp()) / 3600 == 4.5
    zone = ZoneInfo("Europe/London")
    assert nightplan.this_evening({"site": {"timezone": "Europe/London"}}, datetime(2026, 12, 21, 2, tzinfo=zone)) == "2026-12-20"
    assert nightplan.this_evening({"site": {"timezone": "Europe/London"}}, datetime(2026, 12, 21, 12, 1, tzinfo=zone)) == "2026-12-21"


def test_a_dated_event_not_chosen_must_be_explained(ctx):
    event = (t(19, 30), t(20, 30), t(20), {"what": "an eclipse"})
    r = report(ctx, [star(ctx, "a", event=event, least=30), star(ctx, "b", event=event, least=30)])
    _, wrong, warn = nightplan.check(plan([("a", "19:10", 30)]), r, NOON)
    assert not wrong and any(w.startswith("b: a dated event") for w in warn)
    _, _, warn = nightplan.check(plan([("a", "19:10", 30)], left_out=[{"candidate": "b", "why": "it comes again"}]), r, NOON)
    assert not any("dated" in w for w in warn)


def test_an_event_too_short_cannot_be_a_step(ctx):
    late = (t(0, day=21), t(6, day=21), t(3, day=21), {"what": "an eclipse"})
    c = star(ctx, event=late, least=300)
    assert c["state"] == "too short"
    assert nightplan.check(plan([("m31", "00:00", 300)]), report(ctx, [c]), NOON)[1]


def test_every_candidate_with_a_window_has_a_best_time_and_why(ctx, cfg):
    c = star(ctx)
    assert c["best"]["why"] and c["best"]["if_clear"]["why"]
    late = nightreport.Context(cfg, DAY, NOON, spells=[(t(22), t(23, 30))])
    b = star(late)["best"]
    assert b["start"] != b["if_clear"]["start"] and t(22) <= b["if_clear"]["start"]
    assert "while clear is forecast; by the sky alone" in nightpage.best_line(json.loads(json.dumps({"best": b}, default=nightreport.plain)))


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
    assert any(c["kind"] == "new picture" for c in r["candidates"])


# --- pictures ---

def test_a_filter_never_shot_shows_nothing_and_what_is_wanted(tmp_path):
    from planning import pictures
    p = {"target": "IC 405", "filters": {"OIII": {"add_minutes": [180, 240]}, "Ha": {"more": True}}}
    rows = {r["filter"]: r for r in pictures.progress(p, tmp_path)}
    assert rows["OIII"]["added"] == 0 and rows["OIII"]["wanted"] == "3 to 4 hours more"
    assert rows["Ha"]["wanted"] == "more, no amount set" and rows["Ha"]["state"] == "wanted"


# --- the check ---

def test_steps_that_fit_only_without_their_overheads_are_refused(ctx):
    r = report(ctx, [star(ctx), star(ctx, "m33", ra=23.46, dec=30.66)])
    assert any("overlap" in w for w in nightplan.check(plan([("m31", "19:00", 30), ("m33", "19:31", 20)]), r, NOON)[1])
    assert not nightplan.check(plan([("m31", "19:00", 30), ("m33", "19:50", 20)]), r, NOON)[1]


def test_a_step_needs_a_command_that_observes(ctx):
    r = report(ctx, [star(ctx, command="./mount.py point 10.6 41.2")])
    assert any("no command observes it" in w for w in nightplan.check(plan([("m31", "19:05", 20)]), r, NOON)[1])


def test_a_fallback_must_be_in_the_report(house):
    with pytest.raises(interface.Refusal, match="m99 is not in the current report"):
        propose(house, steps=[("m31", "19:05", 20)], fallbacks=[{"when": "cloud", "candidates": ["m99"]}])
    assert nightplan.revisions("2026-12-20") == []


def test_a_night_with_no_clear_sky_can_have_no_steps(house):
    assert propose(house)["steps"] == []


def test_a_step_across_the_meridian_is_said(ctx):
    c = star(ctx)
    at = c["meridian"]
    assert abs((at - c["highest"]["at"]).total_seconds()) <= 1200          # it is highest on the meridian
    start = at - timedelta(minutes=15)
    r = report(ctx, [c])
    assert any("crosses the meridian" in w for w in nightplan.check(plan([("m31", f"{start:%H:%M}", 30)]), r, NOON)[2])
    assert not any("meridian" in w for w in nightplan.check(plan([("m31", "23:10", 20)]), r, NOON)[2])


def test_an_old_report_is_said(ctx):
    r = report(ctx, [star(ctx)])
    assert any("4.0 h old" in w for w in nightplan.check(plan(), r, NOON + timedelta(hours=4))[2])


# --- agreeing ---

def agree(number=None, words="yes, go with that"):
    return nightplan.agree(words, "2026-12-20", number, NOON)


def test_a_newer_proposal_leaves_the_agreed_plan_in_force(house):
    propose(house, steps=[("m31", "19:05", 20)])
    assert nightplan.agreed("2026-12-20") is None
    agree()
    propose(house, steps=[("m33", "19:05", 20)], objective_="M33 instead")
    assert nightplan.agreed("2026-12-20")["revision"] == 1
    assert nightplan.agreed(now=t(2, day=21).replace(tzinfo=None))["revision"] == 1        # a session restarted at 02:00
    assert nightplan.agreed(now=t(13, day=21).replace(tzinfo=None)) is None                # the next night
    assert objective.load(jobs.home(), "me")["words"] == "Novae in M31"
    page = nightpage.page(nightplan.report_of("2026-12-20"), nightplan.revisions("2026-12-20"))
    assert "The plan: revision 1, agreed" in page and "Proposed, not agreed: revision 2" in page


def test_agreeing_again_keeps_the_objectives_record(house):
    propose(house, steps=[("m31", "19:05", 20)])
    agree()
    objective.evidence(jobs.home(), "me", "M31 reached G 19.2")
    before = (house / "cache/nightplan/2026-12-20/plans.json").read_bytes()
    assert "already agreed" in agree()[1]
    assert (house / "cache/nightplan/2026-12-20/plans.json").read_bytes() == before
    more = plan([("m33", "19:05", 20)], objective_="M33") | {"criteria": ["M33 searched to G 19"]}
    (house / "p.json").write_text(json.dumps(more))
    nightplan.recommend(house / "p.json", "2026-12-20", NOON)
    agree()
    o = objective.load(jobs.home(), "me")
    assert o["criteria"] == ["M31 searched to G 19", "M33 searched to G 19"] and o["dropped"] == ["C1"]
    assert o["evidence"][0]["words"] == "M31 reached G 19.2" and o["plan"]["revision"] == 2


def test_other_work_open_or_a_failed_objective_agrees_nothing(house, monkeypatch):
    propose(house, steps=[("m31", "19:05", 20)])
    with monkeypatch.context() as m:
        def broken(*a, **k):
            raise OSError("disk full")
        m.setattr(objective, "open_one", broken)
        with pytest.raises(OSError):
            agree()
    assert nightplan.agreed("2026-12-20") is None
    objective.open_one(jobs.home(), "me", "mend the Dec drive", ["no slack"])
    with pytest.raises(interface.Refusal, match="mend the Dec drive"):
        agree()
    assert nightplan.agreed("2026-12-20") is None


def test_another_session_holding_the_evening_is_adopted_first(house, monkeypatch):
    propose(house, steps=[("m31", "19:05", 20)])
    agree()
    propose(house, steps=[("m33", "19:05", 20)])
    monkeypatch.setenv("CLAUDE_CODE_SESSION_ID", "another")
    with pytest.raises(interface.Refusal, match="--adopt me"):
        agree()


def test_the_steps_go_into_the_schedule_as_the_objectives_own(house):
    propose(house, steps=[("m31", "19:05", 20)])
    agree()
    step = json.loads((house / "cache/nightplan/2026-12-20/steps.json").read_text())["steps"][0]
    assert step["command"] == ["./shoot.py", "m31", "--minutes", "20"] and step["not_before"] == "19:05"
    o = objective.load(jobs.home(), "me")
    assert objective.tagged({"name": step["label"], "command": step["command"]}, o)


def test_only_agreeing_touches_the_objective(house):
    def state():
        return {p: p.read_bytes() for p in house.rglob("*") if p.is_file() and "nightplan" not in p.parts and p.name != "plan.json"}
    before = state()
    propose(house, steps=[("m31", "19:05", 20)])
    nightplan.say_report(nightplan.report_of("2026-12-20"), nightplan.revisions("2026-12-20"), say=lambda *_: None)
    assert state() == before
    agree()
    assert {p.name.split("-")[0] for p in set(state()) - set(before)} <= {"objective"}


# --- filling a gap ---

def fill(monkeypatch, force, at=t(19, 5)):
    monkeypatch.setattr(nightplan, "agreed", lambda *a, **k: force)
    rows = schedule.offers({}, None)
    return schedule.fill({"steps": []}, at.timestamp(), rows, check=lambda s: None)


def test_fill_offers_only_what_was_agreed(house, monkeypatch):
    propose(house, steps=[("m31", "19:05", 20)], fallbacks=[{"when": "it clears late", "candidates": ["m33"]}])
    force = agree()[0]
    offer = fill(monkeypatch, force)
    assert offer["label"].startswith("m31:") and offer["minutes"] == round(force["steps"][0]["block_minutes"])
    done = {"steps": [{"label": "m31: M31", "status": "done", "command": ["x"], "minutes": 20, "started": 1, "finished": 2}]}
    offer = schedule.fill(done, t(19, 5).timestamp(), schedule.offers({}, None), check=lambda s: None)
    assert offer["label"].startswith("m33:")


def test_fill_never_offers_a_star_asked_for_unless_the_plan_names_it(house, monkeypatch):
    from planning import programmeplan
    window = [t(18, 20), t(23)]
    ours = {"programme": "m31-novae", "field": "M31", "minutes": 20, "command": "./patrol.py m31-novae", "window": window}
    theirs = {"programme": "ssy-1", "field": "SSY", "minutes": 20, "command": "./shoot.py ssy-1", "window": window, "request": "them"}
    monkeypatch.setattr(programmeplan, "discovery_tonight", lambda *a, **k: [theirs, ours])
    assert fill(monkeypatch, None)["label"].startswith("m31-novae:")
    propose(house, steps=[("ssy-1", "19:05", 20)])
    assert fill(monkeypatch, agree()[0])["label"].startswith("ssy-1:")


# --- the kit ---

def test_the_kit_outside_and_set_up_is_ready_to_begin(monkeypatch):
    import readiness
    state = {"outside": "ok", "clock": "ok", "camera": "ok", "focus": "ok", "imaging": "NOT"}
    for k in state:
        monkeypatch.setattr(readiness, f"check_{k}", lambda *a, k=k, **kw: {"check": k, "state": state[k], "detail": k})
    assert readiness.stage(cooled=True)["stage"] == "ready"
    state["focus"] = "NOT"
    got = readiness.stage(cooled=True)
    assert got["stage"] == "setting up" and [c["check"] for c in got["left"]] == ["focus"]
    state["outside"] = "NOT"
    assert readiness.stage(cooled=True)["stage"] == "indoors"
