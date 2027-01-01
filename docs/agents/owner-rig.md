# The owner's rig

The skills choose their steps by what a rig has (`./ty onboard`'s `kit`).
This page is what they need to know about one rig in particular, the one
TelescopeYoke was written at: read it when working at that rig (its
`CLAUDE.local.md` says so), and never take any of it as true of another.

<!-- rig-now: the block below is put in front of the agent by .claude/hooks/rig.py at the start of a session and with every message about the hardware. Keep it current: change a line when the owner says it changed, with the date; history goes in the sections after it. -->
## As it is now

- **The owner's physical work is trusted** (17 December 2026; again on the 26th and 27th). Between 1 December and 1 January sessions questioned or instructed them about their own kit 43 times: nothing was wrong with their setup in 32, there was a real fault in 6, and 5 were never settled (`docs/agents/kit-trust-tally.md`). "Outside and plugged in" means set up, tube at home; "bagged", "in" and "home" are facts too. When the software and the kit disagree (a missing home, a count that does not match, a device gone from USB, a blank picture), suspect the software and put it right yourself: the `troubleshoot` skill, "When the software and the kit disagree". It is never a question to them, an instruction or a "next time", unless evidence you can name points at that one part. Never hand them steps for their own setup, at the end of a night least of all.
- Where the kit is (the owner, 18 December 2026, after being asked it several times in a day): "You say the telescope is outside: record it as outside. You say the telescope is indoors: record it as indoors. Until you say otherwise, retain the last confirmed status. Warn about rain while it is recorded outside." `./ty kitwatch --out` and `--in` on their word, and nothing else: not USB, a park, the camera's warm-up, a power cut, the laptop or the session ending. Bringing it in always goes through a session, as the camera is warmed first. Settled: not to be put to the owner again by any session or audit.
- Rain is a warning to the owner, never a reason to park, home or stop anything, whether they are at the kit or not (26 December 2026, after the tube was sent home on a radar estimate with their hands on the bolts): "claude should not be making descisions to park the mount due to rain. parking the mount does nothing to protect from rain. claudes job is to warn me there might be rain on the way." Once warned, what to do is theirs. While they are outside the weather is their call altogether: "if im outside i dont need telescopyoke making judgements on the wather". Moves are not announced and waited on either: "i dont want to authorise every move".
- **The owner saying it is raining, with the kit recorded outside, is an emergency** (28 December 2026): "the word rain should trigger an emergency response if the kit is outside. emergency park ran and the camera warming started". The hook does it before the agent has read the message (`sky.py`, `emergencypark.on_their_word`), only when the whole message is one to three words, which is all they type standing in it; the word inside anything longer or pasted never starts it: the reply is one line, parked, warming, and when it is safe to unplug; no question, no choice, no weather. If the hook did not say it was started and they have said it is raining: `./ty emergency-park` first, then reply. This is their word only: a radar or a forecast still only warns, as in the line above.
- Bagging the kit for rain unplugs its USB from the laptop (26 December 2026): the mount, cameras, focuser and wheel all going from USB after rain is called is expected. It is not a fault or water in the electrics. While it is bagged no rain message or alarm goes to the phone (27 December 2026); the full alarm is back once it is recorded out.
- Mount: EQ3 Pro on the direct EQDIR cable since 9 December 2026 (a Silicon Labs CP2102; `[mount] link = "eqdir"`, `serial_match` CP2102). No handset and no Wi-Fi adapter in use: the handset's serial lead is broken (8 December), the adapter is the spare. `[mount] link = "indi"` (EQMod) every night since 22 December 2026, as PHD2 guides through it; `eqdir` for maintenance only. EQMod is our own build since 26 December 2026 (`[mount] eqmod_driver`), INDI's with one addition, setting home where the mount stands; keep config.toml pointing at it. The laptop's house network is its onboard Wi-Fi: the USB Wi-Fi dongle died on 13 December.
- Balance (7 December 2026, about 17:30, the owner): "took the dec motor off and did the best job at balance my cold fingers could do"; the tube is not to be moved in its rings again for the balance tests: imbalance from here is added by strapping known weights to the tube (weight and distance from the Dec axis recorded).
- Dec drive: worn and slack, worked round, not cured. Shims under the worm wheel since 12 December 2026; best measured 240" lost on a reversal (237-244", three), 327" as the screws were left on 13 December. Small corrections work one way only, so Dec is guided one way. No mechanical change without the owner's go; ANS Engineering look at it on 5 January 2027. Read `docs/dec-investigation.md` ("Current state") before proposing Dec work.
- Tripod: legs lowered "by quite a lot" on 20 November 2026 to keep the tube off a leg (the owner, said 4 December 2026); the skyline was measured before, higher up.
- Tripod feet: about 64 cm apart (the owner, 16 December 2026). Pivoting on one foot, the other two move about 1.1 cm per degree of azimuth.
- Washing line pole: the tall blockage in the 3 November skyline at 210-225 degrees (up to 66 deg; also hid Saturn at about 231 deg, 25 up, on 9 November) was the washing line pole, close to the tube. The owner has taken it down for the winter and will put it back up in spring, somewhere new (said 5 December 2026); the skyline there is to be measured again, and again once it is back.
- Polar alignment: Ekos, in our own KStars (`./ty ekosmount bolts --hands-off` to measure, `./ty ekosmount bolts` for the bolts by ear), since 28 December 2026; `./ty polaralign` is the outside check on it, not the nightly method (the owner: "why are you using the old way").
- Polaris: behind the house from ralphie-side, so `polaris.py` (daytime Polaris) cannot be used there (the owner, said more than once; recorded 4 December 2026).
- Guiding: **PHD2 is the guider** (the owner, 17 December 2026: "your job was to move guiding to phd2"; set as the default on 22 December, `[guider] backend = "phd2"` and `[mount] link = "indi"`, after the owner asked why it still was not). It guided on the sky on 17 to 18 December (M45, dithered); on 18 December the test session put the native guider back as the default "until PHD2 has guided whole nights", a condition the owner never set, and no session switched it over in the four nights after. Each night starts with EQMod (`./ty bg eqmod --kind service -- ./ty indimount serve`, the mount switched on at home). The native guider is retired (cannot be chosen); `link = "eqdir"` stays for mount maintenance. A PHD2 fault is fixed in PHD2. After any EQMod session the mount needs `./ty mount sethome` at home before the native link moves it.
- Guiding route, settled (the owner, 17 December 2026, from ChatGPT's reading of PHD2's and INDI's documentation): PHD2 pulse-guiding through INDI EQMod, sharing the EQDIR lead; no ST4 cable on the telescope (the old lead is broken and not replaced). The native EQDIR backend stays for maintenance, diagnostics and fallback. ST4 against USB pulse guiding is not reopened without substantive new evidence that pulse guiding is unsuitable for this mount; making the integration easier is not such evidence.
- Power, one supply: AL-1250 (12 V, 5 A, 60 W, centre positive) up to the SV241 on the top dovetail; from the SV241 12 V back down to the mount, to the focuser (owner-made lead) and to the 183M's cooler. Every powered device runs through the SV241. The Mean Well GST40A12 (12 V, 3.34 A) is spare.
- Leads across the Dec axis (three): 12 V up to the SV241, 12 V down to the mount, one USB 3 from the SV241 to the laptop; taped beside the Dec motor (2 December).
- Plate solver: ASTAP 2026.12 from its maker (`/opt/astap/astap_cli`, `[solver]` in config.toml) since 27 December 2026. On 44 of our frames it and Ubuntu's of October 2025 solved the same 39, centres 0.08" apart (median; 1.7" the most). Ubuntu's is still installed: take `[solver]` out to go back.
- USB: everything through the SV241 (hub since 23 November): 183M, GPCAM guide camera, SX filter wheel, focuser's Nano (CH340).
- Camera: 183M mono, cooled to -5 °C and never colder, at the start of the night, and warmed at the end (so `[skycam] clearing_cool` stays off), held by the keeper; 675 mm with the 0.9 corrector; wheel 1 L 2 R 3 G 4 B 5 Ha 6 SII 7 OIII.
- **No security camera at present: returned for repair** (the owner, 30 December 2026), after its lens cracked in the fall of 27-28 December. Reolink is sending a replacement. Until the owner says it is here, plan nothing that needs it (`seccam`, `skycam`, `skysweep`, `gearcam --cam reolink`, its picture in `diagnose`), and its not answering is no fault to look into. The lines below are for when one is back; setting the new one up is in `owner-jobs.md`, "The security camera's cloud map".
- Security camera (the owner, 21 December 2026): on a tripod, carried in and out and pointed at the sky by hand, so its framing changes from night to night. Use it by eye: a picture (`./ty gearcam still --cam reolink`) and say cloud or clear, at once and without being asked; never hold back for want of calibration.
- A Reolink on the house network, indoors or out, usable from here at any hour through `./ty seccam` and nothing made up for the moment (the owner, 28 December 2026); its memory card works (a new 116.5 GB one, formatted in the camera on 29 December 2026: until then it read 0 GB, as a new card does here, so 0 GB means format it; a 40 s test film came back off it with picture and sound). `seccam record` still films to the laptop (`./ty seccam look`; `./ty diagnose` takes its picture too). How it is used (the owner, 28 December 2026): it records to its card by motion detection, never round the clock, and on observing nights the session drives it: where it looks, and what `seccam record` films. When a new card is in: `./ty seccam restart`, then `./ty seccam card --test`, and `--format` on the owner's word; motion recording checked as on. Its spotlight and infrared stay off. Its saved framings include "telescope" (4) and "sky" (5, a wide view upwards): `./ty bg skycam --kind service -- ./ty skycam watch` maps the cloud in that view star by star every 5 minutes, pictures in `gearcam/sky/` (the newest `skycam.jpg`), and turns it back when stopped (the owner, 20 December 2026); `skywatch.py` runs it by itself while it waits for stars, and `./ty skycam --show` is what it saw. The view: centred 36° up at bearing 212°, the sky from about 170° to 270° between the trees and the house. The calibration (`calibration/skycam.json`) is for the camera where it stood on 20 December: if it is moved or the framing saved again, `./ty skycam calibrate --sky` under a clear sky. The stream does not show this camera (no `camera_crop` set), so they do not clash. It sets its own exposure, so it shows whether a room is lit, not that it is dark enough for darks: those are judged by their own level and evenness. On 20 December 2026 its view did not take in the tube's cap or the 183M's leads.
- The security camera fell in the night of 27-28 December 2026 and its lens is cracked (the owner, 28 December). Checked indoors at 14:36: picture, sound and login work; a bright light throws long streaks across the picture and the right side is hazy. It counts stars through the crack: 31 at 18:01 that day, 12 at 21:58. The cloud map has not been calibrated since: streaks and haze in its picture are the crack, not cloud. It had moved to 192.168.1.227; `reolink.py` finds it by its hardware address. In the garden from 16:00 that day it dropped off for minutes at a time: it was set to prefer 5 GHz (`GetWifi` freqPolicy 1), so it held to the router and never the 2.4 GHz booster. Set to 2.4 GHz only (freqPolicy 4: 1 prefers 5, 2 prefers 2.4, 3 is 5 only) at 16:41: signal 1 to 3, 200 of 200 pings while it turned. Keep it there. The card then fitted reads as 0 GB, after a restart too. **A saved framing is a motor position from its base, not a compass bearing**: once it is moved, find the bearing by matching its view to the skyline survey (`horizon/sweeps/20261221-111813/pano.tif`; bearing = 336 at its centre), then turn by the motor's own count (`GetPtzCurPos` Ppos, about 10 a degree, up is clockwise). "west" (7) was saved so at 16:43: centred about 270° by the neighbour's roof, whose peak is at 258° and 38° up, Ppos 1375, tilt 900 (its top). `./ty skycam watch --stay` runs with the kit in, and counts stars once the sun is 8° down.
- Focuser: home-built NEMA 17 motor focuser; myFocuserPro2 on its Nano since 17 December 2026, its own count (increasing = out; 12,800 a turn; star focus 14371 on 18 December, 12283 on 20 December, why so different not known). Ekos focuses through INDI: `./ty bg myfp2 --kind service -- ./ty myfp2 serve`, then `./ty focus --auto`.
- Before any LED search (17 December 2026: 90 minutes lost to each of these in turn). The LED is the neighbour's alarm box light, lit on every night it has been looked at: take it as lit; a search that does not see it is the suspect, and the owner is not asked whether it is on. Check, before the first look: focus at the light's (landmark.py does it now, to_light_focus); the exposure the landmark kept (drive and step take it now); the wheel on L (`./ty sxwheel status`); the start from where it was last centred (acquire does now). Steer by the light: a look with no saturated pixel rules its own field out only if focus, exposure and pointing are right; one that saturates is a candidate, confirmed only against the kept picture or the map. Short moves at the landmark went 22% (RA) and 41% (Dec) of what was asked on 17 December, both shifting the picture the same way (measured on the pipe cap and gutter corner, no creep in 2 minutes): a step's result is checked on the picture, never assumed. The map's pictures and their offsets from the light are the reference that found it on 12 and 17 December (a recognised view, its offset, one grid there). Its SIFT matcher placed 73 of its own 246 and none of 17 December's (banding noise); since then map_locate falls back to map_place (3 of the best 5 whole-scene matches agreeing), which placed that night's pipe look and refused the looks the map does not hold. acquire uses it on its own; the search is not done by stepping grids past a recognised view. The owner's layout round the light is `SCENE_WAY` in landmark.py and their word on the night ("down and left of the pipe") comes first.
- Finding the LED when it is known what was worked on since it was last centred (the owner, 12 December 2026; this comes first): `landmark.py acquire led --touched dec` (or `ra`, or `none`), run with `./ty bg`. It looks at its last place, then one step either side, then along that axis only, up to 10° each way (Dec plus first: the sky is on the minus side), each picture matched against the map; a saturated light stops it whatever the map says; then it centres (the slack taken up first). Timed on 13 December 2026: 23 s to 4 min 42 s to find it (352 s before the one-step-either-side change, and once the map walked it past the LED: both fixed that night); centring about 3 min each time, which the slack take-up should cut (not yet timed). Home set by eye moves the LED by up to 8° in Dec; RA stays within 0.01°. The owner's direction, when given, comes before it: one 3 x 3 where they say, then ask again, never two queued.
- Finding the LED when both axes were moved, or it is not known, or the search above did not find it (the owner, 10 December 2026, replacing the down-and-left rule as the order to work in): (1) go to its last known position (`landmark.py scan led --cols 1 --rows 1`); (2) a 3 x 3 there (`scan led --cols 3 --rows 3 --light`), the picture on the owner's page; (3) move to any detail seen and do another 3 x 3 (`--at dRA dDec`), as the owner directs; (4) once something known is seen (the pipe), run the search from there: `acquire led --find --start dBEARING dHEIGHT` aimed at it, not from its built-in down-and-left start; (5) centre it myself (`acquire led --here --light`, checked on a picture), since the search's own centring and verdict are poor (it saw the LED at 23:28, centred it to 75 px, then said "not led" and went on).

## What it is (history and detail: where it differs from "As it is now", that block holds)

A Sky-Watcher 150P on an EQ3 Pro (on its SynScan Wi-Fi adapter since 16 November 2026); the cooled mono
Altair 183M behind a 0.9 coma corrector (675 mm) and a Starlight Xpress
USB filter wheel (1 L, 2 R, 3 G, 4 B, 5 Ha, 6 SII, 7 OIII; LRGB and SHO
parfocal); a home-built motor focuser (`docs/focuser.md`); an Altair GPCAM
guide camera (`./ty guidecam`) on an Orion Deluxe Mini 50 mm guide scope
(162 mm, f/3.2: about 4.8"/px, a field of 1.7° by 1.3° full size). The 183C (colour) was its first camera.

On 28 November 2026 the owner reported that the top dovetail bar and
guide-scope shoe had arrived. The guide scope is now mounted on top of
the main tube, toward the rear. The rig looks better balanced to the owner.

The EQ3 Pro was serviced by Gary on 16 November 2026: the motors taken off,
all the old yellow and brown grease cleaned out, new grease put in and the
worm gears set (no thrust bearings fitted: Gary says they are not needed);
the bent south latitude bolt straightened the same evening. Gary said on
20 November that he did not work on the Dec axis that night, and that the
Dec fault is probably its gears not meshing right. The owner then serviced
Dec himself on 30 November (worm cleaned and re-greased, clutch degreased, a
thrust bearing fitted after all, the shim not recorded) and eased the
worm-block bolts on 1 December; about 460-570" of Dec backlash then
([dec-after-service.md](../nights/2026-12-01/dec-after-service.md)).
On 3 December he took the thrust bearing out again and nearly removed the
backlash where the motor's gear meets the worm; that night Dec crunched on
every full-speed GoTo ([dec-drive.md](../nights/2026-12-03/dec-drive.md)).
There is no thrust bearing in the Dec axis now.
Guiding figures from before that date (Dec slack, RMS) are from the old
grease and worm settings.

From 16 November 2026 the mount is reached through its SynScan Wi-Fi
adapter on the house router (`[mount] link = "wifi"`), the handset kept in
the box as a fallback. The router's Wi-Fi is sketchy at louie-side and
fine at ralphie-side (the owner, 16 November); an extender if it has to be.

## The mount's links, the Dec drive and old faults (the story to 13 December 2026)

Moved whole from the block above, which holds where they differ.

- Mount (9 December 2026, about 15:27): the direct EQDIR cable came and is in (a Silicon Labs CP2102, `[mount] link` eqdir, `serial_match` CP2102), replacing the Wi-Fi adapter; it answered at once and the mount kept its place.
- Mount: EQ3 Pro, reached through the SynScan handset on a USB serial lead (FTDI FT231X) since the evening of 5 December 2026: the owner plugged it in because the Wi-Fi was unreliable (`[mount] link` handset; GoTos are the handset's own, so `cache/mount-orders.log` stays silent). 6 December 2026, 14:00-14:03: every GoTo to the west side stopped within about 2 s, same-side GoTos fine; the handset's RA reading had shifted about 7.5 h for the same axes; `./ty mount settime` put it right and the west GoTo then arrived (14:15). A direct cable is on its way (the owner): out for delivery on 8 December 2026, not come by 14:00 (the owner). 8 December 2026, about 14:20: the handset's serial lead "got a broken wire" (the owner); the FTDI still shows on USB but nothing answers on it. The Wi-Fi adapter tried the same afternoon (router's 5 GHz cut from 160 to 80 MHz): it did not join the router and came up as ESP_1241A9; about 14:22 it came back, and from then the mount is reached on the adapter's own network (SynScan_WiFi_41a9, 192.168.4.1, `[mount] address`) through the laptop's second Wi-Fi card (wlp3s0), the house network staying on the USB Wi-Fi (the owner's idea). 13 December 2026: the USB Wi-Fi 6 dongle (MediaTek MT7921AU) dropped on and off USB from 02:34 and went for good at 02:38; that afternoon it did not show on USB in a port where a memory stick did: dead. Until it is replaced, the onboard Intel 8265 (wlp3s0) is the house network (192.168.1.126) and cannot be on the mount's network at the same time. Before: the SynScan Wi-Fi adapter (192.168.1.81 on the house router, Wi-Fi 6 router from 4 December 2026).
- Dec drive now (13 December 2026): shims under the worm wheel; best 237-244" (mean 240", three reversals) with the worm block's middle screw set from the loose side, then the screws moved; the setting left on at 02:05 (all three reset by feel) gave 327" on one reversal. Current account and next steps: `docs/dec-investigation.md` "Current state (13 December 2026)". Before that, 11 December: 287-313" lost (mean 299", full run) at the end plug firm and the worm block set by feel in the middle of its window; then "no mechanical change until the January 2027 engineering review" (set aside by the owner on 12 December): the owner decided to keep the present mechanical setting until the precision engineering review in January 2027 ("ive reduced it by half and eliminated the wrong way movement i think it might be leave it with the win ive got and wait", said in a ChatGPT conversation, relayed 12 December 2026); the adjustment order is kept as a deferred plan. Dec drive: the current account of the lost motion, superseding what follows where they differ: `docs/dec-investigation.md` (read it before proposing Dec work). 7 December 2026, about 11:50, the owner: "took the motor off and found wiggle in 2 places, took away a bit of give between the black gear and the copper gear and loosened the middle screw that makes the worm connect tighter"; not yet tried under power. The worm block (confirmed by the owner, 7 December 2026): the two outer bolts pull the block toward the wheel; the middle Allen screw between them, tightened, comes out the far side and pushes against the housing, pushing the block and worm away from the wheel ("tightening it moves the screw out"). So loosening it, as that morning, sets the worm deeper: a tighter mesh. About 14:00 the same day, motor off again: "tried to tighten that bolt slightly but that just re-introduced the slack" (so it was set back as the morning had it), and found the motor's place a good gauge of the Dec balance ("is it harder to turn in one direction than the other") and "balanced it better". Scope back at home after. Rebuilt by the owner on the evening of 3 December 2026, after the crunching GoTos: "took it all apart, set it all nice and loose but not too loose and put it back together again" (from a video he re-watched); tried under power since (below). Where the slack is (6 December): the two brass gears lose about 65-110" at the tube; observed: the Dec motor, off the mount and unpowered, its shaft (the little black gear) turned 30-60° with a screwdriver on the cog (the owner, 6 December 2026), 151-302" at the axis; measured since (7 December, the 4 December indoor video against its own motor orders, `docs/nights/2026-12-07/dec-orders-vs-gears.md`): the upper brass gear follows the motor's counts within about 50" through a reversal, so the motor and pinion are not where the 450-600" goes; it is after the lower brass gear (worm, wheel, end float), not yet told apart. Daylight landmark tests the same day (`landmark.py reversal --target 2`): small corrections settle within 0.04-3.6" of the target but each reversal first swings 5-25" the wrong way, so north-only guiding stays. Earlier that day: thrust bearing taken out again; backlash where the motor's gear meets the Dec worm nearly removed, a little slack left at the motor (the owner); the Dec jog sounded much better after (3 December). Before that: 460-570" of backlash (1-2 December). After the rebuild: about 540" both ways, the tube following about 58" for each 61" past it (4 December, on a fixed light; the up-down bolts were found slack after it, about 1 mm of rock at the tube, and tightened: measure again) Again on 5 December (19:29, `mount.py dectest --pulses 60` on a star, a solve after each 11.2" pulse, east of the pier): north engaged after about 168" then followed fully; on reversal 569" of 672" was lost, still taking up at the end: the 3 December rebuild did not reduce it; north-only guiding stays right. Kept in `cache/dec-tests.jsonl`, which the guider's calibration reads.. The owner hopes to send the mount to a precision engineering company for a tune in January 2027 (said 4 December 2026): ANS Engineering replied that day that they are back on Monday 4 January and suggested he call in on Tuesday 5 January 2027 for them to look at the job and see what is involved; when it is back, measure the Dec backlash again the same way (`landmark.py lash --pulses 20` on the fixed light, bearing 64.3°, 11.5° up, drawtube about 35 mm out) to compare.
- Dec gear train (7 December 2026). Confirmed: the motor board reports 4,576,000 counts per turn on both axes (`docs/validation.md`); EQMOD's table for this board (eq-mod.sourceforge.net/prerequisites.html) gives 715:1 overall, a 200-step motor at 32 microsteps, a 130-tooth RA worm. So one motor-shaft turn is 1,812" at the axis, and 30-60° at the shaft is 151-302". Inferred, not verified: the 4 December video (`docs/nights/2026-12-03/dec-drive.md`) has the upper brass gear turning about 155° for 1° of axis and the two brass gears at 2.0-2.7:1, which fits a 65-tooth Dec worm with about 11:1 of spur gearing (65 x 11 = 715), and leaves no room in the 715 for a gearbox inside the motor: a bare stepper, which turns by hand unpowered from detent to detent. If so, the 30-60° the owner turned off the mount is the unpowered rotor, not slack. Unknown: every tooth count (the lower brass gear tried from that video by ellipse fit and FFT: 56-82, perspective-limited, `docs/nights/2026-12-07/gear-teeth.md`), the motor's make, and whether it has a gearbox; the Pixel framed on each gear whole settles the counts.
- Faults open (3 December 2026): GoTos counted by the board but the tube not turning (17:45, 18:31, 19:56) while the slow Dec jog turned it. Found by the owner the same night: the gear on the Dec motor slipping ("the wheel from motor to dec is slipping"), and the RA clutch not tight (checked about 20:10; after the 19:56 GoTo the RA counts went 60° with RA still at home). Still open: the keeper said the cooler's 12 V was out at 17:45, most likely a false alarm (the sensor at its set point, the cooler idle; again at 22:07 with the lead found in); the Wi-Fi adapter stopped answering at 18:34: the mount's power lead coming out of the mount, established on 3 December (the owner, 4 December 2026).

## The Dell OptiPlex 3050 Micro (planned computer at the scope)

Found in the attic, 21 November 2026, to sit on the tripod and drive the
night instead of the laptop; the heavy stacking stays indoors
(`restack.py --on`). An ordinary PC, so the GPCAM's x86-only legacy
library runs on it as on the laptop. Not yet tried with any device.

- i3-6100T (2 cores, 4 threads, 35 W), B250 board, BIOS 1.6.5 of
  September 2017, booted in legacy mode (no firmware setup or updates
  from Ubuntu). Takes up to a 35 W 7th-gen T chip (i5-7500T, i7-7700T);
  not 8th gen.
- One 8 GB SK Hynix PC4-2400 SODIMM (running at 2133), one slot free.
- 119 GB OCZ Vertex 4 SATA SSD; Ubuntu's volume uses 58 GB of it.
- Ubuntu 26.04.1, host `telescopeyoke`, 192.168.1.231 on the router's
  cable; SSH from the laptop works. TelescopeYoke installed and updated
  22 November 2026 (`~/telescopeyoke`, planner ready); still to do: the
  owner's settings, the ASTAP D20 database, the Altair camera setup.
- Its 45 W brick held the processor at 800 MHz (min and max) and the
  BIOS warned about it; the owner turned the warning off in the BIOS.
  The reboot for the new kernel on 22 November did not come back on the
  network: it needs a screen and keyboard to see where it stopped.
- No Wi-Fi: the M.2 WLAN slot (A/E key, 2230) is empty and there are no
  aerial leads. The owner is leaning to a USB Wi-Fi 6 dongle instead
  (25 November 2026: fitting aerials to the case is too much bother): a
  MediaTek MT7921AU one (driver in Ubuntu's kernel), on a short lead in a
  USB 2 port away from the camera's USB 3 lead. If the inside card comes
  back: an Intel AX200, never a CNVi card (9560, AX201, AX211).
- 29 December 2026: the owner sent the dead MT7921 USB dongle (0e8d:7961; used on
  the laptop from 5 December, gone from USB for good at 02:38 on the 13th) back for
  a refund. An Intel AX210 card kit (two aerials) is ordered in its place, due 9 January 2027,
  the aerials to go on a printed plate in the VGA opening (the owner's choice; the plate:
  thingiverse.com/thing:6443378). Test it indoors on the booster and the router first.
- 25 November 2026: a friend got the owner a 65 W adapter, a case and an
  extra RAM stick for it; not yet fitted.

## On USB

| USB ID      | What it is                           |
|-------------|--------------------------------------|
| `0403:6015` | FTDI lead to the SynScan handset     |
| `16d0:0c77` | Altair 183C camera                   |
| `16d0:0b2a` | Altair GPCAM guide camera (`./ty guidecam`) |
| `1a86:7523` | CH340: the motor focuser             |

Name every device `lsusb` lists before doing anything; `doctor.py` does
not check the focuser, so `lsusb` is the only place it shows. Anything
else on the list is named and left alone. If what the person said
disagrees with the list ("took the focuser off" while the CH340 shows),
the list is what is plugged in: ask that one question before acting on
either (18 October 2026: the CH340 was on USB, I took "took the
autofocuser off earlier" to mean it was still off, and ran the
hand-turned aid instead of the motor).

## The camera's lead, the hub's power, and a jam

The SV241 power box is the hub since 23 November 2026 (the RSH-ST04 kept
dropping off the laptop and went back to Amazon on 1 November,
`docs/usb-hub.md`). It is attached to the top dovetail (the owner's
words, 3 December 2026). The 12 V runs (the owner, 3 December 2026):
the mount's supply (AL-1250, 12 V 5 A) up to the SV241 on the dovetail,
and from the SV241 back down to the mount, so the mount is powered
through the box. The focuser's 12 V comes from the SV241 too, on a lead
the owner made (24 November), and the camera's 12 V is on it as well (the
owner's choice, 24 November): that one supply powers the mount, the box,
the focuser and the 183M's cooler, and all of it passes the SV241. Three
leads cross the Dec axis: the supply up to the box, the 12 V back down to
the mount, and the one USB 3 lead from the box down to the laptop (taped
beside the Dec motor on 2 December). Warm the camera in software
before that supply goes off; a drop mid-night is job 7. The camera's leads, from the
23 November video tests: the 3 m lead straight into the laptop is fine;
laptop, 3 m lead, SV241, 1 m lead, camera stalls long videos ("no video
frame within 5 s", no USB error in the kernel log); laptop, 1 m, SV241,
1 m is fine. The 3 m lead is at its limit at 5 Gbps once the hub is on its
far end; a USB 3 signal booster at the hub end (the Durlo, £7.99) is the
cheap try, an active USB 3 cable the sure one. The SV241's USB ports can be
switched off and on from the laptop (24 November 2026, `docs/usb-hub.md`):
`./ty camera_test --power-cycle` cuts the 183M's for 8 s, and with it the
camera's own hub and the focuser's Nano on it; not yet with the cooler
running, so only with the camera warm (job 7: the cooler after a power
cut). A jam (no frame at all) gets software steps first, then the power
cycle, then hands: (a) a command
refused with `CAMERA_BUSY` names the process holding the camera
(`cameralock.py`); stop a stale one with a plain `kill` and wait until it is
gone; (b) a command that is retrying is recovering (`altair.py`'s `frame()`
tries again, closes and reopens, then tries twice more): let it finish; (c)
a fresh open, `./ty snap --exposure 0.01 --gain 100`; (d) only then pull the
lead and put it back. With a hub that switches each
port's power, `./ty camera_test --power-cycle` does that from the laptop,
and with `power_cycle_on_jam = true` the camera does it by itself after a
frame is lost twice; without one, the setting only says it could not
(`docs/camera-fault.md`, "The evening of 1 November 2026"). The focuser's
Nano on a laptop socket can turn the focuser inward but not lift the
drawtube outward (`docs/focuser.md`, 30 October 2026); on 1 November its
motor turned and the knob did not, so focus was by hand with the spoken aid.

**The hub dropping off every half minute or so (29 December 2026; cause not settled).** The rig was unplugged from the mains and moved, the USB
lead left in the laptop. From 11:18, when the hub went and came back, its USB 2 half dropped and returned about 3 seconds later some 20 times to
11:35, at the end every 30 to 40 seconds: mount, guide camera, wheel and focuser together. The USB 3 half, with the 183M, stayed. There had been no
such drop from 07:30 to 11:15. The box had its 12 V back by then, as the mount, powered through it, answered at 11:31. Our mount programs were not
the cause (stopped, it dropped twice more in 80 s). The owner unplugged the lead and used another port at 11:36, and it then held. That changed three
things at once, so two causes stand: the hub left in a bad state by losing its mains with the USB still in, or the lead jiggled in the move.
**If it comes back**, note whether the scope had been powered down with the USB in, then unplug the lead and put it back in the same port: a cure
there leaves both; to tell them apart, power the rig down with the USB in and nothing touched, when no one needs it, and see whether it starts.
To look: `journalctl -k | grep 'USB disconnect'`.

## Setting up

- With the 183M, `./ty bg keeper --kind service -- ./ty keeper start` at the settime
  step: the camera cools slowly (1 °C a minute) to -5 °C while the setup
  goes on, and stays open and cold until the night's end.
- A look at what the camera sees: `./ty snap --exposure 2 --gain 1500`.
- The dew shields (from Gary, 20 November 2026) go on every night at
  setup, after the lens caps come off. They are not permanent: they come
  off at the night's end so the caps can go back on (the 150P dewed over
  about 02:00-02:50 on 20 November without one).
- The motor check (`[mount] nudge_check`) has been off since 3 November
  2026.
- No streaming on test nights: `./ty testmode on --why "..."` before any
  indoor or daytime test that takes camera frames, and `off` after
  (23 November 2026: a test video put the stream on air and sent YouTube
  alerts to the owner's phone).

## Focus

- While the CH340 is plugged in, the motor does the focusing; never the
  hand-turned aid, whatever was said earlier about taking it off.
- The motor is a NEMA 17 on a BTT TMC2209 (since 18 November 2026). Since
  17-18 December 2026 the Nano runs myFocuserPro2 and Ekos focuses through
  INDI: `./ty focus --auto` hands the 183M to INDI cold (since 20
  December), Ekos focuses, the keeper takes it back, still cold. First focus: M45, 00:41 on 18 December, 14371, HFR
  2.14. Its count: increasing goes out (seen 17 December), 12,800 a turn,
  3.125 to an old half-step with the sign flipped. Our own sweeps, far
  search and backlash measurements are removed
  (`docs/development/focuser-myfp2.md`). The half-step figures below are
  the old firmware's.
- Drawtube (3 December 2026, the owner): 40 mm out when fully extended; star
  focus with the 183M train is about 10 mm out or less (the owner's estimate),
  so about 30 mm is left past star focus: a light about 18.6 m away (about
  25 mm further out at 675 mm) comes to focus near fully out.
- Fully out stop (12 December 2026, the owner confirmed the drawtube was at it):
  not recorded in the count now: the owner moved the drawtube by hand after (`./ty focuser by-hand`). Seen fully out, `at-stop COUNT` records it;
  no later move goes past 200 short of it. The stop is the reference; the
  number is only a label. How far in star focus is from it is not measured:
  somewhere between about 8,000 and 12,300 half-steps (`docs/focuser-position.md`).
- Focus for the alarm light (6 December 2026, by day, the owner's word "good
  enough for alarm search"): 8,192 half-steps out (minus) from star focus,
  -6,497 that day with star focus at +1,695; kept in `landmarks/alarm.json`
  ("focus"). The owner's eye: half a turn (2,048) is about 5 mm of drawtube.
  After the tripod moved north the roof top and vent pipe were at bearing
  about 42.5°, 15-17° up, and the alarm box itself (its LED a bright dot by
  day) at bearing 42.9°, 13.1° up, kept by `landmark.py remember alarm` at
  10:04 (the 4 December record was 64.5°, 11.6°). By day,
  `landmark.py find --exposure 0.005`; the owner watches
  `web/landmark.html` and steers.
- Far out (rings, no star measuring): Ekos 3.8's Donut Buster and Scan for
  Start Position (set by `ekos.py`, not yet tried on the sky). On 17
  December 3.6.2 could not focus from 19,947, 5,576 counts out; the owner's
  "about 5 mm too far out, move in" brought it near.
- Focus moves as the night cools: 20 November, 190 half-steps between
  18:46 and 19:58 as the focuser went from 2.1 to 0.6 °C, the stars from
  HFR 1.96 to 6-8 (taken at first for cloud). Soft stars with clear sky:
  `./ty focus --check` before blaming the sky.
- Its 12 V lead runs with slack: pulled tight on 18 November, it may have
  held the tube back in Dec.
- A collimation check saying "off" (`collimation.py`; Ekos's runs give no such line): Gary collimates it
  (`docs/collimation.md`).

## Imaging

- A picture with the 183M needs L, R, G and B of one target, about three
  hours between them: an hour or more of L and 30 to 40 minutes of each
  colour. 5 November 2026: five targets in one night gave 34 minutes of
  M33 in L and 3 to 8 minutes of the rest, and no colour.
- Stacks are made again on the desktop: `./ty restack SESSION --on desktop`.

## The night's end

- Flats with the 183M: the night's end that runs by itself at dawn starts
  the dawn sky flats after parking (cache/dawn-flats.log); never a second
  time. The owner's own `./ty schedule end` parks and warms with no flats
  (22 December 2026). Only when
  the night ended without it, or it says they could not be started:
  `./ty calibrate flat --filters B G R L --twilight` in the background.
- The night's diary entry: written from the running notes and published
  through the inbox (`~/ryanclinton.uk/POSTING.md`) at the end of every
  night, with that night's stacks, without being asked. The night's end keeps it owed (`diary-DATE` in `./ty jobs --left`)
  until its page is live (`[diary]` in config.toml).
- The dew shields come off and the lens caps go back on, after the dawn
  flats are done.
- The status page (`ty-serve`, port 8080) runs only while the kit is out: `./ty kitwatch --out` starts it and
  `--in` stops it (the owner, 25 December 2026). Indoors it is started only when they ask.
- What stays running, always: the live client (`ryanclinton-live`), the
  night-end timer (`ty-night-end.timer`) and the satellite keeper
  (`ty-satellite.timer`). The stream is not among them: it starts
  only on the owner's word that night (20 December 2026).

## Dec guiding: as of 2 December 2026 (the 20 November notes below it)

- **Dec guiding, until Gary has fixed the Dec drive (job 2)**: on the
  east side Dec does not move south at all and moving north sticks then
  jumps 20-50"; on the west side neither way moved more than about 17" for 403" of
  pulses
  (20 November, on the main camera and the guide camera:
  [dec-one-way.md](../nights/2026-11-20/dec-one-way.md); 19 November:
  [dec-slack.md](../nights/2026-11-19/dec-slack.md)). How to work with it:
  - **Superseded 2 December 2026, pending tonight's proof:** Gary has
    advised north-only Dec guiding repeatedly (the owner, 2 December: "gary
    has repeatedly advised us to run north only guiding"), and it is the
    standard answer for a mount with large Dec backlash: guide only against
    the natural drift so Dec never reverses. The lines below are from 20
    November, before the Dec service and the worm-block bolts eased on
    1 December; on 1-2 December plain `--guide` sent Dec nothing all night,
    the sky drifted south 0.026-0.056"/s (polar alignment 0.2-0.3° off;
    plate-solved, `docs/nights/2026-12-01/guiding.md`) and every guided run
    faulted after about an hour. Each run's calibration said "Dec answers
    north only" and named `--dec-one-way north`. Use `--dec-one-way north`
    where the drift is south (it was, on both sides of the meridian that
    night); see that the Dec error comes back down in the first minutes.
  - **Guide with plain `--guide`**: the kept calibration (20 November)
    says Dec answers north only, so the guider guides RA and sends Dec
    nothing. RA holds 1-2" RMS; Dec drifts 0.07-0.2"/s, so frames of
    120 s or less (round at 120 s on 19 November); re-centring between
    blocks keeps the framing.
  - **`--dec-one-way north`** guides Dec north only (held 1.4" RMS for four
    clear minutes on 20 November) but only where the natural drift is
    south (measure it: `./ty mount dectest` gives it first, or
    `./ty guidecam star`), and a 20-50" jump north takes minutes to drift
    back. East of the meridian only: on the west side Dec did not move
    either way. Not the everyday setting.
  - **`./ty mount dectest`** measures the Dec drive on the main camera:
    the drift, then 12 pulses each way with a plate solve after each
    (moves at most 2', needs a clear sky: 20 of 24 solves or more).
  - **True home set 22 November 2026** (it had been 8.0° out in Dec, 1.04°
    in RA). The findhome answers turned down before it came from about 0.3°
    of RA slack: the same places read that far apart by the way they were
    reached. findhome now reaches every place moving west, and agreed with
    itself to 0.04° over 12 places. Home by eye is only the start: the owner
    relies on the search for accuracy, so run it at setup on a clear sky
    rather than asking for the joints to be marked.
  The jobs owed are [owner-jobs.md](owner-jobs.md).
- **Wobble found 26 November 2026, by hand**: the altitude pivot's two
  side bolts (taken off to reach the latitude bolts) were loose, the head
  rocking about half a tick on the latitude dial; the bigger wobble is the
  altitude axis itself rocking left and right on that pivot.
  Neither explains Dec pulses south moving nothing; both can shift the
  polar alignment and give jumps. Polar align again once they are tight.
- **Latitude bolts**: the owner reported the rear elevation bolt replaced
  on 28 November 2026. The old rear bolt rose then jerked lower. Turning
  the rear bolt in **raises** the axis: every measured turn of the new one
  did (14 and 16 December 2026, five turns, 0.9 to 2.2° a turn), and the old
  one's half turn in on 18 November. This page said the opposite until 19
  December, from 13 October.
- **Focuser**: backlash 16 and 32 half-steps at two reversals, 48 kept
  (measured 20 November, after the owner tightened the four screws holding
  the wheel to the barrel and adjusted the tension screw; 156 on 19
  November). Focus moved about 2,200 half-steps out with that work. The
  drawtube slipped about 4 half-steps a round trip on 19 November; not
  measured since the tension screw was adjusted again.
- **Guide camera**: gain 400 (`[guider] gain`, the default since
  20 November). Dew: none seen since the dew shields were fitted on
  20 November (checked 2 December 2026). The nights of 20, 21, 22 and
  28 November and 1 December ran up to 9 h with the air within about
  1 °C of its dew point (the model's, 20-21 November), and the main
  camera's star width did not grow through any of them (20 November
  5.4 to 6.2 px over 9 h, 28 November 6.7 to 6.6). No guide-star loss
  in the notes was put down to dew; those on 1-2 December were a hung
  guider and cloud. The guide scope's heater strip is still due
  4 December. Before the shields, 19-20 November, the 150P dewed and
  the guide scope's lens misted inside: the lens unscrews from the tube in its cell
  (never take the glass out of the cell), and an hour or two warm and
  open dried it. After it is refitted the guide camera came up on USB
  only at the second plugging.
- **Collimation**: 14% of the ring's radius off centre, towards the left
  of the frame (the focus run of 20 November): for Gary.
- **Stacking**: the desktop has no Python for `restack.py --on desktop`
  yet: stack on the laptop.

## The bug hunt's ledgers

`cache/bug-ledger` is a link to `~/telescopeyoke-logs/bug-hunting`, and
`cache/bug-ledger-private` to `~/bug-ledger-private`: both private repositories,
committed and pushed after each change (`docs/agents/bug-hunting.md`).
