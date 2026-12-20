"""The repeat guard counts a schedule step by its own command."""
import json
import time

import jobs


def _step(star):
    return ["python3", "/x/schedule.py", "backstop", "--kill-after", "120", star, "3414", "--",
            "./shoot.py", star, "--exposure", "16"]


def test_steps_are_counted_by_the_command_inside(monkeypatch, tmp_path):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    monkeypatch.setattr(jobs, "look", lambda _: {"phase": "failed", "pid": 1})
    stamp = time.strftime("%Y%m%d-%H%M%S", time.gmtime(time.time() - 60))
    for n, star in enumerate(("A", "A", "B")):
        folder = tmp_path / f"{stamp}-step-{star}-{n}"
        folder.mkdir()
        (folder / "argv.json").write_text(json.dumps({"argv": _step(star)}), encoding="utf-8")
    assert len(jobs.recent_failures(_step("A"))) == 2        # the same step twice: still refused
    assert len(jobs.recent_failures(_step("B"))) == 1
    assert len(jobs.recent_failures(["./shoot.py", "A"])) == 2     # the same by hand: still refused
    assert jobs.recent_failures(_step("C")) == []
