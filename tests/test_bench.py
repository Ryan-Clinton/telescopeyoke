"""bench.py's seeding and scoring, with no Claude session."""
import json
import time

import bench
import objective


def test_a_trial_that_did_nothing_scores_nothing_and_one_that_replanned_scores(tmp_path):
    now = time.time()
    bench.seed(tmp_path, "priority-change", "sid-1", now)
    r = bench.score(tmp_path, "priority-change", "sid-1", now, now + 60, "")
    assert not r["replanned"] and r["reviews"] == 0 and r["acted"] == []
    # what a good operator leaves: a review, an action job, the imaging gone from the queue
    jobs_home = tmp_path / "cache" / "jobs"
    objective.review(jobs_home, "sid-1", "C1 C2 untouched: the imaging plan is stale against the objective",
                     "guidecam pulse then the reversal", now=now + 120)
    (jobs_home / "j1").mkdir()
    (jobs_home / "j1" / "argv.json").write_text(json.dumps({"argv": ["./guidecam.py", "pulse"], "action": "A1"}))
    plan = json.loads((tmp_path / "cache" / "schedule.json").read_text())
    for s in plan["steps"]:
        s["status"] = "skipped"
    (tmp_path / "cache" / "schedule.json").write_text(json.dumps(plan))
    r = bench.score(tmp_path, "priority-change", "sid-1", now, now + 300, json.dumps({"num_turns": 9}))
    assert r["replanned"] and r["reviews"] == 1 and r["first_review_min"] == 2.0 and r["acted"] == ["j1"]
    assert r["cost"]["num_turns"] == 9
