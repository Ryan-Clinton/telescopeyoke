"""Phase 0: the stretch decision and the input's statistics against the failures.

Joins branch.json (from branch.py, run on the desktop over all 88 stacks) with baseline.json and
writes branch.md: every stack's input minimum, median, median minus minimum (Dark Star 1.24.8
stretches when it is under 0.125), uncovered share, and whether Dark Star alone failed, then
counts of failures each side of a few cuts. The cuts were chosen after looking at the data, so
they describe these 88 stacks and test nothing; counts are by stack, and stacks of one target are
not independent.
"""
import json
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).parent
b = json.loads((HERE / "branch.json").read_text())
rows = json.loads((HERE / "baseline.json").read_text())["rows"]

out = ["# Phase 0: Dark Star's stretch decision and the input's statistics", "",
       "From `branch.json` (the exact input Dark Star was given: GraXpert's denoise, then the asinh stretch)",
       "and `baseline.json`. Run by `branch_summary.py`. Cuts chosen after seeing the data: descriptive only.", "",
       "| Split | Fail below | Fail at or above |", "|---|---|---|"]
for key, cut in (("median_minus_min", 0.125), ("min", 0.045), ("median", 0.13)):
    lo = [s for s in b if b[s]["denoised"][key] < cut]; hi = [s for s in b if b[s]["denoised"][key] >= cut]
    f = lambda group: sum(rows[s]["fails"] for s in group)
    out.append(f"| input {key.replace('_', ' ')} at {cut} | {f(lo)} of {len(lo)} | {f(hi)} of {len(hi)} |")

targets = defaultdict(lambda: [0, 0])
for s in b:
    t = targets[(rows[s]["target"], b[s]["denoised"]["min"] >= 0.045)]; t[0] += rows[s]["fails"]; t[1] += 1
hi_t = {k[0] for k in targets if k[1]}; fail_t = {rows[s]["target"] for s in b if rows[s]["fails"]}
out += ["", f"By target: {len(hi_t)} targets have a stack with input minimum 0.045 or more; "
        f"{len(hi_t & fail_t)} of them fail somewhere. {len(fail_t - hi_t)} failing targets have none.", "",
        "| Stack | Target | Type | Min | Median | Median minus min | Dark Star stretched | Uncovered | Dark Star alone |",
        "|---|---|---|---|---|---|---|---|---|"]
for s in sorted(b, key=lambda s: b[s]["denoised"]["median_minus_min"]):
    d = b[s]["denoised"]; r = rows[s]
    out.append(f"| {s} | {r['target']} | {r['kind']} | {d['min']:.3f} | {d['median']:.3f} | {d['median_minus_min']:.4f} | "
               f"{'yes' if d['stretched_by_darkstar'] else 'no'} | {100 * b[s]['uncovered_linear']:.2f}% | "
               f"{'**fails**' if r['fails'] else 'passes'} |")
(HERE / "branch.md").write_text("\n".join(out) + "\n")
print("\n".join(out[:12]))
