---
name: nightly-setup
description: The whole observing night, from the first talk about it: use at once when the person asks how tonight is looking, what is worth imaging, what is left to image, says what they want tonight ("some Ha tonight"), is going out, is at the telescope, says the scope is out and ready, or asks to start imaging. Planning first (indoors, nothing moved, no rain watch); then, once they say the kit is outside, its rain watch, the setup, the schedule and a readiness report. discovery-night, imaging-run, focus and polar-align are its steps, not replacements. Not for darks, bias or mount work indoors, nor for a remark or question about the weather alone ("patchy cloud moving in tonight"): answer that from the sky summary that came with the message, plus at most one quick check.
compatibility: the telescopeyoke checkout on the computer at the telescope, with the mount's handset lead (or its SynScan Wi-Fi adapter on the router) and the camera plugged in; Ubuntu or Windows
allowed-tools: Bash(./ty doctor --offline) Bash(./ty mount status) Bash(./ty capabilities *) Bash(lsusb) Bash(./ty newhardware) Bash(./ty onboard *) Bash(./ty onboard *)
---

# Nightly setup

**What this rig has** decides the steps: `./ty onboard --no-check`
gives its kit (the camera, cooled or not, mono or colour, a filter wheel
or not, a motor focuser or not) and anything of its first setup still to
do (with the first moves not yet watched, offer the `first-night` skill's
first moves). On the owner's rig, `docs/agents/owner-rig.md`
has its devices and figures: read it.

The person is outside in the cold with their hands on the mount. The
routine is `docs/agents/setup-routine.md`: read it now if it is not
already in this session, and follow it in order, skipping a step the
rig's state shows is done tonight (say which, and why) or one the person
says to skip.

## The weather alone is not this skill

A remark or question about the weather, with the kit not out, is answered
straight away from the sky summary that came with the message, plus at most
one quick check: no plan, no briefing. `./ty clouds --approach` and
`./ty outlook` took about two minutes together on 26 December 2026: when an
answer needs them, give what is already there first and say they take that
long, or run them as a job (`./ty bg`).
A sky report from the telescope is different: it is the go for the routine
step that fits it.

## Two stages: planning, then outside

**Planning** (indoors, from the first talk of the night). Asked how tonight
looks: gather the facts (`./ty plan --json`), weigh them (discovery first on
the owner's rig, the `discovery-night` skill for its targets), write the
evening's briefing and publish it (`./ty plan --brief FILE`) **before
replying**: `docs/night-planner.md` says what goes in it. It plans by the
Moon and the targets; the weather is a separate conversation, had when they ask. The reply is the
recommendation in a few lines and the page's address. Then talk it over; a
change of mind is a new briefing, published before the reply that gives it.
The same in any later session that talks over targets, priorities or times:
the page is the plan, never the conversation alone. What the two of you agree, fallbacks
included, is the night's objective (`./ty jobs --objective`), and the
schedule is made from it. Nothing moves,
nothing is recorded outside, no rain watch. After a summary or a new
session: `./ty readiness` and `./ty jobs` say which stage the night is at;
go on from there, never from memory.

**Outside** begins only when the person says the kit is out ("scope's out
and ready", "I'm at the telescope", a sky report from outside). Then, and
not before:

## First outside, before any other step: the rain watch

Record the kit outside, then start
the rain watch that wakes the person and confirm it runs, before settime:
`./ty kitwatch --out`, `./ty stream conversation this` (this session's talk is
the stream's tonight, where the owner has that on; a session that takes the
night over runs it too, and one doing development never does), then
`./ty bg rainwatch --kind service -- ./ty rain --watch --every 5 --until in --wake`
(with `--flash ROOM`, the room in `[alerts] call_room`; never a child's room),
then `./ty jobs rainwatch --tail 2`. Where the security camera is calibrated
(`calibration/skycam.json`), its cloud map too, through the night:
`./ty bg skycam --kind service -- ./ty skycam watch`. The rain watch stays through imaging, LED work,
waiting, parking and the night's end, until the kit is recorded in
(`./ty kitwatch --in` on the person's word, and only that). `schedule.py`'s guard (every 10 minutes) starts one if it
is missing while the kit is recorded out, and tells the phone: the backstop,
not the plan. Darks and mount work indoors are not this skill: no record, no
watch. The person sets up their own kit: never ask or remind them about home,
power, leads, caps, counterweights, balance, dew shields or the washers. What
does not match is yours to put right (the `troubleshoot` skill, "When the
software and the kit disagree"). 17 December 2026: no watch ran all night; neither
this skill nor setup-routine.md said to start one.

## How to talk to them

- One short line at a time, only what needs their hands or their eyes.
- **They say it is raining, the kit outside**: the emergency park and the camera's warm-up start by themselves (the hook;
  `./ty emergency-park` if it did not say so). Reply in one line: parked, warming, when it is safe to unplug (the owner, 28 December 2026).
- Rain on the radar or in a forecast is warned of, once and plainly, and never a reason to park, home or stop a run: a parked telescope gets just as
  wet. What to do about it is theirs (the owner, 26 December 2026).
- Never hand them a command to type: run it yourself.
- Never ask what they have already said. Reread before asking.
- Once they have said to set up, keep going: a job for their hands is
  said while the next step runs, and holds up only a step that cannot
  run without it.
- No warnings about cables, standing clear or the tube swinging.

## Taking over from daytime work

Another session's work by day (a skyline survey, landmark sweeps, the LED)
leaves the kit outside, cold and watched, but not set up: where the tube
points, the focuser, polar and home are all unknown. Start from step 1 with
`./ty readiness`, never from the records that the kit is out. The schedule
holds every science step until `./ty readiness`'s setup lines are ok
(21 December 2026: a sky watch sat 20 minutes on the house, then a run began
with no polar check or home).

## Before each step

1. Look first: `./ty newhardware` (or `lsusb` on Ubuntu), `./ty doctor
   --offline` and `./ty mount status` (read only; with `[mount] link =
   "indi"`, no mount status until EQMod is serving, step 1). Name every device on
   the list before doing anything, as this rig's devices are known (the
   owner's: `docs/agents/owner-rig.md`); anything else is named and left
   alone. If what the person said disagrees with the list, the list is
   what is plugged in: look again a minute later before saying anything, as
   a first look can be too early (1 December 2026).
   Never start a command for a device not on the list, or leave out one
   that is on it.
2. Dry-run what the step will do (`--dry-run`); anything that fails, fails
   now, indoors in your words, not with them waiting.
3. To see what the camera sees, `./ty snap --exposure 2` (the owner's
   rig: the gain in `docs/agents/owner-rig.md`): one frame, on the status
   page. Never `shoot.py` for a look: it starts an
   imaging run, which makes a stack and a session that then show on the
   page as work done (18 October 2026: three looks at Deneb).

## When a step moves something

A move runs at once, with no approval asked: what they ask for ("swing to
Vega"), the routine step their sky report fits, and every slew of the plan.
Dry-run it, then send it at once if the dry run passes. A suggestion for a
rig nobody has watched move yet: offer to say each move first, until they
have seen it turn the right way and stop. The safety hooks refuse what no one may do; the
project's commands refuse what is unsafe.

## The steps, in short

Steps 1 to 5 are one command since 30 December 2026: `./ty bg nightsetup -- ./ty nightsetup`, once the rain watch runs. It has only run on
the pretend telescope: on its first real nights, follow its log, and when it stops with a reason, go on from that step below. The rest
(cameras looked at, darks, the schedule, the stream) is still yours.

1. With `[mount] link = "indi"` (PHD2 guides through it; the owner's rig every night), first of all, the mount
   switched on at home: `./ty bg eqmod --kind service -- ./ty indimount serve`,
   (`--at-home` too when the tube was put home by hand with the mount left on: their "outside and plugged in" is the word for it),
   then `./ty jobs eqmod --tail 5` until it says set up from home. EQMod has the
   EQDIR lead from then on; no `sethome` or `directions` on this link. Then
   `./ty mount settime`, as on any link: once the handset is at its main menu, or, with
   `[mount] link = "wifi"`, once `./ty mount status` reads the adapter on
   the router (no screens, and the same on an EQDIR lead; switched on at home; `sethome` and `directions`
   as `docs/agents/setup-routine.md` step 1 says; on the owner's rig
   "outside and plugged in" includes home, so a missing home is
   `sethome` at once, never a question), and where
   the kit says `keeper` (a cooled camera keeper.py can hold),
   `./ty bg keeper --kind service -- ./ty keeper start` at the same time: the camera
   cools slowly while the rest of the setup goes on, and stays open and
   cold for every step until the night's end. Ekos's focus takes it cold and
   gives it back. Then the focuser's INDI server
   (`./ty bg myfp2 --kind service -- ./ty myfp2 serve`) where Ekos focuses, and
   the guide camera and wheel seen, as the routine's step 1 lists, each with
   its one owner. Say it is cooling only once
   `./ty keeper status` says so. A cooled camera without `keeper`: its own
   software cools it, if at all; say so. Not cooled: no keeper.
2. Both cameras first, fresh pictures, before anything that needs the sky
   (21 December 2026: the security camera looked at the ground all evening
   while polar failed to cloud nobody looked at). The security camera:
   `./ty skycam look` (a plain picture when it is not calibrated: judge the
   cloud and gaps by eye; never "unusable" for want of calibration), and
   say whether it shows sky. The main camera: `./ty mount status` for where
   the tube points (open sky, not home or the house) and `./ty snap
   --exposure 2` for its stars. Any disagreement between them is settled
   before a measurement. When a measurement fails, look with both before
   trying it again.
   Where the sky is clear: check the satellite, airports and radar too
   (`./ty clouds --approach`, `./ty rain`), say what they show, and ask
   the person only what they leave open; choose every star from that.
3. Only if the settime dry run says the motor check is on (`[mount]
   nudge_check`, off since 3 Nov 2026): `./ty mount nudge`, and ask whether
   they saw it tip and come back. If the screen says it moved and they say
   it did not, the motors stalled: power-cycle and back to 1. Off: straight
   to focus.
4. Focus: the `focus` skill, by motor or by hand as the rig has. First which focus the
   drawtube is at now: `./ty focus --check` (15 seconds) brings it in by
   itself when it is still where work on a light left it. Never order that
   move by hand, nor again after a restart. Then say the level; focus if it is
   soft or the person asks. No stars: the skill's "No stars", before any
   question to the person.
5. Polar alignment, every deployment (the tripod was carried out): the
   `polar-align` skill (Ekos's, where our own KStars is installed). Then true home: `./ty mount findhome`, and
   `./ty mount truehome` when it is out by more than 0.3°
   (`docs/agents/setup-routine.md` 5b). Polar first, home second.
6. Darks for tonight: `./ty readiness`'s calibration line says whether
   darks exist at tonight's gain; none, and the night's end or the next
   cloudy spell takes them (`./ty calibrate dark`), said now, not found at
   stacking.
7. The night's whole plan into the schedule, as agreed before
   they went out: every block added (`./ty schedule add`; `fill`
   fills one gap, not the night), then `./ty schedule` (no action: the plan) read back to
   check it, then `./ty schedule run` as a job: the `imaging-run` skill for
   one target, `discovery-night` for a patrol.
8. The stream goes on air only when the owner says so that night ("fire up the
   streams"); never start it by yourself, and the kit going out is not their word
   (20 December 2026: it went live at setup unasked). On their word:
   `./ty bg stream --kind service -- ./ty stream watch --tonight`. It ends by itself
   at the night's end; `./ty jobs --stop stream`, then `./ty stream youtube-end`, take it off sooner.

Finished when `./ty readiness` says ready to leave (kit recorded out, rain
watch, camera kept cold, schedule running, a frame in the last 15 min), or
they stop. Tell them its NOT lines, never "all good" without it.
