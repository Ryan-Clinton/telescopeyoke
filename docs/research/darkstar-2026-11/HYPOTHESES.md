# Hypothesis register

Each question in `docs/darkstar-crowded-fields-plan.md`, with its status and the evidence. Status:
open, weakened, supported, ruled out (for the runs measured), or moved. Nothing here is a
conclusion about Dark Star in general.

| ID | Question | Status | Evidence |
|---|---|---|---|
| H-WRAP | The fault is in how TelescopeYoke's wrapper runs the suite | **ruled out** for the 6 stacks rerun | The suite's own command line on the same prepared input reproduces the kept star scores and dark-patch measure (DS-P0-REPRO-001). Says nothing about how that input was prepared: see the next three |
| H-FITS | How the input FITS is written (type, scaling, header) matters | open | Both the wrapper and `repro.py` wrote it the same way (astropy, float32, no scaling); not varied yet |
| H-DENOISE | GraXpert's denoise, before Dark Star, contributes | open, **evidence for testing** | D74 "Ha": input minimum 0.038 without the denoise, 0.064 with it, so the denoise alone moves it across the floor cut (`branch-D74.json`). Test: Dark Star on the four failures and two passes with and without the denoise, linear and stretched (four inputs each) |
| H-PREP-STRETCH | Our asinh stretch, before Dark Star, contributes | open | Same test as H-DENOISE |
| H-CAMERA | The failures come from colour-camera channel data | **weakened** | 9 of 20 native-mono narrowband masters fail too, including mono Tarantula and NGC 7822; colour dual-band 4 of 21, colour broadband 2 of 32 (DS-P0-BASE-001). Not closed: the mono and colour sets differ in rig, field and depth |
| H-EDGE | Black uncovered edges move the stretch decision | **weakened for D74** | No zero-valued or non-finite pixels in D74's linear stack (the measure is that proxy: no coverage or weight map came with the set, and a partly covered pixel would not show) and took the stretch branch (DS-P0-BRANCH-001). Across all 88, only D43 has a notable uncovered share (6%), and it passes (DS-P0-BRANCH-002) |
| H-MINPIX | One very low pixel moves the decision | open | The asinh stretch maps everything below sky minus 3 sigma to 0; D74's input has no pixel at 0 and its minimum is 0.064. To test in Phase 2 |
| H-BRANCH | Failing stacks took a different stretch branch from passing ones | **weakened** | 13 of 60 stretched stacks fail, 2 of 28 unstretched (DS-P0-BRANCH-002); the branch does not separate them. Forcing it is still Phase 2 |
| H-FLOOR | The input's numerical floor itself matters | **new, associated** | Input minimum 0.045 or more: 10 of 18 fail; below: 5 of 70 (DS-P0-BRANCH-002); it holds within mono (8 of 12 against 1 of 8) and colour dual-band (2 of 3 against 2 of 18). Cut chosen after looking, stacks not independent. Dark Star subtracts the minimum before its stretch, so a pure offset may never reach the network: the floor may stand for something else. Test: a constant added, the minimum subtracted, one pixel changed; and the floor as a continuous measure beside low percentiles, spread, sky noise, near-black share, nebula coverage, star density and width |
| H-FILL | Frame-filling diffuse emission (no dark sky), not the number, matters | new | Confounded with H-FLOOR in every stack so far. Test: the same failing stack with dark sky added round it |
| H-INVERSE | The inverse stretch, built from the output's median, damages the result | **weakened** | It moves the residue by a few points; the residue is in the network's output (DS-P1-STAGE-001). Its effect on nebula not yet measured. Was: | Code unchanged in 2.1.1. Phase 2, without the network |
| H-PREC | Half precision causes it | **ruled out** for every kept run | Autocast only on compute capability 8.0 or newer; the GTX 1080 is 6.1. GPU and CPU (FP32) outputs differ by at most 3e-5 (DS-P0-REPRO-001) |
| H-MODE | The extraction mode changes the starless result | **ruled out** | Read only for the stars-only output (1.24.8 and 2.1.1); identical scores in both modes on 10 stacks (DS-P0-BASE-001) |
| H-VERSION | The current release behaves differently | **ruled out** for the 6 stacks | Same weights (SHA-256), same stretch code, same scores; outputs at most 1.3e-5 apart (DS-P0-V211-001) |
| H-CONTEXT | Tile-wide context (attention) | open | Phase 2 |
| H-ENVELOPE | Broad, bright-star and selective failures differ | open, sharpened | Broad: typical stars left (only the Tarantula: D74 94%, mono 26%). Bright-star: the brightest 20 left too (AM154 90%, AM157 97%, AM91 100%). Selective: typical and brightest removed, another subset left (AM199 2.5% brightest, 102% worst tenth; D78 3%, 98%). From aggregates; needs the per-star catalogue (positions, flux in and out, local sky, width, saturation, tile) kept from Phase 1 |
| H-BLEND | Our blend adds to the failure | **supported, ours** | D31: Dark Star alone leaves 29 to 31% of the worst tenth in B and G (ours 14 to 17%: a Dark Star failure too) and 19% in L (a pass); the blend leaves 40 to 65% in all three (DS-P0-BASE-001). Outside this plan; ours to fix in `freetools.py` (not yet done) |
| H-STRUCTURE | Dark Star's own output weakens faint non-stellar structure, or the line measure mixes structure with an overall intensity change | **supported: real loss** | The measure is exact for partial loss but an offset biases it; the local version corrects that (DS-P1-CTRL-001). On Dark Star's real runs the two agree and the level shift is small: it keeps a median 65% of a 2.5 px filament (17 stacks); width has no uniform effect (DS-P1-LINE-001). Planted lines are synthetic: real filaments not yet measured |
| H-MEASURE | The failures are in our measure: the star finder counts compact nebula as stars, and Dark Star rightly keeps it | **supported in part, on 17 stacks** | Most of the wide objects counted are nebula, but small real stars visibly remain on bright nebula in several sheets, and the finder's 300-object limit and the width cut can miss them: a real failure on faint stars is NOT ruled out. By eye on three stacks' 48 stamps; by width on all 17: star-like objects are removed in every failure, the residue is all in wider objects (DS-P1-STAR-001). Not yet: a star test fixed in advance and checked on stacks not used to choose it, and the same on the other 71 stacks. If it holds, the 15 "comparative failures" are not Dark Star's, and our own removal scored better by taking out nebula |
| H-PATH | The command line's hybrid path for mono data (colour model on grey channels, first channel kept) differs from the graphical tool's mono path | new | The command line takes the hybrid path for mono (DS-P1-INST-001); D31 B: colour model leaves 54% of the worst tenth, mono model 26% (`stages.json`). The graphical path not yet run; `--darkstar-processing-path mono_per_channel` is the cheap test |
| H-FAINT | Dark Star leaves faint stars, more where the local sky is bright (low star-to-sky contrast) | **supported** (planted stars, 16 real fields and synthetic) | DS-P1-PLANT-002, DS-P1-SYNTH-001. Cause (branch, contrast, context) open |

## Superseding notes, 30 November 2026 (after gate 2's review; the rows above stay as written)

The kept worst-tenth and brightest-20 scores count nebula knots as stars, so anything resting on
the 15 failures is suspended, not supported:

- **H-FLOOR, H-FILL, H-CAMERA, H-BRANCH, H-ENVELOPE, H-EDGE, H-BLEND**: their evidence used those
  scores. The 0.045 cut is retired as an explanation of genuine star residue; the association may be
  the benchmark's contamination. H-FAINT's dependence on local sky is separate evidence, not joined to it.
- **H-INVERSE**: open for stars and structure. What was shown is that the detected objects' response is
  already there before the inverse stretch, not that genuine star residue is. Paired instrumented
  planted runs are needed (Phase 2).
- **H-MEASURE**: the score failing a perfect remover is shown. That all 159 unmatched objects were knots
  is not: some may be real stars. The width cut is a star-like selection, not a star classifier.
- **H-STRUCTURE**: attenuation of a planted filament's local amplitude, not yet physical loss. By noise
  (high-pass, 6 stacks) the faint ones are mostly kept (median 95% and 98% at 3 and 10 times the noise) and
  the bright ones are not (60% at 30 times, 7 of 18 under half); on exact-truth scenes 92%, 87% and 13% at heights 0.03, 0.06, 0.15.
  The earlier "65%" planted at 5 times the whole image's variation, up to 22 times the real noise: not faint. 2.5 px was sigma (FWHM 5.89).
- **H-FAINT**: supported, by projection: planted real fields over half left 40/17/2/0% (by sky third at 0.03: 8, 29, 77%),
  and no different for isolated injections. On exact-truth scenes faint stars are kept more as the nebula brightens
  (0.02 to 0.05: 11 to 12% over half, then 62 to 69%, then 88 to 98%).
- **New, H-MORPH**: round knots as wide as stars are removed like stars of the same height (kept median at 0.05 to 0.1:
  3 to 4%, 10 to 14%, 59 to 80% at the three nebula levels); a trade-off between removing and preserving, to be mapped.
- **H-PATH**: measured. `mono_per_channel` and the engine on a true 2-D plane are byte-identical on 7 stacks; both differ from the command
  line's default (largest pixel difference 0.05 to 0.43) and leave slightly fewer faint stars (9 scenes: none more). Colour-only leaves fewer faint stars on most scenes, more at 8 px (74% against 67%) and keeps bright-nebula knots
  less. Mono input is identical in all three channels at every forward pass (D74). No variant is chosen; the graphical tool is not run.

## After Phase 2 (30 November 2026)

H-INVERSE: ruled out as the cause of faint stars in these tests. H-DENOISE, H-PREP-STRETCH: not causes. H-BRANCH: minor, on dark scenes.
H-FLOOR: brightness alone does nothing (pedestal). H-FAINT: local texture moves it in synthetic scenes. H-CONTEXT: no evidence, not excluded. H-MORPH: roundness is not what separates.
