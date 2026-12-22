"""Network data for tonight.py: weather, seeing, light pollution, comets,
bright supernovae, and the news.

Every fetch returns None on failure, so the report degrades instead of dying
when the laptop is out of Wi-Fi range.
"""
import csv
import gzip
import io
import json
import math
import os
import re
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import requests

import records

import config  # noqa: E402

CACHE = config.DATA / "cache"   # with the rest of the kept files (the code's folder before 20 Nov 2026)
TIMEOUT = 25
HEADERS = {"User-Agent": "telescopeyoke/0.1 (personal observing planner)"}


# Where each cached key's data comes from, by the key's first word.
SOURCES = {
    "weather8w": ("Open-Meteo", "https://open-meteo.com"),
    "weatherpast": ("Open-Meteo", "https://open-meteo.com"),
    "weathercentres": ("Open-Meteo, four centres", "https://open-meteo.com/en/docs#models"),
    "meteosource": ("Meteosource", "https://www.meteosource.com"),
    "winds": ("Open-Meteo, winds aloft", "https://open-meteo.com/en/docs"),
    "metobs": ("Met Office land observations", "https://datahub.metoffice.gov.uk"),
    "seeing": ("7Timer ASTRO", "https://www.7timer.info"),
    "lightpollution": ("Lorenz light-pollution atlas", "https://djlorenz.github.io/astronomy/lp/"),
    "news": ("in-the-sky.org and headlines", "https://in-the-sky.org"),
    "supernovae": ("Rochester active supernovae", "https://www.rochesterastronomy.org/snimages/snactive.html"),
    "tnsall": ("Transient Name Server, the day's list", "https://www.wis-tns.org"),
    "tnstoday": ("Transient Name Server, the hours since", "https://www.wis-tns.org"),
    "gladenear": ("GLADE+ near galaxies", "https://vizier.cds.unistra.fr/viz-bin/VizieR?-source=VII/291"),
    "tcrb": ("AAVSO, T CrB", "https://www.aavso.org"),
    "comets": ("COBS and JPL Horizons", "https://cobs.si"),
    "aavso": ("AAVSO Target Tool", "https://targettool.aavso.org"),
    "arxiv": ("arXiv", "https://arxiv.org"),
}
# What each feed gave this run: fresh from the source, a copy kept within
# its time, an old copy kept because the source failed, or nothing.
used = {}


def _note(key, state, path, max_age_h):
    name, link = SOURCES.get(key.split("_")[0], (key, None))
    fetched = None
    if path.exists():
        fetched = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
    used[name] = {"source": name, "link": link, "state": state, "fetched": fetched,
                  "max_age_hours": max_age_h}


def freshness():
    """What each feed used this run gave: one row per source, with its state
    (fresh, cached, stale or unavailable) and when its data was fetched."""
    return sorted(used.values(), key=lambda r: r["source"])


def _cached(key, max_age_h, fetch):
    """Return fetch()'s JSON-able result, reusing a recent copy from disk.
    Each use is noted in `used`, so a report can say how old its data is."""
    path = CACHE / f"{key}.json"
    if path.exists() and time.time() - path.stat().st_mtime < max_age_h * 3600:
        _note(key, "cached", path, max_age_h)
        return json.loads(path.read_text(encoding="utf-8"))
    try:
        value = fetch()
    except (requests.RequestException, ValueError, KeyError, OSError):
        # A stale copy beats nothing, but is said to be stale.
        _note(key, "stale" if path.exists() else "unavailable", path, max_age_h)
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    if value is not None:
        CACHE.mkdir(exist_ok=True)
        records.write(path, value, indent=None)
        _note(key, "fresh", path, max_age_h)
    else:
        _note(key, "unavailable", path, max_age_h)
    return value


def _get(url, **params):
    r = requests.get(url, params=params, timeout=TIMEOUT, headers=HEADERS)
    r.raise_for_status()
    return r


# --- Weather: Open-Meteo (https://open-meteo.com, free, no key) -------------

WEATHER_VARS = (
    "cloud_cover,cloud_cover_low,cloud_cover_mid,cloud_cover_high,"
    "precipitation,precipitation_probability,temperature_2m,dew_point_2m,"
    "relative_humidity_2m,wind_speed_10m,wind_gusts_10m,wind_direction_10m,visibility"
)


def weather(lat, lon):
    """Hourly forecast as a dict of lists; 'time' is unix seconds (UTC)."""
    def fetch():
        return _get(
            "https://api.open-meteo.com/v1/forecast",
            latitude=lat, longitude=lon, hourly=WEATHER_VARS,
            forecast_days=8, past_days=1, timeformat="unixtime", timezone="UTC",
        ).json()["hourly"]
    return _cached(f"weather8w_{lat:.3f}_{lon:.3f}", 0.5, fetch)


# The four forecasting centres the clear spell is checked against (the same
# four as Meanwhile, https://meanwhileinspace.com). Open-Meteo's default forecast is
# one model: in the UK it is the Met Office's, and on 3 November 2026 it gave
# one clear hour while ECMWF, ICON and GFS all cleared 00:00-03:00.
OPEN_METEO_CENTRES = {"ukmo_seamless": "Met Office", "ecmwf_ifs025": "ECMWF",
                      "icon_seamless": "DWD ICON", "gfs_seamless": "NOAA GFS"}
# Meteosource (the Clear Skies app's forecast, shown by Gary on 16 November
# 2026) is a fifth, with a key of the person's own in [meteosource] key. Its
# free plan gives total cloud, rain, temperature and wind for 24 hours, and
# blends models of its own, so it is scored as a forecast like the others.
CENTRES = {**OPEN_METEO_CENTRES, "meteosource": "Meteosource"}
CENTRE_VARS = ("cloud_cover,precipitation,precipitation_probability,temperature_2m,"
               "dew_point_2m,wind_speed_10m,visibility")


def weather_centres(lat, lon):
    """Hourly forecasts from the four CENTRES in one request: 'time' (unix,
    UTC) and, per centre, a dict of the CENTRE_VARS lists (None where that
    centre does not reach)."""
    def fetch():
        h = _get(
            "https://api.open-meteo.com/v1/forecast",
            latitude=lat, longitude=lon, hourly=CENTRE_VARS, models=",".join(OPEN_METEO_CENTRES),
            forecast_days=8, timeformat="unixtime", timezone="UTC",
        ).json()["hourly"]
        n = len(h["time"])
        return {"time": h["time"],
                **{m: {v: h.get(f"{v}_{m}") or [None] * n for v in CENTRE_VARS.split(",")}
                   for m in OPEN_METEO_CENTRES}}
    w = _cached(f"weathercentres_{lat:.3f}_{lon:.3f}", 1, fetch)
    if w:
        w = dict(w, meteosource=_meteosource_on(w["time"], meteosource(lat, lon)))
    return w


def _key(section):
    try:
        import config
        return (config.load().get(section) or {}).get("key")
    except Exception:      # noqa: BLE001 - no config: no key
        return None


UKV = "ukmo_uk_deterministic_2km"   # the Met Office's own 2 km model


OBS = "https://data.hub.api.metoffice.gov.uk/observation-land/1/"


def metoffice_key():
    """The Weather DataHub Land Observations key: config.toml's [metoffice]
    key, else ~/.config/metoffice-obs.key (where it was first kept)."""
    key = _key("metoffice")
    path = Path.home() / ".config" / "metoffice-obs.key"
    return key or (path.read_text().strip() if path.exists() else None)


def station_obs(lat, lon):
    """The nearest Met Office land station's last hourly report (free plan,
    360 calls a day), or None without a key. Kept 20 minutes: two calls a
    look, at most about 144 a day."""
    key = metoffice_key()
    if not key:
        return None
    head = dict(HEADERS, apikey=key)

    def fetch():
        place = requests.get(OBS + "nearest", params=dict(lat=round(lat, 2), lon=round(lon, 2)),
                             headers=head, timeout=TIMEOUT).json()[0]
        r = requests.get(OBS + place["geohash"], headers=head, timeout=TIMEOUT)
        r.raise_for_status()
        last = max(r.json(), key=lambda o: o["datetime"])
        return {"area": place.get("area"), **last}
    return _cached(f"metobs_{lat:.2f}_{lon:.2f}", 1 / 3, fetch)


def meteosource(lat, lon):
    """Meteosource's hourly forecast for the next 24 h (free plan): {unix
    hour: {cloud_cover, precipitation, temperature_2m, wind_speed_10m}}, or
    None with no key or no answer. Kept an hour: 24 calls a day at most of
    the plan's 400."""
    key = _key("meteosource")
    if not key:
        return None

    def fetch():
        rows = requests.get("https://www.meteosource.com/api/v1/free/point", timeout=TIMEOUT, headers=HEADERS,
                            params=dict(lat=f"{lat:.3f}", lon=f"{lon:.3f}", sections="hourly",
                                        timezone="UTC", units="metric", key=key))
        rows.raise_for_status()
        out = {}
        for r in rows.json()["hourly"]["data"]:
            t = int(datetime.fromisoformat(r["date"]).replace(tzinfo=timezone.utc).timestamp())
            wind = (r.get("wind") or {}).get("speed")
            out[str(t)] = {"cloud_cover": (r.get("cloud_cover") or {}).get("total"),
                           "precipitation": (r.get("precipitation") or {}).get("total"),
                           "temperature_2m": r.get("temperature"),
                           "wind_speed_10m": None if wind is None else round(wind * 3.6, 1)}   # m/s to km/h, as Open-Meteo
        return out
    return _cached(f"meteosource_{lat:.3f}_{lon:.3f}", 1, fetch)


def _meteosource_on(times, ms):
    """Meteosource's hours on Open-Meteo's time list, None where it does not reach."""
    ms = ms or {}
    return {v: [(ms.get(str(int(t))) or {}).get(v) for t in times] for v in CENTRE_VARS.split(",")}


def weather_past(lat, lon, days=60):
    """The last `days` days' hourly air temperature, dew point and humidity
    as a dict of lists, 'time' in unix seconds (UTC): the model's own
    analysis, for setting a night's measurements beside its weather."""
    def fetch():
        return _get(
            "https://api.open-meteo.com/v1/forecast",
            latitude=lat, longitude=lon, hourly="temperature_2m,dew_point_2m,relative_humidity_2m",
            past_days=days, forecast_days=1, timeformat="unixtime", timezone="UTC",
        ).json()["hourly"]
    return _cached(f"weatherpast{days}_{lat:.3f}_{lon:.3f}", 1, fetch)


# The winds at the cloud's own heights, and the model's low, mid and high
# cloud: what tells clouds.py which layer the satellite saw moving. 13
# November 2026: the close map read the cloud over the site as still, the
# wide one 76 km/h from the W; the model had low cloud only, with 24 km/h
# from the WSW at 850 hPa and 85 km/h from the W at 300 hPa.
WIND_LEVELS = {"low": 850, "mid": 700, "high": 300}


def winds(lat, lon):
    """Hourly winds (km/h, direction from) at WIND_LEVELS' pressures, with
    cloud_cover_low/mid/high, as a dict of lists; 'time' unix seconds (UTC)."""
    hourly = ",".join([f"{k}_{p}hPa" for p in WIND_LEVELS.values() for k in ("wind_speed", "wind_direction")]
                      + [f"cloud_cover_{layer}" for layer in WIND_LEVELS])

    def fetch():
        return _get("https://api.open-meteo.com/v1/forecast", latitude=lat, longitude=lon, hourly=hourly,
                    past_days=1, forecast_days=2, timeformat="unixtime", timezone="UTC").json()["hourly"]
    return _cached(f"winds_{lat:.3f}_{lon:.3f}", 1, fetch)


# --- Seeing and transparency: 7Timer ASTRO (https://www.7timer.info) --------

SEEING = {1: '<0.5"', 2: '0.5-0.75"', 3: '0.75-1"', 4: '1-1.25"',
          5: '1.25-1.5"', 6: '1.5-2"', 7: '2-2.5"', 8: '>2.5"'}
# Extinction in magnitudes per air mass.
TRANSPARENCY = {1: "<0.3", 2: "0.3-0.4", 3: "0.4-0.5", 4: "0.5-0.6",
                5: "0.6-0.7", 6: "0.7-0.85", 7: "0.85-1", 8: ">1"}


def seeing(lat, lon):
    """3-hourly list of {time (unix), seeing, transparency} with codes 1-8,
    where 1 is best."""
    def fetch():
        d = _get("https://www.7timer.info/bin/astro.php", lon=lon, lat=lat,
                 ac=0, unit="metric", output="json", tzshift=0).json()
        init = datetime.strptime(d["init"], "%Y%m%d%H").replace(tzinfo=timezone.utc)
        return [
            {"time": init.timestamp() + p["timepoint"] * 3600,
             "seeing": p["seeing"], "transparency": p["transparency"]}
            for p in d["dataseries"]
        ]
    return _cached(f"seeing_{lat:.3f}_{lon:.3f}", 3, fetch)


# --- Light pollution: David Lorenz's atlas ----------------------------------
# https://djlorenz.github.io/astronomy/lp/ - modelled from VIIRS satellite
# data. The decoding below mirrors the atlas's own overlay map.

NATURAL_SKY = 22.0  # mag/arcsec², the atlas's unpolluted reference
ATLAS_YEAR = 2025
ZONES = [(0.01, "0"), (0.06, "1a"), (0.11, "1b"), (0.19, "2a"), (0.33, "2b"),
         (0.58, "3a"), (1.00, "3b"), (1.73, "4a"), (3.00, "4b"), (5.20, "5a"),
         (9.00, "5b"), (15.59, "6a"), (27.00, "6b"), (46.77, "7a")]
# Rough Bortle class by zenith brightness; Bortle is a visual scale, so this
# is only an indication.
BORTLE = [(21.99, 1), (21.89, 2), (21.69, 3), (20.49, 4), (19.50, 5),
          (18.94, 6), (18.38, 7)]


def bortle(sqm):
    return next((b for limit, b in BORTLE if sqm >= limit), 8)


def light_pollution(lat, lon):
    """{'ratio': artificial/natural brightness, 'sqm', 'zone', 'bortle'} at
    the zenith on a moonless night, or None."""
    def fetch():
        lon_from_dateline = (lon + 180.0) % 360.0
        lat_from_start = lat + 65.0
        tx = int(lon_from_dateline // 5) + 1
        ty = int(lat_from_start // 5) + 1
        if not 1 <= ty <= 28:
            return None
        raw = gzip.decompress(_get(
            "https://djlorenz.github.io/astronomy/binary_tiles/"
            f"{ATLAS_YEAR}/binary_tile_{tx}_{ty}.dat.gz").content)
        # 600x600 grid at 1/120°: a 2-byte value for the corner, then 1-byte
        # deltas, down the first column and along each row.
        d = np.frombuffer(raw, dtype=np.int8).astype(int)
        ix = round(120 * (lon_from_dateline - 5 * (tx - 1) + 1 / 240))
        iy = round(120 * (lat_from_start - 5 * (ty - 1) + 1 / 240))
        value = 128 * d[0] + d[1]
        value += sum(d[600 * i + 1] for i in range(1, iy))
        value += sum(d[600 * (iy - 1) + 1 + i] for i in range(1, ix))
        ratio = (5.0 / 195.0) * (math.exp(0.0195 * value) - 1.0)
        sqm = NATURAL_SKY - 2.5 * math.log10(1.0 + ratio)
        return {
            "ratio": round(ratio, 3), "sqm": round(sqm, 2),
            "zone": next((z for limit, z in ZONES if ratio < limit), "7b"),
            "bortle": bortle(sqm), "source": f"Lorenz atlas {ATLAS_YEAR}",
        }
    return _cached(f"lightpollution_{lat:.4f}_{lon:.4f}", 24 * 90, fetch)


# --- News: the sky's events in the days ahead, and the latest headlines ---------

SKY_EVENTS = "https://in-the-sky.org/rss.php?feed=dfan"     # each item dated on its event's day
HEADLINES = {"Universe Today": "https://www.universetoday.com/feed/",
             "BAA": "https://britastro.org/feed"}
EVENT_DAYS = 4        # events from today to this many days ahead
HEADLINE_DAYS = 2     # headlines published in this many days
MAX_HEADLINES = 6


def read_rss(text, source):
    """An RSS feed's items (its bytes, so the parser reads their encoding as
    declared): source, title, link and when (UTC, ISO)."""
    from email.utils import parsedate_to_datetime
    from xml.etree import ElementTree
    out = []
    for item in ElementTree.fromstring(text).iter("item"):
        try:
            when = parsedate_to_datetime(item.findtext("pubDate") or "").astimezone(timezone.utc)
        except (TypeError, ValueError):
            continue
        out.append({"source": source, "title": " ".join((item.findtext("title") or "").split()),
                    "link": (item.findtext("link") or "").strip(), "when": when.isoformat()})
    return out


def news(now):
    """The sky's events from today to EVENT_DAYS ahead, then the headlines of
    the last HEADLINE_DAYS, newest first; whichever feed fails is left out."""
    def fetch():
        rows = []
        for source, url in [("in-the-sky.org", SKY_EVENTS)] + list(HEADLINES.items()):
            try:
                r = requests.get(url, timeout=TIMEOUT, headers=HEADERS)
                r.raise_for_status()
                rows += read_rss(r.content, source)
            except (requests.RequestException, ValueError, SyntaxError):
                continue
        return rows or None
    return news_now(_cached("news", 6, fetch) or [], now)


def news_now(rows, now):
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    events, headlines = [], []
    for r in rows:
        when = datetime.fromisoformat(r["when"])
        if r["source"] == "in-the-sky.org":
            if day <= when < day + timedelta(days=EVENT_DAYS + 1):
                events.append(dict(r, kind="event"))
        elif timedelta(0) <= now - when <= timedelta(days=HEADLINE_DAYS):
            headlines.append(dict(r, kind="headline"))
    events.sort(key=lambda r: r["when"])
    headlines.sort(key=lambda r: r["when"], reverse=True)
    return events + headlines[:MAX_HEADLINES]


# --- Supernovae: the Rochester list of those still being measured --------------

ACTIVE_SUPERNOVAE = "https://www.rochesterastronomy.org/snimages/snactive.html"
SUPERNOVA_MAG_LIMIT = 15.5   # news worth a night: this rig reaches about 17 in a stack
SUPERNOVA_DAYS = 30          # its latest magnitude measured within this many days
_SUPERNOVA_ROW = re.compile(r'<tr><td><a href="\.\./supernova\.html#[^"]*"[^>]*>([^<]+)</a></td>(.*?)</tr>')


def read_supernovae(text):
    """The rows of Rochester's table of active supernovae: name, host galaxy,
    position, latest magnitude and when, type, and the brightest it got. The
    page repeats each one in several tables; each is kept once."""
    out = {}
    for name, rest in _SUPERNOVA_ROW.findall(text):
        cells = [re.sub(r"<[^>]+>", "", c).strip() for c in rest.removeprefix("<td>").removesuffix("</td>").split("</td><td>")]
        try:
            host, ra, dec, _, mag, seen, kind, _, peak, _, first = cells[:11]
            h, m, s = (float(v) for v in ra.split(":"))
            d, dm, ds = (abs(float(v)) for v in dec.split(":"))
            row = {"id": f"SN {name}", "host": host, "type": kind,
                   "ra": round(15 * (h + m / 60 + s / 3600), 5),
                   "dec": round((-1 if dec.startswith("-") else 1) * (d + dm / 60 + ds / 3600), 5),
                   "mag": float(mag.rstrip("*")), "last_seen": seen.replace("/", "-"),
                   "peak_mag": float(peak.rstrip("*")) if peak else None, "discovered": first.replace("/", "-")}
        except ValueError:
            continue
        out.setdefault(name, row)
    return list(out.values())


def supernovae(now):
    """Supernovae brighter than SUPERNOVA_MAG_LIMIT at their latest
    measurement, made within SUPERNOVA_DAYS of `now` (a UTC datetime)."""
    def fetch():
        r = requests.get(ACTIVE_SUPERNOVAE, timeout=TIMEOUT, headers=HEADERS)
        r.raise_for_status()
        return [s for s in read_supernovae(r.text) if s["mag"] <= SUPERNOVA_MAG_LIMIT + 1]
    return bright_now(_cached("supernovae", 12, fetch) or [], now)


def bright_now(rows, now, limit=SUPERNOVA_MAG_LIMIT, days=SUPERNOVA_DAYS):
    """The rows bright enough, measured recently enough, brightest first."""
    def recent(s):
        try:
            seen = datetime.strptime(s["last_seen"], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        except ValueError:
            return False
        return (now - seen).days <= days
    return sorted((s for s in rows if s["mag"] <= limit and recent(s)), key=lambda s: s["mag"])


# --- New transients of any kind: the Transient Name Server's own lists -----------
# Rochester's page is supernovae. A Galactic nova or a dwarf nova's outburst is
# not on it: of the 11 reports at 15.5 or brighter that could be seen from here
# between 1 October and 22 December 2026, it had 3, and not the nova of magnitude
# 10.3 on 18 October. The Server gives its whole list once a day, just after 00:00
# UT, each day's changes beside it, and each hour's on the hour (its newsfeed, 5
# November 2026), so a report shows here within about an hour of being public.

TNS_LISTS = "https://www.wis-tns.org/sites/default/files/tns_public_objects/tns_public_objects"
TRANSIENT_DAYS = 14          # found within this many days: novae and outbursts fade fast
# A supernova is faint when it is announced: SN 2026aaiv in NGC 7331 was 17.3, and 11.5 at its
# best. One lying on a galaxy of the catalogue is listed down to what a night's stack reaches.
ON_GALAXY_LIMIT = 17.5
LEAST_GALAXY = 2.0           # arcminutes across: smaller ones are too many and too far
# The galaxies near enough for a supernova to be caught young here: GLADE+ within 27 Mpc
# (a redshift of about 0.006), from VizieR or its mirror. Of the year to 22 December 2026 it places all four
# supernovae worth dropping everything for (design.md); the catalogue misses SN 2025aico's galaxy.
GLADE = ("https://vizier.cds.unistra.fr/viz-bin/asu-tsv", "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv")
NEAR_MPC = 27
NEAR_KPC = 15                # from its middle: in that year the chance alignments with our own stars began at 17
LEAST_LUMINOUS = -12.0       # fainter than this at the galaxy's distance is a nova, not a supernova
T_CRB = {"id": "T CrB", "ra": 239.87567, "dec": 25.92017}
T_CRB_ERUPTING = 8.0         # it stands near 10 and erupted to about 2.5 in 1866 and 1946


def read_tns(lines, since, limit=ON_GALAXY_LIMIT):
    """The Server's list (its lines; the first is only its date) as rows for the
    objects found since a day (YYYY-MM-DD) at `limit` or brighter."""
    rows = iter(lines)
    next(rows, None)
    out = []
    for r in csv.DictReader(rows):
        if r["discoverydate"][:10] < since:
            continue
        try:
            mag, ra, dec = float(r["discoverymag"]), float(r["ra"]), float(r["declination"])
        except ValueError:
            continue
        if not 0 < mag <= limit or r["type"] == "FRB":      # some radio bursts and fluxes are filed as magnitude 0
            continue
        out.append({"id": f"{r['name_prefix']} {r['name']}", "ra": round(ra, 5), "dec": round(dec, 5), "mag": mag,
                    "type": r["type"] or "not classified", "discovered": r["discoverydate"][:10],
                    "found_at": r["discoverydate"][:19],
                    "by": r["source_group"] if r["source_group"] not in ("", "None") else r["reporters"][:60]})
    return out


def _tns_rows(now):
    """The last 30 days' rows: the whole list (kept 12 h), then yesterday's changes
    and today's hours so far (kept half an hour), the newest word on each object
    winning. Hours not out yet, or left from yesterday, change nothing."""
    import brokers
    key, bot_id, bot_name = brokers.tns_settings()
    since = f"{now - timedelta(days=30):%Y-%m-%d}"

    def read(part, timeout=20):
        r = requests.get(f"{TNS_LISTS}{part}.csv.zip", headers={"User-Agent": brokers.tns_marker(bot_id, bot_name)},
                         timeout=timeout)
        r.raise_for_status()
        try:
            with zipfile.ZipFile(io.BytesIO(r.content)) as z, z.open(z.namelist()[0]) as f:
                return read_tns(io.TextIOWrapper(f, encoding="utf-8"), since)
        except zipfile.BadZipFile as problem:
            raise ValueError("the Server's list is not a zip file") from problem

    def changes():
        # Yesterday's file may not be out in the first minutes of a day; its hours still are.
        parts = [f"_{now - timedelta(days=1):%Y%m%d}"] + [f"_{h:02d}" for h in range(1, now.hour + 1)]
        got, failed = [], 0
        with ThreadPoolExecutor(4) as pool:
            for asked in [pool.submit(read, p) for p in parts]:
                try:
                    got += asked.result()
                except (requests.RequestException, ValueError):
                    failed += 1
        if failed == len(parts):
            raise ValueError("none of the Server's hourly lists could be read")
        return got
    rows = (_cached("tnsall", 12, lambda: read("", 120)) or []) + (_cached("tnstoday", 0.5, changes) or [])
    return list({r["id"].split()[-1]: r for r in rows}.values())


def on_galaxy(ra, dec):
    """The catalogue's galaxy a place lies on (within half its length), or None:
    the one whose middle is nearest for its size."""
    import sky
    best = None
    for g in sky.load_targets():
        if "galax" not in g["kind"] or (g["size"] or 0) < LEAST_GALAXY or abs(g["dec"] - dec) > g["size"] / 120:
            continue
        share = float(sky.separation(ra, dec, g["ra"], g["dec"])) / (g["size"] / 120)
        if share <= 1 and (best is None or share < best[0]):
            best = share, g["id"]
    return best and best[1]


def near_galaxies():
    """GLADE+'s galaxies within NEAR_MPC as [name, ra, dec, Mpc], kept 90 days."""
    def fetch():
        for url in GLADE:
            try:
                r = requests.get(url, timeout=(10, 60), headers=HEADERS, params={
                    "-source": "VII/291/gladep", "-out": "PGC,GWGC,HyperLEDA,RAJ2000,DEJ2000,dL",
                    "dL": f"<{NEAR_MPC}", "-out.max": "unlimited"})
                r.raise_for_status()
            except requests.RequestException:
                continue
            out = []
            for line in r.text.splitlines():
                cells = [c.strip() for c in line.split("\t")]
                try:
                    pgc, gwgc, leda, ra, dec, mpc = cells
                    out.append([next((n for n in (gwgc, leda) if n not in ("", "-")), f"PGC {pgc}"),
                                float(ra), float(dec), float(mpc)])
                except ValueError:
                    continue             # the comments and headings
            if len(out) > 5000:          # 12,803 on 22 December 2026; a page of excuses has none
                return out
        raise ValueError("neither VizieR nor its mirror gave GLADE+")
    return _cached("gladenear", 24 * 90, fetch) or []


def near_galaxy(ra, dec, mag, galaxies=None):
    """{name, mpc, kpc, absolute_mag} of the near galaxy a transient lies on, if it is
    as luminous there as a supernova, else None."""
    import sky
    g = near_galaxies() if galaxies is None else galaxies
    if not g:
        return None
    places = np.array([row[1:] for row in g], float)
    apart = np.radians(sky.separation(ra, dec, places[:, 0], places[:, 1]))
    kpc = apart * places[:, 2] * 1000
    absolute = mag - 5 * np.log10(places[:, 2]) - 25
    fits = np.flatnonzero((kpc <= NEAR_KPC) & (apart < math.radians(1.5)) & (absolute <= LEAST_LUMINOUS))
    if not len(fits):
        return None
    i = fits[np.argmin(kpc[fits])]
    return {"name": g[i][0], "mpc": round(float(places[i, 2]), 1), "kpc": round(float(kpc[i]), 1),
            "absolute_mag": round(float(absolute[i]), 1)}


def t_crb():
    """T Coronae Borealis as a transient's row if the AAVSO's observers have it
    erupting, else None. A known star, so the Server would not announce it: this
    asks for the last 3 days' visual and V measurements (kept an hour)."""
    def fetch():
        jd = time.time() / 86400 + 2440587.5
        r = _get("https://www.aavso.org/vsx/index.php", view="api.delim", ident="T CrB",
                 fromjd=f"{jd - 3:.2f}", delimiter="@@@")
        return [[float(x["JD"]), float(x["mag"])] for x in csv.DictReader(
            [line.replace("@@@", "\t") for line in r.text.splitlines()], delimiter="\t")
                if x["band"] in ("V", "Vis.") and x["fainterThan"] == "0"]
    newest = sorted(_cached("tcrb", 1, fetch) or [])[-3:]
    # Two of the last three: one bright report alone may be a slip.
    bright = [m for _, m in newest if m <= T_CRB_ERUPTING]
    if len(bright) < 2:
        return None
    day = datetime.fromtimestamp((newest[-1][0] - 2440587.5) * 86400, timezone.utc)
    return {**T_CRB, "mag": newest[-1][1], "type": "recurrent nova, ERUPTING", "discovered": f"{day:%Y-%m-%d}",
            "by": "AAVSO observers", "host": None, "near": None}


def transients(now, known=()):
    """New transients of any kind found in the last TRANSIENT_DAYS, at
    SUPERNOVA_MAG_LIMIT or brighter when found, or at ON_GALAXY_LIMIT and on a
    galaxy of the catalogue or a near one (`host`; `near` says how near), less those in `known` (supernovae() rows);
    brightest first, and T CrB when it erupts. The Server is not asked without
    its key (brokers.TNS_KEY_FILE)."""
    import brokers
    names = {k["id"].split()[-1] for k in known}
    since = f"{now - timedelta(days=TRANSIENT_DAYS):%Y-%m-%d}"
    out = [t_crb()]
    for r in _tns_rows(now) if brokers.tns_settings() else []:
        if r["discovered"] >= since and r["id"].split()[-1] not in names:
            near = near_galaxy(r["ra"], r["dec"], r["mag"])
            host = near["name"] if near else on_galaxy(r["ra"], r["dec"])
            if host or r["mag"] <= SUPERNOVA_MAG_LIMIT:
                out.append(dict(r, host=host, near=near))
    return sorted((r for r in out if r), key=lambda r: r["mag"])


# --- Comets: COBS for what is bright, JPL Horizons for where it is ----------

# A night's stack here reaches stars of about 17.8; a comet's light is
# spread over its coma, so 12 is taken as the faintest worth a frame, and
# the planner's score puts the faint ones below the bright.
COMET_MAG_LIMIT = 12
MAX_COMETS = 10


def _horizons_track(designation, lat, lon, elevation_m, start, stop):
    """RA/Dec (degrees) every 30 minutes between two UTC datetimes."""
    fmt = "%Y-%m-%d %H:%M"
    result = _get(
        "https://ssd.jpl.nasa.gov/api/horizons.api",
        format="json", COMMAND=f"'DES={designation};CAP;NOFRAG'",
        OBJ_DATA="'NO'", MAKE_EPHEM="'YES'", EPHEM_TYPE="'OBSERVER'",
        CENTER="'coord@399'",
        SITE_COORD=f"'{lon:.5f},{lat:.5f},{elevation_m / 1000:.3f}'",
        START_TIME=f"'{start.strftime(fmt)}'", STOP_TIME=f"'{stop.strftime(fmt)}'",
        STEP_SIZE="'30 m'", QUANTITIES="'1'", CSV_FORMAT="'YES'",
        ANG_FORMAT="'DEG'",
    ).json()["result"]
    body = result.split("$$SOE")[1].split("$$EOE")[0]
    track = []
    for line in body.strip().splitlines():
        cols = [c.strip() for c in line.split(",")]
        when = datetime.strptime(cols[0], "%Y-%b-%d %H:%M").replace(tzinfo=timezone.utc)
        track.append([when.timestamp(), float(cols[3]), float(cols[4])])
    return track


def comets(lat, lon, elevation_m, start, stop):
    """Comets currently brighter than COMET_MAG_LIMIT, each with a 'track' of
    [unix, ra_deg, dec_deg] rows covering start..stop (UTC datetimes)."""
    def fetch():
        listed = _get("https://cobs.si/api/comet_list.api",
                      **{"is-observed": "true", "cur-mag": COMET_MAG_LIMIT + 1,
                         "page": 1}).json()["objects"]
        out = []
        for c in listed:
            try:
                mag = float(c["current_mag"])
                perihelion = datetime.strptime(
                    c["perihelion_date"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
            except (TypeError, ValueError):
                continue
            # COBS keeps the last estimate for comets long past perihelion;
            # only trust magnitudes from the current apparition.
            if mag > COMET_MAG_LIMIT or abs((perihelion - start).days) > 400:
                continue
            out.append({"id": c["name"], "name": c["fullname"], "mag": mag})
        out = sorted(out, key=lambda c: c["mag"])[:MAX_COMETS]
        for c in out:
            c["track"] = _horizons_track(c["id"], lat, lon, elevation_m, start, stop)
        return out
    key = f"comets_{lat:.3f}_{lon:.3f}_{start:%Y%m%d}"
    return _cached(key, 12, fetch)


# --- Variable stars astronomers ask for: the AAVSO Target Tool ------------------
# https://targettool.aavso.org/TargetTool/api : the alerts and campaigns,
# and the stars of each section, with the cadence asked for and when the
# last measurement came in. It needs a free account's key (the Target Tool's
# settings page), kept in AAVSO_KEY_FILE or TY_AAVSO_KEY; without one it is
# not asked.

AAVSO_TARGETS = "https://targettool.aavso.org/TargetTool/api/v1/targets"
AAVSO_KEY_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/aavso-key"))


def aavso_key():
    """The Target Tool key, or None."""
    if os.environ.get("TY_AAVSO_KEY"):
        return os.environ["TY_AAVSO_KEY"].strip()
    try:
        return AAVSO_KEY_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def aavso_targets(lat, lon, min_alt=20):
    """Every Target Tool star up here in the coming night, all sections
    (alerts and campaigns among them), kept for 6 hours; None without a key."""
    key = aavso_key()
    if not key:
        return None

    def fetch():
        r = requests.get(AAVSO_TARGETS, auth=(key, "api_token"), timeout=TIMEOUT, headers=HEADERS,
                         params={"obs_section": ["all"], "observable": "true", "latitude": round(lat, 2),
                                 "longitude": round(lon, 2), "targetaltitude": min_alt, "sunaltitude": -12})
        r.raise_for_status()
        return r.json()["targets"]
    return _cached(f"aavso_{lat:.2f}_{lon:.2f}", 6, fetch)
