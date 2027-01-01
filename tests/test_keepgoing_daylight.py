"""The Stop hook's daylight check: owed code jobs while the Sun is up send
the agent back (21 December 2026). No clock or site of the real world."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "keepgoing", Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "keepgoing.py")
keepgoing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(keepgoing)

JOBS = """# Jobs
## Code, no hands needed

- Guider: keep RA across the pier.
- Another job.

## Pictures
- not code
"""


def test_owed_code_in_daylight_sends_back(tmp_path):
    owed = tmp_path / "owner-jobs.md"
    owed.write_text(JOBS)
    up_for_an_hour = lambda t: 10.0 if t.timestamp() < 3600 else -1.0
    why = keepgoing.daylight_work(now=1, sun=up_for_an_hour, path=owed)
    assert "2 code job(s)" in why and "Guider: keep RA" in why and "not code" not in why


def test_no_send_back_after_sunset_or_with_nothing_owed(tmp_path):
    owed = tmp_path / "owner-jobs.md"
    owed.write_text(JOBS)
    assert keepgoing.daylight_work(now=1, sun=lambda t: -5.0, path=owed) == ""
    owed.write_text("# Jobs\n## Code, no hands needed\n\n## Pictures\n- x\n")
    assert keepgoing.daylight_work(now=1, sun=lambda t: 10.0, path=owed) == ""


def test_the_real_sun_is_read(monkeypatch):
    """Every other test here is given its Sun, which hid that the real one could not be asked (to 1 January 2027)."""
    import config
    monkeypatch.setattr(config, "load", lambda: {"site": {"latitude": 51.5, "longitude": 0.0}})
    assert keepgoing.daylight_left(now=1782043200) > 400            # 21 June 2026, noon
    assert keepgoing.daylight_left(now=1782086400) is None          # and midnight


def test_only_a_session_given_ongoing_work_is_sent_to_the_list(monkeypatch):
    import jobs
    monkeypatch.setattr(keepgoing, "daylight_work", lambda now: "code is owed")
    monkeypatch.setattr(jobs, "look_all", lambda now: [])
    monkeypatch.setattr(jobs, "open_events", lambda *a, **k: [])
    monkeypatch.setattr(jobs, "armed", lambda *a: True)
    asked = {"worker": {"done": True, "why": "keep going until they are all done"}, "over": {"until": 10}}
    monkeypatch.setattr(jobs, "busy", asked.get)
    assert "code is owed" in keepgoing.reason("worker", now=100)
    assert keepgoing.reason("asked one question", now=100) == "" == keepgoing.reason("over", now=100)
