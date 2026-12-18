#!/usr/bin/env python3
"""Finished national weather products for the site, kept beside our own.

Run by products.py in cache/weather-venv (pySTEPS, xarray, netCDF4, h5py
live there). Nothing here raises an alarm: rain.py's watch stays the alarm
until this is shown to do the job (docs/development/weather-evaluation.md).

- radar_round: the Met Office 1 km UK rain-rate composite (anonymous S3,
  every 15 min, about 5 min late), the last four frames through pySTEPS's
  own Lucas-Kanade motion and extrapolation nowcast at library defaults,
  2 h ahead; the site's rate now and at each step, and the first wet step,
  to cache/met_nowcasts.jsonl.
- improver_round: the Met Office IMPROVER blend at its spot site nearest
  ours: probability of precipitation rate above each of its thresholds, and
  of total cloud above each fraction, per hourly validity time, with the
  blend time and when we had it (cache/improver_spot.jsonl). Hourly is what
  it is: nothing finer is made of it.
- grid: the operational cloud mask on one of clouds.py's views, EUMETSAT's
  own (in use: about 6 min ahead of KNMI's on the same scan, 18 December
  2026) or KNMI's (its anonymous service, whose shared quota refused us
  within the hour).
- latency(minutes): when each new scan first appears, KNMI's and EUMETSAT's
  own Cloud Mask, polled each minute (cache/cloud_latency.jsonl).
- replay(days): the radar archive and nowcast re-run at each quarter-hour of
  past days, beside our own kept rain predictions, for warning lead times,
  misses and false alarms against the composite over the site.
"""
import json
import re
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests

import config

CACHE = config.DATA / "cache"
NOWCASTS = CACHE / "met_nowcasts.jsonl"
IMPROVER = CACHE / "improver_spot.jsonl"
LATENCY = CACHE / "cloud_latency.jsonl"
FRAMES = CACHE / "met_radar"           # the site's box of each composite, kept for replays
RADAR = "https://met-office-radar-obs-data.s3.eu-west-2.amazonaws.com"
SPOT = "https://met-office-uk-spot-probabilities.s3.eu-west-2.amazonaws.com"
KNMI_WCS = "https://anonymous.api.dataplatform.knmi.nl/wms/adaguc-server?dataset=mtg_cpp_products"
BOX_KM = 200            # the nowcast's box: rain at 60 km/h needs 120 km for 2 h
STEPS = 8               # 15-min steps: 2 h
WET = 0.0               # any echo counts, as for RainViewer's (rain.py)
NEAR_PX = 1             # the site and its 8 neighbours: the composite's 1 km pixels


def _site():
    s = config.load()["site"]
    return s["latitude"], s["longitude"]


def _append(path, row):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def _rows(path):
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] \
        if path.exists() else []


def _keys(base, prefix):
    """Every key under prefix with its LastModified, through the listing's pages."""
    out, token = [], None
    while True:
        q = {"list-type": "2", "max-keys": "1000", "prefix": prefix}
        if token:
            q["continuation-token"] = token
        x = requests.get(base + "/", params=q, timeout=60).text
        out += re.findall(r"<Key>([^<]*)</Key><LastModified>([^<]*)</LastModified>", x)
        m = re.search(r"<NextContinuationToken>([^<]*)<", x)
        if not m:
            return out
        token = m.group(1)


def _iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat().replace("+00:00", "Z")


def _ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


# --- radar ------------------------------------------------------------------

def _frame_key(t):
    d = datetime.fromtimestamp(t, timezone.utc)
    return f"radar/{d:%Y/%m/%d}/{d:%Y%m%d%H%M}_ODIM_ng_radar_rainrate_composite_1km_UK.h5"


def frame(t):
    """The site's box of the composite at t (a quarter-hour), kept on disk;
    None when the Met Office has none for it."""
    path = FRAMES / f"{int(t)}.npz"
    if path.exists():
        z = np.load(path)
        return z["rate"]
    from pysteps.io import importers
    r = requests.get(f"{RADAR}/{_frame_key(t)}", timeout=120)
    if r.status_code != 200:
        return None
    with tempfile.TemporaryDirectory(dir=CACHE) as d:
        f = Path(d) / "f.h5"
        f.write_bytes(r.content)
        ds = importers.import_odim_hdf5(str(f), qty="RATE")
    lat, lon = _site()
    km = np.hypot((ds.lat.values - lat) * 111, (ds.lon.values - lon) * 111 * np.cos(np.radians(lat)))
    y, x = np.unravel_index(km.argmin(), km.shape)
    rate = ds.precip_intensity.values[y - BOX_KM:y + BOX_KM, x - BOX_KM:x + BOX_KM].astype("float32")
    FRAMES.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, rate=rate)
    return rate


def _near(field):
    """The most rain on the site and its 8 neighbours, or None (unknown)
    when any of them was not measured: a gap in coverage is not dry."""
    c = BOX_KM
    w = field[c - NEAR_PX:c + NEAR_PX + 1, c - NEAR_PX:c + NEAR_PX + 1]
    return None if np.isnan(w).any() else float(w.max())


def nowcast(t):
    """pySTEPS's extrapolation nowcast from the frames ending at t: the site's
    rate at each 15-min step, or None when a frame is missing."""
    import xarray as xr
    from pysteps.motion import lucaskanade
    from pysteps.nowcasts import extrapolation
    times = [t - 900 * k for k in (3, 2, 1, 0)]
    fs = [frame(s) for s in times]
    if any(f is None for f in fs):
        return None
    n = 2 * BOX_KM
    ds = xr.Dataset({"precip_intensity": (("time", "y", "x"), np.nan_to_num(np.stack(fs)))},
                    coords={"time": np.array([np.datetime64(int(s), "s") for s in times], dtype="datetime64[ns]"),
                            "y": np.arange(n, 0, -1) * 1000.0, "x": np.arange(n) * 1000.0})
    ds["time"].attrs["stepsize"] = 900
    ds.attrs["precip_var"] = "precip_intensity"
    ds.precip_intensity.attrs.update(units="mm/h", transform=None, zerovalue=0.0, threshold=0.01,
                                     accutime=15.0)
    ds.x.attrs.update(stepsize=1000.0, units="m")
    ds.y.attrs.update(stepsize=1000.0, units="m")
    v = lucaskanade.dense_lucaskanade(ds)
    out = extrapolation.forecast(v.isel(time=slice(-1, None)), STEPS).precip_intensity.values
    # The zero-filled gaps (pySTEPS's own way in) carried by the same motion: a
    # step whose rain over the site came from unmeasured sky is unknown, not dry.
    gaps = v.isel(time=slice(-1, None)).copy()
    gaps["precip_intensity"] = gaps.precip_intensity.copy(data=np.isnan(fs[-1])[None].astype(float))
    lost = extrapolation.forecast(gaps, STEPS).precip_intensity.values
    c = BOX_KM
    return [None if np.nanmax(g[c - NEAR_PX:c + NEAR_PX + 1, c - NEAR_PX:c + NEAR_PX + 1]) > 0.5 else _near(f)
            for f, g in zip(out, lost)]


FRAMES_KEEP_DAYS = 8     # a week's replay without fetching again; the Met Office keeps two years


def _prune_frames():
    for old in FRAMES.glob("*.npz"):
        if time.time() - old.stat().st_mtime > FRAMES_KEEP_DAYS * 86400:
            old.unlink(missing_ok=True)


def _code():
    """The forecasting code's version (clouds.code_version: clouds, rain,
    feeds and this file), so rows made by different code are scored apart."""
    try:
        import clouds
        return clouds.code_version()
    except Exception:          # noqa: BLE001 - a row without its version beats no row
        return "unknown"


def _first_wet(series, step_min=15):
    return next(((k + 1) * step_min for k, r in enumerate(series) if r is not None and r > WET), None)


def radar_round(say=print):
    now = time.time()
    t = now // 900 * 900
    for back in range(3):            # the newest frame out: each is about 5 min late
        s = t - 900 * back
        head = requests.head(f"{RADAR}/{_frame_key(s)}", timeout=30)
        if head.status_code == 200:
            break
    else:
        say("Met Office radar: no frame in the last 45 min")
        return None
    if any(r.get("frame") == _iso(s) for r in _rows(NOWCASTS)[-4:]):
        return None
    series = nowcast(s)
    if series is None:
        say("Met Office radar: a frame of the last four is missing")
        return None
    now_rate = _near(frame(s))
    _prune_frames()
    row = {"t": time.time(), "code": _code(), "frame": _iso(s), "published": head.headers.get("Last-Modified"),
           "site_now": now_rate, "series": series, "first_wet_min": 0 if (now_rate or 0) > WET else _first_wet(series)}
    _append(NOWCASTS, row)
    say(f"Met Office radar {_iso(s)[11:16]}: site {now_rate} mm/h, nowcast first wet "
        f"{row['first_wet_min']} min after the frame")
    return row


# --- IMPROVER spot ------------------------------------------------------------

def _spot_index(ds):
    lat, lon = _site()
    km = np.hypot((ds.latitude.values - lat) * 111, (ds.longitude.values - lon) * 111 * np.cos(np.radians(lat)))
    i = int(km.argmin())
    return i, float(km[i]), ds.met_office_site_id.values[i].decode()


def _spot_read(url, kind):
    import xarray as xr
    r = requests.get(url, timeout=120)
    if r.status_code != 200:
        return None
    with tempfile.TemporaryDirectory(dir=CACHE) as d:
        f = Path(d) / "f.nc"
        f.write_bytes(r.content)
        ds = xr.open_dataset(f, engine="netcdf4").load()
    i, km, site = _spot_index(ds)
    v = list(ds.data_vars)[0]
    th = ds.threshold.values
    th = th * 3.6e6 if kind == "rain" else th            # m/s to mm/h; cloud stays a fraction
    probs = {f"{x:g}": round(float(p), 3) for x, p in zip(th, ds[v].isel(spot_index=i).values)}
    return {"valid": str(ds.time.values)[:16] + "Z", "blend": str(ds.blend_time.values)[:16] + "Z",
            "spot": site, "spot_km": round(km, 1), "threshold_units": "mm/h" if kind == "rain" else "fraction",
            "variable": v, "p_above": probs}


def improver_round(say=print, hours=4):
    """The Met Office's documented way with a rolling blend: for each
    parameter and validity time, the newest file any recent blend has, with
    that file's own publication time; each hour kept once per blend."""
    now = time.time()
    files = {}                         # (kind, validity) -> (blend, key, published)
    for back in range(8):              # the last two hours' blends
        b = datetime.fromtimestamp(now // 900 * 900 - 900 * back, timezone.utc)
        for key, mod in _keys(SPOT, f"uk-spot-probabilities/{b:%Y/%m/%d}/T{b:%H%M}Z/"):
            name = key.rsplit("/", 1)[-1]
            kind = "rain" if name.endswith("-precip_rate.nc") else "cloud" if name.endswith("-cloud_amount_of_total_cloud.nc") else None
            if kind is None:
                continue
            valid = datetime.strptime(name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=timezone.utc).timestamp()
            if not now - 3600 < valid <= now + hours * 3600:
                continue
            have = files.get((kind, valid))
            if have is None or b.timestamp() > have[0]:
                files[(kind, valid)] = (b.timestamp(), key, mod)
    kept = {(r["kind"], r["valid"], r["blend"]) for r in _rows(IMPROVER)[-200:]}
    rows = []
    for (kind, valid), (blend, key, mod) in sorted(files.items(), key=lambda kv: kv[0][1]):
        if (kind, _iso(valid)[:16] + "Z", _iso(blend)[:16] + "Z") in kept:
            continue
        got = _spot_read(f"{SPOT}/{key}", kind)
        if got:
            rows.append({"t": time.time(), "code": _code(), "kind": kind, "published": mod,
                         "lead_from_published_min": round((valid - _ts(mod)) / 60), **got})
    for r in rows:
        _append(IMPROVER, r)
    rain = [r for r in rows if r["kind"] == "rain"]
    if rain:
        say("IMPROVER, newest per hour: " + ", ".join(
            f"{r['valid'][11:16]} P(rain rate > 0) {r['p_above'].get('0', '?')} (blend {r['blend'][11:16]})" for r in rain))
    return rows


# --- KNMI cloud ---------------------------------------------------------------

def _knmi(coverage, lat, lon, half=(3.0, 1.5), time_="current"):
    q = (f"{KNMI_WCS}&service=wcs&request=getcoverage&FORMAT=NetCDF4&CRS=EPSG%3A4326"
         f"&BBOX={lon - half[0]},{lat - half[1]},{lon + half[0]},{lat + half[1]}&WIDTH=200&HEIGHT=200"
         f"&time={time_}&coverage={coverage}")
    r = requests.get(q, timeout=60)
    r.raise_for_status()
    return r.content


def _clm_grid(box, width, height, when, out):
    """EUMETSAT's own MTG Cloud Mask for the 10-min scan starting at `when`,
    resampled (Satpy, nearest) to the grid: 0 clear, 0.5 partly cloudy, 1
    cloud, NaN not processed."""
    import zipfile
    import eumdac
    from pyresample import create_area_def
    from satpy import Scene
    t = datetime.fromisoformat(when).replace(tzinfo=timezone.utc)
    store = eumdac.DataStore(eumdac.token.OAuth2Token())
    found = list(store.get_collection("EO:EUM:DAT:0678").search(dtstart=t, dtend=t + timedelta(minutes=10)))
    found = [p for p in found if abs((p.sensing_start.replace(tzinfo=timezone.utc) - t).total_seconds()) < 300]
    if not found:
        print(f"{when}: no EUMETSAT Cloud Mask for that scan", file=sys.stderr)
        return
    s, w, n, e = box
    area = create_area_def("view", "EPSG:4326", area_extent=(w, s, e, n), shape=(height, width))
    with tempfile.TemporaryDirectory(dir=CACHE) as d:
        z = Path(d) / "clm.zip"
        with found[0].open() as src:
            z.write_bytes(src.read())
        with zipfile.ZipFile(z) as zz:
            names = [x for x in zz.namelist() if x.endswith(".nc")]
            zz.extractall(d, names)
        sc = Scene(filenames=[str(Path(d) / x) for x in names], reader="fci_l2_nc")
        sc.load(["cloud_state"])
        v = sc.resample(area, resampler="nearest")["cloud_state"].values
    m = np.full(v.shape, np.nan, "float32")
    m[v == 1], m[v == 2], m[v == 3] = 0.0, 0.5, 1.0        # 0 not processed, 4-5 dust: no call
    np.save(out, m)


def grid(box, width, height, wants, feed="KNMI"):
    """A cloud mask on a view's own grid (box = south, west, north, east;
    rows north first) at each (time, file): 1 cloud, 0 clear (0.5 partly cloudy, EUMETSAT's), NaN where it has
    nothing. Saved as .npy for clouds.py, whose Python has no NetCDF reader.
    A time the feed has no scan for is left unwritten."""
    if feed == "EUMETSAT":
        for when, out in wants:
            try:
                _clm_grid(box, width, height, when, out)
            except Exception as err:       # noqa: BLE001 - one scan failing leaves the others
                print(f"{when}: {type(err).__name__}: {err}", file=sys.stderr)
        return
    import xarray as xr
    s, w, n, e = box
    for when, out in wants:
        q = (f"{KNMI_WCS}&service=wcs&request=getcoverage&FORMAT=NetCDF4&CRS=EPSG%3A4326"
             f"&BBOX={w},{s},{e},{n}&WIDTH={width}&HEIGHT={height}&time={when}:00Z&coverage=cloud_area_fraction")
        try:
            r = requests.get(q, timeout=60)
            r.raise_for_status()
            with tempfile.TemporaryDirectory(dir=CACHE) as d:
                f = Path(d) / "m.nc"
                f.write_bytes(r.content)
                ds = xr.open_dataset(f, engine="netcdf4").load()
        except (requests.RequestException, OSError, ValueError) as err:
            print(f"{when}: {err}", file=sys.stderr)
            continue
        if str(ds.time.values[0])[:16] != when:
            print(f"{when}: KNMI gave {str(ds.time.values[0])[:16]}", file=sys.stderr)
            continue
        m = ds.cldmask.squeeze().transpose("y", "x").values.astype("float32")
        if ds.y.values[0] < ds.y.values[-1]:
            m = m[::-1]
        np.save(out, m)


# --- latency -----------------------------------------------------------------

def _knmi_newest():
    import xarray as xr
    lat, lon = _site()
    with tempfile.TemporaryDirectory(dir=CACHE) as d:
        f = Path(d) / "m.nc"
        f.write_bytes(_knmi("cloud_area_fraction", lat, lon, half=(0.2, 0.1)))
        return str(xr.open_dataset(f, engine="netcdf4").time.values[0])[:16] + "Z"


def _clm_newest():
    import eumdac
    store = eumdac.DataStore(eumdac.token.OAuth2Token())
    now = datetime.now(timezone.utc)
    p = next(iter(store.get_collection("EO:EUM:DAT:0678").search(dtstart=now - timedelta(minutes=60), dtend=now)), None)
    return None if p is None else p.sensing_end.strftime("%Y-%m-%dT%H:%MZ")


def latency(minutes, say=print):
    """Poll both each minute; a scan's delay is when it was first seen less
    its own time (KNMI's time is the scan's start; EUMETSAT's the scan's end)."""
    seen = {}
    end = time.time() + minutes * 60
    while time.time() < end:
        for name, get in (("KNMI", _knmi_newest), ("EUMETSAT CLM", _clm_newest)):
            try:
                s = get()
            except Exception as e:       # noqa: BLE001 - one feed failing never stops the other
                say(f"{name}: {type(e).__name__}: {e}")
                continue
            if s and seen.get(name) != s:
                if name in seen:          # the first is already out when we start: its delay is unknown
                    d = round((time.time() - _ts(s)) / 60, 1)
                    _append(LATENCY, {"t": time.time(), "feed": name, "scan": s, "first_seen_min": d})
                    say(f"{name} {s[11:16]} first seen {d} min after its time")
                seen[name] = s
        time.sleep(60)


# --- replay ------------------------------------------------------------------

WARN_MIN = 45            # rain.WARN_MIN: rain due within this is warned of
FRAME_DELAY_MIN = 5      # a composite is out about 5 min after its time (measured 18 December 2026)


def _warns(rate_now, first_wet_min, made, picture):
    """The alarm's rule on one forecast: rain over the site now, or due within
    WARN_MIN of when the forecast was had (its picture's time plus its
    lead); None when neither the site now nor any step is known."""
    if rate_now is not None and rate_now > WET:
        return True
    if first_wet_min is None:
        return False if rate_now is not None else None
    return picture + first_wet_min * 60 - made <= WARN_MIN * 60


def _score(warnings, wet, onsets):
    """Warnings [(time had, warns)] against what was seen. A warning is
    right when rain is seen over the site within WARN_MIN (+ the frames'
    15 min) of it, a false alarm otherwise; never both. A shower is warned
    of when a right warning came before its onset, its lead the earliest
    such within WARN_MIN + 15 min; it is missed otherwise."""
    span = (WARN_MIN + 15) * 60
    right, false = [], 0
    for t, w in warnings:
        if not w:
            continue
        seen = [wet[k] for k in wet if t - 900 < k <= t + span]
        if not seen:
            continue                   # nothing seen after it: unjudged
        if any(seen):
            right.append(t)
        else:
            false += 1
    per = []
    for o in onsets:
        lead = [o - t for t in right if 0 < o - t <= span]
        had = [t for t, w in warnings if 0 < o - t <= span and w is not None]
        per.append({"onset": _iso(o), "lead_min": round(max(lead) / 60) if lead else None, "forecasts_before": len(had)})
    n = sum(1 for _, w in warnings if w)
    return {"warnings": n, "right": len(right), "false_alarms": false, "showers": per}


def replay(days, say=print):
    """Each quarter-hour of the past `days`: the composite over the site (what
    was seen; None where it did not measure) and the nowcast from the frames
    to then, had FRAME_DELAY_MIN after its last frame, put through the
    alarm's rule. Beside it, our own radar's kept predictions put through the
    same rule, both judged only on the forecast times they share (a nowcast
    and one of ours had within 7.5 min of each other). Our predictions are
    not our alarm's decisions: the watch's state, the model and the station
    are not in them."""
    end = time.time() // 900 * 900 - 3600
    start = end - days * 86400
    seen = {}
    t = start - 2700
    while t <= end + 3600:
        f = frame(t)
        seen[t] = None if f is None else _near(f)
        t += 900
    wet = {k: v > WET for k, v in seen.items() if v is not None}
    onsets = [k for k in sorted(wet) if start <= k <= end and wet[k]
              and wet.get(k - 900) is False and wet.get(k - 1800) is False]
    mine = []
    t = start
    while t <= end:
        series = nowcast(t)
        if series is not None:
            had = t + FRAME_DELAY_MIN * 60
            mine.append((had, _warns(seen.get(t), _first_wet(series), had, t)))
        t += 900
        if int(t) % 21600 == 0:
            say(f"replay: {_iso(t)[:13]} done")
    ours = []
    for r in _rows(CACHE / "sky_predictions.jsonl"):
        if r.get("kind") != "rain" or not start <= r["t"] <= end:
            continue
        if r.get("arrives") is None:
            ours.append((r["t"], False))
        else:
            ours.append((r["t"], _ts(r["arrives"].replace("+00:00", "Z")) - r["t"] <= WARN_MIN * 60 or r["arrives"] == r["picture"]))
    pairs = [(a, b) for a in mine for b in ours if abs(a[0] - b[0]) <= 450]
    result = {"days": days, "from": _iso(start), "to": _iso(end), "rule": f"rain here, or due within {WARN_MIN} min",
              "showers_seen": len(onsets),
              "nowcast_all": _score(mine, wet, onsets),
              "matched_forecasts": len(pairs),
              "nowcast_matched": _score([a for a, _ in pairs], wet, onsets),
              "ours_matched": _score([b for _, b in pairs], wet, onsets)}
    _append(CACHE / "rain_replays.jsonl", {"t": time.time(), "code": _code(), **result})
    a, m, o = result["nowcast_all"], result["nowcast_matched"], result["ours_matched"]
    warned = lambda x: sum(1 for s in x["showers"] if s["lead_min"] is not None)  # noqa: E731
    say(f"replay {days} d, {len(onsets)} showers: nowcast alone warned {warned(a)}, {a['false_alarms']} false of "
        f"{a['warnings']} warnings; on the {len(pairs)} times both had a forecast: nowcast {m['right']} right, "
        f"{m['false_alarms']} false; ours {o['right']} right, {o['false_alarms']} false")
    return result


def improver_replay(days, say=print, lead_h=1):
    """IMPROVER's P(rain rate above 0) at each past hour, from the blend
    `lead_h` hours before it (as it was had then), against the composite
    over the site at that instant: the rate is an instantaneous one, so it is
    judged at its own validity time and nothing finer."""
    end = time.time() // 3600 * 3600 - 3600
    rows, leads = [], []
    for k in range(int(days * 24)):
        h = end - 3600 * k
        # the blend published by an hour before: its time plus the 15-20 min it takes (measured)
        b = datetime.fromtimestamp((h - lead_h * 3600 - 1200) // 900 * 900, timezone.utc)
        v = datetime.fromtimestamp(h, timezone.utc)
        key = (f"uk-spot-probabilities/{b:%Y/%m/%d}/T{b:%H%M}Z/{v:%Y%m%dT%H%M}Z-B{b:%Y%m%dT%H%M}Z-precip_rate.nc")
        head = requests.head(f"{SPOT}/{key}", timeout=30)
        if head.status_code != 200:
            continue
        lead = (h - datetime.strptime(head.headers["Last-Modified"], "%a, %d %b %Y %H:%M:%S %Z")
                .replace(tzinfo=timezone.utc).timestamp()) / 60
        got = _spot_read(f"{SPOT}/{key}", "rain")
        f = frame(h)
        if got is None or f is None or _near(f) is None:
            continue
        leads.append(lead)
        rows.append((got["p_above"].get("0"), _near(f) > WET))
    bins = [(0, 0.1), (0.1, 0.3), (0.3, 0.6), (0.6, 1.01)]
    out = {"days": days, "lead_h": lead_h, "hours": len(rows), "bins": [],
           "lead_from_published_min": [round(min(leads)), round(float(np.median(leads))), round(max(leads))] if leads else None}
    for lo, hi in bins:
        sel = [w for p, w in rows if p is not None and lo <= p < hi]
        out["bins"].append({"p": f"{lo:.0%}-{min(hi, 1):.0%}", "hours": len(sel),
                            "rain_seen_pct": round(100 * sum(sel) / len(sel)) if sel else None})
    _append(CACHE / "rain_replays.jsonl", {"t": time.time(), "improver": out})
    say("IMPROVER " + f"{lead_h} h ahead, {len(rows)} hours: " + "; ".join(
        f"P {b['p']}: {b['hours']} h, rain seen {b['rain_seen_pct']}%" for b in out["bins"]))
    return out


OBS = "https://met-office-land-observations-data.s3.eu-west-2.amazonaws.com"
OBS_KEPT = CACHE / "met_obs"           # one CSV per station-hour: the archive keeps 7 days only
OBS_STATIONS = ("altnahinch_filters", "giants_causeway", "ballypatrick_forest", "magilligan_no_2",
                "banagher_caugh_hill")   # within 40 km of the site, the nearest first (18 December 2026)


def obs_fetch(say=print):
    """Every hourly file of the nearby stations' one-minute observations not
    yet kept: rain in each minute, and cloud where the station measures it.
    Rain gauges 15-36 km off: a second check on the radar, not the garden."""
    OBS_KEPT.mkdir(parents=True, exist_ok=True)
    x = requests.get(OBS + "/", params={"list-type": "2", "delimiter": "/", "max-keys": "1000"}, timeout=60).text
    hours = re.findall(r"<Prefix>(\d{12}_\d{12}_\d{12}/)</Prefix>", x)
    got = 0
    for h in hours:
        for key, _ in _keys(OBS, h):
            name = key.split("/")[-1]
            if not any(name.startswith(st + "_automatic") for st in OBS_STATIONS):
                continue
            out = OBS_KEPT / (h.rstrip("/") + "-" + name)
            if out.exists():
                continue
            r = requests.get(f"{OBS}/{key}", timeout=60)
            if r.status_code == 200:
                out.write_bytes(r.content)
                got += 1
    say(f"minute observations: {got} new station-hours kept ({len(hours)} hours listed)")
    return got


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--replay", type=float, metavar="DAYS")
    ap.add_argument("--latency", type=float, metavar="MINUTES")
    ap.add_argument("--improver-replay", type=float, metavar="DAYS")
    ap.add_argument("--obs", action="store_true", help="keep the nearby stations' minute observations")
    ap.add_argument("--feed", default="KNMI", choices=("KNMI", "EUMETSAT"))
    ap.add_argument("--grid", nargs="+", metavar="ARG",
                    help="S,W,N,E WIDTH HEIGHT YYYY-MM-DDTHH:MM=FILE.npy ...: KNMI's mask on that grid")
    a = ap.parse_args()
    import activity
    if a.grid:
        box = tuple(float(x) for x in a.grid[0].split(","))
        grid(box, int(a.grid[1]), int(a.grid[2]), [x.split("=", 1) for x in a.grid[3:]], a.feed)
        sys.exit(0)
    if a.obs:
        with activity.job("met-obs") as job:
            obs_fetch(say=job.say)
        sys.exit(0)
    if a.improver_replay:
        with activity.job("improver-replay") as job:
            print(json.dumps(improver_replay(a.improver_replay, say=job.say), indent=1))
        sys.exit(0)
    if a.replay:
        with activity.job("met-replay") as job:
            print(json.dumps(replay(a.replay, say=job.say), indent=1))
    elif a.latency:
        with activity.job("cloud-latency") as job:
            latency(a.latency, say=job.say)
    else:
        for f in (radar_round, improver_round):
            f()
    sys.exit(0)
