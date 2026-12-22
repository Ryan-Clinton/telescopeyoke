# EQ3 Pro: belt drive on an ESP32 (a plan)

Written 6 December 2026, at the owner's request. Nothing here is bought,
built or proven yet. The aim: a better mount at the least net cost, using
what is already here, paid for in part by selling the SynScan motor kit.

## Why, and what it can be expected to fix

The Dec axis loses 460-670" when it reverses (1-5 December 2026,
`cache/dec-tests.jsonl`). Two measurements say where some of it is; neither
yet says where all of it is:

- The 4 December clip, measured frame by frame: 2.75-3.55° lost between the
  two brass gears at each start, about 65-110" at the sky
  (`docs/nights/2026-12-03/chatgpt-gears/`).
- The Dec motor's output shaft turns 30-60° by hand between stops (the
  owner, 6 December 2026; whether it does so powered is not yet known):
  about 200-450" at the tube, the size of the dead zone
  (`docs/agents/owner-jobs.md`).
  Superseded: on 7 and 12 December the gears were filmed against the motor's
  counts, and the motor and first gear followed them. Most of the loss is after
  the second brass gear, which a belt would not replace
  (`docs/dec-investigation.md`).

A belt drive replaces the motor, its gearbox and the spur gears together,
so if the shaft play holds when powered, the belt takes out both of those.
What is left in the worm, its end float and the axis is not measured.
The owner-jobs check (powered, gear and bracket marked, swing measured)
settles it before anything is bought; the ANS visit (5 January 2027) deals
with the worm either way.

## The costs (6 December 2026)

Prices as listed that evening, delivery to Ballymoney. Each item at
AliExpress, eBay UK and a known retailer.

### Already here

| Part | What |
|---|---|
| Controller | 2 × LOLIN D32 ESP32 (15 Nov 2026) |
| Driver | BTT TMC2209 V1.3 (one; the focuser has its own) |
| Power | 12 V from the SV241, as the mount has now |
| Tools | hex keys, the spanner that took the Dec apart, grease and cleaning kit |

### Essential

| Part | AliExpress | eBay UK | Retailer |
|---|---|---|---|
| **Recommended**: 2 × 0.9° NEMA 17 with a plug-in lead, from the UK | - | AFDE 17HD4209Z, 0.9°, 1.5 A, socket on the motor, 35" lead, £12.81 each for 2, sent from Dunstable (e-kingdom68, 99.7%): https://www.ebay.co.uk/itm/227502358235 | - |
| Also with a plug-in lead | LDO-42STH48-1684MAC, £36.19 each, 12-15 Dec, 3 left: https://www.aliexpress.com/item/1005004403212940.html | LDO 42STH48-2004MAH, £54.99: https://www.ebay.co.uk/itm/178292774527 | - |
| (not chosen: no-name, slow delivery) | 17HS8401S-0.9, 52 Ncm, 1.8 A, £12.59 each, delivery £10.36, due 6 Feb 2027: https://www.aliexpress.com/item/1005008844521729.html | - | - |
| (not chosen: leads fixed to the motor) | Jkongmotor JK42HM48, £9.49: https://www.aliexpress.com/item/1005001779249752.html | makershut 0.9°, £23.09: https://www.ebay.co.uk/itm/157293751479 | StepperOnline 17HM19-2004S, £9.01: https://www.omc-stepperonline.com/nema-17-bipolar-0-9deg-46ncm-65-1oz-in-2a-2-9v-42x42x48mm-4-wires-17hm19-2004s |
| 2 × GT2 3:1 pulley sets (16T + 48T) with belt | £8.04 a set, free shipping: https://www.aliexpress.com/item/1005010709777919.html | pulleys £2.85-5.95 each, any bore: https://www.ebay.co.uk/itm/126534177090 ; closed belts from £2.25: https://www.ebay.co.uk/itm/283194907394 | - |
| 1 × TMC2209 V1.3 (the second axis) | BTT £3.55: https://www.aliexpress.com/item/33028050145.html | 4 for £21.49 + £3.40: https://www.ebay.co.uk/itm/117493486907 | - |
| 2 × motor brackets | printed by the 3D printer man (no printer here) | | |

Whole set: about **£45** (two UK motors £25.62, two AliExpress pulley
sets £16.08, one driver £3.55), plus the brackets.

The 48T pulley's bore has to match the worm shaft, which is not measured:
order after measuring it.

### Optional

- A spare 0.9° motor (about £9) and driver (£3.55).
- Belt tensioner idler (£2-4 on eBay), if the bracket cannot slide.

### Resale of the SynScan kit (eBay UK, sold)

| Sold | What | Price |
|---|---|---|
| 21 Nov 2026 | SynScan upgrade kit EQ3/EQ5, opened, never used | £89.10 + £3.89 |
| 9 Nov 2026 | SynScan GoTo upgrade kit EQ3-2, used | £200 (best offer accepted) + £5.80 |
| 27 Oct 2026 | Dual-axis motor drive with handset, EQ3-2, new | £159 |
| 12 Sep 2026 | EQ3 dual-axis GoTo motors, used | £65 |

Search: https://www.ebay.co.uk/sch/i.html?_nkw=skywatcher+eq3+synscan+motor+kit&LH_Sold=1&LH_Complete=1

With handset, motors and board together, £90-200; a complete kit with the
handset at the upper end. **Net: the conversion costs about £45 and the
kit sells for £90-200**, once it has been proven on the sky and the kit is no longer
the fallback.

## How it is controlled: our own firmware, not OnStepX

Two ways were weighed:

| | Our own ESP32 firmware speaking the SynScan motor-board protocol | OnStepX |
|---|---|---|
| TelescopeYoke's side | `direct.py` already drives a SynScan motor board by that protocol (counts per turn, rates, GoTos, pulse guiding): unchanged | A new LX200 mount driver, a simulator mode, guiding re-done |
| Safety layer | `Mount.may_move`, the limits, home recorded, Dec direction watched: all unchanged, already proven | Re-done against a new driver, plus OnStep's own limits to keep in step |
| Firmware | New, small: two TMC2209s on step/dir and UART, the board's command set as `direct.py` uses it. The focuser's firmware in `firmware/focuser/` is the model | Mature, configured not written |
| Fits the design principles | "Small and specific", "one person can read the lot" | A second control system to understand |

AstroEQ takes the same approach as the first column (a home-made board that
answers as a SynScan motor board). **Own firmware is the choice**: it keeps
everything above it as it is, and the only new code is the firmware and
its bench test. OnStepX stays the fallback if the firmware stalls.

## The figures, and what is still to verify

- RA worm: 130 teeth (`docs/autoguiding.md`: 35,200 board counts per worm
  turn). The board reports 4,576,000 counts per turn on **both** axes, so
  the Dec gearing equals RA's overall; the forums' 65-tooth Dec worm is not
  confirmed. Count the Dec wheel's teeth with the cover off.
- With a 3:1 belt, 400-step motors and 16 microsteps, a 130-tooth worm
  gives 2,496,000 microsteps a turn (0.52" each). The firmware reports its
  own counts per turn, so `direct.py` follows whatever the ratio is.
- Speed: a 2°/s slew is 2.2 turns a second at the motor (130 rpm) with a
  130-tooth worm, well inside what a 0.9° NEMA 17 does at 12 V; 13,900
  steps a second at 16 microsteps, easy for an ESP32.
- Torque: 44-46 Ncm holding, times 3 by the belt, then the worm; the
  original motors are far smaller. Ample; confirmed on the bench by slewing
  with the tube loaded and out of balance.
- Clearances: the worm shaft's diameter and stick-out, room for a 48T
  pulley (about 31 mm across) inside or outside the housings, and where a
  motor can sit. Measure with the covers off before ordering pulleys and
  drawing brackets.

## The order

1. The owner-jobs check of the Dec motor's shaft play, powered.
2. Covers off: shaft diameters and lengths, Dec teeth, room for pulleys
   and motors. Draw the brackets for the 3D printer man.
3. Order the parts above.
4. Write the firmware as a project command's firmware (`firmware/mount/`)
   and bench it: one LOLIN D32, two TMC2209s, the motors on the desk,
   `direct.py` talking to it as a board. Then `simulator.py`, demo first
   as for any change to how the mount moves.
5. Fit Dec. Measure the slack on the fixed light (`landmark.py lash
   --pulses 20`, bearing 64.3°, 11.5° up, drawtube about 35 mm out) and
   compare with 4-5 December.
6. Fit RA; tracking and periodic error on a star.
7. Results into `docs/validation.md` and `docs/results.md`. Then sell the
   SynScan kit.

## Sources

- Belt kits for other mounts only: [Rowan HEQ5 Pro](https://firstlightoptics.com/astronomy-mount-upgrade-kits/rowan-astronomy-sky-watcher-heq5-pro-orion-sirius-eq-g-belt-mod-kit.html) (£146), [Rowan EQ6](https://firstlightoptics.com/rowan-astronomy/rowan-astronomy-sky-watcher-eq6-neq6-neq6-pro-and-orion-atlas-eq-g-belt-mod-kit.html) (£159), [Mastro-Tec HEQ5](https://www.astroshop.eu/mount-repair-tuning/mastro-tec-conversion-belt-kit-for-heq-5/p,45255)
- EQ3 belt builds: [IceInSpace](https://www.iceinspace.com.au/forum/archive/index.php/t-169348.html), [Stargazers Lounge](https://stargazerslounge.com/topic/425186-anyone-can-help-me-with-my-skywatcher-eq3d-eq3-2-mount-goto-diy-project)
- [OnStepX](https://github.com/hjd1964/OnStepX)

## What a belt would and would not take out (12 December 2026)

Filmed during a lash run, about 63" of the 358" lost was between the two brass gears and
about 295" after them ([dec-gears](nights/2026-12-12/dec-gears.md)). A belt in place of the
brass gears alone could remove about a fifth of the Dec slack at most.
