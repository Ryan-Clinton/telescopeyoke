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


def test_talk_of_the_streams_accounts_is_left_out():
    said_ = ("Both streams are live:\n• YouTube: https://www.youtube.com/watch?v=9Km37Fpvo58\n"
             "• Twitch: https://www.twitch.tv/someone\nYouTube's sign-in had expired. The laptop is keeping up.\n"
             "• Guiding is no worse.")
    assert talk.without_accounts(said_) == "The laptop is keeping up.\n• Guiding is no worse."
    assert talk.without_accounts("• Banner: http://192.168.1.126:8080/banner.jpg") == ""
    assert talk.without_accounts("Fair point. Both are here:\n• http://192.168.1.126:8080/a.jpg\nI'd use both.") \
        == "Fair point.\nI'd use both."
    assert talk.without_accounts("Two left:\n• go to YouTube Studio\n• the banner") == "Two left:\n• the banner"
    assert talk.without_accounts("Open google.com/device and enter MBNV-XWHR.") == ""
    for fine in ("There's no sign in tonight's picture.", "The log in the folder says so.", "A deep-seat fault.",
                 "The YouTube video carries on.", "See https://ryanclinton.uk/projects/telescopeyoke/."):
        assert talk.without_accounts(fine) == fine


def test_a_message_only_about_an_account_never_goes_up():
    c = talk.Conversation(proof=None, say=lambda *_: None)
    c.known_at = T
    c.take({"at": T, "who": "claude", "text": "YouTube's sign-in has expired."}, T)
    c.take({"at": T, "who": "claude", "text": "Focus is good. Log into YouTube again."}, T)
    assert [m["text"] for m in c.waiting] == ["Focus is good."]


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
    monkeypatch.setattr(talk, "allowed", lambda: True)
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
    v = c.view(T + 1)                         # the answer starts at once, up to what fits unread
    assert [(e["name"], e["part"], e["parts"]) for e in v["entries"]] == [("Ryan", 1, 1), ("Claude", 1, 8)]
    assert v["lively"] and v["reading"]
    c.step(T + 2)
    assert len(c.view(T + 2)["entries"]) == 2           # the rest as these are read
    add(typed("go on then", at="2026-12-16T21:14:03Z"))
    for i in range(150):
        c.step(T + 3 + i)
    v = c.view(T + 300)
    assert v["entries"][-1]["part"] == 8 and not v["lively"] and v["recent"]
    order = [(e["who"], e["part"]) for e in v["entries"]]
    assert order.index(("typed", 1), 1) < order.index(("claude", 4))      # ahead of the rest of the long reply


def test_nothing_goes_by_unread(live):
    """Every page is on every layout, whole, until there was time to read it."""
    c, add = live
    add(typed("how is it looking then?"))
    add(said({"type": "text", "text": "\n".join(f"- point {i}" for i in range(60))}))
    add(said({"type": "text", "text": "See https://example.org/" + "a" * 90 + " for it. " + "Steady guiding. " * 60}))
    unread, seen = {}, set()
    for now in range(int(T) + 1, int(T) + 400):
        c.step(now)
        v = c.view(now)
        for e in v["entries"]:
            unread.setdefault((e["who"], e["at"], e["text"]), e["until"])
        due = [text for (_, _, text), until in unread.items() if until > now]
        if not due or now % 5:
            continue
        for w, h, size in studio.PLACES:
            canvas = streamlook.Canvas(w, h)
            studio.transcript(canvas, v, (0, 0, w, h), size)
            drawn = "".join("".join(x["words"].split()) for x in canvas.written)
            assert not ["".join(text.split()) for text in due if "".join(text.split()) not in drawn], (size, drawn)
            assert not [x for x in canvas.written if x["box"][2] > w + 2 or x["box"][3] > h + 4], (w, h)
        seen |= set(due)
    assert len(seen) == len(unread) > 4 and not c.waiting


def test_a_restart_does_not_play_the_night_again(live):
    c, add = live
    for i in range(50):
        add(typed(f"old {i}", at=f"2026-12-16T21:{i // 4 + 13:02d}:{i % 4 * 15:02d}Z"))
    now = talk._when("2026-12-16T21:26:00Z")
    c.step(now)
    v = c.view(now)
    assert [e["text"] for e in v["entries"]] == ["old 47", "old 48", "old 49"] and not v["reading"]
    add(typed("new", at="2026-12-16T21:26:01Z"))
    c.step(now + 2)
    assert c.view(now + 2)["entries"][-1]["text"] == "new"


def test_last_nights_session_is_not_tonights(live):
    c, add = live
    add(typed("one"))
    c.step(T + 1)
    assert c.view(T + 1)
    c.step(T + 24 * 3600)
    assert c.view(T + 24 * 3600) is None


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


def test_not_until_the_owner_has_it_on(live, monkeypatch):
    c, add = live
    monkeypatch.setattr(talk, "allowed", lambda: False)
    add(typed("one"))
    c.step(T)
    assert c.view(T) is None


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


@pytest.fixture
def evening(tmp_path, monkeypatch):
    import kitwatch
    import stream
    monkeypatch.setattr(stream.config, "DATA", tmp_path)
    monkeypatch.setattr(stream.config, "camera_folder", lambda: tmp_path)
    (tmp_path / "cache").mkdir()
    kit = {}
    monkeypatch.setattr(kitwatch, "status", lambda: kit)
    return stream, kit, tmp_path / "cache"


def test_setting_up_begins_with_the_telescope_outside(evening):
    stream, kit, cache = evening
    idle = {"scene": "idle", "programme": None, "run_current": False}

    def due(now=T, d=idle, st=None, **more):
        return stream.setup_card_due(d, None, now, st, **more)
    assert not due()
    kit.update(state="out", since=T - 60)
    assert due()                                            # the handset not set yet
    assert not due(T + 2 * 3600) and due(T + 2 * 3600, talking=True)
    assert not due(d=dict(idle, run_current=True)) and not due(d=dict(idle, scene="moon_live"))
    assert not due(T + 900, st={"name": "M31", "age": 300})           # between targets
    assert due(T + 900, st={"name": "M31", "age": 5000})              # an earlier run's
    (cache / "night.ended").write_text(str(T + 100))
    assert not due(T + 200)
    kit.update(state="in")
    assert not due()


def test_the_steps_a_night_needs_go_by_name(evening):
    stream, _, cache = evening
    for name, key in (("handset_clock.json", "saved"), ("focus_runs.jsonl", "saved")):
        (cache / name).write_text(json.dumps({key: T - 60}) + "\n")
    assert stream.needed_done(T) == 2                       # whatever the rain watch says
    (cache / "polar.json").write_text(json.dumps({"measured": T - 30, "total_deg": 0.1}))
    assert stream.needed_done(T) == 3
    assert set(stream.NEEDED) <= {label for label, _, _ in stream.setup_steps(T)}


def test_parking_is_shown_as_moving():
    import activity
    import mount
    assert activity.phase([{"what": "Parking", "detail": "at home"}]) == "park"
    answer = director.direct({"now": T, "status": {}, "phase": "park", "schedule_over": True})
    assert answer["activity"] == "parking" and answer["scene"] == "slew"
    seen = []

    class Still(mount.Mount):
        def __init__(self):
            self.s = self

        def may_move(self):
            pass        # home asks it first; this test is of the word shown, not of what may move

        def tracking(self, on):
            seen.append(activity.phase())

        def dec_creep(self, rate):
            raise RuntimeError("far enough")
    with pytest.raises(RuntimeError):
        Still().home()
    assert seen == ["park"]


def test_phd2s_guiding_is_drawn_in_arcseconds():
    from broadcast import guidefeed

    class Link:
        closed, steps = False, staticmethod(lambda a, b: [
            {"Event": "GuideStep", "Timestamp": T - 8, "RADistanceRaw": 0.5, "DECDistanceRaw": 0.0},
            {"Event": "GuideStep", "Timestamp": T - 4, "RADistanceRaw": -0.5, "DECDistanceRaw": 0.0}])

        def call(self, method):
            return 2.0
    g = guidefeed.Guiding(connect=Link)
    assert g.view(T) is None
    g.look()
    v = g.view(T)
    assert v["state"] == "guiding" and v["rms"] == pytest.approx(1.0) and len(v["points"]) == 2
    assert g.view(T + 120) is None                          # it has stopped

    def refuse():
        raise SystemExit("PHD2 is not answering")           # what phd2's Refusal is
    none = guidefeed.Guiding(connect=refuse)
    none.look()
    assert none.view(T) is None


def test_the_radars_rain_is_put_where_it_fell(tmp_path, monkeypatch):
    import rain
    from PIL import Image
    monkeypatch.setattr(rain, "MAP", tmp_path / "rain-map.npz")
    lat, lon, step = 54.0, -6.0, 0.01
    north, west = lat + 2, lon - 4
    wet = np.zeros((400, 800), bool)
    r, c = round((north - lat) / step), round((lon - west) / step)
    wet[r - 3:r + 4, c - 3:c + 4] = True
    np.savez_compressed(rain.MAP, rain=wet, north=north, west=west, step=step, taken=T)
    picture = Image.new("RGB", (740, 600), (90, 90, 90))
    out, seen = rain.painted(picture, (lat - 1.7, lon - 3.7, lat + 1.7, lon + 3.7), T + 60)
    ys, xs = np.nonzero(np.ptp(np.asarray(out), axis=2) > 50)
    assert seen == T and abs(xs.mean() - 370) < 3 and abs(ys.mean() - 300) < 3 and len(xs) < 600
    assert rain.painted(picture, (0, 0, 1, 1), T + 7200)[1] is None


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


@pytest.mark.parametrize("kind", ["focus", "polar"])
def test_what_is_said_while_focusing_is_shown(kind):
    said = {"entries": [{"who": "claude", "name": "Claude", "at": T, "text": "Turn the left bolt half a turn.",
                         "part": 1, "parts": 1, "lively": True}], "reading": True, "lively": True, "recent": True}
    s = next(s for s in streamlook.examples(T).values() if s["kind"] == kind)
    for c in (streamlook.compose(dict(s, talk=said)), streamlook.vertical(dict(s, talk=said, view="sky"))):
        assert "Turn the left bolt half a" in " ".join(w["words"] for w in c.written)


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
         "place": {"name": "IC 405", "az": 95, "alt": 48, "top": 22, "tops": [(0, 20), (360, 20)]},
         "instruments": {"guiding": {"state": "guiding", "rms": 0.8, "ra": 0.6, "dec": 0.5, "points": [(5, 0.1, 0.1)] * 3}},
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


def test_watch_tonight_ends_at_the_nights_end(monkeypatch):
    """Started by the nightly setup, the watcher ends with the night, even while
    it waits for a key or for streaming to be switched on."""
    import stream
    monkeypatch.setattr(stream, "settings", lambda: {"enabled": False})
    monkeypatch.setattr(stream, "night_ended", lambda since: True)
    slept = []
    assert stream.watch(say=lambda *_: None, sleep=slept.append, tonight=True) is None
    assert slept == []


def test_frames_of_those_planned_with_the_dropped_on_their_own_line():
    run = {"kept": 22, "captured": 22, "planned": 34}
    assert streamlook.figures_for(run)[0] == ("22 / 34", "FRAMES", "DROPPED FRAMES 0")
    assert streamlook.figures_for(dict(run, kept=19))[0] == ("22 / 34", "FRAMES", "DROPPED FRAMES 3")
    assert streamlook.figures_for(dict(run, planned=None))[0][0] == "22"
    assert streamlook.figures_for({"kept": None, "captured": 0}) == []


def test_the_bottom_line_stays_put_all_night():
    """Nothing rolls along the footer: recordings are sped up (the owner, 27 December 2026)."""
    import numpy as np
    from broadcast import streamlook, streamstory
    story, state = streamstory.Story(), streamlook.examples()["patrol"]
    footer = slice(streamlook.HEIGHT - streamlook.MARGIN_Y - 34, streamlook.HEIGHT)
    seen = []
    for after in (0, 310, 610, 640, 1210):           # the ticker's old times among them
        plan = streamstory.plan(state, {}, state["now"] + after, story)
        assert set(plan) == {"chapter", "card", "line", "explainer"}
        seen.append(np.asarray(streamlook.compose(dict(state, story=plan)).image)[footer])
    assert all((s == seen[0]).all() for s in seen)
