"""The night's end does the whole of it by itself, whatever state the kit is
in and whoever ended the night (27 December 2026: a night called off with the
kit bagged left its stacks, search, scores and diary to be remembered, and
they were not). No telescope, no network, no job started."""
import json
import time
from datetime import datetime

import config
import jobs
import nightafter
import pytest
import schedule
from test_night_end_order import _night


@pytest.fixture
def night(monkeypatch, tmp_path):
    """A night of three sessions, one of them stacked already with others, and jobs only listed."""
    monkeypatch.setattr(config, "DATA", tmp_path)
    monkeypatch.setattr(nightafter, "DONE", tmp_path / "cache" / "night-after.json")
    monkeypatch.setattr(schedule, "ENDED", tmp_path / "night.ended")
    monkeypatch.setattr(schedule, "RUNNER", tmp_path / "runner.pid")
    monkeypatch.setattr(nightafter, "live", lambda: [])
    monkeypatch.setattr(jobs, "home", lambda: tmp_path / "jobs")
    (tmp_path / "entries").mkdir()
    monkeypatch.setattr(config, "load", lambda: {"pictures": {"host": "desktop"}, "backup": {"host": "desktop"}, "site": {},
                                                 "diary": {"entries": str(tmp_path / "entries"), "page": "https://x/{name}/"}})
    now = time.time()
    for field, ago, frames in (("IC405", 5, 9), ("IC405", 4, 5), ("M31", 3, 20), ("M33", 2, 1)):
        d = tmp_path / "frames" / field / datetime.fromtimestamp(now - ago * 3600).strftime("%Y%m%d-%H%M%S")
        d.mkdir(parents=True)
        for n in range(frames):
            (d / f"light-{n:04}.fits").touch()
    both = tmp_path / "frames" / "IC405" / "combined-Ha"
    both.mkdir()
    first = min(p.name for p in (tmp_path / "frames" / "IC405").glob("2*"))
    (both / "restack.json").write_text(json.dumps({"kept": [f"{first}/light-0001.fits"]}))
    launched = []

    def launch(name, command, after=(), **_):
        launched.append((name, list(after)))
        return f"{name}-{len(launched)}"
    monkeypatch.setattr(jobs, "launch", launch)
    return launched, now


def test_the_follow_on_is_queued_in_order_and_only_once(night):
    launched, now = night
    nightafter.follow(say=lambda s: None, now=now)
    assert [n for n, _ in launched] == ["night-scores", "night-backup", "night-pictures", "night-stack-IC405",
                                        "night-stack-M31", "night-sweep", "night-diary-ready"]
    chain = launched[2:]
    assert not chain[0][1] and all(after and after[0].endswith(":ended") for _, after in chain[1:])
    assert [o["name"] for o in jobs.owed()] == [f"diary-{nightafter.evening(now)}"]
    assert any(x["item"].startswith("owed:diary-") for x in jobs.left("a-session"))
    before = len(launched)
    nightafter.follow(say=lambda s: None, now=now)
    assert len(launched) == before


def test_one_that_will_not_start_is_said_and_tried_again(night, monkeypatch):
    launched, now = night
    good = jobs.launch
    monkeypatch.setattr(jobs, "launch", lambda name, *a, **k: (_ for _ in ()).throw(OSError("no")) if "M31" in name
                        else good(name, *a, **k))
    said = []
    nightafter.follow(say=said.append, now=now)
    assert any(s.startswith("night-stack-M31 was NOT queued") for s in said)
    monkeypatch.setattr(jobs, "launch", good)
    launched.clear()
    nightafter.follow(say=lambda s: None, now=now)
    assert [n for n, _ in launched] == ["night-stack-M31", "night-sweep"]


def test_the_diary_is_owed_until_its_page_is_live(night, tmp_path):
    launched, now = night
    nightafter.follow(say=lambda s: None, now=now)
    nightafter.close_diaries(lambda s: None, fetch=lambda url: True)
    assert jobs.owed()                                      # not written yet
    (tmp_path / "entries" / f"{nightafter.evening(now)}-a-night.md").touch()
    nightafter.close_diaries(lambda s: None, fetch=lambda url: False)
    assert jobs.owed()                                      # written, not live
    nightafter.close_diaries(lambda s: None, fetch=lambda url: True)
    assert not jobs.owed()


def test_a_night_only_recorded_as_ended_is_finished_by_the_guard(night, monkeypatch):
    """As on 27 December: night.ended written, the end never run, and not morning."""
    launched, now = night
    schedule.ENDED.write_text(str(now))
    tidied = []
    monkeypatch.setattr(schedule, "rain_guard", lambda say=None: None)
    monkeypatch.setattr(schedule, "kit_state", lambda: "bagged")
    monkeypatch.setattr(schedule, "tidy", lambda say=None, indoors=False: tidied.append(indoors))
    monkeypatch.setattr(schedule, "MORNING", (0, 0))
    assert schedule.guard(say=lambda s: None, now=now + 60, running=lambda: False) == "not morning"
    assert tidied == [True] and "night-sweep" in [n for n, _ in launched]


def test_frames_kept_after_an_end_mean_the_night_went_on(night, monkeypatch):
    _, now = night
    schedule.ENDED.write_text(str(now - 3600))              # the frames are newer
    assert schedule.ended_at(now) is None and schedule.unended(now)
    schedule.ENDED.write_text(str(now))
    assert schedule.ended_at(now) == now and not schedule.unended(now)


@pytest.mark.parametrize("kit", ["bagged", "in"])
def test_a_kit_put_away_and_unplugged_ends_cleanly(monkeypatch, tmp_path, kit):
    order, said = [], []
    send = _night(monkeypatch, tmp_path, order, kit=kit)
    monkeypatch.setattr(schedule, "mount_state", lambda run: None)
    assert schedule.end(say=said.append, send=send) is True
    assert "park" not in order and "flats" not in order
    assert "warm" in order and "tidy indoors" in order and "follow" in order
    assert f"The telescope is {kit}." in order[-1][1] and "please check" not in order[-1][1]


def test_bagged_with_the_mount_connected_still_parks(monkeypatch, tmp_path):
    order = []
    send = _night(monkeypatch, tmp_path, order, kit="bagged")
    assert schedule.end(say=lambda s: None, send=send, asked=True) is True and "park" in order


def test_the_radars_looks_do_not_count_as_the_telescope_in_use(monkeypatch, tmp_path):
    monkeypatch.setattr(config, "DATA", tmp_path)
    seen = tmp_path / "seen.jsonl"
    for name in ("GUIDE", "GUIDE_RUN_LOG"):
        monkeypatch.setattr(schedule.filepaths, name, tmp_path / "none")
    monkeypatch.setattr(schedule.filepaths, "SKY_SEEN", seen)
    monkeypatch.setattr(schedule, "in_the_dark", lambda when: True)
    seen.write_text('{"t": 100.0, "source": "camera"}\n{"t": 900.0, "source": "radar"}\n')
    assert schedule.last_activity() == 100.0
    monkeypatch.setattr(schedule, "in_the_dark", lambda when: False)
    assert schedule.last_activity() == 0.0


def test_the_kit_brought_in_ends_a_night_nobody_ended(monkeypatch, tmp_path):
    import kitwatch
    did = []
    monkeypatch.setattr(kitwatch, "KIT", tmp_path / "kit.json")
    monkeypatch.setattr(kitwatch, "page", lambda on: None)
    monkeypatch.setattr(schedule, "end", lambda asked=False: did.append("end"))
    monkeypatch.setattr(schedule, "tidy", lambda say=None, indoors=False: did.append("tidy"))
    monkeypatch.setattr(schedule, "unended", lambda: True)
    monkeypatch.setattr(schedule, "ended_at", lambda: None)
    monkeypatch.setattr(kitwatch, "status", lambda path=None: {"state": "out", "since": 1.0})
    kitwatch.main(["--bagged"])
    assert not did                                          # covered, and it may clear yet
    kitwatch.main(["--in"])
    assert did == ["end", "tidy"]
    did.clear()
    monkeypatch.setattr(schedule, "ended_at", lambda: 1.0)
    kitwatch.main(["--bagged"])
    assert did == ["tidy"]
