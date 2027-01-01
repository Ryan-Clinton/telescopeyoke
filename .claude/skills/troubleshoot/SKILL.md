---
name: troubleshoot
description: Find out what is wrong with the telescope, mount, camera or plate solving. Use when the person says it is not moving, moved wrongly, the camera has gone, a plate solve failed, the stars have dimmed, a target or light has gone from the picture, a test's measurements stopped making sense, or before asking the person to go out to the telescope.
compatibility: telescopeyoke on the computer at the telescope
allowed-tools: Bash(./ty diagnose *) Bash(./ty diagnose) Bash(./ty diagnose *) Bash(./ty newhardware) Bash(./ty doctor --offline) Bash(./ty mount status) Bash(./ty status *) Bash(./ty session *) Bash(lsusb) Bash(./ty watch-run --once) Bash(./ty clouds) Bash(./ty clouds *)
---

# Troubleshoot

The causes below were met at the owner's rig, and most are any SynScan
rig's; what this rig has is in `./ty onboard --no-check` and
`./ty newhardware`, and the owner's devices in `docs/agents/owner-rig.md`.

First, every time: `./ty diagnose WORDS` (WORDS: the symptom, e.g. `led
dew lost`), about 6 s: USB, the mount, the focuser, the jobs and both
cameras together (a camera a job holds gives its newest saved frame), its
leads, the security camera's picture (open the file: it is a look at the kit
without a trip), the cooler's last figures, and the past trips out that share the words. Then
`./ty doctor --offline` and `./ty status` for more.

**Sending the person out to the telescope** is the last step, never the
first, and one trip: before they go, everything they are to do, look at
or listen for, and whether to stay out while a check runs, said in one
message, from what the device is (an enclosed wheel is not turned by
hand). A software check that takes minutes beats a trip out. Before asking: `./ty diagnose` has run, its leads and the run's
kept frames have been looked at, and the trip is kept:
`./ty diagnose trip "what they are asked to check" --checked "what the
diagnosis and frames showed, and why software cannot settle it"`. When
they say what they found, at once and without being asked:
`./ty diagnose found N "what they found" --cause "..." --helped yes|no
--avoidable yes|no --lesson "..."`, kept even when it shows the guess was
wrong. A lesson software could have caught becomes a check in
`diagnose.py`'s leads (or in the command that missed it). An urgent danger
(rain on the kit, a collision, a burning smell) is said at once, before
any of this, but rain on the kit only while `./ty kitwatch --status` says it is out (the
person's word; USB says nothing about where it is). Never say it is uncovered when nobody has said so (8 December 2026,
trip 2: "still outside, uncovered" said for 20 minutes after it was in). Then go
through the causes these have had before, in order, and say the first one
the checks point to.

## When the software and the kit disagree

The person's physical work is trusted, and on the owner's rig that is settled:
43 times to 1 January a session doubted it, and in 32 nothing was wrong with
their setup (`docs/agents/kit-trust-tally.md`). Suspect the software first,
and put it right without them:

| What disagrees | What you do |
|---|---|
| No home recorded, or it was cleared | Handset-free links (`eqdir`, `wifi`): `./ty mount sethome`, on their word that it is set up. EQMod (`indi`) sets home as it starts; no `sethome` there |
| The tube was put home by hand | EQMod: `./ty indimount serve --at-home` makes it count from there, nothing for them to do. Read `./ty mount status` before any move, then polar and true home as in every setup |
| A device is not on USB | Look again a minute later (`./ty newhardware`). All of it gone together is the lead out, as when it is bagged: record what they said, and wait |
| "Its 12 V lead may be out" | The figures: a sensor at its set point needs no power, and one that got colder had it |
| A picture is blank or strange | Focus, pointing, the skyline, exposure and filter, cloud (the `focus` skill, "No stars"), then the security camera |
| Where the kit is, or whether it is covered | `./ty kitwatch --status`, and nothing else |

Record what they say as they say it (`./ty kitwatch --out`, `--bagged`, `--in`),
so that no alarm or check goes on as if they had not. Ask about their kit only
when evidence points at one part, and say the evidence in the question ("15
pulses moved the star 3 px of 13, and only the ST4 lead carries them"). If you
get it wrong, add a file and a row to the tally.

## Before naming a cause or asking anything

Before naming a cause or asking the person anything (2-3 December 2026:
`docs/nights/2026-12-02/what-went-wrong.md`):

- Read the night first: the diary notes (`~/ryanclinton.uk/notes/DATE.md`),
  the jobs' logs, a handover from another session. Say what last worked,
  when it stopped, and what changed in between.
- Drop a cause the night already rules out: a cap or a lead is not it
  when the same kit worked earlier and nobody has touched it since.
- Never judge the optics from a blank frame until where the tube points is
  known. The mount's own position is a count, not a fact: the person's eyes
  and a plate solve outrank it. A target goes past the skyline
  (`cache/horizon.json`; `mount.py` refuses one behind it).
- Never ask what a file, a log or an earlier measurement already says.
  Ask only for a check software cannot make, and say why it is needed.
- Never send the same failed move or frame again without something new to
  learn from it. Never touch `MOTION_LOCKED`: if it is there, say its
reason (`./ty capabilities`), and that only a person removes it.

**The mount moved wrongly, or not at all**

1. The handset was not past its start-up screens: it takes commands
   before it is ready and then moves wrongly. They press ENTER to its main
   menu, then `./ty mount settime`.
2. The motors stalled while the handset said they moved (6 October 2026):
   the screen says it moved, they say it did not. Power-cycle the mount,
   back to the handset's main menu.
3. Nothing on USB, and nothing in `journalctl -k`: ask which socket it is
   in before blaming the lead. The person knows their own computer's
   sockets: ask, never tell them.

**The camera has gone**

The lead or the port first (`./ty newhardware`, or `lsusb`), then whether INDI's driver is
running (`./ty doctor --offline` says).

**The cooler shut itself off**

The figures before the words: the sensor, its set point and the power, reading
by reading (the keeper's or job's log). A sensor that went colder than asked
had power, so no lead is the cause; one that never cooled, with no power
drawn, is the only kind that points to the 12 V. Which driver had it, and what
changed since it last cooled well? It is put right once by itself, whoever had
the camera, once its cooler is seen to be off (`docs/agents/commands.md`);
`./ty keeper start` does that for one left kept, and `./ty keeper clear`
without cooling it after. Nobody is asked. A second in 12 hours needs its
cause found and something changed (`--because`); a third stays shut
(`docs/agents/safety.md`, "When something fails").

**The camera sends no frames (a jam)**

Never ask the person to unplug or touch anything until every software
step has been tried, and say what each gave:

1. Who has the camera: a command refused with `CAMERA_BUSY` names the
   process holding it. A command thought stopped may still be running:
   look for it (`ps -eo pid,args`), stop it with a plain `kill` (which
   closes the camera as Ctrl-C does) and wait until it has gone.
2. A command that is retrying is recovering: `frame()` tries again, then
   closes and opens the camera, then tries twice more. Let it finish.
3. A fresh open: `./ty snap --exposure 0.01 --gain 100`, one frame. On
   2 November 2026 this cleared a jam in 2 s after a request to unplug it
   had already been made.
4. Only then a power cut: `usbpower.py`, if a hub that switches its ports
   is in use, or the person's hands.

**A plate solve failed**

In this order: where the tube points (the rule above: a count is not a
fact), cloud (run `./ty clouds` first, then ask what the sky
looks like, saying what it showed), focus (the `focus` skill), the
exposure too short. A failed solve before focusing says
nothing about cloud.

**A target or light has gone from the picture**

Before dew, the optics or the light itself, look where it went: the run's
kept frames (a `landmark.py lash` keeps every one in `cache/dec-lash/`)
show it walking to the edge or staying put and fading. 7 December 2026: the
LED had started 113 px from the edge and walked out of the frame while
the person was sent to look for dew. `lash` now refuses a light too near
the edge for its moves and stops after two pictures that lose it.

**The stars dimmed, or the camera sees none**

Look at the satellite first: `./ty clouds` (now) or `./ty clouds --at
2026-11-05T04:30` (when the stars dimmed, UT). Cloud over the site is
cloud. `./ty clouds` also gives the airports' reports with their wind: low
cloud at the airport upwind is on its way; an airport's air at its dew
point is fog or dew there, a hint for here and not proof of dew on the
mirrors; clear airports say nothing about high thin cloud. The run's and
skywatch's own lines give the satellite and airports together and say
whether they agree; clear on both is not proof of a fault either, since
thin high cloud slips past both. A camera that returns no frame, drops off
USB or whose cooler fails is a fault, not weather: troubleshoot it at once.
With the person asleep, that is the answer: never dew, which no one
has seen, and never a step skipped for it (5 November 2026: dawn flats lost
to "possible dew" while the satellite showed thin cloud all night). Awake,
ask what the sky looks like too: haze has been called dew before.
`./ty watch-run --once` says how much they dimmed.
