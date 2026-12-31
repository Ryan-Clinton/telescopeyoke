"""A job looked at in the moment between its process ending and its launcher writing down how: still running, then done, never "vanished"."""
import json
import os
import time

import jobs


def test_a_job_just_ended_is_not_called_vanished(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "home", lambda: tmp_path)
    alive = {os.getpid()}
    monkeypatch.setattr(jobs, "running", lambda pid, start=None, boot=None: pid in alive)
    monkeypatch.setattr(jobs, "_launcher_alive", lambda *_: (False, False))
    (tmp_path / "J").mkdir()
    its = {"id": "J", "name": "J", "phase": "running", "pid": -5, "supervisor": os.getpid(), "started": time.time(), "queued": time.time()}
    kept = tmp_path / "J" / "process.json"
    kept.write_text(json.dumps(its))
    assert jobs.look("J")["phase"] == "running"
    alive.clear()
    assert jobs.look("J")["phase"] == "vanished"            # nobody is left to write it
    read, seen = jobs._read, []

    def then_written(path, empty=None):
        got = read(path, empty)
        if path == kept and not seen:
            seen.append(1)
            kept.write_text(json.dumps({**its, "phase": "exited", "exit_code": 0}))
        return got
    monkeypatch.setattr(jobs, "_read", then_written)
    assert jobs.look("J")["phase"] == "done"
