#!/usr/bin/env python3
"""Which of difference.py's candidates could be something new: each one
checked, and the evidence kept.

    ./ty vet frames/M31/20261014-021118          the candidates difference.py left there
    ./ty vet frames/M31/20261014-021118 --offline   only the checks that need no internet
    ./ty vet frames/M31/20261014-021118 --json

For each candidate it records:

- in both halves of the night: the session's frames are split in two, each
  half stacked and subtracted from the reference on its own. A new star is
  in both; a satellite, an aeroplane, a cosmic ray or one bad frame is in
  one at most.
- a known asteroid there at the time (IMCCE SkyBoT, for the middle of the
  session, with each one's motion), counted only where its motion across
  the night puts it and when it is bright enough to be the candidate;
- a known variable star (the AAVSO's VSX), counted only when it is ever
  bright enough to be the candidate (ruled_out says why one is not);
- already reported: the novae and supernovae listed by the Rochester pages
  for this year and last, whose designations give their positions;
- a Gaia star at the place, which makes it a known star brightening, not a
  new one;
- the light already in the reference there.

Each figure says whether it was measured here or reported by someone else,
and each candidate gets a verdict. Only those left "unexplained" are worth a
person's eyes. Kept as vetted.json beside the candidates. The Transient
Name Server is not asked: its search needs an account (a TNS bot key).
Nothing here moves the mount or uses the camera.
"""
import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import requests
from astropy.io import fits
from astropy.time import Time
from astropy.wcs import WCS

import config
import depth
import difference
import interface
import records
import stacking
from candidates import ONE_HALF

SKYBOT_URL = "https://ssp.imcce.fr/webservices/skybot/api/conesearch.php"
VIZIER_URL = "https://vizier.cds.unistra.fr/viz-bin/asu-tsv"
HALVES_FROM = 8     # frames needed to stack and check each half of the night
ROCHESTER = ("https://www.rochesterastronomy.org/sn{year}/novae.html",
             "https://www.rochesterastronomy.org/sn{year}/index.html")
ASTEROID_WITHIN = 30.0    # arcsec: the search for a known asteroid at mid-session, and its reach when the night's span is not known
ASTEROID_NEAR = 6.0       # arcsec: the stack's centroid against SkyBoT's place, before its own error and motion
VARIABLE_WITHIN = 5.0     # arcsec, for VSX
FAINTER_BY = 1.5          # mag: a catalogued source this much fainter than the candidate, at its brightest, cannot be it
REPORTED_WITHIN = 5.0     # arcsec, for a listed nova or supernova
GAIA_WITHIN = 2.0         # arcsec: a Gaia star this close is the candidate's own star
# Gaia's places are for 2016.0. A star moving 0.1"/yr or more has moved a
# second of arc or more by now, enough to miss GAIA_WITHIN: those few are
# asked for apart, with their motion, and put where they are on the night.
FAST_MAS_YR = 100
HALF_SCORE = 3.0          # each half must show it at least this strongly
DESIGNATION = re.compile(r"J(\d{2})(\d{2})(\d{2})(\d{2})([+-])(\d{2})(\d{2})(\d{2})(\d)")


# --- what others know ------------------------------------------------------------

def separation(ra1, dec1, ra2, dec2):
    """Arcseconds between points on the sky (degrees)."""
    # The haversine form: the cosine form loses its precision at the
    # arcseconds that matter here.
    ra1, dec1, ra2, dec2 = map(np.radians, (ra1, dec1, ra2, dec2))
    h = np.sin((dec2 - dec1) / 2) ** 2 + np.cos(dec1) * np.cos(dec2) * np.sin((ra2 - ra1) / 2) ** 2
    return np.degrees(2 * np.arcsin(np.sqrt(np.clip(h, 0, 1)))) * 3600


def asteroids(ra, dec, radius_deg, jd):
    """Known asteroids and comets in a circle at a moment, from SkyBoT: rows
    of (name, ra, dec, V, motion in arcsec an hour)."""
    reply = requests.get(SKYBOT_URL, timeout=120, params={
        "-ep": f"{jd:.5f}", "-ra": f"{ra:.5f}", "-dec": f"{dec:.5f}", "-rd": f"{radius_deg:.3f}",
        "-mime": "text", "-output": "basic", "-loc": "500", "-filter": "120", "-objFilter": "111"})
    reply.raise_for_status()
    return read_skybot(reply.text)


def read_skybot(text):
    out = []
    for line in text.splitlines():
        if line.startswith("#") or "|" not in line:
            continue
        cells = [c.strip() for c in line.split("|")]
        try:
            h, m, s = (float(v) for v in cells[2].split())
            sign = -1 if cells[3].startswith("-") else 1
            d, dm, ds = (abs(float(v)) for v in cells[3].split())
            out.append({"name": cells[1], "ra": 15 * (h + m / 60 + s / 3600),
                        "dec": sign * (d + dm / 60 + ds / 3600),
                        "v": float(cells[5]) if cells[5] not in ("", "-") else None,
                        "err": float(cells[6]) if cells[6] not in ("", "-") else None,
                        "motion": round(math.hypot(float(cells[8]), float(cells[9])), 1)})
        except (ValueError, IndexError):
            continue
    return out


VIZIER_MIRRORS = (VIZIER_URL, "https://vizier.idia.ac.za/viz-bin/asu-tsv", "http://vizier.china-vo.org/viz-bin/asu-tsv",
                  "http://vizier.nao.ac.jp/viz-bin/asu-tsv", "https://vizier.cfa.harvard.edu/viz-bin/asu-tsv")
VSX_KEPT_DAYS = 30      # VSX for a field is fetched again after this long


def vsx_table(text):
    """Whether an answer is VizieR's VSX table (its Name column), even an
    empty one, rather than an empty or error page."""
    return any(line.split("\t")[0].strip() == "Name" for line in text.splitlines() if not line.startswith("#"))


def variables(ra, dec, radius_deg, get=None):
    """Known variable stars in a circle, from VSX: (name, ra, dec, type, its
    brightest magnitude when VSX gives one; None in an answer kept before it was asked).
    Kept on disk for VSX_KEPT_DAYS, with any kept circle that holds this one
    used instead; VizieR's mirror tried when Strasbourg does not answer
    (1 November 2026: VizieR down, the night's search stopped)."""
    import time

    get = get or requests.get
    store = config.DATA / "cache" / "vsx"
    text = None
    for kept in sorted(store.glob("*.tsv")) if store.exists() else []:
        try:
            cra, cdec, cradius = (float(x) for x in kept.stem.split("_")[:3])
        except ValueError:
            continue
        apart = math.hypot((ra - cra) * math.cos(math.radians(dec)), dec - cdec)
        if apart + radius_deg <= cradius and time.time() - kept.stat().st_mtime < VSX_KEPT_DAYS * 86400:
            text = kept.read_text(encoding="utf-8")
            if not vsx_table(text):
                kept.unlink()       # kept before answers were judged: asked again, never taken for "none"
                text = None
                continue
            break
    if text is None:
        failures = []
        for url in VIZIER_MIRRORS:
            try:
                reply = get(url, timeout=(10, 120), params={
                    "-source": "B/vsx/vsx", "-c": f"{ra:.5f} {dec:+.5f}", "-c.rd": f"{radius_deg:.3f}",
                    "-out": "Name,RAJ2000,DEJ2000,Type,max", "-out.max": "50000"})
                reply.raise_for_status()
                if not vsx_table(reply.text):
                    # Answered, but not VizieR's table (an empty page, an error
                    # page): never kept as "no known variables here".
                    failures.append(f"{url.split('/')[2]}: no VSX table in its answer")
                    continue
                text = reply.text
                break
            except requests.RequestException as problem:
                failures.append(f"{url.split('/')[2]}: {type(problem).__name__}")
        if text is None:
            raise interface.Refusal("REMOTE_FAILED", "The known variable stars (VSX) could not be fetched ("
                                    + "; ".join(failures) + "). Search again when VizieR answers.")
        store.mkdir(parents=True, exist_ok=True)
        (store / f"{ra:.3f}_{dec:+.3f}_{radius_deg:.2f}.tsv").write_text(text, encoding="utf-8")
    out = []
    lines = [l for l in text.splitlines() if l.strip() and not l.startswith("#")]
    for line in lines[3:]:
        cells = line.split("\t")
        try:
            brightest = None
            if len(cells) > 4:
                try:
                    brightest = float(cells[4].strip().strip("()<>:"))
                except ValueError:
                    pass
            out.append({"name": cells[0].strip(), "ra": float(cells[1]), "dec": float(cells[2]),
                        "type": cells[3].strip(), "max": brightest})
        except (ValueError, IndexError):
            continue
    return out


def reported(years):
    """Novae and supernovae listed by the Rochester pages, from the positions
    built into their designations (PNV J00425223+4101447 and the like)."""
    out = {}
    for year in years:
        answered = False
        for url in ROCHESTER:
            try:
                reply = requests.get(url.format(year=year), timeout=60)
            except requests.RequestException:
                continue
            if reply.ok:
                answered = True
                for name, ra, dec in read_designations(reply.text):
                    out[name] = (ra, dec)
        if not answered:
            # No page for that year answered: "not asked", never "none reported".
            raise interface.Refusal("REMOTE_FAILED", f"The Rochester lists for {year} could not be fetched.")
    return [{"name": n, "ra": ra, "dec": dec} for n, (ra, dec) in out.items()]


def read_designations(text):
    found = []
    for m in DESIGNATION.finditer(text):
        h, mi, s, cs, sign, d, dm, ds, dds = m.groups()
        ra = 15 * (int(h) + int(mi) / 60 + (int(s) + int(cs) / 100) / 3600)
        dec = (1 if sign == "+" else -1) * (int(d) + int(dm) / 60 + (int(ds) + int(dds) / 10) / 3600)
        found.append((m.group(0), ra, dec))
    return found


def nearest(c, rows, within):
    """The closest row to a candidate within `within` arcsec, with its distance."""
    if not rows:
        return None
    d = separation(c["ra"], c["dec"], np.array([r["ra"] for r in rows]), np.array([r["dec"] for r in rows]))
    i = int(np.argmin(d))
    return dict(rows[i], arcsec=round(float(d[i]), 1)) if d[i] <= within else None


# --- what the frames show -----------------------------------------------------------

def halves(paths, say=print):
    """Two stacks, of the first and second half of the frames, lined up on
    the first frame so they share pixels."""
    middle = len(paths) // 2
    return stacked([paths[:middle], paths[middle:]], lambda part: say(f"  a half of {len(part)} frames stacked"))


def stacked(groups, done=lambda part: None):
    """A brightness stack of each group of frames, all lined up on the first
    frame of the first group so they share pixels."""
    stacking.same_camera([p for part in groups for p in part])
    mosaic, header = stacking.load_light(groups[0][0])
    # From the frame's own header: its camera, filter and settings choose the
    # masters (with none, the camera in use and its defaults did, and a 183C
    # frame was calibrated as the 183M's).
    calibration = stacking.Calibration(float(header.get("EXPTIME", 0)), int(float(header.get("GAIN", 0))), header)
    mono = stacking.is_mono(header)
    rgb = stacking.prepare(mosaic, calibration, mono=mono)
    lum = rgb.sum(axis=2)
    reference = {"square": stacking.centre_square(lum), "stars": stacking.find_stars(lum)}
    out = []
    for part in groups:
        stack = stacking.Stack(rgb.shape)
        # One exposure and gain a stack: the frames are added as they are,
        # not scaled, so a setting changed part way would mix two levels.
        for path in stacking.one_setting(part, say=lambda line: None):
            raw, head = stacking.load_light(path)
            # Each frame its own masters (a camera reopened part way can
            # change a setting); one calibration per set, loaded once.
            frame = stacking.prepare(raw, stacking._calibration(float(head.get("EXPTIME", 0)),
                                                                int(float(head.get("GAIN", 0))),
                                                                stacking.worker_cards(head)), mono=mono)
            frame, info = stacking.register(frame, frame.sum(axis=2), stacking.find_stars(frame.sum(axis=2)),
                                            reference)
            if not stacking.lined_up(info["matched"]):
                continue            # the rough shift alone smears every star (stacking.lined_up)
            stack.add(frame)
        out.append(stack.result().sum(axis=2))
        done(part)
    return out


def each_half(record, ref, ref_wcs, paths, name, say=print):
    """The score at each candidate in each half of the night, subtracted on
    its own."""
    stacks = halves(paths, say)
    scores = []
    for image in stacks:
        image = np.where(image == 0, np.nan, image)
        wcs = depth.plate(np.nan_to_num(image), name)
        _, significance = difference.subtract(image, ref, wcs, ref_wcs)
        scores.append(significance)
    out = []
    for c in record["candidates"]:
        x, y = c["x"], c["y"]
        out.append([round(float(np.nanmax(s[max(y - 2, 0):y + 3, max(x - 2, 0):x + 3])), 1) for s in scores])
    return out


def in_reference(ref, c, radius, zeropoint):
    """The light already at the place in the reference, as a magnitude, or
    None if there is none to speak of."""
    flat = ref - difference.glow(ref)
    flux = depth.photometry(flat, np.array([[c["x"], c["y"]]], float), radius)[0]
    noise = difference.sky_noise(flat) * math.sqrt(math.pi) * radius
    return round(zeropoint - 2.5 * math.log10(flux), 2) if zeropoint and flux > 3 * noise else None


# --- the verdict ----------------------------------------------------------------------

UNEXPLAINED = "unexplained: worth a person's eyes"


def verdict(e):
    """One line on what a candidate most likely is, from its evidence. Only a
    match to something catalogued as moving, varying or already reported
    explains it. A Gaia star close by or light already in the reference are
    clues, listed with it, not explanations: a transient can sit beside a
    catalogued star, and in a crowded field 2 arcseconds is not nothing.
    Being in one half of the night only is said as it is; whether that rules
    it out is the programme's choice (patrol.py: both_halves)."""
    if e.get("asteroid"):
        return f"known asteroid {e['asteroid']['name']}"
    if e.get("reported"):
        return f"already reported: {e['reported']['name']}"
    if e.get("variable"):
        return f"known variable {e['variable']['name']} ({e['variable']['type']})"
    halves_seen = e.get("halves")
    if halves_seen is not None and min(halves_seen) < HALF_SCORE:
        return ONE_HALF
    return UNEXPLAINED


RESIDUE = "probably residue"
CLUSTER_ARCSEC = 120.0   # this close together ...
CLUSTER_N = 3            # ... this many candidates are one flaw in the subtraction, not that many novae
FAINT_SHARE = 1 / 3      # ... counting only those with at least this share of its own strength


def residue(evidence, cut):
    """Unexplained candidates that are most likely what the subtraction left,
    relabelled so they are listed but no one is woken for them: three or
    more within 2 arcminutes (novae do not come in groups; a bad patch of
    the subtraction does). The real-or-bogus score is not used here: its cut
    keeps 95% of planted stars, so one real nova in twenty would miss its
    alert, and the person wants every one (2 November 2026). `cut` is kept
    for the record. One far stronger than what is round it stands alone: on
    31 December 2026 a planted star of 52 sigma was put down to two specks
    of 5 beside it. Returns how many were relabelled."""
    def apart(a, b):
        dra = (a["ra"] - b["ra"] + 180) % 360 - 180      # across RA 0 too
        return 3600 * math.hypot(dra * math.cos(math.radians(a["dec"])), a["dec"] - b["dec"])

    def unexplained_too(o):
        # A known asteroid or variable beside it is a real source, not the
        # subtraction's flaw: only what nothing explained makes a group.
        return o["verdict"].startswith((UNEXPLAINED, RESIDUE))
    changed = 0
    for e in evidence:
        if e["verdict"] != UNEXPLAINED:
            continue
        group = 1 + sum(1 for o in evidence if o is not e and unexplained_too(o) and apart(e, o) <= CLUSTER_ARCSEC
                        and (o.get("score") or 0) >= FAINT_SHARE * (e.get("score") or 0))
        if group >= CLUSTER_N:
            e["verdict"] = f"{RESIDUE}: one of {group} within 2 arcminutes, a flaw in the subtraction"
            changed += 1
    return changed


def clues(e):
    """What does not explain a candidate but bears on it."""
    out = []
    if e.get("gaia"):
        out.append(f"Gaia star G {e['gaia']['g']:.1f} {e['gaia']['arcsec']}\" away: a star brightening, "
                   "or a transient beside it")
    if e.get("in_reference") is not None:
        out.append(f"light already there in the reference (G {e['in_reference']}): a brightening?")
    if e.get("halves") is None:
        out.append("the halves of the night were not checked")
    out += [r["why"] for r in e.get("ruled_out", [])]
    return out


def moved(checks):
    """Gaia's stars for the match: its 2016 places, and the fast movers
    where they are on the night (when they could be asked)."""
    if checks.get("gaia") is None:
        return None
    return checks["gaia"] + (checks.get("gaia_moving") or [])


def ruled_out(c, key, m, span_hours=None):
    """Why a catalogued neighbour cannot be the candidate, or None when it
    can. Nearness alone is not enough (Audit 7, 20 November 2026; on 4
    November M33's G~18.2 candidate was closed as 2019 NV51, V 21):
    - an asteroid is where its motion puts it: within its place's error and
      half the distance it moves across the night of mid-session (the stack
      is a streak whose middle is there), and no fainter than the candidate
      by FAINTER_BY;
    - a variable is no fainter at its brightest than the candidate by
      FAINTER_BY: M31 and M33 hold thousands of faint catalogued variables,
      and a nova on top of one is still a nova."""
    mag = c.get("mag")
    if key == "asteroid":
        if span_hours is None:
            reach = ASTEROID_WITHIN
        else:
            reach = ASTEROID_NEAR + (m.get("err") or 0) + 0.5 * (m.get("motion") or 0) * span_hours
        if m["arcsec"] > reach:
            return (f"known asteroid {m['name']} {m['arcsec']}\" away at mid-session, beyond the {reach:.0f}\" "
                    "its place and motion across the night allow: not it")
        if mag is not None and m.get("v") is not None and m["v"] > mag + FAINTER_BY:
            return (f"known asteroid {m['name']} {m['arcsec']}\" away is V {m['v']:.1f}, too faint to be a "
                    f"G~{mag:.1f} source: not it")
    if key == "variable" and mag is not None and m.get("max") is not None and m["max"] > mag + FAINTER_BY:
        return (f"known variable {m['name']} ({m['type']}) {m['arcsec']}\" away is never brighter than "
                f"{m['max']:.1f}, too faint to be a G~{mag:.1f} source: a new source on top of it, or "
                "it brightening far past its known range")
    return None


def vet(record, checks, half_scores=None, ref=None, zeropoint=None, radius=4.0, span_hours=None):
    """The evidence and verdict for every candidate. `checks` holds what was
    fetched: asteroids, variables, reported, gaia (lists of rows).
    `span_hours`: from the night's first frame to its last, for how far an
    asteroid moves (None: unknown, and the old reach is used)."""
    out = []
    for n, c in enumerate(record["candidates"]):
        e = {"x": c["x"], "y": c["y"], "ra": c.get("ra"), "dec": c.get("dec"), "score": c["score"],
             "as_strong_fading": c.get("as_strong_fading"), "mag": c.get("mag"),
             "local_score": c.get("local_score")}
        kinds = {"score": "measured", "mag": "measured"}
        if c.get("ra") is not None:
            for key, rows, within in (("asteroid", checks.get("asteroids"), ASTEROID_WITHIN),
                                      ("variable", checks.get("variables"), VARIABLE_WITHIN),
                                      ("reported", checks.get("reported"), REPORTED_WITHIN),
                                      ("gaia", moved(checks), GAIA_WITHIN)):
                if rows is None:
                    kinds[key] = "not known"
                    continue
                e[key] = nearest(c, rows, within)
                kinds[key] = "reported"
                why = e[key] and key in ("asteroid", "variable") and ruled_out(c, key, e[key], span_hours)
                if why:
                    e.setdefault("ruled_out", []).append(dict(e[key], kind=key, why=why))
                    e[key] = None
        if half_scores is not None:
            e["halves"] = half_scores[n]
            kinds["halves"] = "measured"
        if ref is not None:
            e["in_reference"] = in_reference(ref, c, radius, zeropoint)
            kinds["in_reference"] = "measured"
        e["kinds"] = kinds
        e["verdict"] = verdict(e)
        e["clues"] = clues(e)
        out.append(e)
    return out


def fast_movers(ra, dec, radius, jd, get=None):
    """Gaia DR3 stars in the circle moving FAST_MAS_YR or more, as gaia rows
    ({"ra", "dec", "g"}) at their places on `jd`, carried from 2016.0 by
    their proper motion (ESA's archive)."""
    get = get or requests.get
    reply = get(depth.ESA_TAP, timeout=(10, 60), params={
        "REQUEST": "doQuery", "LANG": "ADQL", "FORMAT": "csv",
        "QUERY": ("SELECT ra, dec, phot_g_mean_mag, pmra, pmdec FROM gaiadr3.gaia_source WHERE "
                  f"1=CONTAINS(POINT('ICRS',ra,dec),CIRCLE('ICRS',{ra:.5f},{dec:+.5f},{radius:.3f})) "
                  f"AND pm >= {FAST_MAS_YR}")})
    reply.raise_for_status()
    years = (jd - 2457389.0) / 365.25          # from Gaia DR3's epoch, 2016.0 (JD 2457389.0)
    out = []
    for line in reply.text.strip().splitlines()[1:]:
        try:
            a, d, g, pmra, pmdec = (float(x) for x in line.split(","))
        except ValueError:
            continue
        # pmra is already times cos(dec): in RA it is divided back out.
        a += pmra * years / 3.6e6 / max(np.cos(np.radians(d)), 1e-6)
        d += pmdec * years / 3.6e6
        out.append({"ra": float(a), "dec": float(d), "g": g, "moved": True})
    return out


def classify(evidence, session, ref, fwhm):
    """Each candidate's real-bogus score (not a calibrated probability), from realbogus.py's model
    if one has been trained, as advice in its evidence and clues: a low one
    is said, never acted on: a real nova below the cut must still be
    alerted. Returns the model's cut, or None."""
    import realbogus
    kept = realbogus.load()
    if kept is None or not evidence or not (session / "difference.fits").exists():
        return None
    significance = fits.getdata(session / "difference.fits").astype(float)
    cut = kept["model"]["cut"]
    old = realbogus.stale(kept)
    for e, p in zip(evidence, realbogus.score_candidates(evidence, significance, ref, fwhm, kept)):
        e["real_bogus"] = p
        e["kinds"]["real_bogus"] = "inferred"
        if p is not None and old:
            e.setdefault("clues", []).append(f"the real-or-bogus score is from an older model: {old}")
        if p is not None and p < cut:
            e.setdefault("clues", []).append(
                f"the real-or-bogus classifier scores it {p:.2f} (a score, not a probability), below {cut:.2f} "
                f"(where it keeps 95% of planted "
                f"stars): most like what the subtraction leaves behind")
    return cut


def run(args, say=print):
    import restack
    session = restack.find_session(args.session)
    found = session / "candidates.json"
    if not found.exists():
        raise interface.Refusal("NO_SESSION", f"No candidates in {session}: run difference.py on it first.")
    record = json.loads(found.read_text(encoding="utf-8"))
    name = record.get("object") or session.parent.name
    ref_path = Path(record["reference"])
    for needed in (ref_path, session / "difference.fits"):
        if not needed.exists():
            raise interface.Refusal("NO_SESSION", f"{needed.name}, which the search of {session.name} was made with, is no longer kept: "
                                                  "run difference.py on it again.")
    ref = depth.brightness(fits.getdata(ref_path))
    ref = np.where(ref == 0, np.median(ref[ref != 0]), ref).astype(np.float32)
    ref_wcs = WCS(fits.getheader(session / "difference.fits"))
    kept_ref = depth.record_path(ref_path)
    zeropoint = json.loads(kept_ref.read_text(encoding="utf-8"))["zeropoint"] if kept_ref.exists() else None
    say(f"{len(record['candidates'])} candidates in {session}")
    checks, span_hours = {}, None
    if record["candidates"] and not args.offline:
        ra = np.array([c["ra"] for c in record["candidates"]])
        dec = np.array([c["dec"] for c in record["candidates"]])
        centre_ra, centre_dec = float(np.median(ra)), float(np.median(dec))
        reach = float(separation(centre_ra, centre_dec, ra, dec).max()) / 3600 + 0.02
        stamps = [stacking.load_light(p)[1].get("DATE-OBS") for p in sorted(session.glob("light-*.fits"))[::50]]
        stamps = [s for s in stamps if s]
        jd = float(np.mean([Time(s).jd for s in stamps])) if stamps else Time.now().jd
        ends = sorted(session.glob("light-*.fits"))
        ends = [stacking.load_light(p)[1].get("DATE-OBS") for p in (ends[:1] + ends[-1:])]
        span_hours = (Time(ends[-1]).jd - Time(ends[0]).jd) * 24 if all(ends) and ends else None
        year = Time(jd, format="jd").datetime.year
        for key, fetch in (("asteroids", lambda: asteroids(centre_ra, centre_dec, reach, jd)),
                           ("variables", lambda: variables(centre_ra, centre_dec, reach)),
                           ("reported", lambda: reported((year - 1, year))),
                           ("gaia", lambda: [{"ra": a, "dec": d, "g": g}
                                             for a, d, g, *_ in depth.gaia(centre_ra, centre_dec, reach)]),
                           ("gaia_moving", lambda: fast_movers(centre_ra, centre_dec, reach, jd))):
            try:
                checks[key] = fetch()
                say(f"  {key}: {len(checks[key])} in the field")
            except requests.RequestException as error:
                say(f"  {key}: not asked ({error.__class__.__name__})")
            except interface.Refusal as refused:
                # A catalogue down is that check not made, said in the record
                # ("asked"), never the night's candidates kept from the person.
                say(f"  {key}: not asked ({refused.message})")
    half_scores = None
    if record["candidates"] and not args.no_halves:
        paths = restack_frames(session)
        if len(paths) >= HALVES_FROM:
            say(f"stacking each half of {len(paths)} frames")
            half_scores = each_half(record, ref, ref_wcs, paths, name, say)
    evidence = vet(record, checks, half_scores, ref, zeropoint, radius=max(record.get("fwhm_px", 4.0), 2.0),
                   span_hours=span_hours)
    cut = classify(evidence, session, ref, record.get("fwhm_px", 4.8))
    residue(evidence, cut)
    left = [e for e in evidence if e["verdict"] == UNEXPLAINED]
    summary = {"session": str(session), "candidates": evidence, "unexplained": len(left),
               "asked": sorted(checks), "halves_checked": half_scores is not None,
               "band": record.get("band"), "real_bogus_cut": cut}
    records.write(session / "vetted.json", summary, schema="vet", stamp=True)
    counts = {}
    for e in evidence:
        key = e["verdict"].split(":")[0].split(" (")[0]
        counts[key] = counts.get(key, 0) + 1
    for key, n in sorted(counts.items(), key=lambda kv: -kv[1]):
        say(f"  {n:4d}  {key}")
    for e in left:
        say(f"  UNEXPLAINED {e['score']:5.1f} sigma  RA {e['ra']:.5f} Dec {e['dec']:+.5f}"
            + (f"  G~{e['mag']:.1f}" if e.get("mag") else "") + f"  halves {e.get('halves')}"
            + "".join(f"\n      clue: {c}" for c in e["clues"]))
    say(f"kept as {session / 'vetted.json'}")
    return summary


def restack_frames(session):
    """The frames the quality pass kept, in the order they were taken."""
    log = session / "restack.json"
    if log.exists():
        kept = json.loads(log.read_text(encoding="utf-8")).get("kept", [])
        return stacking.on_target([session / n for n in sorted(Path(k).name for k in kept) if (session / n).exists()],
                                  lambda line: None)
    return stacking.on_target(sorted(session.glob("light-*.fits")), lambda line: None)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("session", help="the session difference.py was run on: an object or a session folder")
    ap.add_argument("--offline", action="store_true", help="ask no catalogue on the internet")
    ap.add_argument("--no-halves", action="store_true", help="do not stack and check each half of the night")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("vet", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
