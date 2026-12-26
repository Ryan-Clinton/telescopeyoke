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


def test_ekos_s_last_focus_has_its_own_box(tmp_path, monkeypatch):
    import ekos
    monkeypatch.setattr(serve.config, "DATA", tmp_path)
    assert serve.last_focus() is None
    ekos.here().mkdir(parents=True, exist_ok=True)
    (ekos.here() / "last-focus.json").write_text('{"hfr": 2.05, "end": 10906, "verified": true, "points": [[2.58, 11050]]}')
    focus = serve.last_focus()
    assert (focus["hfr"], focus["position"], focus["verified"], focus["sweep"]) == (2.05, 10906, True, [[2.58, 11050]])


def test_ekos_s_log_and_phd2_s_graph(tmp_path, monkeypatch):
    import ekos
    now = time.time()
    monkeypatch.setattr(serve.config, "DATA", tmp_path)
    assert serve.ekos_lines(now) == [] and serve.guide_graph(now) is None
    ekos.keep_said("Slewing", "  Ekos align: 2026-12-26T21:45:33 Solver completed.")
    ekos.keep_said("Slewing", "there in 1 s; centring")
    with open(ekos.said_file(), "a", encoding="utf-8") as out:
        out.write('{"at": 1, "half')
    assert [said for _, said in serve.ekos_lines(now)] == ["align: Solver completed.", "there in 1 s; centring"]
    logs = tmp_path / "cache" / "phd2-home" / "PHD2"
    logs.mkdir(parents=True)
    begun = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now - 30))
    log = logs / "PHD2_GuideLog_a.txt"
    log.write_text(f"Guiding Begins at {begun}\nPixel scale = 10.00 arc-sec/px, Binning = 1\n"
                   '1,2.0,"Mount",0,0,0.3,-0.4,0,0,221,W,0,,\nINFO: DITHER by 1, 1\n'
                   '2,4.0,"Mount",0,0,0.3,0.4,0,0,0,,0,,\n3,6.0,"DROP",,,,\n4,8')
    graph = serve.guide_graph(now)
    assert [p[1:] for p in graph["points"]] == [[3.0, -4.0], [3.0, 4.0], [None, None]]
    assert (graph["ra_rms"], graph["dec_rms"], len(graph["dithers"])) == (3.0, 4.0, 1)
    assert 27 <= graph["points"][0][0] <= 30 and graph["lost"]
    log.write_text(log.read_text() + f"\nGuiding Ends at {begun}\n")
    assert serve.guide_graph(now) is None
