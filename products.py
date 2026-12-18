#!/usr/bin/env python3
"""Established weather products recorded beside our own, to be scored before
they replace it (docs/development/weather-evaluation.md, "From trial to use").

    cache/weather-venv/bin/python products.py           one round now
    cache/weather-venv/bin/python products.py --every 15  a round every 15 min (run with ./ty bg)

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


def cloud_mask(say=print):
    """The newest Cloud Mask over the site, kept as one row, or None."""
    import eumdac
    import numpy as np
    from satpy import Scene
    lat, lon = _site()
    store = eumdac.DataStore(eumdac.token.OAuth2Token())
    now = datetime.now(timezone.utc)
    found = list(store.get_collection(CLM).search(dtstart=now - timedelta(minutes=50), dtend=now))
    if not found:
        say("Cloud Mask: none in the last 50 min")
        return None
    product = found[0]                         # newest first
    scan_end = product.sensing_end
    for r in (records.read(CLOUDMASK.with_suffix(".last.json"), {}) or {},):
        if r.get("product") == str(product):
            say(f"Cloud Mask: {scan_end:%H:%M} UT already kept")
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
    records.write(CLOUDMASK.with_suffix(".last.json"), {"product": str(product)}, indent=None)
    say(f"Cloud Mask {scan_end:%H:%M} UT: site {row['site']}, clear within 10 km {row['clear_10km']}")
    return row


def _radar_now(say):
    rec = records.read(RAIN_STATE, {}) or {}
    if not rec.get("t") or time.time() - rec["t"] > 600:
        # the project's own Python (the venv lacks the radar's libraries): rain.py's shebang
        subprocess.run([str(ROOT / "rain.py")], cwd=ROOT, capture_output=True, timeout=180)
        rec = records.read(RAIN_STATE, {}) or {}
    keep = ("picture_at", "rain_here", "nearest_km", "arrives_min", "speed_kmh", "stale", "error")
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


def one_round(say=print):
    for step in (cloud_mask, rain_forecasts):
        try:
            step(say=say)
        except Exception as e:     # noqa: BLE001 - one product failing never stops the other
            say(f"{step.__name__} failed: {type(e).__name__}: {e}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--every", type=float, help="minutes between rounds, until stopped")
    args = ap.parse_args(argv)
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
