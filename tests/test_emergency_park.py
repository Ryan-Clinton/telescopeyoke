"""./ty emergency-park: the scope goes home at once, whatever is running, and
never waits for the camera's warm-up (27 December 2026). No telescope."""
import json
import subprocess
import sys
import time

import config
import emergencypark
import keeper
import mount
import pytest
import records
import schedule


def _busy(monkeypatch, tmp_path):
    """A schedule and a run that ignore Ctrl-C and SIGTERM, the run holding the mount, and a warm-up that takes minutes."""
    stuck = ("import signal, time; signal.signal(2, signal.SIG_IGN); signal.signal(15, signal.SIG_IGN); "
             "print(1, flush=True); time.sleep(60)")
    procs = [subprocess.Popen([sys.executable, "-c", stuck], stdout=subprocess.PIPE) for _ in range(2)]
    for proc in procs:
        proc.stdout.readline()
    monkeypatch.setattr(emergencypark, "STOP_S", 0.3)
    monkeypatch.setattr(emergencypark.host, "alive",
                        lambda pid: any(p.pid == int(pid) and p.poll() is None for p in procs))
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(schedule, "FILE", tmp_path / "schedule.json")
    monkeypatch.setattr(schedule, "stop_guiding", lambda say=None, wait_s=0: "stopped")
    monkeypatch.setattr(mount, "OWNER_FILE", tmp_path / "owner.json")
    (tmp_path / "runner.pid").write_text(str(procs[0].pid))
    records.write(tmp_path / "owner.json", {"pid": procs[1].pid, "what": "shoot.py"}, indent=None)
    schedule.save({"steps": [{"id": "A", "label": "A", "minutes": 30, "status": "running", "pid": procs[1].pid},
                             {"id": "B", "label": "B", "minutes": 30, "status": "queued"}]})
    asked = []
    monkeypatch.setattr(keeper, "running", lambda: True)
    monkeypatch.setattr(keeper, "ask", lambda request, quiet=False: asked.append(request) or time.sleep(30))
    return procs, asked


def test_home_at_once_past_a_stuck_run_and_a_slow_warm_up(monkeypatch, tmp_path):
    procs, asked = _busy(monkeypatch, tmp_path)
    try:
        went = []

        def home():
            went.append([p.poll() is not None for p in procs])
            return 0
        assert emergencypark.park(say=lambda s: None, send=lambda *a, **k: None, home=home, unreachable=lambda: None)
        assert went == [[True, True]]           # both gone before the one move
        assert asked == [("stop", True)]        # the warm-up asked, and never waited for
        assert [s["status"] for s in schedule.load()["steps"]] == ["skipped", "queued"]
    finally:
        for p in procs:
            p.kill()


def test_a_scope_that_cannot_move_is_said_and_the_run_still_stopped(monkeypatch, tmp_path):
    procs, asked = _busy(monkeypatch, tmp_path)
    monkeypatch.setattr(keeper, "ask", lambda request, quiet=False: asked.append(request))
    try:
        sent = []
        assert not emergencypark.park(say=lambda s: None, send=lambda words, **k: sent.append(words),
                                      home=lambda: 1 / 0, unreachable=lambda: "no lead")
        assert "NOT parked: no lead" in sent[0] and asked and all(p.poll() is not None for p in procs)
    finally:
        for p in procs:
            p.kill()


def test_a_move_home_that_fails_is_tried_once_more_then_said(monkeypatch):
    monkeypatch.setattr(emergencypark, "warm", lambda say: None)
    monkeypatch.setattr(emergencypark, "clear_the_mount", lambda say: None)
    monkeypatch.setattr(schedule, "stop_guiding", lambda say=None, wait_s=0: "not running")
    tries, sent = [], []
    assert not emergencypark.park(say=lambda s: None, send=lambda words, **k: sent.append(words),
                                  home=lambda: tries.append(1) or 1, unreachable=lambda: None)
    assert len(tries) == 2 and "NOT parked" in sent[0]


@pytest.mark.parametrize("asked_for,stopped", [(False, []), (True, ["M"])])
def test_a_command_refused_the_mount_never_stops_the_one_that_has_it(monkeypatch, tmp_path, asked_for, stopped):
    """28 December 2026, 05:36: a queued `mount home`, refused, stopped the emergency park."""
    monkeypatch.setattr(mount, "OWNER_FILE", tmp_path / "owner.json")
    monkeypatch.delenv(mount.OWNER_ENV, raising=False)
    holder = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        records.write(tmp_path / "owner.json", {"pid": holder.pid, "what": "mount.py home", "since": time.time()}, indent=None)
        scope, sent = object.__new__(mount.Mount), []
        scope.may_move = mount.claim
        scope.ask = lambda command: sent.append(command[:1].decode()) or b"#"
        scope.tracking = scope.dec_creep = lambda *a: sent.append("off")
        scope.rate = lambda *a: None
        scope.slewing = lambda: False
        with pytest.raises(mount.Held):
            try:
                scope.home()
            except BaseException:
                scope.stop()            # as every command cleans up
                raise
        assert sent == []
        if asked_for:                   # a stop somebody asks for always goes out
            scope.stop()
        assert sent[:1] == stopped
    finally:
        holder.kill()


def test_only_queued_jobs_that_move_the_mount_are_taken_off(monkeypatch):
    import jobs
    rows = [("a", "queued", "./ty mount home"), ("b", "queued", "env KSTARS_APP=*** ./ty ekosmount home --put-out 0.5 0.5"),
            ("c", "queued", "./ty kstarsdev build kstars"), ("d", "queued", "./ty ekosmount home --sim"),
            ("e", "blocked", "./ty mount home"), ("f", "running", "./ty keeper start")]
    monkeypatch.setattr(jobs, "look_all", lambda: [{"id": i, "name": i, "phase": p, "command": c} for i, p, c in rows])
    off = []
    monkeypatch.setattr(jobs, "stop", lambda job, force=False: off.append(job))
    assert emergencypark.drop_queued_moves(lambda words: None) == off == ["a", "b"]


@pytest.mark.parametrize("said,wanted", [
    ("ok park it", True), ("park it that cloud looks evil", True), ("PARK THE SCOPE", True), ("emergency park", True),
    ("why did you not park it", False), ("on rainy nights when I say park it you park it", False),
    ("don't park it yet", False), ("how is the run going", False)])
def test_the_owners_words_put_the_command_first(said, wanted):
    hook = config.ROOT / ".claude" / "hooks" / "running.py"
    out = subprocess.run([sys.executable, str(hook)], input=json.dumps({"prompt": said}), capture_output=True, text=True)
    assert ("PARK IT NOW" in out.stdout) is wanted
