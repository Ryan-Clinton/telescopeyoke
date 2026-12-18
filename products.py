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
- cache/rain_forecasts.jsonl: Google Weather's precipitation segments for the
  site (Maps Demo Key, GOOGLE_WEATHER_DEMO_KEY in .env, 100 requests a day:
  one round every 15 min is 96) with our radar's own answer of the same
  moment (rain.py's kept look, a fresh one taken when it is over 10 min old),
  so each is later judged against the radar and the station by the same
  times.

Uses the weather venv (EUMDAC, Satpy), signed in by eumetsat_login.py.
Moves nothing and sends nothing; reads and keeps only these records.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import records

ROOT = Path(__file__).resolve().parent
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


def _env(name):
    v = os.environ.get(name)
    if v:
        return v
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip()
    return None


def cloud_mask(say=print, at=None):
    """The newest Cloud Mask over the site (or the scan ending nearest `at`,
    a UTC datetime), kept as one row, or None."""
    import eumdac
    import numpy as np
    from satpy import Scene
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
    _append(CLOUDMASK, row)
    say(f"Cloud Mask {scan_end:%H:%M} UT: site {row['site']}, clear within 10 km {row['clear_10km']}")
    return row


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


def _radar_now(say):
    rec = records.read(RAIN_STATE, {}) or {}
    if not rec.get("t") or time.time() - rec["t"] > 600:
        # the project's own Python (the venv lacks the radar's libraries): rain.py's shebang
        subprocess.run([str(ROOT / "rain.py")], cwd=ROOT, capture_output=True, timeout=180)
        rec = records.read(RAIN_STATE, {}) or {}
    keep = ("picture_at", "rain_here", "nearest_km", "arrives_min", "speed_kmh", "stale", "error", "station")
    return {k: rec.get(k) for k in keep} | {"t": rec.get("t")}


def rain_forecasts(say=print):
    """Google's precipitation segments and our radar's answer, one row."""
    import requests
    key = _env("GOOGLE_WEATHER_DEMO_KEY")
    lat, lon = _site()
    row = {"t": time.time(), "radar": _radar_now(say)}
    if not key:
        row["google"] = {"error": "no GOOGLE_WEATHER_DEMO_KEY"}
    else:
        try:
            r = requests.get("https://weather.googleapis.com/v1/forecast/minutes:lookup", timeout=20,
                             headers={"X-Goog-Api-Key": key},
                             params={"location.latitude": round(lat, 3), "location.longitude": round(lon, 3)})
            d = r.json()
            if not r.ok:
                row["google"] = {"error": f"HTTP {r.status_code}: {str(d)[:200]}"}
            else:
                row["google"] = {"segments": [{"start": s["timeFrame"]["startTime"], "end": s["timeFrame"]["endTime"],
                                               "type": s.get("type"), "probability": s.get("probability"),
                                               "mm": (s.get("qpf") or {}).get("quantity")}
                                              for s in d.get("segments", [])]}
        except Exception as e:     # noqa: BLE001 - one failed round is a row saying so
            row["google"] = {"error": f"{type(e).__name__}: {e}"[:200]}
    _append(FORECASTS, row)
    g = row["google"]
    wet = [s for s in g.get("segments", []) if s["type"] not in (None, "NONE")]
    say("Google: " + (g["error"] if "error" in g else
                      f"{len(g['segments'])} segments, {len(wet)} wet") +
        f"; radar: rain here {row['radar'].get('rain_here')}, nearest {row['radar'].get('nearest_km')} km")
    return row


WET_CODES = range(9, 31)       # Met Office weather codes with something falling (rain.WET_CODES)
LEAD_H = 2                     # forecasts judged over their first 2 hours


def _wet_seen(rows_seen, stations, a, b):
    """(radar over the site wet in [a, b), the station wet in its report
    nearest b): each True, False or None when nothing saw that time."""
    radar = [r["yes"] for r in rows_seen if a <= r["t"] < b]
    near = [s for s in stations if abs(s[0] - b) <= 3600]
    station = min(near, key=lambda s: abs(s[0] - b))[1] if near else None
    return (any(radar) if radar else None), station


def rain_lines(days=14):
    """Google's segments and our radar's arrival, each set against rain seen
    at the segments' own times: the radar over the site (observed, but the
    same radar ours is drawn from) and the Met Office station (independent,
    hourly, the county). A segment with nothing seen in it is unjudged."""
    since = time.time() - days * 86400
    seen = config.DATA / "cache" / "sky_seen.jsonl"
    rows_seen = [json.loads(x) for x in seen.read_text(encoding="utf-8").splitlines() if x.strip()]
    rows_seen = [r for r in rows_seen if r.get("kind") == "rain" and r.get("yes") is not None and r["t"] >= since]
    rows = [json.loads(x) for x in FORECASTS.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if FORECASTS.exists() else []
    rows = [r for r in rows if r["t"] >= since]
    stations = []
    for r in rows:
        st = (r.get("radar") or {}).get("station") or {}
        if st.get("at") and st.get("weather_code") is not None:
            t = datetime.fromisoformat(st["at"].replace("Z", "+00:00")).timestamp()
            stations.append((t, st["weather_code"] in WET_CODES))
    stations = sorted(set(stations))
    # tally[who][truth] = [hits, misses, false alarms, right dry]
    tally = {w: {k: [0, 0, 0, 0] for k in ("radar over the site", "station")} for w in ("Google", "our radar")}
    for r in rows:
        made = r["t"]
        radar = r.get("radar") or {}
        due = radar.get("arrives_min")
        for seg in (r.get("google") or {}).get("segments", []):
            a = datetime.fromisoformat(seg["start"].replace("Z", "+00:00")).timestamp()
            b = datetime.fromisoformat(seg["end"].replace("Z", "+00:00")).timestamp()
            if a < made - 60 or a > made + LEAD_H * 3600:
                continue
            g_wet = seg["type"] not in (None, "NONE")
            ours = bool(radar.get("rain_here")) if a < made + 60 else \
                (due is not None and made + due * 60 < b and not radar.get("error"))
            for truth, wet in zip(("radar over the site", "station"), _wet_seen(rows_seen, stations, a, b)):
                if wet is None:
                    continue
                for who, said in (("Google", g_wet), ("our radar", ours)):
                    t = tally[who][truth]
                    t[0 if said and wet else 1 if wet else 2 if said else 3] += 1
    out = []
    for who, by in tally.items():
        for truth, (hit, miss, false, dry) in by.items():
            n = hit + miss + false + dry
            if n:
                out.append(f"rain, {who} against the {truth}: {n} quarter-hours, {hit} wet called wet, "
                           f"{miss} missed, {false} false alarms, {dry} dry called dry")
    return out or ["rain forecasts: none judged yet (products.py keeps them; each needs rain seen at its times)"]


def one_round(say=print):
    for step in (cloud_mask, rain_forecasts):
        try:
            step(say=say)
        except Exception as e:     # noqa: BLE001 - one product failing never stops the other
            say(f"{step.__name__} failed: {type(e).__name__}: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--every", type=float, help="minutes between rounds, until stopped")
    ap.add_argument("--backfill", type=float, metavar="DAYS", help="the Cloud Mask at each kept sky look's time")
    args = ap.parse_args(argv)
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
