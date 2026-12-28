"""`./ty stream film PLAN.json`: a film of a test made into a video to put up, with what was said beside it (docs/streaming.md,
"A film of a test, with the conversation"). For tests that are filmed and not streamed (the owner, 27 December 2026).

Every time in the plan is the clock's, "23:27:15" or "23:27:15.2", on the plan's date, and is turned into the film's by `starts`, the time
at its first frame, read off the camera's own clock:

    {"film": "../film.mkv", "date": "2026-12-27", "starts": "23:25:56", "turn": 180,
     "title": "...", "session": "ID", "hide": ["words of a message not to show"], "say_instead": {"as typed": "as shown"},
     "pieces": [{"from": "23:26:10", "to": "23:26:50"}, {"card": ["TITLE", "line", "line"], "seconds": 8},
                {"from": "23:32:00", "to": "23:33:20", "speed": 2}],
     "laptop": ["../laptop.wav", "23:25:56"],                        what the laptop played, and when that file began (seccam.py keeps it): only
                                                                     where the film did not hear it, or it echoes
     "sound": ["../phone.m4a", "02:07:18.1"],                        a clearer recording of the same (a phone's), and when it began: heard in place
                                                                     of the film's own wherever it runs
     "own": [["02:12:03", "What the owner said.", 4]],               the owner's words from the recording, as a subtitle in their colour
     "spoken": [["23:27:15.2", "What it said.", 3.1]],                subtitles only, and how long each lasts: the sound has it
     "voice": [["23:27:15.2", "What the laptop said aloud."]],       remade by the same voice where the film has no sound
     "log": [["23:27:55", "Pressed. It refused."]],                  the test's own lines, among the conversation under the name "Test log"
                                                                     ("log_name" for another); with no "session", all the panel has.
                                                                     With neither there is no panel and the film is larger. Words
                                                                     that are subtitles already do not go here or in "results" too
     "results": [["23:27:55", "Set: both counts home"]]}             put on the picture for a few seconds

What the owner said is also a subtitle of its own on the picture, in their colour, at the moment they sent it and not when it was read
(they talk to it, and Claude can be busy: the owner, 27 December 2026). The words come from the session's file through the stream's own filter (conversation.py: no passwords, keys or accounts). A message goes
up when it was said and turns its pages at reading speed; the next one said takes its place. Beside the plan: `film.mp4`, its subtitles
as `film.srt` for YouTube, too. The film itself is never changed.
"""
import array
import datetime
import json
import os
import signal
import subprocess
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import config
import voice

from broadcast import conversation, studio
from broadcast import streamlook as look

RATE = 48000
RUNNING = []                    # the ffmpegs at work, ended with this
VIDEO = (look.MARGIN_X, 104, 1160, 870)                          # x, y, width, height: the camera's 4:3
TALK = (VIDEO[0] + VIDEO[2] + 24, 104, look.WIDTH - 2 * look.MARGIN_X - VIDEO[2] - 24, 870)
ALONE = ((look.WIDTH - 1248) // 2, 104, 1248, 936)               # the same with nothing beside it
SIZE = 25                       # the conversation's letters
SAID_S = 2.5                    # words a second, spoken: a message is sent as its last word is said
RESULT_S = 6                    # a result stays this long
STEP_S = 0.2                    # the words are looked at this often


def ffmpeg(args, what):
    """One ffmpeg to its end. Stopped part way (./ty jobs --stop), it goes too: left running, it wrote into the next one's file."""
    run = subprocess.Popen(["nice", "ffmpeg", "-nostdin", "-loglevel", "error", "-y", *args], stderr=subprocess.PIPE, text=True)
    RUNNING.append(run)
    said = run.communicate()[1]
    if run.returncode:
        raise SystemExit(f"{what}: {said.strip()[-600:]}")


def stopped(number, frame):
    for run in RUNNING:
        if run.poll() is None:
            run.kill()
    os._exit(143)


def video_of(plan):
    """Where the film goes: with nothing to say beside it, in the middle and larger (the owner, 28 December 2026)."""
    return VIDEO if plan.get("session") or plan.get("log") else ALONE


def rate_of(film):
    """The film's own pictures a second: no more are made."""
    said = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0",
                           str(film)], capture_output=True, text=True).stdout.strip().strip(",")
    up, _, down = said.partition("/")
    return max(10, min(30, round(int(up) / int(down or 1))))


def at(plan, text):
    """A time of the plan as seconds since 1970."""
    return datetime.datetime.fromisoformat(f"{plan['date']}T{text}").timestamp()


def pieces(plan):
    """[{"start": in the video, "length", "speed", "from": clock} or a card] in order."""
    out, now = [], 0.0
    for p in plan["pieces"]:
        if "card" in p:
            length, more = p.get("seconds", 7), {"card": p["card"]}
        else:
            a, b, speed = at(plan, p["from"]), at(plan, p["to"]), p.get("speed", 1)
            if b <= a or a < at(plan, plan["starts"]):
                raise SystemExit(f"not a stretch of the film: {p}")
            length, more = (b - a) / speed, {"from": a, "to": b, "speed": speed}
        out.append(dict(more, start=now, length=length))
        now += length
    return out


def placed(found, when):
    """Where a clock time is in the video; None when it was cut. """
    for p in found:
        if "from" in p and p["from"] <= when < p["to"]:
            return p["start"] + (when - p["from"]) / p["speed"]
    return None


def talk_of(plan, found, tidy):
    """([(video second, entries on show)], [(video second, how long, the owner's own words)]): said when it was said, its pages turned at reading speed, all it had been before above it. What
    was said in a stretch that was cut goes up at the next one."""
    # No "session": the panel has the log alone (the owner, 28 December 2026: the talk beside a film of hands at work is irrelevant).
    path = conversation.session_file(plan["session"]) if plan.get("session") else os.devnull
    if not path:
        raise SystemExit("no such session")
    owner = config.hardware().get("stream", {}).get("owner") or "Owner"
    known, first, last = conversation.secrets(), found[0].get("from", at(plan, plan["starts"])), max(p.get("to", 0) for p in found)
    messages = []
    with open(path, encoding="utf-8") as f:
        for m in filter(None, map(conversation.message, f)):
            if not first - 120 <= m["at"] <= last or any(w in m["text"] for w in plan.get("hide", [])):
                continue
            text = conversation.without_accounts(m["text"]) if conversation.safe(m["text"], known) else ""
            if m["who"] == "typed" and text:
                text = plan.get("say_instead", {}).get(text) or tidy(text)
            when = placed(found, m["at"])
            if when is None:
                when = next((p["start"] for p in found if "from" in p and p["from"] >= m["at"]), None)
            if text and when is not None:
                messages.append((when, m, text))
    for t, text in plan.get("log", []):
        when = placed(found, at(plan, t))
        if when is not None:
            messages.append((when, {"who": "log", "at": at(plan, t)}, text))
    messages.sort(key=lambda x: x[0])
    own = []
    for when, m, text in messages:
        if m["who"] == "typed" and placed(found, m["at"]) is not None:
            took = len(text.split()) / SAID_S
            own.append((max(0, when - took), took + 3.5, f"{owner}: “{text}”"))
    for t, text, lasts in plan.get("own", []):
        when = placed(found, at(plan, t))
        if when is not None:
            own.append((when, lasts, f"{owner}: “{text}”"))
    own.sort()
    shown, out = [], []
    for i, (when, m, text) in enumerate(messages):
        until = messages[i + 1][0] if i + 1 < len(messages) else 1e9
        parts = conversation.pages(text)
        for n, page in enumerate(parts, 1):
            if n > 1 and when >= until:
                break
            shown.append({"who": m["who"], "name": {"typed": owner, "log": plan.get("log_name", "Test log")}.get(m["who"], "Claude"), "at": m["at"], "text": page, "part": n,
                          "parts": len(parts), "lively": True})
            out.append((when, list(shown[-8:])))
            when += conversation.reading_s(page)
    return out, own


def spoken(words):
    """The laptop's voice (voice.py) saying `words`: samples at RATE."""
    got = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(voice.file(words)), "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                         capture_output=True, check=True).stdout
    return array.array("h", got)


def card(lines):
    c = look.Canvas()
    y = 150
    c.box((look.MARGIN_X, y, look.WIDTH - look.MARGIN_X, look.HEIGHT - 150), "panel", radius=14)
    c.box((look.MARGIN_X, y, look.MARGIN_X + 10, look.HEIGHT - 150), "accent", radius=5)
    top = c.wrap((look.MARGIN_X + 60, y + 50), lines[0], "bold", 50, 1580, "accent", on="panel") + 24
    for line in lines[1:]:
        done, colour = line.startswith("✓"), "live" if line.startswith("✓") else "attention" if line.startswith("•") else "text"
        top = c.wrap((look.MARGIN_X + 60, top), line, "sans", 34, 1580, colour if done or colour == "attention" else "text", on="panel") + 14
    if top > look.HEIGHT - 160:
        raise SystemExit(f"too much for one card: {lines[0]}")
    return c.image


def picture(plan, clock, entries, result, voice, own, speed):
    """Everything but the film, with a hole where it goes."""
    c = look.Canvas()
    x, y, w, h = video_of(plan)
    c.text((x, 40), plan["title"], "bold", 34, "text")
    if video_of(plan) == VIDEO:
        c.box((TALK[0], TALK[1], TALK[0] + TALK[2], TALK[1] + TALK[3]), "panel", radius=10)
    if entries:
        room = (TALK[0] + 24, TALK[1] + 24, TALK[2] - 48, TALK[3] - 48)
        studio.transcript(c, {"entries": entries}, room, SIZE)
    whole = c.image.convert("RGBA")
    whole.paste((0, 0, 0, 0), (x, y, x + w, y + h))

    def plate(words, kind, size, colour, left, bottom, width, on="panel"):
        under = look.Canvas(width, 400)
        under.image.paste(look.COLOURS[on], (0, 0, width, 400))
        end = under.wrap((18, 12), words, kind, size, width - 36, colour, on=on) + 8
        whole.paste(under.image.crop((0, 0, width, end)).convert("RGBA"), (left, bottom - end))
    # Over the camera's own clock, which is upside down when the camera is.
    said = clock + (f"   {speed}x speed" if speed != 1 else "")
    plate(said, "bold", 26, "attention" if speed != 1 else "text", x + 395 * w // VIDEO[2], y + h - 2, 370 * w // VIDEO[2])
    if voice:
        plate(f"Laptop: “{voice}”", "sans", 34, "text", x + 60, y + h - 70, w - 120)
    if own:
        plate(own, "bold", 42, "background", x + 30, y + h - (190 if voice else 70), w - 60, on="attention")
    if result:
        plate(f"✓ {result}", "bold", 30, "live", x + 20, y + 80, w - 40)
    return whole


def make(fps, plan, film, folder, n, p, talk, own, voices, results):
    """One piece as a video without sound."""
    out = folder / f"{n:03d}.mp4"
    code = ["-c:v", "libx264", "-threads", "3", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(fps),
            "-video_track_timescale", "15360", "-t", f"{p['length']:.3f}", str(out)]
    if "card" in p:
        card(p["card"]).save(folder / f"{n:03d}.png")
        args = ["-loop", "1", "-framerate", str(fps), "-i", str(folder / f"{n:03d}.png")]
    else:
        lines, before, count, held = [], None, 0, 0.0
        steps = max(1, round(p["length"] / STEP_S))
        for k in range(steps):
            t = p["start"] + k * STEP_S
            clock = datetime.datetime.fromtimestamp(p["from"] + k * STEP_S * p["speed"]).strftime("%H:%M:%S  %d %b %Y")
            words = next((e for when, e in reversed(talk) if when <= t), [])
            now = (clock, len(words) and (words[-1]["at"], words[-1]["part"]),
                   next((r for when, r in reversed(results) if when <= t < when + RESULT_S), None),
                   next((v for when, length, v in voices if when <= t < when + length + 0.8), None),
                   next((w for when, length, w in own if when <= t < when + length), None))
            if now != before:
                if before:
                    lines.append(f"duration {held:.3f}")
                name, count, before, held = f"{n:03d}-{count:04d}.png", count + 1, now, 0.0
                picture(plan, clock, words, now[2], now[3], now[4], p["speed"]).save(folder / name, compress_level=1)
                lines.append(f"file {name}")
            held += STEP_S
        lines += [f"duration {held:.3f}", lines[-1]]        # the last one is named twice, or its duration is dropped
        (folder / f"{n:03d}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
        x, y, w, h = video_of(plan)
        turned = "hflip,vflip," if plan.get("turn") == 180 else ""
        graph = (f"[0:v]{turned}setpts=(PTS-STARTPTS)/{p['speed']},fps={fps},scale={w}:{h}:flags=lanczos,"
                 f"pad={look.WIDTH}:{look.HEIGHT}:{x}:{y}[f];[1:v]fps={fps},format=rgba[o];[f][o]overlay=eof_action=repeat[v]")
        args = ["-ss", f"{p['from'] - at(plan, plan['starts']):.3f}", "-t", f"{p['to'] - p['from']:.3f}", "-i", str(film),
                "-f", "concat", "-i", str(folder / f"{n:03d}.txt"), "-filter_complex", graph, "-map", "[v]", "-an"]
    ffmpeg([*args, *code], f"part {n} was not made")
    return out


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def main(path, say=print):
    path = Path(path or "")
    if not path.is_file():
        raise SystemExit("./ty stream film PLAN.json (what it holds: the top of broadcast/filmtalk.py)")
    plan = json.loads(path.read_text(encoding="utf-8"))
    film, folder = path.parent / plan["film"], path.parent / "film-parts"
    if not film.is_file():
        raise SystemExit(f"no film at {film}")
    folder.mkdir(exist_ok=True)
    signal.signal(signal.SIGTERM, stopped)
    fps = rate_of(film)
    found = pieces(plan)
    length = found[-1]["start"] + found[-1]["length"]
    say(f"{len(found)} parts, {int(length) // 60} min {int(length) % 60} s")
    talk, own = talk_of(plan, found, conversation.proofread)
    results = [(placed(found, at(plan, t)), words) for t, words in plan.get("results", []) if placed(found, at(plan, t)) is not None]
    sound, voices, subtitles = array.array("h", bytes(2 * int(length * RATE))), [], []
    for t, words in plan.get("voice", []):
        when = placed(found, at(plan, t))
        if when is None:
            continue
        samples = spoken(words)
        first = int(when * RATE)
        for k, v in enumerate(samples[:max(0, len(sound) - first)]):
            sound[first + k] = v
        voices.append((when, len(samples) / RATE, words))
        subtitles.append((when, len(samples) / RATE + 0.8, f"Laptop: {words}"))
        say(f"  voice at {when:.1f} s, {len(samples) / RATE:.1f} s: {words}")
    for t, words, lasts in plan.get("spoken", []):          # in the film's own sound already
        when = placed(found, at(plan, t))
        if when is not None:
            voices.append((when, lasts, words))
            subtitles.append((when, lasts + 0.8, f"Laptop: {words}"))
    lines = sorted(subtitles + own)
    lines = [(a, min(long, max(0.5, after[0] - a)), words) for (a, long, words), after in zip(lines, [*lines[1:], (1e9,)])]   # one at a time
    (path.parent / "film.srt").write_text("\n".join(
        f"{n}\n{stamp(a)} --> {stamp(a + long)}\n{words}\n" for n, (a, long, words) in enumerate(lines, 1)), encoding="utf-8")
    heard_in = [(film, at(plan, plan["starts"]))]
    if plan.get("laptop"):
        heard_in.append((path.parent / plan["laptop"][0], at(plan, plan["laptop"][1])))
    # The film's own sound and the laptop's, where there is any and it is not sped up.
    for p, (kept, began) in ((p, h) for p in found for h in heard_in):
        if p.get("speed") == 1:
            got = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", f"{p['from'] - began:.3f}", "-t",
                                  f"{p['length']:.3f}", "-i", str(kept), "-vn", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                                 capture_output=True).stdout
            heard, first = array.array("h", got[:len(got) // 2 * 2]), int(p["start"] * RATE)
            for k, v in enumerate(heard[:max(0, len(sound) - first)]):
                sound[first + k] = max(-32768, min(32767, sound[first + k] + v))
    if plan.get("sound"):
        kept, began = path.parent / plan["sound"][0], at(plan, plan["sound"][1])
        for p in (p for p in found if p.get("speed") == 1):
            late = max(0.0, began - p["from"])          # the part of the piece before it began keeps the film's own
            got = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-ss", f"{p['from'] + late - began:.3f}", "-t",
                                  f"{max(0.0, p['length'] - late):.3f}", "-i", str(kept), "-vn", "-f", "s16le", "-ac", "1", "-ar", str(RATE), "-"],
                                 capture_output=True).stdout
            heard, first = array.array("h", got[:len(got) // 2 * 2]), int((p["start"] + late) * RATE)
            for k, v in enumerate(heard[:max(0, len(sound) - first)]):
                sound[first + k] = v
    with wave.open(str(folder / "sound.wav"), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes(sound.tobytes())
    with ThreadPoolExecutor(2) as pool:
        made = []
        for part in pool.map(lambda x: make(fps, plan, film, folder, x[0], x[1], talk, own, voices, results), enumerate(found)):
            made.append(part)
            say(f"  part {len(made)} of {len(found)} made")
    (folder / "all.txt").write_text("".join(f"file {m.name}\n" for m in made), encoding="utf-8")
    out = path.parent / "film.mp4"
    ffmpeg(["-f", "concat", "-i", str(folder / "all.txt"), "-i", str(folder / "sound.wav"), "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
            "-ac", "2", "-movflags", "+faststart", str(out)], "not joined")
    say(f"made {out}")
    return 0
