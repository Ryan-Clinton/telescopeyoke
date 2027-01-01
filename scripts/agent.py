"""What a program or a language model needs to know about the telescope, as
plain data. Everything here is read-only and none of it opens the mount's
serial port, so it is always safe to call.

One implementation, several ways in: the `ty` command, the read-only web API
that serve.py offers, and the MCP server in mcp_server.py all call these.
"""
import json
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import doctor
import interface
import mount
import records
import stacking
from planning.programmeplan import PROGRAMMES, discovery_tonight, last_run, programme_fields, watches  # noqa: F401

ROOT = config.ROOT
WEB = config.DATA / "web"
VERSION = "0.5.0"
_night_cache = {}


def _age(path):
    return round(time.time() - path.stat().st_mtime) if path.exists() else None


def _site(demo):
    return config.example() if demo or not config.FILE.exists() else config.load()


def components():
    """Each part of the setup as {"status": ok|warn|fail, "message": ...}."""
    checks = {
        "python_libraries": doctor.check_libraries(), "config": doctor.check_config(),
        "catalogue": doctor.check_catalogue(), "serial_access": doctor.check_serial_access(),
        "mount_lead": doctor.check_serial_lead(), "plate_solver": doctor.check_solver(),
        "star_database": doctor.check_star_database(), "camera_transport": doctor.check_indi_server(),
        "camera": doctor.check_camera(), "webcam": doctor.check_webcam(),
    }
    return {name: {"status": status, "message": message} for name, (status, message) in checks.items()}


def capabilities():
    """What can be done right now, and what is in the way of the rest."""
    parts = components()
    good = lambda *names: all(parts[n]["status"] != doctor.FAIL for n in names)
    planner = good("python_libraries", "catalogue")
    locked = bool(mount.motion_locked())
    return {
        "version": VERSION,
        "planner": {"available": planner, "demo": True},
        "mount": {
            "available": planner and good("serial_access", "mount_lead"),
            "connected": parts["mount_lead"]["status"] == doctor.OK,
            # The same answer as doctor.ready()'s goto: what would refuse a
            # GoTo on a mount that answers (a direct link not yet set up).
            "goto_blocked": doctor.goto_blocked(),
            "read_commands": ["status"],
            "motion_commands": ["goto", "point", "zenith", "home", "compensate"],
            "always_allowed": ["stop"],
            "dry_run": True,
        },
        "camera": {"available": good("camera_transport", "camera"),
                   "connected": parts["camera"]["status"] == doctor.OK,
                   # Which camera and light path, and what its science is ready for (./ty instrument).
                   "instrument": _instrument_summary()},
        "plate_solver": {"available": good("plate_solver", "star_database"), "name": "ASTAP"},
        "imaging": {"available": good("camera_transport", "camera", "plate_solver", "star_database")},
        "motion": {
            "locked": locked,
            "lock_reason": mount.motion_locked() if locked else None,
            "approval": "Autonomous within the limits: what the person asks for and every "
                        "move of the night's plan go after a dry run. Nothing removes the "
                        "lock but a person.",
            "limits": {"min_altitude_deg": mount.MIN_ALTITUDE,
                       "max_hour_angle_hours": mount.max_hour_angle(), "sun_exclusion_deg": 40},
        },
        "components": parts,
    }


def _read_json(path, empty=None):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return empty


def _screen_summary(name, kind):
    """One star screen's coverage, from archive.py's own record and its own
    definition of a lead (archive.is_lead): how many screened of how many
    there are, how many failed, and the leads, in the screen's own order."""
    import archive
    record, whole = archive.status(kind)
    c = archive.coverage(record, whole)
    leads = sorted(((k, v) for k, v in record.items() if archive.is_lead(v)), key=lambda kv: archive._rank(kv[1]))
    return {"survey": name, "screened": c["done"], "failed": c["failed"], "unavailable": c["unavailable"],
            "excluded": c["excluded"], "of": whole,
            "covered_percent": round(100 * len(record) / whole, 3) if whole else None,
            "tabby_like": c["tabby_like"], "leads": c["leads"], "known_binaries": c["known_binaries"],
            "top_leads": [dict(v, star=k) for k, v in leads[:5]]}


RESEARCH_HOST = "desktop"                          # where the big screens and investigations run
RESEARCH_PLACE = "telescopeyoke-laptop/research"   # its folder there; data in data-research/ (TY_DATA)
PULLED = ("cache/kepler/screened.json", "cache/kepler/targets.csv", "cache/kepler/villanova.json",
          "cache/tess/", "cache/research/")


def pull_research(run=subprocess.run, say=print):
    """Bring the desktop's research records here (`ty research --pull`):
    the screens' records, the investigations and their
    reports, so the briefing and the night plan count what the desktop
    found. Copies only, never deletes here, and never over a newer copy here
    (one asked again on this computer). Returns what came."""
    got = []
    for path in PULLED:
        where = config.DATA / path
        where.parent.mkdir(parents=True, exist_ok=True)
        done = run(["rsync", "-a", "--update", f"{RESEARCH_HOST}:{RESEARCH_PLACE}/data-research/{path}", str(where)],
                   capture_output=True, text=True, timeout=600)
        if done.returncode == 0:
            got.append(path)
    reports = ROOT / "docs" / "research"
    reports.mkdir(parents=True, exist_ok=True)
    done = run(["rsync", "-a", "--update", f"{RESEARCH_HOST}:{RESEARCH_PLACE}/docs/research/", str(reports) + "/"],
               capture_output=True, text=True, timeout=600)
    if done.returncode == 0:
        got.append("docs/research/")
    say(f"pulled from {RESEARCH_HOST}: " + (", ".join(got) or "nothing (not reachable?)"))
    return got


def research(html=False, pull=False):
    """The research that needs no sky, in one view (`ty research`): how much
    of each survey has been searched (the Kepler and TESS screens), the
    leads they flagged, what investigate.py made of the ones it
    looked into, and the papers not yet read. Each lead is kept apart by
    where it stands: a lead (flagged, not looked into), explained or an
    artefact (looked into), unexplained after the checks, and known to
    science (studied by others: SIMBAD cites it often). Reads files only;
    with `html`, also writes web/research.html for the 8080 page's server."""
    pulled = pull_research() if pull else None
    cache = config.DATA / "cache"
    surveys = [_screen_summary("Kepler screen", "kepler"), _screen_summary("TESS screen", "tess")]
    looked = []
    for path in sorted((cache / "research").glob("*.json")):
        r = _read_json(path)
        if r:
            looked.append({"lead": r["lead"], "star": r["star"], "verdict": r["verdict"],
                           "known_to_science": r.get("known_to_science", False),
                           "can_watch": r.get("follow_up", {}).get("can_watch"),
                           "investigated": r.get("investigated"), "report": f"docs/research/{r['lead']}.md"})
    # investigate.py's own queue: the same leads it would take, and those
    # it will look into again because a check went unanswered.
    import investigate
    kept = investigate.done()
    waiting = sum(1 for lead in investigate.leads() if investigate.lead_id(lead) not in kept)
    rechecks = len(investigate.recheck(kept))
    # literature.py's own rule: once anything is marked read, every paper
    # not marked; before that, only those of its last NIGHT_DAYS days.
    import feeds
    import literature
    marked = _read_json(cache / "literature-read.json", None)
    since = (datetime.now(timezone.utc) - timedelta(days=literature.NIGHT_DAYS)).isoformat()
    unread = 0
    for path in sorted(feeds.CACHE.glob("arxiv_*.json")):
        for p in _read_json(path, []) or []:
            if marked is None:
                unread += p.get("submitted", "") >= since[:19]
            else:
                unread += re.sub(r"v\d+$", "", p.get("id", "")) not in set(marked)
    count = lambda *labels: sum(1 for r in looked if r["verdict"] in labels)     # noqa: E731
    answer = {"surveys": surveys,
              "leads": {"waiting": waiting, "to_recheck": rechecks, "explained": count("explained"),
                        "likely_explained": count("likely explained"), "artefact": count("artefact"),
                        "unexplained_weak": count("unexplained, weak"), "unexplained_strong": count("unexplained, strong"),
                        "known_to_science": sum(1 for r in looked if r["known_to_science"])},
              "investigated": sorted(looked, key=lambda r: r["investigated"] or "", reverse=True),
              "papers_unread": unread,
              "meaning": {"lead": "flagged by a search, not yet looked into",
                          "to_recheck": "looked into, but a catalogue did not answer: asked again next run",
                          "explained": "a catalogue names this star's variability and every catalogue answered",
                          "likely_explained": "a known class fits (a red giant, say) or a catalogue did not "
                                              "answer: likely, not certain",
                          "artefact": "a check failed: the data, the pipeline or a neighbour's light",
                          "unexplained": "every check made and nothing accounts for it: for a person to read, "
                                         "not a discovery",
                          "known_to_science": "others have studied it (SIMBAD cites it 20 times or more)"}}
    if pulled is not None:
        answer["pulled"] = pulled
    if html:
        answer["page"] = str(write_research_page(answer))
    return answer


def write_research_page(answer):
    """web/research.html: the same numbers as a plain page, each report linked
    on GitHub (the reports are committed under docs/research/)."""
    import html as escape
    rows = "".join(
        f"<tr><td>{escape.escape(s['survey'])}</td><td>{s.get('screened', s.get('searched', 0))}</td>"
        f"<td>{s['of'] if s['of'] is not None else '?'}</td><td>{s['covered_percent'] if s['covered_percent'] is not None else '?'}%</td>"
        f"<td>{s.get('failed', '')}</td><td>{s.get('leads', s.get('candidates', 0))}</td></tr>" for s in answer["surveys"])
    looked = "".join(
        f"<tr><td><a href=\"https://github.com/Ryan-Clinton/telescopeyoke/blob/main/{escape.escape(r['report'])}\">"
        f"{escape.escape(r['star'])}</a></td><td>{escape.escape(r['verdict'])}</td>"
        f"<td>{'yes' if r['known_to_science'] else 'no'}</td><td>{'yes' if r['can_watch'] else 'no'}</td>"
        f"<td>{escape.escape((r['investigated'] or '')[:10])}</td></tr>" for r in answer["investigated"])
    leads = answer["leads"]
    meaning = "".join(f"<li><b>{escape.escape(k.replace('_', ' '))}</b>: {escape.escape(v)}</li>"
                      for k, v in answer["meaning"].items())
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Research</title><style>body{{font-family:system-ui,sans-serif;max-width:60rem;margin:1rem auto;padding:0 1rem;background:#fff;color:#111}}
table{{border-collapse:collapse;width:100%;margin:.5rem 0 1.5rem}}td,th{{border-bottom:1px solid #ccc;padding:.3rem .5rem;text-align:left}}
@media (prefers-color-scheme: dark){{body{{background:#111;color:#eee}}a{{color:#9cf}}td,th{{border-color:#444}}}}</style></head><body>
<h1>Research that needs no sky</h1>
<p>Leads waiting: <b>{leads['waiting']}</b>, {leads['to_recheck']} to ask again. Looked into: {leads['explained']} explained,
{leads['likely_explained']} likely explained, {leads['artefact']} artefacts,
{leads['unexplained_weak']} unexplained (weak), <b>{leads['unexplained_strong']}</b> unexplained (strong); {leads['known_to_science']} known to science.
Papers not yet read: {answer['papers_unread']}.</p>
<h2>Surveys</h2><table><tr><th>Survey</th><th>Searched</th><th>Of</th><th>Covered</th><th>Failed</th><th>Leads</th></tr>{rows}</table>
<h2>Looked into</h2><table><tr><th>Star</th><th>Verdict</th><th>Known to science</th><th>This telescope can watch</th><th>When</th></tr>{looked}</table>
<h2>What the words mean</h2><ul>{meaning}</ul></body></html>
"""
    path = config.DATA / "web" / "research.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return path


def candidates():
    """Every field's open candidates in one view, in the same shape as
    candidates.py's, each with its field; the most nights seen first. It
    reads the candidate books and nothing else."""
    import candidates as book
    found = []
    for file in sorted((config.DATA / "candidates").glob("*.json")):
        try:
            kept = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        found += [dict(k, field=kept.get("name", file.stem)) for k in kept.get("candidates", []) if k.get("open")]
    found.sort(key=lambda k: (-book.nights_seen(k), k["id"]))
    return {"name": "every field", "candidates": found}


def rigs():
    """Every rig in one view: what it is, from its settings, and what its
    newest imaging run is doing, from its own files. It reads; it asks no
    mount or camera anything. The telescope run with no rig named is listed
    first, as "default", when it has settings."""
    listed = [("default", config.HOME / "config.toml", config.HOME)] if (config.HOME / "config.toml").exists() else []
    listed += [(name, config.RIGS / f"{name}.toml", config.RIGS / name) for name in config.rigs()]
    found = []
    for name, file, data in listed:
        entry = {"name": name, "current": name == (config.RIG or "default") and not config.DEMO}
        try:
            settings = config._merged(config._read(file))
            entry.update(mount_link=settings["mount"].get("link", "handset"),
                         serial_match=settings["mount"].get("serial_match"),
                         camera_backend=settings["camera"]["backend"],
                         focal_length_mm=config.focal_length(settings))
        except Exception as problem:      # one rig's bad file must not hide the others
            entry["problem"] = f"its settings cannot be read: {problem}"
        try:
            run = session(data=data)
            entry["imaging"] = {k: run.get(k) for k in ("name", "state", "captured", "planned", "accepted",
                                                        "acceptance_rate", "median_fwhm", "age")}
        except interface.Refusal:
            entry["imaging"] = None
        found.append(entry)
    return {"rigs": found, "current": "demo" if config.DEMO else config.RIG or "default"}


def characterise():
    """What this rig has had measured about itself, and what it has not: one
    line for each thing telescopeyoke would otherwise have to assume. Read
    from the files the measuring commands keep; no mount or camera is asked
    anything. Each line says how to make the measurement."""
    import camera_test
    import focus
    import horizon
    import moved
    import polaralign

    def read(path):
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def line(what, how, found=None, value=None, when=None):
        when = when if when is not None else (found or {}).get("saved") if isinstance(found, dict) else None
        return {"what": what, "measured": value is not None, "value": value,
                "age_days": round((time.time() - when) / 86400, 1) if value is not None and when else None,
                "how": how, "action": ACTION.get(how)}

    # The application's action that makes each measurement, where it has one
    # (console.ACTIONS); the skyline has a screen of its own.
    ACTION = {"./ty camera_test --timing": "camera-timing", "./ty camera_test --trail (stars needed)": "camera-trail",
              "a ./ty focus run that ends on \"Focus good\"": "focus",
              "./ty mount sync on that side, or ./ty mount pointing": "sync", "./ty mount pointing": "pointing-survey",
              "./ty polaralign": "polar", "./ty polaralign --repeat 5": "polar-repeat",
              "./ty mount findhome": "find-home"}

    # In the order the work is done on a mount: align it, find its home,
    # see how it points and that it turns, then how it tracks, then the
    # camera, the focus and the place it stands.
    items = []
    polar = read(polaralign.POLAR_FILE) or {}
    items.append(line("How far the polar axis is from the pole", "./scripts/polaralign.py",
                      value=f"{polar['total_deg']:g}°" if "total_deg" in polar else None, when=polar.get("measured")))
    items.append(line("How well that measurement repeats", "./ty polaralign --repeat 5",
                      value=f"±{polar['spread_deg']:g}° over {polar['repeats']} measurements" if "spread_deg" in polar else None,
                      when=polar.get("measured")))
    home = read(mount.HOME_FILE)
    items.append(line("Where the home position really is", "./ty mount findhome", home,
                      home and (f"out by {home['ra_home_error_deg']:+.2f}° on the RA axis and "
                                f"{home['dec_home_error_deg']:+.2f}° on the Dec axis"
                                + ("" if home["fits"] else "; the measurement did not fit and is not to be used"))))
    sides = (read(mount.POINTING_FILE) or {}).get("sides", {})
    for side in ("east", "west"):
        here = sides.get(side)
        items.append(line(f"Pointing error on the {side} side", "./ty mount sync on that side, or ./ty mount pointing",
                          here, here and f"{here['error_deg'][0]:+.2f}° in hour angle, {here['error_deg'][1]:+.2f}° in Dec"))
    survey = read(mount.SURVEY_FILE)
    items.append(line("Whether one pointing correction for each side is enough", "./ty mount pointing", survey,
                      survey and ("yes" if survey["one_correction_per_side_is_enough"] else "no: it changes with hour angle")))
    seen = read(moved.MOVED_FILE)
    judged = moved.checked()
    items.append(line("That the telescope turns when the mount says it has",
                      "any ./ty mount goto NAME --solve that needs a correction, or ./ty horizon --trace", seen,
                      seen and f"{seen['how']}; {judged['changed']} moves seen to be real so far, "
                               f"{judged['same']} not, {judged['undecided']} undecided"))
    timing = read(camera_test.TIMING_FILE) or {}
    frames, trail = timing.get("timing"), timing.get("trail")
    items.append(line("How long a frame takes for the exposure asked", "./ty camera_test --timing", frames,
                      frames and f"{frames['overhead_s']:g} s, plus {frames['seconds_per_second_asked']:g} s for "
                                 "each second asked"))
    items.append(line("How long the shutter is really open", "./ty camera_test --trail (stars needed)", trail,
                      trail and f"{trail['share_of_asked']:.0%} of the time asked"))
    reached = focus.RUNS_FILE.exists() and focus.RUNS_FILE.stat().st_size > 0
    items.append(line("The star size good focus comes to", "a ./ty focus run that ends on \"Focus good\"",
                      value=f"{focus.usual_best():.2f} arcseconds" if reached else None,
                      when=focus.RUNS_FILE.stat().st_mtime if reached else None))
    skyline = horizon.measured()
    items.append(line("The skyline of the place it stands", "./ty panorama, or ./ty horizon --trace", skyline,
                      f"{len(skyline['skyline'])} points, from {skyline.get('source', 'a survey')}" if skyline else None))
    done = sum(item["measured"] for item in items)
    return {"measured": done, "of": len(items), "summary": f"{done} of {len(items)} measured", "items": items}


def session(include_frames=False, limit=50, include_series=False, data=None):
    """The newest imaging run: counts, the latest frame's quality, and why
    frames were dropped. Frame-by-frame detail only on request; so is the
    series of recent measurements, for drawing. `data` is another rig's
    folder, to read its run instead of this one's."""
    base = data or config.DATA
    folders = {p.parent for p in (base / "frames").glob("*/*/frames.json*")}
    if not folders:
        raise interface.Refusal("NO_SESSION", "No imaging run has been recorded yet.")
    newest = max(folders, key=stacking.last_capture)
    status = stacking.run_status(newest)
    series = status.pop("series", None)
    status["state"] = imaging_state(status)
    status["folder"] = str(newest.relative_to(base))
    if status["captured"]:
        judged = status["captured"] - status.get("waiting", 0)    # not those kept for the quality pass
        status["acceptance_rate"] = round(status["accepted"] / judged, 3) if judged else 1.0
    if include_frames:
        log = stacking.read_log(newest)
        status["frames"] = [{k: f.get(k) for k in ("index", "accepted", "reason", "fwhm",
                                                   "roundness", "stars")} for f in log[-limit:]]
    elif series:
        kept = [v for v in series["fwhm"] if v is not None]
        if kept:
            status["median_fwhm"] = round(sorted(kept)[len(kept) // 2], 1)
    if include_series and series:
        status["series"] = series
    return status


def imaging_state(run):
    if run.get("restacked"):
        return "finished"
    if run.get("finished"):
        return "processing"
    return "capturing" if run.get("age", 10 ** 9) <= 180 else "idle"


def status():
    """The state of the mount, camera, imaging run and plate solver, each as
    one of a fixed set of words."""
    parts = components()
    lead = parts["mount_lead"]["status"] == doctor.OK
    try:
        run = session()
    except interface.Refusal:
        run = None
    camera_ok = parts["camera"]["status"] == doctor.OK
    newest_frame = _age(WEB / "latest.jpg")
    busy = (run and run["state"] == "capturing") or (newest_frame is not None and newest_frame < 30)
    solver = (parts["plate_solver"]["status"] == doctor.OK
              and parts["star_database"]["status"] == doctor.OK)
    return {
        "mount": {
            # The handset is only asked when someone runs "mount status":
            # this view must never get in the way of a command driving it.
            "state": "connected" if lead else "offline",
            "live_state_command": "ty mount status --json",
            "last_plate_solve_age_s": _age(mount.LAST_SOLVE),
            "motion_locked": bool(mount.motion_locked()),
        },
        "camera": {"state": "offline" if not camera_ok else "capturing" if busy else "idle",
                   "newest_frame_age_s": newest_frame},
        "imaging": {"state": run["state"] if run else "idle",
                    "target": run["name"] if run else None,
                    "captured": run["captured"] if run else 0,
                    "accepted": run["accepted"] if run else 0},
        "solver": {"state": "ready" if solver else "unavailable"},
    }


def _report(demo=False):
    """Tonight's report, kept for five minutes: it takes a few seconds to make."""
    import tonight
    key = bool(demo)
    made, report = _night_cache.get(key, (0, None))
    if time.time() - made > 300:
        cfg = _site(demo)
        report = tonight.build(cfg, demo=demo or not config.FILE.exists(), saved_papers=True)     # arXiv took 16 s of a chat's first answer
        _night_cache[key] = (time.time(), report)
    return report


def _target(t):
    return {"id": t["id"], "name": t["name"], "kind": t["kind"], "score": t["score"],
            "observable_now": t["now"], "best_time": t["best"], "best_altitude_deg": t["best_alt"],
            "direction": t["direction"], "window": [t["start"], t["end"]], "tags": t["tags"],
            "rating": t.get("rating"), "note": t.get("note", ""), "palette": t.get("palette"),
            "moon_filter": t.get("moon_filter")}


def spots():
    """Where the telescope stands tonight, and every spot known, each with
    whether its skyline has been measured."""
    import horizon
    cache = config.DATA / "cache"
    # A survey set aside or a skyline replaced (horizon-SPOT.not-used-TIME.json,
    # .replaced-TIME.json) is not a spot of its own.
    names = set(config.spots()) | {p.stem[len("horizon-"):] for p in cache.glob("horizon-*.json")
                                   if "." not in p.stem}
    rows = []
    for name in sorted(names):
        kept = cache / f"horizon-{name}.json"
        saved = json.loads(kept.read_text(encoding="utf-8")).get("saved") if kept.exists() else None
        rows.append({"name": name, "current": name == config.SPOT, "skyline_measured": saved is not None,
                     "skyline_saved": saved})
    return {"spot": config.SPOT, "skyline_measured": bool(horizon.measured()), "spots": rows}


def set_spot(name):
    """Say where the telescope stands from now on. A new spot gets its own
    settings, spots/NAME.toml, with nothing yet known to be in the way. The
    first spot named, when none was, takes over what was measured so far
    (config.toml's blocked directions, the skyline and its pictures): it is
    where the telescope has been standing."""
    import re
    import shutil
    if not re.fullmatch(config.NAME, name or ""):
        raise interface.Refusal("INVALID_REQUEST", f"A spot's name is lower-case letters, digits, - and _: not {name!r}.")
    made = config.spot_file(name)
    if not made.exists():
        config.SPOTS.mkdir(exist_ok=True)
        blocked = config.load()["horizon"].get("blocked", []) if config.SPOT is None else []
        rows = "".join(f"    {{ from = {b['from']}, to = {b['to']}, altitude = {b['altitude']} }},\n" for b in blocked)
        made.write_text(
            f"# Where the telescope stands: {name} (./ty spot {name}). Laid over config.toml.\n"
            "[horizon]\n# Directions blocked from here, as in config.toml; the measured skyline\n"
            f"# (./ty horizon --trace --daylight) is kept apart, per spot.\nblocked = [\n{rows}]\n",
            encoding="utf-8")
    if config.SPOT is None:
        old, new = config.DATA / "cache" / "horizon.json", config.DATA / "cache" / f"horizon-{name}.json"
        if old.exists() and not new.exists():
            old.replace(new)
        pictures, home = config.DATA / "horizon", config.DATA / "horizon" / name
        if pictures.exists() and not home.exists():
            home.mkdir()
            for item in list(pictures.iterdir()):
                if item != home and item.name not in config.spots():
                    shutil.move(str(item), home / item.name)
    config.save({("site", "spot"): name})
    config.SPOT = name
    import skylineexport
    skylineexport.follow()              # KStars switches to this spot's skyline too
    return {"spot": name, "settings": f"spots/{made.name}",
            "skyline_measured": (config.DATA / "cache" / f"horizon-{name}.json").exists()}


def in_the_clear(plan, clear):
    """Each programme's window cut to the forecast's clear spell, and its best
    time inside it (the nearest the clear spell comes to the field's highest),
    so a plan never sends a patrol to a field under cloud. Best first."""
    for p in plan:
        span = None
        if p["window"] and clear:
            start, end = max(p["window"][0], clear[0]), min(p["window"][1], clear[1])
            span = [start, end] if start < end else None
        p["in_clear"] = span
        p["best_in_clear"] = min(max(p["best_time"], span[0]), span[1]) if span else None
    plan.sort(key=lambda r: (r["best_in_clear"] is None, r["best_in_clear"] or 0))
    return plan


FIELD_MIN_ARCMIN = 8     # a galaxy smaller than this is a few pixels of a 60' frame: little to patrol
BIG_SHARE = 0.25         # of the frame's width: "fills a decent proportion of the frame" (said 14 October 2026)
CADENCE_DAYS = 20        # a supernova stays within about a magnitude of its peak some three weeks:
                         # a galaxy unwatched this long may have had one come and go unseen


def _key(name):
    return (name or "").replace(" ", "").upper()


def _days_since(when, now):
    return None if when is None else max(0.0, (now - when.timestamp()) / 86400)


def watched_footprints():
    """Every frame the discovery programmes take, as footprints (footprint.py):
    a mosaic's panels from its plan, a field's from its reference's solve or
    at the catalogue's centre, a star's at its place."""
    import tomllib

    from planning import footprint
    from tylib import watchedstars
    out = []
    for path in PROGRAMMES.glob("*.toml"):
        p = tomllib.loads(path.read_text(encoding="utf-8"))
        if p.get("mosaic"):
            out += footprint.of_mosaic(p["mosaic"], p.get("grid", "1x1"))
            continue
        star = next((s for s in watchedstars.STARS.values() if s["name"] == p.get("target")), None)
        if star and not footprint.of_reference(star["name"]):
            out.append(footprint.nominal(star["ra"], star["dec"]))
        elif p.get("target"):
            out += footprint.of_field(p["target"])
    return out


def kept_references():
    """{field: footprint} for each field with a usable reference kept: a
    numbered version whose picture is on disk (reference.newest), not merely
    a folder. Placed by the reference's own plate solve when kept, else at
    the catalogue's centre."""
    from planning import footprint
    import reference
    root = config.DATA / "reference"
    out = {}
    for d in sorted(root.iterdir()) if root.is_dir() else []:
        path = reference.newest(d.name) if d.is_dir() else None
        if path is not None and path.is_file():
            placed = footprint.of_field(d.name)
            if placed:
                out[d.name] = placed[0]
    return out


EDGE_ON = 0.3     # a disc this thin for its length (minor/major axis) is seen nearly edge-on
FACE_ON = 0.8     # this round, nearly face-on


def describe(t):
    """What the object is, in a few words, from the catalogue alone (OpenNGC's
    class, its galaxy type and its two axes): "barred spiral galaxy (SBb),
    seen nearly edge-on, 9.3' x 2.2', magnitude 9.8". Nothing is written
    that the catalogue does not give."""
    kind, hubble = t.get("kind", ""), (t.get("hubble") or "").strip()
    words = kind
    if "galaxy" in kind and hubble:
        shape = ("elliptical" if hubble.startswith("E") else "lenticular" if hubble.startswith("S0")
                 else "barred spiral" if hubble.startswith("SB") else "spiral" if hubble.startswith("S")
                 else "irregular" if hubble.startswith("I") else "")
        words = f"{shape} galaxy ({hubble})" if shape else f"galaxy ({hubble})"
        size, minor = t.get("size"), t.get("minor")
        if size and minor and shape in ("spiral", "barred spiral", "lenticular"):
            if minor / size <= EDGE_ON:
                words += ", seen nearly edge-on"
            elif minor / size >= FACE_ON:
                words += ", seen nearly face-on"
    if t.get("name"):
        words = f"{t['name']}, {words}"
    if t.get("size"):
        words += f", {t['size']:g}' x {t['minor']:g}'" if t.get("minor") else f", {t['size']:g}' across"
    if t.get("mag") is not None:
        words += f", magnitude {t['mag']:g}"
    return words


def other_fields(rep, limit=4, data=None, now=None):
    """Galaxies up in darkness tonight that no discovery programme's frames
    hold, big enough to patrol: fresh fields for a supernova watch, ranked
    by what a watch there adds tonight, with the reasons.

    The value of a field is the product of: whether it can be searched
    tonight (a reference kept) or only gives its reference (half); how long
    since it was watched, up to CADENCE_DAYS (watched last night adds
    little: a supernova there would have been seen); how much of the galaxy
    the frame holds (a galaxy wider than the frame loses what falls
    outside); and how well placed it is tonight (the planner's score).
    No galaxy distances are kept, so its supernova rate is not ranked.

    Footprints are the camera's rectangle, turned as solved (footprint.py):
    a galaxy whose centre lies in a programme's frame (M110 in M31's mosaic)
    is left out, and one lying in a kept reference's frame (M81 in M81-M82)
    is offered as that field. A bright supernova listed in it now is named:
    the reference then holds it, its fading measured, not its arrival.
    2 November 2026: asked "can we not do fresh patrols on anything else?",
    the outlook had only the programmes."""
    from planning import footprint
    import mosaic
    now = now or time.time()
    data = data or config.DATA
    watched = watched_footprints()
    kept = kept_references()
    frame_width = mosaic.field()[0]
    active = {_key(s["name"]): s for s in rep.get("supernovae", [])}
    out, taken = [], set()
    for t in rep["targets"]:
        size = t.get("size") or 0
        if "galaxy" not in t["kind"] or size < FIELD_MIN_ARCMIN:
            continue
        if any(footprint.contains(fp, t["ra"], t["dec"]) for fp in watched):
            continue
        field = next((name for name, fp in kept.items() if footprint.contains(fp, t["ra"], t["dec"])), t["id"])
        field = t["id"] if field == stacking.folder_name(t["id"]) else field    # its own reference: NGC2403
        if field in taken:
            continue
        taken.add(field)
        reference = stacking.folder_name(field) in kept
        days = _days_since(last_run([field], data), now)
        stale = 1.0 if days is None else min(days, CADENCE_DAYS) / CADENCE_DAYS
        held = min(1.0, frame_width * 60 / size)
        placed = max(0.0, min(1.0, (t.get("score") or 0) / 100))
        value = (1.0 if reference else 0.5) * stale * held * placed
        why = ["reference kept: searched tonight" if reference else "no reference: tonight's stack becomes it",
               "never watched" if days is None else f"last watched {days:.0f} days ago",
               "the whole galaxy in the frame" if held >= 1 else f"the frame holds {held:.0%} of its length",
               f"planner score {t.get('score')}"]
        names = {_key(t["id"]), _key(t.get("alt_id"))} - {""}
        sn = next((active[n] for n in names if n in active), None)
        if sn:
            why.append(f"{sn['id']} in it now: the reference will hold it")
        out.append(dict(_target(t), field=field, what=describe(t), size_arcmin=round(size, 1), reference=reference,
                        supernova=sn["id"] if sn else None, days_since_watched=days and round(days, 1),
                        value=round(value, 3), why=why,
                        command=f"./ty patrol {field!r}" if " " in field else f"./ty patrol {field}"))
    out.sort(key=lambda f: -f["value"])
    return out[:limit]


def history(name, data=None, now=None):
    """(nights imaged, days since the last) for a target, from its session folders."""
    base = (data or config.DATA) / "frames" / stacking.folder_name(name)
    nights = {s.name[:8] for s in base.glob("*/") if re.fullmatch(r"\d{8}-\d{6}", s.name)
              and ((s / "final.fits").is_file() or any(s.glob("light-*.fits")))}
    return len(nights), _days_since(last_run([name], data), now or time.time())


def _sky_apart(a, b):
    """Degrees between two catalogue entries."""
    import math
    ra1, d1, ra2, d2 = map(math.radians, (a["ra"], a["dec"], b["ra"], b["dec"]))
    c = math.sin(d1) * math.sin(d2) + math.cos(d1) * math.cos(d2) * math.cos(ra1 - ra2)
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def _span(group):
    """Arcminutes from the far edge of one object to the far edge of
    another, across the widest pair of a group; one object's own size."""
    return max([o["size"] for o in group] + [_sky_apart(a, b) * 60 + (a["size"] + b["size"]) / 2
                                             for i, a in enumerate(group) for b in group[i + 1:]])


def in_progress(rep, data=None, now=None, limit=5):
    """The pictures being built up that are up tonight, with the minutes
    stacked in each filter and what each still wants, as the owner said it
    (planning/pictures.py's FILE): never the thinnest filter topped up
    because it is thin."""
    from planning import pictures
    up = {stacking.folder_name(t["id"]): t for t in rep["targets"]}
    out = []
    for p in pictures.aims():
        t = up.get(stacking.folder_name(p["target"]))
        what = describe(t) if t else ""
        if not t:
            # Two objects in one frame ("M81-M82") are a place kept by name, not a row of the catalogue: up when both are.
            pair = [up.get(stacking.folder_name(part)) for part in p["target"].split("-")]
            if len(pair) < 2 or not all(pair):
                continue
            t, what = dict(pair[0], id=p["target"], name=p.get("name", "")), " and ".join(map(describe, pair))
        rows = pictures.progress(p, data)
        nights, days = history(p["target"], data, now)
        out.append(dict(_target(t), what=what, aim=p["aim"], minutes={r["filter"]: r["stacked"] for r in rows},
                        wants=[f"{r['filter']}: {r['wanted']}" + (f", {r['added']} min added" if r["added"] else "")
                               for r in rows if r["state"] == "wanted"],
                        nights_imaged=nights, days_since_imaged=None if days is None else round(days, 1)))
    return out[:limit]


def big_targets(rep, limit=5, data=None, now=None):
    """The night's best targets that fill a decent share of the frame
    (BIG_SHARE of its width or more), in the planner's order, each with the
    share it fills, the mosaic it needs when bigger than the frame, and how
    often it has been imaged already: new ones are said as new, a repeat
    as adding to its stack. Objects that share one frame are taken
    together: the Double Cluster's two 14' halves fill the frame between
    them, as M81 and M82 do. Their sizes are added for the share filled
    (two small ones far apart fill little), and the span from the far edge
    of one to the far edge of the other sets the framing."""
    import mosaic
    width, height = mosaic.field()
    targets = [t for t in rep["targets"] if t.get("size")]
    out, used = [], set()
    for t in targets:
        if t["id"] in used:
            continue
        group, same = [t], set()
        for o in targets:                    # each one added only if the whole group still fits the frame
            if o["id"] in used or o is t:
                continue
            if any(_sky_apart(m, o) * 60 < (m["size"] + o["size"]) / 2 for m in group):
                same.add(o["id"])            # overlapping: the same thing under another entry (C14, h and chi Persei)
            elif _span(group + [o]) <= width * 60:
                group.append(o)
        span = _span(group)
        share = min(span, sum(o["size"] for o in group)) / 60 / width     # what the objects fill, not the gap
        if share < BIG_SHARE:
            continue
        used.update([o["id"] for o in group] + list(same))
        across = t.get("minor") if len(group) == 1 else max(o["size"] for o in group)   # a pair is long and thin
        columns, rows = mosaic.suggest(dict(t, size=span, minor=across), width, height)
        nights, days = history(t["id"], data, now)
        out.append(dict(_target(t), what=describe(t), size_arcmin=round(span, 1), frame_share=round(min(share, 1.0), 2),
                        panels=None if columns * rows == 1 else f"{columns}x{rows}",
                        nights_imaged=nights, days_since_imaged=days and round(days, 1),
                        **{"with": [o["id"] for o in group[1:]]}))
        if len(out) >= limit:
            break
    return out


FOLLOW_VERDICTS = ("unexplained, strong", "unexplained, weak", "likely explained")   # worth a look of our own


def research_tonight(demo=False, cfg=None, today=None, now=None):
    """The research in the night's terms: the queue (ty research's numbers),
    the most intriguing leads looked into, and those this telescope can
    watch that are up in tonight's dark hours, still not settled
    (FOLLOW_VERDICTS), most intriguing first. Reads files only, and the
    planner's sky for tonight."""
    if demo:
        return {"waiting": 0, "to_recheck": 0, "unexplained": 0, "papers_unread": 0, "intriguing": [],
                "observe_tonight": [], "next_waiting": []}
    import investigate
    r = research()
    top = investigate.intriguing(most=5)
    taken = investigate.done()
    cfg = cfg or (config.load() if config.FILE.exists() else config.example())
    tonight = []
    for row in top:
        rec = taken.get(row["lead"], {})
        if not row["can_watch"] or row["verdict"] not in FOLLOW_VERDICTS or rec.get("ra") is None:
            continue
        up = investigate.follow_up({"star": rec["star"], "ra": rec["ra"], "dec": rec["dec"], "mag": rec.get("mag")},
                                   rec.get("deepest_percent", 0.0), cfg, months=1, today=today, now=now)["up"]
        if up and up[0]["dark_hours_up"] > 0:
            tonight.append(dict(row, dark_hours_up=up[0]["dark_hours_up"], best=up[0]["best"],
                                command=f"./ty mount goto {rec['ra']:.4f} {rec['dec']:+.4f} --dry-run"))
    leads = r["leads"]
    return {"waiting": leads["waiting"], "to_recheck": leads["to_recheck"],
            "unexplained": leads["unexplained_weak"] + leads["unexplained_strong"], "papers_unread": r["papers_unread"],
            "surveys": [{"survey": x["survey"], "covered_percent": x.get("covered_percent")} for x in r["surveys"]],
            "intriguing": [{k: row[k] for k in ("lead", "star", "verdict", "tier", "why_interesting", "can_watch")}
                           for row in top[:3]],
            "observe_tonight": tonight,
            "next_waiting": next_waiting(taken)}


def next_waiting(taken=None, most=3):
    """The leads investigate.py has still to look into, in the order it
    takes them, each with why it was flagged: the open end of the queue,
    beside the most intriguing ones already looked into."""
    import investigate
    taken = investigate.done() if taken is None else taken
    out = []
    for lead in investigate.leads():
        name = investigate.lead_id(lead)
        if name in taken:
            continue
        if lead["kind"] in ("kepler", "tess"):
            why = (f"{lead.get('real_dips', 0)} dip(s), deepest {lead.get('deepest_percent', 0):g}%"
                   + (f", {lead['contrast']:g} times the star's own scatter" if lead.get("contrast") else ""))
            star = f"KIC {lead['kic']}" if lead["kind"] == "kepler" else f"TIC {lead['tic']}"
        else:
            why = f"a signal at {lead['frequency_mhz']:.6f} MHz"
            star = lead.get("target") or name
        out.append({"lead": name, "star": star, "tier": lead.get("tier"), "why_flagged": why})
        if len(out) == most:
            break
    return out


def clear_spell(w):
    """The forecast's clear spell as [start, end]: the weather names the
    first and last clear hours, so the spell ends an hour after the last
    one starts. 3 November 2026: one clear hour at 23:00 came out as
    23:00-23:00, and no programme had a time in the clear."""
    if not w or not w["clear_hours"]:
        return None
    return [w["clear_from"], w["clear_to"] + timedelta(hours=1)]


def foggy(w, clear):
    """Whether fog is forecast in any hour of the clear spell (tonight.py's
    fog_hours: the air at its dew point with hardly any wind, or poor
    visibility). 3 November 2026: fog was forecast for 05:00, after an
    hour clear at 23:00."""
    if not w or not clear:
        return False
    return any(clear[0] <= t < clear[1] for t in w.get("fog_hours") or [])


def photometry(command):
    """Whether a step measures a star's brightness (a star watch, a lead's
    look), which fog spoils, rather than searching a field for a new star."""
    return bool(command) and command.startswith(("./starwatch.py", "./mount.py goto", "./scripts/starwatch.py",
                                                   "./scripts/mount.py goto", "./ty starwatch", "./ty mount goto"))


SLACK = 0.2           # the share of a marginal clear spell left unplanned: cloud, fog
SLACK_MIN = 10        # and never less than this many minutes
FOLLOW_MINUTES = 10   # a second look at one mosaic panel holding a candidate: twice a panel's visit,
                      # about 0.3 mag deeper (patrol.py --plan for M31-P4: G 16.9 in 5 min, 17.5 in 30)


def ready(now=None):
    """Whether observing can begin now: outside, the clock set, the camera
    cold and the focus checked (readiness.stage). Until 20 December 2026 a
    plate solve in the last hour stood for it, which nothing has before the
    night's first target."""
    import readiness
    try:
        return readiness.stage(now)["ready"]
    except Exception:     # noqa: BLE001 - a check that cannot be made is not a telescope set up
        return False


HAZY = "fog forecast: a brightness measurement needs a steady sky"


class _Plan:
    """recommend()'s plan as it fills: the steps taken, each after the one
    before and inside the clear spell `clear`, and what is left out with why."""

    def __init__(self, clear, begin, finish, fog):
        self.clear, self.cursor, self.finish, self.fog = clear, begin, finish, fog
        self.steps, self.left, self.taken = [], [], set()

    def leave(self, what, why):
        self.left.append({"what": what, "why": why})

    def take(self, what, window, minutes, command, why, panel=None):
        start = max(self.cursor, window[0])
        fits = (min(window[1], self.finish) - start).total_seconds() / 60
        if panel and fits < minutes:
            minutes = panel * int(fits // panel)
        if not minutes or fits < minutes:
            return False
        self.steps.append({"what": what, "start": start, "minutes": minutes, "command": command, "why": why})
        self.cursor = start + timedelta(minutes=minutes)
        self.taken.add(what)
        return True

    def programme(self, p, why):
        import patrol
        if self.fog and photometry(p["command"]):
            self.leave(p["programme"], HAZY)
            return
        each = patrol.visit_minutes(p["minutes"] or 0)
        total = each * (p.get("panels") or 1)
        if not self.take(p["programme"], p["in_clear"], total, p["command"], why,
                         panel=each if p.get("mosaic") else None):
            self.leave(p["programme"], f"needs {total:g} min with its GoTos, cannot finish in the clear time left")

    def watches(self, discovery):
        """The programmes inside a watch window tonight."""
        import patrol
        for p in discovery:
            if _watched(p) and p.get("in_clear"):
                why = "inside a watch window tonight" + (f"; {HAZY}" if self.fog and photometry(p["command"]) else "")
                if not self.take(p["programme"], p["in_clear"], patrol.visit_minutes(p["minutes"] or 10), p["command"], why):
                    self.leave(p["programme"], "no clear time left")

    def second_looks(self, discovery, followups):
        """The programmes whose field holds a candidate seen on more than one night."""
        import patrol
        for p in discovery:
            held = [f for f in followups if f["programme"] == p["programme"]]
            if not held or not p.get("in_clear") or p["programme"] in self.taken:
                continue
            if p.get("mosaic"):
                # The panels that fit are chosen by their own priority and may
                # not hold the candidate: its panel alone, longer, first.
                for field in dict.fromkeys(f["field"] for f in held):
                    why = "a second look at " + ", ".join(f"{f['candidate']} (seen on {f['nights']} nights)"
                                                         for f in held if f["field"] == field)
                    if not self.take(field, p["in_clear"], patrol.visit_minutes(FOLLOW_MINUTES),
                                     f"./ty patrol {field} --minutes {FOLLOW_MINUTES}", why):
                        self.leave(field, "no clear time left")
            else:
                self.programme(p, "a second look at " + ", ".join(f"{f['candidate']} (seen on {f['nights']} nights)"
                                                                 for f in held))

    def leads(self, research):
        """The research leads up tonight."""
        import patrol
        for lead in (research or {}).get("observe_tonight") or []:
            if self.fog:
                self.leave(lead["star"], HAZY)
                continue
            why = f"research lead, {lead['verdict']}: " + "; ".join(lead.get("why_interesting") or [])
            if not self.take(lead["star"], self.clear, patrol.visit_minutes(10), lead["command"], why):
                self.leave(lead["star"], "no clear time left")

    def the_rest(self, discovery):
        """The other programmes, in the order their fields come best."""
        for p in discovery:
            if p["programme"] in self.taken or any(s["what"] == p["programme"] for s in self.left):
                continue
            if not p.get("in_clear"):
                self.leave(p["programme"], "not up while clear" if p.get("window") else "not up tonight")
                continue
            self.programme(p, f"last run {p['last_run']:%d %b}" if p.get("last_run") else "never run")


def _watched(p):
    return any(w.get("tonight") for w in p.get("watch") or [])


def recommend(discovery, clear, research=None, fog=False, now=None, is_ready=True, marginal=False,
              followups=()):
    """What to do with tonight's clear spell, in order, said before the
    detail. The plan starts from now, not from the forecast: the later of
    the clear spell's start and `now`. Setting up is not counted: cooling and
    carrying out are done before dark, and the checks take 10 to 15 minutes
    (the owner, 20 December 2026). On a marginal night SLACK of the
    spell is left unplanned. Then: a programme inside a watch window
    tonight first; then a programme whose field holds a candidate seen on
    more than one night (`followups`: {"candidate", "nights",
    "programme"}), since a second clear look settles it; then a research
    lead up tonight (docs/discovery.md, "What the project is for"); then
    the programmes in the order their fields come best, each only if it
    can finish in the time left (a mosaic takes the panels that fit). Each
    field costs patrol.visit_minutes: its capped capture and the GoTo and
    plate solve, each mosaic panel too. With fog forecast a brightness
    measurement (photometry()) is left out unless a watch window makes
    tonight count, and then it says so. Returns {"clear_minutes", "from",
    "ready", "steps": [{"what", "start", "minutes", "command", "why"}],
    "left_out": [{"what", "why"}], "note"}. With no clear spell, or none
    left, there are no steps and the note says to go by the sky itself.
    3 November 2026: the outlook listed every programme for a one-hour
    spell and chose none; then, asked at 23:00 with nothing set up, it
    said start at 23:00 and filled all sixty minutes."""
    if not clear:
        return {"clear_minutes": None, "from": None, "ready": is_ready, "steps": [], "left_out": [],
                "note": "no clear spell forecast: if the sky is clear where the telescope is, go by each "
                        "programme's best time"}
    begin = clear[0]
    if now is not None:
        begin = max(begin, now)
    usable = (clear[1] - begin).total_seconds() / 60
    finish = clear[1] - timedelta(minutes=max(SLACK_MIN, SLACK * usable) if marginal else 0)
    out = {"clear_minutes": round((clear[1] - clear[0]).total_seconds() / 60), "from": begin, "ready": is_ready,
           "steps": [], "left_out": [], "note": None}
    if finish <= begin:
        out["note"] = (f"the clear spell ({clear[0]:%H:%M}-{clear[1]:%H:%M}) is "
                       + ("over" if now is not None and now >= clear[1] else "too short from now")
                       + " to finish anything"
                       + ": if the sky is clear where the telescope is, go by the sky itself")
        return out
    # What other projects ask for is weighed in the evening's talk, never placed here.
    discovery = [p for p in discovery if not p.get("request")]
    plan = _Plan(clear, begin, finish, fog)
    plan.watches(discovery)
    plan.second_looks(discovery, followups)
    plan.leads(research)
    plan.the_rest(discovery)
    out.update(steps=plan.steps, left_out=plan.left)
    return out


def followups(discovery, found=None):
    """The open candidates seen on more than one night, each with the
    programme whose fields hold it: a second clear look at the field
    settles it, which is worth more than a routine patrol elsewhere."""
    import tomllib
    import candidates as book
    found = candidates()["candidates"] if found is None else found
    holds = {}
    for p in discovery:
        path = PROGRAMMES / f"{p['programme']}.toml"
        if path.exists():
            for field in programme_fields(p["programme"], tomllib.loads(path.read_text(encoding="utf-8"))):
                holds.setdefault(_key(field), p["programme"])
    return [{"candidate": k["id"], "field": k["field"], "nights": book.nights_seen(k),
             "programme": holds[_key(k["field"])]}
            for k in found if book.nights_seen(k) > 1 and _key(k["field"]) in holds]


def alternatives(big, rec, clear, most=2):
    """Big targets up in the time the plan has, for a change from the
    patrols or if the person would rather look than search: the first
    `most` of best_tonight whose window overlaps it and that no step
    already images."""
    if not clear or not rec.get("from"):
        return []
    imaged = {s["what"].split("-")[0].upper() for s in rec["steps"]}
    out = []
    for b in big:
        window = b.get("window") or [None, None]
        if b["id"].upper() in imaged or not window[0] or window[1] < rec["from"] or window[0] > clear[1]:
            continue
        out.append({"what": b["id"] + (" with " + ", ".join(b["with"]) if b.get("with") else ""),
                    "about": b["what"], "size": f"{b['panels']} mosaic" if b.get("panels")
                    else f"{b['frame_share']:g} of the frame", "best": b["best_time"],
                    "new": not b.get("nights_imaged")})
        if len(out) == most:
            break
    return out


def _airports():
    """The nearby airports' cloud reports now (clouds.airport_lines), or None
    if none came: what the sky is doing upwind, beside the forecast."""
    import clouds
    try:
        return clouds.airport_lines(config.load()["site"])
    except Exception:     # noqa: BLE001 - a broken feed must not take the plan with it
        return None


def night(demo=False):
    """Tonight in brief: the verdict, when it is dark and clear, the Moon,
    and the discovery programmes' fields first, then the best targets;
    recommendation (recommend()) is what to do with the clear spell."""
    rep = _report(demo)
    w = rep["weather"]
    clear = clear_spell(w)
    research = _safe_research(demo)
    discovery = in_the_clear(discovery_tonight(demo), clear)
    big = big_targets(rep, data=None if not demo else config.DATA)
    now = None if demo or not clear else datetime.now(clear[0].tzinfo)
    try:
        held = followups(discovery, [] if demo else None)
    except Exception:     # noqa: BLE001 - a broken candidate book must not take the plan with it
        held = []
    rec = recommend(discovery, clear, research, fog=foggy(w, clear), now=now, is_ready=demo or ready(),
                    marginal=bool(w) and w["verdict"] != "GO", followups=held)
    rec["alternatives"] = alternatives(big, rec, clear)
    try:
        rec["in_progress"] = in_progress(rep, data=None if not demo else config.DATA)
    except Exception:     # noqa: BLE001 - a bad frame folder must not take the plan with it
        rec["in_progress"] = []
    return {
        "site": rep["site"], "date": rep["date"],
        "verdict": w["verdict"] if w else None,
        "clear_window": clear,
        "clear_hours": w["clear_hours"] if w else None,
        "mean_cloud_percent": w["mean_cloud"] if w else None,
        "notes": w["notes"] if w else ["no forecast available"],
        "sunset": rep["sunset"], "sunrise": rep["sunrise"],
        "darkness": {"level": rep["dark_level"], "start": rep["dark_start"], "end": rep["dark_end"],
                     "hours": rep["dark_hours"]},
        "moon": rep["moon"],
        "sky_brightness_mag_arcsec2": (rep["light_pollution"] or {}).get("sqm"),
        "spot": None if demo else config.SPOT,
        "skyline_measured": bool(_site(demo)["horizon"].get("skyline")),
        "airports": None if demo else _airports(),
        "recommendation": rec,
        "discovery": discovery,
        "best_now": [_target(t) for t in rep["targets"] if t["now"]][:3],
        "best_tonight": big,
        "other_fields": other_fields(rep, data=None if not demo else config.DATA),
        "supernovae": [dict(_target(s), mag=s["mag"], type=s["type"], last_seen=s["last_seen"], peak_mag=s["peak_mag"])
                       for s in rep.get("supernovae", [])],
        "transients": [dict(_target(s), mag=s["mag"], type=s["type"], discovered=s["discovered"], by=s["by"], host=s["host"])
                       for s in rep.get("transients", [])],
        "campaigns": [dict(_target(c), section=c["section"], priority=c["priority"], var_type=c["var_type"],
                           range=c["range"], cadence_days=c["cadence_days"],
                           days_since_measured=c["days_since_measured"], overdue=c["overdue"], note=c["note"],
                           link=c["link"])
                      for c in rep.get("campaigns", [])],
        "papers": rep.get("papers", []),
        "news": rep.get("news", []),
        "sources": rep.get("sources", []),
        "research": research,
        # The camera in use, its light path, filters and calibration, which
        # programmes its science is ready for, and what to commission first.
        "instrument": _safe_instrument(demo),
    }


def _instrument_summary():
    """The camera in use in a few fields, for capabilities()."""
    r = _safe_instrument()
    if "error" in r:
        return r
    return {"name": r["camera"]["name"], "train": r["train"]["name"],
            "focal_length_mm": r["train"]["focal_length_mm"], "filters": [b["filter"] for b in r["filters"]],
            "science_ready": [p["programme"] for p in r["programmes"] if p["state"] == "ready"],
            "commissioning_owed": [s["step"] for s in r["commissioning"]], "warnings": r["warnings"]}


def _safe_instrument(demo=False):
    """instrument.readiness(), or why it could not be had: the night's plan
    never fails for it. The demo's is the example's 183C."""
    try:
        import instrument
        return instrument.readiness(config.example() if demo else None)
    except Exception as problem:     # noqa: BLE001 - a help, never the plan's end
        return {"error": f"{problem.__class__.__name__}: {problem}"}


def _safe_research(demo):
    """research_tonight, or why it could not be had: the night's plan never
    fails for the archive's sake."""
    try:
        return research_tonight(demo)
    except Exception as problem:     # noqa: BLE001 - a broken record must not take the plan with it
        return {"error": f"{type(problem).__name__}: {problem}", "waiting": None, "to_recheck": None,
                "unexplained": None, "papers_unread": None, "intriguing": [], "observe_tonight": [],
                "next_waiting": []}


def tonight_event(n, darkness, now=None):
    """Whether a sky event (in-the-sky.org) falls between now and the end
    of tonight's darkness: tomorrow's conjunction is not tonight's."""
    try:
        when = datetime.fromisoformat(n["when"])
        end = darkness["end"]
        now = now or datetime.now(end.tzinfo if end else None)
        if when.tzinfo is None and end is not None:
            when = when.replace(tzinfo=end.tzinfo)
        return now - timedelta(hours=1) <= when <= (end or now + timedelta(hours=12))
    except (KeyError, TypeError, ValueError):
        return False


def wants_science():
    """False for someone who has said they came for something else: the discovery programmes are then not theirs to be told about."""
    import onboard
    return (onboard.kept().get("about") or {}).get("goal") in (None, "science")


def outlook(demo=False, tonight=None, open_candidates=None):
    """Tonight's outlook as short plain text, for "what's interesting
    tonight?": what to look at through the telescope, from now. The plan
    first (recommendation(): from when it can start, one preferred order,
    then the big targets as the other choice), then the sky, the
    candidates worth a second look, and only what is up tonight: a
    research lead that can be watched, supernovae, events today, AAVSO
    priority stars as a count. The research queue and the papers are
    `ty research`, not here (3 November 2026: the answer read as a
    research bulletin and took too long). Reads files and the planner,
    as ./ty night."""
    import candidates as book
    t = night(demo) if tonight is None else tonight
    hm = lambda x: f"{x:%H:%M}" if x else "--:--"   # noqa: E731
    out = []
    rec = t.get("recommendation") or {}
    clear = (f"clear {hm(t['clear_window'][0])}-{hm(t['clear_window'][1])}" if t["clear_window"] else "no clear spell")
    inst = t.get("instrument") or {}
    if inst.get("camera"):
        # What the equipment in use is ready for comes first: a new camera's
        # first nights are commissioning, and a patrol without a reference
        # from this camera only makes one.
        c, tr = inst["camera"], inst["train"]
        out.append(f"KIT: {c['name']} through {tr['name']}, {tr['focal_length_mm']:g} mm, "
                   f"{tr['field_deg'][0]:g} x {tr['field_deg'][1]:g} deg"
                   + (f", filters {', '.join(b['filter'] for b in inst['filters'])}" if inst["filters"] else ""))
        for w in inst.get("warnings") or []:
            out.append(f"  ! {w}")
        not_ready = [p for p in inst["programmes"] if p["state"] != "ready"]
        if not_ready and wants_science():
            # "blocked" stops the analysis, not the observing: frames taken tonight are
            # calibrated once the darks exist (12 December 2026: read as "no science tonight").
            out.append("  science: " + "; ".join(f"{p['programme']} {p['state']}" for p in not_ready)
                       + (" (analysis waits for the missing calibration; observing does not)"
                          if any(p["state"] == "blocked" for p in not_ready) else ""))
        for s in (inst.get("commissioning") or [])[:3] if wants_science() else ():      # what the science needs, at the patrols' own settings
            out.append(f"  FIRST {s['step']}{'' if s['needs_sky'] else ' (no sky needed)'}: {s['command']}")
    elif inst.get("error"):
        out.append(f"KIT: not read ({inst['error']})")
    if rec.get("steps"):
        planned = sum(s["minutes"] for s in rec["steps"])
        setup = "" if rec.get("ready", True) else " (nothing set up now)"
        out.append(f"PLAN from {hm(rec['from'])}{setup}; {clear}, {planned:g} min of it planned:")
        for s in rec["steps"]:
            out.append(f"  {hm(s['start'])} {s['what']}, {s['minutes']:g} min ({s['why']}): {s['command']}")
    else:
        out.append(f"PLAN: {rec.get('note') or 'nothing fits'}")
    for p in t.get("discovery") or []:
        if p.get("request") and p.get("window"):
            out.append(f"ASKED FOR, not in the plan until agreed: {p['programme']} (from {p['request']}): {p['why']}, "
                       f"up {hm(p['window'][0])}-{hm(p['window'][1])}, {p['minutes']:g} min; {p['rationale']} {p['command'] or 'No command'}"
                       + "".join(f"; OWED: {o}" for o in p.get("owed") or []))
    for a in rec.get("alternatives") or []:
        out.append(f"  OR {a['what']}: {a['about']}; {a['size']}, best {hm(a['best'])}"
                   + ("; new" if a["new"] else "; adds to its stack"))
    for p in rec.get("in_progress") or []:
        made = ", ".join(f"{m} min {b}" for b, m in p["minutes"].items())
        more = f"; wants {'; '.join(p['wants'])}" if p["wants"] else ""
        out.append(f"  IN PROGRESS {p['id']}" + (f" ({p['name']})" if p['name'] else "") + f": {made}{more}; best {hm(p['best_time'])}")
    if rec.get("left_out"):
        out.append("  not tonight: " + "; ".join(f"{s['what']} ({s['why']})" for s in rec["left_out"]))
    moon = t["moon"]
    moon_words = (f"Moon {moon['illumination']}%" + (f", rises {hm(moon['rise'])}" if moon.get("rise") else "")
                  + (f", sets {hm(moon['set'])}" if moon.get("set") else ""))
    out.append(f"SKY: {t['verdict']}, {clear}, {t['mean_cloud_percent']}% cloud; dark {hm(t['darkness']['start'])}-"
               f"{hm(t['darkness']['end'])}; {moon_words}; " + "; ".join(t["notes"]))
    out.append("  if this is being looked at in advance and the cloud is patchy or unclear, make your best guess and "
               "recommend looking at the radar and satellite closer to the time")
    for line in t.get("airports") or []:
        out.append(f"AIRPORT NOW: {line}")
    found = candidates()["candidates"] if open_candidates is None else open_candidates
    again = [k for k in found if book.nights_seen(k) > 1]
    planned = " ".join(s["why"] for s in rec.get("steps") or [])
    for k in again:
        out.append(f"CANDIDATE: {k['id']} in {k['field']}, found by the search on {book.nights_seen(k)} nights"
                   + ("; in the plan" if k["id"] in planned else "; its field is not in the plan tonight"))
    rs = t.get("research") or {}
    for row in rs.get("observe_tonight", []):
        out.append(f"LEAD UP TONIGHT: {row['star']} ({row['verdict']}), best {row['best']}: "
                   + "; ".join(row.get("why_interesting") or []) + f": {row['command']}")
    for s in t["supernovae"]:
        out.append(f"SUPERNOVA: {s['id']} in {s['name']} ({s['type']}), mag {s['mag']:g} on {s['last_seen']}, "
                   f"best {hm(s['best_time'])} {s['direction']}")
    for s in t.get("transients") or []:
        out.append(f"NEW TRANSIENT: {s['id']} ({s['type']}{', in ' + s['host'] if s['host'] else ''}), mag {s['mag']:g} when found on {s['discovered']}, "
                   f"best {hm(s['best_time'])} {s['direction']}")
    for n in t.get("news") or []:
        if n.get("kind") == "event" and tonight_event(n, t["darkness"]):
            out.append(f"EVENT: {n['title']}")
    if t["campaigns"]:
        band = (inst.get("photometry_band") or {})
        if band and not band.get("v_campaigns", True):
            out.append(f"AAVSO: {len(t['campaigns'])} priority stars ask for V; this camera measures in "
                       f"{band['band']}: not for V campaigns until a transformation is measured")
        else:
            out.append(f"AAVSO: {len(t['campaigns'])} priority stars this camera can measure (./ty night lists them)")
    for s in t.get("sources") or []:
        if s.get("state") in ("stale", "unavailable"):
            out.append(f"STALE: {s['source']}, data from {s.get('fetched') or 'never'}")
    if not t["skyline_measured"]:
        out.append("SKYLINE: not measured at this spot")
    return "\n".join(out)


def targets(limit=10, kind=None, now=False, demo=False, rep=None):
    """The best targets tonight, best first; `rep`, a report other than the site's own (publicview.py)."""
    found = (rep or _report(demo))["targets"]
    if kind:
        found = [t for t in found if kind == t["kind"] or kind in t["kind"].replace("+", " ").split()
                 or kind.lower() == t.get("sub", "").lower()]
    if now:
        found = [t for t in found if t["now"]]
    return {"count": len(found), "targets": [_target(t) for t in found[:limit]]}


def target(name, demo=False):
    """One catalogue object: where it is now and whether the mount may go there."""
    site = _site(demo)["site"]
    found = mount.find_target(name)
    hour_angle, dec, altitude = mount.where(found, site)
    out = {"id": found["id"], "name": found.get("name", ""), "kind": found.get("kind", "star"),
           "altitude_deg": round(float(altitude), 1), "hour_angle_hours": round(float(hour_angle) / 15, 3),
           "dec_deg": round(float(dec), 2)}
    # Gary Imm's rating and note, when his Compendium has been fetched.
    if found.get("imm"):
        out.update(rating=found.get("rating"), note=found.get("note", ""), palette=found.get("palette"),
                   aliases=found.get("aliases", []))
    try:
        plan = mount.plan_goto(name, site)
        out["goto"] = {"allowed": True, "pier_side": plan["pier_side"], "warnings": plan["warnings"]}
    except interface.Refusal as refusal:
        out["goto"] = {"allowed": False, "error": refusal.as_error()}
    return out


def _scale():
    """Arcseconds per pixel of the half-size frames: from the last plate solve
    if the camera in use made it through its present light path, else from
    the camera and telescope in the settings."""
    cfg = config.load() if config.FILE.exists() else config.example()
    solved = mount.last_solve(cfg)
    if solved and solved.get("scale"):
        return solved["scale"]
    return config.scale(cfg, 2)      # the camera in use through its train


def _trend(kept, recent=5):
    """How the newest accepted frames compare with the ones before them."""
    if len(kept) < 2 * recent:
        return None
    middle = lambda frames, key: sorted(f[key] for f in frames)[len(frames) // 2]
    before, after = kept[:-recent], kept[-recent:]
    percent = lambda key: round(100 * (middle(after, key) / max(middle(before, key), 1e-6) - 1))
    return {"fwhm_change_percent": percent("fwhm"), "stars_change_percent": percent("stars"),
            "roundness_change": round(middle(after, "roundness") - middle(before, "roundness"), 2)}


def _explain(trend):
    """Put a name to what is going wrong, from which measurements moved."""
    notes = []
    if not trend:
        return notes
    wider, fewer = trend["fwhm_change_percent"], -trend["stars_change_percent"]
    oval = -trend["roundness_change"]
    if fewer >= 30:
        notes.append(f"Star count is down {fewer}%: likely cloud or dew.")
    if oval >= 0.1:
        notes.append(f"Stars are less round (by {oval:.2f}): likely tracking or wind.")
    if wider >= 15 and fewer < 30 and oval < 0.1:
        notes.append(f"Stars are {wider}% wider while their number and shape hold steady: "
                     "likely focus (or seeing), not cloud or tracking.")
    return notes


def discovery_fields():
    """The fields the discovery programmes (programmes/*.toml) point at."""
    import tomllib
    fields = set()
    for path in (config.ROOT / "programmes").glob("*.toml"):
        try:
            target = tomllib.loads(path.read_text(encoding="utf-8")).get("target")
        except (OSError, tomllib.TOMLDecodeError):
            continue
        if target:
            fields.add(target)
    return fields


STOPPED_AFTER = 300     # seconds without a frame after which an unfinished run is taken to have died


def discovery(hours=14, now=None, data=None):
    """Tonight's discovery work, for the status page: every session started
    in the last `hours`, with how far it got and the patrol's answer when
    there is one; the mosaic being patrolled, panel by panel; Tabby's star;
    and the candidates still open. Reads files only."""
    import datetime
    import re
    import mosaic
    base = data or config.DATA
    now = now or time.time()
    watched = discovery_fields()
    sessions = []
    for folder in (base / "frames").glob("*/*"):
        # Only discovery fields: a look at a bright star to focus on is not
        # a search, and "imaged; not searched" for it says nothing (18 October 2026).
        if not (folder.parent.name in watched or re.match(r".+-P\d+$", folder.parent.name)
                or (folder / "patrol.json").exists()):
            continue
        try:
            started = datetime.datetime.strptime(folder.name, "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        if not folder.is_dir() or now - started > hours * 3600 or started > now + 60:
            continue
        run = stacking.run_status(folder) if any(folder.glob("frames.json*")) else {}
        row = {"field": folder.parent.name, "session": folder.name, "started": started,
               "frames": run.get("captured", 0), "kept": run.get("accepted", 0), "planned": run.get("planned"),
               "finished": bool(run.get("finished")) or (folder / "frames.json").exists(),
               # A run with no frame for 5 minutes and no end record died (17 October: a camera hang).
               "stopped": not (run.get("finished") or (folder / "frames.json").exists())
               and run.get("age", 0) > STOPPED_AFTER,
               "summary": None, "unexplained": None, "pictures": []}
        patrolled = folder / "patrol.json"
        if patrolled.exists():
            p = json.loads(patrolled.read_text(encoding="utf-8"))
            row["summary"] = p.get("summary") or []
            row["unexplained"] = (p.get("vet") or {}).get("unexplained")
            row["pictures"] = sorted(q.name for q in folder.glob("patrol-*.png"))
        sessions.append(row)
    sessions.sort(key=lambda r: r["started"])
    mosaics = {}
    for row in sessions:
        found = re.match(r"(.+)-P(\d+)$", row["field"])
        if not found:
            continue
        kept = mosaic.load(found.group(1))
        if not kept:
            continue
        m = mosaics.setdefault(found.group(1), {"name": found.group(1), "columns": kept["columns"],
                                                "rows": kept["rows"], "panels": {}})
        m["panels"][int(found.group(2))] = {"state": "done" if row["summary"] is not None else
                                            "stopped" if row["stopped"] else "now",
                                            "unexplained": row["unexplained"], "session": row["session"]}
    for m in mosaics.values():
        m["panels"] = [dict({"panel": n}, **m["panels"].get(n, {"state": "waiting"}))
                       for n in range(1, m["columns"] * m["rows"] + 1)]
    tabby = None
    watched = base / "frames" / "Tabby" / "starwatch.json"
    if watched.exists():
        nights = [n for n in json.loads(watched.read_text(encoding="utf-8")).get("nights") or []
                  if not n.get("unvalidated")]          # starwatch.stands
        if nights:
            tabby = {"nights": len(nights), "last": nights[-1].get("session"),
                     "mag": round(nights[-1]["mag"], 3) if nights[-1].get("mag") is not None else None,
                     "error": nights[-1].get("scatter")}
    open_ = 0
    for book in (base / "candidates").glob("*.json"):
        open_ += sum(k.get("open", False) for k in json.loads(book.read_text(encoding="utf-8")).get("candidates", []))
    return {"sessions": sessions, "mosaics": list(mosaics.values()), "tabby": tabby,
            "open_candidates": open_}


OLD_READING_S = 12 * 3600     # older than this, a reading is another night's


def _how_old(seconds):
    return f"{seconds / 86400:.0f} days" if seconds >= 2 * 86400 else f"{seconds / 3600:.0f} hours"


def observing(demo=False):
    """One read-only snapshot of everything that bears on the picture: the
    sky, the focus, the tracking and the imaging run, with a plain-words note
    when the measurements point at a cause."""
    import focus
    import tracking
    out = {"sky": {}, "optics": {"focus_state": "unknown"}, "tracking": {},
           "imaging": {"state": "idle"}, "notes": []}
    try:
        weather = _report(demo)["weather"]
        if weather:
            now = min(weather["hours"], key=lambda h: abs(h["time"].timestamp() - time.time()))
            out["sky"] = {"source": "forecast", "verdict": weather["verdict"], "cloud_percent": now["cloud"],
                          "seeing": now["seeing"], "transparency": now["transparency"],
                          "humidity_percent": now["humidity"],
                          "dew_margin_c": round(now["temp"] - now["dew_point"], 1)}
            if out["sky"]["dew_margin_c"] < 2:
                out["notes"].append("Air is within 2°C of the dew point: optics may fog.")
    except Exception as problem:   # no forecast must not hide the rest
        out["sky"] = {"error": str(problem)}

    reading = json.loads(focus.FOCUS_FILE.read_text(encoding="utf-8")) if focus.FOCUS_FILE.exists() else None
    # The hand aid's reading, or the newest check after a motor's focus where that is later: a focus an hour old was called 24 days old
    # (1 January 2027).
    checked = next((r for r in reversed(list(records.lines(focus.RUNS_FILE))) if r.get("checked_hfr")), None)
    soft = records.read(focus.SOFT_FILE, empty=None)
    if soft and soft.get("hfr") and soft["saved"] > (checked or {}).get("saved", 0):
        checked = {"checked_hfr": soft["hfr"], "saved": soft["saved"]}
    if checked and checked["saved"] > (reading or {}).get("saved", 0):
        best = round(focus.usual_best() / focus.arcsec_per_pixel(), 2)
        reading = {"hfr": checked["checked_hfr"], "best_hfr": best, "saved": checked["saved"], "good": checked["checked_hfr"] <= focus.GOOD_ENOUGH * best}
    if reading:
        good = reading.get("good", reading["hfr"] <= 1.1 * reading["best_hfr"])
        out["optics"] = {**{k: reading[k] for k in ("hfr", "best_hfr", "stars") if k in reading},
                         "age_s": round(time.time() - reading["saved"]), "focus_state": "good" if good else "soft"}
        if out["optics"]["age_s"] > OLD_READING_S:
            out["notes"].append(f"The focus reading is {_how_old(out['optics']['age_s'])} old: "
                                "it says nothing about the focus now.")

    if mount.DRIFT_FILE.exists():
        model = tracking.Model(mount.DRIFT_FILE)
        out["tracking"]["dec_creep_arcsec_s"] = model.creep
        if model.observations:
            out["tracking"]["natural_dec_drift_arcsec_s"] = round(model.observations[-1]["rate"], 2)
        out["tracking"]["polar_error"] = model.polar

    try:
        run = session()
    except interface.Refusal:
        return out
    log = stacking.read_log(ROOT / run["folder"])
    kept = [f for f in log if f["accepted"]]
    out["imaging"] = {k: run.get(k) for k in ("state", "name", "captured", "accepted",
                                              "acceptance_rate", "median_fwhm", "reasons")}
    out["imaging"]["age_s"] = run.get("age")
    if (run.get("age") or 0) > OLD_READING_S:
        out["notes"].append(f"The newest imaging run ({run['name']}) ended {_how_old(run['age'])} ago: "
                            "its figures, the drift among them, are not tonight's.")
    trend = _trend(kept)
    if trend:
        out["imaging"]["trend"] = trend
    # How fast the stars slide across the frame, from the shifts the stacker
    # measured; the median step ignores the jump at a re-centre.
    timed = [f for f in kept if f.get("taken") and f.get("shift")][-20:]
    steps = [((b["shift"][0] - a["shift"][0]) ** 2 + (b["shift"][1] - a["shift"][1]) ** 2) ** 0.5
             / (b["taken"] - a["taken"]) for a, b in zip(timed, timed[1:]) if b["taken"] > a["taken"]]
    if steps:
        drift = sorted(steps)[len(steps) // 2] * _scale()
        out["tracking"]["drift_arcsec_s"] = round(drift, 2)
        out["tracking"]["max_recommended_exposure_s"] = round(tracking.exposure_limit(drift), 1)
    if run["state"] == "capturing":
        out["notes"] += _explain(trend)
        if run["captured"] >= 10 and run["acceptance_rate"] < 0.5:
            why = next(iter(run["reasons"]), "no reason recorded")
            out["notes"].append(f"Only {100 * run['acceptance_rate']:.0f}% of frames kept; "
                                f"mostly: {why}.")
    return out


def context(demo=False):
    """A short plain-text briefing for a model starting a session."""
    caps, now = capabilities(), status()
    lines = [f"telescopeyoke {VERSION}", "",
             "What a night is for is the person's choice: ask, unless their CLAUDE.local.md says. On the "
             "owner's rig it is discovery first (docs/discovery.md): new transients and novae, strange stars "
             "(Tabby's star, dippers), a research lead this telescope can watch tonight before a routine "
             "patrol; plan that with ./ty night and the discovery-night skill. Someone else's may be deep-sky "
             "pictures, transits, the Moon and planets. On a cloudy day, the cloudy-day skill.", ""]
    import nina
    theirs = [] if demo or config.DEMO else nina.doing()
    if theirs:
        lines += ["N.I.N.A. is running here and has the equipment (./ty nina only reads it):", *(f"  {one}" for one in theirs), ""]
    try:
        tonight = night(demo)
        window = ""
        if tonight["clear_window"]:
            window = f" Clear from {tonight['clear_window'][0]:%H:%M}, {tonight['clear_hours']} h."
        lines += ["Night:", f"  {tonight['verdict'] or 'no forecast'}.{window}",
                  f"  Dark {tonight['darkness']['start']:%H:%M}-{tonight['darkness']['end']:%H:%M}; "
                  f"Moon {tonight['moon']['illumination']}% lit.", ""]
        where = f"Spot: {tonight['spot'] or 'not named'}"
        lines += [where + ("; skyline measured." if tonight["skyline_measured"] else
                           "; NO SKYLINE MEASURED HERE: windows go by the lowest altitude alone. "
                           "Measure it first: ./ty horizon --trace --daylight."), ""]
        # The night is for discovery first (docs/discovery.md): plan from these.
        lines += ["Discovery tonight (programmes/, best first):"]
        for p in tonight["discovery"]:
            when = (f"up {p['window'][0]:%H:%M}-{p['window'][1]:%H:%M}, best {p['best_time']:%H:%M} "
                    f"at {p['best_altitude_deg']:.0f} deg {p['direction']}" if p["window"]
                    else "not up in darkness")
            if tonight["clear_window"]:
                when += (f"; in the clear {p['in_clear'][0]:%H:%M}-{p['in_clear'][1]:%H:%M}, "
                         f"go about {p['best_in_clear']:%H:%M}" if p["in_clear"] else "; NOT up while clear")
            length = f"{p['minutes']} min{' a panel' if p['mosaic'] else ''}"
            last = f"last run {p['last_run']:%d %b %H:%M}" if p.get("last_run") else "never run"
            lines += [f"  {p['programme']} ({p['field']}, {length}): {when}; {last}; {p['command']}"]
        lines += [""]
        for s in tonight["supernovae"]:
            lines += [f"Supernova: {s['id']} in {s['name']}, mag {s['mag']:g} ({s['last_seen']}), "
                      f"best {s['best_time']:%H:%M} at {s['best_altitude_deg']:.0f} deg {s['direction']}"]
        if tonight["supernovae"]:
            lines += [""]
        if tonight["best_now"]:
            lines += ["Best now: " + ", ".join(f"{t['id']} ({t['score']:.0f})"
                                               for t in tonight["best_now"]), ""]
        rs = tonight.get("research") or {}
        if rs.get("error"):
            lines += [f"Research: unavailable ({rs['error']})", ""]
        elif not demo:
            cover = "; ".join(f"{x['survey']} {x['covered_percent']}%" for x in rs.get("surveys", [])
                              if x.get("covered_percent") is not None)
            lines += ["Research (./ty research, docs/research/README.md):",
                      f"  {rs['waiting']} lead(s) waiting, {rs['to_recheck']} to ask again, {rs['unexplained']} "
                      f"unexplained after the checks; {rs['papers_unread']} paper(s) unread." + (f" Covered: {cover}."
                                                                                                if cover else "")]
            for row in rs.get("intriguing", []):
                tier = f" ({row['tier']})" if row.get("tier") else ""
                lines += [f"  {row['star']}: {row['verdict']}{tier}: " + "; ".join(row["why_interesting"])]
            for row in rs.get("observe_tonight", []):
                lines += [f"  UP TONIGHT: {row['star']} ({row['verdict']}), {row['dark_hours_up']:g} dark hours, "
                          f"best {row['best']}: {row['command']}"]
            lines += [""]
    except Exception as problem:   # the briefing should survive a planner failure
        lines += [f"Night: unavailable ({problem})", ""]
    lines += ["Hardware:",
              f"  Mount {now['mount']['state']}; camera {now['camera']['state']}; "
              f"plate solver {now['solver']['state']}.", ""]
    run = now["imaging"]
    if run["target"]:
        lines += ["Imaging:", f"  {run['target']}: {run['state']}, {run['captured']} frames, "
                              f"{run['accepted']} accepted.", ""]
    try:
        notes = observing(demo)["notes"]
    except Exception:
        notes = []
    if notes:
        lines += ["Worth knowing:"] + [f"  {note}" for note in notes] + [""]
    limits = caps["motion"]["limits"]
    lines += ["Constraints:",
              f"  Motion is {'LOCKED' if caps['motion']['locked'] else 'not locked'}; a person must "
              "ask for each move.",
              f"  Minimum altitude {limits['min_altitude_deg']} degrees; at most "
              f"{limits['max_hour_angle_hours']} h from the meridian.",
              "  Check any move first with: ty mount goto NAME --dry-run --json"]
    return "\n".join(lines)
