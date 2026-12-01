"""A camera's frame on the sky: its centre, size and directions, and whether a place lies in it."""
import math


def tangent(ra0, dec0, ra, dec):
    """(east, north) in degrees of (ra, dec) on the tangent plane at (ra0, dec0)."""
    a0, d0, a, d = map(math.radians, (ra0, dec0, ra, dec))
    cos_c = math.sin(d0) * math.sin(d) + math.cos(d0) * math.cos(d) * math.cos(a - a0)
    if cos_c <= 0:
        return None                          # the far side of the sky
    xi = math.cos(d) * math.sin(a - a0) / cos_c
    eta = (math.cos(d0) * math.sin(d) - math.sin(d0) * math.cos(d) * math.cos(a - a0)) / cos_c
    return math.degrees(xi), math.degrees(eta)


def make(ra, dec, width, height, across, up, source):
    return {"ra": ra, "dec": dec, "width_deg": width, "height_deg": height,
            "across": list(across), "up": list(up), "source": source}


def contains(fp, ra, dec, margin=0.0):
    """Whether (ra, dec) lies inside the frame, or within `margin` degrees of it."""
    at = tangent(fp["ra"], fp["dec"], ra, dec)
    if at is None:
        return False
    x, y = at
    a = x * fp["across"][0] + y * fp["across"][1]
    b = x * fp["up"][0] + y * fp["up"][1]
    return abs(a) <= fp["width_deg"] / 2 + margin and abs(b) <= fp["height_deg"] / 2 + margin


def from_solve(solve, source="plate solve"):
    """A footprint from a kept solve: {ra, dec, cd, width_px, height_px}."""
    cd = solve["cd"]
    across, up = (cd[0][0], cd[1][0]), (cd[0][1], cd[1][1])
    step_x, step_y = math.hypot(*across), math.hypot(*up)
    return make(solve["ra"], solve["dec"], step_x * solve["width_px"], step_y * solve["height_px"],
                (across[0] / step_x, across[1] / step_x), (up[0] / step_y, up[1] / step_y), source)
