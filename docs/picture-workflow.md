# The finished-picture workflow

The one current description of how TelescopeYoke makes a finished deep-sky picture, what each mode
does, what it depends on, and where each mode stands. `picture.py` is the code. Everything else on the
subject is research or history, kept where it is and referenced here, not repeated:
`docs/development/image-pipeline-benchmark.md` (tools and workflows compared),
`docs/development/custom-image-code-audit.md` (what our own code still does),
`docs/development/retire-picture-code.md` (how the old engine was removed),
`docs/development/image-tools-reference.md` (the tools' own command references),
`docs/free-tools-plan.md` and `docs/image-processing-spec.md` (history).

Architecture fixed on 11 December 2026: established free tools used as their developers intend
(Siril, GraXpert, StarNet, VeraLux), TelescopeYoke doing the orchestration, the data, the calibration
masters, the checks and the record. No processing algorithms of our own, no new tools, and no changes
to acquisition or guiding to make up for the pictures. Until every mode below has a result, no work
starts on planetary, mosaic, live-preview or science processing.

## Steps every mode shares

1. Frames chosen by object and filter (`frames_of`), with the calibration masters
   `stacking.MatchedCalibration` matches to them; the colour camera's (183C) frames use its old
   masters (`calibration/dark-{exp}s-g{gain}.fits`, `flat-default.fits`) through `Legacy`.
2. Siril: `calibrate -dark -flat -cc=dark 3 3` (colour frames add `-cfa -equalize_cfa -debayer`,
   Siril's own OSC recipe), `register -2pass`, `seqapplyreg -framing=max`,
   `stack rej 3 3 -norm=addscale -output_norm -weight=noise -maximize -feather=150`, with
   `-overlap_norm` up to 150 frames (above that it does not finish: 329 frames read 1.5 TB in 7 h),
   at `setmem 0.5`, then `binxy 2`.
3. Our own: the exposure-coverage map from Siril's registration, and the crop to where coverage is at
   least 75% of its best; the filters aligned to each other.
4. GraXpert: background extraction; for a colour camera, Siril's `platesolve` and `pcc` on the
   result; then GraXpert's denoising at strength 0.8, all on the linear data.
5. Siril: `starnet -stretch` on the linear data, giving the starless image and the star mask.
6. VeraLux, by mode (below), then HyperMetric Stretch (autoSiril's `apply_stretch`) and StarComposer
   (autoSiril's `compose_stars`, Log D 9).
7. The record, `web/NAME-PALETTE.json`: every filter's frames and masters, what was stacked, the
   settings and the tools' versions (Siril, GraXpert, StarNet, autoSiril's commit, Alchemy's version
   and hash, GraXpert's model versions). `finished` means every step ran; `gaps` lists what the mode
   knowingly lacks; `accepted` stays null until the picture passes its acceptance check.

## Modes

| Mode | After step 5 | Colour calibration | Status |
|---|---|---|---|
| Ha (mono) | none | not needed | made (NGC 2403, 10 Dec); not yet accepted |
| HOO, HSS | Alchemy `linear_fit_channels` then `mix_channels(0, 1, 1)` | not applicable (narrowband) | NGC 281 made; IC 405 failed: a cyan halo round AE Aur and a teal sky (the OIII's fit amplifies a StarNet residue) |
| SHO | Alchemy's linear fit to the Ha, then palette order | not applicable | NGC 2174 made, a red right edge where the SII covers less; not yet accepted |
| OSC | none | Siril PCC after background extraction (SPCC crashes, below) | M81-M82 failed (11 Dec): with PCC the green is gone (a yellow core, bluer arms); still the horizontal streaks (in Siril's stack, a data limit) and a blue ring at M81's core |
| RGB | Alchemy's linear fit (a narrowband tool, provisional) | Siril SPCC: missing (blocked) | no run |
| LRGB | not offered | | blocked: the luminance was never composed; it comes back with Siril's `rgbcomp -lum`, tested on M33, whose LRGB set lacks a master |

### What is blocked, and on what

- SPCC: Siril 1.4.5, its local Gaia catalogues (`catalogue_gaia_photo` must name the folder) and its
  sensor and filter database (fetched by Siril on 31 October, IMX183 in it) are all on the desktop, but
  `spcc` crashes (signal 11) measuring the stars, on the local and the online catalogue, with fewer
  stars, and with the AppImage's APPDIR set: a Siril bug, to report upstream. Siril's `pcc` works on the
  same image (M81-M82: 335 stars), so OSC uses PCC until it is fixed. Our lights carry no RA/Dec: the
  target's position comes from the laptop's catalogue (`--centre`).
- RGB: no colour calibration yet; its channels are composed by Alchemy's fit before any colour image
  exists for PCC to work on. Next: compose R, G, B with Siril's `rgbcomp` and run `pcc` on that.
- LRGB: as above, and M33's missing master is recorded as a blocked test, not worked round.

## Acceptance

A picture is accepted when all of these hold, checked on the picture and its record:
1. `finished` is true and `gaps` is empty for its mode.
2. Every filter offered contributed: frames stacked against frames offered recorded, none at zero.
3. Broadband modes: SPCC succeeded (its log says so).
4. No processing artefact a person would call a fault: halos, blotches, streaks, edges, a colour cast.
   Judged by eye against the previous picture of the same object, and written into the record.
5. Highlights: galaxy cores and bright stars not clipped flat.

The regression set, made from frames already taken, no new imaging:

| Target | Mode | Tests |
|---|---|---|
| M81-M82 | OSC | natural colour, galaxy detail, noise |
| M33 | RGB, LRGB | broadband calibration and luminance (blocked: missing master) |
| IC 405 | HOO | colour balance, faint OIII |
| NGC 281 | HOO | mixed exposure lengths |
| NGC 2174 | SHO | three filters, sessions framed differently |
| NGC 2403 | Ha | mono |

Each row is recorded here as passed, failed or blocked, with the picture and its record. Where the
frames limit the result (the 183C's M81 streaks are already in Siril's stack, its dark matching the
lights' hot pixels at 0.98-0.99 correlation; that the dark explains none of the streaks is not
shown), the limitation is written down and the workflow is not changed to make up for it.

## Defaults, provisional

Denoise 0.8, coverage 75%, feather 150 px, bin 2, StarComposer Log D 9 (from 168 stars in NGC 281),
overlap normalisation up to 150 frames. Each came from one or two targets; they stay until the
regression set shows one failing, and are not tuned per picture.
