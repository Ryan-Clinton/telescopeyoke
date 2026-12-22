"""Where a target is over the skyline, for the stream's horizon picture.

Sums only, from the catalogue, the clock and config.toml: the mount is never
opened, asked or moved.
"""
import math

import config


def read(name):
    """{"name", "az", "alt", "top", "tops"}: where a target is now, and how
    high the view is blocked there and all the way round ("tops", empty when
    nothing is known of the skyline). None when it is down or not known."""
    try:
        import horizon
        import mount
        cfg = config.load()
        target = mount.find_target(name)
        hour_angle, dec, alt = mount.where(target, cfg["site"])
        lat, ha, d = (math.radians(v) for v in (cfg["site"]["latitude"], hour_angle, dec))
        az = math.degrees(math.atan2(-math.cos(d) * math.sin(ha),
                                     math.sin(d) * math.cos(lat) - math.cos(d) * math.cos(ha) * math.sin(lat))) % 360
        tops = [(a, float(horizon.in_the_way(cfg["horizon"], a))) for a in range(0, 361, 3)]
        if alt < 0:
            return None
        return {"name": target["id"], "az": az, "alt": float(alt), "top": float(horizon.in_the_way(cfg["horizon"], az)),
                "tops": tops if any(top for _, top in tops) else []}
    except (Exception, SystemExit):       # noqa: BLE001 - no such name, or no site: no picture of it
        return None
