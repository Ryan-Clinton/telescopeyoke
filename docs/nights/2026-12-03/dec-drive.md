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
| 17:45 | GoTo, board's full speed | counted as arrived | tube did not turn. Same moment: the cooler drew nothing (12 V lost) |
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
held -5 °C on about 10% of its power through every move, the 12 V never
dropped, and the Wi-Fi kept answering (the keeper's own readings).

## What the pattern says, measured apart from inferred

Measured or seen:

- Every GoTo crunched or failed on Dec (17:45, 18:31, ~18:55, 19:51, 19:56,
  20:19, 20:28). That includes the last one, at no more than about 1.5°/s
  in the board's low-speed mode.
- Every Dec jog of 10° or less was heard as fine or only sticky at the
  start, at 2.5°/s uncapped as well as at 0.5°/s.
- The owner saw the gear from the motor to Dec slipping, once (about
  19:00).
- Two jogs ended off where they began by the counts (0.52° short; the
  nudge 1.1° past home). The counts are the motor's: they show what the
  motor turned, not the axis.

Inferred, not shown:

- **Speed is not the whole story.** The 20:28 GoTo crunched at about
  1.5°/s, slower than the uncapped jogs at 2.5°/s that were fine.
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

1. Clutch off, turn Dec by hand from 90° down to 55° and back, slowly (the Dec axis reading; at home it is 90°).
   A tight spot by position shows here with no motor at all.
2. Clutch on, the motor's gear marked against its shaft (a pen line), then
   jog Dec in 10° steps from 90° down to 55°. A crunch at one place, with
   the mark not moved, is the worm or the wheel at that place; the mark
   moved is the gear slipping on its shaft.

## What we would like advice on

- Where to look first: the motor gear's grub screw, the mesh between the
  motor's gear and the worm, the worm's end float with the thrust bearing
  out, or the worm against the wheel at one place.
- Whether taking the thrust bearing out leaves the worm free to move
  along its length, so it binds or skips under a GoTo's load and not
  under a jog's.
- How tight the motor gear's mesh should be, given that the backlash there
  was taken almost to nothing today.
