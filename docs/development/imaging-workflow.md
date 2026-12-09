# From the night's frames to a finished colour picture: what runs by itself (9 December 2026)

Each stage, what does it, and whether a person or the agent has to step in.
Written from the code as it is at the commit that adds this page.

| # | Stage | What does it | By itself? |
|---|---|---|---|
| 1 | Frames taken, each judged live (stars, FWHM, roundness, flux, noise) | `shoot.py`, `stacking.live_frame`; `frames.jsonl` | Yes |
| 2 | Calibration masters chosen for each frame by its header (dark, flat, flat-dark, bad pixels); a frame without them is stacked uncalibrated and its stack says so (`TY_CALIB`) | `stacking`, `restack.collect` | Yes. Making the masters needs hands for darks (the cap) and a sky or panel for flats (`calibrate.py`) |
| 3 | The session's quality pass: every frame measured, the ones that pass kept, then the best 85% of those, registered, weighted, clipped, edges trimmed | `restack.py`, started by `shoot.py` at the run's end (`restack_later`) | Yes |
| 4 | One filter's sessions across nights put into one stack (`combined-FILTER`) | `restack.py SESSION SESSION...` | **No.** Only a patrol resumed after cloud combines by itself (`schedule.combine`). Which sessions go together, and of which exposure, is chosen by hand; `colour.py --plan` prints a suggestion at one exposure length |
| 5 | Stacks of other lengths or nights of one filter merged, scaled by their stars, weighted by their noise | `mergestacks.py` (new) | **No** |
| 6 | Each filter's deepest stack chosen | `colour.sessions` (most exposure wins) | Yes, but by exposure, not by measured depth or framing: on 2 December it took NGC 2174's combined Ha, framed 680 px from the other filters by its first session |
| 7 | The picture: noise reduction (GraXpert), filters lined up, sky fitted and taken off, stars taken apart (Dark Star), mixed, stretched, cropped | `colour.py NAME --palette P` | Runs alone once started, refusing a missing or failed tool (`TOOL_MISSING`, `TOOL_FAILED`). **Started by hand, and on the desktop only**, where the tools are: the code and stacks are copied there by hand and run with the tools' paths in the environment (`~/telescopeyoke-laptop/freetools/run-20261209.sh`); `colour.py --on HOST` is not built (`processing-pipeline-plan.md`, step 1) |
| 8 | Palette and settings chosen (HOO, SHO, stretch, saturation, star reduction) | the agent, by eye | **No**: nothing measures a finished picture |
| 9 | Which picture is the best | the agent, by eye | **No**: nothing ranks targets or pictures (9 December: a laptop render chosen over a desktop one) |
| 10 | Sent to the phone | `notify.py` | Only a picture whose colour record says finished; otherwise held |

So a finished colour picture needs the agent at stages 4, 5, 7, 8 and 9,
and a person only for the calibration frames. A night's run ends at stage 3
with no colour picture.
