# Helping the free tools

> **Correction, 30 November 2026.** The scores behind the crowded-field result (worst tenth and brightest 20 stars left) count nebula knots as stars; a perfect remover reads 100%. The numbers are reproducible but do not show 15 (or 7) fields where Dark Star failed on stars. See `docs/research/darkstar-2026-11/GATE2.md`. Rankings resting on them, our own removal's among them, need reassessing. Nothing above or below was rewritten.

Status: **a plan, nothing sent.** Started 29 November 2026. TelescopeYoke runs free, open-source
image-processing tools instead of writing its own (`docs/free-tools-plan.md`). Our measurements
found places where those tools fall short. This page lists each case, what was measured, and what
we could build and give back: a fix, an option or a feature, with the measurements to show it
works. A bare bug report is only the fallback, when a fix isn't ours to make.

Nothing goes to any project without the owner's go: no issue, no message to a developer, no pull
request. Each contribution is measured first, on data not used to build it, the same way the
research was (`docs/research/free-tools-2026-11-23/`).

Rules for all of it:

- **Separate from production.** This work runs on copies, in its own folder under
  `docs/research/`, and changes nothing in `colour.py`, `stacking.py` or the rest of the pipeline.
- **Development and held-out data stay apart.** Held-out stacks are chosen before work starts,
  used once for the final check, and never tuned against.
- **Tests are allowed for this work**, an exception to the project's no-tests rule made by the
  owner on 29 November 2026: in the research folders and the tools' forks only, never on
  TelescopeYoke's own commits.
- **Negative results are kept**, beside the positive ones, as the research already does.
- **Before any upstream work:** read the project's licence and contribution guidelines, and
  search its existing issues and pull requests for the same fault.
- **Data:** a contribution includes astronomical data only when we may redistribute it. Ours
  may go; contributors' data may not without their permission, so their cases go as figures only.

The tools and versions measured: GraXpert 3.0.2, Siril 1.4.5, Seti Astro Suite Pro 1.24.8
(Dark Star, the AI4 models, the statistical stretch), Cosmic Clarity AI3.6, DeepSNR 1.3.2.

## 1. Dark Star leaves the stars in crowded fields (Seti Astro Suite Pro)

The full plan, with what Dark Star's code does and the experiments in order, is
`docs/darkstar-crowded-fields-plan.md`.

**Measured.** Across 53 stacks, Dark Star kept a planted faint line in all 53, and left a typical
star 0.2% of its brightness (our old code left 1.1%). But on crowded fields with bright nebula
behind the stars (the Tarantula, M42 and NGC 7822) its own output, before any blending of ours,
leaves the stars in place. On one Tarantula stack it removed almost nothing.

**Not known.** Whether the cause is the model, or the code around it: how the image is cut into
tiles, the stretch applied before the model and taken off after it, or the mode chosen.

**What we could do.**
1. Run the three failing fields through Dark Star with each of those settings changed in turn
   (tile size and overlap, the stretch before the model, the mode), scored by the same two rules
   as before: the faint line kept, and the stars' brightness left.
2. If a change in the code around the model fixes it, write that change in Seti Astro Suite Pro's
   own code (Python), check it on crowded fields kept back for the purpose, and offer it as a pull
   request with the before-and-after scores and pictures.
3. If none of those helps, go through the rest of the path from input to output before
   blaming the model: how the image is normalised before the model and scaled back after, its
   dynamic range (clipped or very bright nebula), the numbers' precision, and how the tiles are
   put back together. The model is named as the cause only on evidence that it is: the same
   input reaching the model, correctly prepared, and the stars still left in its output.
4. If it is the model, retraining is its author's job. What we give then is a reproducible case
   with figures and our scoring code (planted lines, star residue), which is worth giving in
   itself.

**Ours, not theirs.** In M101 Dark Star removes the stars and our blend puts a share back. That
fault is in `freetools.remove_stars` and is fixed here, not sent anywhere.

## 2. Siril's colour calibration (SPCC) would not run

**Measured.** On M33's R, G and B of 5 November 2026, Siril 1.4.5's spectrophotometric colour
calibration failed every time, with each of the eight RGB filter sets in its database. The plan
records a segmentation fault just after its aperture photometry, and its own plate solve could not
reach the CDS catalogue service. The errors kept in `spcc-scores.json` show something else as
well: Siril could not find `~/.local/share/siril/gaia_photometric.dat`, and its Python module
did not install.

**Not known.** Whether this is a fault in Siril or in our installation (a catalogue file never
downloaded). That is settled first, before anyone is told anything.

**What we could do.**
1. Install Siril cleanly from an official release, with every catalogue and dependency its
   documentation asks for (the Gaia photometric catalogue, its Python module), and run again.
   Only a failure there counts as Siril's.
2. If it runs, the problem was ours: compare SPCC against our own balance on the same 135 Gaia
   stars (ours: Sun-like stars 0.073 magnitudes from white, none 0.195). If the missing file
   crashes Siril instead of giving a clear message, a patch that makes it say what is missing is
   small and worth sending.
3. If it still crashes, build Siril from its source (C, on GitLab) with debugging on, find where
   it fails on this input, and offer the fix as a merge request with a small input that shows it.

## 3. Automatic stretches lose faint nebula (Siril, Seti Astro Suite Pro)

**Measured.** On 53 stacks with faint lines planted in them, how far the lines stood above the
grain after each stretch: ours 10.1, Siril's autostretch 5.4, Siril's GHS 5.7, Seti Astro's
statistical stretch 5.4. Theirs kept more bright detail (0.013 to 0.014 against our 0.008).

**Not fair yet.** Ours puts the sky near black; theirs were set to put it at 0.25. Part of the
gap may be that alone.

**What we could do.**
1. Run theirs again with the sky put where ours puts it, and score more than the faint lines:
   bright-core detail (already measured), highlight clipping, background noise, local contrast,
   and colour on colour stacks (the 53 are single-channel stacks, so colour needs its own set),
   across different kinds of target.
2. If our advantage does not survive that, there is nothing to give, and that is recorded.
3. If it stays, write what makes ours keep the faint end as an option in their stretch (Siril's
   C, or Seti Astro's Python) that keeps their bright detail too, check it on stacks not used to
   build it, and offer it with the scores.

## 4. No automatic narrowband palette (Siril, Seti Astro Suite Pro)

**Measured.** Neither tool combines narrowband filters into a colour picture by itself: Siril's
`rgbcomp` only puts given channels together. The plain free workflow on NGC 2174 (`palette.py`)
left a purple gradient across the sky. `colour.py` does this itself and keeps the palette.

**What we could do.** First, look for what exists: scripts and palette tools already shared
for Siril, Seti Astro Suite Pro and the other free tools. Build only what the community does
not already have. Then test our method on several fields never used to build it, with SHO,
HOO and SII/OIII combinations, including weak channels, strong gradients and filters of very
different depth. Only if it holds, port `colour.py`'s palette combination to Seti Astro Suite Pro, whose code
is Python, as a new tool, and offer it with NGC 2174 and other fields as examples. This is a
feature rather than a fix, and a bigger job than the others. Only by eye on one stack so far, so
it is measured on more fields first.

## 5. A benchmark others can run

**What we have.** The methods behind every result above: faint structure planted in real
stacks, independent half-stacks to judge against, star residue measured, and held-out sets
used once. At present they are scripts written for our own files.

**What we could do.** Find out whether they can be packaged as a standalone toolkit that a
tool's developer runs on their own changes, with reference data that may be shared (ours, and
anyone else's given with permission). It would help projects TelescopeYoke does not use, and
replace before-and-after pictures with numbers. Publishing the method (for example with a
Zenodo DOI, as the research report has) is the owner's choice.

## Cases with nothing to give

- **GraXpert's noise reduction** won the noise test: 88.5% of the planted filament kept (DeepSNR 89.1%) and
  the closest to the independent stack, ahead of our own retired model. It needs no fix from us.
- **Sharpening.** None of the methods tried (Seti Astro's sharpening, Siril's Richardson-Lucy,
  ours) brought a stack closer to its independent twin. That is a finding, not a fix.

## Faults found in our own code

These came out of the same research and are ours to fix: the M101 blend (case 1), the hot-pixel
cleaning that takes light from very sharp stars' cores (`confirmation-results.md`), and the
coverage-edge correction that failed its held-out test on Thor's Helmet (not adopted).

## Order

1. Case 2, step 1: quick, and settles whether there is a Siril fault at all.
2. Case 1: the most useful fix if the cause is in the code around the model.
3. Case 3: the fair rerun first; a contribution only if the gap stays.
4. Case 4: the search for existing tools first, then the largest job.
5. Case 5: alongside, since every other case uses the same scoring.
