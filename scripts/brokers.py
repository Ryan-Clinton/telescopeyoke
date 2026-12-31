#!/usr/bin/env python3
"""Public alerts worth a look from here tonight: new transients the surveys
have seen, bright enough for this rig, and up in the dark.

    ./ty brokers                      the last 5 days' new transients, brighter than 17.5
    ./ty brokers --days 10 --brighter 18 --json
    ./ty brokers --demo               the example site, for trying it out
    ./ty brokers --unreported         the last 30 days' bright ones nobody has reported, up here or not
    ./ty brokers --follow ZTF26acaznbf --plan     what following one would do; moves nothing
    ./ty brokers --follow ZTF26acaznbf            point at it, image it, and measure it
    ./ty brokers --follow "AT 2026alft"           the same for one of the evening's new transients (TNS name)
    ./ty brokers --coverage "SN 2026aaiv"         who has measured it already, and the gaps
    ./ty brokers --watch                          through a night: each bright new transient as it becomes public

The Zwicky Transient Facility photographs the northern sky every few
nights and publishes an alert for every change; brokers sort the alerts.
This asks ALeRCE (alerce.online), whose stamp classifier labels each new
object from its first pictures, for the objects first seen in the last
few days that it calls a supernova, and keeps those that are:

  - bright enough: its last measured magnitude in either filter at or
    brighter than --brighter (this rig reaches about G 17.8 in a night's
    stack of M31; a single field in an hour, about the same);
  - up here in the dark tonight: above the horizon limits and the
    measured skyline, with the Sun below -18° (or the darkest the night
    gets), for at least MIN_MINUTES;
  - not already on the Rochester lists of novae and supernovae, by
    position (within REPORTED_WITHIN arcseconds);
  - real by ZTF's deep-learning real-or-bogus score (drb) on its best
    detection, at least REAL: the stamp classifier calls some ghosts by
    bright stars a supernova.

With --unreported it looks back further (30 days unless --days says
otherwise), keeps those up here or not, and lists only the ones on
neither Rochester list: the search for something the surveys saw and
nobody wrote up. Such a one is rare, and still has to be looked for on
the Transient Name Server by hand: the Rochester lists leave out most
transients nobody has classified yet, which the Server has: with a TNS bot
key (TNS_KEY_FILE) the Server is asked too, and one it has is reported.

Each comes with its brightest altitude tonight and when, whether it is
brightening, how sure the classifier is, and the links to look it up. The
Transient Name Server is asked by its interface for programs when a bot
key is kept (TNS_KEY_FILE); without one, a person checks there before
calling anything new. ZTF's own teams report
most of what it finds, so an alert nobody has reported is rare; the use
of this is mostly to find something real to point at.

The evening's new transients of any kind come from the Transient Name Server's lists (feeds.transients),
and three commands work on them (docs/discovery.md, "Target of Opportunity (ToO) observations"):

--watch runs beside a night as a job: each new one up here is said once, and URGENT when it is what the owner's
standing rule interrupts a night for (urgent(); docs/charter.md). Each line wakes the agent, which does the
interrupting (schedule.py defer); nothing here does.

--coverage says who has measured one already, from Astro-COLIBRI, and the longest gaps.

--follow points at one, images it and measures it; running it is the yes. It keeps the object's place under its name
(cache/transients.json, so mount.py and shoot.py know it), then runs the patrol on it, with every
check the patrol makes (the motion lock first; the sky, the darkness, the
focus): a GoTo, the frames, the stack and its depth. Its first night
becomes its field's reference, so a second visit is subtracted from the
first. The place is then measured in this run's own stack (forced.py), with its band and time. A
running step is deferred first. Unfiltered against the discovery's own filter, and on a galaxy's light where it sits on
one: a rough figure; photometry.py gives the one to report. Without --follow nothing here moves the mount or
uses the camera.
"""
import argparse
import csv
import datetime
import json
import math
import os
import re
import time
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import requests
from astropy.time import Time

import config
import filepaths
import interface
import jobs
import records

ALERCE = "https://api.alerce.online/ztf/v1/objects"
# Lasair's Sherlock (lasair-ztf.lsst.ac.uk): what each ZTF object sits on,
# from its own catalogue matching: a galaxy (with the galaxy and its
# distance), a star, a nucleus. Asked only with a Lasair token, kept in
# LASAIR_TOKEN_FILE or TY_LASAIR_TOKEN.
SHERLOCK = "https://lasair-ztf.lsst.ac.uk/api/sherlock/object/"
LASAIR_OBJECT = "https://lasair-ztf.lsst.ac.uk/objects/{oid}/"
LASAIR_TOKEN_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/lasair-token"))
EXPLORER = "https://alerce.online/object/{oid}"
TNS_SEARCH = "https://www.wis-tns.org/search?ra={ra:.5f}&decl={dec:.5f}&radius=5&coords_unit=arcsec"
# The Transient Name Server, asked by its interface for programs with a bot
# key (~/.config/telescopeyoke/tns-key, and the bot's number and name in
# tns-bot.json beside it; TY_TNS_KEY overrides): what it has within
# REPORTED_WITHIN of a place. Without a key it is not asked.
TNS_API = "https://www.wis-tns.org/api/get/search"
TNS_KEY_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/tns-key"))
TNS_BOT_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/tns-bot.json"))
MOST = 200               # objects asked for: the classifier's surest first
SURE = 0.5               # the classifier's probability at least this
MIN_MINUTES = 30         # up in the dark for at least this long tonight
MONTH = 30.0             # days looked back with --unreported
MOST_MONTH = 1000        # objects asked for with --unreported
REPORTED_WITHIN = 5.0    # arcseconds from a reported nova or supernova
PAUSE = 0.2              # seconds between questions to the broker
COLIBRI = "https://astro-colibri.science/lightcurve"
COLIBRI_UID_FILE = Path(os.path.expanduser("~/.config/telescopeyoke/astrocolibri-uid"))
WATCH_S = 1800           # the Server's changes come out on the hour
TNS_OBJECT = "https://www.wis-tns.org/api/get/object"
URGENT_DAYS = 2          # found within this long: the owner's rule, 22 December 2026
BELOW = 0.5              # an empty picture counts when it reached this much deeper than the discovery
UNFILTERED = "unfiltered, approximately Gaia G"
YOUNG_DAYS = 5           # a picture this recent with nothing there: it went off since
RUN_LONG = datetime.timedelta(hours=12)      # no run of ours is longer
PICTURE_DAYS = 14        # a picture of ours older than this says little about when a transient began
REAL = 0.5               # ZTF's deep real-or-bogus score at least this on some detection
BANDS = {1: "g", 2: "r", 3: "i"}


def new_objects(days, now=None, get=requests.get, most=MOST):
    """ALeRCE's objects first seen in the last `days` that its stamp
    classifier calls a supernova, surest first."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    since = Time(now).mjd - days
    out, page = [], 1
    while len(out) < most:
        reply = get(ALERCE + "/", timeout=120, params={
            "classifier": "stamp_classifier", "class": "SN", "firstmjd": f"{since:.3f}",
            "probability": SURE, "page_size": min(100, most), "page": page,
            "order_by": "probability", "order_mode": "DESC"})
        reply.raise_for_status()
        items = reply.json().get("items") or []
        out += [i for i in items if i.get("firstmjd", 0) >= since]
        if len(items) < min(100, most):
            break
        page += 1
    return out[:most]


def brightness(oid, get=requests.get):
    """(the brightest last magnitude, its filter, whether it is brightening)
    from the object's statistics in each filter."""
    reply = get(f"{ALERCE}/{oid}/magstats", timeout=60)
    reply.raise_for_status()
    rows = [r for r in reply.json() if r.get("maglast") is not None]
    if not rows:
        return None, None, None
    best = min(rows, key=lambda r: r["maglast"])
    rising = best.get("magfirst") is not None and best["maglast"] < best["magfirst"] - 0.1
    return round(float(best["maglast"]), 2), BANDS.get(best.get("fid"), "?"), bool(rising)


def realness(oid, get=requests.get):
    """ZTF's real-or-bogus score on the object's best detection: the deep
    one (drb) where there is one, else the older rb; None if neither."""
    reply = get(f"{ALERCE}/{oid}/detections", timeout=60)
    reply.raise_for_status()
    scores = [d.get("drb") if d.get("drb") is not None else d.get("rb") for d in reply.json()]
    scores = [float(x) for x in scores if x is not None]
    return max(scores) if scores else None


def up_tonight(night, ra, dec, least=MIN_MINUTES):
    """For each place, (highest altitude, its time, minutes usable) tonight,
    or None where it is not up in the dark long enough."""
    from sky import STEP_MIN
    alt, az = night.altaz_fixed(ra, dec)
    out = []
    for a, z in zip(alt, az):
        usable = night.dark & night.future & (a >= night.horizon(z, night.min_alt))
        minutes = int(usable.sum()) * STEP_MIN
        if minutes < least:
            out.append(None)
            continue
        i = int(np.argmax(np.where(usable, a, -99)))
        out.append((round(float(a[i]), 1), night.local(i), minutes))
    return out


def tns_settings():
    """(key, bot number, bot name), or None without a key."""
    key = os.environ.get("TY_TNS_KEY")
    try:
        key = key or TNS_KEY_FILE.read_text(encoding="utf-8").strip()
        bot = json.loads(TNS_BOT_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return (key, bot["bot_id"], bot["bot_name"]) if key else None


# Patrol frames (16 s, gain 1500) fill the wells on a star of about 11.8 (Tabby's, a sharp night); at
# gain 400 the same star has 1.4 mag of room (programmes/tabby.toml), here less 0.7 kept in hand.
PATROL_FULL = 12.5
ROOM_AT_16S = 11.1


def tns_marker(bot_id, bot_name):
    """How the Server wants a bot to name itself."""
    return "tns_marker" + json.dumps({"tns_id": bot_id, "type": "bot", "name": bot_name}, separators=(",", ":"))


def tns_near(ra, dec, post=requests.post, settings=None, within=REPORTED_WITHIN):
    """What the Transient Name Server has within `within` arcseconds: its
    names ("SN 2026aexm", "AT 2026xyz"), [] for nothing, or None when it
    is not asked (no key) or does not answer."""
    settings = settings or tns_settings()
    if not settings:
        return None
    key, bot_id, bot_name = settings
    try:
        reply = post(TNS_API, headers={"User-Agent": tns_marker(bot_id, bot_name)}, timeout=60,
                     data={"api_key": key, "data": json.dumps({"ra": f"{ra:.5f}", "dec": f"{dec:.5f}",
                                                               "radius": f"{within:g}", "units": "arcsec"})})
        reply.raise_for_status()
        rows = reply.json().get("data") or []
    except (requests.RequestException, ValueError):
        return None
    return [f"{r.get('prefix') or 'AT'} {r['objname']}" for r in rows if r.get("objname")]


def reported_near(ra, dec, rows, within=REPORTED_WITHIN):
    """The name of a reported nova or supernova at the place, or None."""
    import vet
    for r in rows:
        if vet.separation(ra, dec, r["ra"], r["dec"]) <= within:
            return r["name"]
    return None


def transients_file():
    return filepaths.TRANSIENTS


def told_file():
    return config.DATA / "cache" / "transients-told.json"


def keep_target(oid, ra, dec, note):
    """The object's place under its name, for mount.py and shoot.py."""
    path = transients_file()
    kept = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    kept[oid] = {"ra": round(float(ra), 6), "dec": round(float(dec), 6), **note}
    path.parent.mkdir(parents=True, exist_ok=True)
    records.write(path, kept)


def reported_as(name, now=None):
    """One of tonight's bright new transients by its Transient Name Server name
    ("AT 2026alft"), as follow() wants it: place, magnitude, day found."""
    import feeds
    wanted = name.replace(" ", "").lower()
    for r in feeds.transients(now or datetime.datetime.now(datetime.timezone.utc)):
        if r["id"].replace(" ", "").lower() == wanted:
            return r
    raise interface.Refusal("TARGET_UNKNOWN", f"{name} is not among the Transient Name Server's bright reports of the "
                                              f"last {feeds.TRANSIENT_DAYS} days.")


def when_taken(session_dir):
    """{begun, middle, ended} of a run's kept frames, UTC to the second, or None: each frame's
    `taken` is the end of its exposure."""
    try:
        exposure = float(json.loads((session_dir / "session.json").read_text(encoding="utf-8"))["exposure"])
        frames = json.loads((session_dir / "frames.json").read_text(encoding="utf-8"))
    except (OSError, ValueError, KeyError):
        return None
    ends = [f["taken"] for f in frames if f.get("accepted") and isinstance(f.get("taken"), (int, float))]
    if not ends:
        return None
    return {k: datetime.datetime.fromtimestamp(t, datetime.timezone.utc).isoformat(timespec="seconds") for k, t in
            (("begun", min(ends) - exposure), ("middle", sum(ends) / len(ends) - exposure / 2), ("ended", max(ends)))}


def follow(oid, minutes, plan=False, dry_run=False, say=print, get=requests.get, patrol_run=None, measure=None):
    """Point at one of the broker's objects, image it through the patrol, and
    measure it there. `patrol_run` and `measure` stand in for the patrol
    and forced photometry."""
    import argparse as _argparse
    import forced
    import patrol
    import stacking
    if re.match(r"(AT|SN)\s*\d{4}|T\s*CrB$", oid, re.I):
        found = reported_as(oid)
        if found["mag"] < PATROL_FULL:
            # Kept, so that shoot.py knows its name; the patrol's own frames would fill the wells.
            keep_target(found["id"], found["ra"], found["dec"], {"kept_by": "brokers.py --follow", "mag": found["mag"]})
            seconds = 16 * 10 ** ((found["mag"] - ROOM_AT_16S) / 2.5)
            raise interface.Refusal("INVALID_REQUEST", f"{found['id']} was {found['mag']:g}: the patrol's frames would "
                                    f"saturate on it. ./ty shoot \"{found['id']}\" --gain 400 --exposure "
                                    f"{float(f'{seconds:.2g}'):g} --minutes {minutes:g} (docs/discovery/design.md, "
                                    f"\"What is worth dropping everything for\").")
        oid, o, mag = found["id"], {"meanra": found["ra"], "meandec": found["dec"]}, found["mag"]
        ztf = {"mag": mag, "band": "TNS report", "brightening": None, "last_seen": found["discovered"]}
    else:
        reply = get(f"{ALERCE}/{oid}", timeout=60)
        reply.raise_for_status()
        o = reply.json()
        if not o or o.get("meanra") is None:
            raise interface.Refusal("TARGET_UNKNOWN", f"ALeRCE has no object {oid}.")
        mag, band, rising = brightness(oid, get)
        ztf = {"mag": mag, "band": f"ZTF {band}", "brightening": rising,
               "last_seen": Time(o["lastmjd"], format="mjd").datetime.strftime("%Y-%m-%d %H:%M")}
    keep_target(oid, o["meanra"], o["meandec"], {"kept_by": "brokers.py --follow", **ztf})
    say(f"{oid} at RA {o['meanra']:.5f} Dec {o['meandec']:+.5f}: {ztf['band']} {mag} when last seen, {ztf['last_seen']} UTC")
    folder = config.DATA / "frames" / stacking.folder_name(oid)
    earlier = {p.name for p in folder.glob("*")}
    patrol_run = patrol_run or (lambda a: patrol.run(a, say))
    done = patrol_run(_argparse.Namespace(programme=oid, plan=plan, minutes=minutes, analyse=None, sweep=False,
                                          all_history=False, dry_run=dry_run, json=False))
    answer = {"follow": oid, "ra": round(float(o["meanra"]), 5), "dec": round(float(o["meandec"]), 5), "ztf": ztf,
              "patrol": done, "measured": None, "kind": "measured"}
    if plan or dry_run:
        return answer
    measure = measure or (lambda: forced.history(oid, o["meanra"], o["meandec"], say))
    # This run's own stacks only: an earlier night's figure is never given as tonight's.
    rows = [r for r in measure() if r.get("in_picture") and r["session"] not in earlier]
    if rows:
        answer["measured"] = {**rows[-1], "band": rows[-1].get("band") or UNFILTERED,
                              "taken": when_taken(folder / rows[-1]["session"])}
        at = answer["measured"]["taken"]
        band, when = answer["measured"]["band"], f", middle of its frames {at['middle']}" if at else ", its time not known"
    if answer["measured"] and answer["measured"].get("mag") is not None:
        say(f"Measured here: {answer['measured']['mag']:.2f} ± {answer['measured']['error']:.2f} ({band}){when}, "
            f"beside {ztf['band']} {mag}")
    elif answer["measured"]:
        say(f"Not seen here: fainter than {answer['measured'].get('limit')} ({band}){when}")
    else:
        # A run cut short (under 8 frames kept) is stacked but its depth never measured.
        say(f"NOT MEASURED this run (any figure above is an earlier one): no stack of its own has a measured depth and the "
            f"place in it. With a stack there: "
            f"./ty depth on its final.fits, then ./ty forced \"{oid}\" {o['meanra']:.5f} {o['meandec']:.5f}")
    return answer


def lasair_token():
    """The Lasair token, or None."""
    if os.environ.get("TY_LASAIR_TOKEN"):
        return os.environ["TY_LASAIR_TOKEN"].strip()
    try:
        return LASAIR_TOKEN_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def context(oid, mag, get=requests.get, token=None):
    """What Lasair's Sherlock says the object sits on: its class (SN: by a
    galaxy; NT: on a galaxy's nucleus; VS: a variable star; AGN; CV), the
    galaxy or star it is matched to and how far off, and with the galaxy's
    distance, the object's absolute magnitude (a supernova near its peak is
    -17 to -19.5; a nova -6 to -10). None without a token or an answer."""
    token = token or lasair_token()
    if not token:
        return None
    try:
        reply = get(SHERLOCK, params={"objectId": oid, "lite": "true"}, timeout=60,
                    headers={"Authorization": f"Token {token}"})
        reply.raise_for_status()
        body = reply.json()
    except (requests.RequestException, ValueError):
        return None
    kind = (body.get("classifications", {}).get(oid) or [None])[0]
    match = (body.get("crossmatches") or [{}])[0]
    mpc = match.get("direct_distance") or match.get("distance")
    modulus = round(5 * math.log10(mpc * 1e5), 2) if mpc else None
    return {"class": kind, "matched": match.get("catalogue_object_id"),
            "matched_type": match.get("catalogue_object_type"),
            "separation_arcsec": match.get("separationArcsec"),
            "distance_mpc": round(mpc, 1) if mpc else None, "distance_modulus": modulus,
            "absolute_mag": round(mag - modulus, 1) if modulus is not None and mag is not None else None,
            "link": LASAIR_OBJECT.format(oid=oid)}


def search(cfg, days, brighter, say=print, get=requests.get, reported=None, now=None, unreported=False,
           lasair=None, tns=None):
    """The answer: the alerts worth a look from here tonight; with
    `unreported`, the bright ones on neither Rochester list, up or not."""
    import sky
    import vet
    now = now or datetime.datetime.now(datetime.timezone.utc)
    objects = new_objects(days, now, get, MOST_MONTH if unreported else MOST)
    night = sky.Night(cfg, now=now)
    ras = np.array([o["meanra"] for o in objects], float)
    decs = np.array([o["meandec"] for o in objects], float)
    up = up_tonight(night, ras, decs) if len(objects) else []
    if reported is None:
        year = now.year
        reported = vet.reported((year - 1, year))
    picked, faint, down, known, bogus = [], 0, 0, 0, 0
    for o, when in zip(objects, up):
        if when is None and not unreported:
            down += 1
            continue
        mag, band, rising = brightness(o["oid"], get)
        time.sleep(PAUSE)
        if mag is None or mag > brighter:
            faint += 1
            continue
        real = realness(o["oid"], get)
        time.sleep(PAUSE)
        if real is not None and real < REAL:
            bogus += 1
            continue
        name = reported_near(o["meanra"], o["meandec"], reported)
        on_tns = (tns or tns_near)(float(o["meanra"]), float(o["meandec"]))
        name = name or (on_tns[0] if on_tns else None)
        if name:
            known += 1
            if unreported:
                continue
        alt, at, minutes = when or (None, None, 0)
        picked.append({"oid": o["oid"], "ra": round(float(o["meanra"]), 5), "dec": round(float(o["meandec"]), 5),
                       "mag": mag, "band": f"ZTF {band}", "brightening": rising,
                       "first_seen": Time(o["firstmjd"], format="mjd").datetime.strftime("%Y-%m-%d %H:%M"),
                       "detections": int(o.get("ndet") or 0),
                       "probability": round(float(o.get("probability") or 0), 2),
                       "real_bogus": None if real is None else round(real, 2),
                       "highest": alt, "highest_at": at and at.strftime("%H:%M"), "minutes_up": minutes,
                       "reported": name,
                       "tns": ("not asked (no TNS key, or it did not answer): check by hand" if on_tns is None
                               else ", ".join(on_tns) if on_tns else "not on the Transient Name Server"),
                       "links": {"alerce": EXPLORER.format(oid=o["oid"]),
                                 "tns": TNS_SEARCH.format(ra=o["meanra"], dec=o["meandec"])}})
    for p in picked:
        p["lasair"] = (lasair or context)(p["oid"], p["mag"])
    picked.sort(key=lambda p: (p["reported"] is not None, p["mag"]))
    answer = {"broker": "ALeRCE", "unreported": unreported, "days": days, "brighter": brighter, "asked": len(objects),
              "not_up": down, "too_faint": faint, "bogus": bogus, "already_reported": known, "worth_a_look": picked,
              "night": str(night.date), "kind": "measured"}
    if unreported:
        say(f"{len(objects)} new transients from ALeRCE in {days:g} days; {faint} fainter than {brighter:g}, "
            f"{bogus} bogus by ZTF's score, {known} already reported (Rochester or TNS); {len(picked)} reported nowhere")
    else:
        say(f"{len(objects)} new transients from ALeRCE in {days:g} days; {down} not up in the dark here tonight, "
            f"{faint} fainter than {brighter:g}, {bogus} bogus by ZTF's score; {len(picked)} left, {known} of them "
            f"already reported (Rochester or TNS)")
    for p in picked:
        up_here = (f"{p['highest']:.0f}° high at {p['highest_at']}" if p["highest"] is not None
                   else "not up here tonight")
        say(f"  {p['oid']}  {p['ra']:.5f} {p['dec']:+.5f}  {p['band']} {p['mag']:.2f}"
            f"{', brightening' if p['brightening'] else ''}  {up_here}"
            f"  {'reported as ' + p['reported'] if p['reported'] else 'TNS: ' + p['tns']}")
        c = p["lasair"]
        if c and c["class"]:
            near = f" {c['matched']} ({c['matched_type']}), {c['separation_arcsec']:g}\" off" if c["matched"] else ""
            absolute = f"; at {c['distance_mpc']:g} Mpc that is magnitude {c['absolute_mag']:+.1f}" \
                if c["absolute_mag"] is not None else ""
            say(f"    Lasair: {c['class']}{near}{absolute}")
    if picked:
        asked = all(not p["tns"].startswith("not asked") for p in picked)
        say(("Not on the Transient Name Server either; it does not take variable stars, so check VSX before "
             "calling one new. " if asked else "Check the Transient Name Server (the links in --json) before "
             "calling anything new. ") + "Imaging one is your decision: ./ty mount goto RA DEC, then ./ty shoot.")
    return answer


def in_our_pictures(rows, stacks=None, zone=None):
    """New transients (feeds rows) at a place in a stack of ours begun up to PICTURE_DAYS
    before they were found: candidates only. The limit is the whole stack's, in open sky;
    what it reached at that place, on a galaxy say, is forced.py's to measure
    (`command`), and a run begun within RUN_LONG of the discovery may have gone on past
    it (`check_times`)."""
    from tylib import skyframe
    zone = zone or ZoneInfo(config.load()["site"]["timezone"])
    if stacks is None:
        stacks = []
        for path in sorted((config.DATA / "frames").glob("*/*/*depth.json")):
            r = json.loads(path.read_text(encoding="utf-8"))
            if r.get("footprint"):
                stacks.append((path.parent.parent.name, path.parent.name, skyframe.from_solve(r["footprint"]),
                               (r.get("limit_5sigma") or {}).get("sky")))
    out = []
    for t in rows:
        found = datetime.datetime.fromisoformat(t["found_at"]).replace(tzinfo=datetime.timezone.utc)
        for field, session, frame, limit in stacks:
            try:
                begun = datetime.datetime.strptime(session[:15], "%Y%m%d-%H%M%S").replace(tzinfo=zone)
            except ValueError:
                continue                 # a combined stack: of no one night
            before = found - begun
            if (datetime.timedelta(0) < before <= datetime.timedelta(days=PICTURE_DAYS) and limit and limit >= t["mag"]
                    and skyframe.contains(frame, t["ra"], t["dec"])):
                out.append({"id": t["id"], "mag": t["mag"], "discovered": t["found_at"], "field": field,
                            "session": session, "days_before": round(before / datetime.timedelta(days=1), 1),
                            "limit": limit, "check_times": before < RUN_LONG,
                            "command": f"./ty forced {field} {t['ra']} {t['dec']}"})
    return out


def last_seen_without(name, found_at, post=requests.post):
    """The pictures from before a transient was found with nothing there, as the Transient
    Name Server has them: [(days before, limiting magnitude)], newest first; None when
    it did not answer."""
    settings = tns_settings()
    if not settings:
        return None
    key, bot_id, bot_name = settings
    try:
        reply = post(TNS_OBJECT, headers={"User-Agent": tns_marker(bot_id, bot_name)}, timeout=30, data={
            "api_key": key, "data": json.dumps({"objname": name.split()[-1], "photometry": "1"})})
        reply.raise_for_status()
        data = reply.json().get("data") or {}
        found = datetime.datetime.fromisoformat(found_at)
        limits = []
        for p in data.get("reply", data).get("photometry") or []:
            before = (found - datetime.datetime.fromisoformat(p["obsdate"][:19])) / datetime.timedelta(days=1)
            if not p.get("flux") and p.get("limflux") and before > 0:
                limits.append((round(before, 1), float(p["limflux"])))
    except (requests.RequestException, ValueError, KeyError, AttributeError, TypeError):
        return None
    return sorted(limits)


def urgent(t, now, before=last_seen_without):
    """Why a transient interrupts the night's agreed work without asking, or None: the owner's
    rule of 22 December 2026 (docs/charter.md), nothing wider. T CrB erupting; or a
    supernova on a near galaxy found within URGENT_DAYS. One not classified yet, as every one is at first, counts when
    it is as luminous as a supernova there; one with no recent picture without it was only found late."""
    if t["id"] == "T CrB":
        return f"T CrB is erupting: {t['mag']:g}"
    age = now - datetime.datetime.fromisoformat(t["found_at"]).replace(tzinfo=datetime.timezone.utc)
    if (not t["near"] or age > datetime.timedelta(days=URGENT_DAYS)
            or not (t["type"].startswith("SN") or t["type"] == "not classified")):
        return None
    empty = next((e for e in before(t["id"], t["found_at"]) or []
                  if e[0] <= YOUNG_DAYS and e[1] >= t["mag"] + BELOW), None)
    if not empty:
        return None
    n = t["near"]
    kind = t["type"] if t["type"].startswith("SN") else "a likely supernova, not classified yet"
    return (f"{kind} in {n['name']}, {n['mpc']:g} Mpc away (absolute {n['absolute_mag']:g}), nothing there to "
            f"{empty[1]:.1f} {empty[0]:g} days before")


def colibri_uid():
    """The Astro-COLIBRI user ID, or None."""
    try:
        return COLIBRI_UID_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def judge_coverage(lines):
    """Who has measured an object, from Astro-COLIBRI's CSV: each survey's
    detections, and the longest waits between one detection by anybody and the next."""
    rows = [r for r in csv.DictReader(lines) if r["mag"] and r["flag"] not in ("ul", "bad")]
    rows.sort(key=lambda r: float(r["mjd"]))
    surveys = {}
    for r in rows:
        s = surveys.setdefault(r["source"], {"detections": 0, "first": r["time"][:16], "nights": set()})
        s["detections"] += 1
        s["nights"].add(r["time"][:10])
    gaps = [{"from": a["time"][:16], "to": b["time"][:16], "days": round(float(b["mjd"]) - float(a["mjd"]), 1),
             "mag": [float(a["mag"]), float(b["mag"])], "bands": [a["filter"], b["filter"]]} for a, b in zip(rows, rows[1:])]
    return {"detections": len(rows), "surveys": {k: dict(v, nights=len(v["nights"])) for k, v in surveys.items()},
            "gaps": sorted((g for g in gaps if g["days"] >= 0.5), key=lambda g: -g["days"])[:5],
            "last": rows[-1]["time"][:16] if rows else None}


def coverage(name, say=print, get=requests.get, uid=None):
    """What ATLAS, ZTF, Rubin, ASAS-SN and the AAVSO have of a transient, gathered
    by Astro-COLIBRI (astro-colibri.science): is there a gap to fill? One request
    counts 5 of the 100 a day; ATLAS can take up to 30 minutes."""
    uid = uid or colibri_uid()
    if not uid:
        raise interface.Refusal("INVALID_REQUEST", f"--coverage needs an Astro-COLIBRI user ID in {COLIBRI_UID_FILE}.")
    short = re.sub(r"^(AT|SN)\s*", "", name.strip(), flags=re.I)
    say(f"Asking Astro-COLIBRI for {short}; ATLAS can take up to half an hour")
    try:
        # The ID goes in the address: this endpoint refuses a POST (405, 22 December 2026).
        reply = get(COLIBRI, params={"trigger_id": f"TNS{short}", "uid": uid}, timeout=(30, 2100))
        reply.raise_for_status()
        rest, answers = reply.text.strip(), []
        while rest:                           # JSON objects one after the other, not one document
            one, end = json.JSONDecoder().raw_decode(rest)
            answers.append(one)
            rest = rest[end:].strip()
        last = answers[-1] if answers else {}
        if not last.get("csv_url"):
            raise interface.Refusal("REMOTE_FAILED", f"Astro-COLIBRI has no light curve of {short}: "
                                                     f"{last.get('message', 'no answer')}")
        table = get(last["csv_url"], timeout=60)
        table.raise_for_status()
    except (requests.RequestException, ValueError) as problem:
        # Said without the request's address, which holds the user ID.
        raise interface.Refusal("REMOTE_FAILED", f"Astro-COLIBRI did not answer ({problem.__class__.__name__}).") from None
    answer = {"coverage": name, "figure": last.get("url"), **judge_coverage(table.text.splitlines())}
    for source, s in sorted(answer["surveys"].items()):
        say(f"  {source}: {s['detections']} detections on {s['nights']} nights, from {s['first']}")
    for g in answer["gaps"]:
        say(f"  no known measurement for {g['days']:g} days: {g['from']} ({g['mag'][0]:.2f} {g['bands'][0]}) to {g['to']} "
            f"({g['mag'][1]:.2f} {g['bands'][1]})")
    if not answer["detections"]:
        say("  no known detections: none of them has it, which is not to say nobody has")
    return answer


def watch(cfg, say=print, sleep=time.sleep, rounds=None):
    """Ask again every WATCH_S, and say each transient once when it is up here tonight, and
    once more if it becomes urgent (urgent()): classified since, or its last empty picture
    reported. What was said is kept, so a restart repeats nothing and loses nothing; the very first
    start takes what is already listed as known, the urgent excepted. Each line is a milestone of its
    job, which wakes the agent. Ends with the night's dark."""
    import feeds
    import sky

    def key(t):
        return t["id"].split()[-1]       # AT 2026y becomes SN 2026y when classified: the same object
    path = told_file()
    told = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    while rounds is None or rounds > 0:
        now = datetime.datetime.now(datetime.timezone.utc)
        night = sky.Night(cfg, now=now)
        if not (night.dark & night.future).any():
            return {"watch": "ended: the dark is over"}
        first, told = told is None, told or {}
        for t in feeds.transients(now):
            if told.get(key(t)) == "urgent":
                continue
            why = urgent(t, now)
            if not why and (first or key(t) in told):
                told[key(t)] = "listed"
                continue
            when = up_tonight(night, np.array([t["ra"]]), np.array([t["dec"]]))[0]
            if not when:
                continue                 # asked again next time: it may rise, or be up tomorrow
            line = (f"{t['id']} ({t['type']}{', in ' + t['host'] if t['host'] else ''}), mag {t['mag']:g} when found on "
                    f"{t['discovered']}, best {when[0]:.0f}° at {when[1]:%H:%M}, {when[2]} min left")
            line = f"URGENT, interrupts the night: {line}: {why}" if why else f"NEW TRANSIENT: {line}"
            say(line)
            if jobs.current() is not None:
                jobs.current().milestone(line)
            told[key(t)] = "urgent" if why else "listed"
        path.parent.mkdir(parents=True, exist_ok=True)
        records.write(path, told)
        if rounds is not None:
            rounds -= 1
        sleep(WATCH_S)
    return {"watch": "ended"}


def run(args, say=print):
    if args.coverage:
        return coverage(args.coverage, say)
    if args.watch:
        return watch(config.load(), say)
    if args.follow:
        return follow(args.follow, args.minutes, args.plan, args.dry_run, say)
    cfg = config.example() if args.demo else config.load()
    days = args.days if args.days is not None else (MONTH if args.unreported else 5.0)
    try:
        answer = search(cfg, days, args.brighter, say, unreported=args.unreported)
    except requests.RequestException as problem:
        code = getattr(problem.response, "status_code", None)
        raise interface.Refusal("REMOTE_FAILED", f"ALeRCE, which lists the new objects, did not answer ({code or problem.__class__.__name__}). "
                                                 "Nothing here is wrong: ask again later.") from None
    if not args.demo and tns_settings():
        import feeds
        answer["in_our_pictures"] = in_our_pictures(feeds._tns_rows(datetime.datetime.now(datetime.timezone.utc)))
        for p in answer["in_our_pictures"]:
            say(f"  {p['id']} ({p['mag']:g} on {p['discovered']}) may be in our {p['field']} of {p['session']}, "
                f"begun {p['days_before']} days before, {p['limit']} in open sky; not measured there: {p['command']}"
                + (" (check the frames' times)" if p["check_times"] else ""))
    return answer


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=float, help="first seen in the last this many days (default 5; 30 with --unreported)")
    ap.add_argument("--brighter", type=float, default=17.5, help="last magnitude at least this bright (default 17.5)")
    ap.add_argument("--unreported", action="store_true",
                    help="the bright ones on neither Rochester list, up here tonight or not")
    ap.add_argument("--follow", metavar="OID", help="point at this object (ALeRCE's ID, or a TNS name from the evening's list), image it through the patrol, and measure it")
    ap.add_argument("--coverage", metavar="NAME",
                    help="who has already measured this transient (TNS name), and where the gaps are")
    ap.add_argument("--watch", action="store_true",
                    help="through a night: say each bright new transient as it becomes public, if it is up here")
    ap.add_argument("--minutes", type=float, default=20.0, help="with --follow: how long to image (default 20)")
    ap.add_argument("--plan", action="store_true", help="with --follow: what it would do; moves nothing")
    ap.add_argument("--dry-run", action="store_true", help="with --follow: every step as it would be run")
    ap.add_argument("--demo", action="store_true", help="the example site instead of config.toml")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    interface.main("brokers", lambda: jobs.run_as("brokers", lambda: run(args)), args.json)


if __name__ == "__main__":
    main()
