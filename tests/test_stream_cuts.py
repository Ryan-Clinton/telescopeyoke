"""The log of what was on the stream, and the editing list made from it (broadcast/cutlist.py)."""
from broadcast import cutlist, director


def seen(on=True, mode="imaging", view="sky", programme=None, lively=False, youtube=None, **more):
    return cutlist.facts(on, mode, {"programme": programme, "target": "M31", "activity": "imaging"},
                         {"view": view, "talk": {"lively": lively}, **more}, youtube)


def test_the_owners_rules():
    def do(**k):
        return cutlist.treatment(seen(**k))[0]
    assert do(view="camera", person=True, lively=True) == "normal"
    assert do(view="conversation", lively=True) == "talk"
    assert do(view="conversation", lively=True, programme=director.CLOUD) == "talk"
    assert do(view="map", mode="cloud", programme=director.CLOUD) == "cut"
    assert do(view="camera", bagged=True) == "cut"
    assert do(youtube="no-ingest", lively=True) == "cut"
    assert do(on=False) == "cut"
    assert do() == "quiet"
    assert do(mode="cloud") == "cut"                          # the setup card, and nobody there
    assert do(mode="cloud", view="conversation", lively=True) == "talk"
    assert do(mode="focus") == "talk"


def play(log, start, seconds, **k):
    for t in range(seconds):
        log.note(seen(**k), start + t)
    return start + seconds


def test_a_night_becomes_a_list(tmp_path):
    path = tmp_path / "log.jsonl"
    log = cutlist.Log(path)
    t = play(log, 1000.0, 50, on=False)                       # before going on air: nothing written
    assert not path.exists()
    t = play(log, t, 300)
    t = play(log, t, 100, view="conversation", lively=True)
    t = play(log, t, 5)                                       # too short to jump for
    t = play(log, t, 60, view="camera", person=True)
    t = play(log, t + 40, 100)                                # frozen for 40 s
    t = play(log, t, 200, mode="cloud", view="map", programme=director.CLOUD)
    log.close(t)
    found = cutlist.pieces(cutlist.nights(cutlist.read(path))[-1])
    assert [(p["do"], round(p["to"] - p["from"])) for p in found] == [
        ("quiet", 300), ("talk", 105), ("normal", 59), ("cut", 41), ("quiet", 100), ("cut", 200)]
    assert len(path.read_text().splitlines()) < 25


def test_a_killed_watcher_is_a_gap_and_another_night_is_apart(tmp_path):
    path = tmp_path / "log.jsonl"
    t = play(cutlist.Log(path), 1000.0, 120)
    t = play(cutlist.Log(path), t + 600, 120)                 # killed, started again
    play(cutlist.Log(path), t + 10 * 3600, 90)
    nights = cutlist.nights(cutlist.read(path))
    assert len(nights) == 2
    assert [p["do"] for p in cutlist.pieces(nights[0])] == ["quiet", "cut", "quiet"]
    said = []
    assert cutlist.main(say=said.append, path=path) == 0 and "once edited" in said[0]


def test_what_leaked_is_cut_until_it_has_scrolled_off(tmp_path):
    path = tmp_path / "log.jsonl"
    log, t = cutlist.Log(path), 1798322400.0
    began = t

    def page(text, n):
        return {"at": n, "part": 1, "text": text}
    first, leak, last = page("Guiding is steady.", 1), page("Now go to YouTube Studio.", 2), page("word " * 400, 3)
    for entries, seconds in (([first], 60), ([first, leak], 30), ([first, leak, last], 60)):
        for _ in range(seconds):
            log.note(cutlist.facts(True, "imaging", {}, {"view": "conversation", "talk": {
                "lively": True, "recent": True, "entries": entries}}), t)
            t += 1
    log.close(t)
    records = cutlist.nights(cutlist.read(path))[-1]
    assert cutlist.leaks(records) == [(began + 58, began + 96)]
    assert cutlist.leaks(records, ["guiding  IS steady"]) == [(began - 2, began + 96)]
    left = cutlist.take_out(cutlist.pieces(records), cutlist.leaks(records))
    assert [(p["do"], p["to"] - p["from"]) for p in left] == [("talk", 58), ("cut", 38), ("talk", 54)]
    said = []
    cutlist.main(say=said.append, path=path, without=["never said"])
    assert "Never on the screen" in said[0] and "taken out" in said[1]


def test_times_on_the_clock_run_past_midnight():
    import time
    began = time.mktime((2026, 12, 26, 22, 11, 0, 0, 0, -1))
    a, b = cutlist.clock_span("23:59:30-00:10", began)
    assert (a - began, b - a) == (6510, 630)


def cut_list(*parts):
    out, t = [], 1798322400.0
    for do, minutes, why in parts:
        out.append({"from": t, "to": t + minutes * 60, "do": do, "why": why})
        t += minutes * 60
    return out


def test_only_a_long_gap_in_the_middle_has_a_card():
    found = cutlist.gaps(cut_list(
        ("cut", 120, "the setup card"), ("talk", 10, ""), ("cut", 30, "waiting for cloud"), ("cut", 40, "off air"),
        ("cut", 5, "waiting for cloud"), ("talk", 5, ""), ("cut", 1, "waiting for cloud"), ("talk", 5, ""),
        ("cut", 60, "off air")))
    assert [(g["place"], g["why"], g["card"]) for g in found] == [
        ("start", "the setup card", False), ("middle", "waiting for cloud", True),
        ("middle", "waiting for cloud", False), ("end", "off air", False)]


def test_the_card_says_only_what_is_known(tmp_path):
    import json
    import time
    a = time.mktime((2026, 12, 26, 22, 30, 0, 0, 0, -1))
    gap = {"from": a, "to": a + 2700, "why": "waiting for cloud"}
    assert cutlist.card_words(gap) == ("CLOUD WATCH", "Cloud watch was on between 22:30 and 23:15.")
    sent = tmp_path / "sent.jsonl"
    sent.write_text(json.dumps({"time": a + 60, "text": "Rain due"}) + "\n"
                    + json.dumps({"time": a + 1800, "text": "The sky has cleared to the west: 14 stars"}) + "\n")
    clear = cutlist.cleared(gap["from"], gap["to"], sent)
    assert cutlist.card_words(gap, clear)[1].endswith("The skies cleared again at 23:00.")
    assert cutlist.cleared(a, a + 60, sent) is None
    assert cutlist.card("CLOUD WATCH", "x").size == (1920, 1080)


def test_a_stream_of_nothing_is_not_worth_putting_up():
    assert not cutlist.worth(cut_list(("cut", 200, "the setup card"), ("quiet", 30, ""), ("talk", 1, "")))
    assert cutlist.worth(cut_list(("cut", 200, "the setup card"), ("talk", 3, "")))


def test_the_longer_it_is_quiet_the_faster_it_goes():
    def speed(minutes):
        return cutlist.speeds(cut_list(("quiet", minutes, "")))[0]
    assert [speed(m) for m in (1, 5, 8, 10, 15, 20, 32, 40, 180)] == [8, 8, 12, 16, 24, 32, 48, 64, 64]
    # Two targets with nothing between them are one stretch; talk and cuts keep their own speeds.
    assert cutlist.speeds(cut_list(("quiet", 10, "M31"), ("quiet", 10, "M33"), ("talk", 60, ""), ("cut", 60, ""),
                                   ("normal", 60, ""), ("quiet", 2, ""))) == [32, 32, 4, None, 1, 8]
    assert "32x" in cutlist.report(cut_list(("quiet", 20, "imaging M31"), ("talk", 5, "")))


def test_a_card_grows_with_its_words(monkeypatch):
    from broadcast import streamlook
    drawn = []
    real = streamlook.Canvas.text

    def text(self, xy, words, *a, **k):
        box = real(self, xy, words, *a, **k)
        drawn.append((words, box))
        return box
    monkeypatch.setattr(streamlook.Canvas, "text", text)
    for n in (5, 25, 45):
        drawn.clear()
        cutlist.card("TITLE", "word " * n)
        foot = drawn[-1][1]
        last = max(b[3] for w, b in drawn[len(drawn) // 2:-1])
        assert drawn[-1][0] == "Cut from this video" and last < foot[1]


def test_a_plan_can_give_a_piece_its_own_speed():
    found = [{"from": 0, "to": 100, "do": "quiet", "speed": 64}, {"from": 100, "to": 110, "do": "cut", "speed": 64},
             {"from": 110, "to": 210, "do": "quiet"}]
    assert cutlist.speeds(found) == [64, None, 8]
