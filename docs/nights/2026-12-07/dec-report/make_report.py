#!/usr/bin/env python3
"""The Dec lost-motion report's data and figures (7 December 2026).

    ./make_report.py export   # from the telescope's own records (cache/) to the CSVs here
    ./make_report.py plot     # from the CSVs here to the figures here (all a reader needs)

The CSVs hold measurements only: no target names, places or times of day
beyond the date. Needs numpy and matplotlib.
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LASH = ROOT / "cache" / "dec-lash"

# The stepped-move runs (lash test, 60" moves at 120"/s), by load.
LASH_RUNS = {"20261207-192418": "balanced", "20261207-215100": "balanced-repeat",
             "20261207-194654": "300g-front", "20261207-213151": "600g-front",
             "20261207-203814": "300g-back", "20261207-210949": "600g-back",
             "20261207-232658": "balanced-repeat-2",
             "20261206-152245": "before-mesh-change", "20261207-125315": "after-mesh-change"}
# The continuous-run-up reversal trials: (file, series, run-up past engagement or None, exposure s)
METHOD_RUNS = [("20261207-222552", "loaded-plus", None, 0.5), ("20261207-223113", "loaded-minus", None, 0.5),
               ("20261207-224503", "runup", 60, 0.2), ("20261207-224944", "runup", 120, 0.2),
               ("20261207-225430", "runup", 300, 0.2), ("20261207-225944", "runup", 600, 0.2),
               ("20261207-230526", "runup", 1200, 0.2), ("20261207-233006", "stepped-runup", None, 0.2)]
HOLD_RUNS = ["20261207-215151", "20261207-215956", "20261207-220801"]
GEAR_CSV = ROOT / "docs/nights/2026-12-03/chatgpt-gears/dec-gear-independent-measurements.csv"
GEAR_LOG = ROOT / "cache/movesound/20261204-014807-jog.json"
GEAR_OFFSET_S = 6.895          # video clock minus order-log clock (dec-orders-vs-gears.md)


def write(name, header, rows):
    with open(HERE / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print(f"{name}: {len(rows)} rows")


def export():
    rows = []
    for stamp, load in LASH_RUNS.items():
        d = json.load(open(LASH / f"{stamp}.json"))
        good = [s for s in d["steps"] if s.get("moved_arcsec") is not None and (s["dx_px"] or s["dy_px"])]
        xy = np.array([[s["dx_px"], s["dy_px"]] for s in good]) * np.array([[s["way"]] for s in good])
        line = np.linalg.svd(xy, full_matrices=False)[2][0]
        line = line if np.dot(xy.sum(0), line) >= 0 else -line
        per_px = d["arcsec_per_px"]
        for s in d["steps"]:
            seen = s.get("moved_arcsec") is not None
            across = round(float(np.dot([s["dx_px"], s["dy_px"]], [-line[1], line[0]])) * per_px, 1) if seen else ""
            rows.append([load, s["round"], "plus" if s["way"] > 0 else "minus", s["move"],
                         s["counts_arcsec"], s["moved_arcsec"] if seen else "", across])
    write("stepped_reversals.csv", ["run", "round", "direction", "move", "motor_counts_arcsec",
                                    "tube_along_arcsec", "tube_across_arcsec"], rows)

    looks, moves = [], []
    for stamp, series, runup, exposure in METHOD_RUNS:
        for n, line in enumerate(open(LASH / f"{stamp}-methods.jsonl")):
            t = json.loads(line)
            trial = f"{series}{'' if runup is None else '-' + str(runup)}-{t['method']}-r{t['round']}"
            loaded = "plus" if t["way"] > 0 else "minus"
            for when, along, across in t["looks"]:
                looks.append([trial, series, runup or "", loaded, t["method"], t["round"], exposure,
                              when, "" if along is None else along, "" if across is None else across])
            for k, (s, e) in enumerate(t["moves"], 1):
                moves.append([trial, k, s, e, round(abs(t["counts_off_arcsec"]), 1)])
    write("reversal_looks.csv", ["trial", "series", "runup_past_engagement_arcsec", "loaded_direction",
                                 "method", "round", "exposure_s", "t_s", "along_arcsec", "across_arcsec"], looks)
    write("reversal_moves.csv", ["trial", "move", "start_s", "end_s", "trial_total_counts_arcsec"], moves)

    rows = []
    for stamp in HOLD_RUNS:
        for line in open(LASH / f"{stamp}-hold.jsonl"):
            h = json.loads(line)
            for when, along in h["watch"]:
                rows.append([stamp[-6:], "plus" if h["way"] > 0 else "minus", h["size_arcsec"], when, along])
    write("holds.csv", ["run", "direction", "into_slack_arcsec", "t_s", "along_arcsec"], rows)

    log = json.load(open(GEAR_LOG))
    t_log = np.array([c[0] for c in log["counts"]])
    dec = np.array([c[2] for c in log["counts"]])
    rows = []
    with open(GEAR_CSV) as f:
        r = list(csv.DictReader(f))
    tv = np.array([float(x["time_s"]) for x in r])
    up = np.array([float(x["upper_cumulative_apparent_deg"]) for x in r])
    lo = np.array([float(x["lower_cumulative_scaled_deg"]) for x in r])
    counts = np.interp(tv - GEAR_OFFSET_S, t_log, dec)
    a, b = np.polyfit(counts, up, 1)          # gear degrees per axis degree, and zero
    for t, c, u, lw in zip(tv, counts, up, lo):
        rows.append([round(t - GEAR_OFFSET_S, 3), round((c - dec[0]) * 3600, 1),
                     round(((u - b) / a - dec[0]) * 3600, 1), round(((lw - b) / a - dec[0]) * 3600, 1)])
    write("gear_video_vs_counts.csv", ["t_s", "motor_counts_arcsec", "upper_gear_arcsec_at_axis",
                                       "lower_gear_arcsec_at_axis"], rows)
    print(f"upper gear: {a:.1f} gear degrees per axis degree")


def read(name):
    with open(HERE / name) as f:
        return list(csv.DictReader(f))


def num(v):
    return None if v == "" else float(v)


def plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"figure.dpi": 130, "font.size": 9, "axes.grid": True, "grid.alpha": 0.3})
    blue, orange, grey = "#2f6db3", "#d9822b", "#888888"

    # 1. One paused-step reversal: along and across against motor travel, with the ideal.
    looks, moves = read("reversal_looks.csv"), read("reversal_moves.csv")
    trial = "loaded-plus-steps-paused-r1"
    mv = [m for m in moves if m["trial"] == trial]
    per_move = float(mv[0]["trial_total_counts_arcsec"]) / len(mv)
    travel, along, across = [0.0], [0.0], [0.0]
    for k, m in enumerate(mv, 1):
        after = [x for x in looks if x["trial"] == trial and float(m["end_s"]) < float(x["t_s"]) < float(m["end_s"]) + 3
                 and x["along_arcsec"] != ""]
        if after:
            travel.append(k * per_move)
            along.append(float(after[-1]["along_arcsec"]))
            across.append(float(after[-1]["across_arcsec"]))
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.plot(travel, along, "o-", color=blue, label="along Dec (+ = wrong way)")
    ax.plot(travel, across, "s-", color=orange, label="across Dec")
    ax.plot([0, travel[-1]], [0, -travel[-1]], "--", color=grey, label="no backlash (1:1)")
    ax.set(xlabel="motor travel since reversal, arcsec (estimated: trial total / 12 moves)", ylabel="tube movement, arcsec",
           title="One reversal in 12 paused steps of 63\"")
    ax.legend()
    fig.tight_layout()
    fig.savefig(HERE / "fig1_reversal_along_across.png")

    # 2. Every reversal to minus by its looks against time, coloured by series.
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    for x in sorted({x["trial"] for x in looks if x["series"] == "runup" and "paused" in x["trial"]}):
        pts = [(float(l["t_s"]), float(l["along_arcsec"])) for l in looks if l["trial"] == x and l["along_arcsec"] != ""]
        ax.plot(*zip(*pts), "-", lw=1, label=x.replace("runup-", "run-up ").replace("-steps-paused", "\"").replace("-r", " r"))
    ax.set(xlabel="seconds from the trial's start", ylabel="along Dec, arcsec (+ = wrong way)",
           title="Paused-step reversals after run-ups of 60-1200\" past engagement")
    ax.legend(fontsize=6, ncol=2)
    fig.tight_layout()
    fig.savefig(HERE / "fig2_runup_traces.png")

    # 3. Run-up against peak wrong way.
    runs = {}
    for l in looks:
        if l["series"] == "runup" and "paused" in l["method"] and l["along_arcsec"] != "":
            runs.setdefault((int(l["runup_past_engagement_arcsec"]), l["round"]), []).append(float(l["along_arcsec"]))
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    xs = sorted(runs)
    ax.plot([x for x, _ in xs], [max(runs[k]) for k in xs], "o", color=blue)
    ax.set_xscale("log")
    ax.set(xlabel="run-up past engagement before reversing, arcsec", ylabel="peak wrong way, arcsec",
           title="Wrong-way swing against run-up (paused steps)", ylim=(0, None))
    fig.tight_layout()
    fig.savefig(HERE / "fig3_runup_vs_swing.png")

    # 4. Stepped reversals: cumulative tube against cumulative counts, by load.
    steps = read("stepped_reversals.csv")
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.6), sharey=True)
    for ax, way in zip(axes, ("minus", "plus")):
        for run in ("600g-back", "300g-back", "balanced", "300g-front", "600g-front"):
            leg = [s for s in steps if s["run"] == run and s["round"] == "2" and s["direction"] == way]
            sign = 1 if way == "plus" else -1
            c = np.cumsum([abs(float(s["motor_counts_arcsec"])) for s in leg])
            m = np.cumsum([sign * (num(s["tube_along_arcsec"]) or 0.0) for s in leg])
            ax.plot(np.r_[0, c], np.r_[0, m], ".-", label=run)
        ax.set(title=f"reversing to {way} (round 2)", xlabel="motor counts since reversal, arcsec")
    axes[0].set_ylabel("tube moved the asked way, arcsec")
    axes[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(HERE / "fig4_load_engagement.png")

    # 5. Before and after the mesh change.
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for run, colour in (("before-mesh-change", grey), ("after-mesh-change", blue)):
        for way in ("minus", "plus"):
            leg = [s for s in steps if s["run"] == run and s["round"] == "2" and s["direction"] == way]
            sign = 1 if way == "plus" else -1
            c = np.cumsum([abs(float(s["motor_counts_arcsec"])) for s in leg])
            m = np.cumsum([sign * (num(s["tube_along_arcsec"]) or 0.0) for s in leg])
            ax.plot(np.r_[0, c], np.r_[0, m], marker=".", color=colour, linestyle="-" if way == "minus" else ":",
                    label=f"{run.split('-')[0]}, to {way}")
    ax.set(xlabel="motor counts since reversal, arcsec", ylabel="tube moved the asked way, arcsec",
           title="30\" moves, before and after tightening the mesh")
    ax.legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(HERE / "fig5_mesh_before_after.png")

    # 6. Gear video against counts.
    g = read("gear_video_vs_counts.csv")
    t = [float(x["t_s"]) for x in g]
    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    ax.plot(t, [float(x["motor_counts_arcsec"]) for x in g], color=grey, lw=2, label="motor counts")
    ax.plot(t, [float(x["upper_gear_arcsec_at_axis"]) for x in g], color=blue, lw=1, label="first brass gear")
    ax.plot(t, [float(x["lower_gear_arcsec_at_axis"]) for x in g], color=orange, lw=1, label="second brass gear")
    ax.set(xlabel="seconds (order log's clock)", ylabel="arcsec at the Dec axis",
           title="Gear video set against the motor's counts (one move with a reversal, unloaded)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(HERE / "fig6_gears_vs_counts.png")

    # 7. Holding still inside the slack.
    holds = read("holds.csv")
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    for key in sorted({(h["run"], h["into_slack_arcsec"]) for h in holds}, key=lambda k: (k[0], float(k[1]))):
        pts = [(float(h["t_s"]), float(h["along_arcsec"])) for h in holds if (h["run"], h["into_slack_arcsec"]) == key]
        v = np.array([p[1] for p in pts])
        ax.plot([p[0] for p in pts], v - v[0], "-", lw=1)
    ax.set(xlabel="seconds after the motor stopped", ylabel="change along Dec, arcsec",
           title="Motor stopped at points inside the slack")
    fig.tight_layout()
    fig.savefig(HERE / "fig7_holds.png")
    print("figures written")


if __name__ == "__main__":
    {"export": export, "plot": plot}[sys.argv[1] if len(sys.argv) > 1 else "plot"]()
