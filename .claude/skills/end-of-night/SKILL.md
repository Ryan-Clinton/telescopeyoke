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

On the person's word, `./ty schedule end` parks and warms the camera at
once, with no dawn flats (22 December 2026). When the run has ended at dawn
with nobody saying so: `schedule.py`'s night-end timer parks, takes flats and warms
the camera by itself; this skill tidies up after either.

**The order, on the person's word to end the night** (20 December 2026: a
run stopped before the schedule let it slew to the next target, and code,
the diary and site checks held up the report). Nothing else (code, the
diary, site checks, a wait) comes between these steps:

1. `./ty bg night-end -- ./ty schedule end` at once, first: it stops the
   schedule and the step running now, so no further target starts, then
   parks and warms the camera. Not `./ty run stop` first. Say it is
   parking in the same reply.
2. Tell the person when it is parked and when the warm-up is done (the
   phone says "ready to bring in" by itself where the kit is recorded
   out). The rain watch stays.
3. On their word that it is in: `./ty kitwatch --in` (it stops the rain
   watch, the security camera's watch and the live view), then anything
   else of the night still running, then at once one reply:
   it is shut down, and what the night got.
4. After that, not before: the rest of this page (stacking, scores, the
   diary).

1b. Leave nothing running for the night: stop my own background loops
   and Monitors first (TaskStop each; a loop would start its watcher
   again), then `./ty schedule tidy` (the guider by its stop order, then
   the sky, rain and run watches and the mount probe). The camera keeper
   of a cooled camera is let go by the warm-up (`./ty keeper stop`, or
   `schedule.py end`). Services the person installed to run always (the
   owner's are in `docs/agents/owner-rig.md`) stay.
1a. While the camera is still cold, before anything warms it: `./ty jobs` lists what is owed that needs it cold. Run it now
   (`./ty jobs --start-owed NAME`) where the person is not waiting to bring the kit in.
2. `./ty schedule end` (above) parks and warms the camera, with no dawn
   flats: the person ended the night (22 December 2026). Not `./ty mount home`
   alone: the camera is then left cold. The one exception is a night whose optics are known
   to be spoiled (dew seen or measured: stars many times their usual size
   at a focus that was sharp), when flats would not match the frames: then
   `./ty mount home` and `./ty keeper stop`, and say why.
2a. When the person says the kit is in, `./ty kitwatch --in` at once: it records it and stops what was kept for the kit outside (the rain watch, the security camera's watch, the live view). Until then the kit is out, parked, warmed or unplugged alike, and those stay: the night's end leaves them running.
2b. Where the kit is is the person's word alone, as `./ty kitwatch --status`
   says: read it before saying anything about the kit being outside, and
   never infer it from USB or the night's end (the owner, 18 December 2026: only their word changes where the kit is; nothing read from USB, a park, the warm-up or the session ending).
3. Where the person stacks on another computer (the owner: the desktop),
   `./ty restack SESSION --on HOST` for each session tonight (SESSION is
   the folder, `frames/OBJECT/DATE-TIME`), and where the other computer
   cannot (unreachable, or no Python with astropy there), `./ty restack
   SESSION` here instead, never left undone (20 November 2026: the desktop
   had no Python, nothing was stacked until the person asked), each as a
   job (`./ty bg restack-NAME -- ./ty restack SESSION --on HOST`).
4. `./ty patrol --sweep` for any field with a reference.
4b. `./ty clouds --scores 1 --keep`: the night's cloud and rain forecasts
   against what was seen, kept dated in cache/sky_scores/ with the scoring
   code's commit. The schedule's night end starts it as it warms the camera;
   run it by hand only when the night ended some other way.
5. One line on what the night got: frames kept, total time, and anything
   the patrol found. The full summary is `morning-summary`, tomorrow.
6. Flats for a camera with matched calibration (the owner's 183M):
   whenever the person says during the night when they will bring the
   scope in ("alarm for 3:30", "in before the rain"), record it at once:
   `./ty schedule coming-in HH:MM "why"`; if they say it stays out all
   night, `./ty schedule coming-in all-night`. With a time recorded,
   the night's end takes no flats and warms the camera as soon as it
   parks, so it is ready when they come out (29 November 2026: flats
   queued for 07:00 held the warm-up while they waited at 03:30, rain due
   05:00). With nothing said, or all-night, the night's end that runs by
   itself at dawn (not the person's `schedule end`) starts the dawn sky flats after parking
   (cache/dawn-flats.log): never start them a second time. Only when the
   night was ended without `schedule.py end`, or its message says the flats
   could not be started, start them by hand:
   `./ty bg dawn-flats -- ./ty calibrate flat --filters FILTERS --twilight`,
   with the filters the night used. Never skip them for dew no one has seen or cloud: an
   overcast dawn makes good flats. Tell the person in one line to leave the
   camera, wheel and focus alone until they are done, and if they pack up
   first, the flats are lost: say so before, not after.
6b. `programmes/pictures/aims.toml`: only when the person says something new
   about what a picture wants, in the form they said it. The minutes are
   counted from the frames; nothing is typed. Commit and push it.
7. The diary, where the person keeps one (`CLAUDE.local.md` says where):
   write the night's titled entry from its running notes and post it,
   without being asked, once the night's stacks and measurements are done,
   so it carries the results (20 December 2026: posted the minute the kit
   came in, with half the results missing). Do it however the night ended,
   and check the page is live. On the owner's rig the notes are
   `~/ryanclinton.uk/notes/DATE.md` and posting is
   `~/ryanclinton.uk/POSTING.md`.
