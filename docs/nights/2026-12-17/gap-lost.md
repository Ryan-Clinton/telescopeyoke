# 17 December 2026: the clear gap lost

The owner set up to test Ekos focusing (myFocuserPro2 through INDI) and PHD2
guiding (EQMod through INDI) in a forecast gap. He waited about two hours.
The gap arrived about 23:20 UT and was gone by about 23:38. Neither test got
a result.

## Timeline (UT)

- 21:58 Planning. Gap forecast for about 23:00. Both test sessions ready.
- 22:00-22:30 `clouds.py` named Belfast as the airport to watch (along
  the cloud band, by the wind); the owner pointed out Derry, across the band,
  was the one. Fixed by another session the same night (band edge, its own
  measured movement; Night Microphysics RGB added).
- 22:39 Kit out, rain watch, keeper cooling. Asked the owner whether the tube
  was at home although "outside and plugged in" already meant it (rule written
  into the setup docs the same night).
- 22:44 GoTo the M45 focus field through EQMod. 22:45 look: cloud.
- 22:46 skywatch started (2 s frames, main camera).
- 22:48 The owner: the drawtube looks "in the ballpark of star focus but not
  quite". The focuser was at a position that was star focus *by count* only
  (no star measurement since 16 Dec 16:43; the light-focus round trips since).
  Not checked on a star.
- 23:00-23:26 skywatch: 0 stars every minute, sky level falling 80 to 50.
- About 23:20 The gap arrives. The owner: "pretty clear up there now".
- 23:26 A 5 s look: about 15 Pleiades stars as doughnuts about 350 px across.
  The scope was far out of focus; skywatch could not count doughnuts, so the
  clear sky had read as cloud.
- 23:27 To free the 183M for Ekos's INDI driver, `./keeper.py stop`. It
  warms the sensor 3 °C a minute before closing and could not be cancelled:
  six minutes with the camera unusable, a minute after the gap arrived.
- 23:27-23:29 The focusing session proposed our old `focus.py --auto` (Ekos's
  sweep too short for that defocus); I agreed. The owner stopped it: tonight
  tested Ekos. It had not started.
- 23:31 The owner decided to bring the scope in; mount parked, kit recorded in.
- 23:34 The owner: use the gap. Home set again, rain watch restarted, GoTo
  M45, then home again so EQMod could take the mount (it starts only from
  home), then GoTo M45 through it: 23:35-23:40.
- 23:38-23:43 Ekos (1 s frames, first step +6000 counts) found 0 stars; PHD2
  (1 s, GPCAM) none at 23:42. The owner: cloud back.

## Causes

1. **Focus not known before the gap.** The focuser's position was star focus
   by count, never measured after the light-focus round trips. Nothing in
   the setup measured focus before the sky cleared; when the owner said it
   looked off, the agent answered from the counts.
2. **The sky watch read a clear, defocused sky as cloud.** It counted only
   sharp stars. The clear sky from about 23:20 (the owner's word) was not seen; how long before that it was clear is unknown.
3. **Freeing the camera warmed it.** The keeper had no way to hand the
   camera to another program except `stop`, its night's-end warm-up; the
   warm-up could not be cancelled; camera.py's own refusals said
   "./keeper.py stop first". The agent ran it without weighing what it did.
4. **The test swapped for old code.** Under time pressure the agent agreed
   to replace the Ekos test with focus.py.
5. **EQMod needs the mount at home to start.** Handing the mount to the
   guiding session after a GoTo cost a trip home and back in the gap.
6. **Ekos's far start.** From far out of focus, a first jump of +6000 counts
   with 1 s frames makes the doughnuts too big and faint to detect.

## Fixed the same night

- `keeper.py release` hands the camera over cold (no warm-up; target left in
  `cache/camera-handover.json`, which `myfp2.py serve --camera` sets in INDI);
  `keeper.py cancel` calls a warm-up off within a second; stop waits for
  the process, not a ping; camera.py's refusals point at release.
  Tests: `tests/test_camera_handover.py`.
- skywatch counts out-of-focus stars (`blurred_stars`) as a clear sky:
  tonight's 23:26 frame 5, the 22:45 cloud frame 0.
  Tests: `tests/test_skywatch_blurred.py`.
- Setup trusts the owner's "outside and plugged in" for home.
- `ekos.py focus` takes `--exposure`, `--detection`, `--step`, `--out`,
  `--travel` for a far start (the focusing session).

## Still owed

- Focus measured on a star at setup, before any wait for a gap, when the
  focuser has moved since the last star focus.
- Start the guiding server at home before the first GoTo whenever PHD2 is
  in the night's plan.
- Try `keeper.py release` and `cancel` on the real 183M (pretend camera only
  so far).
- Ekos's first frames from far defocus: 5 s, Threshold detection, a small
  first step (ready in the focusing session).
