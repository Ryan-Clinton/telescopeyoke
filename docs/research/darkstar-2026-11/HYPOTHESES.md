# Hypothesis register

Each question in `docs/darkstar-crowded-fields-plan.md`, with its status and the evidence. Status:
open, weakened, supported, ruled out (for the runs measured), or moved. Nothing here is a
conclusion about Dark Star in general.

| ID | Question | Status | Evidence |
|---|---|---|---|
| H-WRAP | The fault is TelescopeYoke's wrapper, FITS writing or denoise | **ruled out** for the 6 stacks rerun | The suite's own command line on the same input reproduces every kept score to the third decimal (DS-P0-REPRO-001) |
| H-CAMERA | The failures come from colour-camera channel data | **weakened** | 9 of 20 native-mono narrowband masters fail too, including mono Tarantula and NGC 7822; colour dual-band 4 of 21, colour broadband 2 of 32 (DS-P0-BASE-001). Not closed: the mono and colour sets differ in rig, field and depth |
| H-EDGE | Black uncovered edges move the stretch decision | **weakened for D74** | The D74 stack Dark Star was given has no uncovered pixels (already cropped) and took the stretch branch (DS-P0-BRANCH-001). Across all 88, only D43 has a notable uncovered share (6%), and it passes (DS-P0-BRANCH-002) |
| H-MINPIX | One very low pixel moves the decision | open | The asinh stretch maps everything below sky minus 3 sigma to 0; D74's input has no pixel at 0 and its minimum is 0.064. To test in Phase 2 |
| H-BRANCH | Failing stacks took a different stretch branch from passing ones | **weakened** | 13 of 60 stretched stacks fail, 2 of 28 unstretched (DS-P0-BRANCH-002); the branch does not separate them. Forcing it is still Phase 2 |
| H-FLOOR | Frames with no dark sky (input floor well above zero, nebula filling the frame) fail | **new, associated** | Input minimum 0.045 or more: 10 of 18 fail; below: 5 of 70 (DS-P0-BRANCH-002). Cut chosen after looking; confounded with field type. First Phase 2 test |
| H-INVERSE | The inverse stretch, built from the output's median, damages the result | open | Code unchanged in 2.1.1. Phase 2, without the network |
| H-PREC | Half precision causes it | **ruled out** for every kept run | Autocast only on compute capability 8.0 or newer; the GTX 1080 is 6.1. GPU and CPU (FP32) outputs differ by at most 3e-5 (DS-P0-REPRO-001) |
| H-MODE | The extraction mode changes the starless result | **ruled out** | Read only for the stars-only output (1.24.8 and 2.1.1); identical scores in both modes on 10 stacks (DS-P0-BASE-001) |
| H-VERSION | The current release behaves differently | **ruled out** for the 6 stacks | Same weights (SHA-256), same stretch code, same scores; outputs at most 1.3e-5 apart (DS-P0-V211-001) |
| H-CONTEXT | Tile-wide context (attention) | open | Phase 2 |
| H-ENVELOPE | Selective (worst tenth) and whole-image failures differ | open, sharpened | Most failures are selective: typical stars removed, the worst tenth left (D78 0.3% and 98%; AM199 1.6% and 102%). Only the Tarantula fails broadly (D74 94%, mono 26%) |
| H-BLEND | Our blend adds to the failure | **supported, ours** | D31: Dark Star alone leaves 29 to 31% of the worst tenth in B and G (ours 14 to 17%: a Dark Star failure too) and 19% in L (a pass); the blend leaves 40 to 65% in all three (DS-P0-BASE-001). Outside this plan; ours to fix in `freetools.py` (not yet done) |
