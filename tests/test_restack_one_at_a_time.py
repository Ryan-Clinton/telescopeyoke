"""One run is stacked by one process at a time: two at once shared a working file, and one kept a black picture as the stack."""
import threading
import time

import restack


def test_a_second_stack_of_a_run_waits_for_the_first(monkeypatch, tmp_path):
    session = tmp_path / "M81" / "20261231-210439"
    session.mkdir(parents=True)
    inside, most, order = [], [], []

    def stack(session, keep, say, workers, profile):
        inside.append(1)
        most.append(len(inside))
        time.sleep(0.1)
        inside.pop()
        order.append(keep)
        return session

    monkeypatch.setattr(restack, "stack", stack)
    both = [threading.Thread(target=restack.run, args=(session, keep), kwargs={"say": lambda *_: None}) for keep in (0.5, 0.9)]
    for one in both:
        one.start()
    for one in both:
        one.join(5)
    assert most == [1, 1] and sorted(order) == [0.5, 0.9]


def test_another_run_does_not_wait(monkeypatch, tmp_path):
    folders = [tmp_path / "M81" / name for name in ("a", "b")]
    for folder in folders:
        folder.mkdir(parents=True)
    together = threading.Barrier(2, timeout=5)
    monkeypatch.setattr(restack, "stack", lambda *a: together.wait())
    both = [threading.Thread(target=restack.run, args=(folder,), kwargs={"say": lambda *_: None}) for folder in folders]
    for one in both:
        one.start()
    for one in both:
        one.join(6)
    assert not together.broken
