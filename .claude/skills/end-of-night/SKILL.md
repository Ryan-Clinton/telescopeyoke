---
name: end-of-night
description: Wrap up a night's observing. Use when the person says they are packing up, done for the night, or going to bed. One command does all of it in any state, `./ty schedule end`. Not from the time alone: at dawn the night-end timer runs it.
compatibility: telescopeyoke on the computer at the telescope; the desktop reachable by ssh for the restack
allowed-tools: Bash(./ty onboard *) Bash(./ty session *) Bash(./ty watch-run --once) Bash(./ty status *)
---

# End of the night

What runs here depends on the rig (`./ty onboard --no-check`: a cooled
camera, filters) and on what the person has set up round it; on the
owner's rig, `docs/agents/owner-rig.md` ("The night's end") has its
services and flats.

**The night's end is one command, `./ty schedule end`, and it does all of it**
(the owner, 27 December 2026: "the night end should be as automatic as the
night start routine"). This page describes it; nothing here is a list to
remember. It works whatever state the kit is in: out, bagged, in, unplugged.

## When the person ends the night

However they put it ("nah leave it", "that's us done"), run
`./ty bg night-end -- ./ty schedule end` at once, before any reply or other
work. Not `./ty run stop` first (the schedule would go on to the next target),
and not `./ty mount home` alone (the camera is left cold). Nothing owed holds it.

What it does, in order:

1. No further step starts; the step running and the guiding are stopped.
2. The camera's warm-up starts, where a camera is kept cold.
3. The mount parks, where it is connected and the kit is not in. If an
   observing process could not be stopped it does **not** park, as that
   process may still move the mount; it says so and tells the phone: act on
   that first.
4. The night's watches stop. With the kit out, the rain watch, the security
   camera's watch and the live view stay until it is in; bagged or in, those
   stop too, with the mount's and focuser's servers and the stream.
5. What follows is queued, each behind the last (`./ty nightafter` shows it):
   the pictures, a stack of each session on the other computer (here when that
   cannot be reached), `patrol.py --sweep`, the cloud scores, the backup, and
   the diary entry, owed until its page is live.
6. The person's phone is told what the night got and where the scope is.

Dawn flats are taken only when the night ends by itself with the kit out.

It also runs without anyone saying so: the guard (every 10 minutes) ends a
night in the morning, and finishes any night recorded as ended whose
follow-on work was not queued; `./ty kitwatch --in` ends one nobody has ended.

## What is left for the agent

- Say when it is parked, when the camera is warm, and what the night got, in
  one reply. The full summary is `morning-summary`. Give no steps for the next
  setup: how they put the kit out is theirs, and anything the software must
  put right first goes in the jobs owed as yours.
- **When they say it is in:** `./ty kitwatch --in`, at once. Where the kit is,
  is the person's word alone (18 December 2026): never inferred from USB, a
  park, the warm-up or the session ending.
- Stop your own loops and Monitors (TaskStop each), and work through
  `./ty jobs --left`. The night's jobs stay on it until they are done.
- **The diary**, when `night-diary-ready` ends: look at the stacks, write the
  entry from the running notes (`CLAUDE.local.md` says where) and post it
  without being asked. `diary-DATE` closes by itself once the page is live.
- `programmes/pictures/aims.toml`, only when the person said something new
  about what a picture wants, in the form they said it. Commit and push it. (Someone else's rig has its own,
  `pictures.toml` beside its settings, never committed.)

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
