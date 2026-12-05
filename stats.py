#!/usr/bin/env python3
"""The observatory's record in figures, every night kept, failures counted:
nights, frames taken and kept, hours kept by target and filter, the longest
guided exposure kept, guiding RMS night by night, the guider's restarts and
the patrols' depth.

    ./ty stats                   every night kept
    ./ty stats --since 2026-11-04
    ./ty stats --json

It only reads what the runs wrote: each session's frames.jsonl and
session.json, the first frame's header (filter, camera, guided), the guide
logs (frames/guide/guide-DATE.jsonl), the cloud scores kept at each
night's end (cache/sky_scores/, clouds.py --scores 1 --keep), the guider's restarts
(frames/guide/restarts.jsonl, kept from 23:00 on 5 December 2026; earlier restarts
are only in the night records) and depth.json. A figure nothing records is
null, never estimated. Nights with frames but none kept count as nights.
"""
import argparse
import math
from datetime import date, datetime

import config
import history
import interface
import outcome
import records

GUIDE = config.DATA / "frames" / "guide"


def first_header(folder):
    """The first light frame's header (the data's own, where it is in an
    extension), or {}."""
    from astropy.io import fits
    for path in sorted(folder.glob("light-*.fits"))[:1]:
        try:
            with fits.open(path) as f:
                for hdu in f:
                    if "EXPTIME" in hdu.header:
                        return dict(hdu.header)
        except (OSError, ValueError):
            pass
    return {}


def sessions(since=None):
    """Each session's figures, oldest first."""
    out = []
    for s in history.sessions(since):
        h = first_header(s["folder"])
        exposure = s["exposure"] or h.get("EXPTIME")
        kept = sum(1 for f in s["log"] if f.get("accepted"))
        depth = (outcome._json(s["folder"] / "depth.json") or {}).get("completeness", {}).get("all", {}).get("mag_50")
        out.append({"night": s["night"], "field": s["field"], "filter": h.get("FILTER"),
                    "camera": h.get("INSTRUME"), "guided": h.get("GUIDED"), "exposure_s": exposure,
                    "taken": len(s["log"]), "kept": kept,
                    "kept_h": round(kept * exposure / 3600, 3) if exposure else None,
                    "depth_g": depth, "patrol": bool(outcome.programme_for(s["field"])[1])})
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


def figures(since=None):
    rows = sessions(since)
    guided = [r for r in rows if r["guided"] and r["kept"] and r["exposure_s"]]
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
        "frames_taken": sum(r["taken"] for r in rows),
        "frames_kept": sum(r["kept"] for r in rows),
        "hours_kept": round(sum(r["kept_h"] or 0 for r in rows), 1),
        "hours_kept_by_target": dict(sorted(by.items(), key=lambda kv: -kv[1])),
        "targets": len({r["field"] for r in rows if r["kept"]}),
        "longest_guided_kept_s": max((r["exposure_s"] for r in guided), default=None),
        "guiding": guiding(since),
        "guider_restarts": restarts(since),
        "cloud_scores_kept": sorted(p.name for p in (config.DATA / "cache" / "sky_scores").glob("*.txt")),
        "patrols": {"sessions": len(patrols), "with_depth": len(depths),
                    "depth_g_median": depths[len(depths) // 2] if depths else None},
    }


def words(f, say=print):
    if not f["nights"]:
        say("No nights kept yet.")
        return
    share = f["frames_kept"] / f["frames_taken"] if f["frames_taken"] else 0
    say(f"{f['nights']} nights from {f['first_night']} to {f['last_night']} "
        f"({f['nights_nothing_kept']} kept nothing), {f['sessions']} sessions, {f['targets']} targets.")
    say(f"Frames: {f['frames_taken']} taken, {f['frames_kept']} kept ({share:.0%}), {f['hours_kept']} h kept.")
    if f["longest_guided_kept_s"]:
        say(f"Longest guided exposure kept: {f['longest_guided_kept_s']:g} s.")
    say("Hours kept, most first:")
    for key, hours in list(f["hours_kept_by_target"].items())[:10]:
        say(f"  {key}: {hours:g} h")
    if f["guiding"]:
        say("Guiding RMS by night (RA, Dec, guide frames):")
        for g in f["guiding"]:
            say(f"  {g['night']}: {g['ra_rms']}\", {g['dec_rms']}\" ({g['frames']})")
    r = f["guider_restarts"]
    say(f"Guider restarts (recorded from {r['recorded_from']}): {r['guiding_again']} of {r['tried']} back to guiding.")
    kept = f["cloud_scores_kept"]
    if kept:
        say(f"Cloud forecasts scored against the sky: {len(kept)} kept, the latest cache/sky_scores/{kept[-1]}.")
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
