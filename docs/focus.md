# Focusing by ear

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

`./focus.py` is built for a manual focuser in the dark: one hand on the knob,
eyes on the telescope, the laptop making the sounds.

    ./focus.py                 on stars
    ./focus.py --quiet         no sound; the readings are printed and shown
    ./focus.py --scene         on rooftops or trees, in daylight

## What you hear

**By default, numbers only** (8 November 2026, the person's choice: "i just
want numbers"): each measured frame's HFR is said to one decimal, and a
frame with no star to measure is said as "no stars". Nothing else is
spoken: no "better", "worse" or "best focus" (looking up tells cloud from
focus). The guide scope's aid, `./guidecam.py focus`, speaks the same way,
its number the guide star's size in binned pixels, and says "no stars" for a
star too faint to measure truly (under the guider's SNR of 10).

With `--tones`, instead:

Every frame, once it has been measured, makes one short sound. The camera
has already started on the next frame by then.

| Sound | Meaning |
|---|---|
| A click, then a tone | That frame has been measured. Anything turned after the click is in the next reading. The tone is higher the better the focus. |
| Two clicks, no tone | Too few stars in that frame to judge it. |
| A low buzz | No star in view at all. |

The tone runs from 250 Hz to 1600 Hz in 32 semitone steps, because the ear
hears pitch by ratio. Every sound is the same loudness: loudness that changed
with the reading would be heard as a change of pitch.

With `--tones`, words are kept for changes of state, and each is said once:

| Words | When |
|---|---|
| "Level two." | Separate stars can be measured: three readings in a row on many stars. |
| "Level three. Fine focus." | Three readings in a row at or under twice the size good focus comes to. |
| "Minimum passed. Reverse slightly." | The size fell at least twice, then rose past the best by more than the readings' own scatter. |
| "Best focus." | Coming back after that, the size is on the best again. Stop turning. |
| "Focus good. Hold." | Level 3 only: the minimum has been passed, and the last five readings all sit on the best. |
| "Worse. Go back." | After "Focus good", the size has grown again. |
| "Stars lost. Level one." / "Star lost." | Three frames in a row with nothing to judge. |
| "Level two." / "Level one." from level 3 | Three readings in a row over three times the size of good focus. |
| "Exposure increasing." | The frames were too dark and the exposure is being doubled. |

"Focus good" is never said for a focuser that has only been held still: until
the readings have gone through their lowest and out the other side, nothing
shows that the lowest seen is the lowest there is. So turn through focus
until "Minimum passed", come back until "Best focus", and wait for "Focus
good. Hold." It does not say "perfect": the air decides how small a star gets.

## The three levels

It starts on level 1 and moves between levels by itself.

| Level | Frames | Measured | Steadied over | A change is |
|---|---|---|---|---|
| 1 coarse | binned 2x2 | many stars if there are three; otherwise the brightest star, or the one big ring a star far out of focus makes | 1 reading | 10% |
| 2 stars | binned 2x2 | the middle half-flux radius of up to 40 stars | 2 readings | 6% |
| 3 fine | the full sensor | the same, on the middle of the frame (the whole frame if the middle has fewer than 10 stars) | 3 readings | 4% |

On every level a change must also beat three times the readings' own
scatter, which is worked out from the last eleven readings so that neither a
steady turn nor a turn made a step at a time is mistaken for it.

The tone starts afresh on each level, so the ear has the whole range to work
with at every stage. On a level, the same size always gives the same pitch:

- Level 1: lowest at one and a half times the first reading, highest at a quarter of it.
- Level 2: lowest at one and a half times the first reading, highest where level 3 begins.
- Level 3: lowest at three times the size of good focus, highest at 0.8 of it.

A field with fewer than three stars still reaches level 3, on its brightest
star alone.

In twilight, or on a lone bright star, level 1's very short frames (0.05 s)
may show only one or two stars as rings, and then the number said is the
**ring's radius**, not the HFR, and the aid may stay on level 1. On
10 November 2026 it said "4" for three minutes on NGC 7789 at 18:00; with
`--exposure 1` it saw 14 stars, said HFR 2.1 and went to level 3 at once.
Start with `--exposure 1` before full dark. A hand on the knob shakes the
tube: the number to go by is the second after letting go (9 November).

## The size it reports

The half-flux radius (HFR) is the radius holding half of a star's light.
Smaller is sharper. It is given in pixels of the full-size brightness picture
(two of the sensor's pixels) whatever the camera was binned by, and in
arcseconds, worked out from the pixel size and focal length in `config.toml`.
On a 150P with the 183C a pixel is 1.32" and good focus is about HFR 2, or 2.6".

The levels are set in arcseconds, so they mean the same on another telescope.
The size good focus comes to starts as 2.6". Each run that ends on "Focus
good" is kept in `cache/focus_runs.jsonl`, and from then on the figure used is
the middle one of the last five such runs.

## Why binned frames

Focusing judges brightness alone, so what binning does to the camera's colour
pattern does not matter here. `focus.py` asks the camera layer for a purpose,
not a setting: `cam.use("focus_fast")` or `cam.use("focus_fine")`. `camera.py`
(INDI) and `altair.py` (Altair's library) turn that into 2x2 binning or the
full sensor. A camera that will not bin is opened afresh on the full sensor
and not asked again; the levels then work as described on full frames.
Imaging frames are never binned, and the camera is put back on the full
sensor when focusing ends and whenever it is opened.

## Timing

Each line printed, and each line of `cache/focus_frames.jsonl` (the last run,
one frame a line), carries:

| Figure | Meaning |
|---|---|
| `capture_s` | from asking for the exposure to the frame arriving |
| `process_s` | from the frame arriving to its sound |
| `feedback_s` | the two together: the soonest a turn of the knob can be heard |
| `cycle_s` | from one sound to the next |

A turn is heard in full once the level's steadying has caught up: one
reading on level 1, two on level 2, three on level 3. `--json` gives the
middle figure of each over the run, and the Focus screen shows the newest.

## The Focus screen

The application's Focus screen shows the level, the size as a very large
number, a bar that follows the tone, the best on this level, the number of
stars, the scatter, the last words said and the timing. "✓ FOCUS GOOD" appears
when the aid says so. Nothing on it is needed: the sounds carry everything.

## Sound on each system

On Linux the sounds are small WAV files played by the first of `pw-play`,
`paplay`, `aplay` or `ffplay` found; on Windows by Windows itself. Speech is
`spd-say` on Linux and PowerShell on Windows. With no player the aid says so
at the start and speaks its changes of state without the click and tone.
`./doctor.py` reports both.

## Focusing again during a run

Tried on the sky on 1-2 December 2026 (NGC 2403, Ha): it checked six times
as the focuser cooled 4.3 to 1.3 °C, and found HFR 1.45-1.51 each time, as
good as usual, so it left focus alone; twice it found no stars to measure
in that field. Not yet seen to improve focus. `shoot.py` (through
`refocus.py`) focuses again between frames when the stars are 1.25 times as
wide as they began, with no fall in star count or roundness to explain it,
or when the focuser's thermistor has moved 3 °C from its last focus or check
(1 °C until 2 December 2026). It does this at most every 20 minutes, and
each focus costs about 80 to 200 s. Every reading of the thermistor during
a run is kept, in `focuser-temps.jsonl` beside the focus log, and each frame
carries the newest as `FOCTEMP`, also when focusing during the run is off
(a star watch, `--hold`, `--no-refocus`), wherever the motor focuser is plugged in.

**On again since 20 December 2026**, when Ekos first focused on the sky with the camera kept cold
([how](camera-session.md#the-exception-indi-and-ekos)); not yet seen part way through a run. It needs the keeper and KStars's newer
driver. Without them, or with `--no-refocus` or `--hold`, the run says `focus may be going` with the figures, as an event that wakes
the agent, at most every 20 minutes, and goes on. Whether to stop for `./focus.py --auto` is then the agent's to judge: a transit's
unbroken time may be worth more than sharper stars, hours of plain imaging are not.

It runs `./focus.py --auto --in-run`: since 18 December 2026 that is
Ekos's autofocus. The
1-2 December checks above were our own engine's, which left a good focus
alone; Ekos focuses each time, and nothing compares the two. A
focus Ekos does not verify stops the run (no frames at an unverified focus).
On myFocuserPro2 (from 17 December 2026) the thermistor is not read: the
firmware reads only a DS18B20 probe, so on the owner's rig refocusing goes
by the stars' width alone until one is fitted. The mount is not
moved and guiding carries on. A stop asked during a focus takes effect when
the focus has finished. If the drawtube's place is left unknown, the run stops
with `REFOCUS_NEEDED`.

It is off without the camera keeper (the sensor could warm), in the demo
(which would turn the real focuser), with `--hold`, `--focus-as-is` or the
sub-length ladder, and for patrols and star watches, whose brightness
measurements a focus change would disturb. `--no-refocus` turns it off for
any run.

## What has and has not been tried

**On the sky:** hand focus with the spoken numbers is how the telescope is
focused every night: HFR 2.0 (3.0") on Enif in L ([validation](validation.md)),
and again on 7 and 8 November 2026. The motor focuser has focused on stars
with the same measuring (HFR 2.47, then 2.28 and 2.14, 15 and 17 October)
until it could no longer lift the camera ([focuser](focuser.md)). The guide
scope's aid, `./guidecam.py focus`, was first used on 8 November 2026 (to
about 3.1 to 3.5 px binned, through haze).

**Not tried on the sky:** the click-and-tone mode with its spoken changes of
state ("Focus good. Hold"), and with it the following:

- **Binning through INDI.** `camera_test.py` timed binned frames on the USB 3
  lead (0.70 s against 1.02 s for a full frame at 0.1 s exposures). The one
  time 2x2 was asked of an already open camera, the connection to the INDI
  server broke; whether binning caused it was not found out. The camera
  layer treats that as "will not bin" and carries on with full frames.
- **Binning through Altair's library** on Windows: written from the SDK's
  documentation, including that the frame's size is the library's "final
  size" once binning is on.
- **The timings.** The first real run's `capture_s` and `process_s` will say
  whether a smaller region of the sensor is worth adding.
- **The levels' thresholds** (twice and three times the size of good focus)
  and the tone's spans. They are first figures, to be changed by what real
  runs in `cache/focus_frames.jsonl` show.
