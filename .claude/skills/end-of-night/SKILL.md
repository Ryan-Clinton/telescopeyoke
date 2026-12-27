---
name: end-of-night
description: Wrap up a night's observing. Use when the person says they are packing up, done for the night, or going to bed. Not from the time alone: at dawn the run stops itself and the night-end timer parks, takes flats and warms the camera.
compatibility: telescopeyoke on the computer at the telescope; the desktop reachable by ssh for the restack
allowed-tools: Bash(./ty onboard *) Bash(./ty session *) Bash(./ty watch-run --once) Bash(./ty status *)
---

# End of the night

What runs here depends on the rig (`./ty onboard --no-check`: a cooled
camera, filters) and on what the person has set up round it; on the
owner's rig, `docs/agents/owner-rig.md` ("The night's end") has its
services and flats.

There are two ways a night ends. **The person ends it**: the steps below, in
order. **It ends by itself at dawn**: the last section; this skill then only
tidies up, from step 4.

## When the person ends the night

Nothing else (code, the diary, site checks, a wait) comes between steps 1
to 4 (20 December 2026: a run stopped before the schedule let it slew to the
next target, and other work held up the report).

1. **Stop, warm and park, with one command, at once:**
   `./ty bg night-end -- ./ty schedule end`. It lets no further step start,
   stops the step running and the guiding, starts the camera's warm-up, then
   parks the mount. It takes no dawn flats. Say it is parking in the same
   reply.
   - Not `./ty run stop` first (the schedule would go on to the next
     target), and not `./ty mount home` alone (the camera is left cold).
   - If an observing process could not be stopped it does **not** park, as
     that process may still move the mount; it says so and tells the phone.
     Act on that first.
   - Nothing owed holds it, cold-camera work included: that stays owed for
     another night.
2. **Say when it is parked, and when the camera is warm.** The rain watch,
   the security camera's watch and the live view stay on: the kit is still
   outside. Bagged with the night over, they are stopped too (`./ty jobs --stop`):
   it is covered and nobody is waiting on it (27 December 2026: rain messages
   until 08:24 after a night called off at 02:34).
3. **When the person says it is in:** `./ty kitwatch --in`, at once. It
   records it and stops those three. Where the kit is, is the person's word
   alone (the owner, 18 December 2026): read `./ty kitwatch --status` before
   saying anything about it, and never infer it from USB, a park, the
   warm-up or the session ending.
4. **Leave nothing running for the night.** Stop your own loops and
   Monitors first (TaskStop each; a loop would start its watcher again),
   then `./ty schedule tidy`, then `./ty jobs --left`, worked through until it says nothing is left
   (its own words say how; what must wait gets a named owner). Services installed to run always stay. Then one
   reply: it is shut down, and what the night got (frames kept, total time,
   anything the patrol found). The full summary is `morning-summary`,
   tomorrow. Give no steps for the next setup: how they put the kit out is
   theirs, and anything the software must put right first goes in the jobs
   owed as yours (27 December 2026: "so basically the normal setup?").

## After that, not before

5. **Stack each session**, each as a job:
   `./ty bg restack-NAME -- ./ty restack SESSION --on HOST` (SESSION is the
   folder, `frames/OBJECT/DATE-TIME`; HOST the person's other computer).
   Where that computer cannot, leave out `--on HOST` and do it here: never
   left undone.
6. `./ty patrol --sweep`, for any field with a reference.
7. `./ty clouds --scores 1 --keep`, only when the night ended some way other
   than `./ty schedule end`, which starts it itself.
8. `programmes/pictures/aims.toml`, only when the person said something new
   about what a picture wants, in the form they said it. Commit and push it.
9. **The diary, last**, where the person keeps one (`CLAUDE.local.md` says
   where): written from the running notes and posted without being asked,
   once the night's stacks and measurements are done, so that it carries the
   results. However the night ended. Check the page is live.

## When the night ends by itself at dawn

The night-end timer parks the mount, then takes dawn sky flats, then warms
the camera: flats need the camera cold, so here the warm-up comes last. It
needs nobody.

- **When the person says when they will bring the scope in** ("alarm for
  3:30", "in before the rain"), record it as soon as they say it:
  `./ty schedule coming-in HH:MM "why"`, or `all-night` when it stays out.
  With a time recorded, the night's end takes no flats and warms the camera
  as it parks, so that it is ready when they come out.
- **Never start the flats a second time** (`cache/dawn-flats.log`). By hand
  only when the night ended without `schedule.py end`, or its message says
  they could not be started:
  `./ty bg dawn-flats -- ./ty calibrate flat --filters FILTERS --twilight`,
  with the filters the night used.
- Cloud, or dew no one has seen, is no reason to skip them: an overcast dawn
  makes good flats. The one exception is optics known to be spoiled (dew seen
  or measured: stars many times their usual size at a focus that was sharp),
  when flats would not match the frames: park and warm without them
  (`./ty schedule end`), and say why.
- Tell the person in one line, beforehand, to leave the camera, wheel and
  focus alone until the flats are done, and that packing up first loses them.
