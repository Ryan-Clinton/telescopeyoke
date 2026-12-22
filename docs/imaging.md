# How a picture is made

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

`shoot.py` works on many short exposures, because a modest mount cannot hold
a star still for long. Each frame goes through:

```
raw frame → saved to disk → dark and flat applied → 2x2 Bayer cells to RGB
→ stars measured (sharpness, roundness, brightness, count)
→ rejected if cloud, wind or a knock spoiled it
→ lined up on the first frame: shift and rotation, to a fraction of a pixel
  (or turned round, if taken on the other side of the meridian)
→ rejected if fewer than 8 of its stars sit on the reference's: its place is
  not known, and stacked on a guess it would double every star
→ added to a running stack that leaves out satellite trails
→ web page updated
```

It prints a line per frame, such as `032 ACCEPT  FWHM 3.4  round 0.93  stars
74` or `033 REJECT  star brightness down 41% (cloud)`.

When the run ends, `restack.py` does the same job again with hindsight: it
measures every saved frame, judges each against the better half of the
session (so a half-cloudy night does not set a cloudy standard), keeps the
best 85% of those that pass, lines them up on the sharpest (leaving out any
that will not line up, counted as `unaligned` in `restack.json`), weights each by
sharpness, roundness, transparency and noise, clips
outliers against the whole session's average, removes the sky gradient, and
writes `final.fits` and `final.jpg` in the session folder
(`frames/NAME/<date-time>/`).

Things worth knowing:

- **It uses the whole processor, and the camera never waits for it.** The
  per-frame work is shared between worker processes, one per physical core.
  If frames ever arrive faster than they can be stacked live, the extra ones
  are saved raw and marked `LATER`, and the quality pass picks them up.
  `--profile` on `shoot.py` or `restack.py` reports where the time went.
- **Frames are checked cheaply before the expensive work.** Quality is judged
  on a quarter-size image first; only frames that pass are calibrated in
  full, cleaned and lined up.
- **The 2x2 Bayer reduction is deliberate.** It halves the resolution to
  about 1.3 arcseconds per pixel on this telescope, which suits ordinary
  seeing; the sensor's native 0.66 would only record blur more finely.
- **A frame that will not line up is never stacked.** Live, three good frames
  in a row that will not line up mean the target has left the field: the run
  re-centres with a plate solve, once. In the quality pass such frames are
  left out with their reason, one session or several. Their raw files are
  always kept. A mono camera's frames are lined up and stacked as one plane
  at full float32 precision; a colour camera's three planes at float16, which
  is already finer than a 12-bit frame's noise.
- **Drift is used, not fought.** The mount is only sent back to the target
  once it has drifted a fifth of the frame. Until then the stars wander over
  different pixels, so the sensor's fixed pattern averages away.
- **Calibration frames make a visible difference** and are picked up
  automatically once made:

      ./ty calibrate dark --exposure 2 --gain 1500    # cap on; match your exposure and gain
      ./ty calibrate bias --gain 1500                 # cap on
      ./ty calibrate flat                             # cap off, evenly lit: twilight sky through a white T-shirt

  Masters are averaged with outliers left out. A flat is filed under the
  `setup` name in `config.toml`, because it only suits the arrangement it was
  taken with: change the name and take a new flat whenever the camera is
  rotated or refitted. This camera cannot report its temperature, so with a
  bias and a dark at the same gain the dark is scaled to each frame's own hot
  pixels instead of being matched by temperature.
- **One run at a time.** A run holds the mount and camera (a lock in
  `cache/imaging.lock`, released however the run ends); a second run
  refuses to start until the first finishes or is stopped (`./ty run stop`).
- **A rejected frame is taken again.** With `--frames N`, each frame thrown
  out (cloud, a knock, a light) is replaced by one more, up to a quarter
  more than asked, so a run ends with as many good frames as it can. After
  three rejected in a row it stops retaking: that is cloud, not bad luck.
- **The black level has to sit above zero.** The camera's offset (`offset`
  under `[camera]`, also in the Settings screen) lifts every reading so the
  sky's grain is not cut off at zero; 46 gives the Altair 183C about 45 with
  the cap on. On 18 October 2026 it was 0: a bias read 1, the calibrated
  sky came out at -55, and the cloud check threw out 16 of 19 clear frames.
  `calibrate.py bias` now refuses a bias under 10 and says to raise the
  offset. Change the offset and the bias and darks must be taken again.
- **The camera's row stripes are taken out of every frame** before it is
  stacked (`stacking.destripe`): each row of each Bayer site is levelled
  against the rows round it, in four sections across the frame, since a
  stripe can be green at one side and magenta at the other. Part of the
  pattern is the same in every frame, so stacking alone never averaged it
  away: the green bands in all the stacks of 19 October 2026. The bias and
  dark have their row levels evened when loaded, so a master averaged from
  20 frames no longer stamps its own stripes into every light. Each row's
  level is taken from its sky alone: a first levelling finds where a
  galaxy, nebula or glow is, and that light is left out of the second.
  Measured from every pixel, as at first, a row's level followed a galaxy
  narrower than about 100 rows, and the levelling took real light (a
  synthetic galaxy 280 rows across lost 12% of its core, one 140 rows
  across 38%; now about 2% and 4%). Anything broader, a gradient or a
  galaxy filling the frame, is left alone. `depth.py SESSION
  --destripe-check` plants stars and a faint galaxy in a session's raw
  frames and measures them with and without the correction: the stars'
  flux, and the galaxy's centre, profile and total. What other owners of this camera
  have found, and what to try next: `docs/banding.md`.
- **Alignment is shift and rotation only**, no scale or lens distortion,
  which is enough for one session through one set of optics. `restack.py`
  reports how closely the stars matched; if that ever nears a pixel, it is
  time for more.

- **Raw frames are large**: about 20 MB each, so a 300-frame session is 6 GB.
  Delete a session's `light-*.fits` once you are happy with `final.fits`, or
  use `--no-save`.

## Mosaics: an object bigger than the frame

The frame is 1.0° x 0.67°; M31 and the North America Nebula are two or
three times that. `./ty mosaic M31 3x1` lays three panels along the
camera's long side, overlapping by 15%, turned as the last plate solve found
the camera, and keeps their centres in `mosaics/m31.json`. With no grid,
`./ty mosaic NGC7000` suggests the smallest one that covers the catalogue
size. Each panel is then a target like any other: `./ty mount goto M31-P1
--dry-run`, `./ty shoot M31-P1`, `./ty restack M31-P1 --all`, with its
frames under `frames/M31-P1/`.

- The centres are worked out once, so a panel shot on a later night lands
  where it did before, even if the camera has been turned since. Keep the
  camera's turn the same for the panels to tile neatly; `--replace` starts a
  new plan.
- `./ty stitch M31` joins every night's stacks of the panels, and of the object taken whole,
  into one picture with Siril's own mosaic workflow, the old colour camera's stacks as the colour
  under the mono camera's L. `./ty stitch M33` does the same for one field. The nights' own stacks
  are read, never changed. Every nova patrol queues it behind its own stacks, so the picture grows night by
  night; `web/NAME-mosaic.json` names each session used and each left out, with why, and
  `--dry-run` says the same without making anything.
- Patrolled panel by panel on the real mount since 17 October 2026.

## Dithering

`./ty shoot M31 --frames 0 --dither 15` re-centres every 15 frames on a point
1.5′ or less off the target, in a different direction each time: a
plate-solved GoTo (`mount.py goto_target` with an offset), so it keeps every
check a re-centre has. The stars move tens of pixels across the sensor
between groups of frames, so the camera's own pattern (hot pixels, column
striping, and anything a dark or flat misses) falls on different stars and
averages away instead of building up. Each dither costs half a minute or
so. It cannot go with `--no-recentre`. Proven against the simulator only.

## One picture from several sessions

Faint detail needs more light than one run usually collects. `./ty restack
M31 --all` stacks every saved M31 session into one picture, and `./ty restack
FOLDER FOLDER ...` stacks the ones named. The result goes to
`frames/M31/combined/` and `web/M31-final.jpg`.

- Sessions may differ in exposure length: frames are scaled to the first
  session's, and a longer frame counts for more because it is cleaner.
- They must share a gain; mixed gains are refused.
- Frames taken after the mount has swung to the other side of the meridian
  arrive upside down; they are recognised and turned back.
- The camera must not have been turned in the focuser between them. Frames
  that share fewer than eight stars with the reference are left out and
  counted in the report, so a turned session costs time but does not smear
  the picture.

Proven on made-up star fields; not yet on real sessions.
