#!/usr/bin/env python3
"""A discovery patrol of one field, from pointing the telescope to the
morning's answer: is there anything new?

    ./ty patrol m31-novae --plan        readiness and what it would do; moves nothing
    ./ty patrol m31-novae               point, image, and look for anything new
    ./ty patrol m31-novae --minutes 15  a shorter look
    ./ty patrol --analyse frames/M31/20261020-221500   the looking-for part, on a night already taken
    ./ty patrol m31-novae --dry-run     every step as it would be run, nothing moved or taken
    ./ty patrol --sweep                 search every session of the last 3 days not yet searched
    ./ty patrol --sweep --all-history   every session there has ever been

A programme is a file in programmes/ (target, exposure, gain, minutes);
a target name works too. The patrol:

1. checks it is ready: the motion lock, a kept reference for the field
   (reference.py), and how deep the stack should reach from the last focus
   (depth.py --model), saying "refocus first" if the stars are too soft;
2. points the telescope (mount.py goto) and images the field (shoot.py,
   which re-centres and stacks as it goes, and makes the final stack);
3. measures how deep the night's stack reached (depth.py --plant),
   subtracts the reference (difference.py), and vets every candidate
   (vet.py);
4. ends with a short answer, kept as patrol.json: how deep it reached, how
   many candidates, what each was, and the unexplained ones with their
   cut-outs (patrol-N.png: the night, the reference, the difference).

It moves the mount only through mount.py and shoot.py, with every check
they make: a MOTION_LOCKED file stops it before anything moves. A person
starts it; it never decides to move by itself. Nothing is reported to
anyone: an unexplained candidate is for a person to look at.

Every session is searched, not only the patrol's: when shoot.py or
restack.py finishes a stack of a field that has a reference (and the
session is not one the reference was made from), it starts
`patrol.py --analyse` on it in the background at low priority, its lines
kept in the session's patrol.log. --sweep searches what that missed, and
--sweep --all-history every session kept, for when the search improves.
"""
import argparse
import datetime
import json
import math
import os
import subprocess
import sys
import time
import tomllib
from pathlib import Path

import numpy as np

import activity
import instrument
import live
import config
import interface
import jobs
import records

ROOT = config.ROOT
PROGRAMMES = ROOT / "programmes"
SOFT = 16.8        # a 5-minute stack predicted shallower than this: refocus first
FOCUS_STALE = 6.0  # hours: focus older than this is from another night or the cooling since


def programme(name):
    """A programme's settings: from programmes/NAME.toml, or a bare target."""
    path = PROGRAMMES / f"{name}.toml"
    if path.exists():
        with path.open("rb") as f:
            p = tomllib.load(f)
        p.setdefault("name", name)
        return p
    return {"name": name, "target": name, "exposure": 16, "gain": instrument.PATROL_GAIN, "minutes": 30}


def readiness(p):
    """What is known before anything moves: the lock, the reference, the
    expected depth. Each item says whether it stops the patrol."""
    import depth
    import focus
    import mount
    import reference
    items = []
    locked = bool(mount.motion_locked())
    items.append({"what": "motion lock", "ok": not locked, "stops": locked,
                  "detail": mount.motion_locked() if locked else "none"})
    items += sky_now(p)
    ref, owner = reference.for_field(p["target"], p.get("filter") or reference.CURRENT)
    items.append({"what": "reference", "ok": ref is not None, "stops": False,
                  "detail": (str(ref) if owner == p["target"] else
                             f"{owner}'s ({ref}) where it overlaps; tonight's stack becomes the panel's own"
                             if ref else f"none kept: tonight's stack can become one "
                                         f"(./ty reference {p['target']} --make)")})
    # A dark of the frames' own length takes the sensor's edge glow out of the
    # picture: on 1 November 2026 M33's 16 s frames had only a bias, and the
    # stream showed a purple glow round three edges. Said, never a stop.
    import stacking
    dark = stacking.dark_kept(p["exposure"], p["gain"])
    items.append({"what": "dark", "ok": dark, "stops": False, "kind": "inferred",
                  "detail": "kept" if dark else f"none for {p['exposure']:g} s at gain {p['gain']}: "
                                                f"./ty calibrate dark --exposure {p['exposure']:g} --gain {p['gain']} "
                                                "(the cap on, about 5 minutes)"})
    when = focus.last_focused()
    if when is not None:
        hours = (time.time() - when) / 3600
        stale = hours > FOCUS_STALE
        items.append({"what": "focus", "ok": not stale, "stops": False,
                      "detail": f"last focused {hours:.1f} h ago" + ("; focus first (focus.py --auto)" if stale else "")})
    else:
        items.append({"what": "focus", "ok": False, "stops": False, "detail": "never measured; focus first"})
    # What the last measured stack of this field reached, at its star size
    # and sky; the model says what tonight's length would give if the
    # focus and sky are as good. The focus routine's own short frames do
    # not say how wide a long stack's stars will be.
    last = None
    base = p["target"].rsplit("-P", 1)[0] if "-P" in p["target"] else p["target"]
    for folder in dict.fromkeys((p["target"], base)):     # the panel's own stacks, else the object's
        for record in sorted((config.DATA / "frames" / folder).glob("*/depth.json"), key=lambda r: r.stat().st_mtime):
            r = json.loads(record.read_text(encoding="utf-8"))
            if r.get("fwhm_arcsec") and r.get("sky_mag_per_arcsec2"):
                last = r
        if last:
            break
    try:
        model, _ = depth.fit(depth.measurements())
    except interface.Refusal:
        model = None
    if last and model:
        five = depth.predict(model, last["fwhm_arcsec"], last["sky_mag_per_arcsec2"], 300)
        whole = depth.predict(model, last["fwhm_arcsec"], last["sky_mag_per_arcsec2"], 60 * p["minutes"])
        items.append({"what": "expected depth", "ok": five >= SOFT, "stops": False, "kind": "inferred",
                      "detail": f"with stars {last['fwhm_arcsec']}\" and a {last['sky_mag_per_arcsec2']} sky as last "
                                f"measured: half found at about G {five:.1f} in 5 minutes"
                                + ("" if p["minutes"] == 5 else f", {whole:.1f} in {p['minutes']:g}")
                                + f" (± {model['scatter']:.1f})"
                                + ("" if five >= SOFT else "; shallow: sharper focus or a darker sky would help")})
    else:
        items.append({"what": "expected depth", "ok": True, "stops": False, "kind": "not known",
                      "detail": "no measured stack of this field to predict from"})
    return items


DARK = -12.0       # the Sun below this: dark enough to patrol
DAY = -6.0         # the Sun above this: daylight, and the patrol does not start


def sky_now(p, when=None):
    """Whether the field can be reached and whether it is dark, now, and how
    long the run would last before dawn or the mount's limit ends it."""
    import mount
    import shoot
    import sky
    from astropy import units as u
    from astropy.time import Time
    try:
        site = config.load()["site"]
    except (SystemExit, KeyError, OSError):
        return [{"what": "sky", "ok": True, "stops": False, "kind": "not known",
                 "detail": "no site in config.toml: altitude and darkness not checked"}]
    items = []
    try:
        plan = mount.plan_goto(p["target"], site)
        items.append({"what": "field", "ok": True, "stops": False, "kind": "inferred",
                      "detail": f"{p['target']} at altitude {plan['altitude_deg']:.0f}°, hour angle "
                                f"{plan['hour_angle_hours']:+.1f} h, {plan['pier_side']} side"})
    except interface.Refusal as refused:
        items.append({"what": "field", "ok": False, "stops": True, "kind": "inferred", "detail": refused.message})
    sun = -90 if config.DEMO else sky.sun_now(site, when)[0]        # the pretend sky is a night's at any hour
    items.append({"what": "darkness", "ok": sun < DARK, "stops": sun > DAY, "kind": "inferred",
                  "detail": ("the pretend sky is dark at any hour" if config.DEMO else f"the Sun at {sun:.0f}°") + ("" if sun < DARK else
                                                       "; too light to patrol" if sun > DAY else "; twilight")})
    # Would dawn or the mount's limit end the run before its time is up?
    start = when or Time.now()
    for minute in range(10, int(p["minutes"]) + 10, 10):
        why = shoot.night_over(p["target"], site, start + min(minute, p["minutes"]) * u.min)
        if why:
            items.append({"what": "time", "ok": False, "stops": False, "kind": "inferred",
                          "detail": f"the run would end after about {minute - 10} of {p['minutes']:g} minutes: {why}"})
            break
    return items


def steps(p, dry_run=False):
    """The commands the patrol runs to point and image, in order. shoot.py's
    own first GoTo and plate solve do the pointing (it refuses to image
    without them, TY_PATROL): a mount.py goto before it went there twice."""
    # The frames the programme's minutes give at the camera's real pace, and
    # time to make them up when the camera stalls: a visit with no stall ends
    # on its frames, one with stalls runs on to the cap to get them
    # (4 November 2026: panels 3, 5 and 6 lost 2.4-3 of their 5.5 minutes to
    # stalls and came out with too few frames to search).
    frames = frames_for(p["minutes"], p["exposure"], measured_costs())
    extra = ["--dry-run"] if dry_run else []
    count = ["--frames", str(frames)]
    import goals
    rule = None
    if goals.enabled("goals"):
        import stacking
        from planning import windows
        field = stacking.folder_name(p["target"])
        model = (windows.costs() or {}).get("depth_model")
        rule = goals.capture_rule(goals.from_programme(p.get("name", ""), p, field), p["minutes"],
                                  exposure=p["exposure"], model=model, prior=goals.prior_for(field))
    if rule:
        # Phase 2 (docs/observing-plan-spec.md): the capture keeps going until
        # its desired accepted frames, stalls to the time cap and rejections
        # to the frame cap, counted apart: retakes and SHOOT_CAP as one rule.
        count = ["--accepted", str(rule["accepted"]), "--most", str(rule["most_frames"])]
    return [[sys.executable, str(config.SRC / "shoot.py"), p["target"], *count,
             "--minutes", f"{rule['cap_minutes'] if rule else p['minutes'] * SHOOT_CAP:g}",   # the programme's own cap
             "--exposure", str(p["exposure"]), "--gain", str(p["gain"]),
             # Focus again during the visit (refocus.py) when the stars widen or
             # the tube cools: a drifting focus mixes wider and wider stars into
             # the stack the reference is subtracted from; a refocus mixes fewer.
             *(["--filter", p["filter"]] if p.get("filter") else []),
             *(["--dither", str(p["dither"])] if p.get("dither") else []),
             *(["--guide"] if p.get("guide") else []), *extra]]


def carry(cmd):
    """Run one of the patrol's commands and wait for it to end, a stop
    included: subprocess.run kills its child a quarter of a second after a
    Ctrl-C, which cut shoot.py off in the middle of its own ending."""
    child = subprocess.Popen(cmd, stdout=sys.stdout, env=dict(os.environ, TY_PATROL="1"))
    try:
        child.wait()
    except KeyboardInterrupt:
        child.wait()            # it had the same stop, and ends its own run
        raise
    return subprocess.CompletedProcess(cmd, child.returncode)


def newest_session(target, after):
    import restack
    sessions = [s for s in restack.all_sessions(target) if s.stat().st_mtime >= after - 5]
    return sessions[-1] if sessions else None


SEARCH_JOB = "search.json"    # the search's own record of where it is: running, done or failed


def search_job(session, state, **fields):
    """Keep the search's state beside the session: who is running it (pid,
    started) and how it ended. outcome.py reads it rather than guessing
    from the processes running (the Phase 1 audit, 4 November 2026)."""
    import records
    record = {"state": state, "pid": os.getpid(), "at": time.time(), **fields}
    try:
        records.write(Path(session) / SEARCH_JOB, record)
    except OSError:       # a record of the search never stops the search
        pass


@activity.during("Searching", lambda a: f"{Path(a['session']).parent.name}: depth, the difference against the "
                                       "reference, and vetting what is left")
def analyse(session, say=print, chain=None, both_halves=True, alerting=True):
    """Depth, difference and vetting on a session, and the answer. `chain`
    replaces the three steps. Its state is kept in
    search.json: running while it works, then done or failed."""
    search_job(session, "running")
    try:
        answer = _analyse(session, say, chain=chain, both_halves=both_halves, alerting=alerting)
    except BaseException as problem:
        search_job(session, "failed", error=f"{problem.__class__.__name__}: {problem}"[:300])
        raise
    search_job(session, "done")
    return answer


def _analyse(session, say=print, chain=None, both_halves=True, alerting=True):
    import depth
    import difference
    import vet
    session = Path(session)
    name = session.parent.name
    answer = {"session": str(session), "object": name}
    count = (lambda: len(vet.restack_frames(session))) if chain is None else chain.get("frames", lambda: vet.HALVES_FROM)
    frames = count()
    if frames < vet.HALVES_FROM:
        # Too few to check the halves of the night, or for the stack to throw
        # out a cosmic ray or a satellite: what it finds is mostly those.
        message = (f"too few frames to search: {frames}, and checking each half of the night needs "
                   f"{vet.HALVES_FROM}")
        answer["depth"] = {"refused": "INVALID_REQUEST", "message": message}
        say(f"  {message}")
        answer["summary"] = summary(answer)
        records.write(session / "patrol.json", answer, schema="patrol", stamp=True, default=str)
        return answer
    run = chain or {
        "depth": lambda: depth.run(argparse.Namespace(target=str(session), near=name, plant=True, sweep=False,
                                                      trials=6), say=quiet(say)),
        "difference": lambda: difference.run(argparse.Namespace(new=str(session), reference=None, near=name,
                                                                plant=0), say=quiet(say)),
        "vet": lambda: vet.run(argparse.Namespace(session=str(session), offline=False, no_halves=False),
                               say=quiet(say)),
    }
    for step in ("depth", "difference", "vet"):
        say(f"{step}...")
        try:
            answer[step] = run[step]()
        except interface.Refusal as stopped:
            answer[step] = {"refused": stopped.code_name, "message": stopped.message}
            say(f"  {step} stopped: {stopped.message}")
            break
        shallow = too_shallow(answer[step]) if step == "depth" else None
        if shallow:
            answer["difference"] = {"refused": "INVALID_REQUEST", "message": shallow}
            say(f"  difference stopped: {shallow}")
            break
        askew = misaligned(answer[step]) if step == "difference" else None
        if askew:
            answer["vet"] = {"refused": "INVALID_REQUEST", "message": askew}
            say(f"  vet stopped: {askew}")
            break
    if "candidates" in answer.get("vet", {}):
        measure = (chain or {}).get("measure") or (lambda: tonight(session, answer.get("depth", {})))
        answer["followed"] = follow(name, session.name, answer["vet"]["candidates"], measure, both_halves)
    answer["summary"] = summary(answer)
    if chain is None and "vet" in answer and "candidates" in answer["vet"]:
        answer["pictures"] = cutouts(session, answer["vet"])
    records.write(session / "patrol.json", answer, schema="patrol", stamp=True, default=str)
    for line in answer["summary"]:
        say(line)
    if chain is None and alerting:
        answer["alerted"] = alert(name, session, answer, say)
        answer["seen_again"] = seen_again(name, session, answer, say)
        # The record says who was alerted, and whether the alert arrived.
        records.write(session / "patrol.json", answer, schema="patrol", stamp=True, default=str)
    return answer


SAME_NIGHT_HOURS = 12   # a candidate first found less than this long before tonight's stack is tonight's own


def stamp_of(session):
    try:
        return time.mktime(time.strptime(Path(session).name[:15], "%Y%m%d-%H%M%S"))
    except ValueError:
        return None


def seen_again(name, session, result, say=print, send=None):
    """The person told when a candidate on file from an earlier night is
    seen again tonight: it may be real, and it is the one thing worth
    waking for. Says how it was seen: found by tonight's search, or only
    measured at its place against the reference, which a flaw in the
    reference shows just the same. 20 October 2026: a panel 4 candidate
    from the 18th was seen again and nobody was told. Returns the IDs."""
    import candidates
    import notify
    tonight_at = stamp_of(session)
    found = []
    for k in result.get("followed") or []:
        t = k.get("tonight") or {}
        first_at = stamp_of(k.get("first") or "")
        if not t.get("seen") or None in (tonight_at, first_at) or tonight_at - first_at < SAME_NIGHT_HOURS * 3600:
            continue
        how = ("measured at its place only, above the reference (tonight's search did not find it; a flaw in "
               "the reference shows the same way)" if t.get("forced") else "found by tonight's search")
        mag = f", G {t['mag']:.2f}" if t.get("mag") is not None else ""
        found.append(f"{k['id']} (first found {k['first']}): seen again tonight{mag}, {how}. "
                     f"{candidates.evidence_words(k)}.")
    if found:
        (send or notify.send)(f"{name}: a candidate from an earlier night is back.\n\n" + "\n\n".join(found)
                              + "\n\nNothing is claimed yet. Claude checks it (candidate-vetter) as soon as it sees this message.",
                              say=say)
    return [line.split(" ")[0] for line in found]


def second_look_said(name, first, second, say=print, send=None):
    """The person told what the second look made of the candidates they
    were alerted to: each one seen again (look hard) or not (a false
    alarm), so the night's alert is never left hanging. 20 October 2026:
    panel 8's four came to nothing and the person was never told."""
    import notify
    alerted = (first or {}).get("alerted") or []
    if not alerted:
        return None
    if not second or "followed" not in second:
        why = (second or {}).get("stopped") or "its search did not finish"
        words = f"{name}: the second look could not judge the {len(alerted)} candidate(s): {why}."
    else:
        book = {k["id"]: k for k in second["followed"]}
        back = [i for i in alerted if (book.get(i, {}).get("tonight") or {}).get("seen")]

        def ruled_out(i):
            # Missed where the second look was deep enough to show it as
            # bright as it was seen: only that is a false alarm.
            k = book.get(i) or {}
            limit, peak = (k.get("tonight") or {}).get("limit"), k.get("peak")
            return limit is not None and peak is not None and limit >= peak
        unsure = [i for i in alerted if i not in back and not ruled_out(i)]
        gone = [i for i in alerted if i not in back and i not in unsure]
        # Every candidate said, each as one of three: seen again, gone where
        # the look was deep enough, or not ruled out.
        parts = []
        if back:
            parts.append(f"seen again: {', '.join(back)} (look hard, nothing is claimed yet)")
        if gone:
            parts.append(f"not seen again where it was deep enough to show them: {', '.join(gone)}"
                         + (" (a false alarm, nothing new here)" if not back and not unsure else ""))
        if unsure:
            parts.append(f"not ruled out: {', '.join(unsure)} (the second look did not reach as faint as they "
                         "were, or its depth there is not known)")
        words = f"{name}: second look done at {len(alerted)} candidate(s). " + "; ".join(parts) + "."
    (send or notify.send)(words, say=say)
    return words


def unexplained(result):
    """The vetted candidates nothing explained."""
    return [c for c in (result.get("vet") or {}).get("candidates", []) if c["verdict"].startswith("unexplained")]


NIGHT_S = 10 * 3600   # the night the follow-up allowance is a share of, when its darkness can't be worked out


def night_seconds():
    """Tonight's dark seconds, for the follow-up allowance."""
    try:
        import sky
        cfg = config.load() if config.FILE.exists() else config.example()
        night = sky.Night(cfg)
        return float(night.dark.sum() * (night.unix[1] - night.unix[0]))
    except Exception:
        return NIGHT_S


def follow_up(name, result, cfg=None):
    """(go?, why) for a second look at a field's unexplained candidates,
    with [plan] dispatch on (Phase 4): each candidate weighed
    (obligations.weigh), strong ones at once, uncertain ones from the
    night's follow-up allowance, ones at the limit of the stack waiting for
    a deeper night. With dispatch off: always, as before."""
    import goals
    if not goals.enabled("dispatch", cfg):
        return True, None
    import obligations
    depth_g = ((result.get("depth") or {}).get("completeness") or {}).get("all", {}).get("mag_50")
    weights = []
    for c in unexplained(result):
        night = {"seen": True, "real_bogus": c.get("real_bogus"), "local_score": c.get("local_score"),
                 "mag": c.get("mag"), "verdict": c["verdict"]}
        stamp = Path(result.get("session", "")).name or time.strftime("%Y%m%d-%H%M%S")
        # Weighed as of the session's own night: the look is that night's.
        weights.append(obligations.weigh({"id": f"{name} x{c['x']} y{c['y']}", "first": stamp, "open": True,
                                          "nights": [night]}, depth_g, today=obligations._day(stamp),
                                         purpose=goals.of(name)["purpose"]))
    return obligations.may_follow_up(weights, night_seconds(), cfg=cfg)


def spent(weighed, seconds):
    """A second look from the allowance is counted against it."""
    go, why = weighed
    if go and why and why.startswith("uncertain"):
        import obligations
        obligations.spend(seconds)


def alert(name, session, result, say=print, packet=None, send=None):
    """The person told at once of the unexplained candidates: each one's
    report packet made (report.py), and the text and pictures sent
    (notify.py). Returns the book's IDs alerted. `packet` and `send` stand
    in for report.py and notify.py."""
    import candidates
    import notify
    vetted = unexplained(result)
    if not vetted:
        return []
    followed = result.get("followed") or []
    ids = [f["id"] for f in followed
           if any(candidates.arcsec((f["ra"], f["dec"]), (c["ra"], c["dec"])) < 3.6 for c in vetted)]
    if packet is None:
        import report
        packet = lambda wanted: report.run(argparse.Namespace(id=wanted, quick=False, json=False), say=lambda *_: None)
    made = []
    for wanted in ids:
        try:
            packet(wanted)
            made.append(wanted)
        except Exception as error:      # a packet is a help; the alert still goes
            say(f"  no report packet for {wanted}: {error}")
    text = notify.candidate_alert(name, session, vetted, followed, result.get("pictures", []), made)
    pictures = [(path, f"{name} candidate {n}: the night, the reference, the difference")
                for n, path in enumerate(result.get("pictures", []), 1)]
    sent = (send or notify.send)(text, pictures=pictures, say=say)
    # Whether it reached the phone, kept apart from the search having run:
    # one that did not is said, and shows "(not delivered)" to the agent
    # (cache/sent.jsonl, .claude/hooks/news.py); nothing is sent twice.
    result["alert_delivered"] = bool(sent)
    say(f"  alert sent: {len(vetted)} unexplained" if sent else
        f"  ALERT NOT DELIVERED: {len(vetted)} unexplained; the phone was not reached")
    return ids


CONFIRM_MINUTES = 10   # a second look at a field with an unexplained candidate, while the telescope is there
clock = time.monotonic  # the patrol's budget is kept on this


def second_look(p, name, say=print, dry_run=False, run_command=None, search=None, most_minutes=None):
    """More frames of the same field, at once, searched as the first were:
    a real object is there again, most false ones are not. shoot.py goes
    to it. It dithers before the first frame, so a
    candidate falls on other pixels than the first time: a defect of the
    camera does not move with the sky, a real object does."""
    minutes = live.get("patrol.second_look_minutes", CONFIRM_MINUTES)
    frames = second_look_frames(minutes, p["exposure"])
    # Its frames are the depth it needs; its own cap (SHOOT_CAP times its
    # minutes) keeps a slow camera or a recovery from running it into the
    # next step's time.
    # ...and never more than the time left (`most_minutes`: the patrol's
    # budget, before the next step's start).
    # Its time is what those frames take at the camera's pace (8 of 180 s
    # are 24 minutes, past a 10-minute look's cap), never less than asked.
    minutes = max(minutes, frames * (p["exposure"] + frame_gap(p["exposure"])) / 60)
    cap = minutes * SHOOT_CAP if most_minutes is None else max(1.0, min(minutes * SHOOT_CAP, most_minutes))
    cmd = [sys.executable, str(config.SRC / "shoot.py"), name, "--frames", str(frames), "--exposure", str(p["exposure"]),
           "--gain", str(p["gain"]), "--minutes", f"{cap:.1f}", "--dither-first",
           *(["--filter", p["filter"]] if p.get("filter") else []),
           *(["--guide"] if p.get("guide") else []),
           *(["--dry-run"] if dry_run else [])]
    # Its exposure and its time said apart: the frames are the minutes of
    # exposure, the clock may run to the cap.
    room = (f"at most {cap:.0f} min" if cap >= minutes else f"only {cap:.0f} min of it available before the next step")
    say(f"== a second look at {name}: {minutes:g} minutes of exposure asked ({frames} frames), {room}")
    if not dry_run:
        from broadcast import director
        director.decide("Something unexplained turned up in this field",
                        f"Asking {minutes:g} minutes more exposure of it, {room}",
                        "A real new star will be there again on other pixels; a glitch of the camera will not.")
    say("$ " + " ".join(Path(c).name if c.endswith(".py") else c for c in cmd[1:]))
    began = time.time()
    done = (run_command or carry)(cmd)
    if done.returncode != 0 or dry_run:
        return {"stopped": f"shoot.py stopped (exit {done.returncode})"} if done.returncode else {"dry_run": True}
    session = newest_session(name, began)
    if session is None:
        return {"stopped": "no frames kept"}
    return (search or (lambda s: analyse(s, say, both_halves=p.get("both_halves", True))))(session)


SEARCH_FLOOR = 16.0   # G: a stack whose half-found depth is brighter than this is not searched


def too_shallow(measured):
    """Why a stack is too shallow to search, or None. Such a stack could
    not show a nova in M31 (they peak near G 17.5), and its soft, faint
    stars do not subtract cleanly from a deep reference: the stars
    themselves come up as candidates."""
    half = (measured or {}).get("completeness", {}).get("all", {}).get("mag_50")
    if half is None or half >= SEARCH_FLOOR:
        return None
    return (f"too shallow to search: half of planted stars found at G {half}, brighter than G {SEARCH_FLOOR:g}; "
            f"a nova in M31 peaks near G {NOVA_PEAK[0]:g}")


MOST_RESIDUAL = 0.8     # pixels: a subtraction whose stars lined up worse than this is not searched
MOST_FADING = 0.5       # fading peaks on stars as a share of brightening ones, beyond which it is all leftovers
LEAST_ON_STARS = 5      # fewer fading peaks on stars than this is never taken for a misaligned subtraction


def misaligned(found):
    """Why a subtraction cannot be searched, or None. When tonight's stack
    and the reference do not line up, every star leaves a bright and a dark
    leftover: on 18 October 2026 M33 lined up only to 1.75 px, and 16
    leftovers went to the person's phone as candidates, beside 33 fading
    peaks, 9 of them on stars.

    The dark leftovers counted are those on the reference's stars
    (fading_on_stars), not every fading peak: counting them all stopped
    every M31 night from 17 October to 1 November 2026 (15, 56 and 63
    fading peaks), and none of those sat within a star's width of a star.
    They were the galaxy's own structure, rotated diffraction spikes and a
    corner reached by fewer frames, which fade as often as they brighten
    and say nothing about the alignment. A record from before that count
    was kept is judged on all its fading peaks, as it was."""
    if not found or "candidates" not in found:
        return None
    residual = found.get("alignment_residual_px")
    if residual is not None and residual > MOST_RESIDUAL:
        return (f"the subtraction did not line up: stars matched only to {residual:.2f} px (it needs under "
                f"{MOST_RESIDUAL:g}), so its {len(found['candidates'])} candidates are leftovers of stars; "
                "nothing reported")
    rising = len(found["candidates"])
    if "fading_on_stars" in found:
        fading, where = found["fading_on_stars"] or 0, " on stars"
    else:
        fading, where = found.get("fading_peaks") or 0, ""
    if fading >= LEAST_ON_STARS and fading > MOST_FADING * rising:
        return (f"the subtraction left as many dark leftovers{where} as bright ones ({fading} fading{where}, "
                f"{rising} brightening): it did not match tonight's stack to the reference; nothing reported")
    return None


def tonight(session, measured):
    """A way to measure any place in tonight's stack, for following up the
    candidates on file: (ra, dec) -> (mag, error, limit)."""
    from astropy.io import fits
    import depth
    import forced
    lum = depth.brightness(fits.getdata(session / "final.fits"))
    band = fits.getheader(session / "final.fits").get("FILTER") or None
    wcs = depth.plate(lum, session.parent.name)
    rng = np.random.default_rng(3)
    # The light above the reference, where there is one: the galaxy and the
    # faint stars under a candidate are not its light.
    above = forced.above_reference(lum, wcs, session.parent.name,
                                   lambda image: depth.plate(image, session.parent.name), band=band)
    if above is not None:
        lum = np.nan_to_num(above)

    def at(ra, dec):
        if above is None:
            # No reference in this camera and band: the light there is the
            # galaxy's too, and would count as the candidate seen again.
            return None, None, None
        x, y = (float(v) for v in wcs.world_to_pixel_values(ra, dec))
        if not (40 <= x < lum.shape[1] - 40 and 40 <= y < lum.shape[0] - 40):
            return None, None, None
        return forced.measure_at(lum, x, y, measured.get("fwhm_px", 4.0), measured["zeropoint"], rng)
    return at


def follow(name, night, vetted, measure, both_halves=True):
    """Add tonight's candidates to the field's book, and measure every open
    one in tonight's stack. Returns the open candidates as they now stand."""
    import candidates

    def tonight_too(book):
        candidates.add_night(book, night, vetted, both_halves)
        if any(k["open"] and not any(n["night"] == night for n in k["nights"]) for k in book["candidates"]):
            candidates.follow_up(book, night, measure(), None)
        return book
    book = candidates.change(name, tonight_too)
    return [{"id": k["id"], "ra": k["ra"], "dec": k["dec"], "seen_on": candidates.nights_seen(k),
             "forced_on": candidates.nights_forced(k), "of": candidates.nights_looked(k), "first": k.get("first"), "peak": candidates.k_peak(k),
             "tonight": next((n for n in k["nights"] if n["night"] == night), None)}
            for k in book["candidates"] if k["open"]]


def quiet(say):
    """Pass on a step's own lines indented, so the patrol's own stand out."""
    return lambda line: say("    " + str(line))


def summary(a):
    """The patrol's answer in a few lines."""
    import candidates
    lines = []
    d = a.get("depth", {})
    if "zeropoint" in d:
        half = d.get("completeness", {}).get("all", {}).get("mag_50")
        lines.append(f"Depth: half of planted stars found at G {half}; stars {d.get('fwhm_arcsec')}\", "
                     f"sky {d.get('sky_mag_per_arcsec2')} mag per square arcsecond.")
    diff = a.get("difference", {})
    if "candidates" in diff:
        lines.append(f"Subtracted from the reference: {len(diff['candidates'])} candidates above "
                     f"{diff.get('threshold', 5):g} sigma ({diff.get('fading_peaks')} fading peaks as a "
                     "yardstick for noise).")
    v = a.get("vet", {})
    if "candidates" in v:
        verdicts = {}
        for c in v["candidates"]:
            key = c["verdict"].split(":")[0].split(" (")[0]
            verdicts[key] = verdicts.get(key, 0) + 1
        for key, n in sorted(verdicts.items(), key=lambda kv: -kv[1]):
            lines.append(f"  {n} {key}")
        left = [c for c in v["candidates"] if c["verdict"].startswith("unexplained")]
        if left:
            lines.append(f"Unexplained: {len(left)}. Look at each before anything else; a real one is seen "
                         "again on another night.")
            for c in left:
                lines.append(f"  {c['score']:.1f} sigma at RA {c['ra']:.5f} Dec {c['dec']:+.5f}, about "
                             f"G {c.get('mag')}, both halves {c.get('halves')}")
                for clue in c.get("clues", []):
                    lines.append(f"    clue: {clue}")
        else:
            lines.append("Nothing unexplained: nothing new tonight that this rig could see.")
    for k in a.get("followed", []):
        t = k["tonight"] or {}
        what = ("seen again" if t.get("seen") and t.get("forced") else "found tonight" if t.get("seen")
                else f"not seen (fainter than G {t['limit']})" if t.get("limit") is not None
                else "not seen, and no limit there (off the stack's edge, or too little light to measure)" if t
                else "not measured")
        lines.append(f"On file: {k['id']}, {candidates.evidence_words(k)}; tonight {what}"
                     + ("  <- found on more than one night: look hard" if k["seen_on"] >= 2 else ""))
    for step in ("depth", "difference", "vet"):
        if isinstance(a.get(step), dict) and "refused" in a[step]:
            lines.append(f"Stopped at {step}: {a[step]['message']}")
    return lines


def cutouts(session, vetted, half=32):
    """For each unexplained candidate, a picture: the night, the reference
    and the difference side by side."""
    from astropy.io import fits
    from astropy.wcs import WCS
    from PIL import Image
    import depth
    import difference
    record = json.loads((session / "candidates.json").read_text(encoding="utf-8"))
    ref = depth.brightness(fits.getdata(record["reference"]))
    score = fits.getdata(session / "difference.fits")
    ref_wcs = WCS(fits.getheader(session / "difference.fits"))
    new = depth.brightness(fits.getdata(record["new"]))
    new_wcs = depth.plate(new, session.parent.name)
    laid, _, _ = difference.refine(difference.onto(np.where(new == 0, np.nan, new), new_wcs, ref.shape, ref_wcs), ref)
    made = []
    for n, c in enumerate(e for e in vetted["candidates"] if e["verdict"].startswith("unexplained")):
        x, y = c["x"], c["y"]
        panels = []
        for image, scale in ((laid, None), (ref, None), (score, (-6.0, 10.0))):
            cut = np.nan_to_num(image[max(y - half, 0):y + half, max(x - half, 0):x + half])
            lo, hi = scale or np.percentile(cut, [2, 99.8])
            panels.append(np.clip((cut - lo) / (hi - lo + 1e-9) * 255, 0, 255).astype(np.uint8))
        height = min(p.shape[0] for p in panels)
        gap = np.full((height, 4), 255, np.uint8)
        row = np.hstack([panels[0][:height], gap, panels[1][:height], gap, panels[2][:height]])
        path = session / f"patrol-{n + 1}.png"
        Image.fromarray(row).resize((row.shape[1] * 4, row.shape[0] * 4), Image.NEAREST).save(path)
        made.append(str(path))
    return made


# --- which fields, in what order ---------------------------------------------------

NOVA_PEAK = (17.5, 1.0)   # G: the middle and spread of M31 novae's peaks, for the completeness (estimated)
DEBT_DAYS = 10.0          # a field unwatched longer than this counts as this long
# Minutes a field costs beyond its capture: the GoTo, the plate solves that
# centre it and the camera starting. Measured on 4 November 2026 between
# panels: 1.2 to 2.2 minutes, 6 when a solve struggled; 2.5 so a plan has
# room to spare (the person: more frames than needed beats too few).
OVERHEAD = 2.5
FRAME_GAP_S = 5.6         # seconds between frames beyond the exposure: the median on 4 November 2026
# Camera stalls: on 4 November 2026 they cost panels 3, 5 and 6 2.4 to 3.0 of
# their 5.5 minutes, and M33 17.7 of its 77 (23%). A visit is planned with a
# quarter more for them and may run to half as much again to get its frames.
STALL_SHARE = 0.25
SHOOT_CAP = 1.5           # shoot.py may run this many times a field's minutes to make up stalled frames


MEASURED_LEAST = 20       # measurements a kept figure needs before it replaces the fixed one


def measured_costs(refresh=True):
    """Every night's measured costs as history.py last kept them, or None
    (then the fixed figures above are used). When there are none recent, a
    quiet `./ty history --keep` is started for next time: measuring takes
    about half a minute, which a patrol does not wait for."""
    import history
    found = history.kept()
    if found is None and refresh and not config.DEMO:
        try:
            jobs.launch("history-keep", [sys.executable, str(Path(__file__).with_name("history.py")), "--keep"],
                        kind="routine", why="the depth history, for the next patrol", cwd=ROOT)
        except (OSError, SystemExit):
            pass
    return found


def overhead(costs=None):
    """Minutes a field costs beyond its capture: the median measured gap
    between sessions (the GoTo, solves and camera start) when enough are
    kept, else OVERHEAD."""
    move = (costs or {}).get("move_s")
    return round(move["median"] / 60, 2) if move and move["n"] >= MEASURED_LEAST else OVERHEAD


def frame_gap(exposure, costs=None):
    """Seconds between frames beyond the exposure: the median measured for
    this exposure when enough are kept, else FRAME_GAP_S."""
    gap = (costs or {}).get("frame_gap_s_by_exposure", {}).get(f"{exposure:g}")
    return gap["median"] if gap and gap["n"] >= MEASURED_LEAST else FRAME_GAP_S


def step_stopped():
    """Whether the schedule has asked the step running this patrol to stop
    (schedule.py next or defer), so no further panel is started."""
    step_id = os.environ.get("TY_STEP_ID")
    if not step_id:
        return False
    try:
        import schedule
        return any(x.get("id") == step_id and x.get("stop_asked") for x in schedule.load().get("steps", []))
    except Exception:
        return False


def step_extended():
    """Seconds the schedule step running this patrol (TY_STEP_ID) has been
    extended by since it began (less if shortened); 0 outside a schedule."""
    step_id = os.environ.get("TY_STEP_ID")
    if not step_id:
        return 0.0
    try:
        import schedule
        found = next((x for x in schedule.load().get("steps", []) if x.get("id") == step_id), {})
        return float(found.get("extended_s", 0))
    except Exception:
        return 0.0


def visit_minutes(minutes, costs=None):
    """What one field is planned to cost, as every plan and budget counts it:
    its frames, a quarter more for camera stalls, and the GoTo before it
    (measured, given the kept `costs`)."""
    return minutes * (1 + STALL_SHARE) + overhead(costs)


# The patrol's choices as it runs, as functions of the clock: patrol.run
# keeps to them, and nightreplay.py replays a night with the same ones
# rather than a copy (the Phase 5 audit, 4 November 2026).

def frames_for(minutes, exposure, costs=None):
    """The frames a field's minutes give at the camera's real pace (measured,
    given the kept `costs`)."""
    return max(1, round(60 * minutes / (exposure + frame_gap(exposure, costs))))


def second_look_frames(minutes, exposure):
    """A second look's frames: its minutes over the exposure alone; its time
    is capped apart (SHOOT_CAP times its minutes) so it cannot run on into
    the next step."""
    # Never fewer than the search needs: at 16 s ten minutes gave 38, at
    # 180 s it would give 3, and vet.py searches nothing under HALVES_FROM.
    import vet
    return max(vet.HALVES_FROM, round(60 * minutes / exposure))


STARTING = 0.5          # minutes of the budget gone in getting ready, before the first field is asked whether it fits


def field_minutes(minutes, budget, costs=None):
    """One field's minutes, shortened so its visit fits the step's budget, its cost counted as visit_minutes counts it: by the
    fixed overhead here and the measured one there, every field shortened to its step was then not started (16 December 2026)."""
    return min(minutes, max((budget - STARTING - overhead(costs)) / (1 + STALL_SHARE), 1.0)) if budget else minutes


def room(deadline, now, minutes):
    """Whether `minutes` still fit before the budget's end (None: no budget)."""
    return deadline is None or (deadline - now) / 60 >= minutes


def shoot_minutes(minutes, deadline, now):
    """shoot.py's --minutes: making up stalled frames never runs past the budget."""
    return minutes if deadline is None else max(1.0, min(minutes, (deadline - now) / 60))


def within_time(cmd, deadline, now):
    """A shoot.py command with its --minutes held to the time left."""
    at = cmd.index("--minutes") + 1
    return [*cmd[:at], f"{shoot_minutes(float(cmd[at]), deadline, now):.1f}", *cmd[at + 1:]]


def place_of(text):
    """--colour-at's "RA,DEC" in degrees, or a refusal."""
    try:
        place = tuple(float(v) for v in text.split(","))
        if len(place) != 2 or not (0 <= place[0] < 360 and -90 <= place[1] <= 90):
            raise ValueError
    except ValueError:
        raise interface.Refusal("INVALID_REQUEST", "--colour-at wants RA,DEC in degrees.") from None
    return place


def second_look_put_off(waiting, room_left, enabled=True, budget=None, weighed=(True, None)):
    """Why a second look at a field with something unexplained is not taken
    now, or None to take it: the plan's next step is due, too little of the
    budget is left, second looks are off tonight, or (with [plan] dispatch
    on) the candidates' weighing says no: follow_up()'s (go?, why)."""
    if waiting:
        return f"the plan's next step ({waiting}) is due; it goes first on the next clear night"
    if not room_left:
        return f"too little of the step's {budget:g} minutes left for it; it goes first on the next clear night"
    if not enabled:
        return "second looks are off tonight; it goes first on the next clear night"
    if not weighed[0]:
        return weighed[1]
    return None


KNOWN_FRESH = 86400       # seconds the list of known novae is kept before it is fetched again


def fields(p, keep=True):
    """The fields a programme covers: its target, or its mosaic's panels,
    planned (as ./ty mosaic would) and kept if none is yet."""
    if not p.get("mosaic"):
        return [p["target"]]
    import mosaic
    import mount
    target = mount.find_target(p["mosaic"])
    kept = mosaic.load(target["id"])
    if kept is None:
        columns, rows = (int(v) for v in str(p.get("grid", "4x2")).lower().split("x"))
        kept = mosaic.plan(target, columns, rows)
        if keep:
            mosaic.folder().mkdir(parents=True, exist_ok=True)
            records.write(mosaic.path(target["id"]), kept)
    return [panel["id"] for panel in kept["panels"]]


def known_novae(ra, dec, within=2.0):
    """Where novae have been reported near a field, this year and last
    (the Rochester lists, kept for a day), as (ra, dec) rows; None when that
    is not known (the lists not fetched, and none kept)."""
    import vet
    cache = config.DATA / "cache" / "known-novae.json"

    def last_kept():
        try:
            kept = [[float(a), float(d)] for a, d in json.loads(cache.read_text(encoding="utf-8"))]
            # A place off the sky, or not a number, is a damaged list.
            return kept if all(0 <= a < 360 and -90 <= d <= 90 for a, d in kept) else None
        except (OSError, ValueError, TypeError):      # none kept, or damaged: fetched again
            return None
    rows = None
    if cache.exists() and time.time() - cache.stat().st_mtime < KNOWN_FRESH:
        rows = last_kept()
    if rows is None:
        year = time.gmtime().tm_year
        try:
            rows = [[r["ra"], r["dec"]] for r in vet.reported((year - 1, year))]
        except (Exception, interface.Refusal) as problem:     # a Refusal is a SystemExit
            # The lists not fetched never stop a patrol: the last ones kept, if any.
            rows = last_kept()
            print(f"  (the reported novae could not be fetched: {problem}; "
                  + ("the last list kept is used)" if rows is not None else "which are reported is not known, so the order "
                     "goes without them)"), flush=True)
            if rows is None:
                return None
        else:
            if rows:
                cache.parent.mkdir(parents=True, exist_ok=True)
                records.write(cache, rows, indent=None)
    return [(a, d) for a, d in rows if vet.separation(ra, dec, a, d) <= within * 3600]


def completeness(depth50, peak=NOVA_PEAK):
    """The share of novae whose peak is brighter than a stack's half-found
    magnitude (estimated, from a typical spread of peaks)."""
    mean, spread = peak
    return 0.5 * (1 + math.erf((depth50 - mean) / (spread * math.sqrt(2))))


def priorities(p, names, known, expected, last_seen, now=None):
    """Each field's priority, highest first: the novae reported in it (plus
    one, so an empty field is not ruled out), the share of novae it should
    catch at its expected depth, and the days since it was last watched,
    over the minutes it costs. `expected` and `last_seen` are functions of
    a field's name: its expected half-found magnitude, and when (seconds)
    it was last imaged, or None."""
    import mosaic
    import mount
    now = now or time.time()
    width, height = mosaic.field()
    reach = math.sqrt(width * height / math.pi) * 3600       # a circle of the frame's area, arcsec
    import vet
    rows = []
    for name in names:
        t = mount.find_target(name)
        inside = None if known is None else sum(1 for a, d in known if vet.separation(t["ra"], t["dec"], a, d) <= reach)
        depth50 = expected(name)
        share = completeness(depth50)
        seen = last_seen(name)
        days = DEBT_DAYS if seen is None else min(DEBT_DAYS, max(0.0, (now - seen) / 86400))
        minutes = visit_minutes(p["minutes"])
        rows.append({"field": name, "novae_reported": inside, "expected_mag_50": round(depth50, 2),
                     "share_of_novae": round(share, 3), "days_unwatched": round(days, 1),
                     "minutes": minutes, "priority": round(((inside or 0) + 1) * share * days / minutes, 4),
                     "kinds": {"novae_reported": "not known" if inside is None else "reported", "expected_mag_50": "inferred",
                               "share_of_novae": "estimated", "days_unwatched": "measured"}})
        rows[-1]["second_look_owed"] = second_look_owed(name)
    # A field whose second look was put off (no time left, or the next step
    # due) goes first, whatever its priority, so the candidate keeps its turn.
    return sorted(rows, key=lambda r: (not r["second_look_owed"], -r["priority"]))


def second_look_owed(name):
    """How many open candidates in a field were seen on one night only and
    never measured again: each is owed a second look."""
    import candidates
    try:
        book = candidates.load(name)
    except Exception:          # no book yet: nothing owed
        return 0
    return sum(1 for k in book.get("candidates", []) if k.get("open") and len(k.get("nights", [])) == 1)


def fit(rows, minutes_left):
    """The fields that fit in the night, highest priority first."""
    chosen, used = [], 0.0
    for r in rows:
        if minutes_left is None or used + r["minutes"] <= minutes_left:
            chosen.append(r)
            used += r["minutes"]
    return chosen


def night_left(p, site, when=None, longest=480):
    """Minutes until dawn or the mount's limit ends imaging the programme's
    target, up to `longest`; None if unknown."""
    import shoot
    from astropy import units as u
    from astropy.time import Time
    start = when or Time.now()
    for minute in range(10, longest + 10, 10):
        if shoot.night_over(p.get("mosaic") or p["target"], site, start + minute * u.min):
            return minute - 10
    return longest


def expected_depth(p):
    """A function: a field's expected half-found magnitude in the
    programme's minutes, from its own last measured stack, else the
    object's, through the depth model; the programme's guess if neither."""
    import depth
    try:
        model, _ = depth.fit(depth.measurements())
    except interface.Refusal:
        model = None

    def last_of(name):
        found = None
        for record in sorted((config.DATA / "frames" / name).glob("*/depth.json"), key=lambda r: r.stat().st_mtime):
            r = json.loads(record.read_text(encoding="utf-8"))
            if r.get("fwhm_arcsec") and r.get("sky_mag_per_arcsec2"):
                found = r
        return found

    def expected(name):
        base = name.rsplit("-P", 1)[0] if "-P" in name else name
        last = last_of(name) or last_of(base)
        if model and last:
            return depth.predict(model, last["fwhm_arcsec"], last["sky_mag_per_arcsec2"], 60 * p["minutes"])
        return 17.0
    return expected


def last_watched(name):
    """When a field was last imaged (seconds), from its newest session, or None."""
    import restack
    sessions = restack.all_sessions(name)
    return sessions[-1].stat().st_mtime if sessions else None


CHARACTERISE = (("R", 16, 5.0), ("Ha", 60, 10.0))   # filter, seconds a frame, minutes
COLOUR_AT = (("B", 16, 5.0), ("R", 16, 5.0))        # a known transient's colour, night by night


def band_reach(band, seconds):
    """How faint `seconds` of exposure in `band` should reach: the newest
    measured stack in that band (half of planted stars found), scaled by
    the square root of the time. Its sky may differ from tonight's; None
    until the band has a measured stack."""
    from astropy.io import fits
    kept = sorted(config.DATA.glob("frames/*/*/depth.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in kept:
        final = path.parent / "final.fits"
        if not final.exists() or fits.getheader(final).get("FILTER") != band:
            continue
        record = json.loads(path.read_text(encoding="utf-8"))
        half, measured = record.get("completeness", {}).get("all", {}).get("mag_50"), record.get("exposure_s")
        if half and measured:
            return round(half + 1.25 * math.log10(seconds / measured), 2)
    return None


def characterise(name, wanted, dry_run=False, say=print, run_command=None, bands=CHARACTERISE, place=None):
    """A candidate already found in L, measured in R and Ha for its evidence.
    It adds nothing to the candidate's book: a detection here is never a
    second night or a confirmation, and R holds Ha's light as well, so the
    two are not a line strength until throughput and continuum are modelled."""
    import candidates
    import forced
    import mount
    if place:          # a known object at a place (a reported supernova), not a candidate of ours
        wanted = f"{place[0]:.5f}{place[1]:+.5f}"
        chosen = [{"id": wanted, "ra": place[0], "dec": place[1]}]
    else:
        book = candidates.load(name)
        chosen = [candidates.find(book, one.strip()) for one in wanted.split(",")]   # one set of frames serves them all
    extra = ["--dry-run"] if dry_run else []
    run_command = run_command or carry
    # Before anything moves: frames without matched masters could not be measured.
    import stacking
    settings = config.hardware()
    gaps = []
    for band, exposure, _ in bands:
        cards = {"INSTRUME": config.camera_name(), "EXPTIME": exposure, "GAIN": instrument.PATROL_GAIN, "FILTER": band,
                 "OFFSET": settings["camera"].get("offset"), "READSPD": settings["camera"].get("readout_speed"),
                 "SET-TEMP": settings["camera"].get("tec_target"), "XBINNING": 1, "TELESCOP": settings["train"]["name"]}
        missing = stacking.Calibration(exposure, instrument.PATROL_GAIN, cards).missing
        if missing:
            gaps.append(f"{band} at {exposure:g} s: {'; '.join(missing)}")
    if gaps:
        raise interface.Refusal("INVALID_REQUEST", "Not calibrated for this follow-up: " + " | ".join(gaps))
    reach = {band: band_reach(band, minutes * 60) for band, _, minutes in bands}
    for k in chosen:
        seen = [n["mag"] for n in k.get("nights", []) if n.get("seen") and n.get("mag") is not None]
        for band, limit in reach.items():
            if seen and limit is not None and limit < seen[-1]:
                say(f"  {k['id']}: last seen at {seen[-1]:.2f}; {band} should reach about {limit:.2f} on its own scale "
                    "in this time (a rough guide): a miss would say nothing")

    def step(script, *words, optional=False):
        done = run_command([sys.executable, str(config.SRC / script), *words])
        if done.returncode and not optional:
            raise interface.Refusal("INVALID_REQUEST", f"{script} stopped (exit {done.returncode}).")
        return not done.returncode

    if not dry_run:
        mount.claim(f"patrol.py --characterise {wanted}")
    sessions = {}
    try:
        for band, exposure, minutes in bands:      # each shoot.py goes there itself, and solves
            began = time.time()
            step("shoot.py", name, "--filter", band, "--frames", str(math.ceil(minutes * 60 / exposure)),
                 "--minutes", f"{minutes * SHOOT_CAP:g}", "--exposure", str(exposure), "--gain", str(instrument.PATROL_GAIN),
                 "--no-restack", *extra)
            if dry_run:
                continue
            session = newest_session(name, began)
            if session is None:
                say(f"  no {band} frames kept")
                continue
            sessions[band] = session
    finally:
        if not dry_run:
            mount.release()
    if dry_run:
        return {"dry_run": True, "object": name}
    # The telescope is free from here: stacking and measuring move nothing.
    import restack
    for band, session in sessions.items():
        if not (session / "final.fits").is_file():
            restack.run(session, say=say)
        if not step("depth.py", str(session), "--plant", optional=True):
            say(f"  {band}: its depth could not be measured, so it has no magnitude")
    sessions = {band: session.name for band, session in sessions.items()}
    tonight = set(sessions.values())
    answers = []
    for k in chosen:
        # Its own detections beside tonight's, so the packet shows L with R and Ha.
        found = {n.get("night") for n in k.get("nights", []) if n.get("seen")}
        rows = [r for r in forced.history(name, k["ra"], k["dec"], say) if r["session"] in tonight | found]
        answer = {"object": name, "candidate": k["id"], "ra": k["ra"], "dec": k["dec"], "sessions": sessions,
                  "measurements": rows, "expected_reach": reach, "confirms": False, "kind": "measured",
                  "note": "Instrumental, each in its own band. Not a confirmation or a line strength."}
        records.write(config.DATA / "frames" / stacking.folder_name(name) / f"characterise-{k['id']}.json",
                      answer, stamp=True)
        answers.append(answer)
    return answers[0] if len(answers) == 1 else {"object": name, "candidates": answers, "confirms": False,
                                                 "kind": "measured"}


def run(args, say=print):
    if getattr(args, "characterise", None):
        return characterise(args.programme, args.characterise, args.dry_run, say)
    if getattr(args, "colour_at", None):
        return characterise(args.programme, None, args.dry_run, say, bands=COLOUR_AT, place=place_of(args.colour_at))
    if getattr(args, "sweep", False):
        return sweep(args.all_history, say=say, dry_run=args.dry_run)
    if args.analyse:
        session = Path(args.analyse)
        if not (session / "final.fits").is_file() and any(session.glob("light-*.fits")):
            # A patrol run with --release leaves its picture to be made here.
            import restack
            restack.run(session, say=say)
        result = analyse(args.analyse, say)
        # A panel's first night becomes its reference whichever way it was
        # imaged: through the patrol or by shoot.py alone (18 October 2026,
        # panel 8 imaged directly was left with nothing to search against).
        first_reference(session.parent.name, session, say)
        keep_outcome(session, say)
        return result
    p = programme(args.programme)
    if args.minutes:
        p["minutes"] = args.minutes
    names = fields(p)
    # The time the whole patrol has (the schedule's step): a mosaic takes the
    # panels that fit in it, one field is shortened to it. On 4 November 2026
    # the panels' step had 45 minutes, the patrol did not know, and the
    # supernova after it lost an hour.
    budget = getattr(args, "budget", None)
    if len(names) == 1:
        p["minutes"] = field_minutes(p["minutes"], budget, measured_costs())
    order = None
    if len(names) > 1:
        import mount
        centre = mount.find_target(p["mosaic"])
        rows = priorities(p, names, known_novae(centre["ra"], centre["dec"]), expected_depth(p), last_watched)
        try:
            left = night_left(p, config.load()["site"])
        except (SystemExit, KeyError, OSError):
            left = None
        if budget:
            left = budget if left is None else min(left, budget)
        order = fit(rows, left)
        p = dict(p, target=order[0]["field"] if order else names[0])
    items = readiness(p)
    what = (f"{len(order)} of {len(names)} panels of {p['mosaic']}, {p['minutes']:g} minutes each" if order is not None
            else f"{p['target']}, {p['minutes']:g} minutes")
    say(f"Patrol {p['name']}: {what}, {p['exposure']} s frames at gain {p['gain']}")
    for item in items:
        say(f"  {'ok ' if item['ok'] else 'NO '} {item['what']}: {item['detail']}")
    if order is not None:
        say(f"  order, by novae reported x share caught x days unwatched / minutes ({left} minutes of night left):")
        for r in order:
            say(f"    {r['field']:<8} priority {r['priority']:.3f}: {'not known how many' if r['novae_reported'] is None else r['novae_reported']} novae reported, "
                f"catch {100 * r['share_of_novae']:.0f}% at G {r['expected_mag_50']}, {r['days_unwatched']} days unwatched")
    chosen = [r["field"] for r in order] if order is not None else [p["target"]]
    plans = {name: steps(dict(p, target=name), dry_run=args.dry_run) for name in chosen}
    for name in chosen[:1]:
        for cmd in plans[name]:
            say("  then: " + " ".join(Path(c).name if c.endswith(".py") else c for c in cmd[1:])
                + ("   (and the same for each panel)" if len(chosen) > 1 and cmd is plans[name][-1] else ""))
    say("  then: depth.py --plant, difference.py against the reference, vet.py, and the answer")
    answer = {"programme": p, "readiness": items, "steps": [" ".join(c[1:]) for name in chosen for c in plans[name]]}
    if order is not None:
        answer["order"] = order
    # For a person to confirm (the console's plan): what moves first, and where to.
    # In daylight no panel fits what is left of the night, and nothing would move.
    answer.update(would_move=bool(chosen), target=chosen[0] if chosen else None,
                  goto=first_goto(chosen[0]) if chosen else None)
    if args.plan:
        return answer
    stopping = [i for i in items if i["stops"]]
    if any(i["what"] == "motion lock" for i in stopping):
        raise interface.Refusal("MOTION_LOCKED", "The motion lock is in place: nothing will move. "
                                + next(i["detail"] for i in stopping if i["what"] == "motion lock"))
    if stopping:
        raise interface.Refusal("INVALID_REQUEST", "Not now: " + "; ".join(i["detail"] for i in stopping))
    if not args.dry_run:
        # The patrol holds the mount from its first GoTo to its end, and its
        # mount.py and shoot.py inherit it: another command's move cannot
        # slip in between them.
        import mount
        mount.claim("patrol.py " + " ".join(chosen))
    answer["fields"] = []
    # A mosaic's panels are finished (the final picture, then the search) in
    # the background while the mount goes on to the next: on 18 October 2026
    # each panel kept the mount waiting about a minute and a half for them.
    # A second look at a panel with something unexplained then comes once the
    # panels are done, with a GoTo back to it.
    behind = len(chosen) > 1 and not args.dry_run
    finishing, pool = [], None      # (field, session, its Future)
    begun = []                      # the jobs making pictures after the patrol has let the telescope go
    if behind:
        from concurrent.futures import ThreadPoolExecutor
        pool = ThreadPoolExecutor(max_workers=1)

    def finish_panel(name, session):
        if behind:
            import restack
            restack.run(session, say=lambda *_: None)
        result = analyse(session, say, both_halves=p.get("both_halves", True))
        made = first_reference(name, session, say)
        keep_outcome(session, say)
        return {"field": name, "analysis": result, "reference_made": made}

    # The budget is kept as it runs, not only when the panels are chosen: a
    # slow GoTo, a plate solve or a camera stall make a panel cost more than
    # its estimate, and the step after this one keeps its time (4 November
    # 2026: the supernova got 27 minutes of its 90).
    deadline = clock() + 60 * budget if budget else None

    def room_for(minutes):
        # The agent may have extended or shortened the step since it began
        # (schedule.py extend): its panels follow (5 December 2026).
        if step_stopped():
            return False      # schedule.py next or defer: no further panel
        return room(deadline + step_extended() if deadline else deadline, clock(), minutes)

    kept_costs = measured_costs()
    visit = visit_minutes(p["minutes"], kept_costs)   # shoot.py's cap, and the GoTo before it
    look = visit_minutes(CONFIRM_MINUTES, kept_costs)  # a second look, with the GoTo back
    for number, name in enumerate(chosen, 1):
        if not args.dry_run and not room_for(visit):
            left = max(0.0, (deadline - clock()) / 60)
            say(f"== {name}: not started, {left:.0f} of the step's {budget:g} minutes left and a panel takes "
                f"about {visit:.0f}")
            answer["fields"].append({"field": name, "stopped": "no time left in the step's budget"})
            continue
        say(f"== {name}")
        # "Patrol M31 panels: panel 1 of 8, M31-P6", with shoot.py's
        # "Imaging M31-P6: 0 of 19 frames of 16 s" under it.
        activity.set_("Patrol", f"panel {number} of {len(chosen)}, {name}" if len(chosen) > 1 else name,
                      heading=heading(p))
        began = time.time()
        stopped = None
        for cmd in plans[name]:
            if (behind or getattr(args, "release", False)) and Path(cmd[1]).name == "shoot.py":
                cmd = [*cmd, "--no-restack"]       # the final picture is made in the background
            if deadline is not None and Path(cmd[1]).name == "shoot.py" and "--minutes" in cmd:
                # Making up stalled frames never runs past the step's budget.
                cmd = within_time(cmd, deadline, clock())
            say("$ " + " ".join(Path(c).name if c.endswith(".py") else c for c in cmd[1:]))
            # Through sys.stdout as it stands: with --json that is stderr, and
            # the commands' own lines must not land in the middle of the answer.
            # TY_PATROL: shoot.py leaves the search to the patrol, which does it next.
            done = carry(cmd)
            if done.returncode != 0:
                stopped = f"{Path(cmd[1]).name} stopped (exit {done.returncode})"
                break
        if stopped:
            if len(chosen) == 1:
                raise interface.Refusal("INVALID_REQUEST", stopped + "; the patrol stops with it.")
            say(f"  {stopped}; on to the next panel")
            answer["fields"].append({"field": name, "stopped": stopped})
            continue
        if args.dry_run:
            continue
        session = newest_session(name, began)
        if session is None:
            answer["fields"].append({"field": name, "stopped": "no frames kept"})
            continue
        if behind:
            say(f"  {name}: its picture and search go on in the background; on to the next panel")
            finishing.append((name, session, pool.submit(finish_panel, name, session)))
            continue
        if getattr(args, "release", False):
            # The telescope is let go as soon as the frames are in: the picture and
            # the search are made in the background and anything unexplained is
            # said there, as ever; its second look is a step of its own (1 November
            # 2026: the search held the telescope while the next target waited).
            answer["fields"].append({"field": name, "searching": finish_later(session, say, begun)})
            continue
        entry = finish_panel(name, session)
        if unexplained(entry["analysis"]):
            # The telescope is still on the field: no GoTo back to allow for.
            weighed = follow_up(name, entry["analysis"])
            # The next step asked, as the mosaic's panels ask it (due_step).
            why = second_look_put_off(due_step(), room_for(CONFIRM_MINUTES * (1 + STALL_SHARE)), budget=budget,
                                      weighed=weighed)
            began_look = time.time()
            left = (deadline - clock()) / 60 if deadline else None
            entry["second_look"] = {"stopped": why} if why else second_look(p, name, say, most_minutes=left)
            if not why:
                spent(weighed, time.time() - began_look)
            second_look_said(name, entry["analysis"], entry["second_look"], say)
        answer["fields"].append(entry)
    if behind:
        activity.set_("Patrol", "the last panels' pictures and searches", heading=heading(p))
        # No second look could follow: the panels not yet begun are finished
        # by a job of their own, and the telescope is not held for them.
        if second_look_put_off(due_step(), room_for(look), live.get("patrol.second_looks"), budget) and not config.DEMO:
            for name, session, done in list(finishing):
                if done.cancel():
                    finishing.remove((name, session, done))
                    answer["fields"].append({"field": name, "searching": finish_later(session, say, begun)})
        pool.shutdown(wait=True)
        for _, _, done in finishing:
            try:
                entry = done.result()
            except (Exception, interface.Refusal) as problem:     # one panel's search failing is not the night's
                say(f"  a panel's search failed: {problem}")
                continue
            if not unexplained(entry["analysis"]):
                answer["fields"].append(entry)
                continue
            weighed = follow_up(entry["field"], entry["analysis"])
            why = second_look_put_off(due_step(), room_for(look), live.get("patrol.second_looks"), budget,
                                      weighed=weighed)
            if why:
                second_look_said(entry["field"], entry["analysis"], {"stopped": why}, say)
            else:
                say(f"== back to {entry['field']} for a second look")
                began_look = time.time()
                left = (deadline - clock()) / 60 if deadline else None
                entry["second_look"] = second_look(p, entry["field"], say, most_minutes=left)
                spent(weighed, time.time() - began_look)
                second_look_said(entry["field"], entry["analysis"], entry["second_look"], say)
            answer["fields"].append(entry)
    if answer["fields"] and not args.dry_run and not config.DEMO:
        # The patrol's frames are a picture of the galaxy too: every night's as one, growing with this night's
        # (M33, one field, was left out until 20 December 2026).
        import stitch
        whole = p["mosaic"] if order is not None else p["target"].rsplit("-P", 1)[0]
        # After the pictures left to the background, or this night's would be missing from it.
        say(f"Joining every night's {whole} into one picture, in the background: job {stitch.later(whole, begun)}")
    if len(chosen) == 1 and answer["fields"] and "analysis" in answer["fields"][0]:
        answer["analysis"] = answer["fields"][0]["analysis"]
    return answer


def heading(p):
    """The programme as the status page names it: m31-panels as "M31 panels"."""
    words = str(p.get("name", "")).replace("-", " ").replace("_", " ").split()
    return " ".join(w.upper() if w[:1] in "mM" and w[1:].isdigit() else w for w in words)


def first_goto(name):
    """mount.py's plan for the first GoTo, or why it is refused; None
    without a site."""
    import mount
    try:
        site = config.load()["site"]
    except (SystemExit, KeyError, OSError):
        return None
    try:
        plan = mount.plan_goto(name, site)
        plan.pop("side_note", None)
        return plan
    except interface.Refusal as refused:
        return {"would_move": False, "error": refused.as_error()}


def keep_outcome(session, say=print):
    """What the session got (outcome.py), kept beside it once its search is
    done, and said in one line. A help: a failure here never fails the search."""
    try:
        import outcome
        record = outcome.keep(session)
        say("  " + outcome.words(record)[1].strip())
        import schedule
        schedule.reconcile(session, say)
    except Exception as problem:      # the outcome is a report; the search stands without it
        say(f"  outcome not kept: {problem.__class__.__name__}: {problem}")


def due_step():
    """The schedule's next step, when the step this patrol runs as has used
    its time (schedule.due); None outside a schedule or if it cannot say."""
    try:
        import schedule
        return schedule.due()
    except Exception:       # a patrol run by hand, or no schedule: nothing waits
        return None


def first_reference(name, session, say=print):
    """A panel's first night becomes its own reference, once measured."""
    import reference
    # A reference in the stack's own band: an R night does not wait on L's.
    if reference.newest(name, reference.stack_band(session / "final.fits")) is not None \
            or not (session / "depth.json").exists():
        return None
    try:
        made = reference.make(name, str(session / "final.fits"))
    except interface.Refusal as held:
        say(f"  {name} has no reference of its own, and tonight's stack will not become one: {held.message}")
        return None
    say(f"  {name} had no reference of its own: tonight's stack is now v{made['version']}")
    return made["file"]


SWEEP_DAYS = 3      # --sweep without --all-history: sessions this recent


def searchable(session):
    """Whether a session can be searched for anything new: it has a final
    stack, its field has a reference it was not made from, and it has not
    been searched already."""
    import reference
    session = Path(session)
    if not (session / "final.fits").is_file():
        return False
    if (session / "patrol.json").exists():
        # Searched already, unless a step was stopped by something that
        # passes (a catalogue or the network down, a step that failed): only
        # a verdict on the data itself (too shallow, a skewed subtraction,
        # INVALID_REQUEST) keeps it from being searched again.
        try:
            answer = json.loads((session / "patrol.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return False
        passing = [s for s in ("depth", "difference", "vet") if isinstance(answer.get(s), dict)
                   and answer[s].get("refused") not in (None, "INVALID_REQUEST")]
        if not passing:
            return False
    # In the stack's own band: a B or R look at Tabby is not searched against L.
    band = reference.stack_band(session / "final.fits")
    ref, owner = reference.for_field(session.parent.name, band)
    if ref is None or (reference.newest(session.parent.name, band) is None and is_panel(session.parent.name)):
        # A mosaic panel with no reference of its own: searched all the same,
        # so its depth is measured and its first good night becomes its reference.
        return is_panel(session.parent.name)
    return session.resolve() not in reference.sessions_used(owner, band)


def is_panel(field):
    """Whether a field is a mosaic panel (M31-P4)."""
    import re
    return re.match(r".+-P\d+$", field) is not None


def background(name, session, niceness):
    """patrol.py --analyse SESSION as a job of its own (./ty jobs), at low
    priority, its lines in the session's patrol.log as before. Returns the job's ID."""
    command = [sys.executable, str(config.SRC / "patrol.py"), "--analyse", str(session)]
    if os.name != "nt":
        command = ["nice", "-n", str(niceness), *command]
    return jobs.launch(name, command, why="the search of a session just taken", cwd=ROOT, log=session / "patrol.log")


def finish_later(session, say=print, begun=None):
    """The final picture and the search of a session just taken, in the
    background at low priority (patrol.py --analyse, which makes the picture
    first): the patrol returns and the telescope goes on to its next target.
    Its lines in the session's patrol.log; its job's ID added to `begun`, for
    what must wait for the picture."""
    session = Path(session)
    job_id = background(f"finish-{session.parent.name}", session, 10)
    if begun is not None:
        begun.append(job_id)
    say(f"{session.parent.name}: the picture and the search go on in the background, the telescope is free: "
        f"{session / 'patrol.log'}")
    return str(session / "patrol.log")


def search_later(session, say=print, start=None):
    """Search a session just stacked, in the background at low priority so
    the next target is not kept waiting: patrol.py --analyse, its lines in
    the session's patrol.log. Not for a session the
    patrol itself is imaging (it searches its own)."""
    session = Path(session)
    if os.environ.get("TY_PATROL") or not searchable(session):
        return None
    background(f"search-{session.parent.name}", session, 19)
    say(f"Searching {session.parent.name} {session.name} for anything new, in the background: "
        f"{session / 'patrol.log'}")
    return str(session / "patrol.log")


def taken(session):
    """When a session was taken, from its folder's name (20261014-021118)."""
    try:
        return datetime.datetime.strptime(session.name[:15], "%Y%m%d-%H%M%S")
    except ValueError:
        return None


def sweep(all_history=False, days=SWEEP_DAYS, say=print, search=None, now=None, dry_run=False):
    """Search every session not yet searched: the last `days`, or all. A dry
    run only lists them: a search files candidates and sends alerts (19
    October 2026, a dry run searched seven sessions and messaged the phone)."""
    search = search or (lambda session: analyse(session, say, alerting=not all_history))   # old nights: no alerts
    now = now or datetime.datetime.now()
    found = []
    for session in sorted((config.DATA / "frames").glob("*/*")):
        when = taken(session)
        if not session.is_dir() or when is None or not searchable(session):
            continue
        if not all_history and now - when > datetime.timedelta(days=days):
            continue
        found.append(session)
    say(f"{len(found)} session{'s' if len(found) != 1 else ''} to search"
        f"{'' if all_history else f' from the last {days:g} days'}")
    if dry_run:
        for session in found:
            say(f"would search {session.parent.name} {session.name}")
        return {"sweep": "all" if all_history else f"{days:g} days", "dry_run": True,
                "would_search": [str(session) for session in found]}
    searched = []
    for session in found:
        say(f"== {session.parent.name} {session.name}")
        try:
            result = search(session)
        except (Exception, interface.Refusal) as problem:       # one session's fault must not stop the rest
            say(f"  stopped: {problem.__class__.__name__}: {problem}")
            result = {"summary": [f"stopped: {problem.__class__.__name__}: {problem}"]}
        searched.append({"session": str(session), "summary": (result or {}).get("summary")})
    return {"sweep": "all" if all_history else f"{days:g} days", "searched": searched}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("programme", nargs="?", help="a programme in programmes/ (m31-novae), or a target name")
    ap.add_argument("--plan", action="store_true", help="readiness and what it would do; moves nothing")
    ap.add_argument("--minutes", type=float, help="how long to image each field (default: the programme's)")
    ap.add_argument("--budget", type=float,
                    help="minutes the whole patrol has (the schedule gives its step's): the panels that fit")
    ap.add_argument("--analyse", metavar="SESSION", help="only look for anything new in a session already taken")
    ap.add_argument("--release", action="store_true",
                    help="let the telescope go once the frames are in (the default): the picture and the search are "
                         "made in the background, and a second look is a step of its own")
    ap.add_argument("--wait", action="store_true",
                    help="hold the telescope for the search instead, and take a second look at once if anything "
                         "is unexplained")
    ap.add_argument("--sweep", action="store_true", help=f"search every session of the last {SWEEP_DAYS} days "
                    "not yet searched")
    ap.add_argument("--all-history", action="store_true", help="with --sweep: every session kept")
    ap.add_argument("--characterise", metavar="CANDIDATE[,CANDIDATE]",
                    help="with a field: measure those candidates in R and Ha, as evidence only (moves the mount)")
    ap.add_argument("--colour-at", metavar="RA,DEC",
                    help="with a target: a known object at that place (degrees) in B and R; "
                         "colour alone never names a supernova's type (moves the mount)")
    ap.add_argument("--dry-run", action="store_true", help="every step as it would be run; nothing moved or taken")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    # Released unless asked to wait: on 1 November 2026 the schedule sat seven
    # minutes while a search held the telescope it did not need.
    args.release = not args.wait
    if not args.programme and not args.analyse and not args.sweep:
        ap.error("name a programme, or --analyse SESSION, or --sweep")
    if args.all_history and not args.sweep:
        ap.error("--all-history goes with --sweep")
    def work():
        if args.plan or args.dry_run:
            return run(args)
        name = "patrol-" + (args.programme or ("sweep" if args.sweep else Path(args.analyse).parent.name))
        with activity.job(name):
            return run(args)
    interface.main("patrol", work, args.json)


if __name__ == "__main__":
    main()
