"""Phase 1: the residue split by width, from the per-star catalogues (catalogues/*.csv).

An object is "star-like" when its width (find_stars' FWHM) is at most 1.5 times the median width
of the field's 50 tallest objects. The 1.5 was chosen after the stamp sheets were seen: this
describes these 17 stacks and tests nothing. Writes starlike.md.
"""
import csv
from pathlib import Path
import numpy as np

HERE = Path(__file__).parent
out = ["# Residue by width", "", "From `catalogues/` by `starlike.py`. Star-like: FWHM at most 1.5 x the median of the",
       "field's 50 tallest objects (cut chosen after looking). Final output against the frozen input.", "",
       "| Stack | Objects | Star-like | All: median, 90th | Star-like: median, 90th | Wider: median, 90th |",
       "|---|---|---|---|---|---|"]
for f in sorted((HERE / "catalogues").glob("*.csv")):
    rows = [r for r in csv.DictReader(open(f)) if r["valid"] == "True"]
    h, w, left = (np.array([float(r[k]) for r in rows]) for k in ("height", "fwhm", "left_final"))
    ref = float(np.median(w[np.argsort(-h)[:50]])); s = w <= 1.5 * ref
    q = lambda x: f"{100 * np.median(x):.1f}%, {100 * np.percentile(x, 90):.1f}%" if len(x) else "none"
    out.append(f"| {f.stem} | {len(rows)} | {int(s.sum())} (width {ref:.1f} px) | {q(left)} | {q(left[s])} | {q(left[~s])} |")
(HERE / "starlike.md").write_text("\n".join(out) + "\n")
print("\n".join(out))
