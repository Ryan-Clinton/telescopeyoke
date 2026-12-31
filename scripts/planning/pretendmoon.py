"""The Moon and Jupiter as the demo's pretend camera sees them: NASA's own maps of each, turned to face the site and lit by
the Sun as they are at that moment, then blurred and shaken by the air a frame at a time, so that keeping the sharpest
frames has something to gain. The maps are fetched once and kept in the demo's own cache. What they lead to is a simulated
picture, never an observation.

The Moon's colour and heights: NASA's Scientific Visualization Studio, CGI Moon Kit (LRO). Jupiter: NASA/JPL/Space Science
Institute, PIA07782 (Cassini). The Moon's geometry is moonwork/lunar.py's own."""
import functools
import io
import math
import time

import numpy as np

SCALE = 1.32                    # arcseconds to a pixel of the half-size frame, as the pretend sky's
MOON_SHAPE = (1824, 2720)       # half the example camera's whole sensor: the Moon is wider than the pretend stars' frame
CREDIT = {"Moon": "Moon maps: NASA's Scientific Visualization Studio (LRO)", "Jupiter": "Jupiter map: NASA/JPL/Space Science Institute"}
KIT = "https://assets.science.nasa.gov/content/dam/science/"
MAPS = {"Moon": {"colour": KIT + "cds/svs/a000000/a004700/a004720/lroc_color_poles_4k.tif",
                 "height": KIT + "cds/svs/a000000/a004700/a004720/ldem_16_uint.tif"},
        "Jupiter": {"colour": KIT + "psd/photojournal/pia/pia07/pia07782/PIA07782.jpg"}}
LIGHT = {"Moon": 4.0e5, "Jupiter": 1.0e5}   # the brightest part's reading for a second at gain 100
MOON_DRIFT = 0.55               # arcseconds a second against the stars, eastward
JUPITER_KM, FLATTENED, TURNS_H = 71492.0, 0.935, 9.925


def folder():
    import config
    return config.DATA / "cache" / "pretend-sky"


def fetch(name, get=None, say=print):
    """The body's maps, fetched where they are not kept yet. False when they can't be."""
    import requests
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    for kind, url in MAPS[name].items():
        path = folder() / f"{name}-{kind}.npy"
        if path.exists():
            continue
        say(f"  fetching NASA's map of {name} for the pretend sky ({kind}, once)")
        try:
            answer = (get or requests.get)(url, timeout=120)
            answer.raise_for_status()
            picture = np.asarray(Image.open(io.BytesIO(answer.content)))
        except (requests.RequestException, OSError) as error:
            say(f"  not fetched ({type(error).__name__}): the pretend sky has no {name} without it")
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        np.save(path, picture)
    return True


@functools.lru_cache(maxsize=4)
def held(name, kind):
    return np.load(folder() / f"{name}-{kind}.npy", mmap_mode="r")


def at(chart, lat, lon):
    """A map's value at each latitude and longitude (degrees; the map runs from -180 to 180, north at the top)."""
    from scipy.ndimage import map_coordinates
    rows, columns = chart.shape[:2]
    where = [np.clip((90 - lat) / 180 * rows - 0.5, 0, rows - 1), (lon + 180) / 360 * columns - 0.5]
    layers = [chart] if chart.ndim == 2 else [chart[..., n] for n in range(3)]
    out = [map_coordinates(np.asarray(layer, np.float32), where, order=1, mode="grid-wrap") for layer in layers]
    return out[0] if chart.ndim == 2 else np.array(out)


def moon(when, site):
    """The Moon at `when`: its light in R, G and B, 1 at its brightest, south up and not mirrored, as a Newtonian shows it."""
    from datetime import datetime, timezone

    from moonwork import lunar
    now = datetime.fromtimestamp(when, timezone.utc)
    radius = lunar.state(site, now)["size_deg"] * 3600 / SCALE / 2
    side = int(radius) + 24
    look = lunar.view(site, now)
    place = lunar.surface({"cy": side, "cx": side, "r": radius}, (2 * side + 1, 2 * side + 1), look, 0.0, False)
    inside = place["inside"]
    lat, lon = np.where(inside, place["lat"], 0), np.where(inside, place["lon"], 0)
    # The slopes from the heights, half a metre a step, tilt the surface to or from the Sun: the shadows along the terminator.
    height = np.asarray(held("Moon", "height"), np.float32) * 0.0005
    step = 2 * math.pi * 1737.4 / height.shape[1]
    down, along = np.gradient(height)
    along /= step * np.maximum(np.cos(np.radians(90 - (np.arange(height.shape[0]) + 0.5) * 180 / height.shape[0])), 0.05)[:, None]
    north, east = at(-down / step, lat, lon), at(along, lat, lon)
    x, y, z = look["axes"]
    la, lo = np.radians(lat)[..., None], np.radians(lon)[..., None]
    up = np.cos(la) * np.cos(lo) * x + np.cos(la) * np.sin(lo) * y + np.sin(la) * z
    easting = -np.sin(lo) * x + np.cos(lo) * y
    tilted = up - east[..., None] * easting - north[..., None] * np.cross(up, easting)
    tilted /= np.linalg.norm(tilted, axis=-1, keepdims=True)
    lit = np.clip(tilted @ look["sun"], 0, None) * (place["cos_i"] > -0.02)
    shade = np.where(inside, 2 * lit / np.maximum(lit + np.clip(place["cos_e"], 0.02, None), 1e-3), 0)
    picture = (at(held("Moon", "colour"), lat, lon) / 255) ** 2.2 * shade
    return (picture / np.percentile(picture[1][inside], 99.5))[:, ::-1, ::-1].astype(np.float32)


def jupiter(when, site):
    """Jupiter at `when`, its size as it is and its bands turning, on the same terms. Its moons and its axis's small tilt are left out."""
    import astropy.units as u
    from astropy.coordinates import get_body
    from astropy.time import Time
    radius = math.degrees(JUPITER_KM / get_body("jupiter", Time(when, format="unix")).distance.to(u.km).value) * 3600 / SCALE
    side = int(radius) + 12
    yy, xx = np.indices((2 * side + 1, 2 * side + 1), dtype=np.float64)
    right, north = (side - xx) / radius, (yy - side) / radius / FLATTENED
    deep = np.sqrt(np.clip(1 - right ** 2 - north ** 2, 0, None))
    lon = np.degrees(np.arctan2(right, deep)) - when / 3600 / TURNS_H * 360
    picture = (at(held("Jupiter", "colour"), np.degrees(np.arcsin(np.clip(north, -1, 1))), (lon + 180) % 360 - 180) / 255) ** 2.2 * deep ** 0.6
    return (picture / np.percentile(picture[1][deep > 0], 99)).astype(np.float32)


@functools.lru_cache(maxsize=2)
def drawn(name, quarter_hour):
    import config
    return {"Moon": moon, "Jupiter": jupiter}[name](quarter_hour * 900.0, config.example()["site"])


def ready(name):
    return name in MAPS and all((folder() / f"{name}-{kind}.npy").exists() for kind in MAPS[name])


def seen(state, seconds, gain, shape, number, region=None):
    """The sensor's reading before its noise: the body where the mount's last aim, its home error and (for the Moon) its own
    movement since leave it, through air that blurs and moves each frame a little differently. `region` as altair.video's."""
    from scipy.ndimage import gaussian_filter
    name = state["target"]
    body = drawn(name, int(time.time() // 900))
    rng = np.random.default_rng(number)
    east = 60 * state["aim"][0] + 3600 * state["home"][0] - (MOON_DRIFT * (time.time() - state["aimed_at"]) if name == "Moon" else 0)
    north = 60 * state["aim"][1] - 3600 * state["home"][1]
    rows, columns = shape
    middle = np.array([rows / 2 - north / SCALE, columns / 2 - east / SCALE]) + rng.normal(0, 0.7, 2)      # the body moves against the aim
    blur = 0.5 + rng.gamma(2.0, 0.35) + 0.45 * abs(state["focus"])
    light = LIGHT[name] * seconds * gain / 100 * (0.05 if state["cloud"] else 1.0)
    x0, y0, w, h = (v // 2 for v in region) if region else (0, 0, columns, rows)
    top, left = np.round(middle - np.array(body.shape[1:]) / 2).astype(int) - (y0, x0)
    planes = np.zeros((3, h, w), np.float32)
    a, b, c, d = max(top, 0), min(top + body.shape[1], h), max(left, 0), min(left + body.shape[2], w)
    if a < b and c < d:
        planes[:, a:b, c:d] = body[:, a - top:b - top, c - left:d - left] * light
    return np.array([gaussian_filter(p, blur) for p in planes])
