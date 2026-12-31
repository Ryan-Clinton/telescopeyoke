# Why the 183M's cooler plunges as it starts

[All docs](../README.md) · [Validation](../validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault) · [Offering to INDI](offering-to-indi.md#the-altair-driver-the-cooler)

30 December 2026, from the records kept since 19 November and one test on the camera that morning.

**Shown: the camera starts its cooler again with the power it had when it was switched off.** Switched off cold and started warm, it
cools at the old power, whatever target it is given, and lets that power go only slowly. It is not making for its own 10 °C. **Software can bring the power down**, and the start after that is gentle.
Cutting the USB power neither clears it nor, it appears, stops a running cooler. INDI's driver, as mended here, lets it go first: shown on the camera with 31% kept (2.19, below).

## The test's result, 30 December, 11:11 to 11:36

`./ty indicam memory`, driver 2.16, 12 V in throughout, nothing shut off ([every reading](../nights/2026-12-30/cooler-memory.json)). Expected beforehand, from the figures below: about 18% as found.

| Start | Power when it stopped | First power | Furthest below its set point |
|---|---|---|---|
| as found, eleven hours after the plunge of 00:12, target 10 °C **above** the sensor | about 31% | **18 to 21%** | let go in nine short spells, 3 °C at the deepest |
| the power brought down first | nothing | **0%** | 0.7 °C |
| a minute off with the power up | 11.5% | **9.8%** | 1.2 °C, ended at once |
| a USB power cut with the power up | 11.5% | **11.5%** | none, ended at once |

- **It is kept in the camera, and for hours**: the cooler was not used between the two runs. That the 12 V stayed in overnight is as far as is known; nobody recorded it.
- **Let go by software**: with the cooler on and its target above the sensor, the power fell from 18% to nothing in under a minute of cooling, in spells over three minutes. It falls while the cooler is on: off, little or none is lost.
- **The USB power cut did not stop the cooler, by the temperature**: 17.6 °C before it and 16.1 °C at the first reading 27 s later, still at its 16.8 °C target; switched off, it warmed about 3 °C in that time earlier in the
  test. One cut, and the camera could not be read during it.
- **Nothing read is not nothing kept.** With the target 10 °C above the sensor the power read 0%, and three seconds later, the target 2 to 5 °C above, 6.6 to 11.5% again (11:26:48, 11:34:52). So a start that waits for 0% at one target
  far above is fooled by about 10% kept: on a pretend camera with these figures, one target 20 °C above and no look nearer goes 3.1 °C below its set point, as with no cure. Driver 2.17 looked nearer, but once: with the power told 4 s late it went 2.6 °C below. 2.18 watches there for 7 s and does not. Brought nearer by stages (10, 5, 2 °C) it does not.
  `./ty indicam memory --cure` is that start on the real camera, with the same guards: run on 2.18 (next).
- **Both cures tried on the camera, 13:07 to 13:25, once each.** *The keeper* ([log](../nights/2026-12-30/keeper-warm-restart.txt)): closed cold at 14.0 °C with 8% power, started again 88 s later at 19.2 °C; 0.3 V found and let go in 30 s, and in the readings of the next
  two minutes the sensor was never below its set point. Its first try, at 12:53, never finished and was stopped: the camera warms a degree or two by being open, and the targets did not follow it (`9687df73`). *INDI's driver 2.18* ([readings](../nights/2026-12-30/cooler-cure-2.18.json)): 11.5% kept, off a
  minute, asked for 1 °C below the sensor: settled in 151 s, at most 0.3 °C below its set point.
- **2.18 had little to spare.** The power showed again at each look nearer, 16%, 5% and 13%, with half a minute of nothing between, so it hardly goes while the target is 20 °C above and nothing is given. It was gone at the look after. After four such rounds the driver starts whatever is left, so more kept
  is not shown to be safe: C9 leaves about 30%.
- **2.19 does not wait at nothing** (30 December, after that): once power shows, its target comes nearer by steps, 20 to 2 °C above, so the cooler goes on giving a little, and what will not go in 10 minutes ends as an error, the cooler off. On a fake camera that holds what it keeps while it gives nothing,
  2.18 failed from 5% kept up, and 2.19 started gently at 5 to 30% ([the figures](offering-to-indi.md#a-temperature-asked-for-as-it-connects)). On the real camera: next.
- **The plunge of last night, on driver 2.19, did not come: 30 December, 14:21 to 14:52, once** (`./ty indicam memory --cure --kept 30`, [readings](../nights/2026-12-30/cooler-cure-2.19.json)). Switched off at 31.1% and about 0 °C, left three minutes, asked for 21.6 °C with the sensor at 22.6: the cooler started
  at 31.1%, let it go in spells as the target came nearer, and settled in 202 s. The sensor went no lower than 20.0 °C; at 00:12, with 32.8% kept and driver 2.14's start, it went to 10.3. 2.19 starts nothing with power left: after 10 minutes it is an error, cooler off (by reading, not run).
- One run of each start, at 10% power and a small way below the room. That a big plunge is prevented the same way from 30% was shown once, by the start as found.

## The three-hour run (C9), every go: what failed was not always the camera

`./ty ekoscold bench`: Ekos's Scheduler takes pictures on the cold camera while it is lost on purpose, four times in all ([the row](ekos-sky-test.md)). **Go 8 passed whole, on the driver to be sent**, with KStars as released. The half on our changed KStars passed in go 7, on 2.21, and has not been run on 2.23. All are kept, the stopped ones too.

| Go | Driver | What failed | What happened | What it shows of the cooler |
|---|---|---|---|---|
| [1](../nights/2026-12-30/c9-1-target-refused.json), 29 Dec 23:42 | 2.14 | **the driver** | cold, lost, back; it refused the temperature asked for as it connected, and the camera stayed warm. Mended in 2.15 | nothing: the cooler was off |
| [2](../nights/2026-12-30/c9-2-plunge.json), 30 Dec 00:12 | 2.14 | **the camera's cooler** | the plunge: 10.3 °C, set to 21.1. The service's own watch shut it off; this record has one reading, the rest are in the table below | the fault itself |
| [3](../nights/2026-12-30/c9-3-test-stopped-at-start.json), 30 Dec 14:52 | 2.19 | **the test** | stopped at 19.9 °C for falling 2.7 °C in a minute, its limit 2.5; the power never read above 3%, and starts that passed that day fell 2.8 and 3.4 | no plunge; too short to show more |
| [4](../nights/2026-12-30/c9-4-test-stopped-after-loss.json), 30 Dec 14:57 | 2.19 | **the test** | 21.8 to -5 °C in 29 minutes, two good pictures, lost at -5.4 °C with 38% power, back three minutes later at about 18 °C, no plunge, cooling again and at 15 to 16 °C when the test stopped it: it had taken -5.4, the last reading before the loss, for the first one after it, so nothing counted as colder | that start did not plunge; **not** that it gets cold again, or that good pictures follow |
| [5](../nights/2026-12-30/c9-5-old-step.json), 30 Dec 15:47 | 2.19 | **the driver**, in a small way | 23.3 to -5 °C in 31 minutes, two good pictures, lost at about -5.5 °C, back three minutes later at 17.8 °C, its power let go in four minutes, then 21.3 to 17.9 °C in 47 s at 5 to 8% power: the test stopped it at 4.1 °C in a minute | no plunge, but faster than the 1 °C a minute asked for; go 4 did the same, unnoticed |
| [6](../nights/2026-12-30/c9-6-target-dropped.json), 30 Dec 16:48 | 2.21, just started | **the driver**: [our cure](#a-fault-of-its-own-the-start-that-never-cooled), on a sensor that began warmer than it settles | asked for -5 °C, it stayed at 24 °C for 12 minutes, the cooler off and nothing under way by the driver's own word; stopped by hand. What the driver said was lost: the record kept 60 lines, all the focuser's. The same start a quarter of an hour later cooled as it should | nothing: it never cooled |
| [7](../nights/2026-12-30/c9-7-wheel-lost.json), 30 Dec 17:03 | 2.21 | **the filter wheel's INDI driver**, and the test, which did not allow for it | 24.4 to -5 °C in 31 minutes; all four losses made and got over, below. The USB power cut took the wheel with the camera, as they share the hub's socket, and its driver went on writing to the wheel that had gone: 3 R frames and the second target of the first list never came | **after a loss it gets cold again, without a plunge, and takes good pictures**: once from warm, three times still cold. 2.7 °C in a minute at the most |
| [8](../nights/2026-12-30/c9-8-passed.json), 30 Dec 20:47 | 2.23 | **nothing: passed** | KStars as released only. 22.9 to -5 °C in 30 minutes; both losses made and got over, and both targets reached their counts, 13 of 13, then 4 more round a stop. The wheel lost its power with the camera again, and [its changed driver](offering-to-indi.md) (`b6fcaa4`) brought it back in 12 s | **the same on the driver to be sent**: after 184 s disconnected the sensor was at 19 to 21 °C, the cooler started with power kept from before, and it went back to -5 °C in 34 minutes with no plunge. 2.9 °C in a minute at the most |

**Go 8, what it does and does not show.** 17 good frames of 28, the sensor -5.9 to -4.9 °C; the other 11 were taken by Ekos while the camera was still warm after the first loss, turned down, and taken again. KStars as released connected the camera again by itself after the power cut (12 s, still cold), but took no picture until our own watch gave it the list again, 150 s after the last one; it was so in go 7 too. After the disconnection our watch did both. Warmed in 30 minutes, the cooler off. Not shown: a loss with our changed KStars on 2.23, stars (the cap was on), a whole night.

**Go 7, loss by loss** (`./ty ekoscold look`: "PICTURES GOOD", 23 of them, the sensor -6.0 to -4.5 °C):

| | KStars 3.8.6 as released | Our changed KStars, our watch left out |
|---|---|---|
| Disconnected in INDI | back in 184 s, by our watch; 17 to 21 °C by then; -5 °C again 32 minutes later, then good pictures | back in 5 s by itself, still cold |
| USB power cut | back in 12 s by itself, still cold; good pictures once our watch had given the list again | back in 12 s by itself, still cold; good pictures |
| Its list | not finished: 6 of 6 in L, 0 of 3 in R, the second target not begun | finished: 6 L, 3 R and 4 L |

Every frame was in 16 bits, at the gain, offset and readout speed asked, and every good one said both its readout speed and its set temperature. A stop held until it was taken back. Warmed in 30 minutes, the cooler off.
**Helped by hand:** the wheel's driver was started again from outside at 18:36, too late for the first list, and at 18:46 straight after the second power cut. The test does that itself now (`b0e92d07`). **Not shown by it:** a warm start with much power kept, and the driver after 2.21 (go 8, and the start with 31% kept on 2.23, since).

**What go 5 found.** INDI's ramp takes its first step from the sensor as it reconnects (17.8, so 16.8 °C) and never raises a step. While the driver lets the kept power go the sensor warms to 21 or 22 °C, and the driver then gives the camera the old step
at once, 4.5 °C below. Go 4: first reading 17.3, cooling from 20.3 °C, about 2.3 °C a minute. The drop is as large as the warming in between, so a camera back while still cold could fall much further; that is from reading the code, not seen. The warm start with 31%
did not show it, having no ramp to follow. Mended in 2.21, on a fake camera so far ([how](offering-to-indi.md#a-temperature-asked-for-as-it-connects)); the test's limit stays.

In go 4 Ekos took nine more pictures after the loss, all at 15 to 20 °C, so none counts. The limits changed after goes 3 and 4 are the test's own (`b7b36b2d`, `8b5bae72`): 4 °C a minute for the first 8 °C, then 2.5 as before, and a stall counted from the
warmest reading. The plunge of go 2 is still refused by them (`tests/test_indicam.py`), and the shut-offs in the service, which stopped it, were not touched.

**What a pass takes:** good pictures after each loss, not a cold sensor alone. A picture counts when it was taken within 1 °C of the target. `./ty ekoscold look FOLDER` then opens each one: whole, not blank, not full, no two the same, and at least one after every loss. The cap is on, so a pass says nothing about
stars.

## A fault of its own: the start that never cooled

30 December, 16:48, go 6 above. **Explained, by driver and by build, on the fake camera; ours, not INDI's; the mended start shown on the real one on 31 December.** Not part of the plunge: our cure for the plunge brought it in. On a real night it would be a warm camera and no usable pictures, so the driver was not to be offered until the mended start had been shown on the camera too.

**The cause.** While the kept power is let go, a fall of 1.5 °C switches the cooler off until the sensor is back within 0.5 °C of where it began. This start began at about 25.7 °C, warmer than the room keeps the sensor, which then settled at 24.0 to 24.5, so that never came. After 10 minutes the
driver ended it as an error, shown for half a second. It needs no kept power, only a sensor that falls by itself. **Whose:** of 12 starts on each build, 2.14 and 2.16 always cooled, as did INDI's own; 2.17 failed from the warmest; 2.18, 2.19 and 2.21 failed 5 ([every start](../nights/2026-12-30/cooler-start-by-build.txt)). 2.22 cooled in all 12, and leaves a failed start in Alert until
it is asked again. **2.22 was not used:** with readings that jump as the real ones do while pictures are taken it could still fail to start, 4 tries of 4 on the fake camera. 2.23 goes by the middle of the last five readings, and started every time there. **On the camera, 30 December, 19:28 to 19:46: 6 starts of 6 cooled**, each after a USB power cut, three of them with pictures taken from the first moment, the target given after 45 to 47 s and at most 3.1 °C in a minute ([three](../nights/2026-12-30/cooler-starts-2.23.json), [with pictures](../nights/2026-12-30/cooler-starts-2.23-exposing.json)). No power was kept, and none began on a sensor that settles well below where it began, so none was a start of that kind; the next ones were. **A warm start with 31 % power kept, on 2.23, 20:43 the same evening: no plunge**, settled in 171 s, at most 1.6 °C below its set point ([record](../nights/2026-12-30/cooler-power-kept-2.23.json)), as on 2.19 that afternoon.

**The same kind of start on the camera, 31 December, 00:25 to 00:52, two of two cooled** ([every half second](../nights/2026-12-30/cooler-starts-lib62-heated.json); the build to be sent, `5e2bf3c`, with the makers' new library). Ten minutes of pictures with the cooler off brought the sensor to 27.1 and 26.6 °C. Before any target was given it fell 1.6 °C, the driver switched the cooler off, and it came back to 25.8 and 25.3 °C at most, never within 0.5 °C of where it began: where the older rule waited for good, this one went on, its target given after 78 and 80 s, at most 2.3 °C in a minute.
An older driver was not run beside it, so the hang itself was seen once, on 30 December. The power read 0 throughout, so the driver's line that power had been kept from before was wrong there: since `8a0975c` it says only that the sensor fell. A [plain start](../nights/2026-12-30/cooler-starts-lib62.json) at 00:21, from 26.2 °C, cooled too.

What was known and not known before that:

| Known | Not known |
|---|---|
| Driver 2.21, started two minutes before; its first connection, after the check's 8 s USB power cut. -5 °C asked for with INDI's ramp at 1 °C a minute | whether the driver took the target and switched the cooler on: what it said was lost |
| 25.4 °C at the first reading, 24.2 °C 20 s later, then 24.0 to 24.5 for 12 minutes; power 0 at every reading | whether that first fall was a moment's cooling or only the sensor settling |
| At 17:01 INDI said: temperature Idle, cooler off, connected | what put them so: the letting go of the kept power ending with an error does (by reading), and so does a cooler-off from a client |
| The same driver process, at its second connection, cooled as it should at 17:03 | whether the first connection matters: once each |
| | whether an older build of ours, or INDI's own driver, does it too: a fault found, or one we made |

From this go on the check says the driver's own lines, and ends about 15 s after a target is let go (`9ac6aee6`): for this fault that is after the driver's 10 minutes, not at once. What Ekos would have shown is not known.

## What the records show

The power is the cooler's own figure, as a share of its most. "First power" is the first one read above nothing after the start.

| Start | How the cooler last stopped | Power then | Between | First power | Furthest below its set point |
|---|---|---|---|---|---|
| 19 Nov 16:43, ours | cut off in a runaway | not read | closed 10 min | not read | about 20 °C, to -8.8 °C |
| 20 Dec 02:13, INDI 1.9.9 | lost at -5 °C at 01:06, never warmed slowly | not read | about an hour | not read | 10.4 °C (it had been given 22.9 °C), shut off |
| 20 Dec 08:43, ours | cut off in that plunge | not read | USB power cut | not read | 8.6 °C, back in two minutes |
| 29 Dec 03:54, ours | cut off at -4.8 °C at 03:41 | not read; 38% as it came to -5 °C | USB power cut | 33% | 7.1 °C, stopped by hand |
| 29 Dec 03:59, ours | after that one, a warm-up cut short | 30% | USB power cut, off 2 s | 13% | 3.1 °C |
| 29 Dec 04:02, ours | after that one | 10% | USB power cut, held at 35 °C until idle, off 2 s | 10% | 2.7 °C |
| 29 Dec 07:48, ours | handed over at -0.4 °C | 29.5% | off 30 s, no power cut | 29.5% | 5.4 °C, to 3.4 °C |
| 30 Dec 00:12, INDI | lost at -5.4 °C | 32.8% | off 7 min, no power cut | 31.1% | 10.8 °C, shut off |

Every start after a slow warm-up to near the room was gentle, at 0 to 8% and never more than 2 °C below its set point: 20 Dec 08:49, 09:31, 09:33 and 09:36; 29 Dec
02:30, 04:14, 05:17, 06:20, 08:10 and 12:41. So was 29 Dec 23:42, 3%, after its 12 V had been out. The start of 29 Dec 02:22 (15%, 2.4 °C below) lies between: the
power at the end of the warm-up before it was not kept.

**How fast it lets go.** At 07:48 the power went from 29.5 to 18% in 90 s with the sensor 3 to 5 °C below its set point. A controller that adds up its error fits those 25
readings to 0.04 V (0.05 V for each degree, and 0.002 V for each degree each second); one with no memory fits them to 0.16 V.

## What changed: why it began on 10 November, and again on 20 December

From every cooling log kept, the commits and the notes, 30 December 2026. **The camera has been cooled by this project since 4 November**, not for months: it was
Gary's before that, and how he ran it is not in our records. It plunged on its sixth day here. Our notes of 18 November have Gary saying that it runs away when its 12 V goes in with
the cooler on, so it seems to have been known to do so before any software of ours; his own words were not kept.

**Not a new version of anything, on what is kept.** What changed each time is how the cooler had last been left.

| When | Runs in the logs | How each ended | Starts |
|---|---|---|---|
| 4 to 5 November | 8 | the slow warm-up (one only to 0 °C) | gentle, first power 0 to 3% |
| **10, 18 and 19 November** | the incidents | **the 12 V fell out, or was not in, with the cooler on** | -21, -17.6, -19.1, -4.6, -7.3 and -8.8 °C |
| 22 November to 18 December | 23 | the slow warm-up in 22; 3 December, 02:30, cut off at about -4 °C | none seen more than 1.5 °C below its set point |
| **from 20 December** | see the table above | **several cut off cold with the 12 V left in** | the plunges |

- **First bad: 10 November.** The 12 V lead fell out with the cooler asked for -5 °C. A controller that adds up its error goes on adding while nothing is cooled. Our keeper of 5 November made that worse, taking the set point down on a timer
  whether or not the sensor followed. Mended from 10 to 19 November: the ramp waits for the sensor, and the camera is closed when it draws nothing.
- **Second: the move to INDI, 17 to 20 December.** Until then nearly every run of ours ended by its own warm-up. From 17 December the camera could be let go cold for another program (`9e21a82d`). On the night of the 19th INDI's driver had it and lost
  its cooling at about 01:06: Ekos had loaded the driver's saved settings, which stopped the cooler at -5 °C (`c12c9349`). Nothing warmed it, and the 02:13 start plunged. The later ones follow plunges, checks cut off cold and hand-overs. So **our migration
  did bring it back**, by leaving the cooler cold, not by the commands it starts it with.
- **Last known good:** end by the slow warm-up, the 12 V in throughout. Good on the code of 4 November and on today's.

**Same code, minutes apart.** 20 December: 08:43 plunged (8.6 °C), was warmed slowly, and 08:49 was gentle. 29 December: 02:30 gentle, 03:54 plunged (7.1 °C). `altair.py` and `keeper.py` had no commit between either pair. What differed was how the run before had ended.

**The library:** our copy is of 18 October, the same file before the first plunge and since. INDI's driver has its own, newer one, and both have plunged.

**A cold stop followed by a gentle start, looked for:**

- 3 December: cut off at about -4 °C at 02:30, gentle at 17:41. Not against it as far as is known: in between the kit was packed in, the mount taken apart, and its wires redone, so the 12 V was very likely out. Not recorded.
- 4 November: warmed only to 0 °C at 22:44, gentle at 23:23. Unsettled: another run began at 23:19, and neither the power it ended on nor the leads are recorded.
- 17 to 28 December: hand-overs at 0 °C, taken back within minutes still cold. The sensor was near its target, so little could show; several dipped 2 to 3 °C.
- **None is recorded with the 12 V known to have stayed in and the sensor warm.**

**Limits:** these logs mostly give a reading a minute, so a dip of a few seconds could be missed before 20 December; and most of November's power figures were not kept. That the camera remembers was tested afterwards (above).

## What this rules out, and what it does not

- **The camera's own 10 °C.** Real, and it is what the camera holds each time it is opened, but: the sensor went to 3.4 °C at 07:48 and -8.8 °C on 19 November, well past it; and
  the three starts of 20 December, 09:31 to 09:36, had the same power cut, the same 10 °C and the same commands as 03:54 on the 29th, and were gentle.
- **The target not taken.** At 03:54 the camera read back 20.3 °C as its target, and its power was coming down as it should with the sensor below it.
- **INDI's driver, ours, or the maker's library as the place it is kept.** Both drivers did it, on different versions of the library, and it outlasted the program that had
  the camera. What is kept is kept in the camera.
- **The rest of 30 s, and the USB power cut, as cures.** 07:48 had the rest. 08:43 and 03:54 had the power cut. The gentler starts of 03:59 to 04:09 came each after the last had let some power
  go, which the table of that night did not take into account.
- **Two targets 2 s apart** (INDI's ramp starting afresh, a separate fault of ours) as the cause on 30 December: the power was already up, and stayed up with 21.1 °C asked for.
- **Not ruled out:** that 12 V in while the cooler is on winds it up the same way, which would explain [18 and 19 November](../nights/2026-11-19/cooler.md); that the controller is kept alive by the 12 V when only USB is cut, which would
  explain why pulling both cleared it that night; and a wrong temperature reading, which nothing here measures apart from the camera's own.

## What follows

- **A camera lost cold on a real night and started again plunges**, unless it is taken back while still cold. Driver 2.15 gives it its target the moment it is back, and C9 loses it cold
  twice on purpose, so C9 would probably have ended the same way again.
- **The cure is in software**: bring the power down before the cooler is switched off, and where that could not be done (a camera lost), start by bringing it down. Shown to work here by our test's own code. The keeper does it at a warm start from 30 December
  (`altair._let_power_go`; on the camera once with 8% kept; up to several minutes when much was kept, about 15 s when none was). Our INDI driver does it from 2.18, by steps from 2.19, at the start
  only, as switching off must stay immediate ([how, and what is untried](offering-to-indi.md#a-temperature-asked-for-as-it-connects)): on the camera with 11% kept (2.18) and 31% (2.19), once each.
- **A camera that only lost its USB has probably gone on cooling to its last target.** Back within minutes and still cold, it is best left on and taken over as it is: switching it off and on is what lets it warm with the power kept.
- **Cutting the USB power is no emergency stop.** Taken out of our own shut-off the same day; the driver is told, then stopped, then the lights and the phone call for the 12 V lead.
- INDI's ramp starting afresh when asked again (`7f2af4d`) is mended (`ef5eb63`, 30 December; fake camera only), so that C9 runs on [what is to be offered](offering-to-indi.md#a-temperature-asked-for-as-it-connects).

## The test: `./ty indicam memory`

About 35 minutes, indoors, with nobody needed. No frames, nothing moves, never aimed more than 10 °C below the room. The INDI service up with the camera, no keeper. The kept fault is cleared
by `--after-fault`, on the owner's word only, and the 12 V stays in: what the camera was left with is let go by software first, in short spells of the cooler with its target above the sensor.

| Start | If it remembers | If it does not |
|---|---|---|
| as found | about 18% if it was left with 31% (its target is far above the sensor), let go in spells 2 °C deep | nothing |
| the power brought down first | near nothing | near nothing |
| a minute off with the power at 10% | about 10% | near nothing |
| a USB power cut with the cooler on at 10% | about 10% if the cut does not clear it | near nothing |

A start ends as soon as it has shown its power. The USB power is cut with the cooler running, so the sensor's temperature after it says whether the cut itself stops the cooler.

**What shuts it off**, each shown on pretend cameras (`tests/test_indicam.py`), none needed on the real one: 4 °C below what the sensor is due; a fall of 5 °C in 10 s; 1 °C past the 10 °C limit; more than 25%
power; the sensor or the power unread for 10 s (unknown, never taken for nothing); the cooler told to stop and not seen to, by its power and the sensor; the service's own watch gone. The camera is then disconnected
and the fault kept, so nothing starts it again. The service, a separate program, watches the sensor too, and turns the cooler off if the test dies. Where the driver does not confirm it let go, its process is stopped, and failing that the room's lights flash red and the phone is told to pull the 12 V lead.

**What is left:** nothing here can switch the 12 V. If the driver did not answer, only its 12 V lead would stop the cooler.

## For Altair: a draft, not sent

Sent only on the owner's go. The test's figures are in it.

> Camera: Hypercam 183M Pro TEC (AA183MPROTEC), firmware 1.5.1.20180613, Linux x64, libaltaircam 60.31589.20260531 and 60.33015.20261024.
>
> When the cooler is switched off while cold (`OPTION_TEC` 0, or the camera is disconnected) and switched on again once the sensor has warmed, `OPTION_TEC_VOLTAGE` returns within seconds to about its earlier value and the sensor
> falls far below the target. Example: 2.0 V at -5.4 °C, disconnected, cooler off for seven minutes; switched on with the target 1 °C below the sensor, 1.9 V at once, and the sensor went from about 21 to 10.3 °C in under a minute
> with the target at 21.1 °C. After a slow warm-up to room temperature the same start is gentle.
>
> Tested on 30 December 2026: eleven hours after that run, switched on with the target 10 °C above the sensor, the cooler still started at 18 to 21% of its power. Left on with the target above the sensor it fell to nothing in under a minute of
> running, and the next start was at 0%. Switched off at 11.5% for a minute, it started again at 9.8%. With the USB power cut for 8 seconds at 11.5%, the 12 V left in, it started again at 11.5%, and the sensor had stayed at its target meanwhile,
> so the cooler seems to run on without USB.
>
> 1. Does the camera's temperature controller keep its integral term when `OPTION_TEC` is set to 0, when the camera is closed, and when USB power is lost with 12 V present? Is the cooler meant to run on without USB?
> 2. Is there a supported way to reset it, other than running the cooler with the target above the sensor?
> 3. What order of `put_Temperature` and `OPTION_TEC` do you recommend, and is lowering `OPTION_TEC_VOLTAGE_MAX` for the start safe?
> 4. Why is the cooler on, with a target of 10 °C, each time the camera is opened?
> 5. Is there firmware for this camera that changes any of this?

Looked for on 30 December: the library's header says how to set and read the target, the cooler and its voltage, and nothing on this; INDI's issues and a web search gave no report of it.
