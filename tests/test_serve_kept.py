"""A slow answer is worked out once for everyone who asks for it (serve.Kept)."""
import threading
import time

import pytest

import serve


def test_asked_at_once_is_worked_out_once():
    kept, worked, got = serve.Kept(), [], []

    def slow():
        worked.append(1)
        time.sleep(0.1)
        return "plan"
    asking = [threading.Thread(target=lambda: got.append(kept.get("night", slow))) for _ in range(4)]
    for t in asking:
        t.start()
    for t in asking:
        t.join()
    assert got == ["plan"] * 4 and len(worked) == 1


def test_an_old_answer_is_worked_out_again():
    kept, answers = serve.Kept(seconds=0), iter([1, 2])
    assert kept.get("night", lambda: next(answers)) == 1
    time.sleep(0.01)
    assert kept.get("night", lambda: next(answers)) == 2


def test_a_failure_is_not_kept():
    kept = serve.Kept()
    with pytest.raises(ValueError):
        kept.get("night", lambda: int("x"))
    assert kept.get("night", lambda: "plan") == "plan"
