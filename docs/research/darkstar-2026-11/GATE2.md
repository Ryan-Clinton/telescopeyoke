# Gate 2: benchmark and experimental readiness (30 November 2026)

**Corrected 30 November after review; where it differs, HYPOTHESES' superseding notes are the current
reading.** In short: the stars finding stands and is now by projection on exact truth; finding 4's
65% filament loss is replaced (faint filaments are mostly kept, bright narrow ones are not);
finding 5 is withdrawn for genuine stars (open); finding 1's "nebula knots" is partly inference.
Closed here: G2-01 (notices), 02 (relabelled; known-truth scenes), 03, 04, 05, 06 (wording), 07 (classified; independent
generator outstanding), 08 (D74), 09, 10 (wording; exact tiles outstanding), 11, 13 (A to D), 14 (scenes publishable).
12 is measured but not mapped. Not done: a real sparse and bright field control, saturated and blended
sets, the graphical tool, paired instrumented tracking.

| Requirement | State | Evidence (in `experiments/phase1-instrument/`) |
|---|---|---|
| Instrument neutral | done, 17 byte-identical to unmodified; the other 71 equal the kept scores (no unmodified output was kept to compare bytes) | `PROTOCOL.md`, `records/` |
| Arrays and inference parameters kept | done; arrays on the desktop, parameters in the records | `records/`, `stages.py` |
| Star scoring examined | done: worst tenth reads 100% on a perfect remover | `MEASURES.md` |
| Per-star catalogue | done, all 88; final stage equals star_scores | `catalogues/`, `stages.json`, `stages71.json` |
| Positive and negative controls | done on one field (D78); known blind spots listed | `controls.json`, `MEASURES.md` |
| Filament measure calibrated | done for partial loss, offset, rescale, copy, mixed signs; width 2.5, 5, 10 and two heights; **not** orientation separately | `linemeasure-*.json` |
| Glow measure | done: exact for partial loss, an offset of 0.01 reads 126% (level shift must be reported with it) | `glowcontrol.json` |
| Synthetic protocol | done, three kinds made | `SYNTHETIC.md`, `synthfield.py` |
| Manifests | done; validation sets unopened | `manifests/` |
| Entry point, provenance | done; `stars.py` still loaded by text, refused unless its hash matches | `dsresearch.py`, `SOURCES.sha256` |
| Harness and logs | done | `records/*.log` |

## What Phase 1 found

1. **The kept worst-tenth score is broken** (it counts nebula knots as stars), so the 15
   comparative failures do not stand as Dark Star failures. The failing stacks' wide objects carry
   nearly all of it; the three sheets looked at by eye (24 left objects) are nebula at the centre.
2. **Dark Star does leave real, faint stars, and more on brighter sky.** Stars of known place and
   the field's own shape, planted in 16 real inputs (second version; the first failed its controls
   and is rejected): share left over half, median of the fields, by height 0.03 / 0.06 / 0.12 /
   0.25: 39% / 15% / 2% / 0%. By local-sky third (darkest to brightest) at 0.03: 7%, 25%, 76%; at
   0.06: 0%, 3%, 37%. The old passes show it too (IC 1848 79% at 0.03): it is not what separated
   the 15. Both controls met the rule written first; AM157 had too few isolated stars.
3. **Same on a fully synthetic field** (nobody's data): at three nebula levels, stars of height
   0.02 to 0.05 keep over half in 5%, 52%, 92%; bright ones are removed at every level
   (`synthsplit.json`). The stretch branch changes between level 1 and 2, so cause is not shown.
4. **It keeps a median 65% of a planted 2.5 px filament** (17 stacks, 30% to 114%), a real loss
   after taking off the level beside it; 39%, 39%, 95% on the synthetic fields.
5. The residue is in the network's output, not the inverse stretch. The command line sends a mono
   image down the hybrid colour path (H-PATH, untested).

## Limits

- The star test was checked on 71 stacks that were all old passes: its predictions 1 and 3 held
  but 1 was nearly guaranteed and 2 had no cases. The stamps were looked at for 3 stacks only.
- Planted stars and filaments go in after our stretch and the denoise, so they do not test those.
  Heights are Dark Star's input units; a 0.03 star may be fainter than anyone would see.
- All of it is development data. Whether faint-star residue is a defect or the model's stated
  limit is not established. Nothing has gone upstream.
- One run (D29 "L", filament height 10) failed on GPU memory while another job used it; recorded,
  then rerun. The first D29 instrumented run's arrays were deleted (early version; its output
  remains and is the base run in the filament series). `dsresearch.py` was extended between runs
  (input sets); `SOURCES.sha256` is the final code only.
- Not done: unmodified-suite bytes for the 71, the graphical tool, mono path, all of Phase 2.

## Proposed first in Phase 2

Star contrast against local sky and stretch branch, crossed (forced branch; the synthetic fields);
`mono_per_channel`; then the preparation ablation. The floor and fill questions fold into the
first.

**Correction, 30 November:** 'validation sets unopened' is wrong, see `manifests/validation.json`: they were opened on 27 November. None is reserved now.
