#!/usr/bin/env python3
"""Data and figures for the EQ3 Pro Dec drive engineering briefing.

  python3 make_report.py build DEC_LASH_DIR   # the CSVs, from TelescopeYoke's kept runs
  python3 make_report.py plot                 # the figures, from the CSVs alone

Needs numpy and matplotlib. Sign convention: 'way' +1 is motor plus, -1 motor
minus; 'along' is the picture's motion along the Dec line, signed so that
positive is the asked direction; 'across' is perpendicular to it. Along is
TelescopeYoke's own measurement (`moved_arcsec`); across is recomputed here
the same way for every run (the Dec line fitted from the engaged moves),
which agrees with TelescopeYoke's own `across_arcsec`, where kept, within
about 1.5 arcsec.
"""
import csv, json, sys
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent

# run file, label, setting group, target
RUNS = [
    ("20261206-152245", "6 Dec: before mesh change", "mesh", "fixed light"),
    ("20261207-125315", "7 Dec: after mesh change", "mesh", "fixed light"),
    ("20261207-192418", "7 Dec: balanced", "balance", "LED"),
    ("20261207-194654", "7 Dec: 300 g front", "balance", "LED"),
    ("20261207-203814", "7 Dec: 300 g back", "balance", "LED"),
    ("20261207-210949", "7 Dec: 600 g back", "balance", "LED"),
    ("20261207-213151", "7 Dec: 600 g front", "balance", "LED"),
    ("20261207-215100", "7 Dec: balanced again", "balance", "LED"),
    ("20261207-232658", "7 Dec: balanced, later", "balance", "LED"),
    ("20261208-152129", "A00 baseline (8 Dec)", "plug", "wall by LED"),
    ("20261209-002113", "Plug tightened, 1 (9 Dec)", "plug", "LED"),
    ("20261209-172251", "Plug tightened, 2 (9 Dec)", "plug", "LED"),
    ("20261209-182517", "Plug firm (9 Dec)", "plug", "LED"),
    ("20261209-182805", "Plug firm, fast moves (9 Dec)", "plug-fast", "LED"),
    ("20261210-205740", "Plug firm, full run (10 Dec)", "block", "LED"),
    ("20261210-211025", "Plug firm, untouched repeat (10 Dec)", "block", "LED"),
    ("20261210-212032", "Plug firm, guide speed 7.5\"/s (10 Dec)", "guide", "LED"),
    ("20261210-215626", "Block: outer bolts tightened", "block", "LED"),
    ("20261210-234420", "Block: push screw tightened", "block", "LED"),
    ("20261211-005032", "Block: left bolt eased", "block", "LED"),
    ("20261211-013444", "Block: both bolts eased", "block", "LED"),
    ("20261211-021256", "Block: push screw a small turn", "block", "LED"),
    ("20261211-022846", "Block: untouched repeat", "block", "LED"),
    ("20261211-025423", "Block: looser still", "block", "LED"),
    ("20261211-031904", "Block: set by feel", "block", "LED"),
    ("20261211-034746", "Block: push screw tightest", "block", "LED"),
    ("20261211-041857", "Block: back to the middle", "block", "LED"),
    ("20261211-050902", "Block: middle, full run (11 Dec)", "block", "LED"),
]


def leg_figures(leg, way, pulse):
    """As TelescopeYoke's lash_leg: dead moves, engaged move (first of three
    running at 80-125% of the counts), lost (counted before engagement minus
    moved), wrong-way peak, ratio after engagement, sideways peak.
    `engagement`: "stable" (engaged and stayed engaged), "unstable" (engaged,
    then two or more moves running under half their counts: the catch then
    let-go of 11 December), or "none" (no engagement within the leg, when
    `lost_arcsec` is the motion deficit at the end of the leg, with stable
    engagement not established, not a lost motion), or "short leg" (under 6
    moves, too few to judge)."""
    seen = [(abs(s["counts"]), s["along"]) for s in leg]
    dead = next((k for k, (_, m) in enumerate(seen) if m is not None and m > 0.1 * pulse), len(seen))
    eng = None
    for k in range(len(seen) - 2):
        if all(m is not None and c >= 0.5 * pulse and 0.8 * c <= m <= 1.25 * c for c, m in seen[k:k + 3]):
            eng = k
            break
    before = seen[:eng] if eng is not None else seen
    lost = None if any(m is None for _, m in before) else sum(c - m for c, m in before)
    walk = low = 0.0
    for _, m in before:
        walk += m or 0.0
        low = min(low, walk)
    after = [(c, m) for c, m in seen[eng:] if m is not None] if eng is not None else []
    state = "short leg" if len(seen) < 6 else "none"   # the fast check: 3 moves a leg, too few to judge
    if eng is not None:
        weak = [m is not None and m < 0.5 * c for c, m in seen[eng + 3:]]
        state = "unstable" if any(a and b for a, b in zip(weak, weak[1:])) else "stable"
    ac = [s["across"] for s in leg]
    side = None if any(a is None for a in ac) else float(np.max(np.abs(np.cumsum(ac))))
    return {"engagement": state, "deficit_only": eng is None,
            "dead_moves": dead, "engaged_move": None if eng is None else eng + 1,
            "lost_arcsec": None if lost is None else round(lost),
            "wrong_way_arcsec": round(-low, 1),
            "ratio_after": round(sum(m for _, m in after) / sum(c for c, _ in after), 3) if after else None,
            "sideways_peak_arcsec": None if side is None else round(side, 1)}


def build(src):
    src = Path(src)
    moves, legs = [], []
    for name, label, group, target in RUNS:
        d = json.load(open(src / f"{name}.json"))
        st, scale, pulse = d["steps"], d["arcsec_per_px"], d["pulse_arcsec"]
        ok = [s for s in st if s.get("moved_arcsec") is not None and abs(s["moved_arcsec"]) > 0.6 * pulse]
        u = np.mean([np.array([s["dx_px"], s["dy_px"]]) * np.sign(s["moved_arcsec"]) for s in ok], axis=0)
        u /= np.linalg.norm(u)
        n = np.array([-u[1], u[0]])
        rows = []
        for s in st:
            mv = s.get("moved_arcsec")
            row = {"run": name, "label": label, "group": group, "target": target,
                   "pulse_arcsec": pulse, "round": s["round"], "way": s["way"], "move": s["move"],
                   "counts_arcsec": round(s["counts_arcsec"], 2),
                   "along_arcsec": None if mv is None else round(mv * s["way"], 2),
                   "across_arcsec": None if mv is None else round((s["dx_px"] * n[0] + s["dy_px"] * n[1]) * scale, 2),
                   # the run's own figure, on TelescopeYoke's line (all believed shifts)
                   "across_stored_arcsec": s.get("across_arcsec"),
                   "seconds": s.get("shot_s")}
            rows.append(row)
        moves += rows
        for r in sorted({x["round"] for x in rows}):
            for w in (1, -1):
                leg = [{"counts": x["counts_arcsec"], "along": x["along_arcsec"], "across": x["across_arcsec"],
                        "stored": x["across_stored_arcsec"]} for x in rows if x["round"] == r and x["way"] == w]
                if not leg:
                    continue
                f = leg_figures(leg, w, pulse)
                st_ac = [x["stored"] for x in leg]
                f["sideways_peak_stored_arcsec"] = (None if any(a is None for a in st_ac)
                                                    else round(float(np.max(np.abs(np.cumsum(st_ac)))), 1))
                # the first leg of a run starts inside the slack, or already engaged: not a reversal
                legs.append({"run": name, "label": label, "group": group, "target": target,
                             "pulse_arcsec": pulse, "moves": len(leg), "round": r, "way": w,
                             "is_reversal": not (r == 1 and w == 1), **f})
    for fn, rows in (("moves.csv", moves), ("legs.csv", legs)):
        with open(HERE / fn, "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    print(len(moves), "moves,", len(legs), "legs")


def read(fn):
    with open(HERE / fn) as fh:
        return list(csv.DictReader(fh))


def num(v):
    return None if v in ("", None, "None") else float(v)


def plot(out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = Path(out)
    moves, legs = read("moves.csv"), read("legs.csv")
    col = {"A00 baseline (8 Dec)": "#7a7a7a", "Plug tightened, 1 (9 Dec)": "#d9822b",
           "Plug tightened, 2 (9 Dec)": "#2b7bd9", "Plug firm (9 Dec)": "#1a9e4a",
           "6 Dec: before mesh change": "#7a7a7a", "7 Dec: after mesh change": "#c0392b"}

    def curve(run, rnd, way):
        leg = [m for m in moves if m["run"] == run and int(m["round"]) == rnd and int(m["way"]) == way]
        c = np.concatenate([[0], np.cumsum([abs(num(m["counts_arcsec"])) for m in leg])])
        a = np.concatenate([[0], np.cumsum([num(m["along_arcsec"]) or 0 for m in leg])])
        x = np.concatenate([[0], np.cumsum([num(m["across_arcsec"]) or 0 for m in leg])])
        return c, a, x

    plug = ["20261208-152129", "20261209-002113", "20261209-172251", "20261209-182517"]
    lab = {m["run"]: m["label"] for m in moves}

    # Figure 1: engagement on reversal, the end-plug series
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    for ax, way, title in ((axs[0], -1, "Reversal into motor minus (round 2)"),
                           (axs[1], 1, "Reversal into motor plus (round 2)")):
        for r in plug:
            c, a, _ = curve(r, 2, way)
            ax.plot(c, a, "-o", ms=3, color=col[lab[r]], label=lab[r])
        lim = max(ax.get_xlim()[1], 1)
        ax.plot([0, lim], [0, lim], ":", color="#bbb", lw=1, label="1:1 (no lost motion)")
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Motor motion counted since reversal (arcsec)")
    axs[0].set_ylabel("Tube motion, asked direction (arcsec)")
    axs[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Fig. 1. Engagement after a reversal at each end-plug setting (60 arcsec moves at 120 arcsec/s)", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig1-engagement.jpg", dpi=110)

    # Figure 2: zoom on the first 600 arcsec: the wrong-way swing
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, way, title in ((axs[0], -1, "Into motor minus"), (axs[1], 1, "Into motor plus")):
        for r in plug:
            for rnd, ls in ((2, "-"), (3, "--")):
                c, a, _ = curve(r, rnd, way)
                if len(c) > 1:
                    ax.plot(c, a, ls, marker="o", ms=2.5, color=col[lab[r]],
                            label=lab[r] if rnd == 2 else None)
        ax.set_xlim(0, 700)
        ax.set_ylim(-90, 300)
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(title + " (rounds 2 solid, 3 dashed)", fontsize=10)
        ax.set_xlabel("Motor motion counted since reversal (arcsec)")
    axs[0].set_ylabel("Tube motion, asked direction (arcsec)")
    axs[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Fig. 2. The first 700 arcsec after reversal: the wrong-way swing below zero", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig2-wrongway.jpg", dpi=110)

    # Figure 3: per-leg figures for every run (reversals only)
    order = [r[1] for r in RUNS]
    rev = [L for L in legs if L["is_reversal"] == "True"]
    fig, axs = plt.subplots(1, 3, figsize=(13, 8.5), sharey=True)
    for ax, key, t in ((axs[0], "lost_arcsec", "Lost motion"), (axs[1], "wrong_way_arcsec", "Wrong-way peak"),
                       (axs[2], "sideways_peak_arcsec", "Sideways peak (across the Dec line)")):
        for i, name in enumerate(order):
            for L in rev:
                if L["label"] == name and num(L[key]) is not None:
                    c = "#c0392b" if L["way"] == "-1" else "#2b7bd9"
                    ax.plot(num(L[key]), i, "o" if L["way"] == "-1" else "^", ms=5, alpha=0.8, color=c,
                            mfc="none" if L["engagement"] != "stable" else c)
        ax.set_title(t + " (arcsec)", fontsize=10)
        ax.grid(axis="x", color="#eee")
    axs[0].set_yticks(range(len(order)))
    axs[0].set_yticklabels(order, fontsize=8)
    axs[0].invert_yaxis()
    axs[0].plot([], [], "o", color="#c0392b", label="into motor minus")
    axs[0].plot([], [], "^", color="#2b7bd9", label="into motor plus")
    axs[0].legend(fontsize=8, loc="upper right")
    axs[0].plot([], [], "o", color="#777", mfc="none", label="not stable engagement, or too short to judge")
    axs[0].legend(fontsize=8, loc="upper right")
    fig.suptitle("Fig. 3. Every reversal measured, by run. 6-7 Dec mesh runs use 30 arcsec moves; the fast run 300 arcsec moves at 600 arcsec/s.\n"
                 "Hollow: no stable engagement (let go, never engaged, or a 3-move leg): not a lost-motion measurement", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig3-every-reversal.jpg", dpi=110)

    # Figure 4: drift round by round, untouched within each run
    fig, ax = plt.subplots(figsize=(8, 4.2))
    col["Plug firm, full run (10 Dec)"] = "#1a9e4a"
    col["Block: middle, full run (11 Dec)"] = "#8e44ad"
    for r in plug[:3] + ["20261210-205740", "20261211-050902"]:
        for way, mk in ((-1, "o"), (1, "^")):
            pts = [(int(L["round"]), num(L["lost_arcsec"])) for L in rev
                   if L["run"] == r and int(L["way"]) == way and num(L["lost_arcsec"]) is not None]
            ax.plot(*zip(*pts), "-" + mk, color=col[lab[r]], ms=5, label=f"{lab[r]}, {'minus' if way < 0 else 'plus'}")
    ax.set_xlabel("Round within the run (nothing touched between rounds)")
    ax.set_ylabel("Lost motion (arcsec)")
    ax.legend(fontsize=7, ncol=2)
    ax.set_title("Fig. 4. Lost motion round by round in the five full-length runs (first leg of each left out)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig4-drift.jpg", dpi=110)

    # Figure 5: the sideways trace through a reversal
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, way, title in ((axs[0], -1, "Into motor minus (round 2)"), (axs[1], 1, "Into motor plus (round 2)")):
        for r in plug:
            c, _, x = curve(r, 2, way)
            ax.plot(c, x, "-o", ms=3, color=col[lab[r]], label=lab[r])
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Motor motion counted since reversal (arcsec)")
    axs[0].set_ylabel("Tube motion across the Dec line (arcsec)")
    axs[0].legend(fontsize=8)
    fig.suptitle("Fig. 5. Movement perpendicular to the Dec line during take-up", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig5-sideways.jpg", dpi=110)

    # Figure 6: mesh change, before and after (30 arcsec moves)
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, (rnd, way), title in ((axs[0], (1, -1), "Round 1, into motor minus"),
                                  (axs[1], (2, 1), "Round 2, into motor plus")):
        for r in ("20261206-152245", "20261207-125315"):
            c, a, _ = curve(r, rnd, way)
            ax.plot(c, a, "-o", ms=2.5, color=col[lab[r]], label=lab[r])
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Motor motion counted since reversal (arcsec)")
    axs[0].set_ylabel("Tube motion, asked direction (arcsec)")
    axs[0].legend(fontsize=8)
    fig.suptitle("Fig. 6. The 7 Dec mesh change (worm set deeper, gear give removed), 30 arcsec moves", fontsize=11)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig6-mesh.jpg", dpi=110)

    # Figure 7: the worm block, stable engagement against catch then let go
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.6), sharey=True)
    seven = (("20261210-205740", "#7a7a7a"), ("20261211-021256", "#1a9e4a"), ("20261211-050902", "#8e44ad"),
             ("20261211-025423", "#d9822b"), ("20261211-034746", "#c0392b"))
    for ax, way, title in ((axs[0], -1, "Reversal into motor minus (round 2)"),
                           (axs[1], 1, "Reversal into motor plus (round 2)")):
        for r, cc in seven:
            c, a, _ = curve(r, 2, way)
            ax.plot(c, a, "-o", ms=3, color=cc, label=lab[r])
        lim = max(ax.get_xlim()[1], 1)
        ax.plot([0, lim], [0, lim], ":", color="#bbb", lw=1, label="1:1 (no lost motion)")
        ax.axhline(0, color="#999", lw=0.6)
        ax.set_title(title, fontsize=10)
        ax.set_xlabel("Motor motion counted since reversal (arcsec)")
    axs[0].set_ylabel("Tube motion, asked direction (arcsec)")
    axs[0].legend(fontsize=8, loc="upper left")
    fig.suptitle("Fig. 7. The worm block, 10-11 Dec: stable engagement at the best settings against catch then let go either side", fontsize=10)
    fig.tight_layout()
    fig.savefig(out / "dec-brief-fig7-block.jpg", dpi=110)


if __name__ == "__main__":
    if sys.argv[1] == "build":
        build(sys.argv[2])
    else:
        plot(sys.argv[2] if len(sys.argv) > 2 else ".")
