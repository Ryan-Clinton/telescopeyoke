"""What stands round the demo's telescope: roofs, a wall with a lamp on it and hedges, drawn from nothing, so that a landmark can
be remembered and found again, the skyline surveyed and the Dec gears' slack measured with no telescope. It hides the stars
behind it, whether or not the mount is following them."""
import math

import numpy as np

import simulator

SCALE = 1.32 / 3600                     # degrees to a pixel of the half-size frame
SLACK = 60 / 3600                       # of the pretend Dec gears, degrees: the tube follows the motor once it is taken up
LAMP = (300.0, 21.5)                    # its bearing and height
ROOFS = ((0, 14), (40, 16), (75, 24), (110, 19), (150, 12), (200, 15), (240, 21), (275, 26), (300, 24), (330, 17), (360, 14))


HIGHEST = max(height for _, height in ROOFS) + 3        # nothing reaches here, chimneys and a frame's width included


def edge(bearing):
    """How high what is in the way reaches at each bearing, degrees: sloping roofs, with chimneys on them."""
    base = np.interp(np.asarray(bearing) % 360, *zip(*ROOFS, strict=True))
    return base + 1.5 * ((np.asarray(bearing) % 23) < 1.1)


def tube(following=False):
    """(hour angle, Dec) in degrees where the tube stands, by the pretend handset's axes and its slack in Dec; None where no
    pretend mount has been used, and while the mount follows the sky unless `following`."""
    kept = simulator.handset_state()
    if not kept.exists():
        return None
    scope = simulator.SimulatedHandset(state=kept)
    if scope.tracking and not following:
        return None
    scope._advance()
    motor = scope.dec_axis
    if scope.tracking:          # its pretend plate solves know no slack
        return (scope.ra_axis - 90, motor) if motor <= 90 else (scope.ra_axis + 90, 180 - motor)
    was = simulator.sky()["dec_tube"]
    seen = min(max(motor if was is None else was, motor - SLACK), motor)
    if seen != was:
        simulator.set_sky(dec_tube=seen)
    return (scope.ra_axis - 90, seen) if seen <= 90 else (scope.ra_axis + 90, 180 - seen)


def places(hour_angle, dec, shape, latitude):
    """Each pixel's bearing and height: worked out on a coarse grid and filled in between, a frame being half a degree."""
    from scipy.ndimage import map_coordinates
    rows, columns = shape
    ys, xs = np.linspace(-rows / 2, rows / 2, 9), np.linspace(-columns / 2, columns / 2, 9)
    d = np.radians(dec + ys[:, None] * SCALE)
    h = np.radians(hour_angle + xs[None, :] * SCALE / max(math.cos(math.radians(dec)), 0.02))
    lat = math.radians(latitude)
    height = np.degrees(np.arcsin(np.sin(lat) * np.sin(d) + np.cos(lat) * np.cos(d) * np.cos(h)))
    bearing = np.degrees(np.arctan2(-np.sin(h) * np.cos(d), np.sin(d) * np.cos(lat) - np.cos(d) * np.sin(lat) * np.cos(h)))
    bearing = bearing[4, 4] + (bearing - bearing[4, 4] + 180) % 360 - 180
    grid = np.meshgrid(np.linspace(0, 8, rows), np.linspace(0, 8, columns), indexing="ij")
    return [map_coordinates(v, grid, order=1).astype(np.float32) for v in (bearing % 360, height)]


def view(state, seconds, shape):
    """(light in the frame for this exposure, where the ground hides the sky), or None when none of it is in the frame."""
    from scipy.ndimage import gaussian_filter, map_coordinates

    import config
    stands = tube(following=True)
    if stands is None or places(*stands, (3, 3), config.example()["site"]["latitude"])[1].min() > HIGHEST:
        return None
    bearing, height = places(*stands, shape, config.example()["site"]["latitude"])
    hidden = height < edge(bearing)
    if not hidden.any():
        return None
    grain = np.random.default_rng(7).random((512, 512), np.float32)
    along = bearing * math.cos(math.radians(22))
    light = np.zeros(shape, np.float32)
    for size, much in ((0.11, 0.5), (0.009, 0.5)):      # degrees: the walls' own shades, and their grain
        light += much * map_coordinates(grain, [height / size, along / size], order=1, mode="grid-wrap")
    course = height / 0.02                              # bricks, each course half a brick on from the last
    light *= np.where((course % 1 < 0.1) | ((along / 0.05 + np.floor(course) % 2 / 2) % 1 < 0.05), 0.4, 1)
    away = np.hypot((bearing - LAMP[0]) * math.cos(math.radians(LAMP[1])), height - LAMP[1]) * 3600
    light = (900 * light ** 2 * hidden + 1.5e6 * np.exp(-(away / 9) ** 2 / 2)) * seconds
    blur = 0.45 * abs(state["focus"])
    return (gaussian_filter(light, blur) if blur else light), hidden
