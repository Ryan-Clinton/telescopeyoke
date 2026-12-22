#!/usr/bin/env python3
"""What observing really costs, measured from every night kept: the time
between frames, the gaps between sessions (GoTo, plate solves, camera
start), long gaps within a session, the camera's own recorded retries,
rejections by cause, the share of accepted frames that reach the stack,
and how far measured depth sits from the depth model. Medians and 90th
percentiles with how many measurements and nights each rests on, never
one night's figure (docs/observing-plan-spec.md, Phase 5).

    ./ty history                 every night kept
    ./ty history --since 2026-10-18
    ./ty history --keep          keep every night's costs and say nothing (the patrol's plan reads them)
    ./ty history --json

It reads the sessions' own records only. What is inferred (a gap between
frames' times) is kept apart from what was recorded (the camera layer's
TY_RETRY in each raw frame, from 4 November 2026).
"""
import argparse
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import config
import interface
import outcome

MOVE_MAX_S = 20 * 60     # a gap between sessions longer than this is a wait, not a move
NIGHT_TURNS = outcome.NIGHT_TURNS


def spread(values):
    """{median, p90, p10, n} of a list, or None when there is nothing."""
    values = sorted(v for v in values if v is not None)
    if not values:
        return None

    def at(share):
        return values[min(len(values) - 1, int(share * (len(values) - 1) + 0.5))]
    return {"median": round(statistics.median(values), 2), "p10": round(at(0.1), 2), "p90": round(at(0.9), 2),
            "n": len(values)}


def night_of(when):
    """The evening's date a moment belongs to (noon to noon)."""
    return (when - timedelta(hours=NIGHT_TURNS)).date()


def session_night(folder):
    """The evening's date of a session folder (or a folder inside one), from
    its name; None if it has no date."""
    for part in (Path(folder), *Path(folder).parents):
        try:
            return night_of(datetime.strptime(part.name, "%Y%m%d-%H%M%S"))
        except ValueError:
            continue
    return None


def sessions(since=None, data=None, before=None):
    """Every session with a frame log, oldest first, as dicts of what the
    measures need; with `before`, only nights before that evening."""
    data = data or config.DATA
    out = []
    for folder in sorted((data / "frames").glob("*/*/")):
        try:
            night = night_of(datetime.strptime(folder.name, "%Y%m%d-%H%M%S"))
        except ValueError:
            continue
        if (since and night < since) or (before and night >= before):
            continue
        log = outcome.frames_log(folder)
        times = sorted(f["taken"] for f in log if isinstance(f.get("taken"), (int, float)))
        if not times:
            continue
        plan = outcome._json(folder / "session.json") or {}
        out.append({"folder": folder, "field": folder.parent.name, "night": night.isoformat(),
                    "exposure": plan.get("exposure"), "log": log, "first": times[0], "last": times[-1],
                    "times": times, "stages": plan.get("stages") or {}, "guider": plan.get("guider")})
    return sorted(out, key=lambda s: s["first"])


def frame_gaps(rows, exposure=None):
    """Seconds between frames beyond the exposure, stalls left out (they are
    measured apart), over every session with a known exposure, or only
    those of one exposure: readout and processing differ by exposure."""
    out = []
    for s in rows:
        if not s["exposure"] or (exposure is not None and s["exposure"] != exposure):
            continue
        for a, b in zip(s["times"], s["times"][1:]):
            beyond = b - a - s["exposure"]
            if 0 <= beyond <= outcome.STALL_S:
                out.append(beyond)
    return out


def frame_gaps_by_exposure(rows):
    return {f"{e:g}": spread(frame_gaps(rows, e)) for e in sorted({s["exposure"] for s in rows if s["exposure"]})}


def long_gaps(rows):
    """Inferred stalls: per session hour, how many gaps ran more than
    STALL_S beyond the usual, and how long each lost."""
    per_hour, lengths, hours = [], [], 0.0
    for s in rows:
        if not s["exposure"] or len(s["times"]) < 3:
            continue
        count, minutes = outcome.stalls(s["log"], s["exposure"])
        span = (s["last"] - s["first"]) / 3600
        if span < 0.1:
            continue
        hours += span
        per_hour.append(count / span)
        if count:
            lengths.append(60 * minutes / count)
    return {"per_hour": spread(per_hour), "seconds_each": spread(lengths), "hours": round(hours, 1),
            "kind": "inferred: a gap between frames' times, the camera or the run"}


def recorded_retries(rows):
    """The camera layer's own record (TY_RETRY, TY_GOT_S), where frames have it."""
    from astropy.io import fits
    frames = retried = 0
    seconds = []
    for s in rows:
        for path in sorted(s["folder"].glob("light-*.fits")):
            try:
                header = fits.getheader(path)
            except OSError:
                continue
            if "TY_RETRY" not in header:
                continue
            frames += 1
            if header["TY_RETRY"]:
                retried += 1
                seconds.append(float(header.get("TY_GOT_S", 0)) - float(header.get("EXPTIME", 0)))
    if not frames:
        return None
    return {"frames": frames, "share_retried": round(retried / frames, 3), "seconds_lost": spread(seconds),
            "kind": "recorded by the camera layer"}


def moves(rows):
    """Seconds from one session's last frame to the next session's first, the
    same night: the GoTo, its plate solves and the camera starting, and
    anything else done between (inferred). Gaps over MOVE_MAX_S are waits."""
    out = []
    for a, b in zip(rows, rows[1:]):
        gap = b["first"] - a["last"] - (b["exposure"] or 0)
        if a["night"] == b["night"] and 0 < gap <= MOVE_MAX_S:
            out.append(gap)
    return out


# The stages of getting to a first kept frame, as shoot.py keeps them in
# each session.json (from 20 November 2026): each is measured from the one
# before it that the run had (a run without guiding has no "guiding").
STAGES = {"filter": "filter set", "on_target": "GoTo and centring", "guiding": "guiding started",
          "camera": "camera ready", "first_frame": "first frame", "first_kept": "first kept frame"}


def first_exposure(s):
    """When a session's first kept exposure began (a frame's time is when it
    came in), or None."""
    kept = next((f for f in s["log"] if f.get("accepted") and f.get("taken")), None)
    return kept["taken"] - s["exposure"] if kept and s["exposure"] else None


def to_first_exposure(rows, backend):
    """Seconds from asking for a run to its first kept exposure beginning,
    apart for guided runs and not. Guided: with the guider in use now only
    (`backend`); a run from before it was recorded had the native one."""
    out = {"guided": [], "unguided": []}
    for s in rows:
        asked, at = s["stages"].get("asked"), first_exposure(s)
        if not isinstance(asked, (int, float)) or at is None or at < asked:
            continue
        if "guiding" not in s["stages"]:
            out["unguided"].append(at - asked)
        elif (s.get("guider") or "native") == backend:
            out["guided"].append(at - asked)
    return {name: spread(v) for name, v in out.items()}


def night_time(rows):
    """Where each night's time went, in minutes: light kept and lost, the
    gaps between frames, getting started (asked to the first exposure), and
    between one session's last frame and the next one's asking."""
    out = []
    for night in sorted({s["night"] for s in rows}):
        mine = [s for s in rows if s["night"] == night and s["exposure"]]
        if not mine:
            continue
        kept = sum(s["exposure"] for s in mine for f in s["log"] if f.get("accepted")) / 60
        lost = sum(s["exposure"] for s in mine for f in s["log"] if not f.get("accepted")) / 60
        starts = [min(s["stages"]["asked"], s["first"] - s["exposure"]) if isinstance(s["stages"].get("asked"), (int, float))
                  else s["first"] - s["exposure"] for s in mine]
        setup = sum(s["first"] - s["exposure"] - at for s, at in zip(mine, starts)) / 60
        imaging = sum(s["last"] - s["first"] + s["exposure"] for s in mine) / 60
        between = sum(max(0.0, at - s["last"]) for s, at in zip(mine, starts[1:])) / 60
        out.append({"night": night, "sessions": len(mine), "light_kept_min": round(kept, 1),
                    "light_rejected_min": round(lost, 1), "frame_gaps_min": round(max(0.0, imaging - kept - lost), 1),
                    "getting_started_min": round(setup, 1), "between_sessions_min": round(between, 1)})
    return out


def acquisition(rows):
    """Seconds each stage took, from shoot.py's own record of when each
    ended (measured), and from asking to the first kept frame in all. The
    "first_frame" stage ends when that frame is judged, one exposure or two
    after the camera was ready; to_first_exposure_s leaves the light out."""
    out = {name: [] for name in STAGES}
    total = []
    for s in rows:
        st = {k: v for k, v in s.get("stages", {}).items() if isinstance(v, (int, float))}
        if "asked" not in st:
            continue
        before = st["asked"]
        for name in STAGES:
            if name in st:
                out[name].append(st[name] - before)
                before = st[name]
        if "first_kept" in st:
            total.append(st["first_kept"] - st["asked"])
    backend = config.hardware().get("guider", {}).get("backend") or "native"
    return {"stages": {name: spread(v) for name, v in out.items()}, "asked_to_first_kept_s": spread(total),
            "to_first_exposure_s": to_first_exposure(rows, backend)}


def rejections(rows):
    """Each cause's share of the frames taken, over all frames and night by
    night (a range, since cloud is the night's, not the kit's)."""
    totals, nights = {}, {}
    for s in rows:
        for f in s["log"]:
            kind = "accepted" if f.get("accepted") else outcome.cause(f)
            totals[kind] = totals.get(kind, 0) + 1
            night = nights.setdefault(s["night"], {})
            night[kind] = night.get(kind, 0) + 1
    taken = sum(totals.values()) or 1
    by_night = {kind: spread([n.get(kind, 0) / sum(n.values()) for n in nights.values()])
                for kind in ("cloud", "trailed", "other", "deferred")}
    return {"frames": taken, "share": {k: round(v / taken, 3) for k, v in sorted(totals.items())},
            "share_by_night": by_night}


def stacked_share(rows):
    """Stacked frames over accepted and deferred ones, session by session:
    what the quality pass keeps."""
    out = []
    for s in rows:
        stack = (outcome._json(s["folder"] / "restack.json") or {}).get("summary", {})
        offered = sum(1 for f in s["log"] if f.get("accepted") or outcome.cause(f) == "deferred")
        if stack.get("stacked") is not None and offered:
            out.append(min(1.0, stack["stacked"] / offered))
    return out


def depth_error(rows, data=None, before=None):
    """Measured depth less the depth model's prediction for the same stack:
    how far a modelled depth can be trusted. With `before`, the model is
    fitted only to stacks from nights before that evening."""
    from planning import depthmodel
    measured = depthmodel.measurements((data or config.DATA) / "frames")
    if before:
        measured = [m for m in measured if (session_night(m["session"]) or before) < before]
    try:
        model, _ = depthmodel.fit(measured)
    except interface.Refusal:
        return None, []
    out = []
    for s in rows:
        r = outcome._json(s["folder"] / "depth.json") or {}
        half = r.get("completeness", {}).get("all", {}).get("mag_50")
        if half is None or not r.get("fwhm_arcsec") or not r.get("sky_mag_per_arcsec2") or not r.get("exposure_s"):
            continue
        out.append(half - depthmodel.predict(model, r["fwhm_arcsec"], r["sky_mag_per_arcsec2"], r["exposure_s"]))
    return model, out


def search_outcomes(rows):
    """How the searches of sessions with enough frames ended: searched to
    the end, or stopped by a subtraction that did not match, no reference,
    or a stack that would not solve (outcome.stop_kind), with the counts a
    replay draws its odds from. Stops for too few frames or too shallow a
    stack are left out: a replay works those out from its own frames."""
    counts = {}
    for s in rows:
        programme, goals = outcome.programme_for(s["field"])
        if not goals:
            continue
        state, why = outcome.search_state(s["folder"], programme, working=lambda *_: False)
        kind = "searched" if state == "searched" else outcome.stop_kind(why) if state == "stopped" else None
        if kind in ("searched", "subtraction", "no reference", "unsolved"):
            counts[kind] = counts.get(kind, 0) + 1
    return counts


def costs(since=None, data=None, before=None):
    """Every measure, as one record; with `before`, from nights before that
    evening only, as a replay of it must be (it cannot learn from itself)."""
    rows = sessions(since, data, before)
    model, errors = depth_error(rows, data, before)
    return {
        "since": since.isoformat() if since else None,
        "before": before.isoformat() if before else None,
        "search_outcomes": search_outcomes(rows),
        "nights": len({s["night"] for s in rows}), "sessions": len(rows),
        "frame_gap_s": spread(frame_gaps(rows)),
        "frame_gap_s_by_exposure": frame_gaps_by_exposure(rows),
        "move_s": spread(moves(rows)),
        "acquisition": acquisition(rows),
        "night_time": night_time(rows),
        "long_gaps": long_gaps(rows),
        "camera_retries": recorded_retries(rows),
        "rejections": rejections(rows),
        "stacked_share": spread(stacked_share(rows)),
        "depth_model_error": spread(errors),
        "depth_model": model,
    }


def words(c, say=print):
    def show(name, s, unit=""):
        if s is None:
            say(f"{name}: not measured yet")
        else:
            say(f"{name}: median {s['median']}{unit}, 10-90% {s['p10']}-{s['p90']}{unit} (n {s['n']})")
    say(f"{c['sessions']} sessions on {c['nights']} nights" + (f" since {c['since']}" if c["since"] else ""))
    show("between frames, beyond the exposure", c["frame_gap_s"], " s")
    for exposure, gap in c["frame_gap_s_by_exposure"].items():
        if gap and gap["n"] >= 20:
            show(f"  {exposure} s frames", gap, " s")
    show("between sessions (GoTo, solves, camera start; inferred)", c["move_s"], " s")
    a = c["acquisition"]
    show("from asking to the first kept frame (measured)", a["asked_to_first_kept_s"], " s")
    for name, label in STAGES.items():
        if a["stages"][name]:
            show(f"  {label}", a["stages"][name], " s")
    for kind, took in a["to_first_exposure_s"].items():
        show(f"  asked to the first kept exposure beginning, {kind}", took, " s")
    for n in c["night_time"][-7:]:
        say(f"  {n['night']}: {n['light_kept_min']:.0f} min of light kept, {n['light_rejected_min']:.0f} rejected, "
            f"{n['frame_gaps_min']:.0f} between frames, {n['getting_started_min']:.0f} getting started, "
            f"{n['between_sessions_min']:.0f} between sessions")
    g = c["long_gaps"]
    show(f"long gaps an hour ({g['kind']}, {g['hours']} h)", g["per_hour"])
    show("  each one lost", g["seconds_each"], " s")
    r = c["camera_retries"]
    say("camera retries (recorded): " + ("none recorded yet (from 4 November 2026)" if r is None else
        f"{100 * r['share_retried']:.1f}% of {r['frames']} frames"))
    j = c["rejections"]
    say("of " + str(j["frames"]) + " frames taken: " +
        ", ".join(f"{k} {100 * v:.1f}%" for k, v in j["share"].items()))
    show("stacked share of accepted", c["stacked_share"])
    show("measured depth less the model", c["depth_model_error"], " mag")


KEPT = config.DATA / "cache" / "history-costs.json"   # every night's costs, as last measured
KEPT_DAYS = 14       # older than this, kept costs are not used: the camera or the rig may have changed


def keep(c):
    """Keep every night's costs, for what needs them quickly (the patrol's
    plan): measuring them reads every frame log, about half a minute."""
    import records
    records.write(KEPT, c, schema="history", indent=None)


def kept(now=None):
    """The kept costs, or None when there are none or they are older than
    KEPT_DAYS."""
    import json
    import time
    try:
        if (now or time.time()) - KEPT.stat().st_mtime > KEPT_DAYS * 86400:
            return None
        return json.loads(KEPT.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def run(args, say=print):
    since = date.fromisoformat(args.since) if args.since else None
    c = costs(since)
    if since is None:
        keep(c)
    words(c, say)
    return c


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="only nights from this date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    ap.add_argument("--keep", action="store_true", help="only keep every night's costs, saying nothing")
    args = ap.parse_args()
    if args.keep:
        keep(costs())
        return
    interface.main("history", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
