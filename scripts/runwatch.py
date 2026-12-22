#!/usr/bin/env python3
"""Watch an imaging run and say something only when it changes.

    ./ty watch-run                   the newest run, looked at every minute
    ./ty runwatch --session frames/M31/20261020-221500
    ./ty runwatch --once             look once, say what is wrong now, and stop

Nothing is printed while all is well. A line is printed when frames stop
coming, when frames stop being kept, when the share kept halves, when the
stars dim as under cloud (alert.py's own measure) and when they come back,
and when the run ends, which also ends the watch. It reads only the run's
own files, so it costs nothing while it waits: an agent started as a
Monitor on it is woken only by these lines (docs/skills-and-agents.md).
On 15 October a run went 65 minutes with no frame kept and nobody said.

Nothing here moves the mount or uses the camera.
"""
import argparse
import sys
import json
import time
from pathlib import Path

import config
import interface
import jobs
import stacking

STALLED = 180        # seconds with no new frame: the camera or the run has stopped
UNKEPT = 300         # seconds with frames coming but none kept
GIVE_UP = 1800       # seconds of nothing at all, after which the watch ends
RECENT = 20          # frames the share kept now is judged on, at most
RECENT_S, LEAST_RECENT = 1200, 5    # ...or this long of them, never fewer than this
HALVED = 0.5         # the share kept now, against before, that is worth saying


def newest_session(base=None):
    base = base or config.DATA
    # A run is there from its session.json, before its first frame is logged:
    # with 300 s frames that is ten minutes (15 November 2026: the watch
    # started then took Friday's run, called it 2650 min quiet and ended).
    runs = list((base / "frames").glob("*/*/session.json")) + list((base / "frames").glob("*/*/frames.jsonl"))
    if not runs:
        raise interface.Refusal("NO_SESSION", "No imaging run has been recorded yet.")
    return max(runs, key=lambda p: p.stat().st_mtime).parent


def minutes(seconds):
    return f"{seconds / 60:.0f} min"


def frame_figures(log, session):
    """The camera's figures for the record: the median star flux and sky of
    the last frames and of all kept, the exposure and the filter."""
    import statistics
    import json
    def median(rows, key):
        values = [f[key] for f in rows if f.get(key) is not None]
        return round(statistics.median(values), 1) if values else None
    out = {"flux_recent": median(log[-RECENT:], "flux"), "flux_kept": median([f for f in log if f["accepted"]], "flux"),
           "sky_recent": median(log[-RECENT:], "background"),
           "sky_kept": median([f for f in log if f["accepted"]], "background"),
           "stars_recent": median(log[-RECENT:], "stars")}
    try:
        meta = json.loads((Path(session) / "session.json").read_text())
        out.update({k: meta.get(k) for k in ("exposure", "filter") if meta.get(k) is not None})
    except (OSError, ValueError):
        pass
    return out


RECORD_S = 1800   # a look at the sky's evidence kept beside the run's frames this often


def cloud_data(context=None):
    """The sky's evidence in words (clouds.evidence: shared, kept 5 minutes,
    25 s at most), kept in cloud_evidence.jsonl with `context`, what the
    frames show then. 10 November 2026: the cloud data is the first look
    when stars go."""
    try:
        import clouds
        return [clouds.evidence_words(clouds.evidence(context=context))]
    except Exception:     # noqa: BLE001 - the line goes out without them
        return ["no cloud data: the sky is unknown, not clear"]


class Watch:
    """What has been said about one run, so each change is said once."""

    def __init__(self, session):
        self.session = Path(session)
        self.said = set()
        self.ended = False
        self.recorded = 0.0

    def once(self, key, line, lines):
        if key not in self.said:
            self.said.add(key)
            lines.append(line)

    def clear(self, key, line, lines):
        if key in self.said:
            self.said.discard(key)
            lines.append(line)

    def look(self, now=None):
        """The lines worth saying now; [] while all is well."""
        import alert
        now = now or time.time()
        name = f"{self.session.parent.name} {self.session.name}"
        # A frame left for the quality pass (LATER) has no time of its own: the
        # watch goes by the frames taken (20 December 2026: it ended on one).
        log = [f for f in stacking.read_log(self.session) if "taken" in f]
        lines = []
        status = stacking.run_status(self.session)
        if status["finished"] or (self.session / "frames.json").exists():   # shoot.py writes it at the end
            self.ended = True
            return [f"{name}: run ended, {status['accepted']} of {status['captured']} frames kept"]
        try:
            meta = json.loads((self.session / "session.json").read_text())
        except (OSError, ValueError):
            meta = {}
        exposure = float(meta.get("exposure") or 0)
        if not log:
            # Never a first frame: nothing else here could say so.
            begun = (meta.get("stages") or {}).get("camera")
            waited = now - float(begun) if begun else 0
            if waited > GIVE_UP:
                self.ended = True
                return [f"{name}: no first frame in {minutes(waited)}; the watch is ending"]
            if waited > STALLED + 3 * exposure:
                self.once("no first frame", f"{name}: no first frame {minutes(waited)} after the camera was asked for "
                                            "(it may still be cooling)", lines)
            return lines
        quiet = now - log[-1]["taken"]
        if quiet > GIVE_UP:
            self.ended = True
            return [f"{name}: no frame for {minutes(quiet)}; the watch is ending"]
        # A frame is logged once checked, a frame behind the camera: with
        # long frames (120 s, 10 Nov 2026) the gap between two logged frames
        # alone is over STALLED, so the run's own pace is allowed twice over.
        taken = [f["taken"] for f in log[-6:]]
        gaps = sorted(b - a for a, b in zip(taken, taken[1:]))
        pace = gaps[len(gaps) // 2] if gaps else 0.0     # the usual one: a stall's own gap must not excuse the next
        # With one frame logged there is no gap to go by: the run's own exposure
        # stands in (21 November 2026: every 120 s run's start said "stopped").
        pace = max(pace, exposure)
        if quiet > STALLED + 2 * pace:
            self.once("stalled", f"{name}: no frame for {minutes(quiet)}: the camera or the run has stopped", lines)
            return lines
        self.clear("stalled", f"{name}: frames coming again", lines)
        kept = [f for f in log if f["accepted"]]
        since = now - (kept[-1]["taken"] if kept else log[0]["taken"])
        # The same allowance for the run's pace: a 120 s run's last kept frame
        # is over UNKEPT old before the next is checked (20 November 2026).
        if since > UNKEPT + 2 * pace and len(log) >= 2:
            self.once("unkept", f"{name}: no frame kept for {minutes(since)} (the last: {log[-1]['reason']})",
                      lines)
        else:
            self.clear("unkept", f"{name}: frames being kept again", lines)
        # About 20 minutes of frames: 20 of 180 s were an hour, and the halving
        # said an hour and a half late.
        judged = min(RECENT, max(LEAST_RECENT, round(RECENT_S / pace))) if pace else RECENT
        if len(log) >= 2 * judged:
            before = sum(f["accepted"] for f in log[:-judged]) / (len(log) - judged)
            recent = sum(f["accepted"] for f in log[-judged:]) / judged
            if before > 0.2 and recent <= before * HALVED:
                self.once("halved", f"{name}: kept {recent:.0%} of the last {judged} frames, "
                                    f"against {before:.0%} before", lines)
            elif recent > before * 0.8:
                self.clear("halved", f"{name}: keeping {recent:.0%} again", lines)
        sky = alert.sky_from_frames([f.get("flux") for f in log])
        context = {"session": name, "frames_say": sky,
                   "kept_pct": round(100 * sum(f["accepted"] for f in log[-RECENT:]) / len(log[-RECENT:])),
                   **frame_figures(log, self.session)}
        if sky in ("cloud", "clouded") and "dim" not in self.said:
            self.recorded = now
            self.once("dim", f"{name}: the stars have dimmed ({'mostly gone' if sky == 'clouded' else 'thinly'}); "
                             + "; ".join(cloud_data(context)) + "; ask what the sky looks like", lines)
        elif sky == "clear":
            self.clear("dim", f"{name}: the stars are back", lines)
        if now - self.recorded > RECORD_S:
            # The record for checking the satellite and the airports against
            # the telescope's own frames, clear nights included; apart from
            # the lines above, so it never holds one back.
            self.recorded = now
            cloud_data(context)
        return lines


def follow(args, say=print, sleep=time.sleep, clock=time.time):
    """--follow: watch each run as it starts, all night, so the agent
    running the night hears of every one (5 December 2026): when one ends,
    wait for a newer session and watch that."""
    last = None
    while True:
        try:
            session = newest_session()
        except interface.Refusal:
            session = None
        if session is not None and session != last:
            last = session
            args.session = str(session)
            try:
                run(args, say, sleep, clock)
            except interface.Refusal as problem:
                say(str(problem))
            continue
        sleep(args.every)


def run(args, say=print, sleep=time.sleep, clock=time.time):
    session = Path(args.session) if args.session else newest_session()
    if not (session / "frames.jsonl").exists() and not (session / "session.json").exists():
        raise interface.Refusal("NO_SESSION", f"No run in {session}: no session.json or frames.jsonl.")
    watch = Watch(session)
    said = []
    while True:
        for line in watch.look(clock()):
            say(line)
            said.append(line)
            # Run as a job (./ty bg watch-run --kind service -- ./ty watch-run),
            # each line is an event that wakes the agent through ./ty jobs --watch.
            jobs.current().milestone(line)
        sys.stdout.flush()
        if args.once or watch.ended:
            return {"session": str(session), "said": said, "ended": watch.ended}
        if getattr(args, "follow", False):
            # A newer run has started (the step retried, the next step began):
            # that is the one to watch now, not this one until it has been
            # quiet for GIVE_UP (5 December 2026: a stopped run held the
            # watch for 30 minutes while its retry imaged unwatched).
            try:
                newer = newest_session()
            except interface.Refusal:
                newer = session
            if newer != session:
                say(f"{session.parent.name} {session.name}: a newer run has started; watching that")
                return {"session": str(session), "said": said, "ended": False}
        sleep(args.every)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--session", help="the run's folder (default: the newest)")
    ap.add_argument("--every", type=float, default=60, help="seconds between looks")
    ap.add_argument("--once", action="store_true", help="look once and stop")
    ap.add_argument("--follow", action="store_true", help="every run in turn, all night, each as it starts")
    ap.add_argument("--json", action="store_true", help="answer in JSON (with --once)")
    args = ap.parse_args()
    interface.main("watch-run", lambda: follow(args) if args.follow else run(args), args.json)


if __name__ == "__main__":
    sys.exit(main())
