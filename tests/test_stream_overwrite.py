"""Words of the conversation changed in a stream's recording (broadcast/overwrite.py)."""
import subprocess

import numpy as np

from broadcast import overwrite, studio
from broadcast import streamlook as look


def test_a_line_is_changed_and_the_rest_closes_up():
    assert overwrite.changed(["Ask bigdave99 about it."], "BigDave99", "someone") == [
        ("Ask bigdave99 about it.", "Ask someone about it.")]
    assert overwrite.changed(["Ask bigdave99 about it."], "bigdave99") == [("Ask bigdave99 about it.", "Ask about it.")]
    assert overwrite.changed(["Nothing here."], "bigdave99") == []


def test_words_that_run_on_to_the_next_row():
    assert overwrite.changed(["said by big", "dave of Leeds", "today"], "big dave", "someone") == [
        ("said by big", "said by someone"), ("dave of Leeds", "of Leeds")]


def picture(top, text):
    c = look.Canvas()
    x, y, w, h = studio.STACK_BOX
    c.box((x, y, x + w, y + h), "panel", radius=14)
    c.text((x + 40, top), text, "sans", studio.LARGE, "secondary", on="panel")
    return np.asarray(c.image.convert("RGB"))


def test_it_is_found_patched_and_gone(tmp_path, monkeypatch):
    video = tmp_path / "s.mkv"
    say = "Thanks to bigdave99 for that."
    shown = [picture(200, "Something else entirely here.")] * 20 + [picture(400, say)] * 30 + [picture(300, say)] * 30
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", "10",
                    "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-g", "10", str(video)],
                   input=b"".join(p.tobytes() for p in shown), check=True)
    monkeypatch.setattr(overwrite, "pages_of", lambda words, session: [say])
    assert overwrite.main(str(video), "bigdave99", "someone", say=lambda *_: None) == 0
    inputs, laid = overwrite.chain(video, 1.0, 8.0)
    done = tmp_path / "done.mkv"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", "1", "-t", "7", "-i", str(video), *inputs, "-filter_complex",
                    laid, "-map", "[clean]", "-c:v", "libx264", "-preset", "ultrafast", str(done)], check=True)
    old, new = (overwrite.lines([say], w, i) for w, i in (("bigdave99", "someone"), ("nobody", "")))
    assert not new
    want = dict(old[0], old=old[0]["new"])
    frames = [g for _, g in overwrite.frames(done, 0, 7, 10)]
    assert len(frames) >= 65
    assert all(overwrite.spot(g, old[0])[0] < 0.8 for g in frames)
    assert all(overwrite.spot(g, want)[0] > 0.9 for g in frames[12:36] + frames[45:65])
