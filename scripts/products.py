#!/usr/bin/env python3
"""Established weather products recorded beside our own, to be scored before
they replace it (docs/development/weather-evaluation.md, "From trial to use").

    cache/weather-venv/bin/python products.py           one round now
    cache/weather-venv/bin/python products.py --every 15  a round every 15 min (run with ./ty bg)
    cache/weather-venv/bin/python products.py --backfill 30  the Cloud Mask at each kept sky look

Each round keeps two rows:
- cache/sky_cloudmask.jsonl: EUMETSAT's MTG Cloud Mask (EO:EUM:DAT:0678) over
  the site, timed at its scan's end, not at the download (a scan is 10-20 min
  old when it can be had): the site pixel's state and the clear share within
  10 and 25 km. Read with Satpy's fci_l2_nc; the 7.8 MB file is not kept.
  `clouds.py --scores` sets it against the sky looks near the scan's time.
- cache/rain_forecasts.jsonl: our radar's own answer of the moment (rain.py's
  kept look, a fresh one when it is over 10 min old) with the Met Office
  station's report, judged later against the rain seen at its times.
  Google's minute forecast was tried and is not kept: the Maps terms (B.22,
  16 December 2026) allow it cached for one hour, then deleted.

Uses the weather venv (EUMDAC, Satpy), signed in by eumetsat_login.py.
Moves nothing and sends nothing; reads and keeps only these records.
"""
import argparse
import json
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import records

ROOT = config.ROOT
CLOUDMASK = config.DATA / "cache" / "sky_cloudmask.jsonl"
FORECASTS = config.DATA / "cache" / "rain_forecasts.jsonl"
RAIN_STATE = config.DATA / "cache" / "rain.json"
CLM = "EO:EUM:DAT:0678"
STATES = {0: "not processed", 1: "clear", 2: "partly cloudy", 3: "cloud", 4: "dust", 5: "dust",
          6: "ash", 7: "ash", 8: "snow or ice", 9: "undefined"}


def _site():
    s = config.load()["site"]
    return s["latitude"], s["longitude"]


def _append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def cloud_mask(say=print, at=None):
    """The newest Cloud Mask over the site (or the scan ending nearest `at`,
    a UTC datetime), kept as one row, or None."""
    import eumdac
    lat, lon = _site()
    store = eumdac.DataStore(eumdac.token.OAuth2Token())
    now = at or datetime.now(timezone.utc)
    span = timedelta(minutes=10) if at else timedelta(minutes=50)
    found = list(store.get_collection(CLM).search(dtstart=now - span, dtend=now + (span if at else timedelta(0))))
    if not found:
        say(f"Cloud Mask: none near {now:%d %b %H:%M}")
        return None
    if at:
        product = min(found, key=lambda p: abs(p.sensing_end.replace(tzinfo=timezone.utc) - at))
    else:
        product = found[0]                     # newest first
    scan_end = product.sensing_end
    kept = {r.get("product") for r in _kept_rows()}
    if str(product) in kept:
        say(f"Cloud Mask: {scan_end:%d %b %H:%M} UT already kept")
        return None
    row = read_mask(product, lat, lon)
    _append(CLOUDMASK, row)
    say(f"Cloud Mask {scan_end:%H:%M} UT: site {row['site']}, clear within 10 km {row['clear_10km']}")
    return row


def read_mask(product, lat, lon):
    """One Cloud Mask downloaded and read over the site: the row that is kept."""
    import numpy as np
    from satpy import Scene
    scan_end = product.sensing_end
    (config.DATA / "cache").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=config.DATA / "cache") as d:
        with product.open() as src:
            zipped = Path(d) / "clm.zip"
            zipped.write_bytes(src.read())
        import zipfile
        with zipfile.ZipFile(zipped) as z:
            names = [n for n in z.namelist() if n.endswith(".nc")]
            z.extractall(d, names)
        sc = Scene(filenames=[str(Path(d) / n) for n in names], reader="fci_l2_nc")
        sc.load(["cloud_state"])
        data = sc["cloud_state"]
        lons, lats = data.attrs["area"].get_lonlats()
        v = data.values
    km = np.hypot((lats - lat) * 111.0, (lons - lon) * 111.0 * np.cos(np.radians(lat)))
    i = np.nanargmin(km)
    row = {"t": time.time(), "scan_end": scan_end.replace(tzinfo=timezone.utc).isoformat(),
           "product": str(product), "site": STATES.get(int(v.flat[i]), "?") if np.isfinite(v.flat[i]) else None,
           "site_km": round(float(km.flat[i]), 1)}
    for r in (10, 25):
        near = v[(km < r) & np.isfinite(v)]
        ok = near[(near >= 1) & (near <= 3)]
        row[f"clear_{r}km"] = round(float((ok == 1).mean()), 3) if ok.size else None
    return row


def check():
    """For ./ty services: signed in, then the newest mask downloaded and read. Each step it got to, one JSON
    line; nothing is kept. What went wrong is said by its kind alone."""
    def said(**row):
        print("CHECK " + json.dumps(row), flush=True)
    import eumdac
    try:
        store = eumdac.DataStore(eumdac.token.OAuth2Token())
        now = datetime.now(timezone.utc)
        product = next(iter(store.get_collection(CLM).search(dtstart=now - timedelta(hours=2), dtend=now)), None)
    except Exception as e:     # noqa: BLE001 - whatever it was, it did not answer
        return said(step="sign-in", ok=False, kind=type(e).__name__,
                    refused=any(w in str(e) for w in ("401", "400", "invalid_grant", "Unauthorized")))
    said(step="sign-in", ok=True)
    if not product:
        return said(step="mask", ok=False, kind="none in the last two hours")
    try:
        row = read_mask(product, *_site())
    except Exception as e:     # noqa: BLE001
        return said(step="mask", ok=False, kind=type(e).__name__)
    said(step="mask", ok=True, scan_end=row["scan_end"], site=row["site"], clear_10km=row["clear_10km"])


def _kept_rows():
    if not CLOUDMASK.exists():
        return []
    return [json.loads(line) for line in CLOUDMASK.read_text(encoding="utf-8").splitlines() if line.strip()]


def backfill(days, say=print):
    """The scans nearest each camera sky look of the last `days` days, so the
    Cloud Mask is scored on nights already kept, not only from now."""
    since = time.time() - days * 86400
    seen = config.DATA / "cache" / "sky_seen.jsonl"
    looks = [json.loads(line) for line in seen.read_text(encoding="utf-8").splitlines() if line.strip()]
    times = sorted({int(r["t"] // 600) * 600 for r in looks
                    if r["t"] >= since and r.get("kind") == "clear" and r.get("yes") is not None})
    say(f"{len(times)} ten-minute spells with sky looks in the last {days} days")
    for n, t in enumerate(times, 1):
        try:
            cloud_mask(say=say, at=datetime.fromtimestamp(t + 300, timezone.utc))
        except Exception as e:     # noqa: BLE001 - one scan failing never stops the rest
            say(f"{n}/{len(times)}: {type(e).__name__}: {e}"[:200])


RADAR_FRESH_S = 600


def _radar_now(say):
    """Our radar's answer of this moment. A kept one over 10 min old is
    looked again; if that look fails or leaves nothing newer, the row says
    so ("fresh": False) and its prediction is not scored."""
    rec = records.read(RAIN_STATE, {}) or {}
    if not rec.get("t") or time.time() - rec["t"] > RADAR_FRESH_S:
        before = rec.get("t")
        try:
            # the project's own Python (the venv lacks the radar's libraries): rain.py's shebang
            subprocess.run([str(config.SRC / "rain.py")], cwd=ROOT, capture_output=True, timeout=180)
        except (OSError, subprocess.SubprocessError) as e:
            say(f"radar look failed: {e}")
        rec = records.read(RAIN_STATE, {}) or {}
        if rec.get("t") == before:
            say("radar look left nothing newer")
    keep = ("picture_at", "rain_here", "nearest_km", "arrives_min", "lasts_min", "speed_kmh", "stale",
            "error", "station")
    fresh = bool(rec.get("t")) and time.time() - rec["t"] <= RADAR_FRESH_S
    return {k: rec.get(k) for k in keep} | {"t": rec.get("t"), "fresh": fresh}


def rain_forecasts(say=print):
    """Our radar's answer of this moment, with the station's report, one row
    (Google's minute forecast is not kept: its terms allow an hour's cache,
    then deletion, 18 December 2026)."""
    radar = _radar_now(say)
    row = {"t": time.time(), "radar": radar}     # stamped once the look is in hand: when the forecast was had
    _append(FORECASTS, row)
    say(f"radar: rain here {row['radar'].get('rain_here')}, nearest {row['radar'].get('nearest_km')} km")
    return row


WET_CODES = range(9, 31)       # Met Office weather codes with something falling (rain.WET_CODES)
LEAD_H = 2                     # forecasts judged over their first 2 hours


UNKNOWN_KM = 60                # rain this near with no movement: no forecast (rows before 18 Dec 2026)


def _ts(iso):
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp()


def radar_said(radar, a, b):
    """Our radar's call for [a, b): True (wet), False (dry) or None (no
    forecast: a failed, stale or not-fresh look, or rain near with its
    movement unknown). Timed from the radar's picture, wet only for the
    rain's own predicted spell (lasts_min; None is beyond the radar's reach,
    wet to the end)."""
    if not radar or radar.get("error") or radar.get("stale") or radar.get("fresh") is False \
            or not radar.get("picture_at"):
        return None
    base = _ts(radar["picture_at"])
    lasts = radar.get("lasts_min")
    if radar.get("rain_here") and lasts is None and radar.get("speed_kmh") is None:
        return None                               # raining now, its going unknown: no call on what follows
    if radar.get("rain_here"):
        start = base
    elif radar.get("arrives_min") is not None:
        start = base + radar["arrives_min"] * 60
    elif radar.get("nearest_km") is not None and radar["nearest_km"] <= UNKNOWN_KM and radar.get("speed_kmh") is None:
        return None
    else:
        return False
    end = start + lasts * 60 if lasts is not None else float("inf")
    return start < b and end > a


def _radar_seen(rows_seen, a, b):
    """Rain over the site by the radar pictures taken in [a, b) (their own
    times, not when they were read), or None."""
    got = []
    for r in rows_seen:
        if r.get("source") != "radar":
            continue
        if r.get("at"):
            t = _ts(r["at"])
        else:                     # rows before 18 December: "radar HH:MM", the picture's UTC clock time
            try:
                hh, mm = map(int, r["detail"].split()[-1].split(":"))
            except (KeyError, ValueError):
                continue
            day = datetime.fromtimestamp(r["t"], timezone.utc).replace(hour=hh, minute=mm, second=0, microsecond=0)
            t = day.timestamp() - (86400 if day.timestamp() > r["t"] + 60 else 0)
        if a <= t < b:
            got.append(r["yes"])
    return any(got) if got else None


def rain_lines(days=14):
    """Our radar's call for each quarter-hour of the 2 h after each row,
    judged only where it made a call and rain was seen. Two kinds of
    seeing, kept apart: the radar's pictures over the site in that quarter
    (an estimate over the garden, from the same radar ours is drawn from)
    and the Met Office station's report (independent, but at the station,
    and only for the quarter that holds its report's time)."""
    since = time.time() - days * 86400
    seen = config.DATA / "cache" / "sky_seen.jsonl"
    rows_seen = [json.loads(x) for x in seen.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if seen.exists() else []
    rows_seen = [r for r in rows_seen if r.get("kind") == "rain" and r.get("yes") is not None and r["t"] >= since]
    rows = [json.loads(x) for x in FORECASTS.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if FORECASTS.exists() else []
    rows = [r for r in rows if r["t"] >= since]
    stations = {}
    for r in rows:
        st = (r.get("radar") or {}).get("station") or {}
        if st.get("at") and st.get("weather_code") is not None:
            stations[_ts(st["at"])] = st["weather_code"] in WET_CODES
    tally = {("our radar", k): [0, 0, 0, 0] for k in ("radar pictures over the site", "station")}
    unjudged = 0
    for r in rows:
        made = r["t"]
        for k in range(LEAD_H * 4):          # whole quarter-hours after the forecast was had: none before it
            a = (made // 900 + 1 + k) * 900
            b = a + 900
            calls = {"our radar": radar_said(r.get("radar"), a, b)}
            if calls["our radar"] is None:
                unjudged += 1
                continue
            truths = {"radar pictures over the site": _radar_seen(rows_seen, a, b),
                      "station": next((w for t, w in stations.items() if a <= t < b), None)}
            for truth, wet in truths.items():
                if wet is None:
                    continue
                for who, said in calls.items():
                    tally[(who, truth)][0 if said and wet else 1 if wet else 2 if said else 3] += 1
    out = []
    for (who, truth), (hit, miss, false, dry) in tally.items():
        n = hit + miss + false + dry
        if n:
            out.append(f"rain, {who} against the {truth}: {n} quarter-hours, {hit} wet called wet, "
                       f"{miss} missed, {false} false alarms, {dry} dry called dry")
    if unjudged:
        out.append(f"rain: {unjudged} quarter-hours unjudged, our radar having made no call (failed, stale or "
                   "rain near with unknown movement): no credit")
    return out or ["rain forecasts: none judged yet (products.py keeps them; each needs rain seen at its times)"]


def one_round(say=print):
    import metoffice
    for step in (cloud_mask, rain_forecasts, metoffice.improver_round,
                 metoffice.obs_fetch):
        try:
            step(say=say)
        except Exception as e:     # noqa: BLE001 - one product failing never stops the other
            say(f"{step.__name__} failed: {type(e).__name__}: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--every", type=float, help="minutes between rounds, until stopped")
    ap.add_argument("--backfill", type=float, metavar="DAYS", help="the Cloud Mask at each kept sky look's time")
    ap.add_argument("--check", action="store_true", help="for ./ty services: the sign-in and one mask tried; keeps nothing")
    args = ap.parse_args(argv)
    if args.check:
        check()
        return 0
    if args.backfill:
        import activity
        with activity.job("products-backfill") as job:
            backfill(args.backfill, say=job.say)
        return 0
    if not args.every:
        one_round()
        return 0
    import activity
    with activity.job("products", kind="service") as job:
        while True:
            one_round(say=job.say)
            time.sleep(args.every * 60)


if __name__ == "__main__":
    sys.exit(main())
