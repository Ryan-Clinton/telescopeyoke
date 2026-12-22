#!/usr/bin/env python3
"""The observatory's record in figures, every night kept, failures counted:
nights, frames taken and kept, hours kept by target and filter, the longest
guided exposure kept, guiding RMS night by night, the guider's restarts and
the patrols' depth.

    ./ty stats                   every night kept
    ./ty stats --since 2026-11-04
    ./ty stats --json

It only reads what the runs wrote: each session's frames.jsonl and
session.json, every kept frame's header (exposure, filter, camera, guided and
its mode), the guide
logs (frames/guide/guide-DATE.jsonl), the cloud scores kept at each
night's end (cache/sky_scores/, clouds.py --scores 1 --keep), the guider's restarts
(frames/guide/restarts.jsonl, kept from 23:00 on 5 December 2026; earlier restarts
are only in the night records) and depth.json. A figure nothing records is
null, never estimated, and kept frames of unknown exposure are counted apart.
Every session folder counts, one that never took a frame too; the loose
frames of 3-4 October, from before sessions had folders, do not.
"""
import argparse
import math
import re
import statistics
from datetime import date, datetime

import config
import history
import interface
import outcome
import records

GUIDE = config.DATA / "frames" / "guide"


HEADER_KEYS = ("EXPTIME", "GUIDED", "GUIDEMOD", "FILTER", "INSTRUME")


def header(path):
    """The few cards stats needs from a frame, read from its first bytes as
    text (every header card is 80 characters): astropy takes 40 s over
    every frame kept, this a few. {} when the file cannot be read."""
    try:
        with open(path, "rb") as f:
            raw = f.read(5 * 2880)
    except OSError:
        return {}
    out = {}
    for i in range(0, len(raw) - 79, 80):
        card = raw[i:i + 80].decode("ascii", "replace")
        key = card[:8].strip()
        if key in HEADER_KEYS and key not in out and card[8:10] == "= ":
            value = card[10:]
            if value.lstrip().startswith("'"):
                value = value.split("'")[1].strip()
            else:
                value = value.split("/")[0].strip()
                value = {"T": True, "F": False}.get(value, value)
                try:
                    value = float(value) if not isinstance(value, bool) else value
                except ValueError:
                    pass
            out[key] = value
    return out


def is_patrol(field):
    """A nova patrol's field (purpose nova-patrol), not a star watched for
    its light or another programme's target."""
    return outcome.programme_for(field)[1].get("purpose") == "nova-patrol"


def sessions(since=None):
    """Each session's figures, oldest first: every session folder, those that
    never took a frame included; each kept frame's exposure, filter and
    guiding from its own header."""
    out = []
    for folder in sorted((config.DATA / "frames").glob("*/*/")):
        night = history.session_night(folder)
        if night is None or (since and night < since) or not (
                (folder / "session.json").exists() or (folder / "frames.jsonl").exists()):
            continue
        plan = outcome._json(folder / "session.json") or {}
        log = outcome.frames_log(folder)
        kept_s, unknown, guided, filters, modes, camera = 0.0, 0, [], set(), set(), None
        kept = [f for f in log if f.get("accepted")]
        for f in kept:
            h = header(folder / f"light-{f.get('index', 0):04d}.fits") if f.get("index") else {}
            exposure = h.get("EXPTIME") if isinstance(h.get("EXPTIME"), float) else plan.get("exposure")
            if exposure:
                kept_s += exposure
            else:
                unknown += 1
            if h.get("FILTER"):
                filters.add(h["FILTER"])
            camera = camera or h.get("INSTRUME")
            if h.get("GUIDED") is True and exposure:
                guided.append(exposure)
                if h.get("GUIDEMOD"):
                    modes.add(h["GUIDEMOD"])
        depth = (outcome._json(folder / "depth.json") or {}).get("completeness", {}).get("all", {}).get("mag_50")
        out.append({"night": night.isoformat(), "field": folder.parent.name,
                    "filter": "/".join(sorted(filters)) or None, "camera": camera,
                    "taken": len(log), "kept": len(kept), "kept_h": round(kept_s / 3600, 3),
                    "kept_unknown_exposure": unknown, "longest_guided_s": max(guided, default=None),
                    "guide_modes": sorted(modes), "depth_g": depth, "patrol": is_patrol(folder.parent.name)})
    return out


def guiding(since=None):
    """RA and Dec RMS (arcseconds) over every guided guide frame, night by
    night, from the guide logs."""
    nights = {}
    for path in sorted(GUIDE.glob("guide-*.jsonl")):
        for row in records.lines(path):
            mid = (row.get("time") or {}).get("mid")
            if row.get("state") != "guiding" or row.get("ra_err") is None or not mid:
                continue
            night = history.night_of(datetime.fromtimestamp(mid))
            if since and night < since:
                continue
            nights.setdefault(night.isoformat(), []).append((row["ra_err"], row["dec_err"], mid))
    out = []
    for night, rows in sorted(nights.items()):
        n = len(rows)
        out.append({"night": night, "frames": n,
                    "ra_rms": round(math.sqrt(sum(r[0] ** 2 for r in rows) / n), 2),
                    "dec_rms": round(math.sqrt(sum(r[1] ** 2 for r in rows) / n), 2)})
    return out


def restarts(since=None):
    """The guider's restarts the run made, and how many reached guiding."""
    rows = [r for r in records.lines(GUIDE / "restarts.jsonl") if r.get("time")] \
        if (GUIDE / "restarts.jsonl").exists() else []
    rows = [r for r in rows if not since or history.night_of(datetime.fromtimestamp(r["time"])) >= since]
    return {"tried": len(rows), "guiding_again": sum(1 for r in rows if r.get("guiding")),
            "recorded_from": "2026-12-05 23:00"}


def scores_kept(since=None):
    """The cloud score files kept (cache/sky_scores/YYYYMMDD-HHMM.txt), of
    nights from `since`."""
    out = []
    for path in sorted((config.DATA / "cache" / "sky_scores").glob("*.txt")):
        try:
            night = history.night_of(datetime.strptime(path.stem, "%Y%m%d-%H%M"))
        except ValueError:
            continue
        if not since or night >= since:
            out.append(path.name)
    return out


def scores_summary(names):
    """The summary of a kept score file (its lines after the forecast-by-
    forecast ones: each kind's tally, the arrival error, and each source
    right or wrong by lead time), or []."""
    if not names:
        return []
    lines = (config.DATA / "cache" / "sky_scores" / names[0]).read_text(encoding="utf-8").splitlines()[1:]
    return [line for line in lines if not re.match(r"\d{1,2} [A-Z][a-z]{2} \d\d:\d\d ", line)]


def figures(since=None):
    rows = sessions(since)
    by = {}
    for r in rows:
        if r["kept_h"]:
            key = f"{r['field']} {r['filter'] or 'no filter'}"
            by[key] = round(by.get(key, 0) + r["kept_h"], 2)
    nights = sorted({r["night"] for r in rows})
    patrols = [r for r in rows if r["patrol"]]
    depths = sorted(r["depth_g"] for r in patrols if r["depth_g"] is not None)
    return {
        "since": since.isoformat() if since else None,
        "nights": len(nights),
        "nights_nothing_kept": sum(1 for n in nights if not any(r["kept"] for r in rows if r["night"] == n)),
        "first_night": nights[0] if nights else None, "last_night": nights[-1] if nights else None,
        "sessions": len(rows),
        "sessions_no_frames": sum(1 for r in rows if not r["taken"]),
        "frames_kept_unknown_exposure": sum(r["kept_unknown_exposure"] for r in rows),
        "frames_taken": sum(r["taken"] for r in rows),
        "frames_kept": sum(r["kept"] for r in rows),
        "hours_kept": round(sum(r["kept_h"] or 0 for r in rows), 1),
        "hours_kept_by_target": dict(sorted(by.items(), key=lambda kv: -kv[1])),
        "targets": len({r["field"] for r in rows if r["kept"]}),
        "longest_guided_kept_s": max((r["longest_guided_s"] for r in rows if r["longest_guided_s"]), default=None),
        "guiding": [dict(g, modes=sorted({m for r in rows if r["night"] == g["night"] for m in r["guide_modes"]}))
                    for g in guiding(since)],
        "guider_restarts": restarts(since),
        "cloud_scores_kept": scores_kept(since),
        "cloud_scores_latest": scores_summary(scores_kept(since)[-1:]),
        "patrols": {"sessions": len(patrols), "with_depth": len(depths),
                    "depth_g_median": round(statistics.median(depths), 2) if depths else None},
    }


def words(f, say=print):
    if not f["nights"]:
        say("No nights kept yet.")
        return
    share = f["frames_kept"] / f["frames_taken"] if f["frames_taken"] else 0
    say(f"{f['nights']} nights from {f['first_night']} to {f['last_night']} "
        f"({f['nights_nothing_kept']} kept nothing), {f['sessions']} sessions "
        f"({f['sessions_no_frames']} took no frame), {f['targets']} targets.")
    say(f"Frames: {f['frames_taken']} taken, {f['frames_kept']} kept ({share:.0%}), {f['hours_kept']} h kept"
        + (f" ({f['frames_kept_unknown_exposure']} kept frames of unknown exposure not in the hours)."
           if f["frames_kept_unknown_exposure"] else "."))
    if f["longest_guided_kept_s"]:
        say(f"Longest guided exposure kept: {f['longest_guided_kept_s']:g} s.")
    say("Hours kept, most first:")
    for key, hours in list(f["hours_kept_by_target"].items())[:10]:
        say(f"  {key}: {hours:g} h")
    if f["guiding"]:
        say("Guiding RMS by night (RA, Dec, guide frames, what the kept frames say was guided. "
            "Dec includes nights it was not guided, so it is the drift there):")
        for g in f["guiding"]:
            say(f"  {g['night']}: {g['ra_rms']}\", {g['dec_rms']}\" ({g['frames']}; "
                f"guided {', '.join(g['modes']) or 'mode not recorded'})")
    r = f["guider_restarts"]
    say(f"Guider restarts (recorded from {r['recorded_from']}): {r['guiding_again']} of {r['tried']} back to guiding.")
    kept = f["cloud_scores_kept"]
    if kept:
        say(f"Cloud forecasts scored against the sky: {len(kept)} kept; the latest, cache/sky_scores/{kept[-1]}:")
        for line in f["cloud_scores_latest"]:
            say(f"  {line}")
    p = f["patrols"]
    depth = f", median depth g {p['depth_g_median']:.2f}" if p["depth_g_median"] is not None else ""
    say(f"Patrols: {p['sessions']} sessions, {p['with_depth']} with depth measured{depth}.")


def run(args, say=print):
    f = figures(date.fromisoformat(args.since) if args.since else None)
    words(f, say)
    return f


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--since", help="only nights from this date (YYYY-MM-DD)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("stats", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
