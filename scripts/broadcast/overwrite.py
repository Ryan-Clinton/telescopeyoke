"""Words of the conversation taken out of a stream's recording, or others put in their place.

    ./ty stream overwrite RECORDING "a name"                           take it out
    ./ty stream overwrite RECORDING "a name" --with "someone"          or put this there
      [--session ID]     the conversation, for a stream from before the log (cutlist.py) kept its words

For what was typed and should not have been (the owner, 27 December 2026: a
username pasted from Discord). The stream drew the words itself, on a plain
panel, so a line is drawn again exactly as it was, less those words, and laid
over the old one in every frame that has it: nothing is blurred and nothing
shows that it was there. The recording is not changed: the patches are kept
beside it (RECORDING.patches/), and `chain` lays them over as it is edited.

Each line is looked for where the stream draws the conversation, large or in
the side panel, by its shape: first in the recording's key frames (every few
seconds), then ten times a second round each find.
"""
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

W, H = 1920, 1080
ALIKE = 0.8                # a line this like its own drawing is that line (another is under 0.5)
FPS = 10
FADE_S = 0.35              # a crossfade either side (300 ms), in which it is half there
ROUND_S = 7                # looked at closely this far either side of a key frame that has it


def places():
    """(x, top, bottom, width, size) of the two places the 16:9 picture has the conversation in."""
    from broadcast import studio
    sx, sy, sw, sh = studio.STACK_BOX
    px, py, pw, ph = studio.PANEL_BOX
    return ((sx + 40, sy, sy + sh, sw - 80, studio.LARGE), (px + 28, py, py + ph, pw - 56, studio.PANEL_SIZE))


def changed(rows, words, instead=""):
    """[(row, new row)] of the drawn `rows` with `words` in them, which may
    run on from one row to the next. Case and spacing do not matter."""
    text, where = "", []
    for n, row in enumerate(rows):
        if text:
            text, where = text + " ", where + [None]
        text, where = text + row, where + [(n, i) for i in range(len(row))]
    gone, first = {}, {}
    wanted = r"\s+".join(re.escape(w) for w in words.split()).replace(r"\\s", r"\s")
    for m in re.finditer(wanted, text, re.I) if wanted else ():
        spot = [p for p in where[m.start():m.end()] if p]
        for n, i in spot:
            gone.setdefault(n, set()).add(i)
        first.setdefault(spot[0][0], set()).add(spot[0][1])
    out = []
    for n, lost in sorted(gone.items()):
        new = "".join((instead if i in first.get(n, ()) else "") + ("" if i in lost else ch)
                      for i, ch in enumerate(rows[n]))
        out.append((rows[n], re.sub(r"\s+", " ", new).strip()))
    return out


def lines(pages, words, instead=""):
    """Every line to look for: {"x", "top", "bottom", "width", "size", "old", "new"}."""
    from broadcast import studio
    out, seen = [], set()
    for x, top, bottom, width, size in places():
        for page in pages:
            for old, new in changed(studio.lines_of(studio._MEASURE, page, size, width), words, instead):
                if (old, size) not in seen:
                    seen.add((old, size))
                    out.append({"x": x, "top": top, "bottom": bottom, "width": width, "size": size,
                                "old": old, "new": new})
    return out


def drawn(words, size, width, colour="text"):
    """A line as the stream draws it, on the panel."""
    from broadcast import streamlook as look
    c = look.Canvas(width, int(size * 1.3))
    c.box((-20, -20, width + 20, size * 2), "panel", radius=0)
    while size > 10 and c.measure(words, "sans", size) > width:
        size -= 1
    c.text((0, 0), words, "sans", size, colour, on="panel")
    return c.image.convert("RGB")


def spot(grey, line):
    """(how alike, y) of the best place for `line` in a grey picture."""
    import cv2
    want = line.get("shape")
    if want is None:
        whole = np.asarray(drawn(line["old"], line["size"], line["width"]).convert("L"), np.float32)
        used = np.flatnonzero((whole > whole.min() + 40).any(axis=0))
        want = line["shape"] = whole[:, : int(used[-1]) + 3] if len(used) else whole
    strip = grey[line["top"]:line["bottom"], line["x"]:line["x"] + want.shape[1]].astype(np.float32)
    found = cv2.matchTemplate(strip, want, cv2.TM_CCOEFF_NORMED)[:, 0]
    y = int(np.argmax(found))
    return float(found[y]), line["top"] + y


def frames(video, start=0.0, length=None, fps=None):
    """(time, grey picture) of the key frames, or `fps` a second of a stretch."""
    cmd = ["nice", "ffmpeg", "-loglevel", "info", "-nostats", "-threads", "2", *([] if fps else ["-skip_frame", "nokey"]),
           "-ss", f"{start:.3f}", *(["-t", f"{length:.3f}"] if length else []), "-copyts", "-i", str(video), "-an",
           "-vf", (f"fps={fps}," if fps else "") + "showinfo,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"]
    import threading
    run = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    times = []

    def listen():
        for row in run.stderr:
            m = re.search(rb"pts_time:\s*([\d.]+)", row)
            if m:
                times.append(float(m.group(1)))
    t = threading.Thread(target=listen, daemon=True)
    t.start()
    out, n = [], 0
    while len(raw := run.stdout.read(W * H)) == W * H:
        out.append(np.frombuffer(raw, np.uint8).reshape(H, W))
        while len(times) <= n:
            if not t.is_alive() and len(times) <= n:
                break
            t.join(0.001)
        if n < len(times):
            yield times[n], out.pop()
        n += 1
    run.wait()


def length_of(video):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(video)], capture_output=True, text=True, check=True).stdout)


def find(video, wanted, say=print):
    """[{"from", "to", "y", "line", "bright"}]: each stretch a line stayed in one place."""
    whole, parts = length_of(video), 4

    def coarse(n):
        return [t for t, grey in frames(video, n * whole / parts, whole / parts)
                if any(spot(grey, w)[0] >= ALIKE for w in wanted)]
    for w in wanted:
        spot(np.zeros((H, W), np.uint8), w)              # its shape, drawn once before the threads
    with ThreadPoolExecutor(parts) as ex:
        hits = sorted(t for found in ex.map(coarse, range(parts)) for t in found)
    spans = []
    for t in hits:
        if spans and t - ROUND_S <= spans[-1][1]:
            spans[-1][1] = t + ROUND_S
        else:
            spans.append([max(0.0, t - ROUND_S), t + ROUND_S])
    say(f"{len(hits)} key frames have it, in {len(spans)} stretch{'es' if len(spans) != 1 else ''}")

    def close(span):
        out, open_ = [], {}
        for t, grey in frames(video, span[0], span[1] - span[0], FPS):
            for n, w in enumerate(wanted):
                alike, y = spot(grey, w)
                if alike < ALIKE:
                    continue
                last = open_.get(n)
                bright = float(np.percentile(grey[y:y + w["size"], w["x"]:w["x"] + w["shape"].shape[1]], 99.5))
                if last and abs(last["y"] - y) <= 1 and t - last["to"] < 0.35:
                    last["to"], last["bright"] = t, max(last["bright"], bright)
                else:
                    open_[n] = {"from": t, "to": t, "y": y, "line": n, "bright": bright}
                    out.append(open_[n])
        return out
    with ThreadPoolExecutor(parts) as ex:
        return sorted((f for found in ex.map(close, spans) for f in found), key=lambda f: f["from"])


def patches(video, wanted, found, folder):
    """The new lines as pictures in `folder`, and patches.json saying when and where each goes."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    try:
        kept = json.loads((folder / "patches.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        kept = []
    for f in found:
        w = wanted[f["line"]]
        name = f"{len(kept):03d}.png"
        drawn(w["new"], w["size"], w["width"], "text" if f["bright"] > 205 else "secondary").save(folder / name)
        kept.append({"from": round(max(0, f["from"] - FADE_S), 2), "to": round(f["to"] + FADE_S, 2),
                     "x": w["x"], "y": f["y"], "picture": name})
    (folder / "patches.json").write_text(json.dumps(kept, indent=1), encoding="utf-8")
    return kept


def folder_of(video):
    return Path(f"{video}.patches")


def chain(video, start, end, into="0:v", out="clean", first=1):
    """(ffmpeg inputs, filter) laying the kept patches over `video` from
    `start` to `end`, read from `start` so that its time is 0 there."""
    try:
        kept = json.loads((folder_of(video) / "patches.json").read_text(encoding="utf-8"))
    except OSError:
        kept = []
    kept = [p for p in kept if p["to"] > start and p["from"] < end]
    inputs, steps, last = [], [], into
    for n, p in enumerate(kept):
        inputs += ["-i", str(folder_of(video) / p["picture"])]
        name = out if n == len(kept) - 1 else f"p{n}"
        steps.append(f"[{last}][{first + n}:v]overlay={p['x']}:{p['y']}:"
                     f"enable='between(t,{p['from'] - start:.2f},{p['to'] - start:.2f})'[{name}]")
        last = name
    return inputs, ";".join(steps) or f"[{into}]null[{out}]"


def pages_of(words, session=None):
    """The pages with `words` in them: from the log of what was on the
    screen, or, for a stream from before it, from the session itself."""
    from broadcast import conversation, cutlist
    if session:
        path = conversation.session_file(session)
        if path is None:
            raise SystemExit(f"No session {session} on this computer.")
        with open(path, encoding="utf-8") as f:
            said = [m["text"] for m in map(conversation.message, f) if m]
        pages = [p for text in said for p in conversation.pages(text)]
    else:
        pages = [p for r in cutlist.read() for p in r.get("words") or []]
    want = " ".join(words.lower().split())
    return list(dict.fromkeys(p for p in pages if want in " ".join(p.lower().split())))


def main(video, words, instead="", session=None, say=print):
    """`./ty stream overwrite`: 0 when the words were found and patched."""
    if not video or not Path(video).is_file() or not (words or "").strip():
        raise SystemExit('./ty stream overwrite RECORDING "the words" [--with "others"]')
    pages = pages_of(words, session)
    if not pages:
        say(f"{words!r} is on no page of the conversation. A stream from before the log needs --session ID.")
        return 1
    wanted = lines(pages, words, instead)
    found = find(video, wanted, say)
    if not found:
        say("Not on the screen in this recording.")
        return 1
    patches(video, wanted, found, folder_of(video))
    for f in found:
        say(f"{int(f['from']) // 60}:{f['from'] % 60:04.1f} to {int(f['to']) // 60}:{f['to'] % 60:04.1f}  "
            f"{wanted[f['line']]['old']!r} -> {wanted[f['line']]['new']!r}")
    say(f"{len(found)} patches kept in {folder_of(video)}; they go on when it is edited.")
    return 0
