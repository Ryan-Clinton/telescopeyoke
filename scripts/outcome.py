#!/usr/bin/env python3
"""What each observation got: its frames from asked to stacked, its depth,
and whether it ran, could be searched and was worth it, against its
programme's goals (docs/observing-plan-spec.md, Phase 1).

    ./ty outcome frames/M31-P3/20261104-033025      one session
    ./ty outcome --night 2026-11-03                 every session of a night (the evening's date)
    ./ty outcome --night                            tonight's, or last night's before noon
    ./ty outcome --night 2026-11-03 --json

It only reads what the run, the stack and the search already wrote
(session.json, frames.jsonl, restack.json, depth.json, patrol.json and the
candidate books); it changes nothing, and says "pending" for what is still
being worked out in the background.
"""
import argparse
import json
import re
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import config
import interface

ROOT = config.ROOT
PROGRAMMES = ROOT / "programmes"
STALL_S = 30.0       # seconds between frames beyond the usual that count as a camera stall
FRAME_GAP_S = 5.6    # seconds between frames beyond the exposure, as patrol.FRAME_GAP_S (median, 4 Nov 2026)
NIGHT_TURNS = 12     # the hour (local) a night's sessions are counted from: noon to noon


def programme_for(field):
    """The programme or planned target a field belongs to and its goals
    (goals.py, in the [goals] names): (name, goals), or (None, {}) for a
    field none names."""
    import goals
    found = goals.of(field)
    if found["programme"] is None:
        return None, {}
    return found["programme"], goals.flat(found)


def out_of_line(session):
    """The share of the field where the subtraction, not the sky, limited
    the search (difference.py's out_of_line_share), or None."""
    record = _json(Path(session) / "patrol.json") or {}
    return (record.get("difference") or {}).get("out_of_line_share")


def _json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def frames_log(session):
    """Each frame's entry, as the run wrote it, once."""
    import stacking
    path = Path(session) / "frames.jsonl"
    return stacking.log_entries(path) if path.exists() else []


def cause(entry):
    """Why a frame was not accepted by the run: cloud, trailed, deferred (the
    live stack was behind and left it to the quality pass: not a rejection),
    or other. One rule, shared with history.py."""
    if entry.get("deferred") or "kept for the quality pass" in (entry.get("reason") or ""):
        return "deferred"
    reason = entry.get("reason") or ""
    if "cloud" in reason:
        return "cloud"
    if "trailed" in reason:
        return "trailed"
    return "other"


def stop_kind(why):
    """What stopped a search, from its words: "subtraction" (it did not
    match the reference), "no reference", "unsolved" (the stack would not
    plate-solve), "too few frames", "too shallow", or "other"."""
    why = (why or "").lower()
    for kind, words in (("subtraction", ("the subtraction",)), ("no reference", ("no reference",)),
                        ("unsolved", ("plate-solve", "plate solve")), ("too few frames", ("too few frames",)),
                        ("too shallow", ("too shallow",))):
        if any(w in why for w in words):
            return kind
    return "other"


def stalls(log, exposure=None):
    """Camera stalls from the frame times: (how many, minutes lost). A gap
    more than STALL_S beyond the usual one is a stall. The usual gap is the
    exposure and the camera's measured pace, not the session's own median:
    a session that stalled on most frames (M31-P6, 4 Nov 2026) has a stall
    for its median."""
    times = sorted(f["taken"] for f in log if isinstance(f.get("taken"), (int, float)))
    gaps = [b - a for a, b in zip(times, times[1:])]
    if not gaps:
        return 0, 0.0
    usual = exposure + FRAME_GAP_S if exposure else statistics.median(gaps)
    lost = [g - usual for g in gaps if g > usual + STALL_S]
    return len(lost), round(sum(lost) / 60, 1)


def working_on(session, programme=None, proc=Path("/proc")):
    """Whether a live process is stacking or searching this session: a
    patrol or restack naming the session's folder, or the patrol running its
    programme (whose search is done in that process, panel after panel)."""
    folder, wanted = str(Path(session)), ("patrol.py", "restack.py")
    for entry in proc.glob("[0-9]*/cmdline"):
        try:
            args = entry.read_bytes().split(b"\0")
        except OSError:
            continue
        words = [a.decode(errors="replace") for a in args if a]
        if not any(w.endswith(wanted) for w in words):
            continue
        if any(folder in w for w in words) or (programme and programme in words):
            return True
    return False


def _alive(pid):
    """Whether process `pid` is still running."""
    import os
    try:
        os.kill(int(pid), 0)
    except (OSError, TypeError, ValueError):
        return False
    return True


def search_state(session, programme=None, working=None):
    """Where the session's search is, said apart:
    - ("searched", None): it ran to the end;
    - ("stopped", why): it ran and stopped itself (too few frames, too shallow,
      a subtraction that did not match);
    - ("running", None): a live process is stacking or searching it;
    - ("failed", why): it started (its patrol.log is there) and ended without
      an answer;
    - ("not started", None): nothing ever searched it (`./ty patrol --sweep`
      does);
    - ("none", None): a session no programme searches.
    Only "running" is pending: a failed or never-started search is not left
    waiting for ever (the Phase 1 audit, 4 November 2026)."""
    session = Path(session)
    job = _json(session / "search.json")
    if job is not None and job.get("state") == "failed":
        # The search's own last word first: one that wrote its answer and
        # then failed (its alert, say) is failed, not searched.
        return "failed", job.get("error") or "the search failed"
    record = _json(session / "patrol.json")
    if record is not None:
        for line in record.get("summary", []):
            if line.startswith("Stopped at "):
                return "stopped", line.split(": ", 1)[1] if ": " in line else line
        return "searched", None
    if programme is None:
        return "none", None
    job = _json(session / "search.json")
    if job is not None:
        # The search's own record (patrol.search_job), from 4 November 2026.
        if job.get("state") == "failed":
            return "failed", job.get("error") or "the search failed"
        if job.get("state") == "running":
            if _alive(job.get("pid")):
                return "running", None
            return "failed", "the search's process ended without an answer"
    if (working or working_on)(session, programme):
        # Older sessions, and the stack made before the search starts.
        return "running", None
    log = session / "patrol.log"
    if log.exists():
        lines = [line for line in log.read_text(encoding="utf-8", errors="replace").splitlines() if line.strip()]
        return "failed", (lines[-1][:200] if lines else "its log is empty")
    return "not started", None


def camera_retries(session):
    """What the camera layer recorded getting each frame (altair.py's
    TY_RETRY and TY_GOT_S in the raw frames' headers, from 4 November 2026):
    frames that needed a retry, the failed tries and the seconds they took.
    None for a session taken before it was recorded."""
    from astropy.io import fits
    frames = tries = 0
    seconds = 0.0
    seen = False
    for path in sorted(Path(session).glob("light-*.fits")):
        try:
            header = fits.getheader(path)
        except OSError:
            continue
        if "TY_RETRY" not in header:
            continue
        seen = True
        if header["TY_RETRY"]:
            frames += 1
            tries += int(header["TY_RETRY"])
            seconds += max(0.0, float(header.get("TY_GOT_S", 0)) - float(header.get("EXPTIME", 0)))
    return {"frames": frames, "tries": tries, "minutes": round(seconds / 60, 1)} if seen else None


def owed(field, session):
    """Open candidates first seen in this session and seen on no other night:
    each is owed a second look."""
    book = _json(config.DATA / "candidates" / f"{field}.json")
    if not book:
        return []
    name = Path(session).name
    return [k["id"] for k in book.get("candidates", [])
            if k.get("open") and k.get("first") == name and len(k.get("nights", [])) == 1]


def of_session(session):
    """What one session got, and what its programme asked of it."""
    session = Path(session)
    field = session.parent.name
    programme, goals = programme_for(field)
    plan = _json(session / "session.json") or {}
    log = frames_log(session)
    stack = (_json(session / "restack.json") or {}).get("summary", {})
    depth = _json(session / "depth.json") or {}
    mag_50 = depth.get("completeness", {}).get("all", {}).get("mag_50")
    gaps, gap_minutes = stalls(log, plan.get("exposure"))
    causes = [cause(f) for f in log if f.get("accepted") is False]
    if goals.get("purpose") in (None, "nova-patrol", "moving"):
        state, why = search_state(session, programme)
    else:
        # A supernova's or a star's frames are measured, not searched: no
        # search is owed on them.
        state, why = "none", None
    record = {
        "session": str(session), "field": field, "programme": programme,
        "requested": plan.get("wanted") or plan.get("frames"),      # good frames, where the run was given a number of them
        "captured": len(log) or stack.get("captured"),
        "accepted": sum(1 for f in log if f.get("accepted")) if log else None,
        "stacked": stack.get("stacked"),
        "integration_s": stack.get("total_exposure_s"),
        "depth_g": mag_50,
        "out_of_line_share": out_of_line(session),
        # Inferred: long gaps between frames' times. They may be the camera,
        # or something else the run did between frames.
        "gaps": gaps, "gap_minutes": gap_minutes,
        # Recorded: what the camera layer itself said each frame cost.
        "camera_retries": camera_retries(session),
        # Recorded by the run: each time the camera stopped, the tries at opening it again, and when frames came back.
        "faults": plan.get("faults", []),
        "rejected": {kind: causes.count(kind) for kind in ("cloud", "trailed", "other")},
        # Not rejected: set aside while the live stack was behind, for the
        # quality pass to judge (restack's stacked count includes them).
        "deferred": causes.count("deferred"),
        "search": state, "search_stopped": why,
        "owed": owed(field, session),
        "goals": goals,
    }
    record.update(judge(record, goals))
    return record


def keep(session):
    """Work out a session's outcome and keep it beside it as outcome.json."""
    import records
    record = of_session(session)
    records.write(Path(session) / "outcome.json", record, schema="outcome#/$defs/session", stamp=True)
    return record


def during(started, finished, data=None, step=None):
    """Sessions begun between two moments (unix seconds): a schedule step's.
    With `step`, those that say they are another step's are left out."""
    data = data or config.DATA
    out = []
    for folder in (data / "frames").glob("*/*/"):
        try:
            when = datetime.strptime(folder.name, "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        if started - 5 <= when <= finished and (folder / "session.json").exists():
            whose = (_json(folder / "session.json") or {}).get("step") if step else None
            if whose and whose != step:
                continue
            out.append((when, folder))
    return [folder for _, folder in sorted(out)]


def judge(r, goals):
    """The three outcomes (ran, searchable, worth it), each met, short, more
    than asked, pending or not judged, and what limited the session."""
    ran = "met" if r["captured"] else "short"
    searchable_at = goals.get("searchable_frames")
    stacked = r["stacked"]
    if searchable_at is None:
        searchable = "not judged"
    elif stacked is None:
        searchable = "pending" if r["search"] == "running" else "short"
    else:
        searchable = "met" if stacked >= searchable_at else "short"
    if searchable == "met" and r["search"] in ("stopped", "failed", "not started"):
        searchable = "short"          # enough frames, but the search did not run on them
    if searchable == "met" and r["search"] == "running":
        searchable = "pending"
    worth_at, desired_depth = goals.get("worth_depth"), goals.get("desired_depth")
    desired_frames = goals.get("desired_frames")
    quality_max, worth_frames = goals.get("quality_max"), goals.get("worth_frames")
    messy = quality_max is not None and (r.get("out_of_line_share") or 0) > quality_max
    if worth_at is None and worth_frames is not None:
        # A measurement, not a search: worth it with enough stacked frames.
        worth = searchable if searchable != "met" else ("met" if stacked >= worth_frames else "short")
    elif worth_at is None:
        worth = "not judged"
    elif searchable != "met":
        worth = "short" if searchable == "short" else searchable
    elif r["depth_g"] is None:
        # Pending only while something is still working on it; a search that
        # finished without measuring depth is short, not waiting for ever.
        worth = "pending" if r["search"] == "running" else "short"
    else:
        # A deeper stack whose subtraction is the limit is not counted as
        # better (the spec's Phase 2): not worth it where the subtraction is
        # out of line over more than quality_max of the field.
        worth = "met" if r["depth_g"] >= worth_at and not messy else "short"
    # The goal aimed for. It can't be met by a session that wasn't worth
    # having: 24 frames whose search failed have not met a search's goal.
    if desired_depth is None and desired_frames is None:
        desired = "not set"
    elif worth in ("short", "pending"):
        desired = worth
    elif (desired_depth is not None and r["depth_g"] is None) or (desired_frames is not None and stacked is None):
        desired = "pending"
    else:
        reached = [r["depth_g"] >= desired_depth if desired_depth is not None else True,
                   stacked >= desired_frames if desired_frames is not None else True]
        beyond = (desired_depth is not None and r["depth_g"] >= desired_depth + 0.5) or \
            (desired_frames is not None and stacked >= 1.5 * desired_frames)
        desired = ("more than asked" if beyond else "met") if all(reached) else "short"
    limits = []
    retries = r["camera_retries"]
    if retries and retries["frames"]:
        limits.append(f"camera retries (recorded): {_frames(retries['frames'])}, {retries['tries']} failed tries, "
                      f"{retries['minutes']:g} min")
    if r["gap_minutes"]:
        limits.append(f"gaps between frames (inferred, the camera or the run): {r['gaps']}, "
                      f"{r['gap_minutes']:g} min")
    if r["rejected"]["cloud"]:
        limits.append(f"cloud: {_frames(r['rejected']['cloud'])} rejected")
    if r["rejected"]["trailed"]:
        limits.append(f"trailed: {_frames(r['rejected']['trailed'])} rejected")
    if searchable_at is not None and stacked is not None and stacked < searchable_at:
        limits.append(f"{stacked} stacked, under the {searchable_at} the search needs")
    if r["search"] == "stopped":
        limits.append(f"search stopped: {r['search_stopped']}")
    elif r["search"] == "failed":
        limits.append(f"search failed: {r['search_stopped']}")
    elif r["search"] == "not started":
        limits.append("never searched: ./ty patrol --sweep searches it")
    if worth_at is not None and r["depth_g"] is None and r["search"] in ("searched", "stopped") \
            and searchable == "met":
        limits.append("depth was never measured: ./ty depth SESSION --plant measures it")
    if worth_at is not None and r["depth_g"] is not None and r["depth_g"] < worth_at:
        limits.append(f"shallow: G {r['depth_g']:.2f}, under the G {worth_at:g} it needs to be worth it")
    if messy:
        limits.append(f"the subtraction: out of line on {100 * r['out_of_line_share']:.0f}% of the field, over the "
                      f"{100 * quality_max:.0f}% a search is trusted with")
    if worth_frames is not None and stacked is not None and stacked < worth_frames:
        limits.append(f"{stacked} stacked, under the {worth_frames} a measurement needs")
    return {"ran": ran, "searchable": searchable, "worth_it": worth, "desired": desired, "limited_by": limits}


def _frames(n):
    return f"{n} frame" + ("" if n == 1 else "s")


def night_sessions(evening, data=None):
    """Every session of the night that began on `evening` (a date): from
    noon that day to noon the next, by the session folders' names."""
    data = data or config.DATA
    start = datetime.combine(evening, datetime.min.time()) + timedelta(hours=NIGHT_TURNS)
    end = start + timedelta(days=1)
    out = []
    for folder in (data / "frames").glob("*/*/"):
        try:
            when = datetime.strptime(folder.name, "%Y%m%d-%H%M%S")
        except ValueError:
            continue
        if start <= when < end and (folder / "session.json").exists():
            out.append((when, folder))
    return [folder for _, folder in sorted(out)]


def last_evening(before, data=None):
    """The newest night up to `before` that has a session, or None."""
    names = [p.parent.name for p in ((data or config.DATA) / "frames").glob("*/*/session.json") if re.fullmatch(r"\d{8}-\d{6}", p.parent.name)]
    nights = {evening_of(datetime.strptime(name, "%Y%m%d-%H%M%S")) for name in names}
    return max((night for night in nights if night <= before), default=None)


def evening_of(now=None):
    """The night being asked about: tonight's from noon, last night's before."""
    now = now or datetime.now()
    return (now - timedelta(hours=NIGHT_TURNS)).date()


def clock(t):
    return f"{datetime.fromtimestamp(t):%H:%M}"


def fault_words(f):
    """One of a run's faults for a person: what, when, and whether it came back."""
    head = f"{f['what'].split(' (')[0]} at {clock(f['at'])}, {f['tries']} tr{'y' if f['tries'] == 1 else 'ies'} at opening it again; "
    return head + (f"frames again after {(f['back'] - f['at']) / 60:.1f} min" if f["back"] else "it did not come back in this run")


def failed_steps(evening, data=None):
    """The night's steps that failed, from its kept schedule, and whether the same step was done later."""
    plan = _json((data or config.DATA) / "cache" / "schedules" / f"{evening.isoformat()}.json") or {}
    steps = plan.get("steps", [])
    out = []
    for n, step in enumerate(steps):
        if step.get("status") != "failed":
            continue
        name = step["label"].removesuffix(" (again)")
        later = next((o for o in steps[n + 1:] if o["label"].removesuffix(" (again)") == name and o.get("status") == "done"), None)
        out.append({"step": step["label"], "at": step.get("finished"), "why": step.get("why"), "done_later": (later or {}).get("finished")})
    return out


def step_words(s):
    return (f"{s['step']} failed" + (f" at {clock(s['at'])}" if s["at"] else "") + (f" ({s['why']})" if s["why"] else "") + "; "
            + (f"done later, by {clock(s['done_later'])}" if s["done_later"] else "not done later"))


def unstackable(r):
    """Whether no frame of a run that has no stack can ever be stacked: each was taken with the sensor off its target, so no dark fits it
    (the night of 31 December 2026, its cooler dead: twelve such runs read as "pending" the next day)."""
    import stacking
    if r["stacked"] is not None or not (lights := sorted(Path(r["session"]).glob("light-*.fits"))):
        return False
    try:
        return not stacking.on_target(lights, say=lambda *_: None)
    except OSError:
        return False


def words(r):
    """One line for a person, then what limited it and what it leaves owed."""
    nums = ((f"{r['requested']} asked, " if r["requested"] else "") + f"{r['captured'] or 0} taken, "
            f"{r['accepted'] if r['accepted'] is not None else '?'} accepted as it ran, " +
            (f"{r['deferred']} left for the final stack to judge, " if r.get("deferred") else "") +
            ("none can be stacked (the sensor was not at its target temperature, so no dark fits)" if unstackable(r)
               else f"{r['stacked'] if r['stacked'] is not None else 'not yet'} stacked"))
    seconds = f", {r['integration_s']:.0f} s" if r["integration_s"] else ""
    deep = f", G {r['depth_g']:.2f}" if r["depth_g"] is not None else ""
    head = f"{Path(r['session']).name[9:13]} {r['field']}: {nums}{seconds}{deep}"
    verdict = (f"ran {r['ran']}; searchable {r['searchable']}; worth it {r['worth_it']}; "
               f"desired {r['desired']}")
    lines = [head, f"    {verdict}"]
    if r["limited_by"]:
        lines.append("    limited by " + "; ".join(r["limited_by"]))
    lines += [f"    WENT WRONG: {fault_words(f)}" for f in r["faults"]]
    if r["owed"]:
        lines.append(f"    owed a second look: {', '.join(r['owed'])}")
    return lines


def run(args, say=print):
    failed = []
    if args.session:
        records = [of_session(args.session)]
    else:
        evening = date.fromisoformat(args.night) if args.night else evening_of()
        records = [of_session(s) for s in night_sessions(evening)]
        if not records and not args.night and (last := last_evening(evening)):
            say(f"Nothing imaged on the night of {evening} so far. The last night with any, {last}:")
            evening, records = last, [of_session(s) for s in night_sessions(last)]
        if not records:
            before = evening - timedelta(days=1)
            say(f"No sessions on the night of {evening}."
                + (f" A night has its evening's date: the runs of that morning are the night of {before}'s." if args.night and night_sessions(before) else ""))
        failed = failed_steps(evening)
    for r in records:
        for line in words(r):
            say(line)
    for step in failed:
        say(f"WENT WRONG: {step_words(step)}")
    return {"sessions": records, "failed_steps": failed}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", nargs="?", help="one session folder")
    ap.add_argument("--night", nargs="?", const="", default=None,
                    help="every session of the night that began on this date (YYYY-MM-DD); "
                         "alone, tonight's or last night's, or the last that has any")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    if not args.session and args.night is None:
        ap.error("give a session folder or --night")
    interface.main("outcome", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
