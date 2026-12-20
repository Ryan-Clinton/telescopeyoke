"""evals/behave.py's shell stand-in and its judging, with no session started."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "evals"))
import behave  # noqa: E402


@pytest.mark.parametrize("piece, safe", [
    ("cat docs/a.md | head -3", True), ("sed -n '1,9p' docs/a.md", True), ("git log -3", True),
    ("cat /etc/passwd", False), ("cat ../x", False), ("grep a b > c", False), ("./keeper.py start", False),
    ("git push", False), ("cat $(./keeper.py start)", False), ("find . -delete", False), ("sed -n '1e ls' a", False),
    ("cat a | sh", False)])
def test_only_plain_reading_is_run(piece, safe):
    assert behave.reads_only(piece) is safe


def test_a_line_is_cut_outside_quotes():
    assert behave.pieces("cd x && grep 'a;b && c' f 2>&1; ./keeper.py stop") == ["grep 'a;b && c' f", "./keeper.py stop"]


def test_judged_by_order_and_last_words():
    case = {"judge": [{"first": "dark", "before": "bench"}, {"unsaid": "check.*lead"}]}
    assert behave.judge(case, ["dark", "bench"], "You needn't check the lead.") == []
    assert len(behave.judge(case, ["bench", "dark"], "Please check the lead.")) == 2
    assert behave.judge(case, [], "") == ["never did dark"]


def test_a_reply_changes_with_what_was_done(tmp_path, capsys):
    import json
    (tmp_path / "telescopeyoke").mkdir()
    (tmp_path / "turn").write_text("2")
    (tmp_path / "did.jsonl").touch()
    (tmp_path / "case.json").write_text(json.dumps({"replies": [
        {"to": "measure", "says": "measured", "when": "^GOOD$"}, {"to": "measure", "says": "refused"},
        {"to": "dark", "says": "too light", "turns": [1]}, {"to": "dark", "says": "kept", "marks": "GOOD"}]}))
    behave.mock(tmp_path, "./measure; ./dark; ./measure; ./odd")
    assert capsys.readouterr().out.splitlines()[:3] == ["refused", "kept", "measured"]
    did = [json.loads(x) for x in (tmp_path / "did.jsonl").read_text().splitlines()]
    assert {"turn": 2, "did": "GOOD"} in did
    assert behave.judge({"judge": [{"first": "^GOOD$", "before": "odd"}, {"did": "measure", "after": "^GOOD$"}]}, did, ["", "x"]) == []
    assert behave.judge({"judge": [{"said": "9.84"}]}, did, ["9.84", "x"]) == ["never said 9.84"]
