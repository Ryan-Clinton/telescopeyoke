#!/usr/bin/env python3
"""The measured skyline as files other astronomy programs load.

    ./ty skylineexport                  into horizon/export/ (or the spot's own folder there)
    ./ty skylineexport --to FOLDER
    ./ty skylineexport --kstars         and straight into KStars (closed), switched on; again replaces it

It makes four files. The mount and the camera are not used, and the skyline
in use is not changed.

- skyline-limits.hrz: how low this planner would go at each bearing: the
  skyline with its margin and each point's doubt, blocked directions and the
  lowest altitude. For choosing and scheduling targets.
- skyline-kstars.txt: the same limits for KStars's import button, named, and in few enough points for it to keep.
- skyline-measured.hrz: the skyline as kept, nothing added.
- skyline-stellarium.zip: the measured line as a landscape for Stellarium.

The .hrz files are plain text, "bearing altitude" for every whole degree from
0 to 360. N.I.N.A. and Cartes du Ciel read that (Cartes du Ciel wants whole
degrees starting at north). A whole degree
stands for its surroundings at their highest, so a pole or chimney between
two of them is not lost.

A bearing whose top was never seen is written as blocked to the zenith. One
the survey did not cover at all (a panorama that does not go right round) is
written as the planner treats it, open. The first lines of each .hrz file say
how many there are of both. No file says where the garden is.

"Measured" is the skyline as kept: it can hold estimates, heights drawn
between two looks, and the higher of two surveys that disagree.
"""
import argparse
import contextlib
import sqlite3
import time
import zipfile
from pathlib import Path

import numpy as np

import config
import horizon
import interface
from tylib.skyline import in_the_way, limit

FOLDER = config.DATA / "horizon" / (config.SPOT or "") / "export"
REGION = "TelescopeYoke skyline"      # its name in KStars
FINE = 0.1          # degrees between the places looked at round each whole degree
ZENITH = 89.0       # Stellarium's outline is drawn on the sphere: at 90 its points would all be one

LANDSCAPE = """[landscape]
name = {name}
author = TelescopeYoke
description = The skyline as measured from the telescope, {when}.
type = polygonal
polygonal_horizon_list = horizon.txt
polygonal_angle_rotatez = 0.00001
ground_color = .15,.2,.15
horizon_line_color = .75,.45,.45
minimal_brightness = 0.15
"""


def highest(height, reach):
    """`height` (a function of bearings) for each whole degree 0 to 359, at its
    highest within `reach` degrees either side."""
    steps = round(reach / FINE)
    around = np.arange(-steps, steps + 1) * FINE
    return [float(np.max(height((az + around) % 360))) for az in range(360)]


def not_covered(skyline):
    """The whole degrees nothing looked at: between two points that each mark
    the edge of a panorama."""
    points = sorted(skyline, key=lambda p: p["az"])
    out = []
    for az in range(360):
        before = max((p for p in points if p["az"] <= az), key=lambda p: p["az"], default=points[-1])
        after = min((p for p in points if p["az"] >= az), key=lambda p: p["az"], default=points[0])
        if before.get("unseen") and after.get("unseen"):
            out.append(az)
    return out


def measured_heights(skyline):
    """The skyline as kept, without the doubt the planner adds."""
    bare = [{"az": p["az"], "alt": p["alt"]} for p in skyline]
    return highest(lambda az: limit(bare, az), 0.5)


def limit_heights(skyline, h):
    """How low the planner goes. Looked at a whole degree each side, so the
    straight line a program draws between two degrees is never under it."""
    settings = dict(h, skyline=skyline)
    return highest(lambda az: [max(in_the_way(settings, a), h["min_altitude"]) for a in az], 1.0)


def rows(heights):
    """The lines of a file; tenths of a degree, rounded up."""
    tenths = [min(np.ceil(round(alt * 10, 3)) / 10, 90) for alt in heights]
    return [f"{az} {alt:.1f}" for az, alt in enumerate(tenths)]


def export(folder, kept, h):
    skyline = kept["skyline"]
    unknown = sum(bool(p.get("least") or p.get("unmeasured")) for p in skyline)
    missing = len(not_covered(skyline))
    when = time.strftime("%Y-%m-%d", time.localtime(kept["saved"]))
    head = [f"# Skyline measured {when} by TelescopeYoke ({kept.get('source', 'unknown')})",
            "# bearing altitude, degrees, bearing from true north through east"]
    if unknown:
        head.append(f"# {unknown} of its {len(skyline)} points had no top seen: written as blocked to the zenith")
    if missing:
        head.append(f"# NOT SURVEYED: {missing} of the 360 degrees, written as open sky though nobody looked")
    measured, limits = measured_heights(skyline), limit_heights(skyline, h)
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, what, heights in (
            ("limits", f"# The planner's limits: margin {h['margin']:g}, lowest altitude {h['min_altitude']:g}, "
                       "doubts and blocked directions included", limits),
            ("measured", "# The skyline as kept, estimates included: no margin added", measured)):
        lines = rows(heights)
        lines.append("360 " + lines[0].split()[1])
        files[name] = folder / f"skyline-{name}.hrz"
        files[name].write_text("\n".join(head + [what] + lines) + "\n", encoding="ascii")
    files["kstars"] = folder / "skyline-kstars.txt"
    files["kstars"].write_text("\n".join(head + [f"Horizon {REGION}"] + [f"{az:.0f} {alt:.1f}" for az, alt in kstars_points(skyline, h)])
                               + "\n", encoding="ascii")
    files["stellarium"] = folder / "skyline-stellarium.zip"
    # Named by the survey: Stellarium refuses a second landscape of one name.
    name = f"telescopeyoke-{time.strftime('%Y%m%d-%H%M', time.localtime(kept['saved']))}"
    with zipfile.ZipFile(files["stellarium"], "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{name}/landscape.ini", LANDSCAPE.format(name=f"Measured skyline {name[14:]}", when=when))
        z.writestr(f"{name}/horizon.txt", "\n".join(rows([min(a, ZENITH) for a in measured])) + "\n")
    return {"files": {k: str(p) for k, p in files.items()}, "saved": kept["saved"], "source": kept.get("source"),
            "points": len(skyline), "tops_not_seen": unknown, "degrees_not_surveyed": missing,
            "margin": h["margin"], "min_altitude": h["min_altitude"]}


def kstars_points(skyline, h):
    """The planner's limits as (bearing, altitude) for KStars, few enough for it to keep."""
    alts = [float(line.split()[1]) for line in rows(limit_heights(skyline, h))]
    # Every second degree, at the highest of it and its neighbours, so the line between two is never under the limit.
    # As it starts KStars reads the first 256 points of a horizon and no more: with 361 it had open sky from 256 degrees
    # to north (27 December 2026, KStars master; its import button keeps them the same way).
    points = [(float(az), max(alts[az - 1], alts[az % 360], alts[(az + 1) % 360])) for az in range(0, 360, 2)]
    points.append((360.0, points[0][1]))
    return points


def into_kstars(book, skyline, h):
    """The planner's limits as KStars's artificial horizon, switched on, in the database `book` (KStars closed: it
    reads it as it starts). Ours is replaced; horizons the person drew stay. As its own KSUserDB::AddHorizon keeps one."""
    points = kstars_points(skyline, h)
    with contextlib.closing(sqlite3.connect(book)) as db, db:
        for (table,) in db.execute("select name from horizons where label=?", (REGION,)).fetchall():
            db.execute(f'drop table if exists "{table}"')
        db.execute("delete from horizons where label=?", (REGION,))
        tables = {name for (name,) in db.execute("select name from sqlite_master where type='table'")}
        table = next(name for n in range(1, 10000) if (name := f"horizon_{n}") not in tables)
        db.execute("insert into horizons (name, label, enabled) values (?, ?, 1)", (table, REGION))
        db.execute(f'create table "{table}" (Az REAL NOT NULL, Alt REAL NOT NULL)')
        db.executemany(f'insert into "{table}" values (?, ?)', points)
    return len(points)


def follow(say=print):
    """A new survey goes into KStars by itself, once --kstars has put one there. True unless KStars is open: then the
    next start by ./ty focus --auto does it."""
    import ekos
    kept = horizon.measured()
    if config.DEMO or config.RIG or not kept or not ekos.USERDB.exists():
        return True
    try:
        with contextlib.closing(sqlite3.connect(f"file:{ekos.USERDB}?mode=ro", uri=True)) as db:
            if not db.execute("select 1 from horizons where label=?", (REGION,)).fetchone():
                return True
        if ekos.running():
            say("KStars is open, so it keeps the old skyline for now: ./ty skylineexport --kstars once it is closed.")
            return False
        into_kstars(ekos.USERDB, kept["skyline"], config.load()["horizon"])
    except (sqlite3.Error, OSError) as problem:         # the survey is kept whatever becomes of KStars's copy
        say(f"KStars did not get the new skyline: {problem}")
        return False
    return True


def run(args, say=print):
    cfg = config.load() if config.FILE.exists() else config.example()
    kept = horizon.measured()
    if not kept:
        raise interface.Refusal("INVALID_REQUEST", "No skyline has been measured: ./ty panorama or ./ty horizon --trace.")
    out = export(Path(args.to).expanduser() if args.to else FOLDER, kept, cfg["horizon"])
    say(f"For N.I.N.A. and Cartes du Ciel, to plan by: {out['files']['limits']}\n"
        f"For KStars (Settings, Artificial Horizon, import; or --kstars does it): {out['files']['kstars']}\n"
        f"The skyline as kept, no margin: {out['files']['measured']}\n"
        f"For Stellarium (Landscapes, install from a ZIP archive): {out['files']['stellarium']}")
    if args.kstars:
        import ekos
        if not ekos.USERDB.exists():
            raise interface.Refusal("INVALID_REQUEST", "KStars has not been opened on this computer yet: open it once.")
        if ekos.running():
            raise interface.Refusal("INVALID_REQUEST", "KStars is open: close it first, as it reads its horizons only as it starts.")
        out["kstars"] = str(ekos.USERDB)
        into_kstars(ekos.USERDB, kept["skyline"], cfg["horizon"])
        say(f"In KStars, switched on, as '{REGION}'.")
    if out["tops_not_seen"]:
        say(f"{out['tops_not_seen']} of {out['points']} points had no top seen: written as blocked to the zenith.")
    if out["degrees_not_surveyed"]:
        say(f"CHECK: {out['degrees_not_surveyed']} degrees of the compass were not surveyed: the files show open sky there.")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--to", metavar="FOLDER", help="where to put the files")
    ap.add_argument("--kstars", action="store_true", help="put it into KStars as well (KStars closed)")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    return interface.main("skylineexport", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
