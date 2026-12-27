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
