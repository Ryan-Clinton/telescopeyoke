"""ty stats: the header reader, the patrol rule, the median and the kept
cloud scores' dates."""
import json

import stats


def card(key, value):
    return f"{key:<8}= {value}".ljust(80).encode()


def test_header_reads_cards_from_the_first_bytes(tmp_path):
    path = tmp_path / "light-0001.fits"
    path.write_bytes(b"".join([card("SIMPLE", "T"), card("EXPTIME", "180.0 / s"), card("FILTER", "'Ha      '"),
                               card("GUIDED", "T"), card("GUIDEMOD", "'RA+Dec'")]).ljust(2880))
    assert stats.header(path) == {"EXPTIME": 180.0, "FILTER": "Ha", "GUIDED": True, "GUIDEMOD": "RA+Dec"}


def test_only_nova_patrols_are_patrols(monkeypatch):
    goals = {"M33": {"purpose": "nova-patrol"}, "Tabby": {"purpose": "lead"}}
    monkeypatch.setattr(stats.outcome, "programme_for", lambda f: ("p", goals.get(f, {})))
    assert stats.is_patrol("M33") and not stats.is_patrol("Tabby") and not stats.is_patrol("M42")


def test_sessions_count_frames_by_their_own_headers(tmp_path, monkeypatch):
    monkeypatch.setattr(stats.config, "DATA", tmp_path)
    monkeypatch.setattr(stats.outcome, "programme_for", lambda f: (None, {}))
    folder = tmp_path / "frames" / "M33" / "20261205-210000"
    folder.mkdir(parents=True)
    (folder / "session.json").write_text(json.dumps({"exposure": 60.0}))
    (folder / "frames.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"index": 1, "accepted": True, "taken": 1.0}, {"index": 2, "accepted": True, "taken": 2.0},
        {"index": 3, "accepted": False, "taken": 3.0}]))
    (folder / "light-0001.fits").write_bytes(b"".join([card("EXPTIME", "180.0"), card("GUIDED", "T")]).ljust(2880))
    (folder / "light-0002.fits").write_bytes(b"".join([card("EXPTIME", "120.0"), card("GUIDED", "F")]).ljust(2880))
    empty = tmp_path / "frames" / "M31" / "20261205-200000"
    empty.mkdir(parents=True)
    (empty / "session.json").write_text("{}")
    f = stats.figures()
    assert f["sessions"] == 2 and f["sessions_no_frames"] == 1
    assert f["frames_taken"] == 3 and f["frames_kept"] == 2 and f["hours_kept"] == 0.1
    assert f["longest_guided_kept_s"] == 180.0


def test_median_of_an_even_count_and_scores_since(tmp_path, monkeypatch):
    monkeypatch.setattr(stats.config, "DATA", tmp_path)
    kept = tmp_path / "cache" / "sky_scores"
    kept.mkdir(parents=True)
    for name in ("20261122-2340.txt", "20261206-0300.txt"):
        (kept / name).write_text("x")
    from datetime import date
    assert stats.scores_kept(date(2026, 12, 5)) == ["20261206-0300.txt"]
    rows = [{"night": "2026-12-05", "field": "M33", "filter": None, "camera": None, "taken": 1, "kept": 1,
             "kept_h": 0.1, "kept_unknown_exposure": 0, "longest_guided_s": None, "guide_modes": [],
             "depth_g": d, "patrol": True} for d in (16.0, 17.0)]
    monkeypatch.setattr(stats, "sessions", lambda since=None: rows)
    assert stats.figures()["patrols"]["depth_g_median"] == 16.5


def test_scores_summary_keeps_the_tallies_not_each_forecast(tmp_path, monkeypatch):
    monkeypatch.setattr(stats.config, "DATA", tmp_path)
    kept = tmp_path / "cache" / "sky_scores"
    kept.mkdir(parents=True)
    (kept / "20261122-2340.txt").write_text("scored ...\n22 Nov 00:20 clear (satellite): MISSED\n"
                                            "clear: 124 forecasts: 2 missed\n  arrival: median error +55 min\n")
    assert stats.scores_summary(["20261122-2340.txt"]) == ["clear: 124 forecasts: 2 missed",
                                                           "  arrival: median error +55 min"]
