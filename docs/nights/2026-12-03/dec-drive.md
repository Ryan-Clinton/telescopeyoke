# The Dec drive, 3 December 2026: what happened, for advice on where to put the spanners

The EQ3 Pro, reached over its SynScan Wi-Fi adapter (no handset), the 150P
with the 183M. Cloud all evening, so no plate solve: every position below is
the motor's counts, unless the owner says what he saw. Times UT.

Each line says how it is known: **counts** (the motor board's position
readings), **log** (`cache/mount-orders.log`, the orders sent and their
times), **mic** (the laptop's microphone beside the mount), **owner** (seen
or heard at the mount, his words in quotes).

## The drive as it was set up that day (owner)

- Thrust bearing taken out of the Dec axis again on 3 December.
- Backlash where the motor's gear meets the Dec worm nearly removed, "a
  little slack left at the motor".
- Before that (1-2 December): 460-570" of Dec backlash, measured.
- After the change the slow Dec jog "sounds much better".

## What happened, in order

| Time | Move | Counts / log | Owner / mic |
|---|---|---|---|
| 17:45 | GoTo, board's full speed | counted as arrived | tube did not turn. Same moment: the keeper's check said the 12 V lead was out; **not measured, and most likely a false alarm**: the sensor was at its set point (7.2 °C against 7.5 °C) and the cooler rightly idle (see below) |
| 18:31 | GoTo, full speed | counted as arrived | tube did not turn |
| 18:34 | — | the Wi-Fi adapter stopped answering | — |
| ~18:45 | Dec jog 3°, steady rate 8 (2.5°/s) | Dec started 9.2 s after the order | turned; "sounds much better" |
| ~18:55 | GoTo to Deneb, full speed | counted as arrived | "dec just made a bad noise again" |
| ~18:58 | Dec jog 3° | reached only +0.35° of -3° (the wrong way), stopped | — |
| ~19:00 | Dec jog 10° | out 43 s, back 15 s; counts right | "the wheel from motor to dec is slipping", then "actually it seemed fine after a few secs" |
| ~19:02 | Dec jog 10° again | out in 13 s; came back 0.52° short | "the early move is sticky, the later moves are fine" |
| ~19:20 | Nudge 5° from home | tipped to 85.0°, came back to 91.1° (1.1° past home) | — |
| 19:45 | Dec 10° out and back from home, steady rate, **no speed cap** | 32 s | mic: about 2 s of noise, twice the background, at the start of the move |
| 19:46 | the same, **capped at 0.5°/s** | 67 s | mic: one sharp half-second sound near the start, then quiet. Owner: "it all sounded fine that time" |
| 19:51 | GoTo home to NGC 869 (Dec 90° to 57°), full speed | counted as arrived | "dec made a lot of noise and barely moved" |
| 19:56 | GoTo to NGC 869 again, full speed | RA counted 60° | RA still at home: **the RA clutch was not tight** (owner found it at about 20:10). "It moved that time with a crunch at the end" |
| ~20:02 | Dec jog 10° | counts right out and back | "that was ok" |
| 20:08 | GoTo as 2° slow steps (software trial, since removed) | RA nudged 2° every 10.5 s; stopped part way | — |
| 20:19 | GoTo home to NGC 869, full speed, RA clutch now tight | 31 s | "crunchy dec again" |
| 20:28 | GoTo home to NGC 869, **Dec as one low-speed board GoTo** | Dec 32.8° in at most 22 s (at least 1.5°/s), log | "dec was crunchy again" |

The power, to keep apart from the drive: from 18:50 to the end the cooler
held -5 °C on about 10% of its power through every move, and the Wi-Fi kept
answering (the keeper's own readings). The camera reports only the cooler's
own output, never the 12 V itself. The 17:45 "12 V lost" was that output
at nothing with the sensor already at its set point, the same as at 22:07
the same night, when the owner found the lead in. So no loss of 12 V is
shown at 17:45: the tube not turning then is not explained by power.

## What the pattern says, measured apart from inferred

Measured or seen:

- Every GoTo crunched or failed on Dec (17:45, 18:31, ~18:55, 19:51, 19:56,
  20:19, 20:28). That includes the last one, in the board's low-speed
  mode, at **at least** 1.5°/s on average (32.8° in at most 22 s): its
  real speed is not known, and the period it was given came from one RA
  reading, never measured on Dec. Speed stays a suspect.
- Every Dec jog of 10° or less was heard as fine or only sticky at the
  start, at 2.5°/s uncapped as well as at 0.5°/s.
- The owner saw the gear from the motor to Dec slipping, once (about
  19:00).
- Two jogs ended off where they began by the counts (0.52° short; the
  nudge 1.1° past home). The counts are the motor's: they show what the
  motor turned, not the axis.

Inferred, not shown:

- **Speed is not shown either way.** The 20:28 GoTo's speed is only a
  lower bound, and a jog is not one steady speed: it finds its direction,
  then turns in stages, stopping between them, steered by the counts,
  while a GoTo is the board's own ramp up, run and brake. Jog against GoTo
  changes speed, ramps and braking together.
- **Where the axis is may matter as well as how fast it turns.** The jogs
  turned Dec over three short stretches of the axis: about 135° to 125°
  (at Deneb, the west side; the one that came back the wrong way was
  there), 90° to 80° (from home) and 57° to 67° (at the Double Cluster,
  "that was ok"). Every GoTo that crunched took Dec from 90° to about 57°,
  through 80° to 67°, a stretch no jog reached. A tight spot on the worm
  wheel there, or a mesh too tight there, would crunch on every GoTo and
  never on those jogs. It is not shown: the GoTos also move faster and
  further.
- **A gear that slips on its shaft** (the motor's gear, the grub screw)
  would also make a crunch under load and leave the counts going on while
  the axis stops. The owner saw it slipping once.
- **The GoTo's start and end are its acceleration and braking** (the
  board's ramps); a jog starts at one fixed rate. One crunch was "at the
  end".

## A test that would tell these apart, with the spanners out

All by hand, or by jog, never another full GoTo until one is settled:

1. Clutch off, turn Dec by hand from 90° down to 55° and back, slowly.
   This tests the axis and its bearings only: the worm does not drive the
   wheel with the clutch off, so a smooth result does not clear the worm.
2. Motor's gear off the worm (or the motor unbolted), turn the worm by hand
   with the clutch on through the same stretch: a tight spot in the worm
   against the wheel shows as resistance changing.
3. Motor running with its gear off the worm: the motor alone, by sound.
4. Witness marks (a pen line across gear and shaft) on both spur gears, the
   motor's and the worm's, then `./mount.py jog dec 10 --one-way` repeated
   from 90° down to 55° (the first from a step off home: `jog` from home
   comes back), with `./movesound.py on` recording sound and webcam. The
   ordinary jog comes back each time, so it never reaches 80° to 67°. A
   crunch at one place with the marks unmoved is the worm or the wheel
   there; a moved mark is a gear slipping on its shaft.
5. The same stretch back up, then at another speed, then as one bounded
   board GoTo: one variable at a time.

Five things could each make the noise: the motor losing steps, a spur
gear slipping on its shaft, the spur gears binding or skipping teeth, the
worm moving along its length, the worm too deep in the wheel. What settles
it is which part stops turning while the board counts.

## What we would like advice on

- Where to look first: the motor gear's grub screw, the mesh between the
  motor's gear and the worm, the worm's end float with the thrust bearing
  out, or the worm against the wheel at one place.
- Whether taking the thrust bearing out leaves the worm free to move
  along its length, so it binds or skips under a GoTo's load and not
  under a jog's.
- How tight the motor gear's mesh should be, given that the backlash there
  was taken almost to nothing today: a little clearance all round the
  gear's turn, not only at one place, is the usual advice.
- Whether taking out the Dec main-axis thrust bearing moved the wheel
  against the worm (a separate part from the worm's own end bearings).

## After the rebuild: the backlash measured, then the gears filmed (4 December, 00:59-01:50)

**The backlash, on a fixed light.** `landmark.py lash --pulses 20` on a
fixed light 18.6 m away (bearing 64.3°, 11.5° up, drawtube
about 35 mm out, L filter), 60" moves, 20 each way, two rounds, every one
of the 80 pictures matched:

| Leg | Backlash | Tube per 61" counted, past it |
|---|---|---|
| Round 1 plus | about 540" | 59.4" |
| Round 1 minus | about 540" | 58.5" |
| Round 2 plus | about 540" | 57.8" |
| Round 2 minus | about 540" | 58.2" |

During the take-up the tube creeps 4-14" a move before following fully.
The same as before the rebuild (460-570", 1 December): the rebuild made the
drive smooth and quiet but did not shrink the backlash. Past it, nothing
slips. An earlier run of 8 moves a leg (480") was shorter than the
backlash and never got past it; read wrongly at first as a slipping gear.

**The gears filmed** (indoors, at home, `./mount.py jog dec 1` out and
back, the Pixel 9 filming two brass spur gears of the Dec train in 4K at
30 fps; `PXL_20261204_014802999.mp4` on the phone). Movement of each gear
measured every 0.1 s:

| | Upper gear starts | Lower gear starts |
|---|---|---|
| First move out | 7.4 s | 7.6 s |
| Reversal, coming back | 18.4 s | 18.5 s |

The two gears start and stop together, the lower within 0.1-0.2 s of the
upper, at the reversal too: no play to speak of between them. The 540" is
elsewhere: the worm against the wheel, or the motor's own gear, neither in
shot. Next: film the worm and the wheel's edge, or the motor's gear,
through the same jog.

**The up-down bolts (01:55).** Indoors after the filming, the owner found
the mount's up-down (latitude) bolts a bit slack, giving about 1 mm of rock
at the tube; he tightened them and it now feels rock solid. 1 mm at the
front of the tube is about 540" at the Dec axis, the size of the backlash
measured on the fixed light, so that figure may include the head
tipping on those bolts. Not yet told apart: run `landmark.py lash
--pulses 20` on the fixed light again with the bolts tight.

### The same clip again, 6 December 2026, every frame (30 fps)

Each gear's turn measured from the teeth around its rim, frame against
frame (the clip copied to `cache/video/dec-gears-20261204.mp4`). Each
move is in two parts: a fast part (upper gear about 40°/s, about 3 s), a
stop of 0.4-0.6 s, then a slow part (about 10°/s, about 3 s).

- In the slow parts the two gears keep a steady ratio, 2.0-2.7 (noise), out
  and back: they stay locked together through the whole of each move, not
  only at its start.
- After each stop neither gear moves again (under 0.05° in 2.6 s): no
  creep or settling between these two gears.
- At the start of the outward move the upper gear first turned about 20°
  the **other** way (7.4-8.2 s), stopped for 0.4 s, then went the right
  way. At the return there is a similar 0.8 s burst, that time the right
  way. That was ordered: `mount.py`'s `_seek` (commit 813d118, as filmed)
  always starts the axis turning the positive way and reverses once the
  readout shows the error growing.
- In the fast parts the lower gear turns too far between frames for this
  method; its figures there are not valid.

**Corrected the same evening by ChatGPT's own analysis of the frames**
(`chatgpt-gears/`, 11 sectors, the fast parts too): at each start and
reversal the lower gear lags the upper by 2.75-3.55° of the upper gear's
turn before they move together (7.4 s, 8.2 s, 18.4 s), with the housing
still. That is backlash between these two gears. The upper gear turned
about 155° for the 1° jog, so it is about 65-110" at the tube (ChatGPT
110", from its own scaling): a part of the 250-600", not most of it.
My "locked together" held only for the slow parts, once engaged.

So these two brass gears hold some of the slack, not the most of it. The worm, the
wheel and the motor's own gear are still out of shot.

### The Dec motor's shaft, by hand (the owner, 6 December 2026, evening)

**Superseded (7 December 2026):** the reading below (slack in the motor's gearbox, 200-450", the hold-the-gear test) is withdrawn; see [the current account](../../dec-investigation.md).

The upper brass gear is an idler on a stud held by a nut in a slot; the
owner pushes it tight against its neighbours every time. Turning the little
black gear (the Dec motor's output) with a screwdriver, the **shaft itself**
moved 30-60° ("5-10 mins on a clock") between stops; nothing else in the
train moved by hand. An unpowered motor is stiff through its own gearbox
(the owner's correction), so that swing is slack whether the mount was on
or not. By rough gear ratios it is about 200-450" at the tube: the size of
the 250-600" dead zone and take-up, where the two brass gears hold only
65-110".

Not yet told apart: slack inside the motor's gearbox, or in the black gear's
mesh with the upper brass gear. The test: hold the upper brass gear still
and rock the black gear. Still 30-60°: the motor's gearbox, and the fix is a
replacement Dec motor. Barely moves: that mesh, closed by sliding the
stud towards the black gear in its slot.

Video for outside review: the release `dec-gears-20261204` in the private
repo Ryan-Clinton/telescopeyoke-logs (the clip, the tracking scripts and
figures, `mount.py` as at 813d118).

### Where the indoor filming's evidence is (recovered 7 December 2026)

The gear filming was the indoor session (4 December, 01:43-02:05, Claude
session 77dec799): the mount indoors at home, the Pixel 9 on the laptop's
USB, driven by Claude through adb (its own camera app; scrcpy was not used).
- 01:47 photo `PXL_20261204_014708050.jpg` (copy: `~/ryanclinton.uk/images/dec-rebuild-gears.jpg`, resized).
- 01:48 `mount.py jog dec` (a nudge from home) filmed in 4K at 30 fps, 34 s:
  `PXL_20261204_014802999.mp4`, kept as `cache/video/dec-gears-20261204.mp4`
  (md5 4f58060f...; `-noloc` is the same without its location) and in the
  private release `dec-gears-20261204`. This is the video analysed above
  and by ChatGPT; it is not a handheld outdoor clip.
- The same move's motor orders and Dec counts, with times, are in
  `cache/movesound/20261204-014807-jog.json` (29 orders, 143 count readings)
  with the webcam's and microphone's recording beside it (`.mkv`): not yet
  set against the Pixel's frames.
- The rock test (power on, tube rocked by hand, 20 s of video) was tried
  three times (01:57, 02:00, 02:04) and never recorded: the phone on its lock
  screen twice, off the USB once. Nothing was lost; nothing was made.
