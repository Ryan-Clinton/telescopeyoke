"""`ty situation`: the observatory in one short view, for the agent's
reviews (docs/autonomy-spec.md, step 1). Read only: assembled from the
records that exist (the objective, the jobs, the schedule, the sky looks),
never a store of its own.

It leads with what needs deciding: the open objective's events (review
due, clear sky unused, cloud with the fallback unused, a promised step not
taken, the schedule out of step), stale or missing sky readings, and who
holds the camera and the mount. Then the objective, the schedule, the sky
with each reading's age, and the kit.

    ./ty situation [--json]
"""
import argparse
import sys
import time

STALE_S = {"camera": 900, "satellite": 1800, "airport": 3600, "radar": 1800}


def sky(seen, now):
    """The newest look from each source, with its age and whether it is too old to trust."""
    newest = {}
    for r in seen:
        newest[r.get("source")] = r
    out = {}
    for source, r in newest.items():
        age = now - r["t"]
        out[source] = {"age_min": round(age / 60), "stale": age > STALE_S.get(source, 1800),
                       "detail": r.get("detail") or (f"{r.get('stars')} stars" if "stars" in r else r.get("kind")),
                       "clear": r.get("yes") if r.get("kind") == "clear" else None}
    return out


def gather(now=None, sid=None):
    import jobs
    import objective
    now = now or time.time()
    listing = jobs.look_all(now)
    seen = jobs._sky_seen(now)
    decide = []
    try:
        o = objective.load(jobs.home(), sid)
    except Exception as problem:       # said, never hidden
        o = None
        decide.append(f"objective record unreadable: {problem}")
    events = jobs.objective_events(listing, now, sid) if o or decide else []
    decide += [f"{e['kind']}: {e['words'].splitlines()[0]}" for e in events]
    try:
        steps = jobs._schedule_steps()
    except Exception as problem:
        steps = []
        decide.append(f"schedule unreadable: {problem}")
    looks = sky(seen, now)
    if "camera" not in looks or looks["camera"]["stale"]:
        decide.append("no fresh camera look at the sky: clear or cloud is unknown here")
    r = jobs.report(now=now, sid=sid)
    clear = jobs._clear_minutes(now)
    need = objective.sky_work(o, steps) if o else 0
    criteria = []
    if o:
        criteria = [{"id": f"C{i}", "words": c} for i, c in enumerate(o["criteria"], 1)]
    return {
        "decide": decide,
        "objective": None if not o else {
            "words": o["words"], "mode": o["mode"], "criteria": criteria,
            "contingencies": o.get("contingencies", []), "evidence": o["evidence"][-3:],
            "last_review_min": round((now - o["last_review"]) / 60),
            "next": (o["reviews"][-1]["next"] if o["reviews"] else None)},
        "schedule": {
            "running": [s.get("label") or s["id"] for s in steps if s.get("status") == "running"],
            "queued": [s.get("label") or s["id"] for s in steps if s.get("status") == "queued"],
            "out_of_step": [s.get("label") or s["id"] for s in objective.out_of_step(o, steps)] if o else []},
        "sky": looks,
        "budget": {"clear_min_by_centre": clear, "objective_sky_work_min": need},
        "kit": {"camera": r["camera"]["words"], "mount": r["mount"]["words"]},
        "jobs": [f"{j['name']} ({j['phase']})" for j in listing if j["phase"] in ("running", "queued")
                 and j["kind"] != "service"],
    }


def text(s):
    lines = ["DECIDE:" if s["decide"] else "Nothing waiting on a decision."]
    lines += [f"  - {d}" for d in s["decide"]]
    o = s["objective"]
    if o:
        lines.append(f"Objective ({o['mode']}, last review {o['last_review_min']} min ago): {o['words']}")
        lines += [f"  {c['id']}: {c['words']}" for c in o["criteria"]]
        lines += [f"  if {c['when']}: {c['do']}" for c in o["contingencies"]]
        if o["next"]:
            lines.append(f"  next, as last decided: {o['next']}")
    else:
        lines.append("No objective open.")
    sc = s["schedule"]
    lines.append(f"Schedule: running {', '.join(sc['running']) or 'nothing'}; queued "
                 f"{', '.join(sc['queued']) or 'nothing'}")
    lines.append("Sky: " + "; ".join(f"{k} {v['detail']} ({v['age_min']} min{', stale' if v['stale'] else ''})"
                                     for k, v in s["sky"].items()))
    b = s["budget"]
    if b["clear_min_by_centre"] is not None:
        lines.append(f"Clear dark minutes forecast ahead: {b['clear_min_by_centre']}; the objective's sky work "
                     f"queued: {b['objective_sky_work_min']} min")
    lines.append(f"Kit: camera {s['kit']['camera']}; mount {s['kit']['mount']}")
    if s["jobs"]:
        lines.append("Jobs: " + ", ".join(s["jobs"]))
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    import jobs
    s = gather(sid=jobs.session())
    if args.json:
        import interface
        return interface.emit(interface.run("situation", lambda: s))
    print(text(s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
