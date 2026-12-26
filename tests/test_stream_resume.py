"""A stream that drops while on air comes back; one never on air does not
start by it (20 December 2026). No network."""
import os

import stream


def test_a_dropped_stream_starts_again_and_a_stopped_one_does_not():
    nothing = {}
    for between, active in ((True, False), (False, True)):       # between targets; the cloud card
        action, _ = stream.decide(True, nothing, None, 1000.0, between=between, active=active)
        assert stream.resumed(action, False, True) == "start"
        assert stream.resumed(action, True, True) == "carry on"
        assert stream.resumed("carry on", False, False) == "carry on"
    action, _ = stream.decide(True, nothing, None, 1000.0, ending=True)
    assert stream.resumed(action, False, True) == "stop"


def test_on_air_is_remembered_only_for_a_while(monkeypatch, tmp_path):
    monkeypatch.setattr(stream, "PROGRESS", tmp_path / "progress.txt")
    assert not stream.was_live(5000.0)
    stream.PROGRESS.write_text("")
    os.utime(stream.PROGRESS, (4000.0, 4000.0))
    assert stream.was_live(4000.0 + stream.RESUME_S - 1) and not stream.was_live(4000.0 + stream.RESUME_S + 1)


def test_a_night_is_one_video():
    """Only the night's end stops it: not a finished or edited schedule, five quiet minutes or a test."""
    quiet, _ = stream.decide(True, {}, 1000.0, 1000.0 + stream.STOP_S)
    ending, _ = stream.decide(True, {}, None, 1000.0, ending=True)
    assert (quiet, ending) == ("stop", "stop")
    for action in (quiet, ending):
        assert stream.one_video(action, True, False) == "carry on"
        # dropped just then: started again, not left off
        assert stream.resumed(stream.one_video(action, False, False), False, True) == "start"
    assert stream.one_video("stop", True, True) == "stop"                                    # a test: off the air
    assert stream.resumed(stream.one_video("stop", False, True), False, True) == "hold"      # and stays off until it ends
