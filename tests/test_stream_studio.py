"""The stream's conversation, telescope camera and choice of view."""
import json
import threading
import time

import numpy as np
import pytest

from broadcast import conversation as talk
from broadcast import director, scopecam, studio, streamlook

AT = "2026-12-16T21:14:00.000Z"
T = talk._when(AT)
ID = "0" * 8 + "-0000-0000-0000-" + "0" * 12


def typed(text, at=AT, **more):
    return json.dumps({"type": "user", "timestamp": at, "origin": {"kind": "human"},
                       "message": {"role": "user", "content": text}, **more})


def said(*blocks, at=AT, **more):
    return json.dumps({"type": "assistant", "timestamp": at, "message": {"content": list(blocks)}, **more})


def words(line):
    m = talk.message(line)
    return m and (m["who"], m["text"])


def test_only_what_is_said_is_read():
    assert words(typed("how is it")) == ("typed", "how is it")
    assert words(said({"type": "text", "text": "Fine."})) == ("claude", "Fine.")
    queued = {"type": "attachment", "timestamp": AT, "attachment": {
        "type": "queued_command", "prompt": [{"type": "text", "text": "go again"}], "origin": {"kind": "human"}}}
    assert words(json.dumps(queued)) == ("typed", "go again")
    for line in (said({"type": "thinking", "thinking": "hmm"}), said({"type": "tool_use", "name": "Bash", "input": {}}),
                 typed([{"type": "tool_result", "content": "out"}]), typed("a hook", isMeta=True),
                 said({"type": "text", "text": "a helper"}, isSidechain=True), "not json", "[]",
                 typed("job done", origin={"kind": "task-notification"}), typed("hi", origin={"kind": "peer"}),
                 json.dumps({"type": "user", "timestamp": AT, "message": {"content": "a summary"}}),
                 typed("<command-name>/clear</command-name>"), typed("/compact"),
                 json.dumps(dict(queued, attachment=dict(queued["attachment"], origin={"kind": "task-notification"})))):
        assert words(line) is None, line


def test_markdown_becomes_words():
    text = talk.plain("## Plan\n\n- **M31** at `21:00`\n\n```bash\n./mount.py goto M31\n```\n| a | b |\n|---|---|\n"
                      "| 1 | 2 |\n\nsee [the log](http://x/y)\n<system-reminder>hidden</system-reminder>")
    assert text == "Plan\n• M31 at 21:00\n• a · b\n• 1 · 2\nsee the log"
    assert talk.plain('chatgpt >> "\n<pasted_content id="a1">\nlong\n</pasted_content id="a1">\n"') \
        == "chatgpt >> [pasted text]"


def test_pages_keep_every_word():
    text = "\n".join(f"Sentence number {i} says a little more about it. And again." for i in range(30)) + " " + "x" * 700
    found = talk.pages(text)
    assert "".join("".join(found).split()) == "".join(text.split())
    assert all(len(p) <= talk.PAGE for p in found)


@pytest.mark.parametrize("text", ["the password is hunter2", "rtsp://admin:pw@192.168.1.2/x",
                                  "sk-ant-" + "a1" * 12, "my key abcd-ef12-gh34-ij56-kl78", "it is S3cretValue ok"])
def test_secrets_are_never_shown(text):
    assert not talk.safe(text, {"S3cretValue"})


def test_places_and_ordinary_talk_are_shown():
    for text in ("We're near Belfast, 54.6 N, and the rain is over Derry", "pushed as ace6871",
                 "Focus is the key: HFR 1.75", "the token is fine"):
        assert talk.safe(text, set()), text


def test_secrets_are_found(tmp_path):
    (tmp_path / ".env").write_text("CAM_PASSWORD='opensesame'\nCAM_HOST=192.168.1.5\n")
    (tmp_path / "stream-key-youtube").write_text("aaaa-bbbb\n")
    (tmp_path / "yt.json").write_text(json.dumps({"a": {"refresh_token": "rrrrrrrr", "scope": "youtube"}}))
    found = talk.secrets(tmp_path, tmp_path)
    assert {"opensesame", "aaaa-bbbb", "rrrrrrrr"} <= found and not {"192.168.1.5", "youtube"} & found


def test_spelling_is_tidied_or_left():
    class Done:
        returncode, stdout = 0, "Can you have a wee look at gain 800?"
    old = "can you hav a wee look at gain 800"
    assert talk.proofread(old, run=lambda *a, **k: Done) == Done.stdout
    Done.stdout = "Can you have a wee look at gain 80?"
    assert talk.proofread(old, run=lambda *a, **k: Done) == old
    assert not talk.tidied("why are you doingf gain 1500", "Why are you doing again 1500?")
    Done.stdout = "Hello! How can I help?"
    assert talk.proofread(old, run=lambda *a, **k: Done) == old

    def gone(*a, **k):
        raise OSError
    assert talk.proofread(old, run=gone) == old


@pytest.fixture
def live(tmp_path, monkeypatch):
    monkeypatch.setattr(talk, "STATE", tmp_path / "conversation.json")
    monkeypatch.setattr(talk, "SESSIONS", tmp_path)
    monkeypatch.setattr(talk, "secrets", lambda: set())
    path = tmp_path / "p" / f"{ID}.jsonl"
    path.parent.mkdir()
    path.write_text(typed("before it was on the stream", at="2026-12-16T21:00:00Z") + "\n")
    assert talk.choose(ID, T - 60)

    def add(line):
        with open(path, "a") as f:
            f.write(line + "\n")
    return talk.Conversation("Ryan", proof=None, say=lambda *_: None), add


def test_it_follows_the_session(live):
    c, add = live
    c.step(T)
    assert c.view(T) is None                  # nothing from before it was put on
    add(typed("how is it"))
    add(said({"type": "text", "text": "Good. " * 300}))
    c.step(T + 1)
    v = c.view(T + 1)                         # the answer starts at once, up to what there is time to read
    assert [(e["name"], e["part"], e["parts"]) for e in v["entries"]] == [("Ryan", 1, 1), ("Claude", 1, 6),
                                                                              ("Claude", 2, 6)]
    assert v["lively"] and v["reading"]
    c.step(T + 2)
    assert len(c.view(T + 2)["entries"]) == 3           # the rest as these are read
    for i in range(150):
        c.step(T + 3 + i)
    v = c.view(T + 300)
    assert v["entries"][-1]["part"] == 6 and not v["lively"] and v["recent"]


def test_hidden_is_never_shown_later(live):
    c, add = live
    add(typed("one"))
    c.step(T)
    assert talk.hide(True)
    add(typed("private"))
    c.step(T + 1)
    assert c.view(T + 1) is None
    assert talk.hide(False, T + 30)
    add(typed("two", at="2026-12-16T21:15:00Z"))
    c.step(T + 61)
    assert [e["text"] for e in c.view(T + 61)["entries"]] == ["two"]


def test_a_slow_spelling_check_mends_it_in_place(live):
    c, add = live
    go = threading.Event()
    c.proof = lambda text: go.wait(5) and "How is it?"
    add(typed("how is it"))
    c.step(T)
    assert c.view(T) is None
    c.step(T + talk.WAIT_S)
    assert c.view(T + talk.WAIT_S)["entries"][0]["text"] == "how is it"
    go.set()
    for _ in range(100):
        if c.view(T + 5)["entries"][0]["text"] == "How is it?":
            return
        time.sleep(0.02)
    raise AssertionError("not mended")


def test_the_view():
    quiet, lively = {"lively": False, "recent": True}, {"lively": True, "recent": True}

    def view(before=None, now=1000, **given):
        return director.main_view(given, before, now)["view"]
    assert view() == "sky"
    assert view(talk=lively) == "conversation" and view(talk=quiet) == "sky"
    assert view(talk=lively, moving=True, camera=True) == "camera"
    assert view(talk=lively, moving=True) == "conversation"
    assert view(setup=True, camera=True) == "camera" and view(setup=True, talk=quiet) == "conversation"
    assert view(cloud=True, map=True) == "map" and view(cloud=True) == "sky"
    held = {"view": "conversation", "since": 990}
    assert view(held, talk=quiet) == "conversation" and view(held, now=1011, talk=quiet) == "sky"
    assert view(held, talk=quiet, moving=True, camera=True) == "camera"
    assert view(held) == "sky"                        # what is gone is not held
    assert view({"view": "camera", "since": 990}) == "sky"
    assert view({"view": "sky", "since": 990}, setup=True, camera=True) == "camera"      # a card is not held
    assert view({"view": "sky", "since": 990}, talk=lively) == "sky"


def test_the_camera_only_with_a_crop_and_light(monkeypatch):
    monkeypatch.setattr(scopecam.config, "hardware", lambda: {"stream": {}})
    assert scopecam.settings() is None
    monkeypatch.setattr(scopecam.config, "hardware", lambda: {"stream": {"camera_crop": [0.1, 0, 0.6, 1],
                                                                         "camera_turn": 180}})
    assert "hflip,vflip,crop=iw*0.5000" in scopecam.filters(scopecam.settings())
    dark = np.zeros((870, 1274, 3), np.uint8)
    dark[300:500, 500:700] = 255                # only the laptop's screen
    assert not scopecam.useful(dark) and scopecam.useful(dark + 60)
    cam = scopecam.ScopeCam(scopecam.settings())
    cam.newest, cam.at, cam.lit_at = dark, 100, 100
    assert cam.picture(102) is dark and cam.picture(110) is None


@pytest.mark.parametrize("view", ["conversation", "camera", "map"])
@pytest.mark.parametrize("part", ["setup", "cloud", "imaging"])
def test_the_layouts_stay_in_their_boxes(view, part):
    from PIL import Image
    picture = Image.new("RGB", (1274, 870), (90, 90, 90))
    long = {"who": "claude", "name": "Claude", "at": T, "text": "Guiding looks steady tonight. " * 10, "part": 2,
            "parts": 3, "lively": True}
    s = {"kind": "picture", "target": "IC 405", "now": T, "view": view, "camera": picture, "map": picture,
         "setup": part == "setup", "cloud": part == "cloud", "kept": 50, "captured": 60, "integration_s": 9000,
         "talk": {"entries": [dict(long, who="typed", name="Ryan", parts=1, text="how is it?")] + [long] * 5,
                  "reading": True, "lively": True, "recent": True},
         "hopes": [("21:00", "Photograph IC 405")] * 5, "checks": [
             {"check": n, "state": "ok", "detail": ""} for n in studio.CHECKS]}
    for c in (studio.compose(s, picture, picture), studio.vertical(s, picture)):
        for w in c.written:
            assert 0 <= w["box"][0] and w["box"][2] <= c.image.width and w["box"][3] <= c.image.height, w
            assert streamlook.contrast(w["colour"], w["on"]) >= 4.5, w
        boxes = [w for w in c.written if w["words"].strip()]
        for i, a in enumerate(boxes):
            for b in boxes[i + 1:]:
                (ax, ay, bx, by), (cx, cy, dx, dy) = a["box"], b["box"]
                assert min(bx, dx) - max(ax, cx) <= 2 or min(by, dy) - max(ay, cy) <= 2, (a["words"], b["words"])
