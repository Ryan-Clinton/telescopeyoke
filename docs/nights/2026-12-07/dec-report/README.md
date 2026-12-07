# EQ3 Pro Dec drive: three weeks of lost-motion measurements (19 Nov – 7 Dec 2026)

> **The public version of this report is on my site: https://ryanclinton.uk/astro/2026-12-07-dec-backlash-investigation/** This folder keeps the data and the script behind it. Independent test results: [issue #2](https://github.com/Ryan-Clinton/telescopeyoke/issues/2).

An investigation report written for mount owners and engineers who might recognise the fault. Measured results are kept apart from inference throughout. Comments and challenges welcome.

## Contents

- **Data and figures:** every figure here is drawn from the CSV files beside this report by `make_report.py plot`, so you can redo it or run your own analysis.
- **The CSV files:**
  - `stepped_reversals.csv`: every move of the stepped tests (sections 5–6);
  - `reversal_looks.csv` and `reversal_moves.csv`: the continuously watched reversals (sections 7–9);
  - `holds.csv`: the motor-stopped holds (section 7);
  - `gear_video_vs_counts.csv`: the gear video against the counts (section 5).

## Method

### Rig

- **Mount:** a Sky-Watcher EQ3 Pro on its own motor board. Before 5 Dec it was driven through a Wi-Fi adapter, and since then through the SynScan handset over USB. On it is a 150 mm f/5 Newtonian with a 0.9× corrector (675 mm).
- **Main camera:** mono, 2.4 µm pixels, binned 2×2, giving **1.467"/px** and frames of 2720×1824 px.
- **Guide camera:** 9.55"/px binned, for section 1.
- **During the Dec tests:** RA tracking was switched off, the Dec motor's tracking rate was zero, and nothing else moved.

### Motor travel: board counts

The board reports **4,576,000 counts per axis turn**, so one count is 0.283" at the axis. That fits 715:1 overall with a 200-step motor at 32 microsteps. Every figure here labelled "motor counts" is the board's own position, read before and after each move. It is not rate × time.

```python
# direct.py: board counts to degrees
return 360.0 * counts / self.counts_per_turn[axis]
```

**The counts are open loop.** They say what the board sent the stepper, not that the shaft, worm or axis turned. A move is commanded as a speed for a time (120"/s for most of the tests here, capped at 10 s a command). The count read back after it is what's used, and it typically shows 63–64" for a 60" command because of the motor's ramp.

### The tube's movement: a fixed light, followed in the main camera

Under cloud, and on the 6–7 Dec tests, the target was a small fixed light a long way off, so with tracking off any movement of its image is the tube moving.

**Centroiding** (`landmark.track_light`):
- the brightest compact blob near the expected place is found;
- hot pixels (fewer than 4 lit pixels), two blobs of similar brightness, too little contrast (under 15× the noise) and large diffuse patches are all rejected;
- then a brightness-weighted centroid is taken, to a fraction of a pixel:

```python
wgt = np.where(box, np.clip(cut - back - 3 * noise, 0, None), 0)
mx, my = (xx * wgt).sum() / wgt.sum(), (yy * wgt).sum() / wgt.sum()
```

**Noise and cadence, measured:**
- **Motor stopped:** the median look-to-look scatter is **0.14"** (17 holds of 30 s). The slow wander over 30 s is −1.6 to +2.9", which may include settling or air movement.
- **Daytime scene with nothing moving:** 0.02–2.2" RMS, depending on exposure.
- **Exposures:** 0.2–2 s. The watched reversals got one look every **1.33–1.41 s**, even at 0.2 s, because reading the frame off the camera dominates. Short peaks during a continuous move can be missed, which is why the paused-step trials are the reference.

### Along Dec and across it

The camera sits at an arbitrary angle, so the direction of Dec movement on the image is measured rather than assumed. Two ways are used:

- **The stepped tests** (`lash`, sections 5–6) take the line that every accepted frame-to-frame shift mostly follows: the first singular vector of the shifts, each signed by its commanded direction.
  ```python
  xy = np.array([[s["dx_px"], s["dy_px"]] for s in good]) * np.array([[s["way"]] for s in good])
  line = np.linalg.svd(xy, full_matrices=False)[2][0]
  ```
- **The watched reversals** (`methods`, sections 7–9) take it from one fully engaged 240" move made just before the trials:
  ```python
  unit = np.array([b[0] - a[0], b[1] - a[1]]) / math.hypot(b[0] - a[0], b[1] - a[1])
  along = np.dot(p - base, unit) * per_px
  across = np.dot(p - base, [-unit[1], unit[0]]) * per_px
  ```

Engaged moves in the two directions lie 180° apart (checked on the 21:37 run), so the axis isn't skewed by a calibration error.

### Lost motion, engagement, wrong way (`landmark.lash_leg`)

For each reversal leg, per move: the counted motion `c` and the tube's movement the asked way `m`.

```python
for k in range(len(seen) - 2):
    if all(m is not None and c >= 0.5 * pulse and 0.8 * c <= m <= 1.25 * c for _, c, m in seen[k:k + 3]):
        engaged = k
        break
before = seen[:engaged] if engaged is not None else seen
lost = None if any(m is None for _, _, m in before) else sum(c - m for _, c, m in before)
```

- **Engaged:** the first of three moves in a row, each 80–125% of its count.
- **Lost:** the counted travel before engagement, minus what the tube moved the asked way. It includes partial movement during the take-up, and a wrong-way movement adds to it.
- **A missed picture** makes the figure unknown, never zero.
- **Wrong way:** the lowest point of the running sum before engagement.

**Older figures differ.** Before 7 Dec, the "slack" was the moves before the first half-sized move, which understates the loss by 100–150". The 6 Dec speed series (section 4) and the 5 Dec star test are travel to engagement by older criteria, so they aren't exactly comparable with the 7 Dec "lost" figures.

### The gear video

On 4 Dec, indoors with the drive's cover off, a phone filmed the two brass spur gears at 30 fps during one commanded move: an ordered wrong-way start, a fast and a slow stretch, and a reversal, unloaded, near the pole. The method:
1. Each gear's angle, frame by frame, was measured by an independent analysis of the video.
2. The board's Dec counts were logged every 0.08 s during the same move.
3. The clocks were matched by fitting the first gear's angle to the counts at every offset from 5 to 9 s in 5 ms steps. The best offset is 6.895 s, and the scatter doubles at ±0.05 s.
4. The fit's slope, 131.5° of gear per degree of axis, converts both gears to arcseconds at the axis.

The limits: one move, unloaded, at seek speed, unlike the optical tests.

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
- **the first brass gear follows the motor counts to about 17–18" rms.** Through the reversal it departs from them by at most about 50". In this reconstruction it departs by up to about 90" during the sharp, ordered wrong-way start at the beginning;
- **the second brass gear lags it by about 85–95"**.

So most of the 450–600" is lost after the second brass gear: the worm, the wheel, end float or the carrier. Two limits on that:
- it was one 1° move at seek speed, unloaded, near the pole, unlike the optical tests;
- the budget mixes separate experiments; it isn't one measurement of the whole train.

![Gear angles against counts](fig6_gears_vs_counts.png)

**Before against after the 7 Dec adjustments** (the same reversal test both times, scored the same way):

| | 6 Dec | 7 Dec (tighter mesh) |
|---|---|---|
| Lost | 407–419" | 399–412" |
| Engaged after | 18–20 moves | 14–17 |
| Wrong way | **22–32"** | **71–98"** |

**Tightening the mesh barely changed the lost motion but roughly tripled the wrong-way swing.**

![Before and after the mesh change](fig5_mesh_before_after.png)

The figure above shows round 2 of each run. Dotted lines are reversals to plus; both directions are plotted against motor travel since the reversal. In both directions, after the change the tube goes clearly negative (the wrong way) before following.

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

![Engagement by load](fig4_load_engagement.png)

The figure above shows cumulative tube movement the asked way against cumulative counts, round 2 of each load. The dip below zero going minus is the wrong-way swing.

## 7. Holding still, repeatability, how it's driven

- **Stopped at points inside the slack:** over 30 s it changes by −1.6 to +2.9", against 60–480" of slack taken. That's small enough to rule out creep or relaxation on the scale of the fault (figure below).
- **Take-up of a 720" reversal is gradual:** about 465" is lost, both ways.
- **Out and back inside the slack** (120/240/360"): it returns to within about 1", so it's repeatable and nothing slips.
- **Reversing 720" three ways**, after one continuous run-up, two trials of each:

| Reversing to | Continuous | Quick steps | Paused steps |
|---|---|---|---|
| Minus | 15–17" wrong way | 12–15" | 19–20" |
| Plus | about 3" | about 2" | about 3" |

The swing doesn't come from starting and stopping. The stepped trials finished about 40" further than the continuous ones, and the board counts show about the same extra commanded travel (774–777" against 733–735"). That's the motor ramp per move in the commands, not an independent measurement of the shaft.

![Holds](fig7_holds.png)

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

![Along and across against motor travel](fig1_reversal_along_across.png)

The motor travel at each step in this figure is estimated (the trial's counted total divided by the 12 moves); only the total was read from the board.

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
- **The peak is always at 126" of motor travel.** The looks are 63" of travel apart, so the true peak lies somewhere between 63" and 189".

![Run-up traces](fig2_runup_traces.png) ![Run-up against swing](fig3_runup_vs_swing.png)

**What doesn't fit:** the stepped test in section 6, repeated exactly, gave 45" and 38" wrong way, and measuring its frames again the same way as here agrees. Its run-up is stepped (60" moves with pauses); here it's one continuous move. So the same trials were run again with the run-up made as the stepped test makes it: 16 moves of 60" with 5 s pauses, everything else the same. The swing stayed small: **8–9" continuous, 12–13" quick steps, 15–16" paused steps.** The way the run-up is made isn't the difference.

**So the 38–45" of the stepped test against the 12–21" here is still unexplained.** The two still differ in several ways:
- the stepped test measures each move from the frame before, while here it's measured from one reference look;
- 2 s exposures there, against 0.2–0.5 s here;
- the stepped test takes a second picture a second after each move.

All the frames are kept, and this is the open question for the measurement.

## 10. Failed or inconclusive

- **A "rock the tube by hand, power on" test** was never recorded (phone problems), so there's no result either way.
- **The first look at the gear video** missed the lag between the brass gears. A frame-by-frame analysis corrected it.
- **Holding a brass gear while turning the motor** can't tell an internal gearbox from a free stepper rotor, so it was withdrawn. Turning the unpowered motor shaft by hand (30–60°, which is 151–302" at the axis) isn't evidence of a fault: an unpowered stepper turns from detent to detent.
- **Tooth counts from the video** were limited by perspective, so they aren't a result.
- **A first lost-motion measure** understated the loss by 100–150" and has been replaced (see the terms).

## Where it stands

**Established:**
- 450–600" of lost motion on every true reversal: the same at 30–120"/s, on stars and in daytime, never removed by balance, repeatable, with no significant slipping or creep detected under the tested conditions;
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
