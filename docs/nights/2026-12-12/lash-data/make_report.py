#!/usr/bin/env python3
"""Data and charts for the shim runs of 12-13 December 2026.

  python3 make_report.py build DEC_LASH_DIR   # the CSVs, from the kept runs
  python3 make_report.py plot                 # the charts, from the CSVs alone

The reading of the runs, and every figure's definition, are the engineering
briefing's own (docs/nights/2026-12-10/briefing-data/make_report.py).
"""
import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("briefing", HERE.parents[1] / "2026-12-10/briefing-data/make_report.py")
briefing = importlib.util.module_from_spec(spec)
spec.loader.exec_module(briefing)
briefing.HERE = HERE
briefing.RUNS = [(run, label, "shims", "LED") for run, label in (
    ("20261212-195104", "19:51 before shims"),
    ("20261212-210342", "21:03 shims in, screws by feel"),
    ("20261212-215124", "21:51 just before the wiggle"),
    ("20261212-220643", "22:06 end plug checked"),
    ("20261212-225720", "22:57 smallest turn tighter"),
    ("20261212-232756", "23:27 looser"),
    ("20261212-234336", "23:43 the same, repeated"),
    ("20261213-001834", "00:18 looser still"),
    ("20261213-004212", "00:42 set from the loose side"),
    ("20261213-005520", "00:55 the same, repeated"),
    ("20261213-011442", "01:14 a touch tighter"),
    ("20261213-013844", "01:38 back a touch"),
    ("20261213-021209", "02:12 all three by feel, as left"))]


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    moves, legs = briefing.read("moves.csv"), briefing.read("legs.csv")
    labels = [label for _, label, _, _ in briefing.RUNS]

    fig, ax = plt.subplots(figsize=(9, 5.4))
    for leg in legs:
        if leg["is_reversal"] != "True":
            continue
        caught = leg["engagement"] == "stable"
        ax.plot(float(leg["lost_arcsec"]), labels.index(leg["label"]), "o" if caught else ">", ms=8,
                color="#2b7bd9" if caught else "#c0392b", mfc="#2b7bd9" if caught else "white")
    ax.plot([], [], "o", ms=8, color="#2b7bd9", label="caught: motion lost")
    ax.plot([], [], ">", ms=8, color="#c0392b", mfc="white", label="never caught: at least this much")
    ax.set_yticks(range(len(labels)), labels, fontsize=9)
    ax.invert_yaxis()
    ax.set_xlim(0, 950)
    ax.grid(axis="x", color="#ddd", lw=0.6)
    ax.set_xlabel("Behind the motor after a reversal (arcsec)")
    ax.set_title("Every reversal, 12-13 December 2026, in the order the screws were turned", fontsize=11)
    ax.legend(fontsize=9, loc="lower right")
    fig.tight_layout()
    fig.savefig(HERE / "shims-every-reversal.jpg", dpi=110)

    fig, ax = plt.subplots(figsize=(8, 5.4))
    for run, name, colour in (("20261213-005520", "best setting", "#1a9e4a"),
                              ("20261213-011442", "a touch tighter", "#d9822b"),
                              ("20261213-021209", "as it was left", "#2b7bd9"),
                              ("20261213-001834", "one step looser", "#c0392b")):
        leg = [m for m in moves if m["run"] == run and m["round"] == "1" and m["way"] == "-1"]
        counts = np.concatenate([[0], np.cumsum([abs(float(m["counts_arcsec"])) for m in leg])])
        along = np.concatenate([[0], np.cumsum([float(m["along_arcsec"]) for m in leg])])
        ax.plot(counts, along, "-o", ms=4, color=colour, label=name)
    ax.plot([0, 950], [0, 950], ":", color="#999", lw=1, label="nothing lost")
    ax.axhline(0, color="#999", lw=0.6)
    ax.set_xlabel("What the motor turned since the reversal (arcsec)")
    ax.set_ylabel("What the tube moved (arcsec)")
    ax.set_title("One reversal at four settings of the same screws, 13 December 2026", fontsize=11)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(HERE / "shims-one-reversal.jpg", dpi=110)


if __name__ == "__main__":
    briefing.build(sys.argv[2]) if sys.argv[1] == "build" else plot()
