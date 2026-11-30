# Phase 2: why. Written 30 November 2026, before any Phase 2 run. Development data only.

`runner.py` (suite's Python) calls the engine's own functions on the true 2-D mono path: pad 64,
stretch or not, the mono model in tiles, inverse, crop. `auto` must be byte-identical to the
engine's own output before anything else is read. Measures: projection on the exact part
(`synth2.py`), in the final image and, as "network", on the tiles' stitched output in the network's own
domain, where the truth is the same stretch applied to the truth.

1. **Branch x background.** synth2 scenes, forced stretch on and off.
   If the branch matters: at the same scene, faint stars (0.02 to 0.1) differ by 15 points or more. If
   background matters under both: they rise with nebula level under both.
2. **Pedestal.** Scene level 0.03 with 0, 0.1, 0.2 added. Forced on must give the same network
   input but for clipping (the minimum is subtracted), so the same result. Forced off: if the level itself
   matters, faint stars are left more with the pedestal.
3. **Inverse.** suite's inverse (median of the output) against the exact inverse (the forward's
   own constants). Stage table: network against final. If the inverse causes loss or residue, the final differs from the network
   by 5 points or more.
4. **Contrast.** One scene, stars' heights over local level: is left a function of height alone, of
   local level alone or of both. Read from the per-source table.
5. **Morphology.** Elongated Gaussians, FWHM 5.9 px, length over width 1, 2, 4, 8, 20, heights 0.05, 0.1, 0.2, 0.4, on nebula
   0.1, plus 11.8 px wide: kept by shape and height. Prediction from phase 1: round removed, kept rises with length.
6. **Context.** The central 400 px of one scene inside surroundings from the 0.03 or 0.25
   scene, branch off: same stars, different surroundings. If far context matters, stars in the centre differ by 10 points or more.
   And the whole image shifted by 37 px: differences are the tiling's.
7. **Preparation.** 6 real stacks, field-shaped stars planted in the LINEAR stack at 10, 30, 100, 300 times its noise, before
   everything; four preparations: A linear scaled 0..1, B our stretch, C denoised linear scaled, D denoised and
   stretched (the kept chain). Paired with and without; left by projection in that preparation's own domain
   and, for B and D, after undoing our stretch.

No result is turned into a setting here. A cause is named only where a controlled change moved it.
