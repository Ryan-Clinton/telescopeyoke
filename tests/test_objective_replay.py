"""The night of 5-6 December 2026 replayed against the objective supervision
(objective.py, jobs.objective_events). That night the owner's first priority
was the Dec reversal proven in the guider; from 02:15 to 04:30 the sky was
clear, the Flaming Star imaging ran healthy, no reversal was tested, and no
event woke the agent. Here the same night must wake it within minutes of
02:15, and keep waking it until a real review is written. No hardware."""
import calendar
import json

import pytest

import jobs
import objective


def t(hhmm):
    h, m = (int(x) for x in hhmm.split(":"))
    return float(calendar.timegm((2026, 12, 6, h, m, 0)))


def job(name, phase="running", kind="finite", argv=(), ended=None):
    return {"id": f"x-{name}", "name": name, "phase": phase, "kind": kind, "argv": list(argv), "ended": ended,
            "events": [], "progress": {}, "stall": None, "log": ""}


def sky(stars, at):
    return {"t": at, "source": "camera", "kind": "clear", "stars": stars}


@pytest.fixture
def night(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    seen = []
    monkeypatch.setattr(jobs, "_sky_seen", lambda now: seen)
    o = objective.open_one(tmp_path, "s", "Dec reversal proven in the guider, or shown not fixable",
                           ["a timed guider reversal north to south", "a timed guider reversal south to north",
                            "three good 300 s frames after"],
                           mode="engineering", tags=["reversal", "dectest", "guidecam", "landmark"], now=t("01:00"),
                           contingencies=[("cloud", "brighter stars first; then the alarm LED next door "
                                                    "(landmark.py, search: the tripod moved north, focus well out)")])
    objective.evidence(tmp_path, "s", "slack the same at 30, 60, 120\"/s (dectest)", now=t("01:58"))
    objective.review(tmp_path, "s", "C1 C2 not met: speed tests done; the guider reversal is not yet tested at all",
                     "force a reversal with the guider", now=t("02:00"))
    return tmp_path, seen, o


def kinds(events):
    return {e["kind"] for e in events}


def test_clear_sky_with_imaging_running_wakes_the_agent_at_once(night):
    home, seen, _ = night
    seen.append(sky(300, t("02:15")))
    listing = [job("shoot-IC 405", argv=["./shoot.py", "IC 405", "--guide"])]
    events = jobs.objective_events(listing, t("02:15"), "s")
    clear = [e for e in events if e["kind"] == "clear sky, objective idle"]
    assert clear and "shoot-IC 405" in clear[0]["words"]          # the healthy process doing the wrong work, named
    assert "Dec reversal proven" in clear[0]["words"]               # the owner's words, on the wake-up itself


def test_review_falls_due_within_five_minutes_and_cannot_be_acked(night, monkeypatch):
    home, seen, _ = night
    listing = [job("shoot-IC 405")]
    assert "review due" not in kinds(jobs.objective_events(listing, t("02:04"), "s"))
    due = [e for e in jobs.objective_events(listing, t("02:05"), "s") if e["kind"] == "review due"]
    assert due
    monkeypatch.setattr(jobs, "open_events", lambda **kw: due)
    with pytest.raises(SystemExit):
        jobs.ack(due[0]["id"], "imaging is fine", sid="s")


def test_two_hours_of_imaging_wake_it_every_interval(night):
    home, seen, _ = night
    listing = [job("shoot-IC 405")]
    woken = set()
    now = t("02:15")
    while now < t("04:30"):
        seen.append(sky(300, now))
        woken |= {e["id"] for e in jobs.objective_events(listing, now, "s")}
        now += 60
    # every 5 minutes, both a review due and a clear sky with nothing on the objective
    assert len([i for i in woken if i.startswith("objective:s:clear")]) >= 25
    assert len([i for i in woken if i.startswith("objective:s:review")]) >= 1


def test_a_hollow_review_is_refused(night):
    home, _, _ = night
    with pytest.raises(SystemExit):
        objective.review(home, "s", "all going well", "carry on", now=t("02:20"))


def test_a_review_clears_the_due_until_the_next_interval(night):
    home, _, _ = night
    objective.review(home, "s", "C1 untouched: imaging is not the objective; stopping it for the reversal test now",
                     "guidecam pulse then the south-only run", now=t("02:20"))
    events = jobs.objective_events([], t("02:24"), "s")
    assert "review due" not in kinds(events)
    assert "review due" in kinds(jobs.objective_events([], t("02:25"), "s"))


def test_work_on_the_objective_is_not_called_idle(night):
    home, seen, _ = night
    seen.append(sky(300, t("02:20")))
    listing = [job("step-Fast Dec reversal on the guider: south", argv=["./shoot.py", "--dec-one-way", "south"])]
    assert "clear sky, objective idle" not in kinds(jobs.objective_events(listing, t("02:20"), "s"))


def test_a_finished_step_of_the_objective_wakes_it_even_when_it_succeeded(night):
    home, _, _ = night
    listing = [job("step-Dec slack at 120\"/s", phase="done", argv=["./mount.py", "dectest"], ended=t("01:58"))]
    assert "objective step done" in kinds(jobs.objective_events(listing, t("02:01"), "s"))


def test_an_unreadable_objective_is_a_monitoring_fault_not_silence(night):
    home, _, _ = night
    objective.path(home, "s").write_text("{not json", encoding="utf-8")
    assert "monitoring fault" in kinds(jobs.objective_events([], t("02:30"), "s"))


def test_cloud_is_not_called_idle_clear_sky(night):
    home, seen, _ = night
    seen.append(sky(2, t("05:10")))
    assert "clear sky, objective idle" not in kinds(jobs.objective_events([job("x")], t("05:10"), "s"))


def test_closed_objective_is_quiet(night):
    home, seen, _ = night
    objective.close(home, "s", "set-aside", "the owner set it aside until January 2027", now=t("07:30"))
    seen.append(sky(300, t("08:00")))
    assert jobs.objective_events([job("x")], t("08:00"), "s") == []
    assert json.loads(objective.path(home, "s").read_text())["status"] == "set-aside"


def test_cloud_with_the_owners_fallback_unused_wakes_the_agent_with_it(night):
    """05:00-06:30: cloud; the owner's fallback for cloud (the alarm LED) was
    given before bed and not used. Here it is due within ten minutes of the
    cloud and names the fallback, and repeats until worked on."""
    home, seen, _ = night
    listing = [job("step-Wait for a guide star", argv=["./skywatch.py", "--until", "06:30"])]
    now, woken = t("05:00"), []
    while now < t("06:30"):
        seen.append(sky(2, now))
        woken += [e for e in jobs.objective_events(listing, now, "s") if e["kind"] == "cloud, contingency due"]
        now += 60
    assert woken and woken[0]["at"] <= t("05:10")
    assert "alarm LED" in woken[0]["words"]
    assert len({e["id"] for e in woken}) >= 15         # every 5 minutes, not once


def test_working_the_fallback_quiets_the_cloud_event(night):
    home, seen, _ = night
    for m in range(0, 15):
        seen.append(sky(1, t("05:00") + 60 * m))
    listing = [job("landmark lash on the alarm", argv=["./landmark.py", "lash", "alarm", "--rate", "120"])]
    assert "cloud, contingency due" not in kinds(jobs.objective_events(listing, t("05:14"), "s"))


def test_a_short_cloud_is_not_yet_a_contingency(night):
    home, seen, _ = night
    seen += [sky(300, t("05:00")), sky(3, t("05:05"))]
    assert "cloud, contingency due" not in kinds(jobs.objective_events([], t("05:08"), "s"))


def test_a_long_review_naming_no_criterion_is_refused(night):
    home, _, _ = night
    with pytest.raises(SystemExit):
        objective.review(home, "s", "Everything appears to be progressing very well.", "Continue current imaging.",
                         now=t("02:20"))


def test_a_review_whose_next_step_never_happens_wakes_the_agent(night):
    home, seen, _ = night
    seen.append(sky(300, t("02:20")))
    objective.review(home, "s", "C1 untouched: stopping the imaging for the reversal test",
                     "guidecam pulse then the south run", now=t("02:20"))
    listing = [job("shoot-IC 405", argv=["./shoot.py", "IC 405"])]
    assert "next step not taken" not in kinds(jobs.objective_events(listing, t("02:24"), "s"))
    late = [e for e in jobs.objective_events(listing, t("02:25"), "s") if e["kind"] == "next step not taken"]
    assert late and "guidecam pulse" in late[0]["words"]
    listing.append(job("guidecam pulse", argv=["./guidecam.py", "pulse"]))
    assert "next step not taken" not in kinds(jobs.objective_events(listing, t("02:26"), "s"))


def test_a_tag_inside_another_word_does_not_count():
    o = {"tags": ["dec"]}
    assert not objective.tagged({"name": "decode-video", "argv": []}, o)
    assert objective.tagged({"name": "x", "argv": ["./mount.py", "dec", "3"]}, o)


def test_no_camera_look_is_said(night):
    home, seen, _ = night
    assert "sky unobserved" in kinds(jobs.objective_events([], t("02:30"), "s"))


def test_a_second_objective_over_an_open_one_is_refused(night):
    home, _, _ = night
    with pytest.raises(SystemExit):
        objective.open_one(home, "s", "pretty pictures", ["C"], now=t("03:00"))


def test_met_needs_evidence_and_a_reason(tmp_path):
    objective.open_one(tmp_path, "s", "w", ["c"], now=t("01:00"))
    with pytest.raises(SystemExit):
        objective.close(tmp_path, "s", "met", "all the criteria were shown on the sky", now=t("02:00"))
    with pytest.raises(SystemExit):
        objective.close(tmp_path, "s", "blocked", "cloud", now=t("02:00"))


def test_handover_takes_the_objective_with_the_jobs(night, monkeypatch):
    home, _, _ = night
    (home / "j1").mkdir()
    (home / "j1" / "process.json").write_text(json.dumps({"session": "s"}))
    jobs.adopt("s", "fresh")
    o = objective.load(home, "fresh")
    assert o and "alarm LED" in objective.brief(o) and objective.load(home, "s") is None
    assert "Dec reversal proven" in jobs.objective_events([], t("02:30"), "fresh")[0]["words"]


def test_two_sessions_never_share_an_event(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "_sky_seen", lambda now: [])
    objective.open_one(tmp_path, "aaaaaaaa1", "a", ["c"], now=t("01:00"))
    objective.open_one(tmp_path, "bbbbbbbb2", "b", ["c"], now=t("01:00"))
    ids_a = {e["id"] for e in jobs.objective_events([], t("02:00"), "aaaaaaaa1")}
    ids_b = {e["id"] for e in jobs.objective_events([], t("02:00"), "bbbbbbbb2")}
    assert ids_a and not ids_a & ids_b


def test_watchdog_tells_the_phone_once_when_the_agent_goes_quiet(night):
    home, _, _ = night
    sent = []
    assert objective.watchdog(home, now=t("02:14"), send=sent.append) == []      # 14 min: not yet 3 intervals
    objective.watchdog(home, now=t("02:16"), send=sent.append)
    objective.watchdog(home, now=t("02:40"), send=sent.append)
    assert len(sent) == 1 and "Dec reversal proven" in sent[0]


def test_end_to_end_the_stop_hook_and_the_waiter_carry_the_event(night, monkeypatch, capsys):
    """The pieces that reach the agent: the Stop hook refuses to end the turn
    and the background waiter prints the event, from the same records."""
    import importlib.util
    import sys
    home, seen, _ = night
    seen.append(sky(300, t("02:15")))
    listing = [job("shoot-IC 405", argv=["./shoot.py", "IC 405"])]
    monkeypatch.setattr(jobs, "look_all", lambda now=None: listing)
    monkeypatch.setattr(jobs, "_acked", lambda: {})
    monkeypatch.setattr(jobs, "armed", lambda sid, now: True)
    monkeypatch.setattr(jobs, "active_own", lambda listing, sid: [])
    monkeypatch.setattr(jobs.time, "time", lambda: t("02:15"))
    spec = importlib.util.spec_from_file_location("keepgoing", "/".join(__file__.split("/")[:-2])
                                                  + "/.claude/hooks/keepgoing.py")
    keepgoing = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(keepgoing)
    why = keepgoing.reason("s", now=t("02:15"))
    assert "clear sky, objective idle" in why and keepgoing.reason.objective
    monkeypatch.setattr(jobs, "_waiter", lambda *a: None)
    monkeypatch.setattr(jobs, "_code_changed", lambda *a: False)
    jobs.wait_event(sid="s", every=0)
    assert "clear sky, objective idle" in capsys.readouterr().out
    assert sys.modules["jobs"] is jobs
