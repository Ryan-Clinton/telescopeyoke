# Handover, 5 December 2026, 19:45 UT

From session dcb1f069 (laptop) to the fresh session taking the night.

## Taking over (the new session, in order)

1. Read AGENTS.md, `docs/ai-operated-night.md` and this file.
2. `./ty jobs --adopt dcb1f069`: this session then answers for the
   running schedule, its steps, the run watch and their events. Then
   arm `./ty jobs --wait-event` in the background, as every turn.
3. `./ty jobs --busy-until done "the owner: run the night to dawn"`.
4. Tell the old session it is done:
   `~/.claude/projects/common/claude-link send laptop dcb1f069 "taken over"`.
   It then decides nothing more.
5. Do not restart the runner, the keeper, the stream or the watch: all
   run on the newest code except where said below.

## The night's aims (the owner's)

Robotic: the agent decides, Python executes, nobody needs to be outside.
Discovery first: Tabby's star (done), M31 and M33 nova patrols, the M31
panels, then pictures; dawn flats at the end (the camera was unscrewed a
little and refitted: new 183M flats are owed).

## State at 19:45

- Schedule runner: job 20261205-192356-schedule-1c9ae7 (new code).
- Running: M31 novae (again), 44 frames of 60 s, guided, until 20:41;
  its earlier session is restacked with it when it ends.
- Queued: M33 novae (90 min; 78 was too few for one 80-min panel and it
  was skipped), M31 panels, Flaming Star OIII, Monkey Head Ha, NGC 2403
  Ha (behind the skyline at 05:30), SN 2026sqf, night's end (park,
  flats, warm). Patrols need more minutes than a panel's cost
  ("a panel takes about N"), or they are skipped.
- Done: Tabby 11.805 ± 0.008 (normal); Tabby reference v1 made from it
  (50% at G 15.45). M31-P4 second look, 34 frames, search in the
  background.
- Config: `[plan] goals = true, windows = true, dispatch = false`.

## Hardware

- Mount on the handset lead (`link = "handset"`); the Wi-Fi adapter
  fell back to its own hotspot. settime done at 19:06.
- Polar error 0.62° by findhome (legs marked). Home out +7.2° RA,
  +1.5° Dec: GoTos are plate-solved and re-centred; truehome needs the
  handset restarted at the true home (owner's hands).
- Dec backlash, full test 19:29: north 169" slack then full; on
  reversal only 137" of 672" arrived, still taking up: at least ~530".
  North-only guiding, chosen by the guider.
- Camera 183M at -5 °C held by the keeper; focus HFR 1.63 at 17:24.
- Sky at 19:40: clear here by the airports; cloud on the satellite to
  the north-west, clearer sky due about 23:00.

## Code changed tonight, not yet run on the sky

RA-only polar steps; stop over any link; findhome on measured places;
next/defer stopping a patrol's later panels; extensions refused past a
fixed-start step; orders from before a run thrown away. The running
patrol started before the last three.

## Open findings

TY-AUT-33 (a resumed patrol starts its whole command, not the frames
still owed) and TY-AUT-34 (completion by minimum useful, not the
desired objective) are open. PA-09 rounding is done.
