# Image processing: what others have built, and the plan to benchmark against it

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`); the custom processing this page plans or measures was removed. Kept as history.

Written 10 December 2026. It follows the picture-code retirement (`retire-picture-code.md`). The
image tools' own command reference is `image-tools-reference.md`.

The objective is the best reliable, autonomous picture from our frames, using free tools. Where
`picture.py` stands: it uses Siril, GraXpert and StarNet. It keeps every registered frame. It
crops each filter to where 75% of its exposure reaches (`coverage()`, from Siril's registration
file). Our own code is for gaps the tools leave, and should be kept only where it is shown to be
better.

## What exists (read 10 December 2026: code and docs, none of it run)

| Project | What it is | Useful to us | Limits found |
|---|---|---|---|
| [autoSiril](https://github.com/jcdoll/autoSiril) (MIT, active to Oct 2026) | Python job runner over Siril (pysiril). Mono LRGB, HOO, SHO; multi-night; keeps intermediate stacks; VeraLux stretch, Silentium noise reduction and StarComposer | The closest to ours. Its narrowband order: cross-register the stacks with `-framing=min`, Siril `subsky` (polynomial, degree 2) on each filter, `linear_match` of OIII and SII to Ha over 0-0.20 only, `rgbcomp`, stretch, then background neutralisation by `linear_match` on background pixels only (0-0.25). Its config says there is no SPCC equivalent for narrowband, so it neutralises instead | Needs pysiril and its own VeraLux ports. Its crop is `-framing=min` only, with no coverage step |
| [Siril Astro Processor](https://github.com/portkeys/siril-astro-processor) | A Claude Code skill (one SKILL.md plus a command sheet) from the Chabot Space Center workshop's Siril tutorial | Its OSC handling is Siril's own: `-debayer` at convert or calibrate, chosen by the frame's BAYERPAT. It crops stacking edges before background extraction | Mainly a broadband OSC recipe; its crop coordinates are set by hand |
| [Multi-Filter Preprocessing Wizard](https://github.com/CottonKendy/Multi-Filter-Preprocessing-Wizard) | A 7,000-line Tk GUI driving Siril for mono multi-filter data | Its order: register every filter in one sequence, crop the registered sequence with `seqcrop`, then go on per filter | The crop is a rectangle drawn by a person; it is interactive, not autonomous |
| [Muphrid](https://github.com/Jomonsugi/muphrid) | An LLM agent with Siril, GraXpert and StarNet as tools: measurements, previews, checkpoints, rollback | The idea of judging each step by measurement and by looking. Its Bayer narrowband extraction (duo-band OSC) | Needs a paid LLM API key and runs as an agent; it is a different architecture from ours |
| [Photon Finish](https://github.com/ColinB-WB/photon-finish) | Finishing Seestar colour stacks with GraXpert, Siril and StarNet | Its checks of the finished picture (background, stars lost, colour) and its record of decisions | Only Seestar colour stacks |
| [astro-1](https://github.com/ohlee-one/astro-1) | A Python orchestrator with YAML profiles over Siril and GraXpert | Profiles per target type. Ha+OIII by `linear_match` (0 to 0.95 for faint OIII remnants) with a linked stretch | Star recombination unfinished; no mono multi-filter stacking |
| [astrolab](https://github.com/bscholer/astrolab) | A web app running a DWARF 3 and processing its frames | How a scope and its processing live together, with a local Gaia catalogue for solving | Tested on DWARF 3 data only |
| [astro_pipeline_lab](https://github.com/aousabdo/astro_pipeline_lab) | Siril `.ssf` scripts per target type (galaxy, nebula, cluster) | Linked autostretch, then `rmgreen` (0.5-0.7) after the stretch for OSC | OSC only; the stretch is left to a person |
| Siril's script catalogue: VeraLux Alchemy, NarrowbandNormalization, Statistical Stretch | Python scripts run inside Siril (sirilpy) | Alchemy normalises narrowband filters while still linear and mixes the palette: the problem the 9-10 December teal sky came from | Not yet read: they are in Siril's script repository, not the project repos above |

What they agree on, and what we had wrong or missing:
1. **Order:** crop the stacking edges first, then remove the background, then balance the
   filters while still linear, then stretch the combined image. Our 9 December pictures
   stretched each filter on its own, and their crop cut the wrong rows. Both are fixed or being
   tested now.
2. **Narrowband balance is a `linear_match` restricted to background-level pixels** (autoSiril,
   astro-1), not over the whole range. On 10 December I tried it over the whole range and
   over one sky box. Neither was the published method.
3. **OSC:** Siril debayers at calibration (`-debayer`). Our archive's colour-camera frames (M31,
   M45, NGC 7000, M37, NGC 7331, the early M33 and M81/M82) need that, plus a palette that is one
   colour stack rather than three filters. Siril does the image work; `picture.py` only has to
   say which frames are colour.
4. **Coverage:** nothing above derives coverage. Our `coverage()` (from Siril's registration
   data and EXPTIME) has no equivalent there, and on IC 405 it removed the edge artefacts.
   It stays unless a benchmark shows `-framing=min` alone does as well.

A first attempt on 10 December to run autoSiril's narrowband order with plain Siril commands on
IC 405 came out flat and red: the background neutralisation fitted a slope of 0.03 and drained
the OIII. That is not a fair test. autoSiril's defaults stretch with VeraLux, and its bounds
assume that stretch. A benchmark has to run the published workflow itself, not my reading of it.

See also `image-pipeline-audit.md`: the tricks found in their source code, each with its test.

## The test set (the 183M mono archive `picture.py` can take now)

| Target | Filters | What it tests |
|---|---|---|
| IC 405 | HOO, Ha 208 min, OIII 191 min | the targets of 9-10 December |
| NGC 2174 | SHO, 4 h 56 min | three filters; sessions framed differently |
| NGC 281 | HOO, Ha 79 min (16 s and 300 s), OIII 30 min | mixed exposures (exposure-weighted coverage); weak OIII |
| NGC 2403 | Ha 249 min | a galaxy, one filter |

M33 LRGB waits on a flat-dark for its 16 s R frames. The colour-camera archive waits on OSC
support (step 4). The 145 earlier finished pictures in `web/` are the references. They have
their own faults, so a new picture is compared with them, not scored against them.

## The plan

1. **Our current pipeline on all four** (running overnight 10 December): one comparison sheet
   per target, the earlier finished picture beside the new one. Look for edges, sky colour,
   faint nebulosity kept, and stars.
2. **Two kinds of comparison, kept apart:**
   - **Whole workflows, from the same raw frames and masters:** which pipeline makes the better
     picture, and so whether one could replace `picture.py`. `./benchmark.py autosiril NAME` gives
     autoSiril exactly the frames and masters `picture.plan` chooses. It refuses groups or masters
     autoSiril would merge, and it checks the frames written against the plan. The frames each
     workflow stacked are compared from their logs before a picture is judged.
   - **Finishing only, from the same linear stacks:** which balance, stretch and colour method
     is best, with no restacking. The kept `*_stack.fits` from `--resume` go through:
     - (a) autoSiril's finishing;
     - (b) VeraLux Alchemy, through its `VeraLuxNBCore` class. That class is numpy only; the
       window just calls it. So Alchemy can run with no window, with the Ha and OIII stacks
       given as its R and G/B;
     - (c) SPCC narrowband (needs a plate solve: ASTAP on the laptop solved IC 405 in 0.1 s, but
       Siril's online catalogue timed out);
     - (d) ours.

   - **Frames kept and lost, for each workflow:** on IC 405, `picture.py`'s registration kept 136 of
     156 Ha and 70 of 73 OIII. The frames Siril could not match: Ha 2 on 12 November, 12 between
     23:33 and 00:25 on 20-21 November, 1 at 21:10 and 1 at 23:39 on 21 November, 6 of the 16 s
     frames on 19 November; OIII 3 of the 300 s frames on 6 December. Whether they were cloud or
     registration that could have done better is not yet known; autoSiril's count on the same
     frames says which.
   - **The rest of the VeraLux suite** (Siril's script catalogue): Nox (gradient), Silentium
     (noise), HyperMetric Stretch, StarComposer (stars back in), Revela (local contrast), Vectra
     (colour). Together they could do all of the finishing. Each is tried through its own
     processing class, without its window, as Alchemy is.

   - **First results, 10 December 2026, and why they don't count yet.** autoSiril's first pictures of
     IC 405, NGC 281 and NGC 2174 were dark (peaking at 97 of 255), with almost no OIII, and their
     "auto" outputs (stars put back) held no stars: its StarComposer reported star brightness 0.
     The cause was our data, not autoSiril:
     - the 183M writes raw 12-bit values (at most 4095), so Siril sees full scale as 0.0625;
     - NGC 281's linear Ha median was 0.00016 in autoSiril and 0.032 in `picture.py`, whose
       stacking normalises its output (`-output_norm`) and so hid it.

     `benchmark.py` now multiplies lights and darks by 16 for autoSiril when a group's lights stay
     native depth is 12 bits: from the `TY_BITS` card capture now writes (the SDK's own
     `get_RawFormat()`), or for older frames the camera profile in `INSTRUME`; a frame with neither
     stops the build. Capture keeps the native values: scaling happens at each outside tool's
     boundary; the pictures are being remade.
   - **StarComposer's star intensity (Log D).** Its default 1.0 is the identity, and its curve is
     not HyperMetric Stretch's (faint signal raised by 3^((Log D-1)/2): 9x at 5, 81x at 9), so the
     nebula's Log D says nothing about the stars'. The `star_brightness` autoSiril logs is the mean
     over the whole frame, mostly empty sky, not the stars. Swept with autoSiril's own
     `compose_stars()` on the saved NGC 281 starless image and star mask, measuring the lift at
     168 star peaks: at 5, 84 were lifted 0.1 or more (stars faint, as the 5.0 run showed); at 9,
     167 by 0.3 or more and all 168 by 0.1 (median 0.47); at 13, median 0.81, a dense field. The benchmark uses
     9. The starless image itself shows blotchy dark patches in the sky, to be looked at
     separately. Every output is examined (both stretches, starless and with stars, the linear
     stacks' noise, clipping and star profiles) before any judgement.
   - **NGC 281's dark blotches** (Log D 9 run, 10 December 2026). Traced stage by stage through
     autoSiril's kept products: absent from the 16 s and 300 s Ha stacks and from the OIII, they
     first appear in `H_linear`, the HDR blend of the two Ha stacks (`hdr_low_threshold` 0.7,
     `hdr_high_threshold` 0.9), and are carried through deconvolution, StarNet and the stretch.
     They sit on star-rich ground (the cluster at the top left), not along the edges: autoSiril
     crops its registered frames, so uneven coverage is ruled out. The 300 s Ha frames' FWHM filter
     admitted up to 40.5 px against 12.1 px for the 16 s ones, so bloated long-exposure stars
     crossing the blend's threshold is the likely mechanism; the blend's mask is still to be looked
     at.
   - **NGC 281's OIII.** 6 frames offered (30 min), 4 registered in both workflows (20 min). The
     linear OIII stack holds clear nebulosity, the same shape as the Ha, so the signal is there and
     the near-absence in the finished HOO picture comes from the palette's combination and
     balance, not from too little data. Still to find: which step.
   - **Frames registered on NGC 2174's Ha:** autoSiril 138 of 182, `picture.py` 123 of 183. The
     differences behind this are not yet told apart:
     - autoSiril registers each exposure group on its own, with its own reference frame;
       `picture.py` registers the merged sequence;
     - autoSiril takes the sky background off each frame before registering;
     - their FWHM limits differ.

     Still to find: which frames were recovered, their minutes, and whether their registration is
     accurate. The lone 300 s frame is left out for autoSiril (it cannot register a group of one)
     and stacked by `picture.py`. On IC 405 and NGC 281 both workflows kept the same frames.
   - **NGC 2403 (Ha only)** cannot go through autoSiril whole: it has no single-filter job type.
   - **Capture keeps the 183M's native 12-bit values** (decided 10 December 2026): calibration
     thresholds (`calibrate.py`), photometry and saturation checks assume them. The bit depth is
     recorded as `TY_BITS`, and each outside tool gets scaled data at its own boundary.

   For each target, one sheet per comparison, judged by looking, by the sky's neutrality measured
   in empty sky, and by how much of the OIII is kept. The best goes into `picture.py`, whoever wrote
   it.
3. **picture.py's own settings against the published workflows' defaults:** denoise 0.8,
   autoghs -0.5 6 three times, a 0.02 pedestal, a 0.45 black point and satu 0.6 were set by
   looking at IC 405 and NGC 2174 on 9 December. They stand only if they hold up on all four
   targets against autoSiril's and VeraLux's own defaults.
4. **The coverage threshold across all four:** 50%, 75% and 90%, judged on each picture's edges
   and field. `-framing=min` alone is tried as the native alternative.
5. **OSC support the way Siril does it** (`-debayer` from BAYERPAT; one colour stack, background,
   linked stretch, SPCC with the old camera's sensor if Siril lists it). Then the colour-camera
   archive joins the test set.
6. **The test set becomes the regression check:** a change to `picture.py` is run from the kept
   stacks of every target and compared on the sheets before it is committed.
7. **Then the retirement plan goes on:** delete `colour.py` and the photographic parts of
   `process.py`, automate the desktop run, and move the science's hot-pixel cleaning.

## Decision for the owner

Given 10 December 2026: yes to autoSiril and VeraLux. autoSiril is installed on the desktop in
its own virtual environment (`~/telescopeyoke-laptop/bench/autoSiril`, commit 3a94cf8). Muphrid
is not used: it needs a paid LLM API key.
