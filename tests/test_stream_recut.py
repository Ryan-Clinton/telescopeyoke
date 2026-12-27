"""The edited video of a stream's recording, made from a short made-up one."""
import json
import subprocess

import pytest
from PIL import Image

from broadcast import cutlist, recut


def test_the_plan_becomes_pieces_and_cards():
    plan = {"clock": [[0, 82800]], "pieces": [
        {"from": 0, "to": 500, "do": "cut", "why": "waiting for cloud"},
        {"from": 500, "to": 1100, "do": "quiet", "why": ""},
        {"from": 1100, "to": 1400, "do": "cut", "why": "waiting for cloud"},
        {"from": 1400, "to": 1440, "do": "talk", "why": ""}]}
    found = recut.parts(plan)
    assert [p[0] for p in found] == ["piece", "piece", "card", "piece"]
    assert found[0][1] == 500 and found[1][2] == 1100 and found[0][3] == 16      # a long one in two parts, one speed
    assert found[2][2].startswith("Cloud watch was on between 23:18 and 23:23.")
    plan["pieces"][2]["card"] = ["A", "B"]
    assert recut.parts(plan)[2] == ("card", "A", "B")
    plan["pieces"][2]["card"] = False
    assert [p[0] for p in recut.parts(plan)] == ["piece"] * 3
    assert recut.clock_at([[0, 10], [100, 200]], 150) == 250


def test_it_is_made_and_the_ticker_is_covered(tmp_path):
    if subprocess.run(["which", "ffmpeg"], capture_output=True).returncode:
        pytest.skip("no ffmpeg")
    # White all over: the ticker's row must come out dark where it is covered, and stay white where it is not.
    subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=white:1280x720:r=5:d=16",
                    "-preset", "ultrafast", str(tmp_path / "a.mkv")], check=True)
    (tmp_path / "p.json").write_text(json.dumps({"recording": "a.mkv", "clock": [[0, 0]], "ticker": [[8, 16]], "pieces": [
        {"from": 0, "to": 16, "do": "talk", "why": ""}]}))
    assert recut.main(tmp_path / "p.json", say=lambda w: None) == 0

    def row(t):
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-ss", str(t), "-i", str(tmp_path / "edit.mp4"),
                        "-frames:v", "1", str(tmp_path / "x.png")], check=True)
        return Image.open(tmp_path / "x.png").convert("L").getpixel((300, 1015))
    assert row(1) > 200 and row(3) < 40
    assert Image.open(tmp_path / "x.png").size == (1920, 1080)       # from a 720p recording
    assert cutlist.SPEEDS["talk"] == 4


def test_a_night_in_several_videos_is_one_edit(tmp_path):
    for name, do in (("a", "talk"), ("b", "quiet")):
        (tmp_path / name).mkdir()
        (tmp_path / name / "edit.json").write_text(json.dumps(
            {"recording": "original.mkv", "pieces": [{"from": 0, "to": 60, "do": do, "why": ""}]}))
    (tmp_path / "edit.json").write_text(json.dumps(
        {"join": ["a/edit.json", {"card": ["OFF AIR", "words"]}, "b/edit.json"]}))
    found = recut.night(tmp_path / "edit.json")
    assert [p[0] for _, _, p in found] == ["piece", "card", "piece"]
    assert [v and v.parent.name for _, v, _ in found] == ["a", None, "b"]
    assert [p[3] for _, _, p in found if p[0] == "piece"] == [4, 8]
