# Setting up at the telescope: the agent's routine

For an agent on the laptop beside the telescope while a person is outside
with it. The person's guide is `docs/first-night.md`; this is the same night
from the agent's side: what to run, in what order, and what to ask.

It was written at the owner's rig, and its dated notes are about that rig
(`docs/agents/owner-rig.md`). What a rig has decides which steps apply:
`./ty onboard --no-check` gives its kit (a cooled camera or not, a filter
wheel, a motor focuser), and a step for kit it lacks is skipped.

**The agent runs the commands.** The person is outside in the cold with
their hands on the mount. Never hand them a command to type. Tell them only
what needs their hands or their eyes, in a line, and say before anything
moves. A move they ask for is the go (`AGENTS.md`, safety rule 1): dry-run
it, and if it passes, send it at once. On a rig its owner knows, no
warnings about cables, standing clear or the tube swinging: they know. On
a new one, say the swing in the same line, the first few times. So is telling you what they
can see: "it's clear to the north, can see Polaris" means they are outside,
and the next step that fits that sky starts now, without asking.

How long it takes is measured in [setup-times.md](setup-times.md): read it
before estimating, and add a row after each ordinary setup.

**Look before asking.** `lsusb`, `./doctor.py --offline` and `./mount.py
status` (which only reads) say what is plugged in, whether the handset is
past its start-up screens, and where the axes are. Name every device `lsusb`
(or `./newhardware.py`) lists before doing anything. On the owner's rig:
its page's USB table, where `1a86:7523` (CH340) is the motor focuser, which
`doctor.py` does not check; on another, a CH340 can be any lead, and the
motor focuser is the one the person has said it has. A camera that sends no frame: the `troubleshoot` skill (the owner's rig's
lead, hub and focuser history are in `docs/agents/owner-rig.md`). When what the person said disagrees with the list, ask that one
question before acting. Reread what the person has said: do not ask what
it already answers.

**Follow the steps in order.** Leave one out when the rig's state shows it
is already done tonight (say which, and why), or when the person says to
skip it.

## 0. Before they go out (indoors)

Dry-run every move planned for the night (`--dry-run`), and run
`./doctor.py --offline`. Anything that can fail should fail now, not with
them standing beside the mount.

Where is it standing? `./ty spot` says, and `./ty spot NAME` changes it
when they say they have set up somewhere else in the garden. A spot whose
skyline has not been measured is surveyed first, by daylight, before
anything is planned there: `./horizon.py --trace --daylight` (about 35
minutes; it needs the handset set up, step 1, and the sky still light).
By day it aims by the last plate-solved pointing correction, so a big one
(home not set) can aim it tens of degrees wrong near the meridian
([3 November 2026](../nights/2026-11-02/skyline-survey.md)).
If it cannot be surveyed before dark, work its skyline out from a measured
spot until it can: `./horizon.py --move-from louie-side --offset METRES
BEARING --distances FROM-TO:METRES ...`, with where the new spot is from
the old and roughly how far the things in the way are from the old one.
Polar alignment does not need Polaris (`polaralign.py` measures from three
plate solves anywhere), so a spot without a view of the pole is fine.

The plan for the night is made here too, before they go out: `./ty plan`
(`docs/night-planner.md`; discovery first on the owner's rig), by the Moon
and the targets and not the forecast, agreed with them, so the schedule is filled at once outside.

Check too, indoors, what tonight will run on (it only reads):

- **The mount's link**: `[mount] link` in config.toml, and that its lead shows
  in `./doctor.py --offline`. Guiding: `[guider] backend` (none set is the
  native guider). For a night PHD2 guides, set `link = "indi"` and `backend =
  "phd2"` now, before the mount is switched on: the doctor then leaves the
  motor board alone and asks only EQMod.
- **Weather**: `./doctor.py`'s weather line, and `./rain.py` answering with a
  radar time and a nowcast. "Not known" means no rain warning tonight: mend it
  before the kit goes out (`docs/setup.md`, "Rain and cloud").

## 0b. Outside: record it, then the rain watch (the first step)

`./kitwatch.py --out`, `./stream.py conversation this`, then the rain watch that wakes them, `--until in`
(the `nightly-setup` skill has the command). It runs until the kit is
recorded in. Nothing else first: on 17 December 2026 none ran all night.
Running is not enough: `./readiness.py`'s rain line must say ok, which needs a
look in the last 30 minutes that read the radar and could tell whether rain is
due ([what it decides](../alerts.md#what-the-rain-watch-decides)).
Darks and mount work indoors are not this routine and record nothing.

## 1. Set the handset, or reach the Wi-Fi adapter

They have put the mount in home by eye (counterweight bar down, tube at the
pole) and switched on. `[mount] link` in config.toml says which way the
laptop reaches it:

- **The handset** (no `link`, or `link = "handset"`): they press ENTER
  through to the main menu. Check that with `./doctor.py --offline`
  ("handset answering and set up").
- **The SynScan Wi-Fi adapter** (`link = "wifi"`), plugged in where the
  handset would be: no screens to press through. It joins the house router,
  not a network of its own: `./mount.py status` reads it at `[mount]
  address` (or, with no address, wherever it answers on this network;
  `./newhardware.py --probe wifi` finds it). Nothing answering: is the mount
  on, and is the adapter in range of the router?
- **An EQDIR lead** (`link = "eqdir"`, the owner's rig): no screens either;
  `./mount.py status` reads the motor board on the lead `serial_match` names.
  What is said below of the adapter (the clock, home, the Dec direction) holds
  for the lead too.
- **INDI's EQMod** (`link = "indi"`), only for a night PHD2 guides: start
  `./indimount.py serve` first, before any other command talks to the mount
  ([the order](../autoguiding.md#running-it)). Until it is up, look with `lsusb`
  and `./doctor.py --offline` only; after it, `./mount.py status` and the rest
  go through INDI. `sethome` and `directions` are not for this link.

Then, either way:

    ./mount.py settime

It moves nothing. Through the handset it gives the handset this laptop's
date, time and site; through the adapter there is nothing to set, as the
laptop's own clock and site are used. Either way it measures the clock
afresh, and every later step depends on it. Check the link
(`[mount] link`) before telling the person what it did: on the adapter,
say the clock was checked and where the mount is, never that the mount's
time was set (20 November 2026: "the mount time is set" on the Wi-Fi
adapter confused the owner).

Through the adapter, two things the handset knew are kept on the laptop
instead (`cache/direct_mount.json`): where home is and which way the Dec
motor turns. Home is taken from the motor counts the board has when it is
switched on, so switch it on at home. On the owner's rig, "outside and
plugged in" means their setup is done, the tube at home among it: with no
home recorded (EQMod work, a restart), the agent runs `./mount.py sethome`
at once without asking where the tube is. It asks only on evidence of a
discrepancy (the counts not at power-on values, a clutch slip reported, a
look that disagrees). After a clutch slip, the person puts it back at home
by eye and, when they say it is there, the agent runs `./mount.py sethome`. The
Dec direction is checked once, with the person watching
(`./mount.py directions`), and kept until the motor is refitted; GoTo is
refused until it has been. Never answer the direction for them.

**Where Ekos focuses**, the keeper starts first: `./focus.py --auto` hands the camera over cold and back
(shown on the camera, 20 December 2026), so focus waits for nothing but stars.

At the same time, start the camera keeper in the background (only where `./ty onboard`'s kit
says `keeper`: a cooled camera on Altair's own library):

    ./ty bg keeper --kind service -- ./keeper.py start

(a person at a terminal can run `./keeper.py start` in a window of its own).
It opens the camera, cools it slowly to its `tec_target` (1 °C a minute,
about 15 minutes from a warm sensor) while the rest of the setup goes on,
and holds it open and cold all night: focus, polar alignment, plate solves,
the runs and the darks all borrow it, so the cooler never stops between
them. `./keeper.py status` says how cold it is. No run or darks, however it ends, warms it. It warms the sensor slowly
once, at the night's end (`schedule.py end`, after the dawn flats), or on
`./keeper.py stop`. 5 November 2026: without it, every command opened and
closed the camera, the cooler stopped each time, and the night went on
warming and re-cooling.

`./keeper.py cancel` calls a warm-up off and cools back to the target.

**Then the rest of the kit, each with one owner**, where the rig has it:

- **The focuser**, where Ekos focuses: its INDI server, needed before step 4:
  `./ty bg myfp2 --kind service -- ./myfp2.py serve`, then `./ty jobs myfp2
  --tail 2` says the focuser's count.
- **The main camera**: the keeper has it all night. `./focus.py --auto` takes
  it to INDI, warmed, and gives it back by itself; nothing else opens it.
- **The guide camera**, if tonight is guided: `./guidecam.py` finds and opens
  it. The native guider opens it itself. With PHD2 it belongs to
  `./indimount.py serve`, so do not run `guidecam.py` as well.
- **The filter wheel**: `./sxwheel.py status` names the filter in the path.

## 2. Where the sky is clear: check, then ask only what is left open

**Check the sky's evidence first** (20 November 2026, the owner's rule):
the satellite, the airports and the radar (`./clouds.py --approach`,
`./rain.py`; the sky hook puts the last saved answers in front of the
agent). Say what they show. Ask the person only what they leave open:
where they disagree or the cloud is patchy, which parts of the sky are
clear (the pole? the south? overhead?). A forecast alone settles nothing:
a forecast of cloud may be wrong either way, and a failed plate solve can
be cloud, focus or too short an exposure. Never send them out, or keep
them waiting, on the forecast's word.

## 3. See that the motors really turn

Optional: taken only when `[mount] nudge_check` is on (the Settings screen:
"Motor check at setup"). `./mount.py settime --dry-run` says which. Off since
3 November 2026, at the person's wish: it had never failed, and it kept them
out in the cold; then go from step 2 straight to focus.

They stand beside it, clear of the bar.

    ./mount.py nudge

The tube tips 5° and comes back. Ask whether they saw it. If the screen
says it moved and they say it did not, the motors have stalled (6 October
2026): power-cycle and go back to step 1.

## 4. Focus

First establish which focus the drawtube is at now (the `focus` skill,
"First, which focus"). `./focus.py --check` brings it in by itself when it is
still where work on a light or scene left it; never order that move by hand,
nor again after a restart. A blank frame after such work makes focus the
leading explanation, to be tested first; it is settled only when stars show.
Still none: the skill's "No stars", before asking the person anything.

    ./polaralign.py --where    a rich field to focus on that the polar check can also start from
    ./mount.py goto FIELD      the field it names, if that part of the sky is clear
    ./focus.py --check         the level now: three frames, about 15 seconds

**Measure first, and tell the person the number** against the usual best
("HFR 1.86, usual 2.38: good"). Focus left untouched since it was last set
is usually still good: then move on, and focus only if they ask
(`./focus.py --auto`). Only when it is soft, and with the motor focuser,
from wherever the focuser is (no move first):

    ./focus.py --auto          Ekos focuses: the camera handed to INDI cold, and back (the focuser's server running, step 1)

Their word on how far out it is beats the HFR: HFR 13 can be a
few tens of microns. Stars that vanish during a run: first whether the
star is still in the frame (on 18 November 2026 a GoTo without a star
alignment missed by 38', then 55'), then the focuser, then cloud.

The motor focuser does it: nobody touches the telescope, so never ask for a
hand on the knob. The Sharpie line on the drawtube (18 October 2026) marks
focus: a camera taken off and put back is close when the drawtube is at it.
`--auto` focuses wherever the telescope points, so point at a rich
field first (the Double Cluster leads: `./mount.py goto "NGC 869" --solve`). Run it in the background with its output to a log
and a Monitor on the log, never through `tail`, which holds every line
back; say only a fault or the end, never a line per reading. Never stop a run part way: on
17 October 2026 a run started at HFR 1.86, needlessly, and once stopped left
the focuser at 3.52. `./focus.py --field`, the hand-turned
aid with tones, is only for a telescope without the motor focuser, and
when the person has asked for it (the `focus` skill, "Without one"). Focus comes before anything that plate-solves: the polar alignment
and every `--solve` work from the stars in a picture, and blurred stars give
no answer. A failed plate solve before this step says nothing about cloud.

## 5. Polar alignment

Needed whenever the tripod has been moved, which on a rig carried in and out
is every deployment (`./readiness.py` counts only a measurement since the kit
was recorded out). First a GoTo with plate solving to a
bright star in a part of the sky they said is clear (Vega in autumn
evenings), which also measures the pointing:

    ./mount.py goto Vega --solve
    ./polaralign.py --step 20      (12 only where 20 is blocked; then rough)

Measure at once, without waiting for the person; ask them to centre the two
azimuth bolts only if a turn needs more room than the bolts have. After each
measurement, tell them which bolt, which way and how far, in its own words;
once they have turned it, run it again with `--turned`. It asks for a turn
only where an axis is more than 10' out (`docs/calibration.md`, "Good enough").
The altitude bolts are hard to turn: under half a degree on altitude, give the
figure and the turn, and do not ask for it. Imaging never waits for either. A house or tree in the way of the third picture: a smaller `--step`.

## 5b. True home (every deployment, after step 5)

The polar axis first, then home: `findhome` models the mount's geometry,
polar error included, so a home measured before the polar check is measured
again after it. Every time the kit has been carried out, and after any day of
work that moved the mount (21 December 2026: a skyline survey all afternoon,
then home taken on trust):

    ./mount.py findhome        eight plate solves, about 3 minutes (161 s on 19 November)
    ./mount.py truehome        only when it is out by more than 0.3° on an axis

`./readiness.py` holds science until polar and home are measured since the
kit went out (`schedule.py run` waits on it); only the owner's own words
waive one, for that deployment: `./readiness.py --waive home "their words"`.
In twilight (under about 20 stars a frame) the solves fail: start it once the
sky watch sees stars, not before.

## 6. GoTo and image

From `./tonight.py` and what they said is clear:

    ./mount.py goto TARGET --solve
    ./shoot.py TARGET --frames 0 --recentre 8

Better: the night's whole plan in the schedule (`./schedule.py add`, then
`run`). The streams only if the owner has said to start them tonight. Tell them they can
go in when `./readiness.py` says ready to leave, with any NOT lines.

## 6b. Or a discovery patrol, when they ask for one

    ./patrol.py m31-novae --plan     readiness: lock, field, darkness, reference, focus, expected depth
    ./patrol.py m31-novae            point, image, then depth, subtraction, vetting and the answer
    ./patrol.py m31-panels           the whole galaxy, panel by panel, in order of priority

Run `--plan` first and read it out: anything marked NO is said once, and
the focus line comes before going on. The patrol moves the mount only
through `shoot.py`, so it is the same move as step 6
and needs the same go-ahead. When it ends, its last lines are the answer:
say how deep it reached and how many candidates were unexplained, and
show each `patrol-N.png` before calling anything a find. A candidate is
only interesting once `candidates.py` shows it found by the search on more
than one night (`docs/discovery.md`); light measured at its place is said
apart, and two looks in one evening are one night.

## Waiting under cloud: what to have ready

So that the first clear minutes are exposures. From `./history.py`: a guided
run has taken about 4 minutes from asking to its first exposure (8 at worst),
nearly all of it starting the guider; an unguided one 15 seconds.

- The camera cold (`keeper.py`), the wheel on the first step's filter, and
  the schedule filled and running, its first step waiting on `skywatch.py`.
- Guiding by PHD2: its server and equipment up before the tube leaves home.
- Focus cannot be proven without a star. If the focuser or the tube's
  temperature has moved since the last star focus, the first clear look is a
  focus, and the plan says so; otherwise the first step starts at once.
- The sky's word is the camera's stars first, then the satellite and airports.

## After a change in the night: which steps to do again

Only the steps a change spoils; the rest stand. Say which were done again
and which were kept, in the night's notes.

| Change | Again |
|---|---|
| Mount power-cycled, or link swapped (`./mount.py link`) | 1 (clock, and home without a handset), then a plate-solved GoTo |
| Clutch slipped, tube moved by hand | home (without a handset), then a plate-solved GoTo |
| Tripod knocked, moved or its height changed | 5, and the skyline (`horizon.py`) if it moved |
| Camera off, turned or refitted | 4, and framing; calibration frames taken before do not apply |
| Several degrees colder, or stars widening | 4 (`refocus.py` does it in a run) |
| Polar bolts turned | 5's measurement again |
| Guiding fails | the guider's calibration |

## Not tonight unless asked

`./mount.py pointing` and marking the joints (paint, nail varnish or a
scratch, never crayon or chalk): calibrations for a spare clear night.
Finding the true home is not among them: it is step 5b, every deployment.
