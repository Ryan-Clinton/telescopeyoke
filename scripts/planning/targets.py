"""Where a named object is, the last plate solve, and the angles of a place: facts and
sums only. What may be moved to, and the moving, are mount.py's.
"""
import json
import math

import config
import filepaths
from interface import Refusal

LAST_SOLVE = filepaths.LAST_SOLVE


def last_solve(cfg=None):
    """The last plate solve's record (ra, dec, rotation, scale, cd, saved)
    if it was made by the camera in use through its present light path, else
    None: a solve by the 183C at 750 mm must never give the 183M at 675 mm
    its scale or its orientation. A record from before the camera was written
    into it counts as not matching; the next solve replaces it."""
    try:
        record = json.loads(LAST_SOLVE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    camera, focal = config.light_path(cfg)
    if record.get("camera") != camera or record.get("focal_mm") != focal:
        return None
    return record


def location(site):
    from astropy import units as u
    from astropy.coordinates import EarthLocation
    return EarthLocation(lat=site["latitude"] * u.deg, lon=site["longitude"] * u.deg,
                         height=site.get("elevation_m", 0) * u.m)


def true_sidereal(site):
    """Local apparent sidereal time in degrees, from the laptop's clock."""
    import sky  # noqa: F401  (configures astropy to stay offline)
    from astropy.time import Time
    return Time.now().sidereal_time("apparent", location(site).lon).deg


def wrap(angle):
    """Fold an angle difference into -180..180."""
    return (angle + 180) % 360 - 180


# Bright stars for focusing and alignment: J2000 RA in hours, Dec in degrees.
STARS = {
    "Vega": (18.6156, 38.7837), "Arcturus": (14.2610, 19.1825),
    "Capella": (5.2782, 45.9981), "Deneb": (20.6905, 45.2803),
    "Altair": (19.8464, 8.8683), "Aldebaran": (4.5987, 16.5092),
    "Betelgeuse": (5.9195, 7.4069), "Rigel": (5.2423, -8.2017),
    "Procyon": (7.6550, 5.2250), "Pollux": (7.7553, 28.0261),
    "Regulus": (10.1395, 11.9672), "Mizar": (13.3987, 54.9253),
    "Dubhe": (11.0621, 61.7508), "Alpheratz": (0.1398, 29.0906),
    "Mirfak": (3.4054, 49.8611),
    # Autumn's, added the night the user could name what showed through a
    # gap in the cloud and the telescope could not be sent to it.
    "Markab": (23.0794, 15.2053), "Scheat": (23.0629, 28.0828),
    "Algenib": (0.2206, 15.1836), "Mirach": (1.1622, 35.6206),
    "Hamal": (2.1196, 23.4625), "Enif": (21.7364, 9.8750),
    "Sadr": (20.3705, 40.2567), "Albireo": (19.5120, 27.9597),
}


PLANETS = ("mercury", "venus", "mars", "jupiter", "saturn", "uranus", "neptune", "moon")


def offset_target(target, east_arcmin, north_arcmin):
    """A target moved on the sky by arcminutes east and north."""
    dec = target["dec"] + north_arcmin / 60
    ra = (target["ra"] + east_arcmin / 60 / max(math.cos(math.radians(target["dec"])), 1e-3)) % 360
    return dict(target, ra=ra, dec=dec)


def find_target(name):
    import mosaic
    import sky
    panel = mosaic.find_panel(name)
    if panel:
        return panel
    wanted = name.replace(" ", "").lower()
    for star, (ra_hours, dec) in STARS.items():
        if star.lower() == wanted:
            return {"id": star, "name": "star", "ra": ra_hours * 15, "dec": dec}
    for t in sky.load_targets():
        # Its other names too (Caldwell, Sharpless, Barnard... from Gary
        # Imm's Compendium when it is here): only finding it, never where.
        if wanted in (t["id"].replace(" ", "").lower(), t["alt_id"].replace(" ", "").lower(),
                      t["name"].replace(" ", "").lower(),
                      *(a.replace(" ", "").lower() for a in t.get("aliases", ()))):
            return t
    if wanted in PLANETS:
        # A planet is where it is tonight, not where a catalogue put it. Never
        # the Sun: nothing here is to point a telescope at it.
        from astropy.coordinates import get_body
        from astropy.time import Time
        site = (config.load() if config.FILE.exists() and not config.DEMO else config.example())["site"]
        body = get_body(wanted, Time.now(), location(site))
        return {"id": wanted.capitalize(), "alt_id": "", "name": "planet",
                "ra": float(body.ra.deg), "dec": float(body.dec.deg)}
    # A transient a person chose to follow (brokers.py --follow), by its name.
    kept = filepaths.TRANSIENTS
    if kept.exists():
        for key, t in json.loads(kept.read_text(encoding="utf-8")).items():
            if key.replace(" ", "").lower() == wanted:
                # "kind": "field" marks a place kept by name that is not one star, as M81-M82.
                return {"id": key, "alt_id": t.get("alt_id", ""), "name": "transient", "kind": t.get("kind"),
                        "ra": t["ra"], "dec": t["dec"]}
    # A star watched here (starwatch.py), by any of its names.
    from tylib import watchedstars
    if key := watchedstars.named(name):
        s = watchedstars.STARS[key]
        return {"id": s["id"], "alt_id": "", "name": s["name"], "ra": s["ra"], "dec": s["dec"]}
    # A star another project asked for, by its request's name (askedfor.py).
    import askedfor
    asked = askedfor.find(name)
    if asked:
        return asked
    if wanted in ("sun", "thesun", "sol"):      # asked for by name, it is told why, not that it is unknown
        raise Refusal("TARGET_NEAR_SUN", "TelescopeYoke never points at the Sun, nor within 40° of it while it is up: "
                                         "through a telescope its light blinds and burns.")
    raise Refusal("TARGET_UNKNOWN", f"'{name}' is not in the catalogue.")
