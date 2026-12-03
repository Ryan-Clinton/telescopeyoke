# 2–3 December 2026: what went wrong

The owner set the rig up in daylight and left it to Claude for the evening.
Nothing usable was taken all night. This is drawn from the two sessions'
transcripts (`9cb8e9e2`, which ran the night, and `f814275f`, which took
over at 02:17) and their commands' output. Times are UT.

## In short

The rig and the sky together ruined the evening: the mount lost power for
85 minutes, the focuser's USB hub dropped, the guide camera saw nothing from
the start, and by 21:00 the main camera saw nothing either. After the owner
came home at 01:57 and reset the mount, the failures were Claude's: it sent
the scope at the house again and again from a skyline it never read, guessed
at causes instead of measuring, asked the owner questions the files already
answered, and let the camera's cooler cut out without a proper warm-up.

## Timeline

| Time | What happened |
|---|---|
| 14:34 | Rig plugged in. Doctor: mount, camera and imaging ready. Keeper cooled the 183M slowly to −5 °C by 14:47. |
| 17:30 | GoTo NGC 7789 worked; focus check good (HFR 1.60, usual 1.77). |
| 17:33 | `findhome` queued. |
| 17:34 | The mount's Wi-Fi adapter dropped off the network; `findhome` failed. Its own hotspot showed, then by 17:50 that went too: most likely the mount lost power. Claude offered a fix (swapping the laptop onto the mount's hotspot) that would have cut the owner off, and changed how it wrote because the owner was abroad. |
| 18:59 | The mount came back with a different position (restarted). Claude would not move it with nobody there. |
| 19:34 | 10 s frame: plenty of stars (trailed, mount not tracking). Plate solve worked. A GoTo was refused by this session's permission check. |
| 19:47–19:52 | Owner: "send it back home", then "try again". GoTo M31-P4 worked. The camera had warmed already, so it was cooled again. |
| 20:02 | M31-P4 failed: the focuser's Nano and one USB hub dropped off USB, then came back by themselves. |
| 20:10 | **Guide camera blank:** level 2 of 255. Tabby's guided attempt failed looking for a guide star. |
| 20:14–20:53 | Tabby unguided: 92 frames, round stars (FWHM ~3), but only 1 usable: the field moved between frames. Likely the mount was not tracking; not proven. |
| ~21:00–21:20 | **Main camera blank too:** M31-P6 (11 × 60 s) and P8 had no stars, evenly bright. Run stopped, mount parked, camera warmed slowly (done 21:22). |
| 01:57 | Owner home, reset the mount at home. `sethome`, then GoTo **Capella**, which was behind the house. |
| 02:00 | Blank 2 s frame. Claude blamed dew and asked the owner to check the mirrors. |
| 02:01–02:04 | Owner: "you're looking at the house." Claude stopped, sent it home (which also faces the house), then suspected an RA flip that wasn't there. |
| 02:04–02:06 | GoTo **M33** (34° west, below the 35° skyline) and **M81** (63° in the north, behind the 72–75° house), both blank. Claude called M81 "open sky". |
| 02:07 | Zenith: blank. Claude now suspected a reversed motor and proposed a direction test. |
| 02:11 | Owner: "point it the other way". Claude explained why it could not instead of doing it. |
| 02:13 | Frame taken at home (the house); Claude told the owner home "aims at Polaris, well up the sky". |
| 02:14 | Only now read `cache/horizon.json` (3 November survey, "ralphie side"): north blocked to 75°, north-west to 72°, south clear above ~38°, south-west open. `point 180 50` sent; the session said it was there. **The owner reports it never moved off home.** |
| 02:17 | Owner started a new session. |
| 02:18 | New session took a 10 s frame "due south", trusting the mount's count: it was still at home. |
| 02:20 | New session: `sethome`, `point 200 55`; the Wi-Fi link dropped during the slew, and it could not tell whether it had moved. |
| 02:22 | Owner turned the tube to the sky by hand. 10 s at gain 300: median 91, no stars, no solve. Guide camera 0.5 s: level 2.5 of 255. Both blank on a sky the owner could see stars in. |
| ~02:25–02:30 | A guide-camera frame taken while the keeper held the 183M; at 02:30 the keeper lost the sensor's temperature for 30 s, switched the cooler off and closed the camera (fail-safe, kept). No slow warm-up. The phone alert went at 02:30 (`cache/sent.jsonl`); the session that had taken over did not pass it on until asked. |
| 02:35 | Mount parked at home. |

## What failed, measured apart from guessed

**Measured**
- Mount link: lost from 17:34 to 18:59; the mount restarted (a changed
  position). The link was poor all night (pings 90–630 ms, half the readings
  failed), and dropped again during the 02:20 slew.
- Focuser Nano and a USB hub dropped off USB at 20:02.
- Guide camera blank from 20:10 onwards (level 2–2.5 of 255).
- Main camera had stars at 19:34 and 20:14–20:53, and none from about 21:00,
  including at 02:22 with the tube on clear sky.
- Keeper fault at 02:30: sensor temperature unread for 30 s, cooler off.
- Capella, M33, M81 and home were behind the house or below the skyline by
  `cache/horizon.json`, which was on disk the whole time.
- Zenith, which cannot be behind the house, was on the house too by the
  owner's word, and `point 180 50` left the tube at home while the mount
  said it was there. So after 01:57 the mount's own position was not where
  the tube was: what was commanded, what the motors reported and where the
  tube really pointed were never told apart.

**Inferred, not proven**
- Main camera blank from 21:00: dew on the optics fits (airports at their
  dew point). It had stars at 20:53, so a cap or an unseated camera would
  need someone to have touched it since; nobody had. Nobody has looked yet.
- Guide camera blank from 20:10, an hour before the main one: a different
  time, so not assumed to be the main camera's cause.
- Tabby's frames not lining up: the mount not tracking after the link
  trouble.
- The 17:34 loss: power to the mount (the hotspot vanishing).
- The 02:30 keeper fault: the guide-camera frame contending with the keeper
  for the Altair library, or a loose 12 V lead. Unproven.

## Claude's mistakes

1. **Never read the skyline before choosing targets.** `cache/horizon.json`
   was on disk; the planner uses it, the hand-typed GoTos did not. Capella,
   M33, M81 and home were all behind the house or below it.
2. **Blamed the kit for its own mistakes.** Dew, an RA flip and a reversed
   motor, each in turn, when the owner was saying "the house".
3. **Asked questions the files answered** and argued ("I can't just point it
   the other way") when the owner said where the sky was.
4. **Trusted the mount's count over the owner's eyes.** The 02:14 "south" and
   the new session's "due south" were never checked; the tube was at home.
5. **Left the camera cold** through the failed attempts, then did not pass
   on the keeper's fault, which had reached the phone, until the owner asked.
6. **Slow:** frames chained with solves in one command, and a star-finder
   that hung, while the owner waited outside.
7. **Earlier in the evening:** a fix offered without checking it would
   work (the hotspot swap), and messages shortened unasked.

## Before the next night

- Look at the guide scope's front (a cap?) and the main tube's mirrors and
  front (dew, a cap) with a torch, and check the camera is fully in the
  focuser.
- A dew strap and shield on both scopes.
- The mount's power lead and the Wi-Fi adapter: the EQDIR lead the session
  looked for at 17:56 takes the Wi-Fi out of it.
- The 12 V lead to the 183M, and the USB hub's power.
- In code, done after the night: `mount.py goto` and `point` refuse a place
  behind the skyline unless a person adds `--behind`; a GoTo refuses an
  arrival its own read-back puts more than 1° off (it would not have caught
  this night's: the counts agreed with themselves, only a plate solve or the
  owner could); a run stops after 12 frames in a row that will not line up.
  `home` is a fixed axis position, behind the house on this spot by design.
