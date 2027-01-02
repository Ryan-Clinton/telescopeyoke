# Results so far

[README](../README.md) · [All docs](README.md) · Guides: [First night](first-night.md) · [Setup](setup.md) · [Imaging](imaging.md) · [Calibration](calibration.md) · [Focus](focus.md) · Science: [Discovery](discovery.md) · [Results](results.md) · [Validation](validation.md) · [Data](data.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Agents](agents/README.md)

Each result below is real, and dated, and says where it falls short. They
are in the same order every time: the question, what it was done with, how,
what came out, and what it does not show. The full account of what is and
is not proven is [Validation](validation.md); the discovery programme's own
record is [docs/discovery/results.md](discovery/results.md).

Each result names its kind of evidence, since they answer different
questions: a **real-sky observation** (this telescope's own frames),
**instrument characterisation** (measuring the rig itself), **archive
analysis** (public data, no telescope of ours), **controlled software
validation** (finding what was planted, so the answer is known) and
**public operation** (it ran in front of people).

None of this is a discovery. The project has found known objects again,
rejected its own weak results, and measured its own equipment; it has not
yet found anything new.

## Does a camera's warm-up know when it is done? 1 January 2027

- **Evidence:** instrument characterisation, indoors.
- **Question:** on a night grown colder than when cooling began, the sensor never gets back to where it started. Does the warm-up still end, and say rightly that it is finished, with the cooler's power known and not?
- **Done with:** the cooled Altair 183M on our own program, told it had begun 12 °C warmer than it did (`./ty camera_test --cooler --colder-night 12`, then `--power-unsaid` too).
- **Result:** yes, both. From -0.7 °C, finished at 21.8 °C after 9 minutes, the cooler drawing nothing. From 7.4 °C with no power told, finished at 22.7 °C after 11, the cooler off and the sensor standing still. The cooler was off at the end of each.
- **Does not show:** a really cold night, or the early end when a sensor stops rising: the time limit ended the first.
- **Record:** [validation](validation.md); [the rule](camera-session.md#when-a-warm-up-is-done).

## Does the emergency park work while Ekos has the cold camera? 1 January 2027

- **Evidence:** instrument characterisation, indoors.
- **Question:** called in the middle of a slew, with Ekos holding the camera cold, does one command bring the mount home and warm the camera?
- **Done with:** the EQ3 Pro on INDI's EQMod; the cooled Altair 183M on INDI's Altair driver with our changes (`777da6f`), held at 10 °C by Ekos.
- **Result:** yes. The slew was ended by force, the mount was home 23 s after the command, and the camera warmed by itself from 10.0 to 19.8 °C in 11 minutes, its cooler off.
- **Does not show:** the same while an imaging run is taking frames, or from a colder sensor.
- **Record:** [validation](validation.md).

## Does the mount refuse unsafe moves by itself? 1 January 2027

- **Evidence:** instrument characterisation, indoors by day.
- **Question:** asked past our own checks, as Ekos or PHD2 would, does the mount's driver hold the hour-angle and Sun limits on the real mount?
- **Done with:** the EQ3 Pro, INDI's EQMod with our limits in INDI's own telescope class (build `cd06d0c` on core `c91b9ef`), the limits set to 2 h and 75° for the test.
- **Result:** yes. GoTos 2.1 h west and east and one 65° from the Sun were refused with nothing moved; 1.8 h west was reached; tracking stopped at the limit; a turn further out was
  stopped and one back was not. INDI's Inbuilt alignment plugin, mended, turned each axis within 0.01° of what was due. Two stops part way through a slew held, and each park ended on home's own motor counts.
- **Does not show:** anything on stars: a plate solve through the Inbuilt plugin, or RA's slack taken up under tracking.
- **Record:** C10, C11 in [the outstanding tests](development/ekos-sky-test.md); [validation](validation.md).

## Does a fault need a person to say go on? 1 January 2027

- **Evidence:** controlled software validation, and one fault cleared on the real camera.
- **Question:** of the faults that had waited for the owner's word, how many needed it, and does the code now do without it?
- **Done with:** the seven kinds of cooler fault the 183M has kept since 10 November, in their own words, on a pretend camera and clock; a pretend schedule; the owed list as it stood.
- **Result:** none needed it. Each is put right once by itself, and none while its cooler is not seen to be off; a second needs its cause, a third stays shut. One step of a night that
  will not go no longer ends the night. Work cannot be put down as waiting on a person without what was tried.
  On the real 183M, at 14:37, the fault kept since 05:42 was cleared by `./ty keeper clear` (the owner had been asked, and said yes, before the rule reached that session): its USB power cut for 8 s and given back, nothing drawn, the sensor read and not falling.
- **Does not show:** the whole recovery by itself on the real camera, in a night; a fault that comes back there; or that an agent's stated cause is right, which nothing checks.
- **Record:** `tests/test_cooler_recovery.py`, `test_schedule_retries.py`, `test_owed_to_a_person.py`; [what stays shut](agents/safety.md#when-something-fails).

## Can an ordinary browser chat work the real telescope? 1 January 2027

- **Evidence:** real-sky observation, one night.
- **Question:** can someone work this telescope by typing into ChatGPT or Claude, and does it carry on once the chat is closed?
- **Done with:** the 150P on the EQ3 Pro through EQMod, the 183M at -5 °C on Ekos, PHD2; the owner's own two chats; a coding agent watching, and mending two tools on the way.
- **Result:** yes to the first. M106 was centred to about 12", a move was stopped on request, 15 of 15 guided frames were kept, polar was measured, and home was found 3.69 degrees out
  and set to within 0.01. No to the second: a plan for two targets stopped at its first aim and took no frame.
- **Does not show:** a night finished with the chat closed, or anyone else's telescope.
- **Record:** [validation](validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats).

## Does a night go on by itself after the camera's cooler misbehaves? On simulators, 1 January 2027

- **Evidence:** controlled software validation, on INDI's simulators. No camera and no sky.
- **Question:** when the cooler runs away at night, is it put right and the imaging gone on with, with nobody there?
- **Done with:** `./ty ekosshoot --part fault`: the night's hold on Ekos, its guard, and a pretend cooler sent 12 degrees colder than it was told, twice.
- **Result:** the first was shut off, reset, found off, cooled again and imaged with. The second, inside 12 hours, was left shut and the phone told.
- **Does not show:** the real camera. Its power cut and the look that finds the cooler off were stand-ins here, and the ten minutes' rest was 20 seconds.
- **Record:** [validation](validation.md#1-january-2027-what-the-night-of-31-december-left-by-day).

## Does a night whose program dies go on without anyone? On the pretend telescope, 31 December 2026

- **Evidence:** controlled software validation, on the simulator. No telescope and no sky.
- **Question:** if what runs the night is killed part way, does the night go on by itself, and does anything get in its way that should not?
- **Done with:** `nightorder.py`'s ten-minute guard under a standing arming; the runner killed alone, then everything of the night killed.
- **Result:** it left the telescope alone while the last run still used it, then put the target back, imaged it to the end, was refused a target past the
  hour angle's limit, and parked. A killed program that still counted as running was found by it and mended.
- **Does not show:** a real mount, a real restart, or Windows. A mount that lost its power as well is not gone on with: the phone is told.
- **Record:** [validation](validation.md#31-december-2026-a-pretend-night-killed-part-way).

## Can somebody new install it on a clean Windows and give it their location? 1 January 2027

- **Question:** does a Windows with no Python end up with the application open and the person's own location in it?
- **Done with:** Windows 11 restored clean, `install.ps1 -Python -Stars`, and the application's own screens, clicked by an agent.
- **Result:** yes, in 11 minutes and a few clicks, after mending the Settings form, which had been empty on every computer since the day before.
- **Limits:** no person new to it has done this; no mount or camera was set up from the screen.
- **Record:** [validation](validation.md#1-january-2027-the-applications-welcome-screen-and-settings-on-a-clean-windows).

## Can a night be run through N.I.N.A.? Simulated, 31 December 2026 and 1 January 2027

- **Question:** can TelescopeYoke give N.I.N.A. a target in the person's own sequence, inside its own limits, and stop and park it?
- **Done with:** N.I.N.A. 3.2 and its Advanced API plugin on Windows 11, ASCOM's simulated camera and mount, `ninanight.py`.
- **Result:** yes: loaded, started, stopped, run to its end and parked, and ended by its time limit. N.I.N.A.'s "skip to the end instructions" did not stop the exposures after a failed slew; "skip this set" did, and is used. Centring from about 20' out to about 1", a meridian flip and a guided set ran too; a centring that could not be solved took no pictures and parked. Its autofocus found the sharpest place to the count, on pictures made to change with the focuser. A chat's two-target night, a person's own two-target sequence left as it was, and a mount left tracking near its limit, which the watch sent home, went through it too; so did a sequence that parked for a pretend cloud by N.I.N.A.'s safety monitor and went on after it.
- **With a real camera** (an uncooled 183C, indoors, the mount still simulated): started, followed and parked the same. It showed three things the simulator had not: pictures saved a minute after the sequence ended, exposures cut short and kept as whole, and pictures that never came with nothing said. All three are now reported.
- **Windows restarted part way** (all simulated): the guard came back by itself and recorded within 21 minutes that the mount might still be tracking; nothing was started. N.I.N.A. had to be opened by hand before the night was resumed.
- **N.I.N.A. lost, and a camera losing pictures, 2 January 2027:** N.I.N.A. killed while it imaged (simulated equipment) was open again, connected and on its target 77 s later, and took 8 of 8 and parked. The real 183C, which had given one of four, was connected again in 8 s and gave six of the next eight. After Windows was restarted under a pretend night, N.I.N.A. was opened and connected again within 13 minutes. Nobody touched any of them. Shown once each ([validation](validation.md#2-january-2027-nina-lost-under-a-run-the-cameras-losses-mended-and-the-wheel-and-guide-camera-on-windows)).
- **Does not show:** a real mount, focusing on a real sky, or a whole night.
- **Record:** [validation](validation.md#31-december-2026-a-pretend-night-through-nina); [the real camera](validation.md#1-january-2027-a-real-camera-in-nina-the-mount-simulated).

## Do the rain watch and plate solving work on Windows? 31 December 2026

- **Question:** do the radar, the nowcast and plate solving answer on a clean Windows as they do on Ubuntu?
- **Done with:** Windows 11, `install.ps1 -Weather`, live radar at 22:15, one real frame of M33.
- **Result:** not at first: a library would not load without Microsoft's C++ runtime. With the installer bringing it, a shower over the site was reported, and M33 was solved to the same place as on Ubuntu (12.1 s with no hint, 0.8 s near it).
- **Does not show:** a night watched for rain, a phone alert, or the satellite's cloud mask on Windows.
- **Record:** [validation](validation.md#31-december-2026-rain-cloud-and-plate-solving-on-windows).

## Can an agent set up a clean Windows with a real camera? 1 January 2027

- **Evidence:** controlled software validation, with a real camera indoors; the owner was played by us.
- **Question:** can Codex take a clean Windows 11 to a working camera and planner, with the owner only saying yes and answering?
- **Done with:** a Hypercam 183C and no mount; the owner also fetched the camera maker's library.
- **Result:** yes, in about 13 minutes of installing, and the same after a restart. The camera lost 2 s frames at its usual readout speed, its known fault, now
  seen on a second operating system; the agent found that the slowest speed keeps them.
- **Does not show:** stars, plate solving from that camera, a mount on Windows, or a night.
- **Record:** [validation](validation.md#1-january-2027-an-agent-sets-up-a-clean-windows-with-a-real-camera).

## Does the filter wheel work on Windows? 31 December 2026

- **Evidence:** instrument characterisation, indoors.
- **Question:** does the Starlight Xpress wheel turn from TelescopeYoke on Windows, as it does on Ubuntu?
- **Done with:** the real wheel on a clean Windows 11, `sxwheel.py`.
- **Result:** not at first: it answered and never turned. With one byte added that Windows needs, all seven positions by name, each confirmed.
- **Does not show:** an imaging run with filters there.
- **Record:** [validation](validation.md#31-december-2026-the-filter-wheel-turned-on-windows).

## Can an ordinary chat set up a real telescope? Indoors, 31 December 2026

- **Evidence:** controlled software validation, with real kit and no sky; the owner was played by us.
- **Question:** can someone who already uses Ekos have ChatGPT set TelescopeYoke up from a browser, without typing commands?
- **Done with:** a test computer with the 183M, the filter wheel and the guide camera; an ordinary ChatGPT chat elsewhere, through the relay.
- **Result:** yes, after two faults it met were mended on the way. It took the kit from Ekos, set the telescope, camera, corrector and filters, and turned the real
  wheel through its seven positions. With its permission taken back it was refused.
- **Does not show:** a mount or a camera working, a night, or a person who is not us.
- **Record:** [validation](validation.md#31-december-2026-a-real-telescope-set-up-from-a-browser-chat).

## Can an ordinary chat work the telescope, with no coding agent? On the pretend one, 31 December 2026

- **Evidence:** controlled software validation, on the simulator. No telescope and no sky; the chats and the connection were real.
- **Question:** can someone with only a Claude or ChatGPT chat in a browser set the telescope up, run a night through faults and changes of mind, and park it?
- **Done with:** `chatlink.py`, `chattools.py` and `nightorder.py` on `TY_DEMO=1`, with requests modelled on what was asked on three real December nights.
- **Result:** yes, on the simulator: whole nights by both, guided and unguided, with a Siril picture at the end. An unplugged camera, cloud, a changed plan, soft focus, a polar axis over a degree
  out, a wrong home and a hidden new star were each met. Faults in our own tools were found by it and mended, two of them in how light is measured.
- **Does not show:** a real mount, which no chat has moved; the camera's cooling; a transit measured.
- **Record:** [validation](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats).

## Can software recover the mount when its server dies in a slew? 31 December 2026

- **Evidence:** instrument characterisation, on the real mount, camera and focuser indoors, cap on.
- **Question:** if the program driving the mount dies part way through a move, can the telescope still be stopped and taken home with nobody touching it?
- **Done with:** the EQ3 Pro on EQMod, 10° moves from home, the server killed as each began; then the same on a pretend board with `./ty eqmodcrash`.
- **Result:** at first no: the motors finished the move by themselves and the server would not start again away from home. After the mend, yes, once each way: started
  again where it stood and taken home to 0.00°; and stopped half way by `./ty mount stop`, then home. The focuser and a part-way cooling were stopped cleanly the same night.
- **Does not show:** the laptop itself restarting in a slew, or any of it on a night outside.
- **Record:** [validation](validation.md).

## Does one word park the telescope when it rains? 29 December 2026

- **Evidence:** instrument characterisation, on the real mount outside.
- **Question:** does `./ty emergency-park` reach home whatever is running or queued?
- **Done with:** the EQ3 Pro on EQMod, `emergencypark.py`, on the word "rain" from the person at the telescope.
- **Result:** parked at home four times out of four that evening, in 6 to 31 s where it was timed; once with five jobs queued, taken off first, and once with a true home run half way through.
- **Does not show:** the camera warmed after a run that had to be ended by force, or a lead lost during the park.
- **Record:** [validation](validation.md#the-evening-of-29-december-2026-ty-emergency-park-on-the-real-mount-four-times).

## Can Ekos run a whole night's imaging for TelescopeYoke? On simulators, 29 December 2026

- **Evidence:** controlled software validation, on simulators. No telescope and no sky.
- **Question:** can TelescopeYoke only choose the targets and judge the frames, and leave the observing to Ekos?
- **Done with:** KStars 3.8.6, INDI's simulators and PHD2's own; `./ty ekoscapture night`, and `./ty ekosscheduler sim`, parts `science`, `cloud` and `faults`.
  4 s frames, nights of up to about a quarter of an hour.
- **Result, Capture:** Ekos slewed, solved, focused, had PHD2 guide, changed filters, dithered and refocused, and took darks, bias and flats. Two filters ended with the
  8 and 5 good frames asked for; three spoilt by a pretend cloud were turned down by our rule and taken again.
- **Result, Scheduler:** a better target broke in and the first went on after it. Under cloud everything stopped with the mount tracking and not parked, then went on to its count.
  With KStars killed in mid target, a new KStars given only the night's folder went from 4 good frames to the 8 asked for, none lost or taken twice.
  With the camera disconnected and nobody connecting it again, Ekos had not done so two minutes on; our watch gave it the list again, it connected the camera as it started, and the target went on.
  The Scheduler stopped as a person would in KStars stayed stopped, against our running loop, a new session and a change of plan, until the stop was taken back.
  From a new clone of GitHub, by the written steps, the science part passed again, PHD2 losing its star in 0 of 111 guide frames.
- **Found on the way:** in a new KStars profile PHD2 lost its star in 187 of 207 guide frames, and the part passed all the same, as it only looked for guiding having begun. Ekos's Auto star is now on
  there, and a lost star fails the part.
- **Limits:** the first science run got past a dither that never settled only because our own watch gave Ekos the list again; repeated with PHD2 named as the guider in KStars's own
  profile, it passed with no stall. The lost camera was a disconnect in INDI, not a cable or its power. A refocus that falls due under cloud ends a
  sequence. Not in it: a meridian flip, a real cooler, the measured skyline, the mount's limits, a long night. A real night still runs on our own code.
- **Record:** the roadmap, [Capture](roadmap.md#ekos-capture-on-simulators) and [Scheduler](roadmap.md#ekos-scheduler-on-simulators);
  [what is still to be tested](development/ekos-sky-test.md).

## Can the telescope be asked from outside, by reading only? 30 December 2026

- **Question:** can someone away from the telescope ask about it through a chat's own sign-in, and reach nothing else?
- **How:** the relay on its public address, the owner's telescope joined, and a script signing in as a chat does.
- **Result:** yes. All eleven reading tools answered, in 0.2 to 39 s; every attempt without the right token, and a request to
  park, was refused; revoking worked at once.
- **Real chats:** ChatGPT Plus and Claude, each asked once about the sky and the last guiding, gave the telescope's own figures with
  their ages.
- **Limits:** the telescope indoors and idle, one evening.
- **Record:** [Validation](validation.md#30-december-2026-the-telescope-asked-from-outside); [how it works](chat.md).

## Can our own night's run take its pictures through Ekos? On simulators, 30 December 2026

- **Evidence:** controlled software validation, on simulators. No telescope and no sky.
- **Question:** does `shoot.py`, unchanged for the test, do a night's work when Ekos takes every frame: guiding, dithering, filters, refocusing, cloud, stopping, the meridian, a lost camera?
- **Done with:** KStars 3.8.6, INDI's simulators, PHD2 guiding the pretend mount, ASTAP solving; `./ty ekosshoot`, 11 parts, frames of 4 and 8 s.
- **Result:** guided 10 frames of 10, its dithers seen in the pictures by plate solve; L, Ha and L with the focuser moved by Ha's offset and back; stars widened to 5.9 pixels and brought back to 4.0 by Ekos;
  three frames under cloud turned down and taken again; 60 of 60 across the meridian, half a turn round and on the target after it; the camera lost and cooled again with 12 frames of 12; darks found by what the
  frames say. No move of the mount or focuser fell in an exposure in any part.
  Slipped 20' off its target in two steps, the run saw it (33% of the frame) and went back to within 0.3'.
- **Found on the way:** frames from the far side of the meridian could be lined up on nine chance matches, which made a false drift of 31%; mended (`stacking.line_up`), for any camera. INDI can write a guide chip's
  exposure in a picture's header.
- **Limits:** short frames and short runs. On the real camera only darks have been taken this way, five at -5 °C indoors on 30 December ([C12](development/ekos-sky-test.md)); on the real wheel, focuser, guider and mount, part is shown, uncooled, on 31 December ([the record](nights/2026-12-31/ekos-imaging.md)).
- **Record:** the roadmap, [Ekos Capture, on simulators](roadmap.md#ekos-capture-on-simulators).

## Can Ekos do the telescope's slewing and centring? 26 December 2026

- **Evidence:** real-sky observation.
- **Question:** can Ekos, driven by TelescopeYoke, slew to a target and centre it, in place of our own code?
- **Done with:** `./ty ekosmount goto`, the 150P on the EQ3 Pro through INDI's EQMod, the 183M, 2 s pictures in L.
- **Result:** IC 405 from 19' out to 2" in 71 s by Ekos's own figure; 0.5' and 1.1' off by our own plate solve
  afterwards. It corrects by a second slew, never a sync, so the mount's home was kept.
- **Limits:** one success, over a short distance. A slew of over 2° is shown only on the simulator (0.1' and 0.7'
  out). A try through Ha failed: too few stars in 2 s. Imaging runs still centre with our own code.
- **Record:** [Validation](validation.md), "Slewing and centring by Ekos".

## How cold should a 183M run? 24 November 2026

- **Evidence:** instrument characterisation.
- **Question:** is -5 °C cold enough for the Altair Hypercam 183M PRO TEC
  (Sony IMX183, mono), or does going colder help?
- **Done with:** the camera indoors with its cap on, gain 1500 (Altair's
  own scale), offset 80, readout speed 3, 12-bit ADU. `./ty darktest`:
  six 120 s darks and six 1 s darks at each temperature (the 1 s frames
  give the zero level), twice. Then the 19 master darks the rig uses at
  -5 °C (0.8 s to 300 s, 20 frames each). The data, every row:
  [183m-darks-2026-11-24.json](results/183m-darks-2026-11-24.json).
- **Result, by temperature** (the second run, clipped means):

  | Sensor | Dark signal | Noise, one 120 s dark | Hot pixels (>200 ADU) |
  |---|---|---|---|
  | -5.0 °C | 0.020 ADU/s | 6.71 ADU | 1,613 |
  | -7.0 °C | 0.031 ADU/s | 6.66 ADU | 1,387 |
  | -9.9 °C | 0.030 ADU/s | 6.60 ADU | 1,051 |

  From -5 to -10 °C the noise falls 1.6%. The dark signal, about 3 ADU in
  two minutes, is within its own scatter at every temperature. The first
  run (+5, 0, -2.5, -5 °C) had the noise flat from 0 °C down: 7.34 ADU at
  +5 °C, 6.29 at 0, -1.9 and -5.1 °C.
- **Result, by exposure at -5 °C** (the master darks): hot pixels grow
  from 13 at 0.8 s to 292 at 30 s, 1,618 at 120 s and 14,217 at 300 s,
  under 0.1% of the sensor; the amp glow in the brightest corner from 0.3
  to 3.7 ADU; the spread of a 20-frame master from 1.62 to 2.42 ADU.
- **Answer:** -5 °C is enough. Colder trims the hot pixels, which matched
  darks remove anyway, and does almost nothing for the noise.
- **Added 1 January 2027:** the command meant for the real telescope took 110 guided frames of one target across the meridian and then a second target, on a pretend EQMod, with and without the real mount's slack in RA. With the slack there and the driver not told of it, PHD2 learned RA the wrong way round and lost its star. That evening the same night passed with Ekos's own meridian flip in place of ours (the star lost in none of 226 guide frames); with the driver told of the slack but without our change to it, PHD2 went wrong the same way.
- **Does not show:** the dark current itself. The masters were made on
  different nights and the zero level drifts by about 2 ADU between them,
  more than the dark signal grows from 30 s to 300 s; the 120 s darks put
  it at a few hundredths of an ADU a second at most. One camera, one gain,
  indoors in a warm room.

## Why did the 183M's cooler plunge as it started? 20 December 2026

- **Evidence:** instrument characterisation.
- **Question:** why did the sensor fall about 11 °C within a minute of the cooler going on, with INDI's driver and with ours?
- **Done with:** the camera indoors, its USB power cut and given back before each of three starts, the target it held read
  before the cooler went on, then every 5 s the sensor, the set point and the cooler's output.
- **Result:** after a power cut the camera holds a target of 10 °C of its own. Both drivers turned the cooler on before
  giving it ours. With ours given first, three starts of three were gentle (at most 1.2 °C below the set point, against 10.4 and 8.6 °C).
- **Does not show:** the cause for certain. The old order was seen to plunge once after a power cut and was not repeated, and INDI's
  plunge was not after one. One camera, two library versions.
- **29 December: giving ours first is not enough.** The same start, target first, fell 7 °C below its set point (21.2 to 13.2 °C). The
  camera runs its cooler for its own 10 °C by itself from the moment it is opened after a power cut (21% power within two seconds,
  read through INDI with nobody asking it to cool). Switched off for 30 s before ours starts it, two starts of two were gentle (1.4
  and 1.3 °C below, 3% power); off for only about 2 s, 3.1 and 2.7 °C. Why a start at 02:30 with no switching off was gentle is not known.
- **29 December: the camera goes back to that 10 °C each time it is opened**, not only after a power cut. A camera handed over cold is therefore left
  on, not rested: given the 30 s rest it warmed from -0.4 to 8.9 °C, and without it was ready again in 13 s.
- **29 December: INDI's driver, mended, three starts of three gentle.** Our build switches the cooler off as the camera is opened, starts it at the
  sensor's own temperature, and steps INDI's ramp from its last target. Each start followed a USB power cut: at most about 1.5 °C below the set
  point, -5 °C in 28 to 30 minutes, back to room temperature in 29. Ekos on the cold camera and longer than a few minutes cold are not shown by these.
- **29 December: two hours cold on INDI's mended driver, not a pass by one frame.** All 120 frames of 60 s arrived; the first read -5.6 °C against
  a target of -5 °C and a limit of 0.5 °C, begun while the sensor was still falling, and the other 119 read -5.3 to -4.9 °C. Ekos, opened and closed half way,
  left the camera connected and cold, the sensor reading -4.4 °C just after. Once; Ekos did not take the frames.
- **29 December: Ekos took the pictures for two hours on the cold camera.** All 120 frames of 60 s arrived with the right gain and offset, the sensor at -5.4 to
  -4.9 °C with each (-5.6 °C at the coldest between them), and it stayed connected and warmed gently. The frames do not say their readout speed or set temperature, which darks are matched by. Once, indoors; a night on the sky is not shown.
- **29 December: unplugged while warm, the camera is found again.** Once by a USB power cut, once by the lead pulled by hand: INDI found it by itself, and
  once connected by us its cooler stayed off and it gave a frame. Its gain has to be set again. A loss while cold or in the middle of a frame is not shown.
- **30 December 2026, the cause shown: the camera keeps its old cooling power.** Tested on the 183M, 11:11 to 11:36, indoors, driver 2.16. Eleven hours after a plunge its cooler started at 18 to 21% with the target 10 °C above the sensor; brought down by
  software first, the next start was at 0%; switched off for a minute at 11.5% it started at 9.8%, and after a USB power cut at 11.5%. So the 10 °C, the 30 s rest and the USB power cut above are beside the point. The cut did not stop the running cooler either,
  by the sensor's temperature. Once each: [the evidence and the test](development/cooler-plunge.md). The keeper (8% kept, never below its set point) and our INDI driver 2.19 (31% kept, at most 1.6 °C below; 2.18 with 11%, 0.3 °C) now let the power go before they cool a warm sensor: once each on the camera that afternoon. Not shown: the keeper with as much kept. **Driver 2.23, the one to be sent, that evening:** six starts of six cooled; 31% kept, once, 1.6 °C below at the most; and [Ekos's list on the cold camera](development/cooler-plunge.md#the-three-hour-run-c9-every-go-what-failed-was-not-always-the-camera), lost twice on purpose, passed every check: 17 good frames, 2.9 °C in a minute at the most ([record](nights/2026-12-30/c9-8-passed.json)).
- **Record:** [Validation](validation.md#20-december-2026-the-183ms-cooler-at-a-cold-start-and-after-a-fault).

## A GoTo that finds its own way: M27, 3 October 2026

- **Evidence:** real-sky observation.
- **Question:** can a mount whose home was set by eye, about ten degrees
  out, still put a target in the middle of the frame?
- **With:** EQ3 Pro, 150P, Hypercam 183C, on the first night.
- **How:** `./ty mount goto M27 --solve`: photograph, plate-solve, correct,
  repeat.
- **Result:** 107′ off, then 6′, then 1′: centred in three corrections.
  48 two-second frames stacked into the picture on the front page.
- **Limits:** one night, one target. Later nights centred to about an
  arcminute routinely.

![The Dumbbell Nebula, stacked by shoot.py](m27-result.jpg)

## Measuring the mount: polar axis, home and pointing, October to November 2026

- **Evidence:** instrument characterisation, on real stars.
- **Question:** how far is a cheaply set-up mount from right, and can it be
  measured and put right without a polar scope?
- **With:** the EQ3 Pro and plate solves of real stars.
- **How:** `./ty polaralign` (three plate solves), `./ty mount findhome`
  and `truehome`, `./ty mount pointing`.
- **Result:** polar axis from 3.3° to 0.1° in six rounds (13 October);
  repeat measurements with the bolts left alone scattered 0.06-0.11° (1-2
  November). True home found 10.66° out by eye and marked to 0.19°
  (17 October). One pointing correction per side of the meridian is enough
  (17 October: every plate solve within 0.25° of its side's average).
- **Limits:** why a polar reading moved between nights is not known; the
  advice in bolt turns is not yet to be believed.
- **Record:** [Validation](validation.md#current-conclusions),
  [Calibration](calibration.md).

## An exoplanet transit, and why it was not a detection: WASP-12 b, 20 October 2026

- **Evidence:** real-sky observation.
- **Question:** can a 150 mm Newtonian on an EQ3 measure a hot Jupiter's
  transit?
- **With:** the 150P and Hypercam 183C, 973 frames through ingress and the
  middle of the transit.
- **How:** `./ty transits measure`, with its verdict given before any
  fitted number; then `./ty precision` measuring the same frames 288 ways.
- **Result:** dimming of about the right size was seen, and the software
  itself rejected it as a detection: cloud took the baseline after the
  transit, and the photometry was about 14 mmag per 40 s point. The
  diagnosis (short frames against a noisy background, the comparison stars,
  a slope with airmass) became a hold on the same pixels
  (`shoot.py --hold`), calibration warnings and a recipe the same day.
- **Limits:** no transit has yet been timed.
- **Record:** [WASP-12 b, 20 October 2026](discovery/transit-wasp12b-2026-10-20/README.md).

![WASP-12's light through the night, scattered points slightly lower after the first forty minutes, with the fitted box](results/wasp12b-2026-10-20.jpg)

## One star's brightness from night to night, December 2026

- **Evidence:** real-sky observation, kept frames measured again.
- **Question:** does measuring each frame by itself against one fixed set of
  comparison stars give a steady star the same brightness on different nights?
- **With:** the 150P and 183M in L, five nights of Tabby's star, 21 November to
  16 December 2026.
- **How:** `./ty photometry` (Photutils), check stars kept out of the comparison.
- **Result:** to about 0.02 mag. The two nights judged good differ by 19 mmag,
  as much as the check stars moved against each other between them; the older
  measurement differed by 70. Three others were marked doubtful, with why. A
  first pass that day gave 2.5 mmag over three nights: chance, and withdrawn.
- **Limits:** two good nights, one field; the cause of the 19 mmag is not
  known. No fade or eclipse has been measured with it.
- **Since:** on 21 December the rules for judging a night were revised, and the
  same frames judged again: 21 and 22 November and 5 December good, 28 November
  and 16 December doubtful. The brightnesses still agree to about 0.02 mag.
- **Record:** [20 December 2026](nights/2026-12-20/photometry.md).

## How small a fade would be seen? 21 December 2026

- **Evidence:** controlled software validation, on real recorded frames.
- **Question:** when a star shows no fade, how deep a fade would have shown?
- **With:** eight recorded runs in L: Tabby's star on five nights, and three
  stars another project asked for, on 20 December.
- **How:** `./ty fadestudy`: fades of 0.01 to 0.6 mag planted in the star's
  measured light, and the run judged as `./ty photometry` judges any other.
  Tabby's star was judged from night to night, the other three within the run.
- **Result:** on Tabby's star a fade of 0.10 mag was found every time, on all
  five nights; one of 0.03 mag on one night of the five. On the other three,
  0.30 mag was found every time; 0.10 mag always on one, one time in five on
  another and never on the third. With nothing planted, nothing was found.
- **Limits:** planted, not a real fade; eight runs. The steps are coarse, so
  the true limit lies somewhere between 0.03 and 0.10 mag for Tabby's star.
- **Record:** `./ty fadestudy` remakes it from the kept runs;
  `cache/fadestudy.json` on the author's computer.

## How small a dip could be measured? 23 December 2026

- **Evidence:** kept frames measured again, and a calculation; nothing new observed.
- **Question:** could this telescope measure dips of 175 and 261 ppm lasting 1.4 h, and what stops it?
- **With:** WASP-12 (183C, 3 h), M33 in L (183M, 1.6 h) and IC405 in Ha (183M, 2.9 h).
- **How:** `./ty precision SESSION --floor` and `--budget`.
- **Result:** no. Light and the air's flicker alone leave about 650-800 ppm on one dip of a G 10.5 star, so hundreds of dips
  would be needed. The present camera's scatter falls as random noise for as long as it could be followed: about 4 mmag in
  20 minutes at G 13-14, 19 at G 15-16.
- **Limits:** the present camera's floor over a whole dip is not known; it needs one long run on a bright field.
- **Record:** [the assessment](photometry-limits.md).

## Three stars asked for by another project: 20 December 2026

- **Evidence:** real-sky observation.
- **Question:** can a star another project asks for be planned, observed,
  measured and answered without a person carrying the data across?
- **With:** the 150P and 183M; requests from the author's
  [SignalSearch](https://ryanclinton.uk/astro/signalsearch/).
- **How:** [the requests folder](research-requests.md), then `./ty photometry`
  on each run.
- **Result:** three stars, one run each, 50, 89 and 73 good frames; each run
  judged good, and an answer written back for each.
- **Limits:** nights outside the expected events, so each answer is
  "inconclusive": one night gives no usual level to compare with. No event has
  been observed, and nothing is claimed about the stars.
- **Record:** the answers are in the shared folder, not in this repository.

## The garden's skyline from a security camera: 21 December 2026

- **Evidence:** instrument characterisation, by day.
- **Question:** can the skyline be measured with no mount and no clear sky?
- **How:** `./ty skysweep run`: a Reolink on a tripod on the telescope's spot,
  its pictures stitched by Hugin.
- **Result:** a skyline round the garden, in use since that day after the
  owner's check.
- **Limits:** one garden. The compass bearing was matched to the older
  skyline, not measured; a second sweep, the camera leant back, did not line
  up by the house, 2 m away, so 290° through north to 35° is an estimate. Not
  yet checked against stars.
- **Record:** [The garden's skyline](skyline.md). The pictures show the
  garden and are not published.

## Cloud mapped by a security camera's stars: 20 and 26-27 December 2026

- **Evidence:** instrument characterisation, at night.
- **Question:** can an ordinary garden security camera say where the sky is
  clear?
- **How:** `./ty skycam watch`: a Reolink's stills stacked 24 at a time, and
  each catalogue star that should show looked for in its place.
- **Result:** stars to about magnitude 4.5. On 20 December it followed broken
  cloud, and the view clouding over from 42 of 49 stars to none in five
  minutes. On 26-27 December it said clear on all six looks from 23:41 to
  00:06, cloud on all 14 from 01:24 to 02:27 with showers on the radar, and
  clear again at 02:32 with 58 of 58 stars.
- **Limits:** one camera, one garden, its own view only. Not compared with the
  telescope's frames over a night, so there is no figure for how often it is
  right. Its lens cracked the following night, and the map has not been tried
  since.
- **Record:** [The weather](weather.md#the-security-camera-star-by-star). The
  pictures show the garden and are not published.

## Warning of rain: a seven-day replay, December 2026

- **Evidence:** archive analysis: recorded radar replayed.
- **Question:** how many showers would the rain watch have warned of, and how
  early?
- **How:** `./ty metoffice --replay 7` and the rule tried on the result.
- **Result:** of 26 showers, the pySTEPS nowcast alone warned of 23 (median 40
  minutes ahead, 14% of warnings false); with the Met Office blend at 60% as
  well, all 26 (55 minutes, 16%).
- **Limits:** the rule was chosen on the same showers, and rain was judged by
  the radar the nowcast is made from.
- **Since:** the first scored day, 21 December: of 58 judged forecasts of when
  rain would arrive, 23 on time, 28 early or late, 4 false alarms, 3 missed.
  One day, several forecasts to a shower.
- **Record:** [Weather evaluation](development/weather-evaluation.md).

## Novae in M31 and M33: the patrol, October and November 2026

- **Evidence:** real-sky observation, with controlled software validation (planted fakes) and an archive re-detection (ZTF).
- **Question:** can image subtraction on this rig's frames find a nova in a
  nearby galaxy, without drowning in false candidates?
- **With:** the 150P and 183C's M31 and M33 stacks; ZTF's archive images.
- **How:** `./ty patrol`, `./ty vet`, `./ty realbogus`, `./ty depth` with
  fake stars planted to measure what the search finds.
- **Result:** a known nova (AT2024koe) found again in ZTF's archive images;
  planted fakes recovered; the subtraction fix of 1-2 November cut false
  candidates from 23 to 5, and second looks found none real. M31-P8's
  recurring false candidates traced on 4 November to the noise model
  underestimating one patch's noise 1.3-1.9 times.
- **Limits:** no transient of our own yet, and no known nova recovered from
  this rig's own frames.
- **Record:** [discovery results](discovery/results.md),
  [M31-P8, 4 November 2026](nights/2026-11-04/p8-false-candidates.md).

## What could one 150 mm telescope have followed? A year of transients replayed, 22 December 2026

- **Evidence:** archive analysis; no observation of ours.
- **Question:** in a year, how many new transients could this telescope have followed, and how many would have been worth
  interrupting a night for?
- **With:** the Transient Name Server's list from 22 December 2025 to 21 December 2026, this garden's skyline, Open-Meteo's hourly
  cloud, and the measurements ATLAS, ZTF, ASAS-SN and the AAVSO hold.
- **How:** each object against the skyline, darkness, the mount's limits and the model's cloud for 21 days; then, for the
  supernovae on near galaxies, who else had measured them and when.
- **Result:** 106 of the 310 that reached 17 or brighter could have been followed, 52 of them within a night of discovery. Four
  were young supernovae on near galaxies, and three of those had a gap in the public record on a night clear here.
- **Limits:** looking back: each counted at the brightest it ever got; a model's cloud, not our sky; the Moon not counted;
  a gap in the surveys checked is not proof nobody looked; four is a small number, and the selection was then fitted to them.
- **Record:** [the tables](discovery.md#a-year-replayed-what-one-150-mm-telescope-could-have-followed),
  [the method](discovery/design.md#what-is-worth-dropping-everything-for).

## Stars like Tabby's in Kepler's archive, November 2026

- **Evidence:** archive analysis, a known result found again.
- **Question:** are there other stars that dim like KIC 8462852?
- **With:** Kepler's public light curves (about 150,000 stars, 2009-2013),
  and TESS's; no telescope of ours.
- **How:** `./ty archive` finds dips and rules out the spacecraft's own
  events, gaps and eclipsing binaries; `./ty investigate` looks into each
  lead by one fixed procedure against Gaia, SIMBAD and VSX.
- **Result:** on Tabby's star itself it finds the four dips the discovery
  paper is known for, and nothing else at 1% or deeper (3 November). Of the
  16 leads looked into so far, the most intriguing are red giants whose own
  pulsation likely explains the dips.
- **Result, December:** from Kepler's own data (`./ty keplerwindows`,
  2 December), all five orbital-period windows in Table 1 of the companion paper
  (Madurga-Favieres et al. 2026, MNRAS 550, stag1273;
  [arXiv 2607.20643](https://arxiv.org/abs/2607.20643)) come back, and one open window not in the paper, 1354.6-1356.0 d,
  agrees with the one another group found first (1354.4-1356.1 d).
- **Limits:** every lead so far is likely explained; none is a discovery.
  The windows are a reproduction of published work, not a new result.
- **Record:** [the archive search](archive.md), [the leads](research/README.md),
  [the Tabby's star programme](tabby-flagship.md).

## The cooled mono camera's first night: M33, 4-5 November 2026

- **Evidence:** real-sky observation and instrument characterisation.
- **Question:** does the new train (Altair 183M PRO TEC, Starlight Xpress
  wheel, 0.9x coma corrector at 675 mm) work on the sky, and does it beat
  the 183C?
- **With:** the EQ3 Pro and 150P, the sensor held at -5 °C, master darks at
  -5 °C, no flats yet.
- **How:** `./ty shoot --blocks` in one cold session, the camera kept open
  between blocks so the sensor stayed cold.
- **Result:** M33 in L, 126 frames of 16 s kept (34 minutes), stars aligned
  to 0.24 px, best FWHM 4.7 px: the whole galaxy in frame, with its spiral
  arms and NGC 604. Against the 183C at matched exposure: a wider field, a
  cleaner background, no colour gradient.
- **Limits:** no flats (the vignetting shows), no measured depth
  comparison, and the first colour picture failed because each filter's
  stack had drifted further off; that is fixed in the code and not yet
  rerun.
- **Record:** [the 183M's first night](nights/2026-11-04/183m-first-night.md).

![M33 in L from the 183M: 34 minutes of 16 s frames, darks only, the galaxy's arms and NGC 604 showing, the corners darker for want of flats](results/m33-183m-l-2026-11-05.jpg)

## On air: the live broadcast, from 20 October 2026

- **Evidence:** public operation.
- **Question:** can a night's work be explained live, as it happens, with
  nothing made up?
- **With:** `./ty stream`, Twitch and YouTube.
- **Result:** on Twitch from 20 October 2026 on the WASP-12 b run, in 1080p,
  with the title, category and tags set for each target, the presenter and
  the chat's commands; one 9-minute freeze. YouTube from 1 November.
- **Record:** [streaming](streaming.md).

## A night run by another AI agent: 28 November 2026

- **Evidence:** real-sky operation.
- **Question:** does the night depend on Claude, or can another agent run
  it from `AGENTS.md` alone?
- **With:** ChatGPT through OpenAI's Codex CLI, none of Claude Code's hooks
  or skills; the code's own limits, motion lock and dry runs unchanged.
- **Result:** setup, polar alignment from 9.9° to 0.6°, Tabby's star (78 of
  92 frames kept), IC 405 and NGC 2174 in narrowband, parking and the
  camera's warm-up.
- **Limits:** the picture at the end failed; the only record of the session
  is that agent's own log.
- **Record:** [validation, 28 November](validation.md#the-night-of-28-november-2026-run-by-chatgpt-not-claude).

## Five-minute guided frames, before the mount's service: 13 November 2026

- **Evidence:** real-sky observation, found afterwards in the frames' own
  records by `ty stats`.
- **Which guider:** the project's own, removed on 22 December 2026. Not evidence about PHD2.
- **Question:** how long a guided frame could this mount hold?
- **With:** the 183M at 675 mm, our own guider, RA and Dec guided (before
  the 16 November service, after which Dec stopped following guide pulses).
- **Result:** NGC 281, 12 frames of 300 s kept (10 Ha, 2 OIII): FWHM
  6.2-6.4 px and roundness 0.94-0.95 in the first nine, 0.80-0.81 in two
  of the three after midnight.
- **Limits:** one night, one target; not written up at the time, so no
  record of the guiding beyond the frames' headers and the guide log. Since
  the service the longest is 180 s, RA only.
- **Record:** `frames/NGC281/20261113-*` (the frames' logs and headers),
  `frames/guide/guide-20261113.jsonl`.

## Three-minute guided frames on an EQ3 Pro: 1-2 December 2026

- **Evidence:** real-sky observation, unattended from 00:10 to 06:00.
- **Which guider:** the project's own, removed on 22 December 2026. Not evidence about PHD2.
- **Question:** can our own guider hold 180 s frames on this mount?
- **With:** the 183M at 675 mm, the guide camera, `shoot.py --guide`; RA
  guided only, because Dec did not follow guide pulses.
- **Result:** NGC 2403 in Ha, 68 frames of 180 s kept (204 min), and IC 405
  in OIII; RA 1.22" RMS over about five hours, from the raw guide records.
- **Limits:** RA only: Dec walked off until the guider faulted, about once an
  hour, and frames stretched as the Dec drift grew. The 1.22" is RA alone,
  not the total. No run reached its stack that night.
- **Record:** [the night's guiding](nights/2026-12-01/guiding.md).

## Guiding that recovers by itself: 5 December 2026

- **Evidence:** a live test on the sky (M33), faults made on purpose and one
  real.
- **Which guider:** the project's own, removed on 22 December 2026. Not evidence about PHD2.
- **Question:** when the guider stops, does the run restart it and go on
  without a hand on it?
- **Result:** in one run, two guider processes ended by hand were
  restarted by the run itself, the second through a full calibration from
  scratch (about 7 minutes); the five frames after the first were all kept.
  In the next run the same evening, a real guide-camera fault was recovered
  the same way, through a fresh calibration.
- **Limits:** one evening. Frames kept after the second restart and the
  camera fault are not counted in the log. Dec slack taken up after a
  dither was not measured (only after calibration's south steps); the path
  that re-measures Dec after RA-only guiding has not yet run on the sky;
  60 minutes of north-only Dec without a stop is not yet shown; the hourly
  restart budget and the error limits were checked in tests, not forced on
  the sky.
- **Record:** [the recovery test](nights/2026-12-05/guider-recovery-test.md).

## The guide camera's overnight test: 6-7 November 2026

- **Evidence:** a hardware test, unattended.
- **Question:** the GPCAM dropped frames at guiding exposures; does it
  stream all night the way the guider opens it (2 x 2 binned, USB speed 0)?
- **Result:** 14,399 of 14,400 2 s frames in 8 hours, no gap over 2.08 s,
  no library error, with the 183M taking darks on the same laptop for the
  first two hours.
- **Limits:** full-size frames still fail; this is the binned mode only.
- **Record:** [the fault](guide-camera-fault.md).

## The motor focuser on the heavy train: 18 November 2026

- **Evidence:** real-sky operation.
- **Question:** can the home-built focuser move the 183M, wheel and
  corrector, and focus by itself?
- **With:** a NEMA 17 on a TMC2209 driven by an Arduino Nano
  ([the focuser](focuser.md)); the earlier 28BYJ-48 could not lift the train.
- **Result:** from far out (rings 470 px across) to HFR 1.67, by
  `focus.py --auto`.
- **Limits:** the gears' slack is not yet measured, so the full sweep
  waits; focus is counted from a zero set by hand.
- **Record:** [the night](nights/2026-11-18/focuser.md).

## Narrowband pictures and the free tools: 21-27 November 2026

- **Evidence:** measurement on this rig's own stacks; a report with a DOI.
- **Question:** which free image-processing tools keep faint structure
  while removing noise, gradients and stars?
- **How:** planted faint signals in stacks of NGC 2174, IC 405 and NGC 281
  in Ha, OIII and SII, and independent halves of each stack.
- **Result:** (Measured as stated; since 11 December 2026 pictures use Siril's standard workflow instead, `docs/picture-workflow.md`.) GraXpert 3.0.2 adopted for denoising pictures and Dark Star
  for star removal; the existing stretch kept more faint detail against
  grain than the alternatives tried. Published as *Comparing Automated
  Astrophotography Image-Processing Tools*, version 1.0, 27 November 2026,
  DOI [10.5281/zenodo.24587435](https://doi.org/10.5281/zenodo.24587435).
- **Limits:** for pictures only, never measurement; two to seventeen
  targets depending on the test; one stretch is not shown better in general.
- **Record:** [validation, narrowband](validation.md#narrowband-pictures-21-november-2026),
  [the plan](free-tools-plan.md).

## The Dec drive's backlash, measured: December 2026

- **Evidence:** instrument characterisation.
- **Question:** how much does the Dec axis lose on a reversal, before and
  after the owner's rebuild?
- **How:** `landmark.py lash` on a fixed light 18.6 m away, and
  `mount.py dectest` on a star, a plate solve after each pulse.
- **Result:** about 540" on every leg after the rebuild (460-570" before);
  on 5 December, 569" of 672" lost on reversal. Dec is guided one way.
- **Limits:** the drive is going to an engineer in January 2027; it is to
  be measured again the same way after. Where the slack is: filmed during a
  run on 12 December, about 63" of 351" went between the two brass gears and
  about 295" after the second (the worm, its bearings, the wheel or beyond,
  not told apart). The motor and its first gear followed the counts, so the
  6 December reading that put 200-450" at the motor is withdrawn. Less lost
  motion has not been shown to guide better.
- **Since then (10-13 December, the owner's adjustments):** 299" mean over
  a full run at the end plug firm and the worm block set by feel; 240"
  mean (237-244", three reversals, wrong way 4-8") with shims under the
  worm wheel and the block's middle screw set from the loose side, on
  13 December. That setting was not kept: a touch tighter gave 368", one step looser never caught, and the setting left on the mount gave 327" on one reversal.
- **Record:** [the Dec drive](nights/2026-12-03/dec-drive.md). Since 10 December: [dec-investigation.md](dec-investigation.md). To run the test on your own
  mount: [Testing a mount without clear skies](mount-diagnostics.md).

## A landmark found and centred unaided: 6 December 2026

- **Evidence:** instrument capability, by day.
- **Question:** can the telescope find a remembered landmark again and
  centre it from its kept picture, with no one steering?
- **How:** `landmark.py acquire alarm --start` from three places 1.2-2.2°
  away: the kept axis readings, then each axis's effect on the scene
  measured and the offset driven out; the final looks compared by eye.
- **Result:** three of three centred, 0.1-0.5' off, 56-176 s; the kept
  readings alone came back within 0.5-2.2' when approached from 1° below.
- **Limits:** one landmark, 23 m away, one morning's light, the tripod not
  moved; starts no further than 2.2° away.
- **Record:** `docs/validation.md`, the morning of 6 December 2026.

## The Dec slack crossed at speed: 6 December 2026

- **Evidence:** instrument characterisation.
- **Question:** does the Dec slack change when it is crossed faster than
  the guide rate, and can it be crossed in seconds?
- **How:** `mount.py dectest --rate 30/60/120`, 30 pulses each way, a
  plate solve and the motor's count round every pulse, six runs on IC 405.
- **Result:** the same slack at every speed (529-542" into minus, 436-473"
  into plus); about 4.5 s of motor at 120"/s against 72 s at 7.5"/s.
- **Limits:** one night, one side of the pier, one part of the sky; the
  guider's own fast reversal not yet seen working on the sky (that guider
  was removed on 22 December 2026).
- **Record:** [fast Dec reversal](nights/2026-12-05/fast-dec-reversal.md).

## The milestones so far

Each of these is recorded in [the validation record](validation.md).

- **3 October 2026:** first light; a GoTo from a home set 10° out by eye
  centred by plate solving in three corrections.
- **13 October:** polar alignment measured and corrected from 3.3° to 0.1°.
- **17 October:** the true home found from 10.66° out to 0.19°, one
  pointing correction per side shown to be enough, and the garden's skyline
  measured by the telescope itself.
- **20 October:** live on Twitch; a first exoplanet transit attempt on
  WASP-12 b, rejected by its own measurement as not a detection, and the
  reasons found and worked on the same day.
- **1-2 November:** live on YouTube; the polar measurement shown to repeat
  to 0.06-0.11°; a subtraction fix cut the nova patrol's false candidates
  from 23 to 5.
- **3 November:** the Kepler archive search found Tabby's star's four known
  dips and nothing else; 16 leads from it looked into, none yet a discovery.
- **4-5 November:** the cooled mono camera's first night: held at -5 °C all
  session, seven filters, plate solves in 0.3 s, and M33 in 34 minutes.
- **4 November:** the night ended unattended for the first time: parked
  at home by its axis readouts at 05:23 and the night's frames sent to the
  phone.
- **28 November:** a whole night run by another AI agent (ChatGPT through
  Codex) from `AGENTS.md`, with the same protections.
- **1-2 December:** 180 s guided frames, 204 minutes of NGC 2403 in Ha,
  RA guided at 1.22" RMS for five hours unattended.
- **2 December:** the Tabby's star companion paper's five period windows
  rebuilt from Kepler's data.
- **5 December:** the guider restarted by the run after two interruptions
  and a real camera fault, once through a full calibration.
- **6 December:** a landmark found again and centred by itself, three times
  of three.
- **17-18 December:** PHD2 guided a run through EQMod, and Ekos focused the
  telescope, both for the first time under real stars.
- **20 December:** Ekos focused with the cooled camera kept cold; three stars
  observed at another project's request.
- **21 December:** the garden's skyline measured by a security camera.
- **22 December:** PHD2 became the only guider; the project's own was removed.

(In this list "guided" up to 5 December means by the project's own guider.)

| Science | New camera |
|---|---|
| ![WASP-12's light through the night, scattered points slightly lower after the first forty minutes, with the fitted box](results/wasp12b-2026-10-20.jpg) | ![M33 in L from the cooled mono camera, its spiral arms and NGC 604 showing](results/m33-183m-l-2026-11-05.jpg) |
| The first exoplanet transit attempt, WASP-12 b, 20 October 2026: dimming seen, not a detection | M33 from the 183M's first night, 4-5 November 2026: 126 frames of 16 s in L, darks only, no flats yet |

**Why it is unusual.** No one of these functions is new. What is unusual
is that one inexpensive amateur rig combines measuring its own faults,
robotic observing, searches for new objects with their vetting, research in
public archives, AI-agent workflows, alerts in the house and a public
science broadcast, and keeps physical safety outside the language model.
Its failures are kept as carefully as its successes: a transit that was
not a detection says so, and why.

## PHD2 guiding through EQMod on the sky: 17 to 18 December 2026

- **Question:** does unmodified PHD2 guide this rig through INDI EQMod on
  the EQDIR lead (no ST4), with the GPCAM through the legacy-library shim,
  and does a guided imaging run with dithering work through it?
- **How:** `./ty indimount serve` (EQMod and the GPCAM driver), PHD2 2.6.14
  hidden on its own display, `[guider] backend = "phd2"`, then `./ty shoot
  --guide --dither` on M45.
- **Result:** three calibrations (RA 1.18 to 1.67 px/s, Dec 1.71 to 3.23
  px/s); guided 00:21 to 00:26 at RA 0.1 to 0.4 px, Dec 0.1 to 1.4 px; the
  guided M45 run 00:59 to 01:20, 21 frames of 30 s, 11 kept (10 lost to
  cloud), six dithers of 6 to 11" each settled by PHD2, the first kept
  frame FWHM 5.8 px, roundness 0.93.
- **How good:** by PHD2's own log of that night, RA 6.4" RMS (4.2" without six
  early outliers) and Dec 3.6" over 193 settled frames. That is rougher than
  the 1.22" in RA the project's own guider reached on 1-2 December; whether the
  settings, the calibration, cloud or the mount is the cause is not yet known.
- **Limits:** one short run, nothing tuned; the figures on the frames'
  GUIDE* cards are our estimates from PHD2's steps; the guide camera stalled and
  its driver was restarted; at 00:40 the star drifted at the sidereal rate
  while EQMod reported tracking (unexplained); Dec calibration varied by 2x.
- **Record:** `docs/development/phd2-plan.md`, "First guiding on the sky"
  and "The guided run on M45".

## PHD2 guiding 120 s frames: 26 December 2026

- **Question:** can PHD2 guide 16 s and 120 s frames through EQMod for a night?
- **How:** Tabby's Star in L and IC 405 in Ha and SII, `./ty shoot --guide`, PHD2 2.6.14.
- **Result:** about 2 h 45 min guided, in stretches; 84 frames marked guided, 48 of them of 120 s. RMS from 00:21 to
  00:41 UT: RA 1.3 to 2.2", Dec 0.5 to 1.7". From 21:07 to 21:35, RA 3.4 to 4.2".
- **Limits:** not a whole night. One calibration failed; the guide camera stalled at 20:06, 20:37 and 21:00, until its driver
  was changed to stream; cloud ended two stretches. The better figures came with a 2 s guide exposure and in another part of the sky,
  so which of the two helped is not known. Jumps of over 8" remain unexplained.
- **Record:** [the night's guiding](nights/2026-12-26/guiding.md).

## The guide camera through INDI, and PHD2 on it: 17 December 2026

- **Question:** can the GPCAM, which only the legacy Altair library opens,
  reach PHD2 through INDI's own Altair driver, and can EQMod read the mount?
- **How:** a small shim supplying the five calls the driver needs from the
  legacy library (`indi/altair-legacy/`); `indiserver` with it; `./ty phd2
  gpcam` (PHD2 2.6.14, hidden, its own folder, no mount); EQMod on the
  EQDIR lead with no park file, reads only.
- **Result:** the library listed only the GPCAM; 1280 x 960 frames came
  through the driver; PHD2 connected and looped 3 frames in 8 s and kept
  one. The first frames after connecting took 2 to 19 s for 1 s, then one
  every 2 s. EQMod read the mount (EQ3, 4576000 steps a turn), left its
  counts alone, and agreed with `mount.py` on RA; its Dec counts from a
  zero a quarter turn from ours.
- **Limits:** full-size frames only (the camera's known fault is at full
  size; 2 x 2 binning later gave no frames through INDI, so PHD2 uses full size); no stars (cloud); no
  guiding and nothing moved through INDI.
- **Record:** `docs/development/phd2-plan.md` sections 5 and 6.

## Ekos focuses the 150P through myFocuserPro2: 18 December 2026

- **Evidence:** real-sky operation.
- **Question:** can established software (myFocuserPro2 firmware, INDI's
  driver, Ekos's autofocus) focus this rig in place of our own engines?
- **How:** myFocuserPro2 (DRV8825 build, release 338) on the focuser's Nano;
  `./ty myfp2 serve` (INDI, port 7625) with the 183M's driver; Ekos 3.6.2's
  Linear 1 Pass started and followed over D-Bus by `ekos.py`, on M45.
- **Result:** 00:41, focus at 14371 counts, HFR 2.14, a clean V curve (2 s
  frames at gain 1500, steps of 100 counts, four out).
- **Limits:** one run; it started near focus only after the owner's word
  ("about 5 mm too far out", moved in): from 19,947 Ekos 3.6.2 could not
  find it. Our own focusing engines were removed after it.
- **Record:** `docs/development/focuser-myfp2.md`.

## Ekos focuses with the cooled camera kept cold: 20 December 2026

- **Evidence:** real-sky operation.
- **Question:** can Ekos focus without the 183M being warmed first, which cost about half an hour?
- **How:** `./ty focus --auto` on NGC 869, the camera handed at 0 °C to KStars's newer Altair driver (INDI 2.2.6) and back; KStars 3.8.6.
- **Result:** verified at 12283 counts, HFR 2.29, a V curve from 12700, the camera away from its keeper for 2 minutes; -0.1 °C when
  it came back. The hand-over without a focus, earlier that day, stayed within 1.1 °C of its target.
- **Limits:** one success. The sensor was not recorded during the focus. A run from about 2,090 counts too far out failed, Donut Buster and the
  start scan included: Ekos still has to start near focus. No refocus part way through an imaging run has been made this way.
- **Record:** [validation](validation.md#20-december-2026-the-183m-handed-to-indi-and-ekos-cold-and-taken-back).

## A bolt guide and True home inside Ekos: 26 December 2026

- **Evidence:** real-sky operation.
- **Question:** can Ekos itself say which polar alignment bolt to turn, aloud, and find and set the mount's true home?
- **Done with:** our own copy of KStars and of the EQMod driver, the 150P on the EQ3 Pro, the 183M; `./ty ekosmount bolts` and `home`.
- **Result, bolts:** the up-down bolts learned at 2.02° a turn up and 2.23° down (hand turns, no dials), which fits an M8 thread pushing
  about 35 mm from the pivot; that distance has not been measured. Following the spoken numbers, with some help over the chat about which bolt, the owner brought the axis from 27'
  low and 11' west to 0.6' and 0.1' by the guide's reading; `polaralign` then said 6.3' and 5.7'. A second round ended near 2' on both
  by the guide, and 4.5' (40° turn) and 3.9' (50° turn) by `polaralign`.
- **Result, home:** 0.61° out in RA and 0.01° in declination over eight places agreeing within 0.03°; the mount drove there, set home, and
  read 0.01° and 0.01° in four of the same eight directions, so the check shows home was set where
  the measurement put it and is not an independent one. `./ty mount findhome`, our separate measurement, eight places from 19:44,
  then said +0.03° and -0.01° (±0.03° each).
- **Limits:** one mount, one evening, one True home success. An earlier run refused to set home: the first place on each side was reached
  across the slack in RA (fixed the same evening). The left-right bolts were not learned: one of the six half turns did half what the others did, and the guide ended there instead of asking for another (mended 27 December, not yet tried on the mount). The live reading
  crept 0.18' a minute with the bolts believed untouched, the mount's own movement being read as a bolt's; a fix passes its tests and has not
  been tried on the sky. Three pictures over 40° cannot promise arcminutes: by calculation a quarter of an arcminute of tube shift at one of them
  moves the azimuth by up to 5'. That such a shift explains the two tools' difference (about 6.5') fits the figures and is not proven.
- **Record:** [the whole account](development/bolt-guide.md); the run logs, private, under 2026-12-26 with the night's logs; the KStars changes are in a private repository. The spoken numbers were offered to KStars on 28 December ([request 1935](https://invent.kde.org/education/kstars/-/merge_requests/1935)); the bolt guide and True home not yet.

- **1 January 2027, with the camera held cold for a night's imaging:** True home ran while `indicam night` kept the sensor at -5 °C. Home was 1.45° out in RA and 3.69° in Dec
  (set by eye after the motor lead came loose), and 0.00° and 0.01° after, by four places it measured again. Six minutes; the night's own KStars was closed for it and opened again. Limits: one run. Record: `cache/ekosmount/home-runs/20270101-040839.json`.

## "This is home" in EQMod, on the mount: 28 December 2026

- **Evidence:** real mount, no stars needed.
- **Question:** does our change to INDI's EQMod driver set home where the mount stands, without moving it, and does it hold when the power or the lead goes?
- **How:** the driver at our commit `ec33793` (EQMod 1.8) on the EQ3 Pro over the EQDIR lead; `./ty hometest` (01:15 to 01:18) and `./ty leadtest`
  (03:00 to 03:06), filmed, each rehearsed first on a pretend mount. The owner switched the mount off and on and pulled its lead out twice.
- **Result:** 13 of 13 checks in each. Home set about 4° away with no motor started; refused while parked, tracking or slewing. Switched off and on, and with the lead
  out and in, the counts read as before and nothing moved. Pressed with the lead out it was refused and changed nothing. The old alignment was cleared, the mount parked at the
  new home, and a restarted driver remembered both. `./ty hometest` passed again, 13 of 13, on the final build `6ee08b9` (04:55 to 04:58), which reads the alignment
  file's name more safely; the power and lead checks were not repeated on it.
- **Under the stars, 05:04 to 05:21 on `6ee08b9`:** GoTo M51 4.1' and 3.1' out, centred to 0.0'; a sync read back and cleared to 0.00'; parked home by the counts; the same counts after a reconnect.
  Guided 15 minutes: RA 2.9", Dec 2.2" RMS, over the usual (1.3 to 2.2", 0.5 to 1.7"), with knocks of 10 to 20" about 20 an hour, the same rate as on 26 December with the older driver. Their cause is not known.
- **Limits:** one mount, one evening. The driver gives no reason when it cannot connect because the mount is off. Not tested: a stop during a guide pulse, another mount.
- **Record:** [the test list](development/ekos-sky-test.md); the logs and films are kept on the owner's computer.

## Focus and polar alignment by ear: 28 December 2026

- **Evidence:** real-sky operation, filmed.
- **Question:** can a telescope be focused, and its polar bolts turned, from the numbers our own KStars speaks?
- **How:** the 150P on the EQ3 Pro, our KStars at `539f841`. The motor put the focus 1,600 counts out and the owner brought it in by hand (02:07 to 02:13); then the owner turned the bolts (02:21 to 02:23) and `polaralign` measured twice with them untouched.
- **Result:** star size (HFR) 28 at the start, 53 the wrong way, 3.5 within a minute of starting, 2.4 at the lowest, 2.7 at the end; our own check straight after, 3.76 against a usual 1.93. Polar: 6.1' out to 0.5' by its own reading; `polaralign` 0.3' and 0.3', then 1.5' sideways and 0.2' in height.
- **Limits:** one person, one gusty night; the wind and the focus are not told apart, and whether the screen was looked at during the focus is not known. The two outside checks differ by 1.8' sideways. The voice first read the numbers in another language; mended since (`ee13780`), and the mended one has not been used at the telescope.
- **Record:** [the test list](development/ekos-sky-test.md), "Passed already"; the films, [focus](https://youtu.be/vDUNKJdxB9c) and [polar](https://youtu.be/p2TGYgYq55w).

## True home waits out the cloud: 29 December 2026

- **Evidence:** real-sky operation, under cloud that came by itself.
- **Question:** when cloud covers the sky part way through finding the mount's home, does the measurement go on afterwards from what it has, or is it lost?
- **How:** True home in our own KStars (`0ef1d43`), the 150P on the EQ3 Pro; `./ty ekosmount home --put-out 0.5 0.5`, home put half a degree out on each axis first. What it should do about cloud was written down the day before.
- **Result:** three of eight places measured, then cloud from 21:31 UT. It kept the three and from 21:37 looked at one missed place every 2.7 minutes, 15 times without a star. At 22:20 that place solved, and the other four
  within a minute and a half. Home was then worked out from all eight, 0.50° and 0.50° out, set, checked and the mount parked at 22:25, with nobody touching it. `./ty mount findhome` straight after, 14 places of 16: +0.03° and -0.01° (±0.01° each).
- **Limits:** one mount, one night; earlier that evening another run had waited out a shorter gap, one place of eight left out. Its limit of two hours was not reached, no cloud came during the check after home was set, and it does nothing about rain.
  How accurate True home is, is judged by four runs of their own, in the next entry.
- **Record:** [the test list](development/ekos-sky-test.md), "S7 on `app-dec`"; the run's record and Ekos's own log, private, with the night's logs.

## True home against our own measurement: 29 and 31 December 2026

- **Evidence:** real-sky operation, compared with a second measurement.
- **Question:** does True home in our own KStars find and set the mount's home to within 0.05° on each axis?
- **How:** the 150P on the EQ3 Pro, KStars at `0ef1d43`, EQMod with "this is home". Four runs, their limits written first: home as found, put out by +0.5° on both axes, by -0.5°, and measuring only. After each, `./ty mount findhome`, with its own
  pictures at another declination, 14 to 16 places. For the fourth, before it too.
- **Result:** passed, four of four. After the three that set home, `findhome` had it out by +0.038°, +0.026° and +0.021° in RA and +0.005°, -0.005° and -0.007° in Dec (±0.01° each). The fourth, 31 December: True home said -1.02° and +1.52°; `findhome`
  -1.009° and +1.526° before it, -0.993° and +1.521° after it, with nothing setting home in between.
- **Limits:** one mount, two nights. Both use the same camera and work home out the same way, so an error common to both would not show. In RA they differ the same way each time, by 0.01° to 0.04°. The fourth was first tried on the 29th, and cloud took its check.
- **Record:** [the test list](development/ekos-sky-test.md), "S7 on `app-dec`"; the runs' records and Ekos's own logs, private, with the night's logs.

## Ekos focuses through its one way in: 29 December 2026

- **Evidence:** real-sky operation; the stop, on the real kit under cloud.
- **Question:** after every script's way into KStars and Ekos was put in one place (`ekos.py`), does the real telescope still focus, and does a stop
  part way leave the kit in hand?
- **How:** `./ty focus --auto` on NGC 869, KStars 3.8.6, the 183M handed over by its keeper and taken back; `./ty ekos stop` from another terminal.
  The scripts were as in `9d8590b7`: `ekos.py`, `focus.py` and `ekospolar.py` had no commit between it and these runs.
- **Result:** at 18:02, from 10000 with steps of 100, Ekos ended verified at 9789 counts, HFR 2.76, on a V curve from 13.05 at 10500 down to 2.54 at 9800 and up to
  5.44 at 9500; our own check straight after read 1.92, against 1.93 usually. At 17:35 a focus was stopped two seconds after it began: within a second it said it had not
  finished, KStars closed, and the camera was with its keeper 34 s later, at 4.4 °C, handed over at 4.0.
- **Limits:** one focus and one stop. The camera was warm for the focus. Two runs before it did not focus and were refused as not verified: at 17:25 the focuser's server
  held a USB port that had changed when the 12 V was plugged back in, and at 17:55 the start was about 1,900 counts too far out. After the stop the focuser was not confirmed back.
  The full test suite was not run on the change; 361 tests aimed at it were.
- **Record:** [the test list](development/ekos-sky-test.md), S11.
