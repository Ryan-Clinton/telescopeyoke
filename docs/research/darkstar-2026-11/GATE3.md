# Gate 3: root cause (30 November 2026)

Predictions were written first (`experiments/phase2/PROTOCOL.md`). Development data only; nothing
was turned into a setting. 119 engine runs, none failed; `auto` matches the engine byte for byte on
the 9 scenes.

| Question | Prediction | Result | Reading |
|---|---|---|---|
| Stretch branch (forced on, off) | 15 points or more on faint stars | only at nebula 0.03 (8 to 9% on, 30 to 32% off); elsewhere -9 to +9 points | **not the main cause**; an effect on the darkest scenes |
| Added pedestal 0.1, 0.2 | off: more left if level matters | 30%, 34%, 32% of the faintest; on: 8% throughout | **level alone does not matter**. (Forced on, the network input differs by up to 0.03 and 0.06 at some pixels: clipped stars.) |
| Inverse: suite's against exact | differs 5 points or more | within 3 points; the network's own output gives the final shares within 6 points, except the darkest scenes | **not the cause** for stars here |
| Real planted stars, network against final (6 stacks) | not predicted | within 5 points; per-star median difference at most 0.017 | same, on real stacks |
| Brightness against texture, 2 x 2 (two seeds) | texture | **mean 0.03 or 0.25 at spread 0.015: 7 to 9% left (stretch on), 32 to 33% (off); at spread 0.125: 57 to 94% (on), 67 to 97% (off)** (faintest stars) | **local texture, not brightness**. Mean adds something at high spread (0.57 to 0.82). at 0.03 with spread 0.125 much of the nebula is cut off at zero, so that field's texture is not the same |
| Which texture | not predicted | texture under 8 px removed: 0.05 to 0.1 stars fall from 52 to 70% left to 8 to 19%; faintest unchanged (84 to 93%). Only it kept: 50 to 70% | fine texture hides mid-height stars; broad structure also matters for the faintest |
| Shape | round removed, kept rises with length | **wrong**: at height 0.1 and over, nearly everything up to 20 times as long as wide is removed (median kept under 0.32 in 5.9 and 11.8 px cases, 0.05 and 0.1 scattered) | contrast, not roundness, separates. 3 of each shape only, so each cell is noisy |
| Far context | centre stars differ 10 points | none seen, 10 stars; shift by 37 px changes a star's left by a median 0.02 (233 stars) | **no evidence for it; too few stars to exclude** |
| Preparation, 6 real stacks, stars at 10, 30, 100, 300 x noise in the linear stack | none | median over half left: linear 39, 11, 0, 0%; our stretch 33, 13, 2, 2%; denoised 22, 4, 0, 0%; both 20, 8, 3, 2% | **neither our stretch nor the denoise is the cause**; the denoise lowers it, mostly on D78 (52 to 5%) |

## What is established, and what is not

- **The network, not the stretch, inverse, branch or our preparation, leaves faint stars.** A controlled
  change of texture, at fixed brightness, moves the share from 7 to 9% to 57 to 94% (stretch on; 32 to 33% to 67 to 97% off) (two seeds). That is
  the cause in these synthetic scenes: star height against the local texture. On real stacks only the
  stage and the preparation are tested; that local texture drives it there is not shown.
- **It also removes structure**: bright narrow Gaussians of any length tried, and round knots like stars.
- IC 1848 left none of its planted stars at any preparation: its noise is high, so 10 times it is bright; not comparable.
- The two training seeds share a generator of mine; the network itself was not examined. Whether this is a defect or
  the trained model's trade-off is open. Nothing points to an engine fix; the mono path (H-PATH) is the only engine difference found.

## Limits

Noise-scaled heights in the preparation test differ from the earlier heights. Scenes are one random
field family, Moffat and Gaussian shapes, saturated and blended stars excluded. Prep tests pair w0 and w1 through a
denoise that is not bit-reproducible, so its run-to-run variation is in the differences. `prep.py`'s linear reading of B and D was dropped
before it ran. Not done: the graphical tool, exact tile weights, filament brightness against texture on real data, a second model or any candidate.
The validation sets are opened already (`manifests/validation.json`): none is reserved.

## Proposed

The evidence does not support changing Dark Star's code for faint stars; it supports reporting it as a limit and
choosing between: stop here and publish the benchmark; or test whether a local-contrast step before
the network (a candidate, gate 4) helps without eating knots and filaments. That is the owner's choice.
