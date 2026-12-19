# Our own image-processing code: what each piece does, what free tool already does it, and the verdict

> **Superseded on 11 December 2026.** Pictures are made with Siril's own documented workflow (`docs/picture-workflow.md`), and the owner's standing rules (AGENTS.md, "Established solutions first") rule out benchmarking or redeveloping established processing. Kept as history: its verdicts and plans are not work to do. A change to the science code is judged on scientific correctness, when there is a reason to make one.

10 December 2026. This covers all of TelescopeYoke's image code, not only the code already marked
for deletion. The aim: TelescopeYoke owns the data, the calibration library, the orchestration of
the established tools, job and intermediate management, judging the results, and recording
provenance. It writes its own image algorithms only where the tools leave a gap or it is shown
to do better. Companion pages: `image-pipeline-benchmark.md` (the plan) and
`image-pipeline-audit.md` (the techniques in other pipelines).

Verdicts: **delete** (an established tool does it and ours is not used, or is worse);
**replace** (switch to the tool, after the benchmark shows it at least as good); **keep**
(a real gap or a shown advantage, with the evidence named); **benchmark** (undecided until
compared on the archive).

## Pictures

| Code | Lines | What it does | The established tool | Verdict |
|---|---|---|---|---|
| `colour.py` | 1,114 | The old colour engine: per-filter sky removal, its own stretch, colour mixing, star handling; drove GraXpert and Dark Star through `freetools.py` | Siril, GraXpert and StarNet through `picture.py` | **Delete now.** Nothing imports it and `picture.py` has replaced it. It last ran on 2 December |
| `freetools.py` | 340 | Finding and calling GraXpert and Dark Star for `colour.py` | `picture.py` calls the tools directly | **Delete now** (only `colour.py` used it) |
| `process.py` | 295 | Its own stretch, sky removal and colour for the live and restacked preview JPEGs (`shoot.py`, `restack.py`) | Siril's `autostretch` or `autoghs`, but Siril is not installed on the laptop at the telescope | **Keep for now, previews only:** they are made in-process during the night. Replace with Siril once it is on the laptop (an apt package). Its use for finished pictures ended with `colour.py` |
| `picture.py`: orchestration | ~250 | Chooses frames and masters, runs Siril, GraXpert and StarNet, records provenance, resumes | autoSiril is the closest complete equivalent | **Benchmark against autoSiril run whole** (plan step 2). The orchestration and record are TelescopeYoke's own job either way |
| `picture.py`: `coverage()`, `inner_box()`, `siril_box()` | ~60 | Exposure per pixel from Siril's registration file, and the crop box from it | None found: autoSiril uses `-framing=min`, the Multi-Filter Wizard a drawn box, Siril's guide a hand crop | **Keep:** on IC 405 it removed the cyan band and noisy strips that the empty-pixel crop left. **Benchmark** against `-framing=min` alone (plan step 3) |
| `stitch.py` | 335 | Mosaic panels resampled, levelled and feathered into one picture, night by night | Siril: `-framing=max`, `stack -maximize -overlap_norm -feather` (the same blend `picture.py` uses for one field) | **Replace:** the panels as one Siril sequence. Test on the NGC 7000 and M31 panels (colour camera, so after OSC support) |
| `lucky.py` (picture part) | ~500 of 727 | Lucky imaging: sharpness ranking, alignment points, a multi-point warp stack, sharpening | PlanetarySystemStacker (free, open source, Python, multi-point); AutoStakkert (free, Windows); Siril 1.4 has no multi-point planetary stack | **Benchmark** PlanetarySystemStacker on the kept Moon videos. Capture, SER writing and the night's control stay ours |
| `planet.py` | 222 | Planet capture with the same keep-the-sharpest stack | As `lucky.py` | With `lucky.py` |
| `compare.py` | 88 | Stacks side by side | — | **Keep** (a viewing tool; it does no processing) |

## Live imaging and calibration (`stacking.py`, `calibrate.py`, `restack.py`)

| Code | What it does | The established tool | Verdict |
|---|---|---|---|
| Calibration library: master names, matching every dark setting, versions (`stacking.py` first third) | Data management | — | **Keep:** this is TelescopeYoke's job; `picture.py` and the science both rely on it |
| Making the masters (`calibrate.py`) | Darks and flats stacked into masters | Siril `stack ... rej -nonorm` (darks), `-norm=mul` (flats) | **Replace the stacking step with Siril; keep the capture and the library** |
| `clean`, `defect_map`, `destripe`, `level_rows` | Hot pixels, defects and sensor striping | Siril `-cc=dark`, `find_cosme`, `fixbanding` | **Replace for pictures** (done: `picture.py` uses Siril's `-cc=dark`). For the science, this is step 4 of the retirement plan: the cleaning loses stellar flux, so it needs measuring first |
| `find_stars`, `quality`, `judge`, `weight` | Live frame quality, accept or reject, during the night | Siril `findstar` and `seqpsf` (afterwards); PHD2 and NINA have their own | **Keep:** the night decides frame by frame, in-process, on the laptop without Siril |
| `align`, `fit_rigid`, `register`, `warp`, `line_up` | Registration for the live stack and the science restack | Siril `register` (`-2pass`, homography) | **Keep live; benchmark for the science restack.** Siril's registration needs judging on photometric frames before the science moves to it |
| `restack.py` | Best stack of a session, for the science and the previews | Siril | With the science (below) |

## Science (photometry and discovery)

| Code | Lines | What it does | Established tools | Verdict |
|---|---|---|---|---|
| `difference.py` | 740 | Image subtraction against a reference | HOTPANTS, SFFT, PyZOGY | **Benchmark, carefully:** the results are scientific claims, and changing method needs injected-source tests (`plant.py`) on both. Not part of the picture work |
| `forced.py`, `depth.py`, `variables.py`, `reference.py` | ~2,200 | Forced photometry, limiting depth, variability, references | photutils (aperture and PSF photometry), astropy | **Keep, then review one by one** against photutils, with `plant.py`'s injected stars as the test |

## Done in this commit, and next

- `colour.py` and `freetools.py` are deleted (1,454 lines), with their entries in `policy.py`
  and the notices that named them. Their last pictures stay in `web/` as references.
- Next, in order (revised 10 December 2026, after a source-level review of what remains):
  1. **Pictures finished by the VeraLux suite** (done in code, 10 December): `picture.py`'s own
     stretch, black point, saturation and star blend are replaced by VeraLux Alchemy (linear
     balance), HyperMetric Stretch and StarComposer, called as code without their windows. Siril
     stacks, GraXpert takes off background and noise, StarNet the stars. To finish: show it on
     the archive's targets; SPCC for broadband colour.
  2. **OSC (the colour-camera archive) through Siril's own OSC preprocessing** (debayer in
     Siril), not `tylib/rawimage.py`'s half-size debayer, which stays for live measurements.
  3. **Automatic after a night:** `shoot.py`'s end of session queues `picture.py` on the desktop
     through `desktopqueue.py` and `remote.py`, so no picture needs starting by hand.
  4. `stitch.py` replaced by Siril mosaics (or astropy `reproject_and_coadd`).
  5. Siril on the laptop, so `process.py`'s previews can go.
  6. Masters made by Siril or `ccdproc.combine`. Done 10 December 2026 as astropy's `sigma_clip`
     (already installed at the telescope, so no new dependency); capture and the library stay ours.
  7. `restack.py`'s picture role ends with step 1; it stays for the science until that moves.
  8. `lucky.py` and `planet.py` against PlanetarySystemStacker. First result, 11 December 2026: PSS
     0.9.8 (on the desktop, Python 3.12 with numpy 1.26; its own pin, numpy < 1.23, does not build
     there) stacked the 30 October 1000-frame Moon video's best 100 in 10 minutes, with
     `--stab_sw 150` (its default 34 px search lost the drifting frames at frame 505). Beside
     `lucky.py`'s best-10% stack of the same video, the same craters: PSS visibly crisper (Laplacian
     contrast 0.00338 against 0.00296), its fine grain a little higher (0.00111 against 0.00092).
     `lucky.py`'s output is flipped top to bottom against PSS's. Next: PSS as `lucky.py`'s stacker.
  9. The science, last and by injected-source tests: photutils for background, apertures and PSF
     photometry; STDPipe (ZOGY, HOTPANTS, SFFT wrappers, detection) for `difference.py`.

Siril's local Gaia DR3 catalogues, 11 December 2026: the astrometric one (Zenodo 14692304) and the
48-part SPCC one (14738271), 21 GB unpacked, each part checked against its sha256, on the desktop's
storage disk (`D:\telescopyokearchive\catalogues`); Siril 1.4's `catalogue_gaia_astro` and
`catalogue_gaia_photo` (the latter naming part 0) point there. First solve with it: an NGC 2403 light
(`platesolve RA DEC -focal=607.5 -pixelsize=2.4 -catalog=gaia`) matched 49 of its stars to 1312 Gaia
stars, 0.733"/px, focal length 675.5 mm, offline. Our lights carry no RA/Dec in their headers, so the
target's position is given. Next: SPCC on the OSC and RGB finishes, then plate-solved Siril mosaics
for `stitch.py`.

M81-M82, the first automatic OSC picture (11 December 2026): 329 of 360 frames (the 2 and 3 November
183C sessions; the 5 November 183M L and R sessions rightly left out), green, with horizontal streaks.
- The streaks are already in Siril's linear stack (row/column variation 2.3 there, 1.5-2.5 through
  GraXpert, StarNet and VeraLux): not made by those tools.
- Calibration is Siril's own OSC recipe (`-cc=dark 3 3 -cfa -equalize_cfa -debayer`); it corrected
  21,978 pixels a frame.
- The dark (`dark-16s-g1500.fits`, the 183C's old master) against each night's own fixed pattern (a
  median of 15 unregistered lights, where the sky moves and the sensor does not), on the dark's 2081
  hottest pixels: correlation 0.988 and 0.980, the lights' hot pixels 0.86 and 0.82 of the dark's. A
  good match, the dark some 15% strong.
- Siril's `-opt` scales the dark but needs a bias master that matches; the 183C's
  `bias-g1500.fits` (median 44.5) and `dark-1s` (47.5) are at another offset from the 16 s dark (2.3)
  and the lights (26), so `-opt` is not usable with these masters.
- So the dark's hot pixels are matched; whether other residual pattern in the dark or offset
  explains part of the streaks is not shown. Either way the limitation is the frames and masters,
  and the workflow is not changed for it (docs/picture-workflow.md).
- The green: Siril's colour calibration (SPCC) is not run. It needs Siril's SPCC sensor and filter
  database, which is not installed on the desktop.

