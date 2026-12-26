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


def test_phd2_and_ekos_are_said_under_doing_now(tmp_path, monkeypatch):
    now = time.time()
    monkeypatch.setattr(serve.config, "DATA", tmp_path)
    assert serve.kit_lines(now) == []                       # neither has run: nothing said, no error
    logs = tmp_path / "cache" / "phd2-home" / "PHD2"
    logs.mkdir(parents=True)
    begun = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now - 30))
    head = f"Guiding Begins at {begun}\nPixel scale = 10.00 arc-sec/px, Binning = 1\nExposure = 1000 ms\n" \
           "Frame,Time,mount,dx,dy,RARawDistance,DECRawDistance\n"
    log = logs / "PHD2_GuideLog_a.txt"
    log.write_text(head + '1,2.0,"Mount",0,0,0.3,0.4\n2,4.0,"Mount",0,0,0.3,0.4\n3,6.0,"DROP",,,,\n')
    assert serve.kit_lines(now) == ['PHD2 guiding: 5.0" RMS over the last 2 min, star lost in 1 of 3 pictures']
    log.write_text(log.read_text() + f"Guiding Ends at {begun}\n")
    import ekos
    (ekos.here()).mkdir(parents=True, exist_ok=True)
    (ekos.here() / "last-focus.json").write_text('{"hfr": 2.05, "end": 10906, "verified": true, "points": [[2.58, 11050]]}')
    lines = serve.kit_lines(now)
    assert len(lines) == 1 and "HFR 2.05 at 10906 · sweep: 2.58 at 11050" in lines[0]


def test_the_logs_of_ekos_and_phd2_are_lines_with_times(tmp_path, monkeypatch):
    import ekos
    now = time.time()
    monkeypatch.setattr(serve.config, "DATA", tmp_path)
    assert serve.kit_log(now) == {}
    ekos.keep_said("Slewing", "  Ekos align: 2026-12-26T21:45:33 Solver completed.")
    ekos.keep_said("Slewing", "there in 1 s; centring")
    with open(ekos.said_file(), "a", encoding="utf-8") as out:
        out.write('{"at": 1, "half')
    logs = tmp_path / "cache" / "phd2-home" / "PHD2"
    logs.mkdir(parents=True)
    begun = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(now - 30))
    (logs / "PHD2_GuideLog_a.txt").write_text(
        f"Guiding Begins at {begun}\nPixel scale = 10.00 arc-sec/px, Binning = 1\n"
        '1,2.0,"Mount",0,0,0.3,-0.4,0,0,221,W,0,,\nINFO: SETTLING STATE CHANGE, Settling complete\n'
        '2,4.0,"Mount",0,0,0.1,0.0,0,0,0,,0,,\n3,6.0,"DROP",,,,\n4,8')
    log = serve.kit_log(now)
    assert [said for _, said in log["Ekos"]] == ["align: Solver completed.", "there in 1 s; centring"]
    assert [said for _, said in log["PHD2"]] == [
        "guiding started", 'off by RA +3.0" Dec -4.0"; corrected W 221 ms', "settling complete",
        'off by RA +1.0" Dec +0.0"; left alone', "guide star lost in this picture"]
    assert log["PHD2"][1][0] == time.strftime("%H:%M:%S", time.gmtime(int(now - 30) + 2))
