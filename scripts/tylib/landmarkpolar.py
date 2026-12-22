"""The polar axis from fixed landmarks: the fit, and its simulation.

    python3 -m tylib.landmarkpolar                 the standard trials (docs/landmark-polar-plan.md)
    python3 -m tylib.landmarkpolar --landmarks "42.9,13.1 120,8 250,10"   a given set of bearings,heights

The mount points along R . v(HA + dRA, Dec + dDec), turned off its axis by a
cone error: R tilts the polar axis by dAlt (about east) and dAz (about up);
dRA and dDec are where home was set; cone is the tube's angle off square
with the Dec axis. Each landmark's axis readings give two equations, so at
least three landmarks for five terms. Nothing here touches the telescope or
imports the rest of the program. Seeded: the same trials give the same table.
"""
import argparse

import numpy as np
from scipy.optimize import least_squares

LATITUDE = 55.07          # the owner's site, near enough for geometry
TERMS = ("polar_alt", "polar_az", "ra_zero", "dec_zero", "cone")


def _vec(ha, dec):
    h, d = np.radians(ha), np.radians(dec)
    return np.array([np.cos(d) * np.cos(h), np.cos(d) * np.sin(h), np.sin(d)])


def _local(v, lat):
    """Pole-and-meridian axes to (up, north, east), as polaralign.to_altaz."""
    L = np.radians(lat)
    return np.array([v[2] * np.sin(L) + v[0] * np.cos(L), v[2] * np.cos(L) - v[0] * np.sin(L), -v[1]])


def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    x, y, z = axis
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])


def aim(p, ha, dec, lat=LATITUDE):
    """Unit vector (up, north, east) the tube points along for axis readings
    (hour angle, Dec) and the five terms p (degrees)."""
    v = _vec(ha + p[2], dec + p[3])
    # cone: the tube turned off square with the Dec axis, towards it
    if p[4]:
        dec_axis = np.array([-np.sin(np.radians(ha + p[2])), np.cos(np.radians(ha + p[2])), 0.0])
        turn = np.cross(dec_axis, v)
        v = _rot(turn / np.linalg.norm(turn), p[4]) @ v
    return _rot([0, 0, 1], p[0]) @ (_rot([1, 0, 0], p[1]) @ _local(v, lat))


def direction(bearing, height):
    a, z = np.radians(height), np.radians(bearing)
    return np.array([np.sin(a), np.cos(a) * np.cos(z), np.cos(a) * np.sin(z)])


def readings_for(p, bearing, height, lat=LATITUDE):
    """The axis readings that point at a landmark for terms p."""
    t = direction(bearing, height)
    start = [bearing - 90 - 180, 30.0]
    return least_squares(lambda q: aim(p, q[0], q[1], lat) - t, start).x


def fit(observed, lat=LATITUDE, terms=5, robust=False):
    """The terms from [(readings (ha, dec), true (bearing, height))]. With
    robust, a wrong identification is played down (soft L1)."""
    def misfit(p):
        full = np.concatenate([p, np.zeros(5 - terms)])
        return np.concatenate([aim(full, *q, lat) - direction(*t) for q, t in observed])
    r = least_squares(misfit, np.zeros(terms), loss="soft_l1" if robust else "linear", f_scale=np.radians(0.05))
    return np.concatenate([r.x, np.zeros(5 - terms)])


def solve(observed, lat=LATITUDE, terms=5, robust=True, reject_arcmin=6.0, trust_arcmin=5.0):
    """The fit with its own report: each landmark's residual (arcmin), the
    terms' 1-sigma uncertainty (arcmin) from the fit's scatter, whether the
    solver converged and whether the geometry holds the polar terms (their
    uncertainty under trust_arcmin). A landmark left more than reject_arcmin,
    or three times the middle residual, off after a robust fit is named and the
    fit run again without it."""
    def misfit(p, obs):
        full = np.concatenate([p, np.zeros(5 - terms)])
        return np.concatenate([aim(full, *q, lat) - direction(*t) for q, t in obs])
    use = list(range(len(observed)))
    dropped = []
    while True:
        obs = [observed[k] for k in use]
        r = least_squares(lambda p: misfit(p, obs), np.zeros(terms), loss="soft_l1" if robust else "linear",
                          f_scale=np.radians(0.05))
        res = r.fun.reshape(-1, 3)
        each = np.degrees(np.linalg.norm(res, axis=1)) * 60
        worst = int(np.argmax(each))
        limit = max(reject_arcmin, 3 * float(np.median(each)))
        if robust and each[worst] > limit and len(use) > terms // 2 + 2:
            dropped.append(use.pop(worst))
            continue
        break
    dof = max(1, res.size - terms)
    sigma2 = float((r.fun ** 2).sum()) / dof
    try:
        cov = np.linalg.inv(r.jac.T @ r.jac) * sigma2
        unc = np.sqrt(np.abs(np.diag(cov))) * 60          # the terms are in degrees
    except np.linalg.LinAlgError:
        unc = np.full(terms, np.inf)
    return {"terms": dict(zip(TERMS, np.concatenate([r.x, np.zeros(5 - terms)]).round(4).tolist())),
            "uncertainty_arcmin": dict(zip(TERMS, unc.round(2).tolist())),
            "residual_arcmin": {use[k]: round(float(e), 2) for k, e in enumerate(each)},
            "dropped": dropped, "converged": bool(r.success),
            "trustworthy": bool(r.success and max(unc[:2]) < trust_arcmin)}


def trial(landmarks, true, rng, noise=1.0, slack=0.0, shift_cm=0.0, distance_m=None, wrong=0, ref=0.0,
          terms=5, robust=False):
    """One made-up measurement and fit; returns the polar error (alt, az) in arcminutes.
    noise: arcmin on each reading; slack: arcmin of Dec left after a one-way approach
    (one sign for every landmark, random size); shift_cm: tripod off its spot, sideways;
    distance_m: each landmark's distance (parallax); wrong: landmarks taken for the
    wrong thing (off by 0.5-2 deg); ref: arcmin of error in the kept true directions."""
    obs = []
    shift = rng.normal(0, shift_cm / 100, 3) if shift_cm else np.zeros(3)
    shift[0] = 0.0
    bad = set(rng.choice(len(landmarks), size=wrong, replace=False)) if wrong else set()
    lag = rng.uniform(0, slack / 60)            # the part of the slack every look shares
    for k, (b, h) in enumerate(landmarks):
        seen_b, seen_h = b, h
        if distance_m:
            d = distance_m[k] if hasattr(distance_m, "__len__") else distance_m
            v = direction(b, h) * d - shift
            v /= np.linalg.norm(v)
            seen_h = np.degrees(np.arcsin(v[0]))
            seen_b = np.degrees(np.arctan2(v[2], v[1]))
        if k in bad:
            seen_b += rng.choice([-1, 1]) * rng.uniform(0.5, 2)
        own = rng.uniform(-slack / 120, slack / 120, 2)  # and each look's own, both axes, half as big
        q = readings_for(true, seen_b, seen_h) + rng.normal(0, noise / 60, 2) + np.array([0, lag]) + own
        kept = (b + rng.normal(0, ref / 60), h + rng.normal(0, ref / 60))
        obs.append((q, kept))
    out = solve(obs, terms=terms, robust=robust)
    p = np.array([out["terms"][t] for t in TERMS])
    return (p - true)[:2] * 60, out["trustworthy"]


def rms(landmarks, n=200, seed=1, **kw):
    """(rms alt, rms az, 95th percentile of the total, share the fit itself called untrustworthy)."""
    rng = np.random.default_rng(seed)
    true = np.array([0.6, -0.8, 0.3, -0.2, kw.pop("cone", 0.0)])
    runs = [trial(landmarks, true, rng, **kw) for _ in range(n)]
    errs = np.array([e for e, _ in runs])
    total = np.hypot(errs[:, 0], errs[:, 1])
    return (*np.sqrt((errs ** 2).mean(axis=0)), float(np.percentile(total, 95)),
            sum(1 for _, ok in runs if not ok) / n)


SPREAD5 = [(10, 5), (60, 12), (100, 8), (180, 6), (260, 10)]
SPREAD3 = [(30, 10), (120, 15), (250, 8)]
BUNCHED5 = [(42, 13), (48, 15), (55, 11), (60, 12), (64, 14)]


def table(sets=None):
    sets = sets or {"5 spread": SPREAD5, "3 spread": SPREAD3, "5 bunched 42-64 deg": BUNCHED5}
    cases = [
        ("1' noise, 4 terms, no cone", dict(terms=4)),
        ("1' noise, cone 0.2 deg not fitted", dict(terms=4, cone=0.2)),
        ("1' noise, cone 0.2 deg fitted", dict(cone=0.2)),
        ("3' noise, slack up to 3' one way", dict(noise=3.0, slack=3.0)),
        ("3' noise, slack up to 9' one way", dict(noise=3.0, slack=9.0)),
        ("+ tripod 3 cm, landmarks 300-2000 m", dict(noise=3.0, slack=3.0, shift_cm=3,
                                                    distance_m=[300, 2000, 800, 500, 1200])),
        ("+ tripod 3 cm, landmarks 20-60 m", dict(noise=3.0, slack=3.0, shift_cm=3, distance_m=[20, 60, 25, 40, 30])),
        ("+ reference 3' off", dict(noise=3.0, slack=3.0, ref=3.0)),
        ("+ one wrong identification", dict(noise=3.0, slack=3.0, wrong=1)),
        ("+ one wrong, robust fit", dict(noise=3.0, slack=3.0, wrong=1, robust=True)),
        ("two more landmarks (150/20, 330/7), one wrong, robust fit", dict(noise=3.0, slack=3.0, wrong=1, robust=True, seven=True)),
    ]
    print("rms error of the fitted polar axis, arcminutes (altitude / azimuth); 95th percentile of the total; "
          "share of trials the robust fit itself flagged untrustworthy. 200 seeded trials")
    print("| case | " + " | ".join(sets) + " |")
    print("|---|" + "---|" * len(sets))
    for name, kw in cases:
        cells = []
        for marks in sets.values():
            if kw.get("seven"):
                marks = marks + [(150, 20), (330, 7)]
            if kw.get("terms", 5) == 5 and len(marks) < 3:
                cells.append("too few")
                continue
            a, z, p95, bad = rms(marks, **{k: v for k, v in kw.items() if k != "seven"})
            cells.append(f"{a:.1f} / {z:.1f}, 95%: {p95:.0f}, untrusted {bad:.0%}")
        print(f"| {name} | " + " | ".join(cells) + " |")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--landmarks", help='bearing,height pairs separated by spaces, e.g. "42.9,13.1 120,8"')
    args = ap.parse_args()
    sets = None
    if args.landmarks:
        sets = {"given": [tuple(float(x) for x in p.split(",")) for p in args.landmarks.split()]}
    table(sets)


if __name__ == "__main__":
    main()
