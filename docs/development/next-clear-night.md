# The next clear night: what is left to prove under the stars for the KStars/Ekos move

Written 1 January 2027. One run each, most needed first. Each is a check of something that already works on the simulators: a failure is
written down with its frames and log, the night goes on with the way back beside it, and the cause is looked for by day. Nothing is tried
a second time the same night unless something was changed.

## Ready before the night (by day; the night does not start these)

| | State, 1 January, 06:00 |
|---|---|
| A | **The mount's new driver on the real mount**, C10 and C11 (`ekos-sky-test.md`): about 7 minutes, the Sun up, after the owner's yes. Build `candidate-cd06d0c-limits-inbuilt-c91b9ef`: its whole simulator check passed. Then `[mount] eqmod_driver` names it |
| B | **The camera's driver**: 698831c withdrawn (it opened the camera twice after a USB cut); its mend 777da6f passed its full pretend set on 1 January. Owed: `./ty keeper clear` (the fault kept at 05:42, once its cooler is seen off; it waits for nobody), then `./ty ekoscold switch` and the series (`final-bench` in `./ty jobs`). Not passed in time: the night uses 8179e4a, in use since 30 December, and nothing below needs the newer one |
| C | Done: **Ekos's Scheduler across the meridian** on the pretend mount, 1 January, plain and with 0.35° of slack (`./ty ekosscheduler sim --part kit`, `--part slack`). Its driver there was EQMod 1.2 with our one-line change, without our limits: test 4 is the first time the command meets the build in A |
| D | Done: our own imaging on Ekos's frames, every part, on simulators (`./ty ekosshoot`: night, guided, filters, moves, drift, refocus, meridian, ends, others), 1 January |
| E | Done: darks at -5 °C for 60 s; usual star widths for L, Ha and OIII (`cache/start-widths.jsonl`) |

Without A: tests 1 to 3 run on the driver in use, and 4 and 5 wait.

## Before dark, indoors or as the kit goes out (no clear sky used)

The evening's setup as always (`nightly-setup`), with the camera on Ekos: `[camera] backend = "ekos"`, `./ty bg myfp2 --kind service --
./ty myfp2 serve --camera`, `./ty bg ekos-night --kind service -- ./ty indicam night` (about half an hour to cold), `./ty bg eqmod --kind
service -- ./ty indimount serve`: its log has to say that EQMod runs through RA's 0.35° and that INDI holds 7.5 h and 40°. Focus, polar
and true home are the evening's own, not tests. `./ty readiness` is read once Ekos says ready: it must call the camera cold.

## Under the stars, in this order

| | Clear sky | What | Command | It passes when | If not |
|---|---|---|---|---|---|
| 1 | 5 min | **A centred GoTo on the new driver** | `./ty mount goto TARGET --solve` | centred within 2' and RA follows at once: no two-minute stand-still | the older `eqmod_driver` (6ee08b9), and go on with 2 and 3 |
| 2 | 15 min | **A run that begins out of focus mends itself**, guided | the focuser 300 counts out (stars about twice as wide), then `./ty shoot TARGET --guide --dither 3 --frames 10 --exposure 60 --filter L` | it says the run began out of focus, Ekos focuses with the camera held cold, and the frames after it are at the usual width, guided, with a master dark found | `./ty focus --auto` by itself; the run goes on |
| 3 | 20 min, tied to the clock | **Guided pictures across due south** | start 8 min before the target crosses: `./ty shoot TARGET --guide --recentre 10 --minutes 20 --exposure 60 --filter L` | the tube changes sides once, centred there, PHD2 settles, and at least five guided frames after it line up with those before (`flipped` in `frames.jsonl`) | once only. Park nothing: a target on one side of south, and the night goes on |
| 4 | 30 min | **Ekos's Scheduler takes a step of the night**, needs A | S10, runs 1 and 2 in `ekos-sky-test.md` | as written there | `shoot.py` as every night |
| 5 | 35 min, tied to the clock | **Ekos's Scheduler across due south**, needs 3 and 4 passed | S10, run 3: the target 10 minutes short of due south | as written there | 4 alone is used, each target on one side of south |
| 6 | 10 min, the owner's hand | **The mount's power pulled and given back while imaging** | during any run after 3; first the same indoors by day | the place comes back, the stars are asked, and the schedule goes on with nobody touching it | the evening's setup again from home |

About 1 h 55 min of clear sky, 1 h 10 min of it on the move itself (1 to 4). With 20 minutes: 1 and 2. With 40: and 3, if a target is near due south.

**When a target crosses due south** (UT, 1 January; four minutes earlier each night): M33 19:14, NGC 869 20:00, M45 21:28, IC 405 22:56, M35 23:49,
NGC 2392 01:09, NGC 2403 01:17, M81 03:35, M106 05:58. Tests 3 and 5 take two of them, an hour or more apart; 1, 2 and 4 fill the time between,
on the night's own target. The frames are ordinary ones and count for it.

**Passed already, not done again:** centring and focus through Ekos, guided and dithered frames, filters in turn with the focus offsets, a run stopped part way
(31 December); ten guided frames at -5 °C with their master dark (1 January, 03:32); the camera held cold by Ekos for an evening (30 December).

**Watched without a test:** a frame turned down for cloud and taken again; the cooler's power after the camera is switched on; `./ty runwatch` says a fault within minutes.

## When it is finished

1 to 4 passed: the move is complete for a night's imaging, with Ekos taking the frames and its Scheduler able to take a step. 5 lets the Scheduler have a whole night.
6 is a safeguard, and holds nothing else up. Drift, the learned bolts and what is offered to KStars and INDI are not part of it.
