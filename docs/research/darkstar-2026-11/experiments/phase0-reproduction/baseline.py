"""Phase 0 baseline: every stack Dark Star has been scored on, from the kept scores only.

Reads kept-scores/chain-scores*.json (copied unchanged from the desktop's
~/telescopeyoke-laptop/freetools/stars/ on 29 November 2026) and writes baseline.json and
baseline.md. Nothing is rerun. A stack fails, on Dark Star's own output ("unscreen", before our
blend), by the rule added on 25 November 2026: more than 10 points more of a star's light left
than our own removal, for all stars or for the worst tenth.

Input types come from the private register and the inputs' own headers (read 29 November 2026):
the D sets are colour sensors split into channels; the AM sets are mono narrowband masters
(ASI1600MM, ASI2600MM, ASI294MM in their headers, or a single-filter master named so); the owner's
are the owner's 183 camera (the 183M where the header says; see `camera` below).
"""
import json
from pathlib import Path

HERE = Path(__file__).parent
DUAL = {"D07", "D18", "D37", "D41", "D43", "D49", "D65", "D74", "D78"}    # dual-band filters (register)
# D07, D28 and D29: the contributors did not name the field; each is its own group until plate-solved.
TARGET = {"D07": "D07 field (not named)", "D18": "NGC 7822", "D28": "D28 field (galaxies, not named)",
          "D29": "D29 field (a planetary nebula, not named)", "D31": "M101",
          "D37": "Sh2-124", "D40": "North America", "D41": "Monkey Head", "D43": "Running Chicken", "D44": "M42",
          "D49": "California", "D56": "Crescent and Sadr", "D57": "M81/M82", "D65": "Elephant's Trunk",
          "D72": "Rosette", "D74": "Tarantula", "D78": "M42",
          "AM152": "LMC", "AM154": "Eta Carinae", "AM157": "IC 1318", "AM160": "SMC", "AM161": "Sh2-308",
          "AM199": "NGC 7822", "AM203": "Sh2-101", "AM207": "Sh2-114", "AM229": "Sh2-133", "AM91": "Heart",
          "AMX06c7c9ab": "IC 2944", "AMX0aa3face": "NGC 6188", "AMX1d91df12": "NGC 6188",
          "AMX433e8cd4": "Tarantula", "AMX7ccb9110": "NGC 6164", "AMX7da80fdf": "NGC 6164",
          "AMX933b6ee7": "Sh2-173", "AMXd3f8fd26": "Eta Carinae", "AMXd44b69b1": "NGC 6188", "AMXebebcf00": "Dark Wolf"}
# Targets that share sky, for resampling by region: a stack's group is its target unless named here.
GROUP = {"Tarantula": "LMC", "LMC": "LMC", "NGC7000": "North America", "IC 1318": "Sadr region",
         "Crescent and Sadr": "Sadr region", "M31x": "M31", "M31P2": "M31", "M31P7": "M31", "M33d": "M33",
         "IC405x": "IC 405", "IC1848": "Heart and Soul", "Heart": "Heart and Soul"}


def kind(stem):
    head = stem.split("-")[0]
    if head.startswith("D"):
        return head, ("colour camera, dual-band channel" if head in DUAL else "colour camera, broadband channel")
    if head.startswith("AM"):
        return head, "mono narrowband master"
    return head, "owner's 183 camera"


rows = {}
for f in sorted((HERE / "kept-scores").glob("chain-scores*.json")):
    for stem, methods in json.loads(f.read_text()).items():
        if stem in rows:
            continue                      # chain-scores.json and -v3 hold the same five
        ours, raw, blend = (methods.get(k) for k in ("ours-after-graxpert", "graxpert-darkstar-unscreen",
                                                       "graxpert-darkstar-blend"))
        head, k = kind(stem)
        fail = (raw["star_left"] - ours["star_left"] > 0.10) or (raw["worst_tenth_left"] - ours["worst_tenth_left"] > 0.10)
        blend_fail = ((blend["star_left"] - ours["star_left"] > 0.10)
                      or (blend["worst_tenth_left"] - ours["worst_tenth_left"] > 0.10))
        add = methods.get("graxpert-darkstar-additive")
        rows[stem] = {"file": f.name, "set": head, "target": TARGET.get(head, head), "group": GROUP.get(TARGET.get(head, head), TARGET.get(head, head)), "kind": k,
                      "ours": ours, "darkstar": raw, "blend": blend, "fails": fail, "blend_fails": blend_fail,
                      "additive_same": None if add is None else all(abs(add[x] - raw[x]) < 1e-9 for x in raw)}

summary = {}
for r in rows.values():
    s = summary.setdefault(r["kind"], {"stacks": 0, "failed": 0, "targets": set(), "failed_targets": set()})
    s["stacks"] += 1; s["targets"].add(r["target"])
    if r["fails"]:
        s["failed"] += 1; s["failed_targets"].add(r["target"])
summary = {k: {**v, "targets": len(v["targets"]), "failed_targets": sorted(v["failed_targets"])} for k, v in summary.items()}

(HERE / "baseline.json").write_text(json.dumps({"rows": rows, "summary": summary}, indent=1))

pct = lambda x: f"{100 * x:.1f}%"
out = ["# Phase 0 baseline (from the kept scores, nothing rerun)", "",
       "Fail: Dark Star's own output leaves more than 10 points more of a star's light than our removal,",
       "for all stars or the worst tenth. Run by `baseline.py`.", "",
       "| Input type | Stacks | Failed | Targets | Failed targets |", "|---|---|---|---|---|"]
for k, v in sorted(summary.items()):
    out.append(f"| {k} | {v['stacks']} | {v['failed']} | {v['targets']} | {', '.join(v['failed_targets']) or 'none'} |")
out += ["", "| Stack | Target | Type | Ours: all, worst tenth | Dark Star alone | Blended | Line kept (alone, blended) | Fails alone | Fails blended | Additive same |",
        "|---|---|---|---|---|---|---|---|---|---|"]
for stem, r in sorted(rows.items(), key=lambda kv: (kv[1]["kind"], kv[0])):
    o, d, b = r["ours"], r["darkstar"], r["blend"]
    out.append(f"| {stem} | {r['target']} | {r['kind']} | {pct(o['star_left'])}, {pct(o['worst_tenth_left'])} | "
               f"{pct(d['star_left'])}, {pct(d['worst_tenth_left'])} | {pct(b['star_left'])}, {pct(b['worst_tenth_left'])} | "
               f"{pct(d['line_kept'])}, {pct(b['line_kept'])} | {'**yes**' if r['fails'] else 'no'} | "
               f"{'yes' if r['blend_fails'] else 'no'} | {'' if r['additive_same'] is None else r['additive_same']} |")
(HERE / "baseline.md").write_text("\n".join(out) + "\n")
print("\n".join(out[:14]))
