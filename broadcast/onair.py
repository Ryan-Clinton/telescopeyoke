"""What the observatory is doing, as the stream sees it: imaging, focusing or
polar aligning, what is due, and whether the night is over.

director.py decides what is shown from these; stream.py sends it and
streamlook.py draws it. Reads files only, and sends and draws nothing.
"""
import json
import time
from pathlib import Path

import config
import filepaths
from tylib.planets import table

WEB = config.DATA / "web"
SCHEDULE_OLD_S = 18 * 3600   # a schedule last started longer ago than this is another night's
START_S = 120           # a run whose newest frame is younger than this is imaging
BETWEEN_S = 15 * 60     # stay on air between targets when the next step is due within this


def imaging(st, now=None):
    """Whether a run is imaging: it has a name and its newest frame is recent."""
    age = st.get("age")
    return bool(st.get("name")) and isinstance(age, (int, float)) and age < START_S


def set_up(st, directed, steps_done):
    """Whether the stream may go on air: tonight's setting up finished and
    something real being observed. `steps_done` is how many of the setup
    card's steps tonight's own records show done (stream.setup_steps: the
    handset set, focus checked, polar alignment checked). A run imaging
    needs all three; the Moon's lucky imaging needs only the handset set,
    as it needs neither. Focusing, polar alignment, the setup card, test
    frames and an old stack never start the stream (3 December 2026, the
    owner: no live stream during setup; it went on air at 17:40 from the
    setup's frames while the Dec drive was being tested). Since 17 December
    2026 setting up is on air too, but only with the kit recorded outside and
    the telescope's camera or a conversation to show: stream.worth_showing,
    beside this, not here. Once on air, the
    stream's usual rules keep it there."""
    scene = (directed or {}).get("scene") or ""
    return (imaging(st) and steps_done >= 3) or (scene.startswith("moon_") and steps_done >= 1)


def runner_alive():
    """Whether tonight's schedule runner is still going (schedule.py run)."""
    try:
        pid = int(filepaths.SCHEDULE_RUNNER.read_text().split()[0])
    except (OSError, ValueError, IndexError):
        return False
    import host
    return host.alive(pid)


def due_soon(st, now, within=BETWEEN_S):
    """Whether the schedule has a step starting within `within` seconds."""
    steps = (st.get("schedule") or {}).get("steps") or []
    upcoming = next((s for s in steps if s.get("status") in ("queued", "running")), None)
    return bool(upcoming) and (upcoming.get("status") == "running" or (upcoming.get("start") or now) - now <= within)


def night_over(st, now=None):
    """Whether tonight's schedule has run to its end. A schedule whose steps
    all began more than SCHEDULE_OLD_S ago is another night's, and says
    nothing about tonight (1 November 2026: one from 20 October, all done,
    stopped the stream at every pause between focus and imaging steps,
    ten times in an hour)."""
    now = now or time.time()
    steps = (st.get("schedule") or {}).get("steps") or []
    starts = [s.get("start") for s in steps if isinstance(s.get("start"), (int, float))]
    if starts and now - max(starts) > SCHEDULE_OLD_S:
        return False
    return bool(steps) and all(s.get("status") in ("done", "failed", "skipped") for s in steps)


def latest_age(now=None):
    """Seconds since the camera's newest picture (web/latest.jpg), or None.
    None too when that picture is skywatch's cloud check: watching for a
    clearing is not worth going on air for (12 November 2026, the person:
    the stream was on air for 40 minutes of black frames)."""
    try:
        if json.loads((WEB / "latest.json").read_text(encoding="utf-8")).get("kind") == "sky check":
            return None
    except (OSError, ValueError, AttributeError):
        pass
    try:
        return (now or time.time()) - (WEB / "latest.jpg").stat().st_mtime
    except OSError:
        return None


def seeing(now=None):
    """Whether the camera has a fresh picture: the telescope is looking at
    something, whatever is taking the picture."""
    age = latest_age(now)
    return age is not None and age < START_S


def observatory(now=None):
    """("focus" | "polar", its state) while a focus run or a polar alignment
    is worth showing (running, a person turning the bolts between rounds,
    or its result card), from their own files (focus_stream_state,
    polar_stream_state); else (None, None). Focus first: polar alignment
    needs focus, and the two never run at once."""
    now = now or time.time()
    try:
        found = focus_stream_state(now)
        if found and found["showing"]:
            return "focus", found
        found = polar_stream_state(now)
        # The bolts-being-turned look holds for a while after a measurement,
        # but not once the telescope has gone on to a target (4 November
        # 2026: the M31 patrol went out under the polar alignment's look).
        moved_on = (found or {}).get("stage") == "adjust" and phase() in ("goto", "solve", "imaging")
        if found and found["showing"] and not moved_on:
            return "polar", found
    except Exception:            # a file half-read is never worth the stream
        pass
    return None, None


def phase():
    """What the activity lines say is being done (activity.phase), or None."""
    import activity
    try:
        return activity.phase()
    except Exception:
        return None


def broadcasting(now=None):
    """(the segment to show or None, whether the observatory is doing
    something worth going on air for): a focus run or polar alignment by its
    file, or any broadcast activity line (activity.BROADCAST)."""
    import activity
    kind, found = observatory(now)
    return kind, found, kind is not None or activity.phase() in activity.BROADCAST


# --- the state of a focus run or a polar alignment, from their own files ----------

LIVE_S = 600              # a run that has written nothing for this long has stopped, whatever it said
CARD_S = 10               # a finished run's card is held this long
ADJUST_S = 15 * 60        # after a polar measurement, the bolts are being turned for up to this long


def _kept(path):
    import json
    try:
        found = json.loads(Path(path).read_text(encoding="utf-8"))
        return found if isinstance(found, dict) else None
    except (OSError, ValueError):
        return None


def _picture(path, since):
    """A small picture written since `since`, or None."""
    from PIL import Image
    try:
        if Path(path).stat().st_mtime < since - 1:
            return None
        with Image.open(path) as im:
            return im.convert("L").copy()
    except OSError:
        return None


def _alive(pid):
    import activity
    return pid is not None and activity._alive(pid)


def steps_of(steps, stage, ended=False, failed=False):
    """[(step, "done" | "now" | "open" | "failed")] for a run at `stage`."""
    at = steps.index(stage) if stage in steps else -1
    out = []
    for i, name in enumerate(steps):
        if ended and not failed:
            status = "done"
        elif i < at:
            status = "done"
        elif i == at:
            status = "failed" if failed else "now"
        else:
            status = "open"
        out.append((name, status))
    return out


NIGHT_S = 12 * 3600       # a focus run further back than this was another night


def tonight_best(this_run, now, runs_file):
    """The sharpest HFR tonight: this run's best and every run or check
    kept in focus_runs.jsonl in the last NIGHT_S. None if none."""
    import json
    found = [this_run] if this_run is not None else []
    try:
        for line in Path(runs_file).read_text(encoding="utf-8").splitlines():
            try:
                run = json.loads(line)
            except ValueError:
                continue
            value = run.get("best_hfr", run.get("checked_hfr"))
            if value is not None and 0 <= now - float(run.get("saved", 0)) <= NIGHT_S:
                found.append(float(value))
    except OSError:
        pass
    return round(min(found), 2) if found else None


def focus_card(f):
    """(title, line, colour) for how a focus run ended, said plainly."""
    start, end, usual = f.get("start_hfr"), f.get("end_hfr"), f.get("usual_hfr")
    outcome = f.get("outcome")
    if outcome == "complete" and start and end:
        smaller = round(100 * (1 - end / start))
        return ("FOCUS COMPLETE", f"{start:.2f} → {end:.2f} HFR" + (f", {smaller}% smaller stars" if smaller > 0
                                                                   else ": as sharp as it was"), "live")
    if outcome in ("left_alone", "passed") and end:
        return ("FOCUS CHECK PASSED", f"HFR {end:.2f}" + (f", as good as the usual best of {usual:.2f}" if usual
                                                          else "") + ": left as it is.", "live")
    if outcome == "soft" and end:
        return ("FOCUS IS SOFT", f"HFR {end:.2f}" + (f" against the usual best of {usual:.2f}" if usual else "")
                + ": worth focusing.", "attention")
    titles = {"rejected": ("FOCUS CURVE REJECTED", "attention"), "returned": ("FOCUS RETURNED TO START", "attention"),
              "failed": ("FOCUS RUN STOPPED", "attention"), "swept": ("FOCUS CURVE MEASURED", "live"),
              "found": ("STARS FOUND", "live"), "not_found": ("NO STARS FOUND", "attention"),
              "complete": ("FOCUS COMPLETE", "live")}
    title, colour = titles.get(outcome, ("FOCUS RUN ENDED", "attention"))
    return title, f.get("words") or "", colour


def focus_stream_state(now=None, path=None):
    """What a focus run is doing, from focus.py's STREAM_FILE: its kind,
    stage and steps, the start, current, best and usual HFR, where the
    focuser is, the fit, every reading, the star at the start and now, and
    once it has ended the card saying how. None when there is no such file.
    "showing" says whether the stream should show it now."""
    given, path = path, Path(path or filepaths.FOCUS_STREAM)
    f = _kept(path)
    if not f:
        return None
    # Each camera keeps its own runs; a run from before it named its camera is the one in use's.
    runs = (path.parent if given else config.camera_folder(f.get("camera")) / "cache") / "focus_runs.jsonl"
    now = now or time.time()
    ended = f.get("ended")
    running = ended is None and _alive(f.get("pid")) and now - f.get("updated", 0) < LIVE_S
    card = focus_card(f) if ended is not None and 0 <= now - ended < CARD_S else None
    steps = f.get("steps") or []
    out = {k: f.get(k) for k in ("kind", "stage", "start_hfr", "hfr", "best_hfr", "best_at", "usual_hfr", "at",
                                 "position", "positions", "fit", "outcome", "words", "end_hfr", "started", "ended")}
    out.update(running=running, card=card, showing=bool(running or card),
               steps=steps_of(steps, f.get("stage"), ended is not None,
                              f.get("outcome") in ("failed", "rejected", "returned", "not_found")),
               readings=[(r["at"], r["hfr"]) for r in f.get("readings") or [] if r.get("hfr") is not None],
               rings=[(r["at"], r["ring"]) for r in f.get("readings") or [] if r.get("ring")],
               count=len(f.get("readings") or []),
               last_hfr=(f.get("readings") or [{}])[-1].get("hfr"),
               tonight_best_hfr=tonight_best(f.get("best_hfr"), now, runs),
               stars={"start": _picture(path.with_name("focus_star_start.png"), f.get("started", 0)),
                      "now": _picture(path.with_name("focus_star_now.png"), f.get("started", 0))})
    return out


def polar_card(p):
    if p["stage"] == "complete":
        totals = [r["total_deg"] for r in p.get("rounds") or []]
        line = (f"{totals[0]:.1f}° → {totals[-1]:.1f}° from the pole" if len(totals) > 1
                else f"{p['total_deg']:.1f}° from the pole") + ": under the drift limit on both axes."
        return "POLAR ALIGNMENT COMPLETE", line, "live"
    return "POLAR MEASUREMENT FAILED", p.get("words") or "Nothing was measured.", "attention"


def polar_stream_state(now=None, path=None):
    """Where a polar alignment has got, from polaralign.py's STREAM_FILE:
    the stage (measuring, adjust, complete, failed), the picture being taken
    of three, the error now and the round before, tonight's rounds, the
    drift each axis causes, the drift limit and the advice; and a card once
    it is complete or has failed. None when there is no such file."""
    p = _kept(Path(path or filepaths.POLAR_STREAM))
    if not p:
        return None
    now = now or time.time()
    stage, updated, ended = p.get("stage"), p.get("updated", 0), p.get("ended")
    running = stage == "measuring" and _alive(p.get("pid")) and now - updated < LIVE_S
    adjusting = stage == "adjust" and 0 <= now - updated < ADJUST_S
    card = polar_card(p) if stage in ("complete", "failed") and ended and 0 <= now - ended < CARD_S else None
    rounds = p.get("rounds") or []
    if rounds and now - rounds[-1].get("measured", 0) > filepaths.POLAR_NIGHT_S:
        rounds = []
    picture, taken = p.get("picture") or 1, p.get("taken") or 0
    out = dict(p, rounds=rounds, running=running, adjusting=adjusting, card=card,
               showing=bool(running or adjusting or card),
               pictures_steps=[(f"picture {n}", "done" if n <= taken else ("now" if n == picture else "open"))
                               for n in (1, 2, 3)])
    recheck = "Recheck" if p.get("recheck") else "Measuring"
    out["doing"] = {"measuring": f"{recheck}: picture {picture} of 3",
                    "adjust": "Waiting for the mount to be adjusted, then it measures again",
                    "complete": "Complete: the axis is close enough",
                    "failed": "The measurement failed",
                    "measured": "Measured"}.get(stage, "")
    return out


def transit_for(name):
    """The planet `transits.py` kept for this star tonight, with its archive
    figures, or None."""
    try:
        named = json.loads(filepaths.TRANSIENTS.read_text(encoding="utf-8"))
        planet = named.get(name, {}).get("planet")
        if not planet:
            return None
        # The copy as kept, however old: nothing here asks the archive.
        listed = table((config.DATA / "cache" / "transiting.csv").read_text(encoding="utf-8"))
        return next((r for r in listed if r["planet"] == planet), None)
    except Exception:
        return None
