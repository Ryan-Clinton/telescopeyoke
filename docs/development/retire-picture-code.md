# Pictures made by established tools: the plan (9 December 2026)

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`), and the owner's standing rules (AGENTS.md, "Established solutions first") rule out benchmarking or redeveloping established processing. Kept as history: its verdicts and plans are not work to do.

TelescopeYoke runs the telescope, collects the data, does the science and
runs the free tools well. It is not a picture-processing suite. The custom
picture pipeline is retired: pictures are made by Siril, GraXpert and Seti
Astro Suite Pro, run by a thin command that records what they did.

What the experiments found and is kept (in `docs/image-processing-spec.md`
and the research pages' conclusions): Siril's stacking matched ours on
21 November (957 stars to 937, the same signal to noise); GraXpert beat the
trained denoisers; too little dithering leaves the sensor's row pattern in a
stack; our hot-pixel cleaning can take up to 24% of a one-frame source's
light; background removal can take extended nebula with the sky; the star
removal scores were invalidated (`darkstar-2026-11/PUBLISHED-CORRECTION.md`).

| Step | What | State |
|---|---|---|
| 1 | Remove the harness scripts in `docs/research/` and today's `mergestacks.py`; keep the conclusions and score files that published statements rest on | This commit |
| 2 | Pictures: Siril calibrates, registers and stacks each filter from the raw frames (all exposure lengths, its own normalisation and weighting), lines the filters up; GraXpert takes off the background and the noise; Seti Astro's Dark Star or StarNet the stars; Siril stretches and combines. One command runs it on the desktop and keeps the tools' versions and settings | `picture.py`: IC 405 HOO made 9 December (134 Ha, 70 OIII frames, every length); since 10 December 2026 `picture.py --on HOST` sends the code, frames and masters itself, and the night's end starts it (`--tonight`) |
| 3 | `colour.py` and the photographic parts of `process.py` deleted once step 2 makes IC 405 and NGC 2174. The live view keeps a plain display stretch | `colour.py` and `freetools.py` deleted 10 December 2026; `process.py` kept for the night's previews until Siril is on the laptop (`custom-image-code-audit.md`) |
| 4 | The science: the hot-pixel cleaning replaced (frames calibrated by the masters and a bad-pixel map, no cleaning of stars), then the photometry, nova and transient search moved onto stacks they can trust, each checked against its current results before the old code goes | After 3, with care |
| 5 | The rest of the project read the same way: what duplicates an established tool goes | Ongoing |
