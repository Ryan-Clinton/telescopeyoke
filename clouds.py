#!/usr/bin/env python3
"""Live cloud picture from the Meteosat weather satellite.

    ./clouds.py        the sky's evidence now, the same look the run and the
                       watches use: the satellite's newest picture (its time,
                       and 30 min before), the airports' reports, what they
                       say together; the picture saved for the web page
    ./clouds.py --history [HOURS]   the looks kept, with what the camera
                       measured at each: for checking the satellite's verdicts
    ./clouds.py --at 2026-11-05T04:30   the picture at that time (UT), saved
                       beside it as clouds-YYYYMMDD-HHMM.jpg: was it cloud?
    ./clouds.py --airports   only the airports' cloud reports (METARs) near
                       the site; a plain run prints them under the satellite's
    ./clouds.py --approach   the nearest clear sky, which way and how fast the
                       cloud moves (the last hour's pictures), and when
                       clear sky upwind gets here, with a range; each of the
                       three nearest gaps followed by the cloud round it
                       (reaches here when, or misses by how much); an
                       unsure or still movement said as that; every
                       movement put to the cloud layer whose wind it
                       matches (Open-Meteo's winds at 850, 700 and 300 hPa
                       and its low, mid and high cloud), and the clear sky
                       carried by the wind of the layer that has the cloud
                       when the satellite's own reading is another layer's,
                       still or unsure; the airports the cloud passes
                       first (ceilometers, the ground's check on a gap
                       the satellite is unsure of) and when the sky they
                       reported gets here; run by
                       .claude/hooks/sky.py whenever the person talks about
                       the sky
    ./clouds.py --view close|medium|wide   the picture in that view, saved as
                       web/clouds-VIEW.jpg (close is the run's own,
                       web/clouds.jpg); with --approach, the approach in it
    ./clouds.py --scores [DAYS]   each clear-sky and rain prediction kept
                       (cache/sky_predictions.jsonl) against what was seen
                       after it was made (cache/sky_seen.jsonl: skywatch's
                       star counts, 8-19 stars unknown, and the radar over
                       the site; and every imaging frame, accepted as clear,
                       rejected for cloud as cloud), clear-sky and rain
                       apart: on time, early or late, missed, false alarm,
                       or unjudged when the looks miss half its window or
                       it made no forecast; and clear-or-not about 30, 60,
                       90 and 120 min after each forecast was made
                       (cache/sky_horizons.jsonl) against the sky staying
                       as it was and the Met Office's hourly cloud

Source: EUMETSAT's public image service (view.eumetsat.int), 10.5 µm
infrared, a new image every 10 minutes. Infrared works at night: clouds are
cold and show bright, clear ground and sea are warm and show dark.

The airports' reports come from aviationweather.gov: each airport's
ceilometer looks straight up and gives the cloud's cover and base, every 30
minutes while it is open. It sees only cloud below about 12,000 ft, so
"CAVOK" or "NCD" says nothing about high thin cloud, which the satellite
shows better. Each report gives the wind, so the airport upwind (most
often to the west, not always) is the one that sees cloud before it gets
here. An airport's air at its dew point means fog or dew there: a hint for
here, not proof of dew on the mirrors.

The satellite's verdict is a rough measure: the site's brightness against
the darkest tenth of the map, not calibrated against the telescope's own
frames, so it is evidence beside the camera, not proof either way.
`evidence()` puts the two together, with the picture's age, shared through
a file for 5 minutes by everything that reports dimmed or missing stars.
"""
import io
import math
import re
import sys
import time
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw

import config
import filepaths
import records

ROOT = Path(__file__).parent
PICTURE = config.DATA / "web" / "clouds.jpg"
WMS = "https://view.eumetsat.int/geoserver/wms"
# The map's three views: degrees of longitude west and east of the site,
# of latitude either side, and pixels to the close view's one (2 is half
# the detail). Close is the map the run's verdicts have always used; 13
# November 2026, a gap the person could see coming over the Atlantic was
# off it (it reached 236 km west), so --approach looks at the medium view
# (about 630 km west, where most weather comes from, at the same detail),
# and the wide one shows the Atlantic out to 20 degrees W.
VIEWS = {"close": (3.7, 3.7, 1.7, 1), "medium": (9.9, 3.7, 1.7, 1), "wide": (20.0, 6.0, 6.0, 2)}
APPROACH_VIEW = "medium"


class View:
    """One view's box, size in pixels, the site's pixel and km a pixel."""

    def __init__(self, site, name="close"):
        west, east, span, scale = VIEWS[name]
        lat, lon = site["latitude"], site["longitude"]
        self.name = name
        self.width = round(1110 * (west + east) / 7.4 / scale)
        self.height = round(510 * 2 * span / 3.4 / scale)
        self.x, self.y = round(self.width * west / (west + east)), self.height // 2
        self.box = (lat - span, lon - west, lat + span, lon + east)
        self.kx = 111.32 * math.cos(math.radians(lat)) * (west + east) / self.width     # km a pixel, east-west
        self.ky = 111.32 * 2 * span / self.height                                       # km a pixel, north-south
        # The site's own neighbourhood, the close view's width: the clear-sky
        # reference (the darkest tenth) and the whole cloud's movement are
        # measured over it in every view, so the wider ocean (warm, dark)
        # does not change what counts as clear.
        half = 555 // scale
        self.near = slice(max(self.x - half, 0), min(self.x + half, self.width))
        self.km = (west * 111 * math.cos(math.radians(lat)), east * 111 * math.cos(math.radians(lat)), span * 111)


def _layer(name, box, size, transparent=False, when=None, timeout=60):
    extra = {"time": when.strftime("%Y-%m-%dT%H:%M:00Z")} if when else {}
    r = requests.get(WMS, timeout=timeout, params={**extra,
        "service": "WMS", "version": "1.3.0", "request": "GetMap", "layers": name,
        "styles": "", "crs": "EPSG:4326", "bbox": ",".join(f"{v:.3f}" for v in box),
        "width": size[0], "height": size[1], "format": "image/png",
        "transparent": str(transparent).lower()})
    r.raise_for_status()
    try:
        return Image.open(io.BytesIO(r.content))
    except OSError as error:
        # The service sometimes answers with an error page instead of a
        # picture (2 November 2026): said plainly, not as a traceback.
        raise RuntimeError(f"the satellite service sent no picture of {name} just now "
                           f"({r.headers.get('content-type', 'unknown')})") from error


def coastline(box, size):
    """Yellow coastline overlay for the map; fetched once and kept, since the
    service that draws it fails now and then. None if it has never worked."""
    kept = config.DATA / "cache" / "coastline_{:.2f}_{:.2f}.png".format(*box[:2])
    if not kept.exists():
        try:
            lines = np.array(_layer("backgrounds:ne_10m_coastline", box, size, True).convert("RGBA"))
        except requests.RequestException:
            return None
        lines[lines[..., 3] > 0] = (255, 220, 0, 255)
        kept.parent.mkdir(exist_ok=True)
        Image.fromarray(lines).save(kept)
    return Image.open(kept)


def picture_time(timeout=8):
    """When the newest infrared picture was taken (UTC): the time dimension's
    default in the service's own capabilities, read as XML, or None if it
    would not say. evidence() then asks for the picture at exactly that time,
    so the picture and its time are the same one."""
    import datetime as dt
    import xml.etree.ElementTree as ET
    try:
        r = requests.get("https://view.eumetsat.int/geoserver/mtg_fd/ir105_hrfi/ows", timeout=timeout,
                         params={"service": "WMS", "version": "1.3.0", "request": "GetCapabilities"})
        r.raise_for_status()
        for node in ET.fromstring(r.content).iter():
            if node.tag.rsplit("}", 1)[-1] == "Dimension" and node.get("name") == "time" and node.get("default"):
                return dt.datetime.fromisoformat(node.get("default").replace("Z", "+00:00"))
    except (requests.RequestException, ValueError, ET.ParseError):
        pass
    return None


def update(site, when=None, timeout=60, save="auto", view="close"):
    """Fetch, annotate and save the image. Returns (brightness over the site,
    brightness of the darkest tenth of the map), both 0-255; the second is a
    stand-in for clear sky. `when` (UTC) is a past picture, saved under its
    own name so the page's live one is left alone: 5 November 2026, dimmed
    stars were put down to dew without a look at the satellite."""
    lat = site["latitude"]
    v = View(site, view)
    infrared = _layer("mtg_fd:ir105_hrfi", v.box, (v.width, v.height), when=when, timeout=timeout).convert("RGB")
    levels = np.asarray(infrared.convert("L"), dtype=float)
    x, y = v.x, v.y
    here = float(levels[y - 4:y + 5, x - 4:x + 5].mean())
    clear = float(np.percentile(levels[:, v.near], 10))
    high = microphysics(v, when) if when else None
    if high is not None and high[y, x] and here - clear < BROKEN_MARGIN:
        # Thin high cloud the 10.5 um picture reads as clear or broken: called
        # cloud, and said (update.high_cloud tells the callers it was changed).
        update.high_cloud = verdict(here, clear)
        here = clear + BROKEN_MARGIN + 1
    else:
        update.high_cloud = None

    coast = coastline(v.box, (v.width, v.height))
    if coast:
        infrared.paste(coast, (0, 0), coast)
    draw = ImageDraw.Draw(infrared)
    # A circle for where the telescope is, and no name: the picture is on the
    # page, and the place is nobody else's business (20 October 2026).
    draw.ellipse([x - 7, y - 7, x + 7, y + 7], outline=(255, 40, 40), width=3)
    # Stretch vertically so distances look right at this latitude.
    west, east, span, _ = VIEWS[view]
    true_height = round(v.width * 2 * span / ((west + east) * np.cos(np.radians(lat))))
    # save: "auto" (the page's picture now, a dated one for a past time),
    # "page" (the page's, for a time asked for as the newest), None (not kept).
    out = None
    if save:
        page = PICTURE if view == "close" else PICTURE.with_name(f"clouds-{view}.jpg")
        out = page.with_name(f"{page.stem}-{when:%Y%m%d-%H%M}.jpg") if when and save == "auto" else page
        out.parent.mkdir(exist_ok=True)
        infrared.resize((v.width, true_height)).save(out, quality=88)
    return here, clear, out


MICRO_LAYER = "mtg_fd:rgb_fog"     # MTG's night microphysics RGB (Meteosat's msg_* ones came back black, 17 Dec 2026)


def microphysics(v, when, timeout=20, thin=False):
    """Where the night microphysics RGB sees high cloud the 10.5 um picture
    alone may read as clear: a boolean map the size of view `v`, or None
    when the picture will not come. The standard recipe: red 12.0-10.8 um
    (-4 to 2 K), green 10.8-3.9 um (0 to 10 K), blue 10.8 um (243 to 293 K).
    High cloud is any of: a cold top (blue under 100, below about 263 K),
    the split-window difference of thin cirrus under a cool top (red under 75
    and blue under 150),
    or 3.9 um as warm as 10.8 um under a cool top (green under 15 and blue
    under 150), how thin ice cloud looks at night. Clear sea is lilac (about
    120, 90, 165 by the site that night) and left clear. Low red alone is not
    cirrus: water vapour over a moist sea lowers 12.0 um too, and red alone
    called 78,000 km2 of that night's clear sea (red about 70, blue 168)
    cloud. EUMETSAT's quick guide: red is optical thickness (low, thin),
    green phase (low, thin ice), blue top temperature (low, cold).
    17 December 2026, 22:50: the camera saw no stars while the 10.5 um edge
    put clear sky 14 km NW; the high cloud at 100% in the model is the
    question one channel cannot answer. Daytime colours differ: used at night.

    Only the cold tops change a call. The thin-cirrus colours (with `thin`,
    a second map) are said, never used: at 23:10 they put thin high cloud
    over the site, which then pushed the gap's arrival to 01:30, while at
    23:26 the person saw it "pretty clear" and a 5 s frame showed about 15
    Pleiades stars. Unscored and contradicted once, they wait for the
    EUMETSAT cloud mask (docs/agents/owner-jobs.md)."""
    from scipy.ndimage import uniform_filter
    if _sun_up(v, when):
        return None
    kept = SAT_KEPT / f"fog-{when:%Y%m%d%H%M}-{v.box[0]:.2f}_{v.box[1]:.2f}.png"
    try:
        if kept.exists():
            picture = Image.open(kept).convert("RGB")
        else:
            picture = _layer(MICRO_LAYER, v.box, (v.width, v.height), when=when, timeout=timeout).convert("RGB")
            SAT_KEPT.mkdir(parents=True, exist_ok=True)
            picture.save(kept)
    except (RuntimeError, requests.RequestException, OSError):
        return None
    rgb = np.asarray(picture, float)
    if rgb.max() == 0:
        return None                       # an empty (black) picture: none to be had
    red, green, blue = (uniform_filter(rgb[:, :, k], 9) for k in range(3))
    cold = blue < 100
    if not thin:
        return cold
    return cold, ~cold & (((red < 75) & (blue < 150)) | ((green < 15) & (blue < 150)))


def _sun_up(v, when):
    """Whether the Sun is above the horizon at the view's middle (within a
    degree, from the day of the year and the time; enough to keep the night
    recipe off daylight pictures)."""
    lat, lon = (v.box[0] + v.box[2]) / 2, (v.box[1] + v.box[3]) / 2
    day = when.timetuple().tm_yday
    dec = -23.44 * math.cos(math.radians(360 / 365 * (day + 10)))
    hour_angle = (when.hour + when.minute / 60 - 12) * 15 + lon
    alt = math.asin(math.sin(math.radians(lat)) * math.sin(math.radians(dec))
                    + math.cos(math.radians(lat)) * math.cos(math.radians(dec)) * math.cos(math.radians(hour_angle)))
    return math.degrees(alt) > 0


def verdict(here, clear):
    """The satellite's word on the site: "cloud", "thin or broken cloud" or "probably clear"."""
    return "cloud" if here - clear > 20 else "probably clear" if here - clear < 10 else "thin or broken cloud"


AVIATION = "https://aviationweather.gov/api/data"
COVER = {"FEW": "few (1-2/8)", "SCT": "scattered (3-4/8)", "BKN": "broken (5-7/8)",
         "OVC": "overcast", "VV": "sky hidden (fog)"}
SAYS = {"CAVOK": "no cloud below 5000 ft", "NCD": "no cloud detected below 12,000 ft",
        "NSC": "no significant cloud", "SKC": "clear", "CLR": "clear below 12,000 ft"}


def _compass(degrees):
    return "N NE E SE S SW W NW".split()[round((degrees % 360) / 45) % 8]


def _distance(lat1, lon1, lat2, lon2):
    """Kilometres and compass bearing from the first point to the second."""
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    km = 6371 * math.acos(min(1, math.sin(p1) * math.sin(p2) + math.cos(p1) * math.cos(p2) * math.cos(dl)))
    deg = math.degrees(math.atan2(math.sin(dl) * math.cos(p2),
                                  math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)))
    return km, deg % 360


def airports(site, radius_km=150, timeout=30):
    """The newest cloud report of every airport within radius_km of the site,
    nearest first: dicts with the airport, its distance and direction from
    the site, the report's age in minutes, its cloud layers, what it says,
    the air and dew point (°C) and the raw METAR."""
    lat, lon = site["latitude"], site["longitude"]
    span_lat, span_lon = radius_km / 111, radius_km / (111 * math.cos(math.radians(lat)))
    box = f"{lat - span_lat:.2f},{lon - span_lon:.2f},{lat + span_lat:.2f},{lon + span_lon:.2f}"
    r = requests.get(f"{AVIATION}/metar", params={"bbox": box, "format": "json", "hours": 3}, timeout=timeout)
    r.raise_for_status()
    newest = {}
    for m in r.json() if r.text.strip() else []:
        if m["icaoId"] not in newest or m["obsTime"] > newest[m["icaoId"]]["obsTime"]:
            newest[m["icaoId"]] = m
    out = []
    for m in newest.values():
        km, bearing = _distance(lat, lon, m["lat"], m["lon"])
        if km > radius_km:
            continue
        layers = [f"{COVER.get(c['cover'], c['cover'])} at {c['base']} ft" if c.get("base") is not None
                  else COVER.get(c["cover"], c["cover"]) for c in m.get("clouds") or []]
        wind = None
        if m.get("wspd") is not None:
            wind = ("calm" if not m["wspd"] else f"{m['wspd']} kt from "
                    + (_compass(m["wdir"]) if isinstance(m.get("wdir"), (int, float)) else "varying directions"))
        out.append({"id": m["icaoId"], "name": m["name"].split(",")[0], "km": round(km),
                    "from": _compass(bearing), "bearing": round(bearing),
                    "wind_from": m["wdir"] if isinstance(m.get("wdir"), (int, float)) else None,
                    "wind_kt": m.get("wspd"),
                    "covers": [c["cover"] for c in m.get("clouds") or []], "wind": wind,
                    "age_min": round((time.time() - m["obsTime"]) / 60), "layers": layers,
                    "says": "; ".join(layers) or SAYS.get(reported_cover(m), reported_cover(m) or "no cloud given"),
                    "temp_c": m.get("temp"), "dew_c": m.get("dewp"), "raw": m["rawOb"]})
    return sorted(out, key=lambda a: a["km"])


def reported_cover(m):
    """The no-cloud code the station itself sent. The API's `cover` rewrites
    an automatic station's NCD as CLR, which claims more than NCD does."""
    said = re.search(r"\b(CAVOK|NCD|NSC|SKC|CLR)\b", (m.get("rawOb") or "").split(" RMK")[0])
    return said.group(1) if said else m.get("cover")


def airport_lines(site, found=None):
    """The airports' reports (`found`, or fetched now) as lines to print, or
    one line saying none came."""
    try:
        found = airports(site) if found is None else found
    except (requests.RequestException, ValueError) as problem:
        return [f"No airport reports: {problem}"]
    if not found:
        return ["No airport reports within 150 km in the last 3 hours."]
    lines = []
    for a in found:
        damp = ""
        if a["temp_c"] is not None and a["dew_c"] is not None and a["temp_c"] - a["dew_c"] <= 1:
            damp = f", air {a['temp_c']} °C at its dew point {a['dew_c']} °C: fog or dew there"
        old = f" ({a['age_min']} min ago, closed now?)" if a["age_min"] > 75 else f" ({a['age_min']} min ago)"
        wind = f", wind {a['wind']}" if a["wind"] else ""
        lines.append(f"{a['name']} {a['id']}, {a['km']} km {a['from']}: {a['says']}{damp}{wind}{old}")
    return lines


EVIDENCE = config.DATA / "cache" / "cloud_evidence.json"
HISTORY = config.DATA / "cache" / "cloud_evidence.jsonl"
FRESH_S = 300          # one look at the sky's evidence serves every script for 5 minutes
RETRY_S = 60           # a look with a source missing is tried again after a minute
BUDGET_S = 25          # the whole look, both services at once, never takes longer
SATELLITE_STALE_MIN = 40
TREND_MIN = 30         # the satellite's picture this long before, for which way it is going
UPWIND_DEG = 60        # an airport within this of the wind's direction is upwind
ASIDE_KM = 40          # an upwind airport further than this off the cloud's track to here says little
BAND_KM = 150          # a cloud band's shape is read this far round the site
BAND_RATIO = 2.0       # cloud round the site this much longer than wide is a band, not a lump
NEAR_KM = 30           # an airport this close shares the site's sky


def _satellite(site):
    """The satellite's verdict now and TREND_MIN before, with the picture's
    time; the page's picture is the newest one. Unknown time: no verdict."""
    import datetime as dt
    taken = picture_time()
    if taken is None:
        return {"satellite": None, "satellite_time": None, "satellite_was": None,
                "satellite_why": "the service would not say when its newest picture was taken"}
    age = (time.time() - taken.timestamp()) / 60
    if age > SATELLITE_STALE_MIN:
        return {"satellite": None, "satellite_time": taken.isoformat(), "satellite_was": None,
                "satellite_why": f"its newest picture is {age:.0f} min old: stale"}
    out = {"satellite_time": taken.isoformat(), "satellite_why": None}
    try:
        here, clear, _ = update(site, taken, timeout=15, save="page")
        out.update(satellite=verdict(here, clear), satellite_high_cloud=update.high_cloud, satellite_here=round(here, 1), satellite_clear=round(clear, 1),
                   satellite_margin=round(here - clear, 1))
    except (RuntimeError, requests.RequestException, OSError) as problem:
        return {**out, "satellite": None, "satellite_was": None, "satellite_why": f"no picture: {problem}"}
    try:
        here, clear, _ = update(site, taken - dt.timedelta(minutes=TREND_MIN), timeout=15, save=None)
        out.update(satellite_was=verdict(here, clear), satellite_was_margin=round(here - clear, 1))
    except (RuntimeError, requests.RequestException, OSError):
        out["satellite_was"] = None
    return out


_LEFT = []   # this process's requests that outran the budget, still ending


def _gather(site):
    """Both services at once, the whole look bounded by BUDGET_S. A request
    still going at the budget is left to end on its own timeout (38 s at
    most), and no new look starts in this process until it has, so slow
    services never pile requests up."""
    from concurrent.futures import ThreadPoolExecutor, wait
    _LEFT[:] = [f for f in _LEFT if not f.done()]
    if _LEFT:
        return {"satellite": None, "satellite_time": None, "satellite_was": None, "airports": None,
                "satellite_why": "the last look's requests are still ending"}
    pool = ThreadPoolExecutor(max_workers=2)
    sat, near = pool.submit(_satellite, site), pool.submit(airports, site, timeout=8)
    wait([sat, near], timeout=BUDGET_S)
    _LEFT.extend(f for f in (sat, near) if not f.done())
    pool.shutdown(wait=False, cancel_futures=True)
    found = {"satellite": None, "satellite_time": None, "satellite_was": None,
             "satellite_why": f"no answer within {BUDGET_S} s"}
    if sat.done() and not sat.exception():
        found = sat.result()
    found["airports"] = None
    if near.done() and not near.exception():
        found["airports"] = [a for a in near.result() if a["age_min"] <= 75]
    return found


def _kept(max_age_s):
    """The shared look, if it is young enough: max_age_s, or RETRY_S when a
    source was missing from it."""
    import json
    try:
        kept = json.loads(EVIDENCE.read_text())
        if time.time() - kept["at"] < (RETRY_S if kept.get("partial") else max_age_s):
            return kept
    except (OSError, ValueError, KeyError):
        pass
    return None


def _refresh(max_age_s):
    """A new look, taken by one script at a time: another that wants it
    waits (BUDGET_S at most) for the first's look instead of fetching too.
    (_gather says what happens to a request that outruns the budget.)"""
    import fcntl
    import json
    import os
    EVIDENCE.parent.mkdir(exist_ok=True)
    with open(EVIDENCE.with_suffix(".lock"), "w") as lock:
        give_up = time.monotonic() + BUDGET_S + 5
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() > give_up:
                    # Another look still running: the last kept one only if it is
                    # still within twice the age asked (never an old night's verdict).
                    return _kept(2 * (max_age_s or FRESH_S)) or {"satellite": None, "airports": None, "partial": True,
                                              "satellite_why": "another script's look is still running",
                                              "together": together(None, None)}
                time.sleep(0.5)
        fresh = _kept(max_age_s) if max_age_s else None   # taken while this one waited
        if fresh:
            return fresh
        found = _gather(config.load()["site"])
        found["at"] = time.time()
        found["partial"] = found["satellite"] is None or found["airports"] is None
        found["together"] = together(found["satellite"], found["airports"], found.get("satellite_was"),
                                     _kept_band())
        try:
            spare = EVIDENCE.with_suffix(f".{os.getpid()}.tmp")
            spare.write_text(json.dumps(found))
            os.replace(spare, EVIDENCE)   # whole or not at all
        except OSError:
            pass
        return found


def evidence(max_age_s=FRESH_S, context=None):
    """One look at the sky's evidence, shared by clouds.py, shoot.py,
    runwatch.py and skywatch.py through a file: the satellite's verdict over
    the site with its picture's own time (unknown or over 40 minutes old is
    no verdict) and 30 minutes before; the airports' reports of the last 75
    minutes, each with its own age and wind; and what they say together.
    Kept 5 minutes, or 1 when a source was missing; the whole look takes at
    most 25 s. Every call is added to cloud_evidence.jsonl, with `context`
    (what the camera measured then) when given, so the satellite's
    thresholds can be checked against the telescope's own frames."""
    import json
    found = _kept(max_age_s) or _refresh(max_age_s)
    try:
        with HISTORY.open("a") as log:
            log.write(json.dumps({"t": time.time(), "satellite": found["satellite"],
                                  "satellite_was": found.get("satellite_was"),
                                  **{k: found.get(k) for k in ("satellite_here", "satellite_clear",
                                                               "satellite_margin", "satellite_was_margin")},
                                  "satellite_time": found.get("satellite_time"),
                                  "airports": [{k: a.get(k) for k in ("id", "km", "bearing", "covers", "layers",
                                                                      "wind_from", "wind_kt", "age_min")}
                                               for a in found["airports"] or []],
                                  "together": found["together"], "context": context}) + "\n")
    except OSError:
        pass
    return found


def _upwind(a):
    """Whether the airport lies the way its own wind comes from. Surface wind
    says where low cloud is coming from; high cloud can move differently."""
    if a.get("wind_from") is None or (a.get("wind_kt") or 0) < 5:
        return False
    return abs((a["bearing"] - a["wind_from"] + 180) % 360 - 180) <= UPWIND_DEG


def _airports_upwind(found, move):
    """The airports the cloud passes on its way here, by `move` (east, north
    km/h, the movement the approach carries clear sky by): each one's report,
    how far off the cloud's track to here it lies, and when the sky it
    reported reaches here (its report's time plus the distance along the
    track at that speed). A ceilometer looks straight up, so it says from the
    ground whether a gap the satellite is unsure of is clear. 15 November
    2026: the approach read the satellite alone while Islay, 69 km upwind,
    reported broken cloud; the person asked for the airports in it."""
    speed = math.hypot(*move)
    if speed < SLOW_KMH:
        return []
    from_deg = (math.degrees(math.atan2(move[0], move[1])) + 180) % 360
    out = []
    for a in found:
        off = math.radians((a["bearing"] - from_deg + 180) % 360 - 180)
        along, aside = a["km"] * math.cos(off), abs(a["km"] * math.sin(off))
        if along <= 0 or abs(math.degrees(off)) > UPWIND_DEG:
            continue
        reported = time.time() - a["age_min"] * 60
        out.append({k: a[k] for k in ("id", "name", "km", "from", "says", "age_min", "covers")}
                   | {"aside_km": round(aside), "reported": reported, "reaches": reported + along / speed * 3600})
    on_track = [u for u in out if u["aside_km"] <= ASIDE_KM]
    # None on the track: the one nearest it, said as a loose guide (15 November
    # 2026: Islay, 69 km N with the cloud from the NW, about 47 km off it).
    return on_track or [dict(min(out, key=lambda u: u["aside_km"]), loose=True)] if out else []


def _airport_upwind_lines(a):
    """The upwind airports' lines for the approach answer."""
    import datetime as dt
    ups = a.get("airports_upwind")
    if ups is None:
        return [f"airports: {a['airports_problem']}"] if a.get("airports_problem") else []
    if not ups:
        return [f"no airport upwind on the cloud's track (within {ASIDE_KM} km of it, 150 km out)"]
    hhmm = lambda t: dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%H:%M")  # noqa: E731
    out = []
    for u in ups:
        old = ", closed now?" if u["age_min"] > 75 else ""
        due = (f"already past here (due {hhmm(u['reaches'])})" if u["reaches"] < a["t"]
               else f"reaches here about {hhmm(u['reaches'])}")
        out.append(f"{'nearest airport upwind (off the track: a loose guide)' if u.get('loose') else 'airport upwind'}: "
                   f"{u['name'].split('/')[0]} {u['id']} {u['km']} km {u['from']}, {u['aside_km']} km "
                   f"off the cloud's track: {u['says']} at {hhmm(u['reported'])} UT "
                   f"({u['age_min']} min old at the look{old}); that sky {due}")
    return out


def _kept_band():
    """The band or edge the last approach found, while its picture is fresh, else None."""
    import datetime as dt
    import json
    try:
        kept = json.loads(APPROACH.read_text(encoding="utf-8"))
        if (time.time() - dt.datetime.fromisoformat(kept["picture"]).timestamp()) / 60 <= SATELLITE_STALE_MIN:
            return kept.get("band")
    except (OSError, ValueError, KeyError):
        pass
    return None


def together(seen, near, was=None, band=None):
    """What the satellite and the airports say between them. An airport
    within 30 km shares the site's sky; one upwind says what is coming;
    any other only says there is cloud in the region, which supports a
    cloudy verdict loosely. Unknown is never clear; and clear on both still
    leaves thin high cloud, which neither sees well, as well as dew or a
    fault."""
    near = near or []
    low = [a for a in near if set(a["covers"]) & {"BKN", "OVC", "VV"}]
    here = [a for a in low if a["km"] <= NEAR_KM]
    # Over a band, upwind is across it on the clear side, not the way the
    # surface wind comes from (17 December 2026: Belfast, 50 km S along a
    # band, read as cloud heading here while Derry, across it, cleared).
    if band and band.get("clear_side") is not None:
        coming = [a for a in low if a["km"] > NEAR_KM
                  and abs((a["bearing"] - band["clear_side"] + 180) % 360 - 180) <= UPWIND_DEG]
        by = "across the cloud's edge, on its clear side"
    else:
        coming = [a for a in low if a["km"] > NEAR_KM and _upwind(a)]
        by = "by its surface wind"
    region = [a for a in low if a not in here and a not in coming]
    named = lambda found: ", ".join(f"{a['name'].split('/')[0]} {a['km']} km {a['from']}" for a in found)  # noqa: E731
    cloudy = seen in ("cloud", "thin or broken cloud")
    trend = ""
    if seen and was:
        was_cloudy = was in ("cloud", "thin or broken cloud")
        trend = {(True, False): f" (its verdict {TREND_MIN} min ago was {was})",
                 (False, True): f" (its verdict {TREND_MIN} min ago was {was})",
                 (True, True): f" (the same {TREND_MIN} min ago)"}.get((cloudy, was_cloudy), "")
    if seen is None and not near:
        return "no satellite verdict and no airport report: the sky is unknown, not clear"
    words = []
    if seen is None:
        words.append("no satellite verdict")
    elif cloudy:
        words.append(f"the satellite puts {seen} over the site{trend}")
    else:
        words.append(f"the satellite sees no cloud over the site{trend}")
    if here:
        words.append(f"low cloud at {named(here)}, close enough to share this sky")
    if coming:
        words.append(f"low cloud upwind at {named(coming)} {by}: it may be heading here")
    if region:
        words.append(f"low cloud elsewhere in the region at {named(region)}, not upwind"
                     + (" (along the cloud's edge: the same cloud, says nothing of the clearing)" if band else "")
                     + ": only loose support")
    if not low and near:
        words.append("no low cloud at the airports" + (": high cloud, which their ceilometers don't reach"
                                                       if cloudy else ""))
    if not cloudy and not here:
        words.append("thin high cloud is still possible, or dew, or a fault: look up")
    elif seen is not None and not cloudy and here:
        words.append("they disagree: look up")
    return "; ".join(words)


def evidence_words(found=None):
    """The evidence as one line for a message about dimmed or missing stars."""
    found = found or evidence()
    if found["satellite"]:
        sat = f"{found['satellite']} over the site"
        if found.get("satellite_high_cloud"):
            sat += (f" (thin high cloud by the night microphysics RGB, which 10.5 um alone "
                    f"called {found['satellite_high_cloud']})")
    else:
        sat = f"no verdict ({found.get('satellite_why') or 'no picture'})"
    near = "; ".join(f"{a['name'].split('/')[0]} {a['km']} km {a['from']} {a['says']}"
                     + (f", wind {a['wind']}" if a["wind"] else "") for a in found["airports"] or [])
    return f"satellite: {sat}" + (f"; airports: {near}" if near else "") + f". {found['together']}"


def _rows(path, last=None):
    """The entries of one of the sky's records (its `last` lines); a damaged
    line is left out and said, so one does not lose the rest. None readable: none."""
    try:
        return records.lines(path, last, lambda n: print(f"clouds: {n} damaged line{'s' if n > 1 else ''} left out "
                                                         f"of {path.name}", file=sys.stderr))
    except (OSError, ValueError):
        return []


def history_lines(hours=24):
    """The kept looks of the last `hours`, with what the camera measured, one
    line each: the record for checking the satellite against the frames."""
    import datetime as dt
    out = []
    if not HISTORY.exists():
        return ["no looks kept yet"]
    for r in _rows(HISTORY):
        if r["t"] < time.time() - hours * 3600:
            continue
        c = r.get("context") or {}
        camera = ", ".join(f"{k} {v}" for k, v in c.items()) or "no camera figures"
        out.append(f"{dt.datetime.fromtimestamp(r['t']):%d %b %H:%M}  satellite {r['satellite'] or '-'}"
                   f" (was {r.get('satellite_was') or '-'})  camera: {camera}")
    return out or [f"no looks in the last {hours} h"]


APPROACH = config.DATA / "cache" / "cloud_approach.json"     # the medium view's; the others' beside it
NEAR_AIRPORT_KM = 80        # airports kept with the approach, whichever way the cloud moves
STEP_MIN = 10              # the satellite's pictures come every 10 minutes
PICTURES = 7               # the last hour's: the cloud's movement is measured between pairs of them
APPROACH_MAX_PX = 60       # the most a picture's cloud may move between two of them (about 25-45 km)
APPROACH_HOURS = 6         # how far ahead an arrival is looked for
LASTS_HOURS = 4            # and how far past an arrival its end is (13 November 2026: a gap due at 00:05
                           # read "its end not on the map" only because the six hours ran out at 01:00)
CLEAR_MARGIN, BROKEN_MARGIN = 10, 20   # as verdict(): brightness over the clear tenth
GAPS = 3                   # the nearest clear areas each followed on its own
GAP_MIN_KM2 = 1000         # a clear area smaller than this (about 30 x 30 km) is a speck, not a gap
GAP_WINDOW = (120, 200)    # px (rows, columns), about 90 x 85 km: a gap's own movement is measured in this
GAP_HIT_KM = 3             # a gap's edge this near the site counts as over it
SLOW_KMH = 3               # under this the cloud is standing still, as near as the pictures tell
MATCH_KMH = 12             # a movement within this of a layer's wind (or 40 % of the wind) is that layer's
COVER_MIN = 30             # % : a model layer with less cloud than this is not the cloud over the site


SAT_KEPT = config.DATA / "cache" / "satellite"     # past pictures, one file each: they never change
SAT_KEEP_HOURS = 6


def _maybe_levels(site, when, view):
    """_levels, or None when that picture will not come: the check goes on
    with the ones that did."""
    try:
        return _levels(site, when, view)
    except (RuntimeError, requests.RequestException, OSError):
        return None


def _levels(site, when, view, timeout=30, tries=3):
    """One past picture as grey levels: from the pictures kept, or fetched
    (tried again after a pause when the service is slow) and kept. A past
    picture never changes, so each is fetched once: 12 November 2026,
    23:07-23:20, view.eumetsat.int gave 504s and timeouts on timed pictures
    while the newest came in 7 s, and fetching the whole hour again for
    every check left the cloud's movement unknown for a quarter of an hour."""
    box = view.box
    kept = SAT_KEPT / f"ir105-{when:%Y%m%d%H%M}-{box[0]:.2f}_{box[1]:.2f}.png"
    if kept.exists():
        try:
            return np.asarray(Image.open(kept).convert("L"), float)
        except OSError:
            kept.unlink(missing_ok=True)
    for attempt in range(tries):
        try:
            picture = _layer("mtg_fd:ir105_hrfi", box, (view.width, view.height), when=when,
                             timeout=timeout).convert("L")
            break
        except (RuntimeError, requests.RequestException, OSError):
            if attempt == tries - 1:
                raise
            time.sleep(3 * (attempt + 1))
    SAT_KEPT.mkdir(parents=True, exist_ok=True)
    picture.save(kept)
    for old in SAT_KEPT.glob("ir105-*.png"):       # a few hours' worth is all any check needs
        if time.time() - old.stat().st_mtime > SAT_KEEP_HOURS * 3600:
            old.unlink(missing_ok=True)
    return np.asarray(picture, float)


def _shift(before, after, max_px=APPROACH_MAX_PX):
    """(dx, dy) pixels the picture moved from `before` to `after`, by phase
    correlation over the whole map, or None when no clear peak."""
    window = np.outer(np.hanning(before.shape[0]), np.hanning(before.shape[1]))
    a = np.fft.fft2((before - before.mean()) * window)
    b = np.fft.fft2((after - after.mean()) * window)
    cross = np.conj(a) * b
    surface = np.fft.ifft2(cross / np.maximum(np.abs(cross), 1e-9)).real
    h, w = surface.shape
    dy, dx = np.meshgrid(np.fft.fftfreq(h, 1 / h), np.fft.fftfreq(w, 1 / w), indexing="ij")
    surface[(np.abs(dx) > max_px) | (np.abs(dy) > max_px)] = -np.inf
    # What does not move (the land warmer than the sea, the map's edges)
    # matches itself at no shift and would hide the cloud's movement: the
    # cloud's own peak is looked for away from it. 12 November 2026: the
    # first try read 0 km/h with the gap visibly moving.
    surface[(np.abs(dx) <= 2) & (np.abs(dy) <= 2)] = -np.inf
    noise = float(np.std(surface[np.isfinite(surface)]))
    peak = np.unravel_index(int(np.argmax(surface)), surface.shape)
    if surface[peak] < 4 * noise:
        return None
    # A peak on the edge of the search is the edge, not the cloud: 13
    # November 2026, five of twelve pairs read exactly 60 px east, the
    # limit, while the cloud was barely moving.
    if abs(dx[peak]) >= max_px or abs(dy[peak]) >= max_px:
        return None
    return float(dx[peak]), float(dy[peak])


def _movement(pictures, rows=slice(None), cols=slice(None)):
    """The cloud's movement in one part of the map over the last hour's
    pictures: (vx, vy pixels a minute, pairs agreeing, pairs measured), or
    None when fewer than three pairs gave a clear peak."""
    moves = []
    for a in range(len(pictures)):
        for b in range(a + 1, len(pictures)):
            minutes = (b - a) * STEP_MIN
            if 20 <= minutes <= 40 and pictures[a] is not None and pictures[b] is not None:
                s = _shift(pictures[a][rows, cols], pictures[b][rows, cols])
                if s:
                    moves.append((s[0] / minutes, s[1] / minutes))
    if len(moves) < 3:
        return None
    vx, vy = float(np.median([m[0] for m in moves])), float(np.median([m[1] for m in moves]))
    agree = [m for m in moves if math.hypot(m[0] - vx, m[1] - vy) <= 0.5 * max(math.hypot(vx, vy), 0.2)]
    return vx, vy, agree, len(moves)


def _gaps(pictures, now, ref, v, taken, steer=None, main=None, band=None, edge_move=None, high_then=None):
    """The nearest clear areas, each with its own movement and where it goes:
    reaching the site (when, and for how long) or passing it (how near, and
    when). 13 November 2026: the person saw a big gap coming from the west;
    the whole map's movement read 0 km/h with 4 of 12 pairs agreeing (high
    streaks and lower cloud moving different ways) and said the clear sky
    was not on the cloud's track, so it could not say whether the gap would
    reach us. A gap is followed by the cloud round it, not the whole map."""
    from scipy.ndimage import label
    cx, cy, kx, ky = v.x, v.y, v.kx, v.ky
    labels, count = label((now - ref) < CLEAR_MARGIN)
    if not count:
        return []
    here = labels[cy, cx]
    found, xs_of, ys_of = [], {}, {}
    for n in range(1, count + 1):
        if n == here:
            continue
        ys, xs = np.nonzero(labels == n)
        if len(xs) * kx * ky < GAP_MIN_KM2:
            continue
        east, north = (xs - cx) * kx, (cy - ys) * ky
        dist = np.hypot(east, north)
        i = int(np.argmin(dist))
        found.append((float(dist[i]), int(xs[i]), int(ys[i]), east, north, len(xs) * kx * ky, n))
        xs_of[n], ys_of[n] = xs, ys
    found.sort(key=lambda g: g[0])
    out = []
    for dist, ex, ey, east, north, area, n in found[:GAPS]:
        h, w = GAP_WINDOW
        top = min(max(ey - h // 2, 0), v.height - h)
        left = min(max(ex - w // 2, 0), v.width - w)
        gap = {"km": round(dist), "bearing": _compass(math.degrees(math.atan2((ex - cx) * kx, (cy - ey) * ky)) % 360),
               "area_km2": round(area, -1)}
        m = _movement(pictures, slice(top, top + h), slice(left, left + w))
        own = None
        if m is None:
            gap["movement"] = None
        else:
            vx, vy, agree, total = m
            own = (vx * kx * 60, -vy * ky * 60)
            gap["pairs_agreeing"] = f"{len(agree)} of {total}"
            gap["speed_kmh"] = round(math.hypot(*own))
            gap["moving_from"] = _from(own)
            gap["unsure"] = 2 * len(agree) < total
            if not gap["unsure"] and steer:
                gap["seen_layer"] = _which_layer(own, steer)
        use = ((edge_move, "edge") if edge_move else
               _choose(own if m and not gap["unsure"] else None, gap.get("seen_layer"), steer, main))
        if use is None:
            out.append(gap)
            continue
        gap["by"] = use[1]
        trend = _trend(pictures, now, ref, v, xs_of[n], ys_of[n], use[0], high_then)
        if trend is not None:
            gap["grew_pct_h"] = trend
        path = (_path(taken, move=use[0], band=band) if use[1] in ("satellite", "edge")
                else _path(taken, hourly=steer[use[1]]["hourly"], band=band))
        step = max(1, len(east) // 2000)
        e, nn = east[::step], north[::step]

        def track(f):
            """(minutes until the gap is over the site or None, minutes it stays, closest km, at minutes).
            Over the site is read from the gap's own pixels, the point that
            will be carried over the site looked up in them; the closest pass
            from a sample of them. 13 November 2026: from the sample alone a
            158,600 km2 gap was "over us about 5 min", the sample's holes
            read as its end."""
            start = stay = None
            closest, at = None, None
            for k, (de, dn) in enumerate(path):
                minutes = 5 * k
                if start is None and minutes > APPROACH_HOURS * 60:
                    break
                if start is not None and stay is not None:
                    break
                x = round(cx - de * f / kx)
                y = round(cy + dn * f / ky)
                inside = 0 <= x < v.width and 0 <= y < v.height
                over = inside and labels[y, x] == n
                d = 0.0 if over else float(np.min(np.hypot(e + de * f, nn + dn * f)))
                if closest is None or d < closest:
                    closest, at = d, minutes
                if over and start is None:
                    start = minutes
                elif start is not None and stay is None and inside and not over:
                    stay = minutes - start
                elif start is not None and not inside:
                    break           # its far side is off the map: its end unknown
            return start, stay, closest, at

        start, stay, closest, at = track(1)
        starts = [s for s in (track(0.75)[0], start, track(1.25)[0]) if s is not None]
        gap.update(arrives_min=start, lasts_min=stay, arrives_range_min=[min(starts), max(starts)] if starts else None,
                   closest_km=round(closest), closest_min=at)
        out.append(gap)
    return out


def _trend(pictures, now, ref, v, xs, ys, move, high_then=None):
    """How much a gap grew (+) or shrank (-) in the last hour, per cent:
    its clear area now against the clear area an hour ago where the wind
    had it then, in the same box. None when the hour-old picture is missing
    or the box reaches the map's edge. A gap is carried along whole, but
    clouds grow and melt as they move: this says which way this one is
    going, as a moving edge and a growing one are not the same thing."""
    from scipy.ndimage import uniform_filter
    old = pictures[0]
    if old is None or high_then is False:     # False: the two cannot be read alike
        return None
    x0, x1, y0, y1 = int(xs.min()) - 10, int(xs.max()) + 11, int(ys.min()) - 10, int(ys.max()) + 11
    hours = (PICTURES - 1) * STEP_MIN / 60
    dx, dy = round(-move[0] * hours / v.kx), round(move[1] * hours / v.ky)
    boxes = ((x0, x1, y0, y1), (x0 + dx, x1 + dx, y0 + dy, y1 + dy))
    if any(a < 0 or b > v.width or c < 0 or d > v.height for a, b, c, d in boxes):
        return None
    then = (uniform_filter(old, 9) - float(np.percentile(old[:, v.near], 10))) < CLEAR_MARGIN
    if high_then is not None:
        then &= ~high_then          # read as the newest is: its cold tops cloud
    nowc = (now - ref) < CLEAR_MARGIN
    a_now = int(nowc[y0:y1, x0:x1].sum())
    b = boxes[1]
    a_then = int(then[b[2]:b[3], b[0]:b[1]].sum())
    if a_then == 0:
        return None
    return round(100 * (a_now / a_then - 1) / hours)


def _wind_at(hourly, t):
    """The (east, north km/h) wind at unix time t, between the model's hours."""
    if t <= hourly[0][0]:
        return hourly[0][1:]
    for (t0, e0, n0), (t1, e1, n1) in zip(hourly, hourly[1:]):
        if t0 <= t <= t1:
            f = (t - t0) / (t1 - t0)
            return e0 + f * (e1 - e0), n0 + f * (n1 - n0)
    return hourly[-1][1:]


def _band(clear, v):
    """The cloud over the site as a band: {"axis": degrees 0-180 of its long
    axis, "ratio"}, or None when the site is clear or its cloud is no longer
    than it is wide. 17 December 2026: a bank ran NNE-SSW over the site with
    clear sky west and the wind from the SW; carried along the wind, Belfast
    (50 km S, along the bank, under the same cloud) was named upwind and the
    gap given the wind's full 70 km/h, when Derry, across the bank to the
    W, was clearing and the edge came at about 30 km/h. A band clears only
    when its edge passes, and the edge moves across the band, never along it."""
    from scipy.ndimage import label
    cx, cy, kx, ky = v.x, v.y, v.kx, v.ky
    rx, ry = int(BAND_KM / kx), int(BAND_KM / ky)
    y0, x0 = max(cy - ry, 0), max(cx - rx, 0)
    window = ~clear[y0:cy + ry + 1, x0:cx + rx + 1]
    labels, _ = label(window)
    n = labels[cy - y0, cx - x0]
    if not n:
        return None
    ys, xs = np.nonzero(labels == n)
    east, north = (xs + x0 - cx) * kx, (cy - ys - y0) * ky
    inside = np.hypot(east, north) <= BAND_KM
    if inside.sum() < 10:
        return None
    vals, vecs = np.linalg.eigh(np.cov(np.vstack([east[inside], north[inside]])))
    if vals[0] <= 0 or math.sqrt(vals[1] / vals[0]) < BAND_RATIO:
        return None
    e, nn = vecs[:, 1]
    return {"axis": round(math.degrees(math.atan2(e, nn)) % 180), "ratio": round(math.sqrt(vals[1] / vals[0]), 1)}


EDGE_KM = 150          # the cloud's edge facing the site is looked for this far out
EDGE_ONE_SIDE = 0.6    # the clear sky this much to one side of the site (0 all round, 1 one way) is an edge


def _edge(clear, v):
    """The edge of the site's cloud facing it: {"axis": degrees 0-180,
    "clear_side" bearing, "one_side", "km" to the nearest clear}, or None.
    The nearest clear sky in each 10-degree direction out to EDGE_KM, its
    directions averaged with the nearest weighted most (1/km squared): the
    clear side, and the edge across it. The whole cloud's shape misses a
    band the map's other cloud joins onto (17 December 2026, 22:10: 1.5 to 1
    overall, while its edge ran about 160 degrees, clear to the W); a line
    fitted through the edge failed once the gap's tip came round the site
    (22:30), and the averaged direction held W through both."""
    ys, xs = np.nonzero(clear)
    if not len(xs):
        return None
    east, north = (xs - v.x) * v.kx, (v.y - ys) * v.ky
    dist = np.hypot(east, north)
    if dist.min() == 0:
        return None
    bearing = np.degrees(np.arctan2(east, north)) % 360
    sector = (bearing // 10).astype(int)
    se = sn = total = 0.0
    for k in np.unique(sector[dist <= EDGE_KM]):
        i = np.flatnonzero((sector == k) & (dist <= EDGE_KM))
        j = i[np.argmin(dist[i])]
        w = 1 / dist[j] ** 2
        r = math.radians(bearing[j])
        se, sn, total = se + w * math.sin(r), sn + w * math.cos(r), total + w
    if not total:
        return None
    one_side = math.hypot(se, sn) / total
    if one_side < EDGE_ONE_SIDE:
        return None
    side = math.degrees(math.atan2(se, sn)) % 360
    return {"axis": round((side + 90) % 180), "clear_side": round(side), "one_side": round(float(one_side), 2),
            "km": round(float(dist.min()))}


EDGE_ASIDE_KM = 40     # the edge's distance is read within this of the line through the site to the clear side


def _edge_move(masks, band):
    """The edge's own movement toward the site (east, north km/h), measured
    from its distance on each picture of the last hour (masks, STEP_MIN
    apart, None where a picture is missing), or None when fewer than four
    pictures show it or it is not coming. Preferred to any layer's wind:
    17 December 2026, 22:30, the model's 700 hPa wind had backed to S, along
    the edge, while the edge itself had come 63 km in the hour."""
    if not band or band.get("clear_side") is None:
        return None
    r = math.radians(band["clear_side"])
    times, kms = [], []
    for k, (mask, v) in enumerate(masks):
        if mask is None:
            continue
        ys, xs = np.nonzero(mask)
        east, north = (xs - v.x) * v.kx, (v.y - ys) * v.ky
        out = east * math.sin(r) + north * math.cos(r)
        aside = np.abs(-east * math.cos(r) + north * math.sin(r))
        m = (out >= 0) & (aside <= EDGE_ASIDE_KM)
        if m.any():
            times.append(k * STEP_MIN / 60)
            kms.append(float(out[m].min()))
    if len(times) < 4:
        return None
    speed = -float(np.polyfit(times, kms, 1)[0])          # km/h toward the site
    if speed < SLOW_KMH:
        return None
    return -speed * math.sin(r), -speed * math.cos(r)


def _across(band, move):
    """The part of a movement (east, north km/h) across the band, the one
    that moves its edge; along the band changes nothing."""
    if band is None:
        return move
    r = math.radians(band["axis"] + 90)
    ne, nn = math.sin(r), math.cos(r)
    k = move[0] * ne + move[1] * nn
    return k * ne, k * nn


def _band_words(band, move):
    points = "N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW".split()
    a = band["axis"] + (180 if band["axis"] > 90 else 0)       # its northern end first
    words = "the edge's own movement" if band.get("measured") else "the wind's part across the band"
    return (f"band {points[round(a / 22.5) % 16]}-{points[round((a + 180) / 22.5) % 16]}, edge moving from the {_from(move)} "
            f"at {round(math.hypot(*move))} km/h ({words})")


def _path(taken, move=None, hourly=None, band=None):
    """How far the air has gone (east, north km) at each 5 minutes from the
    picture, out to APPROACH_HOURS + LASTS_HOURS: at the satellite's own
    steady movement, or at the model's wind hour by hour. 13 November 2026:
    the 19:00 wind (25 km/h from 246 degrees) held all night put a gap's
    edge here at 00:05 for 280 min; the model's wind, backing to 230
    degrees and rising to 54 km/h by midnight, and its own cloud, said
    clear about 22:00-01:00."""
    out, e, n = [(0.0, 0.0)], 0.0, 0.0
    for k in range(1, (APPROACH_HOURS + LASTS_HOURS) * 12 + 1):
        ve, vn = _across(band, move if hourly is None else _wind_at(hourly, taken.timestamp() + (k - 0.5) * 300))
        e, n = e + ve / 12, n + vn / 12
        out.append((e, n))
    return out


def _from(move):
    """The compass point a movement (east, north) comes from."""
    return _compass((math.degrees(math.atan2(move[0], move[1])) + 180) % 360)


def _steering(site, when):
    """The model's cloud and wind at each layer for the hour nearest `when`:
    {"low": {hpa, cover, speed_kmh, from, move (east, north km/h)}, ...}, or
    None when the model is not to be had. The satellite shows cloud moving
    but not at what height; thin high streaks and low cloud under them move
    differently (high cloud with the fast wind aloft). The model says which
    layers have cloud and how each layer's wind blows, so a movement the
    satellite measures is put to the layer whose wind it matches, as the
    weather services' own cloud-motion winds are put to a height."""
    import feeds
    try:
        w = feeds.winds(site["latitude"], site["longitude"])
    except Exception:      # noqa: BLE001 - the approach goes on from the satellite alone
        return None
    if not w or not w.get("time"):
        return None
    t = when.timestamp()
    i = min(range(len(w["time"])), key=lambda k: abs(w["time"][k] - t))
    if abs(w["time"][i] - t) > 5400:
        return None          # an old copy kept when the service failed: not this hour's
    out = {}
    for layer, hpa in feeds.WIND_LEVELS.items():
        speed, d = w.get(f"wind_speed_{hpa}hPa", [None])[i], w.get(f"wind_direction_{hpa}hPa", [None])[i]
        if speed is None or d is None:
            continue
        r = math.radians(d)
        hourly = []
        for t_k, sp, dk in zip(w["time"], w.get(f"wind_speed_{hpa}hPa", []), w.get(f"wind_direction_{hpa}hPa", [])):
            if sp is not None and dk is not None:
                rk = math.radians(dk)
                hourly.append((t_k, -sp * math.sin(rk), -sp * math.cos(rk)))
        out[layer] = {"hpa": hpa, "cover": w.get(f"cloud_cover_{layer}", [None])[i] or 0, "speed_kmh": round(speed),
                      "from": _compass(d), "move": (-speed * math.sin(r), -speed * math.cos(r)), "hourly": hourly}
    return out or None


def _main_layer(steer):
    """The layer with the most cloud by the model (the lowest of equals), or None under COVER_MIN everywhere."""
    if not steer:
        return None
    cloudy = [(c["cover"], -n, layer) for n, (layer, c) in enumerate(steer.items()) if c["cover"] >= COVER_MIN]
    return max(cloudy)[2] if cloudy else None


def _which_layer(move, steer):
    """The layer whose wind a movement (east, north km/h) matches, or None."""
    best = None
    for layer, c in steer.items():
        miss = math.hypot(move[0] - c["move"][0], move[1] - c["move"][1])
        if miss <= max(MATCH_KMH, 0.4 * c["speed_kmh"]) and (best is None or miss < best[1]):
            best = (layer, miss)
    return best[0] if best else None


def _choose(seen, seen_layer, steer, main):
    """The movement (east, north km/h) to carry clear sky by, and what it is
    from: the satellite's own when it agrees with the cloud's layer (or the
    model has no cloud layer to say), else that layer's wind; None when
    neither will do. 13 November 2026: close and medium read the low cloud
    as still, the wide view read 76 km/h from the W, the high wind; the
    model's 850 hPa wind, 24 km/h from the WSW, was the low cloud's."""
    if seen is not None and math.hypot(*seen) >= SLOW_KMH and (main is None or seen_layer == main):
        return seen, "satellite"
    if main is not None:
        return steer[main]["move"], main
    return None


def _failed(why, site):
    """An approach answer with no pictures: said as it is, the airports'
    reports in its place (12 November 2026, 23:07: EUMETSAT timed out and
    --approach stopped on a KeyError instead)."""
    lines = [f"satellite: {why}"]
    try:      # the newest picture alone, asked without a time, often still comes when the past ones do not
        here, clear, _ = update(site)
        lines.append(f"newest satellite picture alone: {verdict(here, clear)} over the site (no movement without "
                     "the past pictures)")
    except Exception as problem:      # noqa: BLE001
        lines.append(f"newest satellite picture: none either ({problem.__class__.__name__})")
    try:
        lines += airport_lines(site)
    except Exception as problem:      # noqa: BLE001 - the answer goes out without them
        lines.append(f"airports: none ({problem.__class__.__name__})")
    return {"t": time.time(), "error": why, "lines": lines}


def _approach_file(view):
    return APPROACH if view == APPROACH_VIEW else APPROACH.with_name(f"cloud_approach-{view}.json")


def approach(site=None, fresh_s=0, view=APPROACH_VIEW):
    """Where the nearest clear sky is and when it gets here, from the
    satellite's last hour of pictures (every pair 20-40 min apart, the median): the cloud's
    movement measured between them, then the clear sky upstream of the site
    carried along it. Also the nearest clear area now, wherever it is.

    12 November 2026: told of a big gap coming from Scotland, I reported the
    camera's star count; working out by eye from two pictures that the
    gap's edge was 45 km east and creeping west took a second request. This
    gives that at once. Clouds also grow and melt as they move, so it is a
    guide with a range, not a promise."""
    import concurrent.futures
    import datetime as dt
    import json
    from scipy.ndimage import uniform_filter
    if fresh_s:
        try:
            kept = json.loads(_approach_file(view).read_text(encoding="utf-8"))
            picture_age = (time.time() - dt.datetime.fromisoformat(kept["picture"]).timestamp()) / 60
            # Both the answer and the picture under it must be fresh: an
            # answer from a 39-minute-old picture, kept 14 minutes more, is a
            # 53-minute-old sky.
            if time.time() - kept["t"] < fresh_s and picture_age <= SATELLITE_STALE_MIN:
                return kept
        except (OSError, ValueError, KeyError):
            pass
    site = site or config.load()["site"]
    v = View(site, view)
    taken = picture_time()
    if taken is None:
        return _failed("the satellite service would not say when its newest picture was taken", site)
    age = (time.time() - taken.timestamp()) / 60
    if age > SATELLITE_STALE_MIN:
        # As evidence() does: an old picture is not tonight's sky, so no
        # arrival is worked out from it.
        return _failed(f"its newest picture is {age:.0f} min old: stale, so no forecast from it", site)
    times = [taken - dt.timedelta(minutes=STEP_MIN * k) for k in range(PICTURES - 1, -1, -1)]
    near = concurrent.futures.ThreadPoolExecutor(1)       # the airports' reports while the pictures come
    reports = near.submit(airports, site, timeout=8)
    near.shutdown(wait=False)
    try:
        with concurrent.futures.ThreadPoolExecutor(2) as pool:      # gently: the service struggles with more
            pictures = list(pool.map(lambda when: _maybe_levels(site, when, v), times))
    except (RuntimeError, requests.RequestException, OSError) as problem:
        return _failed(f"no satellite pictures: {problem}", site)
    if pictures[-1] is None:
        return _failed("the newest satellite picture did not come", site)
    missing = sum(p is None for p in pictures)
    kx, ky = v.kx, v.ky
    now = uniform_filter(pictures[-1], 9)
    ref = float(np.percentile(pictures[-1][:, v.near], 10))
    found = microphysics(v, taken, thin=True)
    high, thin = found if found is not None else (None, None)
    if high is not None:
        # Thin high cloud the 10.5 um picture reads as clear is cloud: the
        # site's verdict, the nearest clear sky, the gaps and the band all
        # follow from `now`.
        was_clear = (now - ref) < CLEAR_MARGIN
        site_was = verdict(float(now[v.y, v.x]), ref)
        now = np.where(high & was_clear, ref + BROKEN_MARGIN + 1, now)
        changed = float((high & was_clear).sum() * v.kx * v.ky)
        micro = {"km2_called_cloud": round(changed, -1)}
        if site_was != verdict(float(now[v.y, v.x]), ref):
            micro["site_was"] = site_was
        micro["thin_over_site"] = bool(thin[v.y, v.x])
    else:
        micro = None
    cx, cy = v.x, v.y
    answer = {"t": time.time(), "picture": taken.isoformat(), "here": verdict(float(now[cy, cx]), ref),
              "view": view, "map_km": [round(k) for k in v.km]}
    answer["microphysics"] = micro
    if missing:
        answer["pictures_missing"] = f"{missing} of {PICTURES}"

    # The nearest clear area now, any direction.
    clear = (now - ref) < CLEAR_MARGIN
    ys, xs = np.nonzero(clear)
    if len(xs):
        east, north = (xs - cx) * kx, (cy - ys) * ky
        dist = np.hypot(east, north)
        i = int(np.argmin(dist))
        answer["nearest_clear_km"] = round(float(dist[i]))
        answer["nearest_clear_bearing"] = _compass(math.degrees(math.atan2(east[i], north[i])) % 360)
    edge = _edge(clear, v)
    band = _band(clear, v)
    band = dict(band, **{k: edge[k] for k in ("clear_side", "km")}) if band and edge else band or edge
    if band:
        answer["band"] = band

    # The model's layers: which has the cloud, and how each one's wind blows.
    steer = _steering(site, taken)
    main = _main_layer(steer)
    if steer:
        answer["layers"] = {k: {x: c[x] for x in ("hpa", "cover", "speed_kmh", "from")} for k, c in steer.items()}
        answer["main_layer"] = main
    answer["centres"] = _centres(site, taken)
    answer["earlier"] = _earlier(answer)

    # The nearest gaps, each followed by the cloud round it.
    masks = []
    # The same reading of clear on every picture: the microphysics for all of
    # them or for none. A picture whose microphysics is missing would set a
    # 10.5 um-only mask against ones read with it, and the difference would
    # read as movement.
    highs = [microphysics(v, when) if high is not None and p is not None else None
             for p, when in zip(pictures, times)]
    if any(h is None for h, p in zip(highs, pictures) if p is not None):
        highs = [None] * len(pictures)
    for p, high_then in zip(pictures, highs):
        if p is None:
            masks.append(None)
            continue
        clear_then = (uniform_filter(p, 9) - float(np.percentile(p[:, v.near], 10))) < CLEAR_MARGIN
        masks.append((clear_then & ~high_then if high_then is not None else clear_then, v))
    edge_move = _edge_move(masks, band)
    if edge_move:
        answer["edge_kmh"] = round(math.hypot(*edge_move))
    # the hour-old picture read as the newest was, or no growth said (False)
    answer["gaps"] = _gaps(pictures, now, ref, v, taken, steer, main, band, edge_move,
                           (highs[0] if highs[0] is not None else False) if high is not None else None)

    # The movement: every pair of pictures 20 to 40 minutes apart, and the
    # median of them. 12 November 2026: one hour-long pair read 51 px east
    # while seven others read about 1 px a minute south; resting on that one
    # moved the arrival by three hours.
    m = _movement(pictures, cols=v.near)
    seen = None
    if m is None:
        answer["movement"] = None
    else:
        vx, vy, agree, total = m
        seen = (vx * kx * 60, -vy * ky * 60)
        answer["pairs_agreeing"] = f"{len(agree)} of {total}"
        answer["speed_kmh"] = round(float(math.hypot(*seen)))
        answer["moving_from"] = _from(seen)
        # Fewer than half the pairs agreeing is no movement to forecast from
        # (13 November 2026: 4 of 12 read as "from the N at about 0 km/h").
        if 2 * len(agree) < total:
            answer["movement_unsure"] = True
            seen = None
        elif steer:
            answer["seen_layer"] = _which_layer(seen, steer)
    use = (edge_move, "edge") if edge_move else _choose(seen, answer.get("seen_layer"), steer, main)
    if use and band:
        edge = _across(band, use[0])
        answer["band_words"] = _band_words(dict(band, measured=use[1] == "edge"), edge)
        if math.hypot(*edge) < SLOW_KMH:
            answer["band_words"] += ": the wind runs along it, so its edge barely moves"
    try:
        found = reports.result(timeout=10)
        answer["airports_upwind"] = _airports_upwind(found, _across(band, use[0])) if use else None
        # Every airport near enough to say what the sky here is like, not only
        # the upwind one (17 November 2026: Belfast City overcast at 1,100 ft
        # while the satellite, blind to cloud that low, said clear).
        answer["airports_near"] = [{k: a[k] for k in ("id", "name", "km", "from", "says", "age_min")}
                                   for a in found if a["km"] <= NEAR_AIRPORT_KM]
        if use is None:
            answer["airports_problem"] = "no movement to say which one is upwind"
    except Exception as problem:      # noqa: BLE001 - the approach goes on from the satellite alone
        answer["airports_problem"] = f"no reports ({problem.__class__.__name__})"
    if use is None:
        _note_gap(answer)
        answer["lines"] = _approach_lines(answer)
        return _keep_approach(answer)
    answer["by"] = use[1]
    if use[1] == "edge":
        paths = [_path(taken, move=edge_move, band=band)]
    elif use[1] == "satellite":
        # rain.py borrows the movement; only the satellite's own is lent.
        answer["move_kmh"] = [round(float(seen[0]), 1), round(float(seen[1]), 1)]   # east, north
        paths = ([_path(taken, move=seen, band=band)]
                 + [_path(taken, move=(a[0] * kx * 60, -a[1] * ky * 60), band=band) for a in agree])
    else:
        paths = [_path(taken, hourly=steer[use[1]]["hourly"], band=band)]
    from scipy.ndimage import label
    labels, count = label((now - ref) < CLEAR_MARGIN)
    sizes = np.bincount(labels.ravel())
    big = (sizes * kx * ky >= GAP_MIN_KM2)
    big[0] = False
    wide_clear = big[labels]          # a speck of clear sky upwind is not a gap coming (13 November 2026)

    def arrival(path, f=1.0):
        """(minutes until clear sky upstream reaches the site, minutes it lasts), None for either unknown."""
        start = None
        for k, (de, dn) in enumerate(path):
            minutes = 5 * k
            if start is None and minutes > APPROACH_HOURS * 60:
                break
            x, y = round(cx - de * f / kx), round(cy + dn * f / ky)
            if not (0 <= x < v.width and 0 <= y < v.height):
                return start, None          # upstream runs off the map
            is_clear = bool(wide_clear[y, x])
            if start is None and is_clear:
                start = minutes
            elif start is not None and not is_clear:
                return start, minutes - start
        return start, None

    def stretches(path, after):
        """The clear stretches (start, minutes; None when it runs on past the look) after `after`
        minutes within LASTS_HOURS: a short break in a gap is not its end (13 November 2026, a
        10 km cloudy patch read as a gap's 20 min)."""
        out, start = [], None
        for k, (de, dn) in enumerate(path):
            minutes = 5 * k
            if minutes <= after:
                continue
            x, y = round(cx - de / kx), round(cy + dn / ky)
            if not (0 <= x < v.width and 0 <= y < v.height) or minutes > after + LASTS_HOURS * 60:
                break
            if wide_clear[y, x] and start is None:
                start = minutes
            elif not wide_clear[y, x] and start is not None:
                out.append((start, minutes - start))
                start = None
        if start is not None:
            out.append((start, None))
        return out

    tries = [arrival(path) for path in paths] + [arrival(paths[0], f) for f in (0.75, 1.25)]
    starts = [s for s, _ in tries if s is not None]
    best, lasts = arrival(paths[0])
    answer["arrives_min"] = best
    answer["arrives_range_min"] = [min(starts), max(starts)] if starts else None
    answer["lasts_min"] = lasts
    if best is not None and lasts:
        answer["then"] = stretches(paths[0], best + lasts)[:3]
    # Clear or not over the site at fixed times ahead, beside two baselines:
    # the sky staying as it is now, and the Met Office's hourly cloud. Kept
    # for --scores, which says whether this beats them at each horizon.
    ahead = {}
    for minutes in HORIZONS_MIN:
        de, dn = paths[0][minutes // 5]
        x, y = round(cx - de / kx), round(cy + dn / ky)
        ahead[minutes] = bool(wide_clear[y, x]) if 0 <= x < v.width and 0 <= y < v.height else None
    _note_horizons(answer, ahead, site, taken)
    _note_gap(answer)
    answer["lines"] = _approach_lines(answer)
    return _keep_approach(answer)


def _selected(answer):
    """The one forecast this answer gives: the whole map's arrival when it
    has one, else the earliest gap's; {arrives_min, range, lasts_min, method}
    or None for nothing due. What is shown, compared with the last picture's
    and scored is this same one."""
    if answer.get("arrives_min") is not None:
        return {"arrives_min": answer["arrives_min"], "range": answer.get("arrives_range_min"),
                "lasts_min": answer.get("lasts_min"), "method": f"upwind, {answer.get('by')}"}
    due = [g for g in answer.get("gaps", []) if g.get("arrives_min") is not None]
    if not due:
        return None
    g = min(due, key=lambda g: g["arrives_min"])
    return {"arrives_min": g["arrives_min"], "range": g.get("arrives_range_min"), "lasts_min": g.get("lasts_min"),
            "method": f"gap {g['km']} km {g['bearing']}, {g.get('by')}"}


def _note_gap(answer):
    """This picture's clear-sky prediction, kept once: the selected one, or
    nothing due (clear sky seen after that is a miss)."""
    sel = _selected(answer)
    answer["selected"] = sel
    if sel is None and answer.get("by") is None:
        # No movement to carry clear sky by: no forecast at all, not "none due"
        # (scored as right or a miss when it never said either).
        note_prediction("clear", answer["picture"], None, None, None, view=answer.get("view"), by=None, abstain=True)
    elif sel is None:
        note_prediction("clear", answer["picture"], None, None, None, view=answer.get("view"), by=answer.get("by"))
    else:
        note_prediction("clear", answer["picture"], sel["arrives_min"], sel["range"], sel["lasts_min"],
                        view=answer.get("view"), by=sel["method"])


# Every prediction and every sight of the sky, kept so the predictions can
# be scored against what happened (--scores). 12 November 2026, the
# person: record the cloud predictions against reality for calibration.
PREDICTIONS = config.DATA / "cache" / "sky_predictions.jsonl"
SEEN = filepaths.SKY_SEEN
UNUSABLE = config.DATA / "cache" / "sky_unusable.jsonl"   # camera spans not to score: {start, end, why}
CLEAR_STARS = 20       # stars in a sky-check frame counted as clear here
CLOUD_STARS = 8        # under this, cloud (skywatch's ENOUGH_STARS, its mark to start); between: unknown
COVER_GAP_S = 3600     # a stretch is covered when no hour in it (edges included) went without a look
CLEAR_FILTER_FROM = 1794455089   # 12 Nov 2026 03:44:49 UT (0cb46ab): skywatch counts through L from then


def _append(path, row):
    import json
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(row) + "\n")
    except OSError as problem:      # said, not hidden: a lost row is a gap in the scores
        import sys
        print(f"clouds: could not keep a row in {path.name}: {problem}", file=sys.stderr, flush=True)


def _at(picture, minutes):
    """The local clock time `minutes` after a picture taken at `picture` (ISO, with zone)."""
    import datetime as dt
    when = dt.datetime.fromisoformat(picture).astimezone() + dt.timedelta(minutes=minutes)
    return when


_CODE = []


def code_version():
    """The last commit to the forecasting code itself (clouds.py, rain.py,
    feeds.py; + for local changes to them), kept in every prediction so nights
    forecast by different code are scored apart, and a commit elsewhere in
    the project does not split them."""
    if not _CODE:
        import subprocess
        try:
            files = ["clouds.py", "rain.py", "feeds.py"]
            git = ["git", "-C", str(config.ROOT)]
            last = subprocess.run(git + ["log", "-1", "--format=%h", "--", *files],
                                  capture_output=True, text=True, timeout=5).stdout.strip() or "unknown"
            dirty = subprocess.run(git + ["diff", "--quiet", "HEAD", "--", *files], timeout=5).returncode
            _CODE.append(last + ("+" if dirty else ""))
        except (OSError, subprocess.SubprocessError):
            _CODE.append("unknown")
    return _CODE[0]


def note_prediction(kind, picture, minutes, span, lasts, **extra):
    """One prediction ("clear" or "rain") from one picture, kept once."""
    for row in _rows(PREDICTIONS, 50):
        if (row.get("kind") == kind and row.get("picture") == picture and row.get("view") == extra.get("view")
                and row.get("code") == code_version()):
            return                       # this picture's prediction by this code is already kept
    _append(PREDICTIONS, {"t": time.time(), "kind": kind, "picture": picture,
                          "arrives": _at(picture, minutes).isoformat() if minutes is not None else None,
                          "range": [_at(picture, m).isoformat() for m in span] if span else None,
                          "lasts_min": lasts, "code": code_version(), **extra})


HORIZONS = config.DATA / "cache" / "sky_horizons.jsonl"
HORIZONS_MIN = (30, 60, 90, 120)
HORIZON_MATCH_MIN = 10     # a look this near a horizon's time judges it


def _note_horizons(answer, ahead, site, taken):
    """Each horizon's forecast from this picture, with the two baselines, kept once."""
    for row in _rows(HORIZONS, 30):
        if (row.get("picture") == answer["picture"] and row.get("view") == answer.get("view")
                and row.get("code") == code_version()):
            return                 # kept already by this code
    import feeds
    said = {}                  # each forecast centre's clear or not at each horizon
    try:
        w = feeds.weather_centres(site["latitude"], site["longitude"]) or {}
        for model, name in feeds.CENTRES.items():
            cover = w.get(model, {}).get("cloud_cover") or []
            said[name] = {}
            for minutes in HORIZONS_MIN:
                t = taken.timestamp() + minutes * 60
                k = min(range(len(w["time"])), key=lambda i: abs(w["time"][i] - t))
                said[name][minutes] = (None if k >= len(cover) or abs(w["time"][k] - t) > 3600
                                       or cover[k] is None else cover[k] < COVER_MIN)
    except Exception:      # noqa: BLE001 - kept without the baselines
        said = {}
    met = said.get("Met Office", {})
    _append(HORIZONS, {"t": time.time(), "picture": answer["picture"], "view": answer.get("view"),
                       "code": code_version(),
                       "method": answer.get("by"), "now_clear": answer["here"] == "probably clear",
                       "ahead": {str(m): ahead.get(m) for m in HORIZONS_MIN},
                       "met_office": {str(m): met.get(m) for m in HORIZONS_MIN},
                       "centres": {name: {str(m): v.get(m) for m in HORIZONS_MIN} for name, v in said.items()}})


CLOUDMASK = config.DATA / "cache" / "sky_cloudmask.jsonl"   # products.py: EUMETSAT's Cloud Mask over the site


def cloudmask_lines(days=14):
    """EUMETSAT's Cloud Mask at the site pixel and our own call at the
    picture nearest its scan, judged on the same looks only: those within
    10 minutes of the scan's end with one of ours within 10 minutes too.
    Clear is clear; partly cloudy and cloud are not. Ours per version of its
    code. A satellite pixel over the garden is not the telescope's line of
    sight: this says how often each agreed with the camera, no more."""
    import datetime as dt
    since = time.time() - days * 86400
    looks = [r for r in _looks(since) if r["kind"] == "clear"]
    mine = [h for h in _rows(HORIZONS) if h["t"] >= since and h.get("now_clear") is not None]
    tally = {}
    for m in (r for r in _rows(CLOUDMASK) if r["t"] >= since and r.get("site") in ("clear", "partly cloudy", "cloud")):
        at = dt.datetime.fromisoformat(m["scan_end"]).timestamp()
        near = [s for s in looks if abs(s["t"] - at) <= HORIZON_MATCH_MIN * 60]
        ours = [h for h in mine if abs(dt.datetime.fromisoformat(h["picture"]).timestamp() - at) <= 600]
        if not near or not ours:
            continue
        seen = min(near, key=lambda s: abs(s["t"] - at))["yes"]
        o = min(ours, key=lambda h: abs(dt.datetime.fromisoformat(h["picture"]).timestamp() - at))
        t = tally.setdefault(o.get("code", "before versioning"), [0, 0, 0])
        t[0] += 1
        t[1] += (m["site"] == "clear") == seen
        t[2] += bool(o["now_clear"]) == seen
    if not tally:
        return ["Cloud Mask: none judged yet (each needs a look and one of our pictures within 10 min of its scan)"]
    return [f"Cloud Mask against our own call (code {code}), the same {n} looks: Cloud Mask {cm} right, ours {ours} right"
            for code, (n, cm, ours) in tally.items()]


def horizon_lines(days=14):
    """How often the satellite's forecast, the sky staying as it was, and the
    Met Office's hourly cloud were right, against the looks within 10 minutes
    of each forecast time. Grouped by how far ahead of the forecast being
    MADE the time was, not of its picture: a picture up to 40 minutes old
    makes a "30 minutes from the picture" forecast a few minutes from the
    making, or past. The question this answers: does our own nowcast beat a
    national forecast for this garden, and how far ahead."""
    import datetime as dt
    since = time.time() - days * 86400
    looks = [r for r in _looks(since) if r["kind"] == "clear"]
    import feeds
    names = ("as the picture", "as last seen", *feeds.CENTRES.values())
    tally = {m: {name: [0, 0] for name in names} for m in HORIZONS_MIN}
    for h in (r for r in _rows(HORIZONS) if r["t"] >= since):
        made = dt.datetime.fromisoformat(h["picture"]).timestamp()
        for m in HORIZONS_MIN:
            t = made + m * 60
            lead = (t - h["t"]) / 60
            if lead < 15:
                continue           # hardly a forecast once it was made
            bucket = min(HORIZONS_MIN, key=lambda b: abs(b - lead))     # lead within 15 min of it
            near = [s for s in looks if abs(s["t"] - t) <= HORIZON_MATCH_MIN * 60 and s["t"] >= h["t"]]
            if not near:
                continue
            seen = min(near, key=lambda s: abs(s["t"] - t))["yes"]
            before = [s for s in looks if h["t"] - 900 <= s["t"] <= h["t"]]
            last = before[-1]["yes"] if before else None
            centres = h.get("centres") or {"Met Office": h.get("met_office") or {}}   # rows before 16 Nov 2026
            # our own nowcast scored per version of its code; the baselines and centres are not ours
            ours = f"satellite (code {h.get('code', 'before versioning')})"
            tally[bucket].setdefault(ours, [0, 0])
            for name, said in ((ours, h["ahead"].get(str(m))), ("as the picture", h.get("now_clear")),
                               ("as last seen", last),
                               *((n, (v or {}).get(str(m))) for n, v in centres.items())):
                if said is not None and name in tally[bucket]:
                    tally[bucket][name][1] += 1
                    tally[bucket][name][0] += said == seen
    out = []
    for m in HORIZONS_MIN:
        parts = [f"{name} {ok}/{n}" for name, (ok, n) in tally[m].items() if n]
        if parts:
            out.append(f"{m - 15}-{m + 15} min after the forecast was made, right: " + ", ".join(parts))
    if out:
        out.append("as the picture: the satellite's verdict at its picture, up to 40 min before the forecast; "
                   "as last seen: the last look in the 15 min before it was made")
    return out or ["no horizon forecast judged yet: each needs a look within 10 min of its time"]

def note_seen(source, kind, yes, detail="", **extra):
    """What was seen at the site: kind "clear" (stars) or "rain", yes, no or
    None (unknown: kept, never scored)."""
    _append(SEEN, {"t": time.time(), "source": source, "kind": kind, "yes": None if yes is None else bool(yes),
                   "detail": detail, **extra})


def clear_from_stars(stars, filter_sure=True):
    """A frame's star count as clear (True), cloud (False) or unknown (None):
    20 or more clear, under 8 cloud, between unknown (enough for skywatch to
    start a run and for stacking to keep a frame, not yet the clear sky the
    scores count). Through a filter not known to be L, a low count may be the
    filter (12 November 2026: 0-4 stars through Ha, 86 through L), so it is
    unknown, not cloud."""
    if stars is None:
        return None
    if stars >= CLEAR_STARS:
        return True
    return False if stars < CLOUD_STARS and filter_sure else None


def _sky_check(r):
    """A kept skywatch row as scored now: the star rule applied again to its
    count (from its "stars", or its words for rows kept before the count
    was), the row's own verdict kept beside as "kept". Rows from before
    skywatch turned to L have an unknown filter."""
    stars = r.get("stars")
    if stars is None:
        m = re.match(r"(\d+) stars", r.get("detail") or "")
        stars = int(m.group(1)) if m else None
    sure = r.get("filter_sure", r["t"] >= CLEAR_FILTER_FROM)
    yes = clear_from_stars(stars, sure) if stars is not None else r.get("yes")
    return dict(r, yes=yes, kept=r.get("yes"), stars=stars)


def _imaging_looks(since):
    """Every imaging frame since `since` as a look at the sky, at the middle
    of its exposure (its "taken" is when the camera handed it over): the
    same star rule as skywatch for what its count says, and for a rejection
    only the ones that measure cloud: too few stars, stars or their
    brightness down against the run's own frames. "sky brightened (cloud or
    a light)", trailing, bloating and frames left for the quality pass say
    nothing about the sky and are left out. Read from the runs' own
    frames.jsonl, so a night's imaging judges the forecasts without skywatch
    running beside it."""
    import json
    out = []
    for log in (config.DATA / "frames").glob("*/*/frames.jsonl"):
        try:
            if log.stat().st_mtime < since:
                continue
        except OSError:
            continue
        rows = _rows(log)
        try:
            exposure = float(json.loads((log.parent / "session.json").read_text(encoding="utf-8"))["exposure"])
        except (OSError, ValueError, KeyError, TypeError):
            exposure = 0.0
        for f in rows:
            if not isinstance(f.get("taken"), (int, float)) or f["taken"] < since:
                continue
            reason = f.get("reason") or ""
            if f.get("accepted"):
                yes = clear_from_stars(f.get("stars"))
            elif reason.startswith(("too few stars", "stars down", "star brightness down")):
                yes = False
            else:
                continue
            if yes is None:
                continue
            out.append({"t": f["taken"] - exposure / 2, "start": f["taken"] - exposure, "end": f["taken"],
                        "source": "imaging", "kind": "clear", "yes": yes, "stars": f.get("stars"),
                        "flux": f.get("flux"), "reason": reason or "accepted", "exposure_s": exposure,
                        "session": f"{log.parent.parent.name}/{log.parent.name}",
                        "detail": f"{f.get('stars')} stars, {reason or 'accepted'}"})
    return out


def _looks(since):
    """The sky seen since `since`, known looks only, oldest first: the sky
    checks (each judged again by today's rule) and radar kept in
    sky_seen.jsonl, and the imaging frames."""
    kept = _rows(SEEN)
    kept = [_sky_check(r) if r.get("source") == "camera" else r for r in kept if r["t"] >= since]
    # Camera looks that saw nothing for a reason not the sky (out of focus,
    # the cap on): kept as they were, left out of the scoring. 17 December
    # 2026, 22:39-23:27: the scope thousands of steps out of focus, 0 stars
    # under a sky the person called pretty clear.
    spans = _rows(UNUSABLE)
    kept = [r for r in kept if r.get("source") != "camera"
            or not any(u["start"] <= r["t"] <= u["end"] for u in spans)]
    rows = [r for r in kept if r.get("yes") is not None] + _imaging_looks(since)
    return sorted(rows, key=lambda r: r["t"])


def _covered(looks, start, end):
    """Whether the looks cover start to end: no stretch of more than
    COVER_GAP_S without one, counting from the start and up to the end."""
    times = sorted(s["t"] for s in looks if start <= s["t"] <= end)
    edges = [start, *times, end]
    return bool(times) and max(b - a for a, b in zip(edges, edges[1:])) <= COVER_GAP_S


def _clearing(looks):
    """The first change from cloud to clear among the looks: (the last
    cloudy look's time, the first clear one's), or None. Clear looks before
    any cloudy one are the sky already clear, not a clearing."""
    cloudy = None
    for s in looks:
        if not s["yes"]:
            cloudy = s["t"]
        elif cloudy is not None:
            return cloudy, s["t"]
    return None


def _hm(t):
    import datetime as dt
    return f"{dt.datetime.fromtimestamp(t):%H:%M}"


def _judged(p, seen, st):
    """One prediction's line, and its place in its kind's tally `st`."""
    import datetime as dt
    tally = st["tally"]
    # Judged only by what was seen after it was made (its own time, not
    # its picture's, which is 10-40 minutes earlier).
    issued = max(dt.datetime.fromisoformat(p["picture"]).timestamp(), p["t"])
    looks = [s for s in seen if s["kind"] == p["kind"] and issued <= s["t"] <= issued + APPROACH_HOURS * 3600]
    change = _clearing(looks)
    said = dt.datetime.fromisoformat(p["arrives"]).strftime("%H:%M") if p.get("arrives") else "none due"
    head = (f"{dt.datetime.fromisoformat(p['picture']).astimezone():%d %b %H:%M} {p['kind']}"
            + (f" ({p['by']})" if p.get("by") else "") + f": predicted {said}")
    came = (f"came between {_hm(change[0])} and {_hm(change[1])}" if change else "")
    if p.get("abstain") or (p["kind"] == "clear" and not p.get("arrives") and "by" in p and p["by"] is None):
        tally["no forecast"] += 1
        return head.replace("predicted none due", "no forecast (no movement to carry clear sky by)")
    if not p.get("arrives"):
        if change:
            tally["missed"] += 1
            st["events"].add(round(change[1]))
            return head + f"; MISSED, {came}"
        elif looks and looks[0]["yes"]:
            tally["already so"] += 1
            return head + f"; unjudged, already so at the first look ({_hm(looks[0]['t'])})"
        elif _covered(looks, issued, issued + APPROACH_HOURS * 3600):
            tally["right, none came"] += 1
            return head + f"; right, none in {len(looks)} looks"
        else:
            tally["not enough looks"] += 1
            return head + f"; not enough looks ({len(looks)}, an hour or more unseen)"
    lo, hi = (dt.datetime.fromisoformat(v).timestamp() for v in p["range"])
    w_end = hi + 60 * (p.get("lasts_min") or 60)
    during = [s for s in looks if lo <= s["t"] <= w_end]
    promised = dt.datetime.fromisoformat(p["arrives"]).timestamp()
    timing = ""
    if change:
        st["events"].add(round(change[1]))
        late = (change[1] - promised) / 60
        st["errors"].append(late)
        timing = f"; {came}: {abs(late):.0f} min " + ("late" if late > 0 else "early")
    if not any(s["yes"] for s in during):
        if during and _covered(during, lo, w_end):
            tally["false alarm"] += 1
            return head + f"; FALSE ALARM, not seen in {len(during)} looks during its window{timing}"
        else:
            tally["not enough looks"] += 1
            return head + f"; not enough looks during its window ({len(during)} in it){timing}"
    if change and lo <= change[1] <= hi:
        tally["on time"] += 1
        line = head + f"; ON TIME{timing}, inside its range"
    elif change:
        tally["early or late"] += 1
        line = head + f"; seen in its window{timing}, OUTSIDE its range"
    else:
        tally["already so"] += 1
        return head + "; unjudged, already so when it was made"
    gone = next((s for s in looks if s["t"] > change[1] and not s["yes"]), None)
    if gone and p.get("lasts_min"):
        lasted = (gone["t"] - change[1]) / 60
        st["spans"].append(lasted - p["lasts_min"])
        line += f"; lasted about {lasted:.0f} min against {p['lasts_min']} said"
    return line


def score_lines(days=14):
    """Each prediction against what was seen after it was made, clear-sky and
    rain apart. The arrival is the first change from cloud to clear (dry to
    rain) in the looks, between the last cloudy look and the first clear one,
    not the first clear look: clear sky already there when it was made is
    not the clearing it promised. Its window (the range and the spell said
    after it) is judged on its own: clear in it, or not with the window
    covered (a false alarm, however soon clear sky came after). Unjudged
    when the looks leave more than an hour of a stretch unseen or it made
    no forecast (no movement)."""
    since = time.time() - days * 86400
    seen = _looks(since)
    out, summary = [], []
    kinds = ("on time", "early or late", "false alarm", "missed", "right, none came", "already so",
             "not enough looks", "no forecast")
    stats = {}
    for p in (r for r in _rows(PREDICTIONS) if r["t"] >= since):
        # each version of the code scored apart, so a change to it is not mixed with the
        # forecasts made before it (rows from before 17 December carry no version)
        st = stats.setdefault((p["kind"], p.get("code", "before versioning")), {"tally": dict.fromkeys(kinds, 0), "errors": [], "spans": [],
                                          "events": set()})
        out.append(_judged(p, seen, st))
    for (kind, code), st in stats.items():
        n = sum(st["tally"].values())
        summary.append(f"{kind} (code {code}): {n} forecasts: " + ", ".join(f"{v} {k}" for k, v in st["tally"].items() if v)
                       + f"; against {len(st['events'])} separate changes seen (forecasts made 10 minutes apart "
                       "share one, so they are not independent)")
        if st["errors"]:
            e = st["errors"]
            summary.append(f"  arrival: median error {float(np.median(e)):+.0f} min (+ means it came later than "
                           f"predicted), median size {float(np.median(np.abs(e))):.0f} min, over {len(e)}")
        if st["spans"]:
            summary.append(f"  length: median {float(np.median(st['spans'])):+.0f} min (+ means it lasted longer), "
                           f"over {len(st['spans'])}")
    return out + summary or ["no predictions kept yet"]


SCORES_KEPT = config.DATA / "cache" / "sky_scores"


def keep_scores(lines, days):
    """The scores as worked out now, kept in a dated file with the code's
    commit: a later change to the scoring re-scores the same nights, and
    this says what they scored then."""
    import datetime as dt
    import subprocess
    try:
        commit = subprocess.run(["git", "-C", str(config.ROOT), "describe", "--always", "--dirty"],
                                capture_output=True, text=True, timeout=10).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        commit = "unknown"
    now = dt.datetime.now(dt.timezone.utc)
    out = SCORES_KEPT / f"{now:%Y%m%d-%H%M}.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(f"scored {now:%Y-%m-%d %H:%M} UT over the last {days:g} days, scoring code {commit}\n"
                   + "\n".join(lines) + "\n", encoding="utf-8")
    return out

def _centres(site, taken):
    """Each forecasting centre's clear hours (cloud under
    COVER_MIN %) in the next 8 h from the picture, as "HH-HH" spells: so a
    satellite arrival can be set beside several forecasts, not one. They share
    much of their data, so their agreeing is support, not proof."""
    import datetime as dt

    import feeds
    try:
        w = feeds.weather_centres(site["latitude"], site["longitude"])
    except Exception:      # noqa: BLE001 - the approach goes on without them
        return None
    if not w:
        return None
    t0 = taken.timestamp()
    hours = [k for k, t in enumerate(w["time"]) if t0 - 1800 <= t <= t0 + 8 * 3600]
    out = {}
    for model, name in feeds.CENTRES.items():
        cover = w[model]["cloud_cover"]
        known = [k for k in hours if cover[k] is not None]
        if not known:
            out[name] = None            # no figures from this centre: unavailable, not cloudy
            continue
        spells, start = [], None
        if len(known) < len(hours):
            spells.append(f"({len(hours) - len(known)} h without figures)")
        for k in known:
            clear = cover[k] < COVER_MIN
            hh = dt.datetime.fromtimestamp(w["time"][k], dt.timezone.utc).strftime("%H:00")
            if clear and start is None:
                start = hh
            elif not clear and start is not None:
                spells.append(f"{start}-{hh}")
                start = None
        if start is not None:
            spells.append(f"{start} on")
        out[name] = spells
    got = feeds.used.get("Open-Meteo, four centres") or {}
    if got:
        out["_from"] = f"{got.get('state')}, fetched {str(got.get('fetched'))[11:16]} UT"
    return out


def _earlier(answer):
    """The last clear-sky arrival kept from an earlier picture in the last 3
    hours, in this view: so a changed estimate is said as changed."""
    import datetime as dt
    rows = _rows(PREDICTIONS, 200)
    now = dt.datetime.fromisoformat(answer["picture"])
    for r in reversed(rows):
        if r.get("kind") != "clear" or r.get("view") != answer.get("view") or r.get("picture") == answer["picture"]:
            continue
        then = dt.datetime.fromisoformat(r["picture"])
        if 0 < (now - then).total_seconds() <= 3 * 3600:
            return {"picture": r["picture"], "arrives": r.get("arrives")}
        return None
    return None


def _keep_approach(answer):
    try:
        import records      # whole or not at all: the sky hook reads it while it is written
        records.write(_approach_file(answer.get("view", APPROACH_VIEW)), answer, indent=None)
    except (OSError, TypeError, ValueError):
        pass
    return answer


def _layer_words(a, layer):
    c = a["layers"][layer]
    return (f"the {layer} cloud's wind ({c['hpa']} hPa, from the {c['from']} at {c['speed_kmh']} km/h now, "
            "the model's hour by hour after)")


def _seen_words(x, what):
    """What the satellite's own reading of `what` was, when it was not used."""
    if x.get("movement", True) is None:
        return f"{what} could not be measured"
    if x.get("unsure") or x.get("movement_unsure"):
        return f"{what} unsure ({x.get('pairs_agreeing')} pairs agreeing)"
    reading = f"{what} read from the {x['moving_from']} at {x['speed_kmh']} km/h ({x.get('pairs_agreeing')} agreeing)"
    if x.get("seen_layer"):
        return f"{reading}, the {x['seen_layer']} cloud's wind"
    if x["speed_kmh"] < SLOW_KMH:
        return f"{reading}: still, as the land and sea are"
    return f"{reading}, no layer's wind"


def _gap_lines(a, clock):
    """One line for each of the nearest gaps: where it is, how it moves, and
    whether and when it gets here."""
    out = []
    for g in a.get("gaps", []):
        head = f"gap {g['km']} km {g['bearing']} (about {g['area_km2']:.0f} km\u00b2"
        if g.get("grew_pct_h") is not None:
            pct = g["grew_pct_h"]
            # Clear pixels in a box carried back by the wind, not the same gap
            # followed frame by frame: a rough sign, said as one.
            head += (f", clear cover in its moving box {'up' if pct > 0 else 'down'} {abs(pct)}% on an hour ago, "
                     "roughly" if abs(pct) >= 10 else ", clear cover in its moving box about as an hour ago")
        head += ")"
        if g.get("by") is None:
            out.append(f"{head}: {_seen_words(g, 'its movement')}; no wind to carry it by")
            continue
        if g["by"] == "edge":
            moving = f"carried by the cloud's edge, measured coming at {a.get('edge_kmh')} km/h"
        elif g["by"] == "satellite":
            moving = (f"moving from the {g['moving_from']} at about {g['speed_kmh']} km/h ({g['pairs_agreeing']} "
                      "pairs agreeing" + (f", the {g['seen_layer']} cloud's wind" if g.get("seen_layer") else "") + ")")
        else:
            moving = f"carried by {_layer_words(a, g['by'])}; {_seen_words(g, 'the satellite')}"
        if g.get("arrives_min") == 0:
            out.append(f"{head}: {moving}; its edge is at the site now")
        elif g.get("arrives_min") is not None:
            lo, hi = g["arrives_range_min"]
            out.append(f"{head}: {moving}; reaches here about {clock(g['arrives_min'])} (range {clock(lo)}-"
                       f"{clock(hi)})" + (f", over us about {g['lasts_min']} min" if g.get("lasts_min") else ""))
        elif g.get("closest_min"):
            out.append(f"{head}: {moving}; misses us, closest {g['closest_km']} km about {clock(g['closest_min'])}")
        else:
            out.append(f"{head}: {moving}; moving away")
    return out


def _tail_lines(a, clock):
    """The four centres beside the satellite, and the last picture's estimate against this one's."""
    out = []
    if a.get("centres"):
        centres = {k: v for k, v in a["centres"].items() if k != "_from"}
        out.append("forecast centres' clear hours (cloud under 30%, UT): " + "; ".join(
            f"{name} " + ("no figures (unavailable)" if spells is None else ", ".join(spells) or "cloud throughout")
            for name, spells in centres.items())
            + (f" ({a['centres']['_from']})" if a["centres"].get("_from") else ""))
    e = a.get("earlier")
    if e:
        before = _at(e["arrives"], 0).strftime("%H:%M") if e.get("arrives") else "none due"
        sel = a.get("selected")
        now = clock(sel["arrives_min"]) if sel else "none due"
        out.append(f"the {e['picture'][11:16]} picture said {before}; this one says {now}"
                   + ("" if before == now else ": the estimate has moved"))
    return out


def _approach_lines(a):
    if a.get("error"):
        return [f"cloud approach: {a['error']}"]
    # From the picture's time, not now: a kept answer read later says the same clock time.
    clock = lambda minutes: _at(a["picture"], minutes).strftime("%H:%M")  # noqa: E731
    reach = f" ({a['view']} view, out to {a['map_km'][0]} km west)" if a.get("map_km") else ""
    out = [f"satellite picture {a['picture'][11:16]} UT{reach}: {a['here']} over the site"]
    if "microphysics" in a:
        m = a["microphysics"]
        out.append("night microphysics RGB: none to be had, so thin high cloud may read as clear" if m is None else
                   f"night microphysics RGB: cold high cloud called cloud over about {m['km2_called_cloud']:.0f} km² "
                   "the 10.5 um picture read as clear"
                   + (f"; over the site, which 10.5 um alone called {m['site_was']}" if m.get("site_was") else "")
                   + ("; its thin-cirrus colours are over the site (said only: unproven, wrong once on 17 Dec)"
                      if m.get("thin_over_site") else ""))
    if a.get("layers"):
        main = a.get("main_layer")
        out.append("model's cloud: " + ", ".join(f"{k} {c['cover']}%" for k, c in a["layers"].items())
                   + (f"; the {main} cloud is the one to watch, moving with {_layer_words(a, main)}" if main else
                      "; no layer above 30%, so the satellite's own movement is used"))
    else:
        out.append("model's cloud layers: none to be had, so the satellite's movement is not checked")
    if a.get("nearest_clear_km") is not None:
        out.append(f"nearest clear sky: {a['nearest_clear_km']} km {a['nearest_clear_bearing']}")
    else:
        west, east, span = a.get("map_km", (236, 236, 189))
        out.append(f"no clear sky anywhere on the map ({west} km west, {east} km east, {span} km north and south)")
    out += _gap_lines(a, clock)
    missing = f"; {a['pictures_missing']} pictures would not come" if a.get("pictures_missing") else ""
    if a.get("by") is None:
        out.append(f"{_seen_words(a, 'the whole map').capitalize()}{missing}; no wind to carry clear sky by")
        out += _airport_upwind_lines(a)
        out += _tail_lines(a, clock)
        out.append("a guide: clouds grow and melt as they move")
        return out
    if a["by"] == "edge":
        out.append(f"clear sky carried by the cloud's edge, its own movement on the last hour's pictures{missing}")
    elif a["by"] == "satellite":
        out.append(f"cloud moving from the {a['moving_from']} at about {a['speed_kmh']} km/h (last hour's pictures, "
                   f"{a.get('pairs_agreeing', '?')} pairs agreeing{missing}"
                   + (f", the {a['seen_layer']} cloud's wind" if a.get("seen_layer") else "") + ")")
    else:
        out.append(f"clear sky upwind carried by {_layer_words(a, a['by'])}: {_seen_words(a, 'the whole map')}"
                   f"{missing}")
    if a.get("band_words"):
        out.append(a["band_words"])
    if a.get("arrives_min") == 0:
        out.append("clear sky is over the site now by the satellite"
                   + (f", for about {a['lasts_min']} min more at this speed" if a.get("lasts_min") else ""))
    elif a.get("arrives_min") is not None:
        lo, hi = a["arrives_range_min"]
        out.append(f"clear sky upwind reaches here about {clock(a['arrives_min'])} ({a['arrives_min']} min after the picture; "
                   f"range {clock(lo)}-{clock(hi)})"
                   + (f", lasting about {a['lasts_min']} min" if a.get("lasts_min") else ", its end not on the map"))
        ended = a["arrives_min"] + (a.get("lasts_min") or 0)
        for start, length in a.get("then", []):
            out.append(f"  then cloud {clock(ended)}-{clock(start)}, clear again from {clock(start)}"
                       + (f" for about {length} min" if length else ", its end past the look"))
            if length is None:
                break
            ended = start + length
        if a.get("then") is not None and a.get("lasts_min"):
            last = a["then"][-1] if a["then"] else None
            if not last or last[1] is not None:
                out.append(f"  then cloud from {clock(ended)}")
    else:
        out.append(f"no clear sky upwind within {APPROACH_HOURS} h at this speed"
                   + (": the clear area is not on the cloud's track" if a.get("nearest_clear_km") is not None else ""))
    out += _airport_upwind_lines(a)
    out += _tail_lines(a, clock)
    out.append("a guide: clouds grow and melt as they move")
    return out


if __name__ == "__main__":
    import argparse
    import datetime as dt
    ap = argparse.ArgumentParser(description="The sky's evidence: Meteosat and the airports.")
    ap.add_argument("--at", metavar="YYYY-MM-DDTHH:MM", help="a past time, UT: the satellite's picture then")
    ap.add_argument("--airports", action="store_true", help="only the airports' cloud reports")
    ap.add_argument("--history", type=float, metavar="HOURS", nargs="?", const=24,
                    help="the looks kept in the last HOURS (24), with what the camera measured")
    ap.add_argument("--approach", action="store_true",
                    help="the nearest clear sky, the cloud's movement, and when clear sky gets here")
    ap.add_argument("--fresh", type=float, default=0, metavar="SECONDS",
                    help="with --approach: reuse an answer this new instead of fetching again")
    ap.add_argument("--scores", type=float, nargs="?", const=14, metavar="DAYS",
                    help="the clear-sky and rain predictions kept in the last DAYS (14), against what was seen")
    ap.add_argument("--keep", action="store_true",
                    help="with --scores: also keep them in cache/sky_scores/, dated, with the scoring code's commit")
    ap.add_argument("--view", choices=list(VIEWS), help="close (about 240 km each way, the run's own), medium "
                    "(out to about 630 km west, --approach's) or wide (the Atlantic to 20 degrees W, half the detail); "
                    "with no option the picture is saved as clouds-VIEW.jpg")
    args = ap.parse_args()
    if args.scores:
        import products
        lines = (score_lines(args.scores) + horizon_lines(args.scores) + cloudmask_lines(args.scores)
                 + products.rain_lines(args.scores))
        print("\n".join(lines))
        if args.keep:
            print(f"kept in {keep_scores(lines, args.scores)}")
        raise SystemExit
    if args.approach:
        print("\n".join(approach(fresh_s=args.fresh, view=args.view or APPROACH_VIEW)["lines"]))
        raise SystemExit
    if args.history:
        print("\n".join(history_lines(args.history)))
        raise SystemExit
    if args.airports:
        print("\n".join(airport_lines(config.load()["site"])))
        raise SystemExit
    if args.at:
        when = dt.datetime.fromisoformat(args.at).replace(tzinfo=dt.timezone.utc)
        try:
            here, clear, saved = update(config.load()["site"], when, view=args.view or "close")
        except (RuntimeError, requests.RequestException) as problem:
            raise SystemExit(f"No satellite picture: {problem}. Try again in a few minutes.")
        print(f"over the site: {here:.0f}, clear areas: {clear:.0f} -> {verdict(here, clear)}")
        raise SystemExit(f"saved {saved}")
    if args.view and args.view != "close":
        here, clear, saved = update(config.load()["site"], view=args.view)
        print(f"{args.view} view: {verdict(here, clear)} over the site; saved {saved}")
        raise SystemExit
    # Now: the same shared look the run and the watches use, fetched fresh.
    found = evidence(max_age_s=0)
    if found["satellite"]:
        print(f"satellite: {found['satellite']} over the site, picture taken {found['satellite_time'][11:16]} UT"
              + (f"; {TREND_MIN} min before: {found['satellite_was']}" if found.get("satellite_was") else ""))
        print(f"saved {PICTURE}")
    else:
        print(f"satellite: no verdict ({found.get('satellite_why')})")
    if found["airports"] is None:
        print("airports: no answer")
    else:
        print("\n".join(airport_lines(config.load()["site"], found["airports"])))
    print(found["together"])