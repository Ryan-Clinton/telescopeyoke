---
name: focus
description: Check and, if needed, improve the telescope's focus, with the motor focuser where the rig has one and by hand where it does not. Use when the person says to focus, that the stars look soft or bloated, or as the focus step of nightly-setup. Measures first, says the level, and only focuses when it is worse than usual or the person asks.
compatibility: telescopeyoke at the telescope with the camera plugged in; the motor focuser (firmware/focuser) where the rig has one
allowed-tools: Bash(./focus.py --auto --dry-run) Bash(./focus.py --check) Bash(./ty mount status) Bash(./ty onboard *) Bash(./onboard.py *)
---

# Focus

**Which focuser.** `./ty onboard --no-check`, its kit line: the project's
motor focuser (`docs/focuser.md`) only where the person has said the rig
has one (`motor_focuser` true); by hand where they said so (false). A
CH340 on USB is not one by itself: it is the chip on many leads. Not
known: ask once, and on their answer `./ty onboard --confirm
motor-focuser` or `--confirm manual-focuser`, so it is not asked again. On the owner's rig,
`docs/agents/owner-rig.md` ("Focus") says which it is: read it.

**First, which focus the drawtube is at now.** After work on a light or a
scene (landmark sweeps, the LED, the alarm) it is about 8,000 half-steps out
of star focus and a star field gives a blank frame. `./focus.py --check` and
`--auto` see to this themselves: when the focuser is still where that work
left it, with no star focus since, they say so and move it in by the measured
offset before measuring. So run `--check`, and read its first lines.

- **It says it moved:** go on from its reading. Never add a move of your own.
- **It did not move, and stars measure:** the drawtube is near star focus.
- **It did not move, and no stars:** "No stars" below.

Never order the 8,192 by hand because the last session used a light: a setup
restarted after the move in, or an autofocus stopped part way, would get it
twice. The other way is in code too: every `landmark.py` command that takes a
picture of a light (`acquire`, `scan`, `find`, `oneway`, ...) first moves out
by the same offset from star focus, and refuses (`FOCUS_UNKNOWN`) when the
focuser is at neither focus (17 December 2026). The focuser's count is steps ordered, not a place: it has no encoder
and loses steps, so an old star count is not star focus, and neither is the
last count recorded.

**No stars.** The cause is not known until something measures it.

1. What the focuser was last used for, and each move since: the end of
   `focus-log.jsonl` (star focus; under `cache/`, or the camera's own folder's),
   the newest `cache/dec-lash/*-sharpen.json` (a light or scene),
   `cache/focuser-position.json`, the job logs and the last night's notes. Work
   on a light since the last star focus, and no move in since, makes focus the
   leading explanation: test it first, and it is settled only when stars show.
2. Where those do not say: `./focus.py --auto`, whose far search is bounded.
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
   nightly-setup's rule: in setting up, the field `./polaralign.py --where`
   names, so the polar check can start from the same place.
2. `./focus.py --check`: three frames, about 15 seconds; nothing turns, unless
   the focuser is still at a light's focus (above).
   Tell the person the number and what it is against, in one line:
   "Focus now HFR 1.86, usual 2.38: good." A rig with no usual yet: say
   the number, and that the first good focus becomes the usual.
3. **Good** (within 10% of the usual best): say so and move on. Do not
   focus unless the person asks.
4. **Soft**, or asked: with the motor focuser, `./focus.py --auto` below; without
   one, the hand aid below.
5. Report the HFR it ends on. Well above the usual: suggest the cause in
   this order: cloud or haze (ask what the sky looks like), dew on the
   mirror, the field too sparse.
6. **Never stop a focus run part way.** If it must stop, say where the
   focuser is, measure with `--check`, and focus again.

An imaging run may focus itself between frames (`refocus.py`,
`docs/focus.md`): its log says `focusing again`, then `focus:` with the
result. Do not start another focus over it.

Focus comes before anything that plate-solves.

## With the motor focuser: `./focus.py --auto`

`./focus.py --auto --dry-run` first, then `./focus.py --auto` from
wherever the focuser is: no move beforehand, nothing set out of focus.
The NEMA 17 moves the drawtube either way (18 November 2026). With no
star measuring it runs the far search itself (`--find`: a thirty-second
of a turn a step, half a turn each way and on while the rings keep
shrinking, to the smallest rings, stopping
if the star leaves the frame). Far out, 64 half-steps at a time the way
the stars shrink; near focus, seven places 32 half-steps apart measured
moving inward and a curve fitted through them; then to its focus. Every
place it measures, and the end, is arrived at moving inward with the
gears' slack taken up (`--measure-backlash` measures it; 32 until then). **Never `--motor` or `--measure-step`**
(the guard refuses them): on 23 October 2026 two
sweeps on the old motor, each stopped part way, left the drawtube about
an inch out. The person's word on how far out it is beats the HFR: HFR
13 can be a few tens of microns. Stars that vanish during a run: first
whether the star is still in the frame (a GoTo off by up to a degree
without a star alignment, or drift on a rough polar alignment: 18 November
2026), then the focuser, and cloud last.

- It says where the curve put focus and the HFR it ended on: report those.
- It checks the collimation on its first doughnuts: say that line once,
  and if it says "off", that the mirrors want collimating
  (`docs/collimation.md`).
- Run it as a job (`./ty bg focus -- ./focus.py --auto`); `./ty jobs
  --watch` says when it ends or stalls. Say nothing per reading: say only
  a fault, or the end.
- Asked for progress: `./ty jobs focus --tail 5`, and answer in one line,
  "coming in, +480, HFR 6.1, best 6.1, aim 2.3, 4 min in". Every line
  starts with its time; a frame late by 15 s says "no picture from the
  camera ... still waiting". A run that ends "the camera sent no picture
  ... it has hung" says where the focuser was left: `./camera_setup.py`,
  then `--check`. Never answer with guesses about buffering.

While the motor focuser is plugged in, never ask for a hand on the knob.

## Without one: by hand

**The spoken hand-focus aid (`./focus.py` with no option) only with the
person at the knob, and only after asking them.** On a rig whose motor
focuser is confirmed (`ty onboard`), plain `./focus.py` refuses and names
`--auto`; the aid there is `./focus.py --hand`. Before it: `./focus.py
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

`./focus.py --field` (the aid with tones, after a GoTo to a bright star)
only when they ask for it.
