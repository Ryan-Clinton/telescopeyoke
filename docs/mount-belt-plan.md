# EQ3 Pro: belt drive on an ESP32 (a plan)

Written 6 December 2026, at the owner's request. Nothing here is bought,
built or proven yet.

## Why

The Dec axis loses 460-670" when it reverses (1-5 December 2026,
`cache/dec-tests.jsonl`), and ChatGPT's frame-by-frame look at the
4 December clip found 2.75-3.55° lost between the two brass gears at
each start: about 65-110" of the slack, measured at the sky. The rest is
in the worm and its wheel. A belt replaces those spur gears with a
toothed belt that has next to no backlash, so it takes away that part,
and only that part. The worm's own slack is the job for the tune at ANS
Engineering (call in on Tuesday 5 January 2027). The two work together:
belts first or after the tune, either order.

## What can be bought

No one sells a belt kit for the EQ3 Pro. Rowan Astronomy makes them only
for the HEQ5 Pro (£146) and the EQ6/NEQ6 (£159) at FirstLight Optics, and
Mastro-Tec offers an HEQ5 conversion. Kits for those mounts do not fit the
EQ3's motor housings. So this is a build: OnStep firmware on the ESP32,
two new steppers, GT2 belts and pulleys, and printed or cut brackets.
Several people have done it on the EQ3/EQ3-2 (IceInSpace and Stargazers
Lounge threads below), which is where the figures below come from.

## The parts

| Part | Have / buy | Notes |
|---|---|---|
| ESP32 | **have**: 2 × LOLIN D32 (15 Nov 2026) | Runs OnStepX; Wi-Fi and USB serial both work |
| Drivers | **have**: BTT TMC2209 V1.3 (one is the focuser's) | Two needed for the mount; buy a third or a pair if one is not spare. UART mode for current and microstep settings |
| Steppers | buy 2 | 0.9° (400 steps/rev) NEMA 17, about 40-48 mm long, 1.5-2 A rated, run at about 0.8-1 A. The IceInSpace builder recommends 400-step motors over 200-step for smooth tracking. Brands to look at: LDO, StepperOnline 17HM series, Moons'. Price check on AliExpress, eBay and one known retailer before buying |
| Pulleys | buy | GT2, 16 tooth on the motor (5 mm bore) and 48 tooth on the worm shaft (bore to measure). Builders used 40:16 and 60:16; 48:16 = 3:1 sits between |
| Belts | buy | GT2 6 mm closed loops, length set by the bracket (measure once the motors are placed) |
| Brackets | make | Printed PETG or cut aluminium, holding each motor on slotted holes to tension its belt |
| Power | **have** | 12 V from the SV241, as the mount now; two motors at 1 A sit well inside the AL-1250's 5 A |

Before buying the pulleys: take a Dec motor cover off and measure the worm
shaft's diameter and how much of it sticks out, and count the worm wheel's
teeth if it can be seen (the forums say 130 RA, 65 Dec; confirm).

## The figures

With a 3:1 belt, 400-step motors and 16 microsteps:

| Axis | Worm | Steps per turn of the axis | Arcsec per microstep |
|---|---|---|---|
| RA | 130 | 130 × 3 × 400 × 16 = 2,496,000 | 0.52" |
| Dec | 65 | 65 × 3 × 400 × 16 = 1,248,000 | 1.04" |

Sidereal tracking is about 29 microsteps a second in RA; a 2°/s slew is
about 13,900 a second, within what OnStepX on an ESP32 does. The camera's
scale is about 1.1"/pixel at 675 mm, so a Dec microstep is about a pixel:
fine for guiding, and the TMC2209 can interpolate to 256 for smoothness.

## The software

OnStep speaks the LX200 protocol, not SynScan, so the mount stops being a
SynScan mount to TelescopeYoke. It needs a mount driver for OnStep beside
`mount.py`'s handset link and `direct.py`, written as a project command
before its first use. All the limits and refusals stand as they are: 20°
altitude, 7.5 h from the meridian, 40° from the Sun, the motion lock,
`Mount.may_move`, no movement until home is recorded, and no GoTo until
a person has watched which way the Dec motor turns. OnStep's own limits
are set to the same figures as a second line. Tried in the demo first
(`simulator.py` given an OnStep mode).

Guiding: OnStep takes ST-4 pulses and LX200 pulse guide commands, so the
guider keeps working once the driver exists.

## The order

1. Measure the shafts and housings (daylight, covers off). Decide the
   bracket and the belt length.
2. Price check and buy the steppers, pulleys, belts (and a TMC2209 if
   needed). The owner checks out.
3. Bench: OnStepX on one LOLIN D32 with two TMC2209s and the steppers on
   the desk, driven from the laptop by USB. Check tracking rate, slews,
   current, heat.
4. Write the OnStep mount driver and its simulator mode; demo first.
5. Fit Dec only, leaving the SynScan board on RA. Measure the Dec slack
   on the fixed light (`landmark.py lash --pulses 20`, bearing 64.3°,
   11.5° up) and compare with the 4-5 December figures.
6. Fit RA. Measure periodic error and tracking on a star.
7. Record the result in `docs/validation.md` and `docs/results.md`.

The SynScan motor board, motors and handset are kept in a box, so the
mount can go back to how it is in an evening.

## To decide

- Belts before the ANS tune, or after it? After means one measurement of
  what the tune did and a second of what the belt did; before means ANS
  sees the finished drive.
- Dec only first (the axis with the fault), or both at once.

## Sources

- [Rowan HEQ5 Pro belt kit, FirstLight Optics](https://firstlightoptics.com/astronomy-mount-upgrade-kits/rowan-astronomy-sky-watcher-heq5-pro-orion-sirius-eq-g-belt-mod-kit.html)
- [Rowan EQ6/NEQ6 belt kit, FirstLight Optics](https://firstlightoptics.com/rowan-astronomy/rowan-astronomy-sky-watcher-eq6-neq6-neq6-pro-and-orion-atlas-eq-g-belt-mod-kit.html)
- [Mastro-Tec HEQ5 belt conversion, Astroshop](https://www.astroshop.eu/mount-repair-tuning/mastro-tec-conversion-belt-kit-for-heq-5/p,45255)
- [IceInSpace: EQ3 motorised with NEMA 17s and GT2 belts, worm ratios](https://www.iceinspace.com.au/forum/archive/index.php/t-169348.html)
- [Stargazers Lounge: EQ3-2 GoTo with NEMA 17 and ESP32](https://stargazerslounge.com/topic/425186-anyone-can-help-me-with-my-skywatcher-eq3d-eq3-2-mount-goto-diy-project)
- [OnStepX](https://github.com/hjd1964/OnStepX) and [its configurator](https://christm45.github.io/OnStepX-Configurator/)
- [Astrofriend: EQ6 belt drive with OnStep](https://astrofriend.eu/astronomy/projects/project-eq6-onstep/04-eq6-onstep.html)
