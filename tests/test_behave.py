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
