---
name: focus
description: Check and, if needed, improve the telescope's focus, with the motor focuser where the rig has one and by hand where it does not. Use when the person says to focus, that the stars look soft or bloated, or as the focus step of nightly-setup. Measures first, says the level, and only focuses when it is worse than usual or the person asks.
compatibility: telescopeyoke at the telescope with the camera plugged in; the motor focuser (firmware/focuser) where the rig has one
allowed-tools: Bash(./ty focus --auto --dry-run) Bash(./ty focus --check) Bash(./ty mount status) Bash(./ty onboard *) Bash(./ty onboard *)
---

# Focus

**Which focuser.** `./ty onboard --no-check`, its kit line: the project's
motor focuser (`docs/focuser.md`) only where the person has said the rig
has one (`motor_focuser` true); by hand where they said so (false). A
CH340 on USB is not one by itself: it is the chip on many leads. Not
known: ask once, and on their answer `./ty onboard --confirm
motor-focuser`, `--confirm manual-focuser` or, for another kind of motor, `--confirm other-focuser` (they focus it
their own way; the hand aid below measures it), so it is not asked again. On the owner's rig,
`docs/agents/owner-rig.md` ("Focus") says which it is: read it.

**First, which focus the drawtube is at now.** After work on a light or a
scene (landmark sweeps, the LED, the alarm) the drawtube is far out of star
focus and a star field gives a blank frame. On myFocuserPro2 (since 17
December 2026) the LED and landmark routines refuse (`FOCUS_UNKNOWN`) until
they work in the controller's own counts, so a light's focus should not
arise; if the record shows one since the last star focus, say so and let
the person's word or Ekos's start scan bring it in. Never a move of your own
by an old half-step offset.

**No stars.** The cause is not known until something measures it.

1. What the focuser was last used for, and each move since: the end of
   `focus-log.jsonl` (star focus; in the camera's own folder, the owner's `183m/cache/`; the count is `indi_position`, and a
   last HFR well above the usual means focus was left soft),
   the newest `cache/dec-lash/*-sharpen.json` (a light or scene),
   `cache/focuser-position.json`, the job logs and the last night's notes. Work
   on a light since the last star focus, and no move in since, makes focus the
   leading explanation: test it first, and it is settled only when stars show.
2. Where those do not say: ask the person how far out it looks, then `./ty focus --auto` (Ekos).
3. A second part of the sky that the sky evidence or the person says is clear;
   the pointing (a plate solve, a search round the aim); the exposure, gain,
   offset and filter against the last good frames.
4. The guide camera. A frame that did not arrive is a failed measurement, not
   a dark sky; a 0.5 s frame is nearly black on a clear sky too.

On the owner's rig the caps are off unless the owner says otherwise: do not
ask (`docs/agents/cap-tally.md`).

**Measure first, always.** Focus that was not touched since it was last
set is usually still good, and a focus run drives the drawtube well out
and back: minutes of sky, and a risk of leaving it worse if stopped part
way (17 October 2026: HFR 1.86 at the start, 3.52 after a stopped run).

1. The telescope must point at a rich star field in a part of the sky the
   person said is clear. If it does not, the GoTo to one is a move, under
   nightly-setup's rule: in setting up, the field `./ty polaralign --where`
   names, so the polar check can start from the same place.
2. `./ty focus --check`: three frames, about 15 seconds; nothing turns, unless
   the focuser is still at a light's focus (above).
   The focuser's server (`./ty bg myfp2 --kind service -- ./ty myfp2 serve`) must be up first. With the sun less than about 8°
   down "doughnuts" can be dust shadows on the bright sky: look at the picture, and wait for stars before focusing.
   Tell the person the number and what it is against, in one line:
   "Focus now HFR 1.86, usual 2.38: good." A rig with no usual yet: say
   the number, and that the first good focus becomes the usual.
   **On a night of passing cloud, one soft reading is not soft focus** (the owner, 26 December 2026: last time focus was run
   through thin cloud). Check again a minute later, with a frame's star count beside each (`./ty jobs skywatch --tail 3`, or
   `./ty snap`). Few stars, or a count or HFR that changes between checks: cloud, so wait for a clearer minute and check
   again. Plenty of stars, a steady count and the same soft HFR twice: out of focus, so focus. A focus made while the count
   was falling is not trusted: check it again in clear sky.
   **Before the focuser is moved at all**, a real gap and not a fluke (the owner, 26 December 2026): the security camera
   (`./ty skycam look`: read the picture; cloud shows as blotches, and several looks averaged show more in the dark) and the
   telescope's own stars in two checks a minute apart, with the person's word where they are watching. One clear frame is not a gap.
3. **Good** (within 20% of the usual best, the same 20% a run refocuses at): say so and move on. Do not
   focus unless the person asks.
4. **Soft**, or asked: with the motor focuser, `./ty focus --auto` below; without
   one, the hand aid below.
5. Report the HFR it ends on. Well above the usual: suggest the cause in
   this order: cloud or haze (ask what the sky looks like), dew on the
   mirror, the field too sparse.
6. **Never stop a focus run part way.** If it must stop, say where the
   focuser is, measure with `--check`, and focus again.

An imaging run focuses itself again when its stars widen, the camera kept cold (`refocus.py`). Where it can't (a star watch, `--hold`,
`--no-refocus`, another camera driver) it says `focus may be going` with the figures, as an event: judge whether stopping for a
focus run is worth it (rarely in a transit, usually with hours still to image).

Ekos focuses with the camera as cold as the keeper has it. A focus made warm: once the keeper has it cold, `./ty focus --check`;
whether cold moves the best focus has not been measured, so keep the two figures.

Focus comes before anything that plate-solves.

## With the motor focuser: `./ty focus --auto` (Ekos)

`./ty focus --auto` is Ekos's autofocus (`ekos.py`), since 18 December
2026; our own focusing engines are gone, and no new focusing, star-finding
or curve code is written. It hands the main camera to INDI cold, at the
keeper's own target (no warm-up; with a driver other than KStars's newer one
the keeper warms it first, about half an hour in all), Ekos sweeps from
wherever the focuser is (2 s frames, 4 steps out; 60 counts a step when the last check read under HFR 3, else 100; `--step N` to choose), and
the camera goes back to the keeper. The focuser's server must be running first
(below). A run Ekos does not verify (its final
HFR measured where it ended) is refused as FOCUS_UNKNOWN, and no frames
are taken at that focus. The focuser is myFocuserPro2 on INDI (port 7625,
`./ty bg myfp2 --kind service -- ./ty myfp2 serve`).

- Ekos runs from KDE's KStars 3.8.6 Flatpak: Donut Buster, and Scan for
  Start Position after a failed run. Neither found focus from about 2,090 counts out (20 December 2026), so start near it. HFR -1, or
  figures that jump about with no curve: measure the width of a star's ring at two places some hundreds of counts apart; the smaller
  is the nearer, and the width falls evenly to focus. That night 135 px at 14371 and 171 px at 14971 pointed to about 12120; focus was 12283. 3.6.2
  (`[focuser] ekos = "system"`) needs focus near to begin with: far out it
  sees doughnuts it cannot measure, or noise it takes for stars. The person's word on how
  far out it is beats the HFR: on 18 December "about 5 mm too far out, go
  in" (6,400 counts) was what made it work.
- Run it as a job (`./ty bg focus -- ./ty focus --auto`); it reports
  Ekos's own lines and each `HFR h at count`. Say only a fault, or the
  end: where it focused and the HFR.
- Asked for progress: `./ty jobs focus --tail 5`, one line.

While the motor focuser is plugged in, never ask for a hand on the knob.

## Without one: by hand

**The spoken hand-focus aid (`./ty focus` with no option) only with the
person at the knob, and only after asking them.** On a rig whose motor
focuser is confirmed (`ty onboard`), plain `./ty focus` refuses and names
`--auto`; the aid there is `./ty focus --hand`. Before it: `./ty focus
--check` in the filter in use, say the number against the usual, and if
it is soft or sees no stars, ask whether it is cloud. Run the aid only
when they say the sky is clear there and they are at the telescope to
turn the knob; with nobody there, or cloud, it measures nothing. A focus
left untouched does not go soft in minutes: cloud does. Judge from the
readings once they read steady, never from the first few.
15 November 2026: the aid was started unasked while cloud was passing; it
read "no star in view", then HFR 1.5 with nobody touching the knob. The
person: "if im not there to tell you if its cloud or not there is no
point in running it".

`./ty focus --field` (the aid with tones, after a GoTo to a bright star)
only when they ask for it.
