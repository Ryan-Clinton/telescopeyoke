"""Phase 1: PROTOCOL.md's three predictions on the 71 stacks that did not choose the star test. Writes heldcheck.md."""
import csv, json
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent; P0 = HERE.parent / "phase0-reproduction"
used = set(json.loads((P0 / "frozen-v1248.json").read_text())); br = json.loads((P0 / "branch.json").read_text())
rows, hi, lo, p2 = [], [], [], []
for f in sorted((HERE / "catalogues").glob("*.csv")):
    if f.stem in used:
        continue
    r = [x for x in csv.DictReader(open(f)) if x["valid"] == "True"]
    h, w, left = (np.array([float(x[k]) for x in r]) for k in ("height", "fwhm", "left_final"))
    s = w <= 1.5 * np.median(w[np.argsort(-h)[:50]])
    p90 = float(np.percentile(left[s], 90)); worst = float(np.percentile(left, 90)); wide = float(np.median(left[~s])) if (~s).any() else None
    rows.append((f.stem, len(r), p90, worst, wide, float(np.mean(~s))))
    (hi if br[f.stem]["denoised"]["min"] >= .045 else lo).append(float(np.mean(~s)))
    if worst > .5:
        p2.append((f.stem, worst, wide))
over = [(a[0], round(a[2], 3)) for a in rows if a[2] > .1]
out = ["# The star test on the other 71 stacks", "", f"Stacks: {len(rows)}.",
       f"1. Star-like 90th percentile at most 10% in all: **{'held' if not over else 'failed'}**; over it: {over or 'none'}.",
       f"2. Worst tenth over 50%: {len(p2)} stacks; wider objects' median over 50% in {sum(1 for x in p2 if x[2] and x[2] > .5)}: {[(a, round(b, 2), round(c, 2) if c is not None else None) for a, b, c in p2]}.",
       f"3. Mean wide share: floor 0.045 or more {np.mean(hi):.3f} ({len(hi)} stacks), below {np.mean(lo):.3f} ({len(lo)} stacks): **{'held' if np.mean(hi) > np.mean(lo) else 'failed'}**."]
(HERE / "heldcheck.md").write_text("\n".join(out) + "\n"); print("\n".join(out))
