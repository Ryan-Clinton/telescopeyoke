"""What the demo's pretend camera looks at: the real stars of a target's field, from Gaia, at their places, brightness
and colours, and the light of the galaxy or nebula itself from the DSS2 survey's colour picture, its stars taken out.
Fetched once a field and kept in the demo's own cache; with no network the camera shows made-up stars, as it always did.

The pictures it leads to are simulated: the survey's galaxy seen through a pretend camera, never an observation. The survey:
the Digitized Sky Survey (STScI), coloured by CDS, through CDS's hips2fits. The stars: ESA's Gaia DR3."""
import io
import math
import os

import numpy as np

SCALE = 1.32                      # arcseconds to a pixel of the half-size frame (simulator.solve says the same)
ROWS, COLUMNS = 1100, 1300
MARGIN = 100                      # pixels kept round the frame, for a pointing that drifts
FAINTEST = 17.0
MOST = 1500                       # stars drawn, brightest first
ZERO = 1e6                        # light in two seconds from a star of magnitude 10
CORE = 1700.0                     # light a pixel where the survey picture is brightest
CREDIT = "survey picture: DSS2 (STScI, coloured by CDS); stars: Gaia DR3 (ESA)"
SURVEY = "https://alasky.cds.unistra.fr/hips-image-services/hips2fits"


def kept(name):
    import config
    from stacking import folder_name
    return config.DATA / "cache" / "pretend-sky" / f"{folder_name(str(name))}.npz"


def load(name):
    """{stars: x, y, light in R, G and B of two seconds; glow: (3, rows, columns)}, margin included, or None."""
    path = kept(name)
    if not path.exists():
        return None
    with np.load(path) as held:
        return {"stars": held["stars"], "glow": held["glow"]}


def where(image, ra, dec, scale=SCALE):
    """The middle of a kept frame or stack, (ra, dec), by the real stars it was drawn from, or None: a stack's edges are cut, so its middle is
    not where it was aimed. For a computer with no plate solver."""
    import json

    from scipy.spatial import cKDTree

    import config
    from stacking import find_stars
    near = None
    for path in (config.DATA / "cache" / "pretend-sky").glob("*.json"):
        of = json.loads(path.read_text(encoding="utf-8"))
        away = math.hypot((of["ra"] - ra + 180) % 360 - 180, 0) * math.cos(math.radians(dec)), of["dec"] - dec
        if math.hypot(*away) < 0.2 and (near is None or math.hypot(*away) < near[0]):
            near = math.hypot(*away), of
    field = load(near[1]["name"]) if near else None
    if field is None:
        return None
    seen = find_stars(image, limit=80)
    drawn = field["stars"][:150, :2] * SCALE / scale
    if len(seen) < 5:
        return None
    # The move that brings the most stars onto the ones drawn, then the middle of those that fit it.
    moves = (seen[:, None, :2] - drawn[None]).reshape(-1, 2)
    fits = cKDTree(moves).query_ball_point(moves, 2, return_length=True)
    best = moves[np.hypot(*(moves - moves[fits.argmax()]).T) < 2]
    if len(best) < max(5, 0.3 * len(seen)):
        return None
    x, y = np.array([image.shape[1], image.shape[0]]) / 2 - np.median(best, axis=0)
    height, width = field["glow"].shape[1:]
    east, north = (width / 2 * SCALE - x * scale) / 3600, (y * scale - height / 2 * SCALE) / 3600
    return (near[1]["ra"] + east / math.cos(math.radians(near[1]["dec"]))) % 360, near[1]["dec"] + north


def colours(bp_rp):
    """A star's light in R, G and B, green 1, from its Gaia colour: white at the Sun's 0.82."""
    redder = np.clip(np.nan_to_num(bp_rp, nan=0.82) - 0.82, -1.2, 2.0)
    return np.column_stack([10 ** (0.12 * redder), np.ones(len(redder)), 10 ** (-0.16 * redder)])


def placed(stars, ra, dec, height, width):
    """Gaia's (ra, dec, G, BP-RP) as x, y and light in the frame: east to the left, north at the last row, as solve() says."""
    away, d, d0 = np.radians(stars[:, 0] - ra), np.radians(stars[:, 1]), math.radians(dec)
    cosc = np.sin(d0) * np.sin(d) + np.cos(d0) * np.cos(d) * np.cos(away)
    east = np.degrees(np.cos(d) * np.sin(away) / cosc) * 3600 / SCALE
    north = np.degrees((np.cos(d0) * np.sin(d) - np.sin(d0) * np.cos(d) * np.cos(away)) / cosc) * 3600 / SCALE
    light = ZERO * 10 ** (-0.4 * (stars[:, 2] - 10))
    return np.column_stack([width / 2 - east, height / 2 + north, light[:, None] * colours(stars[:, 3])])


def without_stars(picture, xy, g):
    """The survey's picture with each Gaia star's own light replaced by what is round it."""
    from scipy.ndimage import gaussian_filter
    h, w = picture.shape[1:]
    clear = np.ones((h, w), np.float32)
    for (x, y), mag in zip(xy, g, strict=True):
        reach = int(4 + 2.2 * max(0.0, 15.5 - mag))
        x0, y0 = int(round(x)), int(round(y))
        if not (-reach < x0 < w + reach and -reach < y0 < h + reach):
            continue
        yy, xx = np.ogrid[max(0, y0 - reach):min(h, y0 + reach + 1), max(0, x0 - reach):min(w, x0 + reach + 1)]
        part = clear[max(0, y0 - reach):y0 + reach + 1, max(0, x0 - reach):x0 + reach + 1]
        part[(yy - y) ** 2 + (xx - x) ** 2 <= reach ** 2] = 0
    out = []
    for plane in picture:
        filled, still = plane * clear, clear.copy()
        for size in (4, 12, 40):
            weight = gaussian_filter(clear, size)
            use = (still == 0) & (weight > 0.05)
            filled[use] = (gaussian_filter(plane * clear, size) / np.maximum(weight, 1e-6))[use]
            still[use] = 1
        out.append(gaussian_filter(filled, 1.0))
    return np.array(out)


def fetch(name, ra, dec, say=print, get=None, gaia=None, kind="galaxy"):
    """Fetch and keep a target's field, once. True when it is there; without the network it says so and is False."""
    if kept(name).exists():
        return True
    if get is None and gaia is None and os.environ.get("TY_DEMO_SKY") == "made-up":      # the tests: no network
        return False
    import requests
    from PIL import Image

    import records
    get = get or requests.get
    height, width = ROWS + 2 * MARGIN, COLUMNS + 2 * MARGIN
    say("  fetching this field's real stars and picture for the pretend sky, once: up to a minute")
    try:
        if gaia is None:
            from depth import gaia
        found = gaia(ra, dec, round(math.hypot(height, width) / 2 * SCALE / 3600, 2), FAINTEST)
        reply = get(SURVEY, timeout=(5, 40), params={
            "hips": "CDS/P/DSS2/color", "ra": ra, "dec": dec, "fov": width * SCALE / 3600, "width": width, "height": height,
            "projection": "TAN", "format": "jpg"})
        reply.raise_for_status()
        raw = np.asarray(Image.open(io.BytesIO(reply.content)).convert("RGB"), np.float32)[::-1]     # north at the last row
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - a refusal is a SystemExit; any of it: the demo goes on with its made-up stars
        say(f"  the pretend sky keeps its made-up stars: this field could not be fetched ({type(problem).__name__})")
        return False
    stars = placed(found, ra, dec, height, width)
    # a galaxy's own middle is in Gaia as a star: left in its light. Where the target is a star, that is the target
    drop = ("galaxy" in str(kind).lower()) & (np.hypot(stars[:, 0] - width / 2, stars[:, 1] - height / 2) * SCALE < 12) & (found[:, 2] > 11)
    stars, g = stars[~drop], found[~drop, 2]
    order = np.argsort(g)[:MOST]
    glow = without_stars(np.moveaxis(raw, 2, 0) / 255, stars[:, :2], g)
    glow = np.clip(glow - np.median(glow[:, ::8, ::8], axis=(1, 2))[:, None, None] - 0.02, 0, 1)
    glow = CORE * (glow / max(float(np.percentile(glow, 99.995)), 0.3)) ** 3.0      # a survey JPEG is stretched: this undoes it, roughly
    path = kept(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_suffix(".part.npz")
    np.savez_compressed(part, stars=stars[order].astype(np.float32), glow=glow.astype(np.float32))
    part.replace(path)
    records.write(path.with_suffix(".json"), {"name": str(name), "ra": ra, "dec": dec, "stars": int(len(order)), "from": CREDIT})
    say(f"  the pretend sky has this field: {len(order)} real stars ({CREDIT})")
    return True
