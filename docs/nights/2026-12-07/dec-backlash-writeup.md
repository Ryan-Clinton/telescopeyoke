# EQ3 Pro Dec drive: three weeks of lost-motion measurements (19 Nov – 7 Dec 2026)

Written for mount owners who might recognise the fault. Measured results are kept apart from what I infer. Comments welcome.

## The rig and how it's measured

- **Mount and scope:** a Sky-Watcher EQ3 Pro on its own motor board (first a Wi-Fi adapter, then the SynScan handset over USB), carrying a 150 mm f/5 Newtonian. The main camera is mono, 1.47"/px binned, and the guide camera 9.55"/px.
- **Motor counts:** the motor board reports 4,576,000 counts per turn on both axes, 715:1 overall. These counts are **open-loop commanded steps**: they say what the board sent to the stepper, not that the shaft, worm or axis turned.
- **How the tube's movement is measured:** by plate solving on stars, and in daytime or under cloud from a small fixed light a long way off, followed in the main camera. Movement along Dec is taken from fully engaged moves both ways, which lie 180° apart. Movement across Dec is measured too. RA tracking was off for the Dec tests.
- **What the terms mean (the 7 December definitions):**
  - **Lost:** motor travel counted before full engagement, minus what the tube did move the asked way. A wrong-way movement adds to it. Partial movement during the take-up is counted, so it isn't only motor travel with no tube movement.
  - **Engaged:** the first of three moves in a row each giving 80–125% of their count.
  - **Wrong way:** the furthest the tube went against the new direction before engaging.
  - Older figures (before 7 December) used a simpler "moves before the first half-sized move" measure, which understated the loss by 100–150".

## The fault

Since a service at the end of November, every true Dec reversal loses about 450–600" of commanded motor travel before the tube follows. It goes dead zone, then gradual take-up, then about 1:1. Moves that continue the same way are fine.

## 1. November: guide-rate symptoms and the clutch

**Guide-rate pulse test (19 Nov).** Guide rate 7.1"/s, 5 s pulses, the motor counts read back:

| Pulse | RA beyond tracking | Dec counts |
|---|---|---|
| North / South | — | +35.7" / −35.7" |
| East / West | +32.2" / −39.4" | 0 |

The board and the guide lead (ST4) both work. Yet in calibration, after the slack, **24 north steps moved the star 15" against 256" due**. RA followed properly.

**The clutch was the first fault.** During the evening:
- a plate solve found Dec had slipped 3°;
- with the clutch "a little tighter", the tube gave 12% and 20% of the commanded moves;
- after it was tightened hard, Dec held (two GoTos landed within 1', and Dec stayed put for an hour), and **the take-up then needed about 30–40 guide steps before full rate**.

The slack measured five different ways that night gave four different sizes. Before the service (14–15 Nov), calibrations took up the slack in 4–5 steps.

**20 Nov:** small Dec moves stuck, then jumped 20–50".

## 2. The service and adjustments

| Date | Work | Measured after |
|---|---|---|
| 19–20 Nov | Dec clutch tightened | slipping stopped |
| 30 Nov | worm cleaned and re-greased (crunchy; end plug too tight, set just short of tight); no worm end play felt *before* the plug was reset; clutch degreased; thrust bearing fitted on the main axis | turns both ways |
| 1 Dec | worm-block push screw backed off, block bolts snugged; "rock solid" by hand | 460–570" lost |
| 3 Dec | whole Dec drive stripped and rebuilt "loose but not too loose"; thrust bearing removed again; motor-to-train backlash nearly removed | quiet GoTos; about 540" lost (4 Dec) |
| 4 Dec | latitude bolts found slack (about 1 mm of rock), tightened | 569" of 672" lost (5 Dec, on a star) |
| 7 Dec, midday | play between the motor's gear and the first brass gear taken out; push screw loosened, so the worm sits deeper (tighter mesh) | see 5 |
| 7 Dec, 17:30 | balanced by hand with the motor off | see 6 |

The worm's end play hasn't been felt since the 3 December rebuild.

## 3. Pulse tests on stars (1 Dec, east of the pier)

11.2" pulses at 7.5"/s, a plate solve after each:

| Test | Commanded each way | Measured |
|---|---|---|
| Near the zenith, 12 each way | 134" | −2.4" / +3.2" |
| Near the zenith, 40 each way | 448" | +32.0" / −35.8" |
| Altitude 52°, 25 each way | 280" | +31.1" / −30.7" |
| After the worm-block adjustment, 15 each way | 168" | +4.5" / −7.9" |

These tests never reached full engagement. The per-pulse counts weren't logged that night, so "commanded" is rate × time here.

## 4. Lost motion against speed (5–6 Dec, on stars)

- **One test of 60 pulses** (5 Dec, latitude bolts tight): 569" of 672" was lost on reversal, still taking up at the end.
- **Reversals at 30, 60 and 120"/s** (6 Dec): 529–542" lost going minus and 436–473" going plus, **the same at every speed**. A move the same way as the last engaged at once.

## 5. Where in the gear train (video and before/after)

**The gears filmed.** Indoors, with the drive's cover off, the moves were filmed and set against the motor's own logged counts, matched to within 0.05 s:
- **the first brass gear follows the motor counts to about 18" rms**, at most about 50", through a reversal;
- **the second brass gear lags it by about 85–95"**.

So most of the 450–600" is lost after the second brass gear: the worm, the wheel, end float or the carrier. Two limits on that:
- it was one 1° move at seek speed, unloaded, near the pole, unlike the optical tests;
- the budget mixes separate experiments; it isn't one measurement of the whole train.

**Before against after the 7 Dec adjustments** (the same reversal test both times, scored the same way):

| | 6 Dec | 7 Dec (tighter mesh) |
|---|---|---|
| Lost | 407–419" | 399–412" |
| Engaged after | 18–20 moves | 14–17 |
| Wrong way | **22–32"** | **71–98"** |

**Tightening the mesh barely changed the lost motion but roughly tripled the wrong-way swing.**

**Small corrections (6 Dec, daytime):** each settles within 0.04–3.6" of a 2" target, but every reversal first swings 5–25" the wrong way, more after a longer fast move. A trial of blind pre-loaded compensation (7 Dec) still swung 87.5" the wrong way and took 322 s to settle. No working Dec backlash compensation yet, so guiding is north-only.

## 6. Balance and load (7 Dec evening)

The test: moves of 60" at 120"/s, 20 each way (16 for the 600 g runs), two rounds. A known weight was strapped 25 cm from the Dec axis.

| Load | Lost reversing to minus / plus | Wrong way, minus / plus |
|---|---|---|
| Balanced | 475–479 / 501" | 20–33 / 6" |
| Balanced, repeated | 535–544 / 534" | 40–43 / 4" |
| 300 g front | 514–521 / 525" | 35 / 6" |
| 600 g front | 507–532 / 533" | 46–52 / 3–4" |
| 300 g back | 553–567 / 548" | 20–21 / 4" |
| 600 g back | 573–578 / 579" | 12 / 4.5" |

- **Load never removes the loss.** Balance moves it by tens of arcseconds, about the same as the scatter between the two balanced runs.
- **The swing is one-sided:** 12–52" going minus, 3–6" (noise) going plus.
- **Moving 600 g from back to front, motors stopped, moved the image about 1,100".** The tube rests where the load puts it inside the slack.

## 7. Holding still, repeatability, how it's driven

- **Stopped inside the slack:** no movement over 30 s, so no creep or relaxation.
- **Take-up of a 720" reversal is gradual:** about 465" is lost, both ways.
- **Out and back inside the slack** (120/240/360"): it returns to within about 1", so it's repeatable and nothing slips.
- **Reversing 720" three ways**, after one continuous run-up, two trials of each:

| Reversing to | Continuous | Quick steps | Paused steps |
|---|---|---|---|
| Minus | 15–17" wrong way | 12–15" | 19–20" |
| Plus | about 3" | about 2" | about 3" |

The swing doesn't come from starting and stopping. The stepped moves overshot their counts by about 40", which is the motor, not the gears.

## 8. Along against across (reversing to minus, paused steps)

| Motor reversed | Along (+ = wrong way) | Across |
|---|---|---|
| 63" | +13" | 0" |
| 126" | +20" (peak) | −2" |
| 252" | +10" | −12" |
| 378" | −2" | −21" |
| 504" | −35" | −33" |
| 630" | −135" | −45" |
| 756" | −254" | −53" |

- **The wrong-way swing comes first; the sideways shift starts after it** and grows through the take-up.
- **The shift is about 50–55" every time.** It reverses with direction and is absent once fully engaged.
- **The ratio of sideways to along changes through the take-up,** so a fixed camera-angle error can't produce it.

## 9. Run-up before the reversal

Continuous run-ups of 60–1,200" past engagement, then a paused-step reversal to minus, two trials each:

| Run-up | Peak wrong way | At motor travel | Most sideways | Engaged by |
|---|---|---|---|---|
| 60" | 17.4, 17.0" | 126" | 51" | 630" |
| 120" | 17.2, 16.3" | 126" | 48–49" | 567" |
| 300" | 13.2, 13.5" | 126" | 50–51" | — |
| 600" | 13.9, 11.0" | 126" | 52–53" | 630" |
| 1,200" | 12.1, 12.7" | 126" | 55–56" | 630" |

- **A longer run-up gives slightly less swing, then it levels off.** It doesn't build up.
- **The peak is always at 126" of motor travel.**

**What doesn't fit:** the stepped test in section 6, repeated exactly, gave 45" and 38" wrong way, and measuring its frames again the same way as here agrees. Its run-up is stepped (60" moves with pauses); here it's one continuous move. A run with a stepped run-up and everything else as here is in progress. *Result to follow.*

## 10. Failed or inconclusive

- **A "rock the tube by hand, power on" test** was never recorded (phone problems), so there's no result either way.
- **The first look at the gear video** missed the lag between the brass gears. A frame-by-frame analysis corrected it.
- **Holding a brass gear while turning the motor** can't tell an internal gearbox from a free stepper rotor, so it was withdrawn. Turning the unpowered motor shaft by hand (30–60°, which is 151–302" at the axis) isn't evidence of a fault: an unpowered stepper turns from detent to detent.
- **Tooth counts from the video** were limited by perspective, so they aren't a result.
- **A first lost-motion measure** understated the loss by 100–150" and has been replaced (see the terms).

## Where it stands

**Established:**
- 450–600" of lost motion on every true reversal: the same at 30–120"/s, on stars and in daytime, never removed by balance, repeatable, not slipping, not creeping;
- about 1:1 once engaged;
- a one-sided wrong-way swing peaking early in the take-up;
- a sideways shift of about 50" during the take-up only.

**Ruled out or weakened:**
- speed;
- the length of the tests;
- motor scaling;
- the loose latitude bolts as the main cause;
- the clutch (once tightened);
- balance;
- the brass spur gears as the whole cause (85–95" of it).

The motor and its pinion are weakened but not excluded: that comes from one unloaded move.

**Suspected, not proven:** something at the worm, such as end float along its shaft, the worm block or carrier rocking, or a bearing housing. That's because the loss is after the second brass gear, the tube moves sideways while the slack is taken up, and tightening the mesh tripled the wrong-way swing.

**Next:** a physical check with the motor reversing, watching the worm shaft's ends and the block against a fixed reference, or a dial gauge. Nothing gets adjusted until it's known which part moves.

Has anyone seen a sideways shift like this on an EQ3/EQ5 Dec worm? Or the wrong-way swing growing as the mesh is tightened?
