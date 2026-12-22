# Testing a telescope mount without clear skies: backlash, lost motion and adjustments, measured with a fixed light

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

Point the telescope at something that does not move, a small light on a
building by night or a textured wall by day, and switch tracking off. What
moves in the picture is then mostly the telescope; the air, the wind, the
tripod and the target itself add a little, so the first thing measured is how
steady the picture is with the motors stopped. TelescopeYoke turns the
Dec motor in small counted steps, photographs the light after each, and sets
what the motor counted against what the tube did.

That measures the drive itself, on a dry cloudy night or in daylight, with
the camera you already have. Its best use is **before and after an
adjustment**: turn one screw, run the same test, and see whether it helped.

**How far it is proven:** one Sky-Watcher EQ3 Pro, one telescope and camera,
4 to 13 December 2026: 56 runs kept, 4,068 moves, 99% of the pictures
matched. No other mount has been tried. It is on the `main` branch only, not
in release 0.4.2.

## What it tells you

| Question | Measured as | Seen on the author's EQ3 Pro |
|---|---|---|
| How much motion is lost when Dec reverses? | **lost motion**, arcseconds | 539″ to begin with; 240″ at the best setting |
| Does the drive catch at once, or gradually? | **engaged move**, dead moves | gradually: move 9-12 of 60″ at first, 6-7 at best |
| Does the tube go the wrong way first? | **wrong way**, arcseconds | 0 to 98″, by setting |
| Does it move across the axis as it takes up? | **sideways peak** | 27 to 68″ |
| Once engaged, does it follow the motor? | **ratio** | yes, 0.95 to 1.01 |
| Does it catch, then let go? | **engagement**: stable, unstable or none | yes, at both ends of one screw's range |
| Does it get worse as it is worked? | the same figures, round by round | up to 12″ a round |
| Does an adjustment help? | the same test before and after | see [what it found](#what-it-found-on-one-eq3-pro) |

What it **does not** tell you:

- **How well the mount tracks the stars.** Tracking is off. Periodic error,
  guiding and polar alignment need stars, or another tool.
- **Which part is at fault.** It says what each adjustment changes. On the
  EQ3 Pro it took a film of the gears to show that about four fifths of the
  loss was after the last visible gear, and the part is still not known.
- **That guiding will improve.** It did not here, as far as could be shown:
  lost motion fell from 539″ to 327″, and the next guided run was no better
  ([the record](dec-investigation.md#on-the-sky-14-december-2026-north-only-guiding-after-the-shims)).

## What you need

| | |
|---|---|
| Mount | One TelescopeYoke can drive: a SynScan handset lead, the SynScan Wi-Fi adapter or an EQDIR lead with the project's own link (`[mount] link` `handset`, `wifi` or `eqdir`). All three have run this test. **Not proven through INDI's EQMod or Alpaca**: in EQMod's own simulator the short moves came out uneven (0 to 94″ counted for 60″ asked, 22 December), and whether a real mount does the same is not known. Use `eqdir` for this |
| Camera | One it can use, at the telescope's focus ([Hardware](hardware.md)). Its pixel size and your focal length in `config.toml` set the scale of every figure, so they must be right |
| Target | Something that cannot move: a small steady light at night, or a wall, chimney or sign with detail by day. Not a tree, a flag, or anything on a pole in wind |
| Focus | On the target, which is further out than star focus (below). Sharp is not needed for a light: its centre is what is measured |
| Weather | Dry, and little wind |

**Will it focus?** Near things focus further out than stars. For a 750 mm
telescope the drawtube has to come out by about 29 mm for a target 20 m
away, 11 mm at 50 m and 6 mm at 100 m (worked out from the focal length, not
measured). A target further off is easier.

**A close target reads a few percent out.** The camera is about half a metre
from the axes, so with a target 20 m off the picture moves slightly more or
less than the tube turned, and focusing further out enlarges the picture by
about the same. The ratio once engaged shows it. It cancels when the same
target is used before and after, so **compare settings on one target only**.

## Doing it

**The first time a mount is moved by software, stand beside it.** Every move
goes through the same limits as any other
([Safety](../README.md#safety)). Each command below takes `--dry-run`, which
says what it would do and how long it will take.

1. **Set up as for a night**, the tube at home, and the home position known
   ([Setup](setup.md)).
2. **Put the target in the middle of the picture.** Steer to it with the
   [steering page](manual-steering.md), or, if you know roughly where it is, search for
   it: `./ty landmark find --from BEARING HEIGHT --radius 2`.
3. **Focus on it.** By hand if your focuser has no motor.
4. **Remember it**, so that it can be found again: `./ty landmark remember lamp`.
5. **See how steady the picture is with nothing moving:**

   ```bash
   ./ty landmark still --frames 30
   ```

   This is the floor under every other figure: 0.02 to 2.2″ RMS here,
   by exposure and air. If yours is tens of arcseconds, something is
   moving: wind, the target, or the tripod.
6. **Measure:**

   ```bash
   ./ty landmark lash lamp --light --rate 120 --pulse 60 --pulses 15 --rounds 2
   ```

   Fifteen moves of 60″ one way, fifteen back, twice: about 12 minutes, the
   tube never more than a quarter of a degree from where it began. Leave
   `--light` off to measure a wall by day; with it, the test refuses rather
   than measure something else.
7. **Read the reversals.** The first leg starts somewhere inside the slack,
   so it is not a reversal: leave it out. Two rounds give three reversals.
8. **Change one thing, and do 5 to 7 again.** If you moved the mount to reach
   the screw, find the target again first:
   `./ty landmark acquire lamp --touched dec`.

**If no reversal engages** ("the deficit at the end of the leg, not a lost
motion"), the leg was too short for the slack: more `--pulses`. If 25 moves
do not do it, the drive is slipping or catching and letting go.

**The target must have room.** The test works out how far the light will
travel across the picture and refuses if it would leave it.

### Is the change real?

- **Repeat a setting with nothing touched.** Two such repeats here agreed
  within 4″, others within about 20″, but one evening's balanced runs
  drifted from 477 to 562″. A difference smaller than your own
  repeats is not a result.
- **Compare like with like:** the same target, the same number of moves, the
  same rate. Lost motion can creep up as the drive is worked, so a short test
  reads lower than a long one (10 to 25″ here).
- **Confirm a setting worth keeping** with a full run, `--pulses 20 --rounds 6`:
  240 moves, eleven reversals, about 50 minutes.
- **Write down which way and how far you turned the screw.** The best setting
  here was lost by not being able to get back to it.

## The definitions

| Figure | Exactly |
|---|---|
| Counted motion | the motor board's own position, read before and after each move. It is what the board sent the stepper; with no encoder, a step the motor missed would not show in it |
| Engaged move | the first of three moves in a row that each moved the tube 80 to 125% of their count |
| Lost motion | counted motion before engagement, less what the tube moved the asked way. A wrong-way move adds to it. A missed picture makes it unknown, never zero |
| Wrong way | the furthest the tube went against the command before it engaged |
| Sideways peak | the furthest it went across the line of the Dec moves during the leg |
| Engagement | `stable`; `unstable` (engaged, then two moves running under half their count); `none`; `short leg` (under six moves, too few to judge) |
| Deficit | how far the tube is behind the motor when a leg ends without engaging. Not a lost motion |

## The other tests

| Command | What it answers | How far it has been used |
|---|---|---|
| `landmark lash NAME --rate 7.5` (or 30, 60, 120, 300, 600) | does speed change it? | the same at 30, 60 and 120″/s, by stars (`mount dectest`). On the light, one reversal at 7.5″/s read 418″ beside 328-381″ at 120: too few to say |
| `landmark hold --way-dec 1` | stopped part way through the slack, does the tube creep? `--loops 3`: does it come back to the same place? | hardware, one evening: no creep over 30 s beyond 3″; back within about 1″ |
| `landmark methods --way-dec 1` | does the reversal depend on how it is driven: one move, quick steps, or steps with pauses? | hardware, one evening |
| `landmark oneway NAME --way-dec 1` | with the slack taken up, do guiding's own small pulses one way arrive? Draws asked, counted and moved | hardware, one run each way: 90% and 68% arrived |
| `landmark acquire NAME` | finds a remembered target and centres it | by day three of three; at night after screw work it has taken from 20 seconds to over an hour |
| `mount dectest` | lost motion on a star, a plate solve after each pulse: the check against the real sky | sky: 569″ of 672″ lost on 5 December, beside 540″ on a light on 4 December |
| `landmark lash NAME --ra` | the same for the RA motor | **not proven**: tried once, spoiled by tracking coming back on (since fixed). No RA figure stands |

`landmark reversal` tries a small correction the way the project's old guider
made it; it is kept for the record, not as a mount test.

## Where the results go

Everything is kept in `cache/dec-lash/`:

- `DATE-TIME.json`: the settings, the figures for each leg, and every move
  with its count, its motion along and across, and how surely the picture matched;
- `running.jsonl`: the moves as they are taken, so a stopped run is not lost;
- `frames-DATE-TIME/`: every picture, for measuring again;
- `*-still.json`, `*-hold.jsonl`, `*-methods.jsonl`, `*-oneway.json` and its `.png` plot.

`--json` puts the same answer on standard output.

There is no single command that draws a before-and-after chart. The ones
below were drawn by
[`make_report.py`](nights/2026-12-10/briefing-data/make_report.py) and
[one for the shims](nights/2026-12-12/lash-data/make_report.py), written
for one mount's report.

## What it found on one EQ3 Pro

Lost motion on Dec at each reversal, first leg left out, mean of the reversals:

| When | Setting | Reversals | Lost | Wrong way |
|---|---|---|---|---|
| 8 December | the baseline, on a wall by day | 11 | 539″ | 2-28″ |
| 8-9 December | worm's end plug, first turn tighter | 11 | 468″ | 14-76″ |
| 9 December | the same again | 11 | 476″ | 3-22″ |
| 10 December | end plug firm | 11 | 355″ | 2-7″ |
| 11 December | worm block's screws reset by feel | 11 | 299″ | 0-9″ |
| 13 December | shims under the wheel, best setting | 3 | 240″ | 4-8″ |
| 13 December | as it was left | 1 | 327″ | 25″ |

**The cleanest comparison is 355″ to 299″:** the same night, the same light, the
same 240 moves. The 8 December baseline was as long but on a wall by day, and
the last two are short tests, which read lower.

![Tube motion against motor motion after a reversal: two good settings of the worm block follow the motor from about 400 arcseconds; a little either side, the tube catches, then stops following](nights/2026-12-10/briefing-data/dec-brief-fig7-block.jpg)

*Each line is one reversal. The gap from the dotted line is the motion lost.
The orange and red lines are the same screws a little looser and a little
tighter: going one way the drive catches, then lets go.*

What a person adjusting by feel would not have known:

- **Good by feel was not good by measurement.** "Rock solid" on 1 December
  measured 460-570″; a rebuild that ran quietly measured 540″; a mesh that
  turned "silky smooth" on 7 December had three times the wrong-way swing.
  With each turn measured, feel did find a good setting (274 to 287″), and the next try by feel overshot to one where the drive caught and let go.
- **The good setting is a thin line.** From 240″, a touch tighter gave 368″ and back
  again 303″; one step looser had not caught after 930″ of motor.
- **Two faults moved separately.** A tighter mesh left the lost motion alone
  and tripled the wrong-way swing. The end plug controlled the swing.
- **Balance was not the cause.** Weights of 300 and 600 g either side of the
  axis changed it by up to about 100″ and never removed it.
- **Speed was not the cause:** the same at 30, 60 and 120″ a second.

![Fig. 3 of the engineering briefing: every reversal measured, by run](nights/2026-12-10/briefing-data/dec-brief-fig3-every-reversal.jpg)

![Every reversal of 12 and 13 December: settings a turn apart go from 240 arcseconds to never catching at all](nights/2026-12-12/lash-data/shims-every-reversal.jpg)

*The shim runs, in the order the screws were turned. A hollow triangle is a
reversal the drive never caught within the test, so its loss is at least that.*

The full story, dead ends included:
[Why the Dec drive loses motion](dec-investigation.md). The summary written
for a gear engineer, with
[every move](nights/2026-12-10/briefing-data/moves.csv) and
[every leg](nights/2026-12-10/briefing-data/legs.csv) as data:
[the engineering briefing](https://ryanclinton.uk/astro/2026-12-10-dec-drive-engineering-briefing/).

## Beside other tools

You do not have to change how you image to use this. It needs the mount and
the camera to itself while it runs; after that go back to NINA, Ekos or PHD2.

| Tool | What it measures | Needs |
|---|---|---|
| [PHD2's Guiding Assistant](https://openphdguiding.org/man/Tools.htm) | Dec backlash as one figure, drift, seeing. **Start here on a clear night**: it is quicker, and it is the figure guiding cares about | a guide star |
| [PEMPro](https://ccdware.com/pempro.html) | periodic error and its correction, polar alignment, Dec backlash | paid; not tried here |
| [BadWeatherMountTester](https://github.com/jscheidtmann/BadWeatherMountTester) | periodic error, indoors; its manual also runs PHD2's Guiding Assistant, with Dec backlash, on its moving star | a second computer and monitor about 5 m away, and guiding gear; not tried here |
| This | how a reversal is taken up move by move, wrong-way and sideways motion, and the effect of each adjustment | a fixed light or wall; no stars |

## Without a telescope

`TY_DEMO=1 ./ty landmark lash --dry-run` shows what a run would do. The demo
will also run it, but it has no fixed light, so its figures mean nothing.

## You have a different mount?

An EQ5, HEQ5, EQ6 or another SynScan mount should answer the same commands,
and none has been tried. A report, good or bad, is worth a lot:
[what to send](hardware.md#to-add-a-row), and
[the Dec backlash results from other mounts](https://github.com/Ryan-Clinton/telescopeyoke/issues/2),
where a PHD2 Guiding Assistant figure is welcome too.
