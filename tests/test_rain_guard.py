"""The rain watch is started by code whenever the kit is plugged in
(17 December 2026: none ran all night and a stale kitwatch "in" record let
the rain be waved off). Whatever kitwatch recorded, plugged in is exposed."""
import schedule


def _guard(present, procs=()):
    started = []
    schedule.rain_guard(say=lambda *_: None, launch=lambda name, cmd, **kw: started.append(cmd) or "job",
                        processes=lambda: list(procs), present=lambda: present, room="Daddy Bedroom")
    return started


def test_plugged_in_starts_a_watch_that_wakes():
    (cmd,) = _guard({"10c4:ea60"})
    assert "--wake" in cmd and "--flash" in cmd and "Daddy Bedroom" in cmd


def test_a_stale_in_record_does_not_stop_it(monkeypatch):
    import kitwatch
    monkeypatch.setattr(kitwatch, "status", lambda: {"state": "in", "since": 0})
    assert _guard({"10c4:ea60"})


def test_none_plugged_in_starts_none():
    assert not _guard(set())


def test_one_already_running_is_not_doubled():
    assert not _guard({"10c4:ea60"}, procs=[(1, ["python3", "./rain.py", "--watch", "--wake"])])


def test_the_systemd_guard_starts_a_missing_watch_and_says_so(monkeypatch):
    sent = []
    monkeypatch.setattr(schedule, "rain_guard", lambda say=print: "job")
    schedule.guard(say=lambda *_: None, send=sent.append, now=0)
    assert sent and "rain watch" in sent[0]
