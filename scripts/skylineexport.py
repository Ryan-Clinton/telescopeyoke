#!/usr/bin/env python3
"""The measured skyline as files other astronomy programs load.

    ./ty skylineexport                  into horizon/export/ (or the spot's own folder there)
    ./ty skylineexport --to FOLDER

It makes three files. The mount and the camera are not used, and the skyline
in use is not changed.

- skyline-limits.hrz: how low this planner would go at each bearing: the
  skyline with its margin and each point's doubt, blocked directions and the
  lowest altitude. For choosing and scheduling targets.
- skyline-measured.hrz: what is in the way, as measured, nothing added.
- skyline-stellarium.zip: the measured line as a landscape for Stellarium.

The .hrz files are plain text, "bearing altitude" for every whole degree from
0 to 360. N.I.N.A., KStars 3.7.4 or later and Cartes du Ciel each read that
(the rules kept to here are from their own source: whole degrees starting at
north for Cartes du Ciel, one space between for KStars). A whole degree
stands for its surroundings at their highest, so a pole or chimney between
two of them is not lost.

A bearing whose top was never seen is written as blocked to the zenith, and
the file's first lines say how many there are. No file says where the
garden is.
"""
import argparse
import time
import zipfile
from pathlib import Path

import numpy as np

import config
import horizon
import interface
from tylib.skyline import in_the_way, limit

FOLDER = config.DATA / "horizon" / (config.SPOT or "") / "export"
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


def measured_heights(skyline):
    """What is in the way, without the doubt the planner adds."""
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
    when = time.strftime("%Y-%m-%d", time.localtime(kept["saved"]))
    head = [f"# Skyline measured {when} by TelescopeYoke ({kept.get('source', 'unknown')})",
            "# bearing altitude, degrees, bearing from true north through east"]
    if unknown:
        head.append(f"# {unknown} of its {len(skyline)} points had no top seen: written as blocked to the zenith")
    measured, limits = measured_heights(skyline), limit_heights(skyline, h)
    folder.mkdir(parents=True, exist_ok=True)
    files = {}
    for name, what, heights in (
            ("limits", f"# The planner's limits: margin {h['margin']:g}, lowest altitude {h['min_altitude']:g}, "
                       "doubts and blocked directions included", limits),
            ("measured", "# What is in the way, as measured: no margin added", measured)):
        lines = rows(heights)
        lines.append("360 " + lines[0].split()[1])
        files[name] = folder / f"skyline-{name}.hrz"
        files[name].write_text("\n".join(head + [what] + lines) + "\n", encoding="ascii")
    files["stellarium"] = folder / "skyline-stellarium.zip"
    # Named by the survey: Stellarium refuses a second landscape of one name.
    name = f"telescopeyoke-{time.strftime('%Y%m%d-%H%M', time.localtime(kept['saved']))}"
    with zipfile.ZipFile(files["stellarium"], "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{name}/landscape.ini", LANDSCAPE.format(name=f"Measured skyline {name[14:]}", when=when))
        z.writestr(f"{name}/horizon.txt", "\n".join(rows([min(a, ZENITH) for a in measured])) + "\n")
    return {"files": {k: str(p) for k, p in files.items()}, "saved": kept["saved"], "source": kept.get("source"),
            "points": len(skyline), "tops_not_seen": unknown, "margin": h["margin"], "min_altitude": h["min_altitude"]}


def run(args, say=print):
    cfg = config.load() if config.FILE.exists() else config.example()
    kept = horizon.measured()
    if not kept:
        raise interface.Refusal("INVALID_REQUEST", "No skyline has been measured: ./ty panorama or ./ty horizon --trace.")
    out = export(Path(args.to).expanduser() if args.to else FOLDER, kept, cfg["horizon"])
    say(f"For N.I.N.A., KStars and Cartes du Ciel, to plan by: {out['files']['limits']}\n"
        f"The same, as measured, no margin: {out['files']['measured']}\n"
        f"For Stellarium (Landscapes, install from a ZIP archive): {out['files']['stellarium']}")
    if out["tops_not_seen"]:
        say(f"{out['tops_not_seen']} of {out['points']} points had no top seen: written as blocked to the zenith.")
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--to", metavar="FOLDER", help="where to put the files")
    ap.add_argument("--json", action="store_true", help="answer in JSON")
    args = ap.parse_args()
    return interface.main("skylineexport", lambda: run(args), args.json)


if __name__ == "__main__":
    main()
