#!/usr/bin/env python3
"""Rain on the radar: where the nearest is, and when it gets here.

    ./rain.py                 the nearest rain, its movement, and when (and for
                              how long) rain upwind reaches the site
    ./rain.py --json
    ./rain.py --watch --every 15 --until 06:00 --flash "Living room"
                              look every 15 minutes (every 60 when the forecast
                              is clear and dry to the end and the radar has no
                              rain within 100 km; every 10 with rain that
                              near); a line (and the room's lights pulsed
                              blue) only when rain is due within WARN_MIN,
                              starts, or clears again

The radar is RainViewer's public composite (api.rainviewer.com: the national
radars, the Met Office's here, a picture every 10 minutes, the last two
hours, no forecast). A 3 x 3 block of zoom-7 tiles round the site covers
about 250 km each way at 0.7 km a pixel. The rain's movement is measured
between the last hour's radar pictures as the clouds' is (clouds._shift);
with too little rain on the map to measure, the cloud's movement from the
satellite (clouds.approach) is used and said.

The tiles asked for are ~180 km squares, so the request says the region,
not the place.

12 November 2026: a shower at about 23:50 had the scope bagged in a hurry;
the person asked for a warning, and whether it is a quick shower or the
night's end.
"""
import argparse
import io
import json
import math
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import requests
from PIL import Image

import config
import interface

API = "https://api.rainviewer.com/public/weather-maps.json"
ZOOM = 7                 # the deepest the public tiles go
TILES = 1                # tiles each side of the site's: a 3 x 3 block
NEAR_KM = 5              # rain this close to a point on the track counts as there
WARN_MIN = 45            # rain due within this: a warning
STALE_MIN = 30           # a radar picture older than this is history, not the rain now (the service sends one each 10)
SHOWER_MIN = 30          # rain lasting no more than this on the track: a shower
AHEAD_H = 4
STATE = config.DATA / "cache" / "rain.json"
MAP = config.DATA / "cache" / "rain-map.npz"      # the newest radar picture, for the stream's cloud map
MAX_RAIN_KMH = 100       # the fastest rain the movement is looked for at


def _pixel(lat, lon):
    n = 2 ** ZOOM * 256
    x = (lon + 180) / 360 * n
    y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def _frame(host, path, x0, y0):
    """The 3 x 3 tiles of one radar picture, as rain (True) or not."""
    size = 256 * (2 * TILES + 1)
    rain = np.zeros((size, size), bool)
    for j in range(-TILES, TILES + 1):
        for i in range(-TILES, TILES + 1):
            r = requests.get(f"{host}{path}/256/{ZOOM}/{x0 + i}/{y0 + j}/0/0_0.png", timeout=15)
            r.raise_for_status()
            alpha = np.asarray(Image.open(io.BytesIO(r.content)).convert("RGBA"))[..., 3]
            rain[(j + TILES) * 256:(j + TILES + 1) * 256, (i + TILES) * 256:(i + TILES + 1) * 256] = alpha > 0
    return rain


def _keep_map(rain, x0, y0, taken):
    try:
        MAP.parent.mkdir(parents=True, exist_ok=True)
        part = MAP.with_name("rain-map.part.npz")
        np.savez_compressed(part, rain=rain, corner=(x0, y0), taken=taken)
        part.replace(MAP)
    except OSError:
        pass


def painted(picture, box, now=None):
    """(`picture` with the radar's rain in blue, when the radar saw it), or
    (picture, None) when there is no radar picture fresh enough. `box` is the
    picture's south, west, north and east; its rows are even in latitude."""
    try:
        with np.load(MAP) as kept:
            rain, (x0, y0), taken = kept["rain"], kept["corner"], float(kept["taken"])
    except (OSError, ValueError, KeyError):
        return picture, None
    if (now or time.time()) - taken > STALE_MIN * 60:
        return picture, None
    south, west, north, east = box
    w, h = picture.size
    n = 2 ** ZOOM * 256
    col = ((west + (np.arange(w) + 0.5) / w * (east - west) + 180) / 360 * n - x0).astype(int)
    lat = np.radians(north - (np.arange(h) + 0.5) / h * (north - south))
    row = ((1 - np.arcsinh(np.tan(lat)) / math.pi) / 2 * n - y0).astype(int)
    inside = ((row >= 0) & (row < rain.shape[0]))[:, None] & ((col >= 0) & (col < rain.shape[1]))[None]
    wet = rain[np.clip(row, 0, rain.shape[0] - 1)][:, np.clip(col, 0, rain.shape[1] - 1)] & inside
    out = np.asarray(picture.convert("RGB")).astype(float)
    wet &= np.ptp(out, axis=2) < 70             # the coast and the telescope's ring stay on top
    out[wet] = out[wet] * 0.55 + np.array((30, 110, 255)) * 0.45
    return Image.fromarray(out.astype(np.uint8)), taken


WET_CODES = range(9, 31)   # Met Office weather codes: showers, drizzle, rain, sleet, hail, snow, thunder


def model_rain(lat, lon, hours=AHEAD_H):
    """The Met Office UKV model's rain at the site (feeds.ukv_rain): a
    forecast from a weather service, kept apart from the radar (observed) and
    from our own carrying of the radar along (extrapolation). 7 December
    2026: the radar's faintest pixels read as rain over the site at 15:40
    while the airports and the person saw none."""
    import feeds
    r = feeds.ukv_rain(lat, lon, hours)
    if not r:
        return None
    # the copy's own state, noted by feeds as it was read: "stale" is an old copy kept when the fetch failed
    got = feeds.used.get(feeds.SOURCES.get("ukvrain", ("Open-Meteo",))[0], {})
    wet = [(t, mm) for t, mm in zip(r["time"], r["precipitation"]) if mm and mm >= 0.1]
    # Open-Meteo lists the UKV as hourly, updated every hour, and says "UKMO
    # open-data has an additional delay of 4 hours": its quarters are not the
    # model's own, and its newest run is hours old (checked 18 December 2026).
    return {"source": "Met Office UKV 2 km model, hourly, its open data 4 h late (Open-Meteo)", "kind": "forecast",
            "first_wet": wet[0][0] + "Z" if wet else None, "most_mm_15min": max([mm for mm in r["precipitation"] if mm is not None] or [0]),
            "wet_quarters": len(wet), "quarters": len(r["time"]),
            "stale": got.get("state") == "stale", "fetched": got.get("fetched")}


def _model_or_none(lat, lon):
    try:
        return model_rain(lat, lon, AHEAD_H)
    except Exception:          # noqa: BLE001 - a fallback that fails is just absent
        return None


def station_rain(lat, lon):
    """What the nearest Met Office land station saw falling in its last
    hourly report (feeds.station_obs): observed on the ground, the check a
    radar echo is set against. Its weather code says what falls, not how
    much."""
    import feeds
    last = feeds.station_obs(lat, lon)
    if not last:
        return None
    code = last.get("weather_code")
    return {"source": f"Met Office station, {last.get('area') or 'nearest'}", "kind": "observed",
            "at": last["datetime"], "weather_code": code, "wet": code in WET_CODES if code is not None else None}


def look(site=None):
    import concurrent.futures

    import clouds
    from scipy.ndimage import binary_dilation
    site = site or config.load()["site"]
    lat, lon = site["latitude"], site["longitude"]
    try:
        maps = requests.get(API, timeout=15).json()
        past = maps["radar"]["past"]
    except (requests.RequestException, ValueError, KeyError) as e:
        return {"error": f"the radar service could not be read ({type(e).__name__})", "model": _model_or_none(lat, lon)}
    if not past:
        # the model stands alone when the radar is gone: it is what it is there for
        return {"error": "the radar service has no pictures just now", "model": _model_or_none(lat, lon)}
    gx, gy = _pixel(lat, lon)
    x0, y0 = int(gx // 256), int(gy // 256)
    sx, sy = gx - (x0 - TILES) * 256, gy - (y0 - TILES) * 256        # the site in the block, pixels
    km = 40075.0 * math.cos(math.radians(lat)) / (2 ** ZOOM * 256)   # km a pixel, both ways (Mercator)
    chosen = [past[-7], past[-4], past[-1]] if len(past) >= 7 else [past[0], past[-1]]
    try:
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            frames = list(pool.map(lambda f: _frame(maps["host"], f["path"], x0, y0), chosen))
    except Exception as e:       # noqa: BLE001 - any picture lost: the model still stands
        return {"error": f"the radar pictures could not be fetched ({type(e).__name__})",
                "model": _model_or_none(lat, lon)}
    now = frames[-1]
    _keep_map(now, (x0 - TILES) * 256, (y0 - TILES) * 256, chosen[-1]["time"])
    taken = datetime.fromtimestamp(chosen[-1]["time"])
    age_min = max(0.0, (datetime.now() - taken).total_seconds() / 60)
    answer = {"picture": taken.strftime("%H:%M"), "picture_at": taken.astimezone().isoformat(),
              "rain_here": bool(now[int(sy), int(sx)]), "age_min": round(age_min, 1),
              # Older than this, the picture is history: kept, never said as the rain now.
              "stale": age_min > STALE_MIN}
    if not answer["stale"]:
        # A stale picture is not a new look at the sky: kept out of the scores.
        clouds.note_seen("radar", "rain", answer["rain_here"], f"radar {answer['picture']}",
                     at=answer["picture_at"])

    ys, xs = np.nonzero(now)
    if len(xs):
        east, north = (xs - sx) * km, (sy - ys) * km
        dist = np.hypot(east, north)
        i = int(np.argmin(dist))
        answer["nearest_km"] = round(float(dist[i]))
        answer["nearest_bearing"] = clouds._compass(math.degrees(math.atan2(east[i], north[i])) % 360)
        answer["rain_share"] = round(float(now.mean()), 3)
    else:
        answer["nearest_km"] = None

    # The movement: the rain's own, or the cloud's from the satellite.
    move, source = None, None
    if len(frames) == 3 and frames[0].sum() > 200 and now.sum() > 200:
        minutes = (chosen[-1]["time"] - chosen[0]["time"]) / 60
        # The search reaches 100 km/h over the pair's minutes: at 60 px, the
        # cloud's limit, an hour's pair stopped at about 42 km/h here.
        reach = max(60, int(MAX_RAIN_KMH * minutes / 60 / km))
        s = clouds._shift(frames[0].astype(float), now.astype(float), max_px=min(reach, frames[0].shape[0] // 2 - 1))
        if s:
            move, source = (s[0] * km / minutes * 60, -s[1] * km / minutes * 60), "the rain's own movement"
    if move is None:
        cloud = clouds.approach(site, fresh_s=900)
        if cloud.get("move_kmh"):
            move, source = tuple(cloud["move_kmh"]), "the cloud's movement on the satellite"
    # The model's winds: rain is carried by the wind of its cloud's layer.
    # A movement that matches no layer's wind is not the rain's (13 November
    # 2026: the radar read rain 65 km N as 3 km/h from the NE while the
    # model's 850 and 700 hPa winds blew 25-45 km/h from the SW); then the
    # 700 hPa wind, the one rain is steered by, carries it hour by hour.
    hourly = None
    steer = clouds._steering(site, datetime.fromtimestamp(chosen[-1]["time"], timezone.utc))
    if steer and "mid" in steer:
        layer = clouds._which_layer(move, steer) if move is not None and math.hypot(*move) >= clouds.SLOW_KMH else None
        if layer is None:
            if move is not None:
                answer["own_movement"] = (f"{source}: from the {clouds._from(move)} at {round(math.hypot(*move))} "
                                          "km/h, no layer's wind")
            c = steer["mid"]
            move, hourly = c["move"], c["hourly"]
            source = f"the model's {c['hpa']} hPa wind, hour by hour"
        else:
            source += f", the {layer} cloud's wind"
    answer["movement_from"] = source
    answer["model"] = _model_or_none(lat, lon)        # a failing extra source never loses the radar's answer
    try:
        answer["station"] = station_rain(lat, lon)
    except Exception:          # noqa: BLE001
        answer["station"] = None
    if move is None or answer["nearest_km"] is None:
        answer["arrives_min"] = 0 if answer["rain_here"] else None
        answer["lines"] = lines(answer)
        return answer
    answer["speed_kmh"] = round(math.hypot(*move))
    answer["moving_from"] = clouds._compass((math.degrees(math.atan2(move[0], move[1])) + 180) % 360)

    near = binary_dilation(now, iterations=max(1, round(NEAR_KM / km)))
    size = now.shape[0]

    def along(m):
        """(minutes until rain upwind reaches the site, minutes it lasts on the track)."""
        f = math.hypot(*m) / max(math.hypot(*move), 1e-9)          # the range: the same path, faster or slower
        path = clouds._path(taken, move=move) if hourly is None else clouds._path(taken, hourly=hourly)
        start = None
        for k, (de, dn) in enumerate(path[:AHEAD_H * 12 + 1]):
            minutes = 5 * k
            x = round(sx - de * f / km)
            y = round(sy + dn * f / km)
            if not (0 <= x < size and 0 <= y < size):
                return start, None
            wet = bool(near[y, x])
            if start is None and wet:
                start = minutes
            elif start is not None and not wet:
                return start, minutes - start
        return start, None

    best, lasts = along(move)
    # Arrival counted from the picture (for the scores) and from now (for a
    # warning): a picture 20 minutes old saying 55 minutes is 35 from now.
    answer["arrives_in_min"] = None if best is None else max(0, round(best - answer["age_min"]))
    others = [along((move[0] * f, move[1] * f))[0] for f in (0.75, 1.25)]
    starts = [s for s in [best] + others if s is not None]
    answer.update(arrives_min=best, lasts_min=lasts,
                  arrives_range_min=[min(starts), max(starts)] if starts else None)
    answer["lines"] = lines(answer)
    clouds.note_prediction("rain", answer["picture_at"], best, answer["arrives_range_min"], lasts,
                           speed_kmh=answer["speed_kmh"], moving_from=answer["moving_from"])
    return answer


def kind(lasts):
    if lasts is None:
        return "its end beyond the radar's reach: more than a shower, maybe the night's end"
    return f"a shower, about {lasts} min" if lasts <= SHOWER_MIN else f"lasting about {lasts} min"


def lines(a):
    if a.get("error"):
        return [f"rain: {a['error']}"]
    # From the radar picture's time, not now.
    clock = lambda m: (datetime.fromisoformat(a["picture_at"]) + timedelta(minutes=m)).strftime("%H:%M")  # noqa: E731
    out = [f"radar {a['picture']} (observed, any echo at all counts): "
           + ("RAIN OVER THE SITE" if a["rain_here"] else "no rain over the site")]
    m = a.get("model")
    if m:
        out.append(f"forecast, {m['source']}: " + (f"rain from {m['first_wet'][11:16]} UT, up to {m['most_mm_15min']} mm a quarter hour"
                   if m["first_wet"] else f"dry for the next {m['quarters'] // 4} h"))
    else:
        out.append("forecast, Met Office UKV model: unavailable")
    st = a.get("station")
    if st:
        out.append(f"observed, {st['source']} at {st['at'][11:16]} UT: "
                   + ("unknown" if st["wet"] is None else "rain or showers falling" if st["wet"] else "nothing falling")
                   + f" (weather code {st['weather_code']})")
    if a["nearest_km"] is None:
        out.append("no rain within about 250 km")
        return out
    out.append(f"nearest rain {a['nearest_km']} km {a['nearest_bearing']}")
    if a.get("speed_kmh") is not None:
        out.append(f"moving from the {a['moving_from']} at about {a['speed_kmh']} km/h ({a['movement_from']})"
                   + (f"; the radar's own reading, {a['own_movement']}, not used" if a.get("own_movement") else ""))
    if a.get("arrives_min") is None:
        out.append(f"no rain on its way here within {AHEAD_H} h at that speed")
    elif a["arrives_min"] > 0:
        lo, hi = a["arrives_range_min"]
        out.append(f"rain reaches here about {clock(a['arrives_min'])} ({a['arrives_min']} min after the radar picture; range "
                   f"{clock(lo)}-{clock(hi)}): {kind(a.get('lasts_min'))} (our own extrapolation of the radar)")
    elif a.get("lasts_min") is not None:
        out.append(f"rain here now: {kind(a['lasts_min'])} more (our own extrapolation of the radar)")
    return out


CALM_EVERY_MIN = 25      # forecast clear and dry to the end, no rain on the radar near: this seldom (under
                         # readiness's 30 min, after which a watch with no look reads as hung)
CLOSE_EVERY_MIN = 10     # rain on the radar within CLOSE_KM: this often
CLOSE_KM = 100
CALM_CLOUD, CALM_RAIN = 20, 10   # the forecast's most cloud (%) and rain chance (%) left in the night, for calm


def pace(a, every, until, weather=None):
    """Minutes to the next look, and why: CLOSE_EVERY_MIN with rain near,
    CALM_EVERY_MIN when the forecast says clear and dry to `until` and the
    radar has nothing near, else `every`. 12 November 2026, the person: with
    perfect clear skies forecast all night, these can be turned down."""
    if a and a.get("nearest_km") is not None and a["nearest_km"] <= CLOSE_KM:
        return min(every, CLOSE_EVERY_MIN), f"rain {a['nearest_km']} km away"     # never slower than asked
    if warning_state(a)[0] != "dry":
        return every, "the rain warning is not dry"        # conflicting or missing evidence never relaxes it
    if not a or a.get("error") or a.get("stale"):
        # No fresh radar: never the relaxed pace, which is for a radar that
        # shows nothing near, not for one that cannot be seen.
        return every, "no fresh radar picture"
    try:
        import feeds
        if weather is None:
            site = config.load()["site"]
            weather = feeds.weather(site["latitude"], site["longitude"])
        now = time.time()
        hours = [i for i, t in enumerate(weather["time"]) if now - 3600 <= t <= until.timestamp()]
        clouds_ = [weather["cloud_cover"][i] for i in hours]
        wets = [weather["precipitation_probability"][i] for i in hours]
        stamps = [weather["time"][i] for i in hours]
        # every hour from now to the end, none missing: a gap or a short forecast is not clear and dry
        whole = (stamps and stamps[0] <= now and stamps[-1] >= until.timestamp() - 3600
                 and all(b - a_ == 3600 for a_, b in zip(stamps, stamps[1:])))
        if not whole or None in clouds_ or None in wets:
            return every, "the forecast has hours missing"
        if feeds.used.get("Open-Meteo", {}).get("state") == "stale":
            return every, "the forecast is an old copy"          # a stale forecast never relaxes the watch
        cloud, wet = max(clouds_), max(wets)
    except Exception:            # no forecast: the pace asked for
        return every, "no forecast to go by"
    if cloud <= CALM_CLOUD and wet < CALM_RAIN and (not a or a.get("nearest_km") is None
                                                     or a["nearest_km"] > CLOSE_KM):
        return max(every, CALM_EVERY_MIN), f"forecast clear and dry to the end (cloud at most {cloud}%, rain {wet}%)"
    return every, f"forecast cloud up to {cloud}%, rain chance up to {wet}%"


UNKNOWN_KM = 60          # rain this near with its movement unknown is warned of: at 80 km/h, the fastest
                         # we have seen rain carried, 60 km is the 45 minutes of WARN_MIN
MODEL_PAST_MIN = 15      # a model's wet quarter this long gone is over, not due (a stale copy's yesterday)


def warning_state(a, now=None):
    """(state, why) from one look: state "here", "due", "unknown" or "dry".
    The one rain decision: the watch and the night end's flats both use it.
    Due: the radar's rain reaches here within WARN_MIN; rain within
    UNKNOWN_KM whose movement could not be found; or the Met Office model has
    a wet quarter from MODEL_PAST_MIN ago to WARN_MIN ahead while the radar
    has rain within CLOSE_KM or no fresh picture. Unknown: no look, a
    stale radar picture with nothing else wet, or the model's wet quarter
    with the radar clear near, or with an old copy of the model: never "dry" (17 December 2026:
    each of these read as dry or due on yesterday's forecast in an
    independent check)."""
    import datetime as dt
    if not a:
        return "unknown", "the rain radar could not be read"
    m = a.get("model") or {}
    ahead = None
    if m.get("first_wet"):
        try:
            wet = dt.datetime.fromisoformat(m["first_wet"].replace("Z", "+00:00"))
            if wet.tzinfo is None:
                wet = wet.replace(tzinfo=dt.timezone.utc)
            ahead = (wet.timestamp() - (now or time.time())) / 60
        except ValueError:
            pass
    model_wet = ahead is not None and -MODEL_PAST_MIN <= ahead <= WARN_MIN
    model_says = f"the Met Office model has rain here in about {max(ahead or 0, 0):.0f} min"
    old_copy = " (an old copy of it)" if m.get("stale") else ""
    if a.get("error"):
        if model_wet and not m.get("stale"):
            return "due", model_says + "; the radar could not be read"
        return "unknown", f"the rain radar could not be read: {a['error']}" + (
            f"; {model_says}{old_copy}" if model_wet else "")
    # the radar's own evidence first: nothing about the model can weaken it
    if a.get("rain_here"):
        return "here", "rain is over the site now"
    due = a.get("arrives_in_min", a.get("arrives_min"))
    if due is not None and due <= WARN_MIN:
        return "due", f"rain is due in about {due:.0f} min"
    near = a.get("nearest_km")
    if near is not None and near <= UNKNOWN_KM and a.get("speed_kmh") is None:
        return "due", f"rain {near} km away, its movement unknown"
    if model_wet and m.get("stale"):
        # an old copy kept when the fetch failed: not evidence enough for an alarm, never "dry"
        return "unknown", model_says + old_copy
    if model_wet:
        if a.get("stale") or (near is not None and near <= CLOSE_KM):
            return "due", model_says
        # the model alone, the radar clear: never "dry", but no alarm on an hourly model run 4 h late
        return "unknown", model_says + "; the radar sees none near"
    if a.get("stale"):
        return "unknown", "the rain radar's newest picture is stale"
    return "dry", None


def watch(every, until, room=None, say=print, wake=False):
    """Look every `every` minutes until `until` (HH:MM), more or less often
    as pace() says; say a line only when the warning changes (rain due
    within WARN_MIN, rain here, or clear again) or the pace does."""
    import alert
    import kitwatch
    # "in": until the kit is recorded brought in, however long (17 December
    # 2026: a watch ending at a set hour would leave a kit still out bare).
    till_in = until == "in"
    if till_in:
        end = datetime.now() + timedelta(hours=1)
    else:
        end = datetime.strptime(until, "%H:%M").replace(year=datetime.now().year, month=datetime.now().month,
                                                         day=datetime.now().day)
        if end < datetime.now():
            end += timedelta(days=1)
    last, paced, failed = None, None, 0
    try:        # a beat at the start: a watch hung before its first look is then seen
        import records
        records.write(WATCH_BEAT, {"t": time.time(), "radar_ok": False, "failed_looks": 0, "started": True},
                      indent=None)
    except (OSError, TypeError, ValueError):
        pass
    while (kitwatch.status().get("state") != "in") if till_in else datetime.now() < end:
        if till_in:
            end = datetime.now() + timedelta(hours=1)
        try:
            a = look()
        except Exception as problem:     # noqa: BLE001 - whatever a look trips on, the watch goes on
            say(f"{datetime.now():%H:%M} rain check failed ({problem}); trying again next time")
            a = None
        # The watch's own heartbeat, so a hung or blind watch is told from a
        # working one (readiness.py, schedule.py's guard), and the radar lost
        # three looks running is said to the person (17 December 2026).
        failed = 0 if a and not a.get("error") and not a.get("stale") else failed + 1   # stale is not a look
        try:
            import records
            records.write(WATCH_BEAT, {"t": time.time(), "radar_ok": failed == 0, "failed_looks": failed}, indent=None)
        except (OSError, TypeError, ValueError):
            pass
        if failed == 3 and wake:
            import threading
            threading.Thread(target=alert.wake, args=("The rain radar cannot be read: rain is not being watched. "
                                                      "Check the sky or cover the telescope.",),
                             kwargs={"say_it": say}, daemon=True).start()
        if a is not None:
            # From now, not from the picture; a stale picture never clears a warning.
            state, why = warning_state(a)
            if state == "unknown" and last in ("here", "due"):
                say(f"{datetime.now():%H:%M} {why}: the rain warning stands until a fresh look says otherwise")
                state = last
            if state == "unknown":
                # Not dry and not an alarm: said once; three failed looks wake the person (above).
                if last != "unknown":
                    say(f"{datetime.now():%H:%M} rain not known: {why}")
                last = state
            elif state != last:
                alarm = state in ("here", "due")
                if alarm or last is not None:
                    say(f"{datetime.now():%H:%M} " + (f"RAIN WARNING ({why}): " if alarm else "rain warning over: ")
                        + "; ".join(a.get("lines") or [why or "radar clear"]))
                if alarm and wake:
                    # The phone first and in the background, so neither the lights nor the next look wait on it.
                    import threading
                    words = "Rain is here. Cover the telescope." if state == "here" else \
                        "Rain is on the way. Cover the telescope."
                    threading.Thread(target=alert.wake, args=(words,), kwargs={"say_it": say}, daemon=True).start()
                if alarm and room:
                    try:
                        alert.flash(room, "Blue")
                    except Exception as problem:        # a light that fails never stops the watch
                        say(f"  the {room} lights could not be pulsed: {problem}")
                if last is None and state == "dry":
                    say(f"{datetime.now():%H:%M} rain watch on: " + "; ".join(a.get("lines") or []))
                last = state
            if not a.get("error"):
                _keep(a)
        minutes, why = pace(a, every, end)
        if minutes != paced:
            say(f"{datetime.now():%H:%M} rain watch: looking every {minutes:g} min ({why})")
            paced = minutes
        time.sleep(minutes * 60)


WATCH_BEAT = config.DATA / "cache" / "rain-watch.json"   # each look of a running watch


def _keep(a):
    try:
        import records      # whole or not at all: the sky hook reads it while it is written
        records.write(STATE, {**a, "t": time.time()}, indent=None)
    except (OSError, TypeError, ValueError):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", type=float, default=0, metavar="SECONDS",
                    help="reuse the last look if it is this new (the sky hook's), else look again")
    ap.add_argument("--watch", action="store_true", help="look again every --every minutes until --until")
    ap.add_argument("--every", type=float, default=15)
    ap.add_argument("--until", default="06:00", help="HH:MM, or in: until the kit is recorded brought in (kitwatch.py --in)")
    ap.add_argument("--flash", metavar="ROOM", help="with --watch: pulse this Hue room's lights blue on a warning")
    ap.add_argument("--wake", action="store_true",
                    help="with --watch: on a warning, wake the person by ntfy (./alert.py ntfy) until they answer")
    args = ap.parse_args()
    if args.watch:
        watch(args.every, args.until, args.flash, say=lambda line: print(line, flush=True), wake=args.wake)
        return

    def work():
        if args.fresh:
            try:
                kept = json.loads(STATE.read_text(encoding="utf-8"))
                if time.time() - kept["t"] < args.fresh and kept.get("lines"):
                    if not args.json:
                        print("\n".join(kept["lines"]))
                    return kept
            except (OSError, ValueError, KeyError):
                pass
        a = look()
        _keep(a)
        if not args.json:
            print("\n".join(a.get("lines") or []))
        return a

    interface.main("rain", work, args.json)


if __name__ == "__main__":
    main()
