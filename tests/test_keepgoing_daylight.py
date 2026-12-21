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
