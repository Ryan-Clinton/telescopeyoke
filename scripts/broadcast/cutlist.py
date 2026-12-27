"""What was on the stream, minute by minute, for editing its recording afterwards.

    ./ty stream cuts              the last stream's list: what to keep, speed up and cut
    ./ty stream cuts 2026-12-28   the stream that began that evening
    ./ty stream cuts --without "profile picture"      and cut whenever those words were on the screen
    ./ty stream cuts --remove 22:31:10-22:33:00       and cut between two times on the picture's clock

While on air stream.py notes what is on the picture each time it changes
(cache/stream-log.jsonl), as facts; `treatment` is worked out from them when
the list is read, so the rules can change without losing a night. The owner's
rules (27 December 2026): the conversation at 4x, the security camera showing
them at 1x; waiting for cloud, a stream that was not arriving and a setup card
left up with nothing happening cut out. A cut at the start or the end is only a
trim; a long one in the middle has a card for a few seconds saying what
happened and when (`gaps`, `card_words`); a stream with next to nothing left is
not worth putting up (`worth`).
Times are the clock's: the picture has a clock with seconds on it, which is
how a list is laid against YouTube's recording.

What should not have been shown is cut out whole, never blurred (the owner,
27 December 2026). The log keeps the words on the screen, so anything the
conversation's filter would stop now is found and cut without being asked,
from before it went up until it had scrolled off.
"""
import json
import time

import config

LOG = config.DATA / "cache" / "stream-log.jsonl"
BEAT_S = 60                # a line at least this often, so a watcher that was killed shows as a gap
STALL_S = 5                # no picture handed over for this long: viewers had a frozen picture or the circle
NIGHT_GAP_S = 4 * 3600     # off air for longer than this: another night's stream
SHORT_S = 15               # a sped-up or cut piece shorter than this is not worth the jump
LEAK_BEFORE_S, LEAK_AFTER_S = 2, 6     # cut either side of a leak: a page is drawn, and faded, a few seconds late
SPEEDS = {"normal": 1, "talk": 4, "quiet": 8, "cut": None}
# The longer a quiet stretch, the faster it goes (the owner, 27 December 2026):
# the slowest of these that has it over in QUIET_S, and the last for anything longer.
QUIET_SPEEDS, QUIET_S = (8, 12, 16, 24, 32, 48, 64), 40
CARD_FROM_S = 120          # a gap in the middle at least this long is explained by a card
CARD_S = 6                 # the card is up this long
WORTH_S = 120              # less than this of anything but quiet imaging, as recorded: not worth putting up
NOT_ARRIVING = ("open", "restart", "no-ingest")      # youtube.diagnose: nothing for viewers to see


def facts(on, mode, directed, sources, youtube=None):
    """What is on the picture now, from the watch loop's own answers."""
    from broadcast import director
    talk = sources.get("talk") or {}
    return {"words": _words(talk) if talk.get("recent") or sources.get("view") == "conversation" else [],
            "on": bool(on), "shown": mode if mode in ("focus", "polar") else sources.get("view") or "sky",
            "person": bool(sources.get("person")), "moving": bool(sources.get("moving")),
            "talking": bool(talk.get("lively")), "cloud": directed.get("programme") == director.CLOUD,
            "bagged": bool(sources.get("bagged")), "setup": mode == "cloud",
            "target": directed.get("target"), "activity": directed.get("activity"), "youtube": youtube}


_SEEN = [None, []]         # the last pages asked about and what was on show, as this is asked ten times a second


def _words(talk):
    from broadcast import studio
    entries = talk.get("entries") or []
    key = [(e["at"], e["part"], e["text"]) for e in entries]
    if key != _SEEN[0]:
        _SEEN[:] = key, [e["text"] for e in studio.on_show(entries)] if entries else []
    return _SEEN[1]


class Log:
    """Writes a line when the facts change, and every BEAT_S on air."""

    def __init__(self, path=None):
        self.path, self.last, self.wrote_at, self.seen_at = path or LOG, None, 0.0, None

    def note(self, found, now):
        from broadcast import director
        was_on = bool(self.last and self.last["on"])
        if was_on and now - self.seen_at > STALL_S:
            director._append(self.path, {"at": self.seen_at, "on": False, "stalled": True})
            self.last = None
        self.seen_at = now
        if found == self.last or (not found["on"] and not was_on and self.last is not None) \
                or (self.last is None and not found["on"]):
            if not found["on"] or now - self.wrote_at < BEAT_S:
                return
        director._append(self.path, {"at": now, **found})
        self.last, self.wrote_at = found, now

    def close(self, now):
        if self.last and self.last["on"]:
            self.note(dict(self.last, on=False), now)


def treatment(f):
    """("normal", "talk", "quiet" or "cut", why) for one stretch's facts."""
    if not f.get("on"):
        return "cut", "the picture froze" if f.get("stalled") else "off air"
    if f.get("youtube") in NOT_ARRIVING:
        return "cut", "not arriving at YouTube"
    if f["shown"] == "camera" and (f["person"] or f["moving"]) and not f["bagged"]:
        return "normal", "someone at the telescope" if f["person"] else "the telescope moving"
    if f["talking"]:
        return "talk", "conversation"
    if f["cloud"] or f["bagged"]:
        return "cut", "waiting for cloud"
    if f["shown"] in ("focus", "polar"):
        return "talk", {"focus": "focusing", "polar": "polar aligning"}[f["shown"]]
    if f["setup"]:
        return "cut", "the setup card"         # nobody talking, nobody there, nothing moving
    return "quiet", " ".join(str(w) for w in (f.get("activity"), f.get("target")) if w) or "quiet"


def _lines(path):
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict):
            out.append(r)
    return out


def read(path=None):
    return [r for r in _lines(path or LOG) if "at" in r]


def nights(records):
    """The records of each stream, oldest first: a new one after NIGHT_GAP_S off air."""
    out, on_until = [], None
    for r in records:
        if on_until is None or r["at"] - on_until > NIGHT_GAP_S:
            out.append([])
        out[-1].append(r)
        on_until = r["at"]
    return [n for n in out if any(r["on"] for r in n)]


def leaks(records, words=()):
    """[(from, to)] of when something not for showing was on the screen: what
    the conversation's filter stops today, or any of `words`."""
    from broadcast import conversation
    known = conversation.secrets()
    wanted = [" ".join(w.lower().split()) for w in words if w.strip()]
    out = []
    for r, after in zip(records, [*records[1:], None]):
        shown = " ".join(" ".join(r.get("words") or []).split())
        if not shown or not (conversation.ACCOUNT.search(shown) or not conversation.safe(shown, known)
                             or any(w in shown.lower() for w in wanted)):
            continue
        a, b = r["at"] - LEAK_BEFORE_S, (after or r)["at"] + LEAK_AFTER_S
        if out and a <= out[-1][1]:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def take_out(found, spans):
    """The pieces with each (from, to) of `spans` cut out of them."""
    out = [(p["from"], p["to"], p["do"], p["why"]) for p in found]
    for a, b in spans:
        now = []
        for f, t, do, why in out:
            if do == "cut" or t <= a or f >= b:
                now.append((f, t, do, why))
                continue
            now += [x for x in ((f, a, do, why), (max(f, a), min(t, b), "cut", "taken out"), (b, t, do, why)) if x[1] > x[0]]
        out = now
    return [{"from": a, "to": b, "do": do, "why": why} for a, b, do, why in _join(out)]


def clock_span(text, began):
    """(from, to) of "22:31:10-22:33:00" on the night that began at `began`."""
    def at(word):
        h, m, *s = (int(x) for x in word.split(":"))
        day = time.localtime(began)
        t = time.mktime((*day[:3], h, m, s[0] if s else 0, 0, 0, -1))
        return t if t >= began - 3600 else time.mktime((*day[:2], day[2] + 1, h, m, s[0] if s else 0, 0, 0, -1))
    try:
        a, b = (at(w.strip()) for w in text.split("-"))
    except (ValueError, TypeError):
        raise SystemExit(f"--remove needs two times, 22:31:10-22:33:00, not {text!r}") from None
    if b <= a:
        raise SystemExit(f"--remove {text}: the second time is not after the first")
    return a, b


def pieces(records):
    """[{"from", "to", "do", "why"}] for one night: each stretch until the
    next, a silence past the beat cut (the watcher was gone), and pieces too
    short to be worth a jump given to the one before."""
    raw = []
    for r, after in zip(records, [*records[1:], None]):
        end = after["at"] if after else r["at"]
        do, why = treatment(r)
        if r["on"] and end - r["at"] > BEAT_S + 30:
            raw += [(r["at"], r["at"] + BEAT_S, do, why), (r["at"] + BEAT_S, end, "cut", "off air")]
        elif end > r["at"]:
            raw.append((r["at"], end, do, why))
    joined = _join(raw)
    out = []
    for i, (a, b, do, why) in enumerate(joined):
        held = b - a < SHORT_S and do in ("quiet", "cut") and why not in ("off air", "the picture froze",
                                                                        "not arriving at YouTube")
        if held and out and out[-1][2] in ("normal", "talk"):
            do, why = out[-1][2:]
        out.append((a, b, do, why))
    return [{"from": a, "to": b, "do": do, "why": why} for a, b, do, why in _join(out)]


def _join(found):
    out = []
    for a, b, do, why in found:
        if out and out[-1][2:] == (do, why) and a - out[-1][1] < 1:
            out[-1] = (out[-1][0], b, do, why)
        else:
            out.append((a, b, do, why))
    return out


def speeds(found):
    """The speed of each piece, None where it is cut. Quiet pieces that follow
    one another (one target to the next) are one stretch, at one speed. A piece's
    own "speed", when a plan gives one, wins."""
    out, n = [], 0
    while n < len(found):
        end = n + 1
        if found[n]["do"] == "quiet":
            while end < len(found) and found[end]["do"] == "quiet":
                end += 1
            long = found[end - 1]["to"] - found[n]["from"]
            speed = next((x for x in QUIET_SPEEDS if long / x <= QUIET_S), QUIET_SPEEDS[-1])
        else:
            speed = SPEEDS[found[n]["do"]]
        out += [speed and (p.get("speed") or speed) for p in found[n:end]]
        n = end
    return out


def gaps(found):
    """Each run of cut pieces: {"from", "to", "why", "place", "card"}. `why` is
    what most of it was, `place` "start", "middle" or "end"; `card` whether it
    is to be explained."""
    out = []
    for n, p in enumerate(found):
        if p["do"] != "cut":
            continue
        if n and found[n - 1]["do"] == "cut":
            out[-1]["to"], out[-1]["last"] = p["to"], n
        else:
            out.append({"from": p["from"], "to": p["to"], "first": n, "last": n, "spent": {}})
        spent = out[-1]["spent"]
        spent[p["why"]] = spent.get(p["why"], 0) + p["to"] - p["from"]
    done = []
    for g in out:
        place = "start" if g["first"] == 0 else "end" if g["last"] == len(found) - 1 else "middle"
        # Off air is said only when nothing else was: a restart inside a cloud wait is still the cloud wait.
        why = max(g["spent"], key=lambda w: (w != "off air", g["spent"][w]))
        done.append({"from": g["from"], "to": g["to"], "why": why, "place": place,
                     "card": place == "middle" and g["to"] - g["from"] >= CARD_FROM_S})
    return done


def cleared(a, b, path=None):
    """When the owner's phone was first told between `a` and `b` that the sky had cleared, or None."""
    for r in _lines(path or config.DATA / "cache" / "sent.jsonl"):
        if a <= (r.get("time") or 0) <= b and str(r.get("text", "")).startswith("The sky has cleared"):
            return r["time"]
    return None


def card_words(gap, clear_at=None):
    """(title, words) of the card for a gap: what happened and when, only what is known."""
    def clock(t):
        return time.strftime("%H:%M", time.localtime(t))
    between = f"between {clock(gap['from'])} and {clock(gap['to'])}"
    if gap["why"] == "waiting for cloud":
        return "CLOUD WATCH", f"Cloud watch was on {between}." + (
            f" The skies cleared again at {clock(clear_at)}." if clear_at else "")
    return {"the setup card": ("NOTHING TO SEE", f"The setup screen was left up {between} with nothing happening."),
            "taken out": ("LEFT OUT", f"The part {between} has been left out."),
            "off air": ("OFF AIR", f"The stream was off {between}."),
            }.get(gap["why"], ("STREAM TROUBLE", f"The stream was not getting through {between}."))


def card(title, words):
    """The card as the stream would draw it, 1920x1080."""
    from broadcast import streamlook as look
    def words_from(c, y):
        top = c.wrap((420, y + 54), title, "bold", 52, 1080, "accent", on="panel") + 14
        return c.wrap((420, top), words, "sans", 40, 1080, "text", on="panel")
    h = max(320, words_from(look.Canvas(), 0) + 86)          # as tall as its words need
    c, x, y, w = look.Canvas(), 360, (look.HEIGHT - h) // 2, 1200
    c.box((x, y, x + w, y + h), "panel", radius=14)
    c.box((x, y, x + 10, y + h), "accent", radius=5)
    words_from(c, y)
    c.text((x + 60, y + h - 50), "Cut from this video", "sans", 24, "secondary", on="panel")
    return c.image.convert("RGB")


def worth(found):
    """Whether there is enough in it to put up: more than quiet imaging."""
    return sum(p["to"] - p["from"] for p in found if p["do"] in ("normal", "talk")) >= WORTH_S


def _length(seconds):
    seconds = round(seconds)
    return f"{seconds // 3600}:{seconds % 3600 // 60:02d}:{seconds % 60:02d}"


def report(found):
    def clock(t):
        return time.strftime("%H:%M:%S", time.localtime(t))
    fast = speeds(found)
    lines = [f"{clock(p['from'])} to {clock(p['to'])}  {_length(p['to'] - p['from'])}  "
             f"{f'{x}x' if x else 'cut':<4} {p['why']}" for p, x in zip(found, fast)]
    whole = sum(p["to"] - p["from"] for p in found)
    cards = [g for g in gaps(found) if g["card"]]
    after = sum((p["to"] - p["from"]) / x for p, x in zip(found, fast) if x) + CARD_S * len(cards)
    if cards:
        lines += ["", "Cards:"] + [f"  {clock(g['from'])}  " + ": ".join(card_words(g, cleared(g["from"], g["to"])))
                                   for g in cards]
    if not worth(found):
        lines += ["", "Next to nothing in it: not worth putting up."]
    return "\n".join([time.strftime("Stream of %d %B %Y", time.localtime(found[0]["from"])), "", *lines, "",
                      f"{_length(whole)} in all; {_length(after)} once edited"])


def main(day=None, say=print, path=None, without=(), remove=()):
    """`./ty stream cuts [DATE]`: 0 when there was a stream to list."""
    found = nights(read(path))
    if day:
        # Past midnight is still the evening before's.
        found = [n for n in found if time.strftime("%Y-%m-%d", time.localtime(n[0]["at"] - 12 * 3600)) == day]
    listed = pieces(found[-1]) if found else []
    if not listed:
        say(f"No stream logged{' for ' + day if day else ' yet'}: the log is kept from the next time on air.")
        return 1
    began = found[-1][0]["at"]
    for words in without:
        if not any(" ".join(words.lower().split()) in " ".join(" ".join(r.get("words") or []).split()).lower()
                   for r in found[-1]):
            say(f"Never on the screen: {words!r}. Nothing was cut for it.")
    say(report(take_out(listed, leaks(found[-1], without) + [clock_span(x, began) for x in remove])))
    return 0
