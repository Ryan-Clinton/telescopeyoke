#!/usr/bin/env python3
"""When the user's message is about the sky, the satellite's answer comes with it.

A UserPromptSubmit hook. A message that mentions cloud, a gap, clear sky,
the forecast, rain or the stars gets the last saved `./ty clouds --approach`
(the nearest clear sky, the cloud's movement, when clear sky gets here) and
`./ty rain` answers added before the reply is written, with their ages, so
the reply starts from the satellite and not from the camera's star count.
It only reads: an old or missing answer starts a fresh look in the
background for the next message.

12 November 2026: told "a big gap in the clouds coming from Scotland", the
reply gave the camera's star count; the satellite was looked at only when
asked why not. The cloud data was already automatic for the camera's own
events (cd79d85), never for what the user says.

Never blocks: any failure, or no match, adds nothing.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

WORDS = re.compile(r"\b(cloud(?:s|y|ed|ing)?|gaps? in|clear(?:s|ing|er|est)?(?! (?:the|out|that|this|it|them)\b)|overcast|rain\w*|showers?|forecast|met office|"
                   r"sky|skies|haze|hazy|stars?|security cam(?:era)?|sky ?cam)\b", re.I)


FRESH_MIN = {"satellite": 15, "radar": 15}     # an answer older than this is said as old, and a new look started
LOOK_MIN = 5                                    # a look started this recently is taken to be still going
STALE_PICTURE_MIN = 40                          # clouds.SATELLITE_STALE_MIN: an older picture is not tonight's sky


def _last_look(started, log, answer):
    """How the last look started here ended: "running", None (none, or it
    gave a new answer), or why it failed (its last line)."""
    try:
        pid = int(started.read_text(encoding="utf-8").strip() or 0)
        began = started.stat().st_mtime
    except (OSError, ValueError):
        return None
    if pid and time.time() - began < LOOK_MIN * 60:
        try:
            os.kill(pid, 0)
            with open(f"/proc/{pid}/stat", encoding="utf-8") as stat:
                if stat.read().split(") ", 1)[1][:1] != "Z":
                    return "running"
        except (OSError, IndexError):
            pass
    try:
        if answer.stat().st_mtime >= began:
            return None
    except OSError:
        pass
    try:
        lines = [x for x in log.read_text(encoding="utf-8", errors="replace").splitlines() if x.strip()]
    except OSError:
        lines = []
    # The line that says why, where there is one (a satellite look with no
    # cloud mask ends with the airports' lines), else the last.
    why = [x for x in lines if re.search(r"\bno\b|fail|error|could not|refus|traceback", x, re.I)]
    return ((why or lines)[-1][:200] if lines else "no output") + " (no new answer saved)"


def _kept(path, name, script, args, root, picture_key):
    """The saved answer's lines with its age said, and a fresh look started
    in the background when it is old or missing. Never fetches itself: the
    timers and watches own the network, so this always answers at once
    (13 November 2026: a slow fetch here could lose the whole briefing, the
    radar's with the satellite's)."""
    import datetime as dt
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        lines, made = kept.get("lines") or [], float(kept["t"])
    except (OSError, ValueError, KeyError, TypeError):
        kept, lines, made = None, [], None
    age = None if made is None else (time.time() - made) / 60
    out = list(lines)
    picture_age = None
    try:
        picture_age = (time.time() - dt.datetime.fromisoformat(kept[picture_key]).timestamp()) / 60
    except (TypeError, KeyError, ValueError):
        pass
    if kept is None:
        out = [f"{name}: no saved answer"]
    elif picture_age is not None and picture_age > STALE_PICTURE_MIN:
        out = [f"{name}: the saved answer is from a picture {picture_age:.0f} min old: history, not the sky now"] + out
    elif age is not None and age > FRESH_MIN[name]:
        out = [f"{name}: the saved answer is {age:.0f} min old"] + out
    if kept is None or age is None or age > FRESH_MIN[name] or (picture_age or 0) > STALE_PICTURE_MIN:
        # One look at a time: a message every minute while the answer is old
        # would otherwise start a look each (a look takes a minute or two).
        # The last look is said as it ended (22 December 2026: looks started
        # from a path that no longer existed were said "started" all morning,
        # the radar 8 hours old): under way, ended with a new answer, or
        # ended without one, with its last line.
        started = path.with_name(path.stem + ".looking")
        log = path.with_name(path.stem + ".look.log")
        last = _last_look(started, log, path)
        if last == "running":
            out.append(f"{name}: a fresh look is under way; it is in a later message's briefing")
            return out
        if last:
            out.append(f"{name}: the last look FAILED: {last}")
        target = root / "scripts" / script if (root / "scripts" / script).is_file() else root / script
        try:
            with open(log, "w", encoding="utf-8") as sink:
                child = subprocess.Popen([sys.executable, str(target), *args], cwd=root, start_new_session=True,
                                         stdout=sink, stderr=subprocess.STDOUT)
            started.write_text(str(child.pid), encoding="utf-8")
            out.append(f"{name}: a fresh look has been started; the next message's briefing says how it ended")
        except OSError as problem:
            out.append(f"{name}: a fresh look could not be started ({problem})")
    return out


def _airports(path):
    """Every nearby airport's latest cloud, from the saved approach: the
    ceilometers see the low cloud the satellite's infrared misses."""
    try:
        near = json.loads(path.read_text(encoding="utf-8")).get("airports_near") or []
    except (OSError, ValueError):
        return []
    return [f"airport {a['name']} ({a['id']}) {a['km']} km {a['from']}: {a['says']}, "
            f"{a['age_min']} min old at the look" for a in near]


def _recent_looks(path, minutes=20):
    try:
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()[-40:]]
    except (OSError, ValueError):
        return []
    # Spans whose looks saw nothing for a reason not the sky (out of focus,
    # the cap on): clouds.py's UNUSABLE, left out here as from the scores.
    spans = []
    try:
        for line in (path.parent / "sky_unusable.jsonl").read_text(encoding="utf-8").splitlines():
            spans.append(json.loads(line))
    except (OSError, ValueError):
        pass
    return [r for r in rows if r.get("source") == "camera" and time.time() - r.get("t", 0) < minutes * 60
            and not any(u["start"] <= r.get("t", 0) <= u["end"] for u in spans)]


def _camera(path):
    """What the telescope's own frames saw in the last 20 minutes."""
    looks = _recent_looks(path)
    if not looks:
        return []
    stars = [r.get("stars", 0) for r in looks]
    return [f"telescope camera, last {len(looks)} looks over 20 min: stars {', '.join(map(str, stars[-8:]))} "
            f"(newest {time.strftime('%H:%M', time.localtime(looks[-1]['t']))})"]


def _security_camera():
    """The security camera's cloud map, when its last look is under 20 minutes old."""
    try:
        import skycam
        return skycam.newest_lines()
    except Exception:      # noqa: BLE001 - never blocks
        return []


def _disagree(approach, seen):
    """A plain warning when the satellite says clear but the telescope sees
    no stars (17 November 2026: half an hour of the satellite's gap given as
    the answer while the camera and the airports said cloud)."""
    looks = _recent_looks(seen, minutes=10)
    try:
        here = (json.loads(approach.read_text(encoding="utf-8")).get("lines") or [""])[0]
    except (OSError, ValueError):
        return []
    if looks and all(not r.get("yes") for r in looks) and "clear" in here and "cloud over" not in here:
        return ["DISAGREEMENT: the satellite says clear here but the telescope has seen no stars for "
                f"{len(looks)} looks: probably cloud too low for its infrared to tell from the ground. Go by the camera and the "
                "airports, not the satellite's arrival time."]
    return []


def main():
    try:
        prompt = json.load(sys.stdin).get("prompt") or ""
    except ValueError:
        return
    # Text pasted in is not the person asking about the sky: 430 of 806 briefings in six weeks came of a paste alone.
    if not WORDS.search(re.sub(r"<pasted_content\b.*?(?:</pasted_content\b[^>]*>|\Z)", " ", prompt, flags=re.S)):
        return
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
    sys.path.insert(0, str(root / "scripts" if (root / "scripts" / "policy.py").is_file() else root))
    try:
        import config
        cache = config.DATA / "cache"
    except Exception:      # noqa: BLE001 - never blocks
        cache = root / "cache"
    # The owner saying it is raining, the kit outside, is not a question about the sky: parked and warming before the
    # reply is written, and no forecast added (28 December 2026: told "Rain", the reply was three paragraphs and a choice).
    try:
        import emergencypark
        raining = emergencypark.on_their_word(prompt)
    except Exception as problem:      # noqa: BLE001 - said, as they may be standing in the rain waiting for it
        raining = (f"The check for the owner saying rain FAILED ({problem}). If they have just said it is raining and the kit is "
                   "outside: ./ty emergency-park at once, before any reply.") if "rain" in prompt.lower() else None
    if raining:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": raining}}))
        return
    lines = _kept(cache / "cloud_approach.json", "satellite", "clouds.py", ["--approach"], root, "picture")
    lines += _airports(cache / "cloud_approach.json")
    camera = _camera(cache / "sky_seen.jsonl")
    lines += camera
    lines += _security_camera()
    lines += _disagree(cache / "cloud_approach.json", cache / "sky_seen.jsonl")
    lines += _kept(cache / "rain.json", "radar", "rain.py", [], root, "picture_at")
    lines += _kit()
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "UserPromptSubmit",
        "additionalContext": ("The user's message has a word for the sky in it. If it is about code, a test or a pretend sky, leave all of this out: nothing there waits for the weather. The satellite, every nearby airport, the "
                              "telescope's own looks, the security camera's (its own view only) and the radar, "
                              "as last saved (./ty clouds --approach, skywatch, ./ty skycam --show, ./ty rain). Use all of it: where they disagree, say so and go by "
                              "the camera and the airports. What to observe is planned without the weather "
                              "(docs/night-planner.md): leave it out of a plan unless they ask about it. "
                              "If this is being looked at in advance and the cloud is patchy or unclear, make your best guess and "
                              "recommend looking at the radar and satellite closer to the time.\n" + "\n".join(lines))}}))


def _kit():
    """Where the kit is: the owner's word as recorded (kitwatch.py), nothing
    read from USB (18 December 2026)."""
    try:
        import kitwatch
        rec = kitwatch.status()
    except Exception:      # noqa: BLE001 - never blocks
        return []
    if not rec.get("since"):
        return ["kit: nothing recorded (the owner's word sets it: ./ty kitwatch --out or --in)."]
    kept = f"recorded {rec['state']} since {time.strftime('%d %b %H:%M', time.localtime(rec['since']))}"
    return [f"kit: {kept} (the owner's word)." + (" Exposed to rain." if rec["state"] == "out" else "")]


if __name__ == "__main__":
    main()
