"""`./ty stream edit PLAN.json`: a recording of the stream made into the video
to put up (docs/streaming.md, "Editing the recording afterwards").

The plan says what each stretch is; how fast each goes, which gaps get a card
and what the card looks like are `cutlist`'s rules, the same for every edit.
Beside the recording, in seconds of it:

    {"recording": "original.mkv",
     "pieces": [{"from": 1405, "to": 2028, "do": "quiet", "why": "a star field"},
                {"from": 2028, "to": 2130, "do": "talk", "why": "conversation"},
                {"from": 2130, "to": 2700, "do": "cut", "why": "...", "card": ["TITLE", "What happened."]}],
     "clock": [[0, 73700]],          the picture's clock: at this second it read this many seconds past midnight
     "zone": "UTC",                  how its clock was marked, GMT when not said
     "ticker": [[2160, 2215]]}       when the old streams' news line rolled along the bottom

`"speed": 128` on a piece is used in place of the rule's own speed.
`"card": false` leaves a gap without one, where the conversation around it says
enough. A night that YouTube has in several videos is one edit (the owner, 27 December
2026): a plan of plans, in order, with a card for each time between them:

    {"join": ["../FIRST/edit.json", {"card": ["TITLE", "What happened."]}, "../SECOND/edit.json"]}

A badge by the clock says the speed. A ticker is covered, with the clock still
running over it: rolling words cannot be read sped up (the owner, 27 December
2026). Patches kept by `overwrite` go on by themselves. The recording is never
changed; the edit is `edit.mp4` beside the plan.
"""
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from broadcast import cutlist, overwrite
from broadcast import streamlook as look

AT_ONCE = 4                # ffmpegs, two threads each
CHUNK_S = 240              # a long stretch is made in parts of this much recording, side by side
KEYS_FROM = 128           # from this speed a recording's key frames alone are used
BADGE = (728, 994)         # left of the clock: "coming up", on its right, can be long enough to reach it
FPS = 30


def badge(speed, path):
    colour = "live" if speed == 1 else "attention" if speed < 8 else "accent"
    c = look.Canvas(140, 40)
    c.box((0, 2, 138, 37), "panel", outline=colour, width=2, radius=8)
    arrows = "▶" * (1 if speed == 1 else 2 if speed < 8 else 3)
    c.text((69, 20), f"{arrows} {speed}x", "bold", 20, colour, on="panel", anchor="mm")
    c.image.convert("RGB").save(path)


def clock_at(clock, t):
    """What the picture's clock read at `t` seconds, in seconds past midnight; None when not known."""
    known = [(a, b) for a, b in clock if a <= t] or clock[:1]
    return known[-1][1] + t - known[-1][0] if known else None


def cover(plan, start, end):
    """The filter hiding the ticker between `start` and `end`: the footer blank, the clock drawn again."""
    x0, x1 = look.MARGIN_X, look.WIDTH - look.MARGIN_X
    y = look.HEIGHT - look.MARGIN_Y - 24
    font = look.font("mono", 21)
    left, top, right, _ = font.getbbox("00:00:00 GMT")
    colour = "0x{:02x}{:02x}{:02x}".format
    steps = []
    for a, b in plan.get("ticker") or []:
        if b <= start or a >= end:
            continue
        on = f"enable='between(t,{max(a - start, 0):.2f},{b - start:.2f})'"
        steps.append(f"drawbox={x0}:{y - 10}:{x1 - x0}:38:{colour(*look.COLOURS['background'])}:fill:{on}")
        # A jump in the clock inside the ticker is not drawn: one offset a part is near enough for its seconds.
        now = clock_at(plan.get("clock") or [], max(a, start))
        if now is not None:
            steps.append(f"drawtext=fontfile={font.path}:fontsize=21:fontcolor={colour(*look.COLOURS['secondary'])}:"
                         f"x={look.WIDTH // 2 - (right - left) // 2}:y={y + top}:"
                         f"text='%{{pts\\:gmtime\\:{int(now - max(a - start, 0)) % 86400}\\:%T}} {plan.get('zone', 'GMT')}':{on}")
    return ",".join(steps)


def parts(plan):
    """What to make, in order: ("piece", from, to, speed) or ("card", title, words)."""
    found, out = plan["pieces"], []
    cards = {g["from"]: g for g in cutlist.gaps(found) if g["card"]}
    for p, speed in zip(found, cutlist.speeds(found)):
        if speed is None:
            if p["from"] in cards and p.get("card") is not False:
                g = cards[p["from"]]
                words = p.get("card")
                if not words:
                    clock = plan.get("clock") or []
                    a, b = clock_at(clock, g["from"]), clock_at(clock, g["to"])
                    if a is None:
                        continue                    # no times known: nothing to say
                    midnight = cutlist.time.mktime((2026, 1, 1, 0, 0, 0, 0, 0, 0))
                    words = cutlist.card_words(dict(g, **{"from": midnight + a, "to": midnight + b}))
                out.append(("card", *words))
            continue
        count = max(1, round((p["to"] - p["from"]) / CHUNK_S))
        step = (p["to"] - p["from"]) / count
        out += [("piece", p["from"] + n * step, p["from"] + (n + 1) * step, speed) for n in range(count)]
    return out


def night(path):
    """[(plan, recording, part)] of a plan, or of all those it joins."""
    plan = json.loads(path.read_text(encoding="utf-8"))
    if "join" not in plan:
        return [(plan, path.parent / plan["recording"], p) for p in parts(plan)]
    out = []
    for x in plan["join"]:
        out += [(plan, None, ("card", *x["card"]))] if isinstance(x, dict) else night(path.parent / x)
    return out


def make(plan, video, folder, n, part):
    out = folder / f"{n:03d}.mp4"
    video_args = ["-c:v", "libx264", "-threads", "2", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                  "-g", str(2 * FPS), "-video_track_timescale", "15360", str(out)]
    if part[0] == "card":
        cutlist.card(*part[1:]).save(folder / f"card{n}.png")
        end = cutlist.CARD_S * FPS
        args = ["-loop", "1", "-framerate", str(FPS), "-t", str(cutlist.CARD_S), "-i", str(folder / f"card{n}.png"),
                "-vf", f"fade=in:0:9,fade=out:{end - 9}:9"]
    else:
        _, start, end, speed = part
        extra, chain = overwrite.chain(video, start, end, into="full", out="clean", first=2)
        hide = cover(plan, start, end)
        # A stream sent in 720p, as when the upload fell behind, is brought up to the size everything is drawn at.
        graph = (f"[0:v]scale={look.WIDTH}:{look.HEIGHT}[full];{chain};[clean]{hide + ',' if hide else ''}setpts=(PTS-STARTPTS)/{speed},fps={FPS}[s];"
                 f"[s][1:v]overlay={BADGE[0]}:{BADGE[1]}[o]")
        # YouTube's recordings have a key frame every 5 s or so, about what 128x shows: the rest need no decoding.
        keys = ["-skip_frame", "nokey"] if speed >= KEYS_FROM else []
        args = ["-threads", "2", *keys, "-ss", f"{start:.3f}", "-t", f"{end - start:.3f}", "-i", str(video),
                "-i", str(folder / f"badge{speed}.png"), *extra, "-filter_complex", graph, "-map", "[o]", "-an",
                "-t", f"{(end - start) / speed:.3f}"]
    done = subprocess.run(["nice", "ffmpeg", "-loglevel", "error", "-y", *args, *video_args],
                          capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"part {n} was not made: {done.stderr.strip()[-400:]}")
    return out


def main(path, say=print):
    """Makes the edit; 0 when done."""
    path = Path(path or "")
    if not path.is_file():
        raise SystemExit("./ty stream edit PLAN.json (docs/streaming.md says what is in it)")
    folder = path.parent / "edit-parts"
    folder.mkdir(exist_ok=True)
    whole = night(path)
    todo = [p for _, _, p in whole]
    if not todo:
        raise SystemExit("Nothing is left of it: not worth putting up.")
    for speed in {p[3] for p in todo if p[0] == "piece"}:
        badge(speed, folder / f"badge{speed}.png")
    length = sum(cutlist.CARD_S if p[0] == "card" else (p[2] - p[1]) / p[3] for p in todo)
    say(f"{len(todo)} parts, {int(length) // 60} min {int(length) % 60} s once edited")
    with ThreadPoolExecutor(AT_ONCE) as pool:
        jobs = {pool.submit(make, plan, video, folder, n, p): n for n, (plan, video, p) in enumerate(whole)}
        for k, job in enumerate(as_completed(jobs), 1):
            job.result()
            say(f"part {k} of {len(todo)}")
    (folder / "list.txt").write_text("".join(f"file '{n:03d}.mp4'\n" for n in range(len(todo))), encoding="utf-8")
    # A silent sound track: YouTube takes a video without one, some players do not.
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-i", str(folder / "list.txt"),
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "64k", "-shortest", "-movflags", "+faststart", str(path.parent / "edit.mp4")],
                   check=True)
    say(f"made {path.parent / 'edit.mp4'}")
    return 0
