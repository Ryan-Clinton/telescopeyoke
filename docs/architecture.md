# Architecture

[README](../README.md) · [All docs](README.md) · Developers: [Contributing](../CONTRIBUTING.md) · [Commands](commands.md) · [Safety](agents/safety.md) · [Agents](agents/README.md)

For anyone reading the code. TelescopeYoke is a set of Python scripts in
`scripts/` that import one another, over a few small libraries in
`scripts/tylib/` (no state, no command, no import of the rest), the stream's
own files in `scripts/broadcast/`, the planner's and the runner's in
`scripts/planning/` and the Moon's in `scripts/moonwork/`. There is no build
step and no framework. Most files can be run as a command and imported as a
module; each runs as `./ty NAME` from the root, which keeps `ty`, the
installers, the project files and each install's data (`config.ROOT`; the
scripts' folder is `config.SRC`). A command kept in the schedule or a job is
stored as `./scripts/NAME.py`, the form its checks read (`policy.canonical`).
**The list of modules [at the end](#every-module) is the one full inventory.**

## The shape of it: today

```mermaid
flowchart TD
    person["Person"] --> ways
    agent["AI agent"] --> hooks[".claude hooks<br>(Claude Code only)"] --> ways
    subgraph ways["Ways in"]
        scripts["scripts and ty"]
        console["console.py, app.py<br>(a plan, then a confirm)"]
        ro["serve.py, mcp_server.py<br>(read only)"]
        chat["chatlink.py<br>(an ordinary chat: asks, and<br>once permitted, operates)"]
    end
    scripts --> night["Night: schedule.py, patrol.py, shoot.py"]
    console --> scripts
    ro --> facts["agent.py: facts"]
    browser["Claude or ChatGPT<br>in a browser"] --> relay["relay.py, on a web server"] --> chat
    chat --> ro
    chat -->|"simulated telescope only"| scripts
    scripts --> mount
    night --> mount["mount.py: limits, lock, one owner"]
    night --> camera["camera.py: one frame"]
    mount --> links["handset, direct.py, alpaca.py, or simulator.py"]
    mount --> eqmod["indimount.py: INDI's EQMod"]
    night --> guide["phd2.py: PHD2 guides"] --> eqmod
    night --> focus["focus.py, ekos.py: Ekos focuses"] --> indidev["INDI: focuser, and the camera while it focuses"]
    camera --> backends["altair.py, indi.py, alpaca.py, keeper.py, or simulator.py"]
    camera --> frames["frames/ raw files"]
    frames --> stacking["stacking.py: calibrate, judge, align, stack"]
    stacking --> pictures["restack.py, process.py; picture.py (Siril) on the desktop"]
    stacking --> science["depth.py, difference.py, vet.py, candidates.py"]
    science --> tell["notify.py, report.py: a person decides"]
```

A picture of the main routes, not of every import: how a real night runs.
Ekos's slewing, polar alignment, capture and Scheduler (`ekosmount.py`,
`ekospolar.py`, `ekoscapture.py`, `ekosscheduler.py`) are left out, as a real
night does not run on them yet.

## The shape of it: an ordinary chat at work

Whole nights shown on the pretend telescope only. On a real one it is the same code: chats worked it step by step on 1 January 2027, and a plan left to run has yet to finish there
([validation](validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)).

```mermaid
flowchart TD
    person["Person, at the telescope"] -->|"permits one chat,<br>arms the night"| gate
    chat["Claude or ChatGPT in a browser"] -->|"signs in"| relay["relay.py on a web server"]
    link["chatlink.py: dials out,<br>no port opened at home"] <--> relay
    link --> gate["is this chat permitted?<br>is the night armed?"]
    gate --> reads["mcp_server.py, agent.py:<br>readings"]
    gate --> tools["chattools.py: one table,<br>checked values, a fixed command each"]
    gate --> order["nightorder.py: a night by its targets,<br>start, change, pause, resume"]
    gate -->|"no arming needed"| safe["stop, park"]
    tools --> jobs["jobs.py: runs on when the chat closes"] --> scripts["the same scripts a person types"]
    order --> schedule["schedule.py"] --> scripts
    safe --> scripts
    scripts --> mount["mount.py: limits, lock, one owner"] --> sim["the mount, or simulator.py"]
```

A chat adds no second way of doing anything: each tool names a command that was there already, and the limits are
where they always were. Who may do what: [the design](development/night-from-a-chat.md#who-may-do-what).

## The shape of it: working on simulators

**Built, and shown on KStars's, INDI's and PHD2's simulators (29 December 2026);
no real telescope has been driven this way.** TelescopeYoke says what to observe
and judges what comes; Ekos does the observing.

```mermaid
flowchart TD
    who["Person or AI agent: the objective"] --> choose
    subgraph ty["TelescopeYoke"]
        choose["targets, their order,<br>good frames owed to each"] --> files["ekosscheduler.py, ekoscapture.py:<br>Ekos's own files (.esl, .esq)"]
        judge["each finished frame judged<br>(stacking.judge)"]
        change["a better target, cloud,<br>frames turned down"] --> choose
        judge --> change
    end
    files -->|"D-Bus: load, start, stop"| sched["Ekos Scheduler: order, waiting"]
    subgraph kstars["KStars/Ekos"]
        sched --> align["Align, Mount: slew, solve, centre"]
        sched --> focus["Focus"]
        sched --> capture["Capture: exposures, filters, refocus"]
    end
    align --> indi["INDI's simulators:<br>mount, camera, wheel, focuser"]
    focus --> indi
    capture --> indi
    sched --> phd2["PHD2: guiding"]
    capture -->|dither| phd2
    phd2 --> indi
    capture --> folder["the night's folder: FITS frames"]
    folder --> judge
```

The night's folder is the record: a list loaded again goes on from the frames in
it, after a change of plan, cloud or a KStars restart. What each trial showed, and
what it left out: [Capture](roadmap.md#ekos-capture-on-simulators),
[Scheduler](roadmap.md#ekos-scheduler-on-simulators). The mount's limits, the motion lock and
the cooler's guard are not in this picture, because Ekos does not pass through them.

## The shape of it: where it is going

**Intended.** The two pictures above joined on the real telescope, with the mount's limits held for every
program and one INDI driver for each device all night. Not there yet. What has moved, what each move waits for and what
is removed after it are in the
[roadmap](roadmap.md#handing-work-to-established-software), which is the one
list; how far each has been shown is in [Validation](validation.md).

```mermaid
flowchart TD
    who["Person or AI agent: the objective"] --> ty
    subgraph ty["TelescopeYoke"]
        plan["what to observe, and when to change it"]
        safe["limits, motion lock, one mover"]
        watch["sky, rain, quality of the frames"]
        science["patrols, photometry, vetting, records"]
    end
    plan --> safe --> ekos["KStars/Ekos: slew, centre, align, focus,<br>capture, filters, imaging steps"]
    ekos --> indi["INDI: one driver for each device, all night"]
    phd2["PHD2: guiding"] --> indi
    ekos --> phd2
    ekos --> frames["finished frames"]
    frames --> watch --> plan
    frames --> science
    frames --> siril["Siril: pictures"]
```

The open question is the mount. PHD2, Ekos and other INDI clients do not pass
through `Mount.may_move`, so Ekos is not given the mount for the night until
every limit is shown held whichever program asks
([the limits, one by one](roadmap.md#handing-work-to-established-software)).
What KStars or INDI lack for this is
[written for them](../README.md#kstars-and-indi), not kept here.

## The way into Ekos

**TelescopeYoke decides what should happen, Ekos carries it out, INDI speaks to the equipment, PHD2 guides.**
Every script asks Ekos through `ekos.py`, and the modules above it each know one part of Ekos. Nothing else
speaks to KStars over D-Bus (`tests/test_ekos.py` fails if a script does).

| Asked of Ekos | Through | On the real telescope |
|---|---|---|
| Any method or property of a module, its log, its signals | `ekos.ask`, `get`, `log`, `heard`: Python's own values back, and an error for no answer, never a "no" or a zero | in use |
| KStars opened, an equipment profile chosen, closed | `ekos.open_ekos`, `connect`, `close_ekos` | in use |
| The session on the real devices, one command's at a time | `ekos.start`, `stop` | in use, for focusing |
| The cooled camera handed over and taken back | `ekos.with_camera` | in use, for focusing |
| Autofocus | `ekos.focus` | in use |
| Slew and centring, polar alignment, true home | `ekosmount.py`, by the person or agent at the time | used, not by the night's schedule |
| Frames, calibration frames, a sequence stopped and gone on with | `ekoscapture.py` | simulators; indoors on the 183M, 120 one-minute frames at -5 °C |
| A night's targets: given, changed, stopped, taken up again | `ekosscheduler.py` | simulators only |

Polar alignment is the one thing not on D-Bus in KStars, so `ekospolar.Live` answers as KStars's own remote app does.

**What holds for every one of them:**
- A closed KStars is never opened by asking it something. D-Bus starts the installed one for a call to its name, so
  calls go to the address of the one that is open (`ekos.Absent` when none is).
- One command has the real Ekos at a time (`ekos.only_one`: `cache/ekos/ekos.lock`, the camera's own kind of lock, gone with the
  command however it ends). Another is refused, told who has it, and can neither take that KStars for its own nor close it.
  Whatever asks for pictures holds it too, from before it asks whether Ekos is idle (`EkosCamera`, `take`, `steady`, `trial`,
  the Scheduler's `submit` and `run`), and both bench checks from before they touch the camera. A stop takes no hold.
- Only a KStars known to be ours is asked to quit or ended: `kstars.pid` keeps its session's processes with when each began and
  which start of the computer it was, so a file left behind names nobody.
- A stop comes before going on. `./ty ekos stop` closes it whoever has it, and a focus then ends at once with the focuser's
  place unknown; a sequence stopped in Ekos stays stopped (`ekoscapture.take`); a night stopped stays so, in every session,
  until `clear` ([Scheduler](roadmap.md#ekos-scheduler-on-simulators)).
- A pretend run has its own processes, network and mounts, or does not start (`ekospolar.sealed`; what it still shares:
  [safety](agents/safety.md)). Its record and lock
  are in its own home, so it neither waits for the real Ekos nor holds it up.
- What the KStars that is open cannot do is said (`ekos.Unsupported`), as is a profile it has not got.
- Nothing here sets the cooler, and none of the mount's limits have moved: see the open question above.

**Which KStars:** focusing works with KDE's 3.8 package, or the distribution's 3.6.2 (`[focuser] ekos = "system"`). Capture,
the Scheduler and PHD2 through them are tried on 3.8.6 as released. The bolt guide and true home need our own build, as they
are offered to KStars and not in it yet; `ekosmount.py goto` runs in that build too, though it uses nothing of ours.
Equipment profiles are KStars's own; the focusing one is `TY focus`, and guiding through Ekos needs PHD2 named in it.

**Still straight to the equipment**, and why: the mount (`mount.py`: Ekos does not hold its limits), the night's frames
(`altair.py` through the keeper: INDI does not yet cool the 183M gently; [who borrows it](roadmap.md#who-borrows-the-camera)), the filter
wheel (`sxwheel.py`, until Capture takes the night's frames), the focuser's count and return (`ekos.indi_go`, INDI itself),
and the checks and repairs of INDI's own drivers (`indicam.py`, `indimount.py`, `myfp2.py`), which stay. The first three go when
[their rows](roadmap.md#handing-work-to-established-software) say so; until then no test forbids them.

## I want to understand...

| ... | Start at |
|---|---|
| How a GoTo works, and what refuses one | `mount.py`: `plan_goto`, `check_target`, `Mount.may_move` |
| How a GoTo centres itself | `mount.py` and `solve.py` |
| How an imaging run goes | `shoot.py`: `image` |
| How a whole night runs | `schedule.py`, then `dispatch.py` |
| How tonight's targets are chosen | `tonight.py`, `sky.py`, `goals.py` |
| How the camera is kept cold | `keeper.py` |
| How a frame is taken | `camera.py`, then `altair.py` or `indi.py` |
| How an image is stacked | `stacking.py`; afterwards, `restack.py` |
| What light each target has, and what reached its stacks | `inventory.py` |
| How focusing works | `focus.py --auto`, then `ekos.py` (Ekos) and `myfp2.py` (the motor, through INDI); by hand, `focus.py` |
| How guiding works | PHD2: `phd2.py`, the mount through `indimount.py`; there is no other guider |
| How nova candidates are found and vetted | `patrol.py`, `difference.py`, `vet.py` |
| How a new transient is heard of, weighed and followed | `feeds.py`: `transients`; `brokers.py`: `urgent`, `watch`, `follow` |
| How Kepler and TESS are searched | `archive.py`, `investigate.py` |
| How a command's permission is decided | `policy.py` |
| How the broadcast is drawn | `broadcast/streamlook.py`; what it shows, `broadcast/director.py` |
| How the window gets its buttons | `console.py`, `console/index.html` |
| Steering by hand from a browser | `steer.py`, `console/steer.html` |
| How settings are read and checked | `config.py`: `SETTINGS` |
| How the demo pretends | `simulator.py`, `pretendkit.py`, `planning/pretendsky.py`, `planning/pretendmoon.py`, `planning/pretendland.py`, `planning/demo.py` |

## A command's way to the hardware

1. A person types `./ty mount goto M27`, or confirms
   a plan in the application. The night's runner (`schedule.py`) and
   `patrol.py` start the same scripts as separate processes, so there is one
   implementation of each job.
2. `mount.py` finds the target and checks the altitude, the Sun and the hour
   angle (`check_target`). `--dry-run` stops here.
3. Every movement asked for through TelescopeYoke's own commands passes
   `Mount.may_move` (PHD2, Ekos and other INDI clients do not): the motion lock, a suspected stall,
   the claim on the mount (`MOUNT_IN_USE` for anyone else) and a real site.
   A suspected stall refuses a scheduled move (`TY_SCHEDULED` set); a move
   without it, taken as a person's, clears the mark and goes on to the other
   checks. Stopping never passes through it.
4. The order goes to the handset by serial line, or to `direct.py` (no
   handset), `indimount.py` (INDI's EQMod) or `alpaca.py` (an ASCOM driver), which answer as the handset
   does, or to `simulator.py` in the demo.
5. Where a camera can check that the telescope turned, `moved.py` judges it.

## A frame's way to a picture

`camera.py` gives a frame from whichever backend the profile names
(`cameras.py`); on a cooled camera `keeper.py` holds it open and cold for
every command. `shoot.py` keeps each raw frame, and `stacking.py` calibrates,
measures, judges and lines it up for the live stack. Later `restack.py` does
it again from the raw frames, better. `picture.py` makes the finished
picture with Siril's own documented workflow (`docs/picture-workflow.md`), on
the desktop, from the stacks already made unless told to restack;
`schedule.py` starts it at the night's end. For science,
`depth.py` measures how faint a stack reaches and `difference.py` subtracts a
reference. `vet.py` gathers the evidence on what is left. `candidates.py`
keeps each one from night to night. `notify.py` tells a person, and
`report.py` fills a report that only a person sends.

## A public alert's way to an observation

`feeds.py` reads the Transient Name Server's lists (`transients`) and says which lie on a near galaxy (`near_galaxy`).
`brokers.py --watch`, a job beside the night's run, asks every half hour, keeps those up here, and decides whether one
is `urgent`; its line is a milestone of its job, which wakes the agent. The agent, not the script, breaks off the night:
`schedule.py defer`, then `brokers.py --follow`, which runs `patrol.py` on the place (so `shoot.py`, `mount.py` and
`Mount.may_move` with every check) and measures it with `forced.py`. `schedule.py` then takes the deferred step up again.
`photometry.py` gives the figure to report.

## What is kept, and where

`config.py` works out five places, once, as a program starts:

| Name | What it is |
|---|---|
| `config.ROOT` | The program: the folder the scripts are in |
| `config.HOME` | The person's own folder: `ROOT` when it has a `config.toml`, else `USER_DATA` when that has one, else `ROOT` |
| `config.FILE` | The settings in use: `HOME/config.toml`, or `HOME/rigs/NAME.toml` for a named rig |
| `config.DATA` | Frames, pictures and remembered measurements: `TY_DATA` when set, else `ROOT/demo` in the demo, else `HOME/rigs/NAME` for a rig, else `HOME` |
| `config.SPOTS` | The places in the garden the telescope stands |

Never build a path to frames, pictures or caches from `ROOT`. Two things are
under `ROOT` on purpose: the motion lock, and the archive leads' reports
(`investigate.py` writes them to `docs/research/`). Settings follow `HOME`,
not `TY_DATA`.

| Place | What |
|---|---|
| `config.toml`, `rigs/NAME.toml`, `spots/` (by `HOME`) | Settings and the site. Never in the repository |
| `frames/NAME/DATE-TIME/` | Raw frames, logs, stacks |
| `calibration/`, `reference/` | Master frames; each field's reference picture |
| `candidates/`, `mosaics/` | What has been found; mosaic plans |
| `cache/` | Pointing, drift, skyline, last plate solve, jobs, the mount's owner |
| `web/` | The status page, its pictures and `status.json` |
| `MOTION_LOCKED` | The motion lock, in the repository root; its text is the reason |

JSON records are written whole or not at all by `records.py`. The shapes of
`--json` answers and kept records are in `schemas/`.

## Where the safety boundaries are

- **The mount's limits** are in `mount.py`, in the plan every aimed move
  passes and in `Mount.may_move`, not in whatever calls it. They cover our own
  commands, not another program's; EQMod's 20° floor covers those in part
  ([what it holds](roadmap.md#handing-work-to-established-software)). They judge the
  destination: nothing models the whole path of a slew.
- **The camera's cooling** (the floor, the slow ramp, the warm-up) is kept by
  the camera layer and `keeper.py`, the one owner of the camera's cold session
  ([camera-session.md](camera-session.md)): a job asks for a temperature and never warms the camera.
- **`policy.py`** classes every command as `read_only`, `local_write`,
  `hardware` or `external`; an unknown one counts as `hardware`.
- **The web server and the local MCP server are read-only.** An ordinary chat (`chatlink.py`) reads, and can act once it has been
  permitted and the telescope armed, both at the computer. Buttons exist only in
  `console.py`, which answers this computer, needs a key, and moves the mount
  on a confirmed plan.
- **Calibration and science fail closed**: an unconfirmed filter, a sensor
  off target or unmatched masters is refused.
- **AI** uses the same commands and limits as a person. `.claude/` adds hooks
  that refuse ways round the rules, for Claude Code only; another agent has
  `AGENTS.md` and the limits in the code.

Why each exists: [Safety](agents/safety.md). Permission for each command:
`./ty policy COMMAND`.

## Details that span files

- **Binning.** A caller that wants other than the full sensor names a purpose,
  `cam.use("focus_fast")`, and the camera layer sets the binning. `focus.py`
  is the only such caller.
- **The Moon** has its own path, with no stars: `moon.py` finds the disc
  (`moonwork/lunar.py`) and holds it there between bursts, `lucky.py` takes the fast
  video and stacks it on alignment points, and `moonwork/mineral.py` joins several
  colour stacks.
- **The skyline** is one list of points. `horizon.py` and `panorama.py` each
  make it, `horizon.keep()` saves it, `config.load()` hands it to the
  planner, and `tylib.skyline.limit()` alone turns it into a height at a bearing.
- **The handset's faults** (its clock, its pointing) are measured by
  `mount.py` and kept; `tracking.py` models the drift.

## Before changing a file's name or place

Names are part of the interface: `ty` and `policy.py` find scripts by file
name, the safety hooks recognise them, the runner starts them as processes,
installers and services name them, and many imports are inside functions, so
a missed one fails only when that line runs.

## Every module

| Module | What it does |
|---|---|
| **Core** | |
| [`config.py`](../scripts/config.py) | Settings, and where everything is kept |
| [`interface.py`](../scripts/interface.py) | The JSON envelope, error codes and states |
| [`records.py`](../scripts/records.py) | Safe, checked JSON files |
| [`policy.py`](../scripts/policy.py) | What each command may do |
| [`jobs.py`](../scripts/jobs.py) | Long jobs, their queue and report |
| [`situation.py`](../scripts/situation.py) | `ty situation`: the observatory in one view, what needs deciding first |
| [`objective.py`](../scripts/objective.py) | The owner's objective for a session, supervised through the jobs monitor: reviews due, clear sky with nothing working on it, its steps' ends |
| [`activity.py`](../scripts/activity.py) | What is being done now |
| [`host.py`](../scripts/host.py) | What differs between Linux and Windows |
| [`storage.py`](../scripts/storage.py) | Moving finished raw files to another disk |
| [`agentlog.py`](../scripts/agentlog.py) | Record of what agents ran and were refused |
| [`live.py`](../scripts/live.py) | Settings a run re-reads while going |
| **Ways in** | |
| [`agent.py`](../scripts/agent.py) | Read-only facts for programs |
| [`app.py`](../scripts/app.py) | The application's window |
| [`console.py`](../scripts/console.py) | The server behind the application |
| [`serve.py`](../scripts/serve.py) | Status page and read-only web API |
| [`page.py`](../scripts/page.py) | The status page's layout |
| [`mcp_server.py`](../scripts/mcp_server.py) | The MCP server: read-only by itself; `chatlink.py` adds the tools a permitted chat acts with |
| [`livestate.py`](../scripts/livestate.py) | The sky and the guiding now, each reading with its age |
| [`publicview.py`](../scripts/publicview.py) | What the public connector's chats are answered: short, and without where the telescope is |
| [`chatlink.py`](../scripts/chatlink.py) | The telescope's end of an ordinary AI chat: dials out to the relay, decides what that chat may do |
| [`relay.py`](../scripts/relay.py), `relay-server/` | The web server's end: signs a chat in and passes its questions to the right telescope |
| [`diagnose.py`](../scripts/diagnose.py) | What is wrong, in seconds: USB, mount, focuser, jobs and both cameras at once, with leads; the trips out to the telescope and what was found |
| [`doctor.py`](../scripts/doctor.py) | What is installed and connected |
| [`onboard.py`](../scripts/onboard.py) | How far a first setup has got |
| [`existing.py`](../scripts/existing.py) | The equipment KStars/Ekos, INDI, N.I.N.A. and PHD2 already know here, from their own files |
| [`nina.py`](../scripts/nina.py) | What N.I.N.A. is doing, by its Advanced API plugin: only looks |
| [`ninanight.py`](../scripts/ninanight.py) | Your own saved sequence with tonight's target in it, or that sequence as it is, started, followed, stopped and parked by N.I.N.A.; and N.I.N.A.'s mount for every other command, with `[mount] link = "nina"`. Simulated equipment only so far |
| [`software.py`](../scripts/software.py), `software.toml` | The one list of the programs and libraries used, what is here, and what the installer would add |
| [`services.py`](../scripts/services.py), `services.toml` | The one list of the outside services, how each stands, trying and connecting them |
| [`newhardware.py`](../scripts/newhardware.py) | Notices and identifies new devices |
| [`emergencypark.py`](../scripts/emergencypark.py) | "Park it": stops the schedule and whatever holds the mount, tells the camera to warm without waiting for it, and sends the mount home at once; says so, here and on the phone, when it cannot. Jobs queued to move the mount are taken off; the schedule's steps stay queued |
| [`kitwatch.py`](../scripts/kitwatch.py) | Where the kit is: `--out` at the setup's first step, `--in` on the person's word (and then stops the outdoor watchers), and nothing else |
| [`realsnapshot.py`](../scripts/realsnapshot.py) | The real install's files noted before a test run and checked after, from outside it |
| [`readiness.py`](../scripts/readiness.py) | Is it ready to be left: each check read from what runs and what tonight's steps kept (outside, rain watch, clock, camera, focus, polar, darks, schedule, frames, then the streams) |
| [`eqmodcrash.py`](../scripts/eqmodcrash.py) | EQMod's server killed in a slew and started again, on a pretend board in the seal |
| [`chattools.py`](../scripts/chattools.py) | One table of what a chat may ask of the telescope beyond that: each tool's checked values, the project's command behind it, and how far it reaches |
| [`nightorder.py`](../scripts/nightorder.py) | A night asked for by its targets: arming, the plan made from them, started, changed, paused and ended through the schedule. What a permitted chat's tools call |
| [`nightsetup.py`](../scripts/nightsetup.py) | The evening's setup from outside to ready, by itself: does what `readiness.py` finds missing, waits for cloud, tries again only when something changed, stops with the reason |
| [`companion.py`](../scripts/companion.py) | Reads another observatory's night |
| **Mount and pointing** | |
| [`mount.py`](../scripts/mount.py) | Mount control and its limits |
| [`planning/targets.py`](../scripts/planning/targets.py) | Named objects, the last solve, angles |
| [`direct.py`](../scripts/direct.py) | The mount without its handset |
| [`alpaca.py`](../scripts/alpaca.py) | Mount, camera, wheel, focuser through ASCOM Alpaca |
| [`indimount.py`](../scripts/indimount.py) | Mount through INDI's EQMod driver (so PHD2 can guide through it); `serve` on the real mount, `sim` on EQMod's own simulation ([status](validation.md)) |
| [`tracking.py`](../scripts/tracking.py) | Drift from a rough polar alignment |
| [`moved.py`](../scripts/moved.py) | Whether the telescope really turned |
| [`solve.py`](../scripts/solve.py) | Plate solving |
| [`polaralign.py`](../scripts/polaralign.py) | Polar alignment by the stars |
| [`polaris.py`](../scripts/polaris.py) | Polar alignment before dark (experimental) |
| [`landmark.py`](../scripts/landmark.py) | Azimuth by a landmark; the Dec drive tested on a fixed light |
| [`gearcam.py`](../scripts/gearcam.py) | The phone on USB (scrcpy) or the Reolink filming the mount's gears, frame times kept; finds the printed markers |
| [`seccam.py`](../scripts/seccam.py) | The security camera: films with sound, pictures, lights, framings, its card |
| [`hometest.py`](../scripts/hometest.py) | The test of EQMod's "this is home", in one go, said aloud and filmed |
| [`pulsetest.py`](../scripts/pulsetest.py) | EQMod stopped during a guide pulse: does the mount stay stopped |
| [`leadtest.py`](../scripts/leadtest.py) | Its second part: the mount switched off, its lead pulled out, the driver restarted |
| [`sessiontest.py`](../scripts/sessiontest.py) | A real session's sync, and disconnecting and connecting again, measured |
| [`voice.py`](../scripts/voice.py) | The laptop's natural voice for tests and films (Piper) |
| [`reolink.py`](../scripts/reolink.py) | The Reolink security camera: its API (presets, lights, stills) and RTSP feed |
| [`horizon.py`](../scripts/horizon.py) | The skyline, measured |
| [`tylib/skyline.py`](../scripts/tylib/skyline.py) | Reads the measured skyline |
| [`skysweep.py`](../scripts/skysweep.py) | The skyline from the security camera: a pan-and-tilt sweep stitched by Hugin, set aside until checked |
| [`panorama.py`](../scripts/panorama.py) | The skyline from a phone |
| [`skylinecheck.py`](../scripts/skylinecheck.py) | The skyline against a night's frames |
| [`skylineexport.py`](../scripts/skylineexport.py) | The skyline as files for N.I.N.A., KStars, Cartes du Ciel and Stellarium |
| [`mountprobe.py`](../scripts/mountprobe.py) | Drift and flex, both cameras |
| [`replay.py`](../scripts/replay.py) | A recorded GoTo as a GIF |
| **Guiding** | |
| [`guider.py`](../scripts/guider.py) | What is left of the project's own guider, retired 22 December 2026: following a guide star, and the Dec slack crossing other commands share. It does not guide |
| [`guidecam.py`](../scripts/guidecam.py) | The guide camera |
| [`tylib/guidemath.py`](../scripts/tylib/guidemath.py) | A guider's arithmetic |
| [`guidelog.py`](../scripts/guidelog.py) | How well guiding went |
| [`guidegraph.py`](../scripts/guidegraph.py) | Draws guiding |
| [`phd2.py`](../scripts/phd2.py) | Guiding by PHD2 |
| [`ladder.py`](../scripts/ladder.py) | The longest sub a rig can take |
| **Cameras and other hardware** | |
| [`camera.py`](../scripts/camera.py) | Gives a frame from any backend |
| [`camerainfo.py`](../scripts/camerainfo.py) | Frame purposes and the names a camera writes |
| [`altair.py`](../scripts/altair.py) | Altair's own library |
| [`indi.py`](../scripts/indi.py) | Small INDI client |
| [`cameras.py`](../scripts/cameras.py) | Camera profiles and light paths |
| [`cameralock.py`](../scripts/cameralock.py) | One command has the camera |
| [`keeper.py`](../scripts/keeper.py) | Keeps the cooled camera open and cold |
| [`camera_setup.py`](../scripts/camera_setup.py) | Gets the camera ready |
| [`camera_test.py`](../scripts/camera_test.py) | Finds good camera settings |
| [`camera_probe.py`](../scripts/camera_probe.py) | Records a camera losing frames |
| [`darktest.py`](../scripts/darktest.py) | Dark frames by temperature |
| [`indicam.py`](../scripts/indicam.py) | The cooled camera held by INDI: the bench check, and `night`, which holds it cold with Ekos open on it for a night's run |
| [`snap.py`](../scripts/snap.py) | One frame |
| [`liveview.py`](../scripts/liveview.py) | A fresh frame every few seconds |
| [`sxwheel.py`](../scripts/sxwheel.py) | The filter wheel |
| [`filters.py`](../scripts/filters.py) | Changing filter safely |
| [`focuser.py`](../scripts/focuser.py) | The focuser's motor |
| [`ekos.py`](../scripts/ekos.py) | The one way into KStars/Ekos ([above](#the-way-into-ekos)), and Ekos's autofocus through INDI: the focusing engine since 18 December 2026 |
| [`ekoscapture.py`](../scripts/ekoscapture.py) | Ekos Capture run by us over D-Bus as the only program that exposes; `EkosCamera` gives its frames to `camera.py` (`backend = "ekos"`). Shown on simulators, not in a night's run |
| [`ekosshoot.py`](../scripts/ekosshoot.py) | A night's run by `shoot.py`, and every other user of the camera, on Ekos's frames with all devices pretend |
| [`ekoscold.py`](../scripts/ekoscold.py) | The Scheduler's list run on the cooled camera indoors, the camera lost and cooled again; its trial, not a night's work |
| [`ekosscheduler.py`](../scripts/ekosscheduler.py) | A night's targets given to Ekos's own Scheduler, its frames judged by us, the plan changed as it runs; `night` is for the real telescope, tried on simulators only so far |
| [`ekossim.py`](../scripts/ekossim.py) | Tries the seal round pretend runs on throwaway programs, and `ekos.py`'s own session on simulators |
| [`ekospolar.py`](../scripts/ekospolar.py) | Ekos's polar alignment with the moves made by us, over the link of Ekos's own remote app; on the real mount since 26 December 2026, through `ekosmount.py` |
| [`bigwindows.py`](../scripts/bigwindows.py) | Ekos and the Bolt Guide opened full size (used by `ekosmount.py`) |
| [`ekoshome.py`](../scripts/ekoshome.py) | True home in our KStars: run, judged and kept (used by `ekosmount.py`) |
| [`kstarswindow.py`](../scripts/kstarswindow.py) | A pretend run's KStars on a display nobody sees: buttons pressed, pictures taken (used by `ekoshome.py`) |
| [`kstarsdev.py`](../scripts/kstarsdev.py) | Builds and tests our own copy of KStars (`~/kstars-dev`) inside KDE's SDK, for changes meant for KStars |
| [`ekosmount.py`](../scripts/ekosmount.py) | Ekos's slew and centring, and our own KStars's bolt guide and True home, on the real mount, or on a pretend one (`--sim`) |
| [`bughunt.py`](../scripts/bughunt.py) | The bug hunt's sealed lab, where other people's code is built and run, and its ledger of findings |
| [`offer.py`](../scripts/offer.py) | What goes to other people's projects: the checklist, the evidence tied to its commit, the owner's go, the sending, and the ledger ([how](development/offering-upstream.md)) |
| [`upstream.py`](../scripts/upstream.py) | What another project asks for today, and who is already on a fault of theirs: its rules and what changed in them, its requests, issues, bugs and commits ([how it is used](agents/upstream-submission.md)) |
| [`boltsim.py`](../scripts/boltsim.py) | Our own KStars's bolt guide on simulators: aligns a pretend mount, its bolts slack, by doing what the guide says |
| [`eumetsat_login.py`](../scripts/eumetsat_login.py) | Signs EUMDAC in to EUMETSAT's Data Store by the browser's sign-in (OAuth2 code with PKCE), no password typed; EUMDAC keeps and renews the tokens (being tried) |
| [`metoffice.py`](../scripts/metoffice.py) | Finished national weather products, in the weather environment: the Met Office radar composite and a pySTEPS nowcast, the IMPROVER blend at its spot site 0.6 km off, KNMI's and EUMETSAT's cloud masks on `clouds.py`'s own grids (`--grid`), and replays against the archive |
| [`products.py`](../scripts/products.py) | Established weather products recorded beside our own every 15 min: EUMETSAT's Cloud Mask at the site (timed by its scan), our radar's answer, and `metoffice.py`'s rounds; scored by `clouds.py --scores` (being tried) |
| [`myfp2.py`](../scripts/myfp2.py) | myFocuserPro2's firmware on the focuser's Nano, and its INDI server for Ekos (on the Nano since 17 December 2026) |
| [`focus.py`](../scripts/focus.py) | Focusing |
| [`refocus.py`](../scripts/refocus.py) | Focusing again during a run |
| [`focusdial.py`](../scripts/focusdial.py) | A printable dial |
| [`collimation.py`](../scripts/collimation.py) | Whether the mirrors are lined up |
| [`corners.py`](../scripts/corners.py) | Star shapes across the frame |
| [`usbguard.py`](../scripts/usbguard.py) | Brings back a dropped USB lead |
| [`usbpower.py`](../scripts/usbpower.py) | Cuts a hub port's power |
| [`instrument.py`](../scripts/instrument.py) | What tonight's equipment can do |
| [`watch.py`](../scripts/watch.py) | Webcam pictures of the telescope |
| **Planning and running a night** | |
| [`tonight.py`](../scripts/tonight.py) | Tonight's report |
| [`sky.py`](../scripts/sky.py) | Positions, darkness, target scores |
| [`feeds.py`](../scripts/feeds.py) | Network data |
| [`clouds.py`](../scripts/clouds.py) | Satellite cloud |
| [`rain.py`](../scripts/rain.py) | Rain at the site and the rain watch's one decision: the Met Office radar composite, the pySTEPS nowcast and the IMPROVER blend, read through `metoffice.py` |
| [`skywatch.py`](../scripts/skywatch.py) | Watches for stars; the security camera maps the cloud meanwhile (`skycam.py`) |
| [`skycam.py`](../scripts/skycam.py) | Cloud map of the security camera's view, star by star, from its stacked stills |
| [`compendium.py`](../scripts/compendium.py) | Gary Imm's ratings |
| [`build_catalogue.py`](../scripts/build_catalogue.py) | Builds the target catalogue |
| [`schedule.py`](../scripts/schedule.py) | Runs the agreed steps |
| [`nightafter.py`](../scripts/nightafter.py) | What follows a night, queued by its end: pictures, stacks, search, scores, backup, the diary owed |
| [`dispatch.py`](../scripts/dispatch.py) | Chooses the next step |
| [`planning/programmeplan.py`](../scripts/planning/programmeplan.py) | The discovery fields tonight |
| [`nightplan.py`](../scripts/nightplan.py) | `ty plan`: gathers the evening's facts and publishes the written briefing |
| [`planning/nightreport.py`](../scripts/planning/nightreport.py) | Gathers the facts: the conditions and every candidate |
| [`planning/nightpage.py`](../scripts/planning/nightpage.py) | Lays the briefing out as `web/planning.html` |
| [`planning/blockcost.py`](../scripts/planning/blockcost.py) | What a block of observing costs beyond its light |
| [`planning/pictures.py`](../scripts/planning/pictures.py) | The pictures being built up and what each filter still wants |
| [`askedfor.py`](../scripts/askedfor.py) | Stars another project asks for, read from a shared folder and shown beside the discovery fields as candidates |
| [`photometry.py`](../scripts/photometry.py) | One star's brightness in a session, frame by frame, by Photutils against fixed comparison stars |
| [`goals.py`](../scripts/goals.py) | What each observation is for |
| [`obligations.py`](../scripts/obligations.py) | What the night owes |
| [`outcome.py`](../scripts/outcome.py) | What each observation got |
| [`planning/windows.py`](../scripts/planning/windows.py) | Protected times |
| [`history.py`](../scripts/history.py) | What observing really costs |
| [`stats.py`](../scripts/stats.py) | `ty stats`: the observatory's record in figures, failures counted |
| [`nightreplay.py`](../scripts/nightreplay.py) | Replays a night under another policy |
| [`mosaic.py`](../scripts/mosaic.py) | Panels for a big object |
| [`planning/footprint.py`](../scripts/planning/footprint.py) | Where pictures fall on the sky |
| [`planning/depthmodel.py`](../scripts/planning/depthmodel.py) | The depth model |
| [`planning/keptrefs.py`](../scripts/planning/keptrefs.py) | The kept references' records |
| [`planning/disk.py`](../scripts/planning/disk.py) | Room on the disk |
| [`tylib/skyframe.py`](../scripts/tylib/skyframe.py) | A frame on the sky |
| [`runwatch.py`](../scripts/runwatch.py) | Says when a run changes |
| [`alert.py`](../scripts/alert.py) | Lights and speaker for cloud and rain |
| [`presence.py`](../scripts/presence.py) | The shared rooms' lights on and off at random while the house is empty |
| [`notify.py`](../scripts/notify.py) | Messages to the phone |
| **Imaging and processing** | |
| [`shoot.py`](../scripts/shoot.py) | An imaging run |
| [`calibrate.py`](../scripts/calibrate.py) | Darks and flats |
| [`tylib/rawimage.py`](../scripts/tylib/rawimage.py) | Arithmetic on one raw frame |
| [`stacking.py`](../scripts/stacking.py) | Calibration, measuring, alignment, stacking |
| [`restack.py`](../scripts/restack.py) | Best picture from the raw frames |
| [`remote.py`](../scripts/remote.py) | Stacking on another computer |
| [`desktopqueue.py`](../scripts/desktopqueue.py) | The desktop's queue |
| [`process.py`](../scripts/process.py) | A cleaner picture |
| [`compare.py`](../scripts/compare.py) | Stacks side by side |
| [`stitch.py`](../scripts/stitch.py) | Every night of a mosaic or field as one picture, by Siril |
| **Moon and planets** | |
| [`moon.py`](../scripts/moon.py) | The Moon, end to end |
| [`moonwork/lunar.py`](../scripts/moonwork/lunar.py) | The Moon's disc and geometry |
| [`lucky.py`](../scripts/lucky.py) | Lucky imaging |
| [`moonwork/mineral.py`](../scripts/moonwork/mineral.py) | The mineral Moon |
| [`planet.py`](../scripts/planet.py) | A planet |
| **Discovery and measurement** | |
| [`patrol.py`](../scripts/patrol.py) | A discovery patrol |
| [`reference.py`](../scripts/reference.py) | Each field's reference |
| [`difference.py`](../scripts/difference.py) | Image subtraction |
| [`depth.py`](../scripts/depth.py) | How faint a stack reaches |
| [`vet.py`](../scripts/vet.py) | Evidence on a candidate |
| [`candidates.py`](../scripts/candidates.py) | Candidates night to night |
| [`realbogus.py`](../scripts/realbogus.py) | Real or bogus classifier |
| [`plant.py`](../scripts/plant.py) | Planted fakes, whole pipeline |
| [`forced.py`](../scripts/forced.py) | One place's brightness history |
| [`report.py`](../scripts/report.py) | Report packet for a person to send |
| [`brokers.py`](../scripts/brokers.py) | Public alerts and new transients: listed, watched, who has measured them, followed |
| [`tylib/watchedstars.py`](../scripts/tylib/watchedstars.py) | The watched stars, a table |
| [`tylib/planets.py`](../scripts/tylib/planets.py) | The kept planets, read as a table |
| [`tylib/cameraport.py`](../scripts/tylib/cameraport.py) | The camera on USB |
| [`starwatch.py`](../scripts/starwatch.py) | Watches a dimming star |
| [`keplerwindows.py`](../scripts/keplerwindows.py) | Which periods Kepler leaves open for the proposed companion of Tabby's star (the paper's Table 1, rebuilt) |
| [`tabbypage.py`](../scripts/tabbypage.py) | The figures for the public Tabby's star page (Kepler, TESS, the windows, our photometry, the marked field), drawn from the records; the words are `docs/tabby-page.md` |
| [`transits.py`](../scripts/transits.py) | Exoplanet transits |
| [`variables.py`](../scripts/variables.py) | Variable stars |
| [`precision.py`](../scripts/precision.py) | Photometric precision |
| [`lighttest.py`](../scripts/lighttest.py) | Effect of a light |
| [`streak.py`](../scripts/streak.py) | Names a satellite |
| [`archive.py`](../scripts/archive.py) | Kepler and TESS dips |
| [`investigate.py`](../scripts/investigate.py) | Looks into a lead |
| [`literature.py`](../scripts/literature.py) | New papers |
| **Broadcast** | |
| [`stream.py`](../scripts/stream.py) | The live stream |
| [`broadcast/onair.py`](../scripts/broadcast/onair.py) | What the observatory is doing, for the stream |
| [`filepaths.py`](../scripts/filepaths.py) | Where files more than one module reads are kept |
| [`broadcast/director.py`](../scripts/broadcast/director.py) | What it shows |
| [`broadcast/streamlook.py`](../scripts/broadcast/streamlook.py) | Draws it |
| [`broadcast/streamstory.py`](../scripts/broadcast/streamstory.py) | The presenter's words |
| [`broadcast/studio.py`](../scripts/broadcast/studio.py) | The layouts with the conversation, the telescope's camera and the cloud map |
| [`broadcast/conversation.py`](../scripts/broadcast/conversation.py) | The owner's conversation with Claude, from the named session's file |
| [`broadcast/scopecam.py`](../scripts/broadcast/scopecam.py) | The security camera's view of the telescope |
| [`broadcast/skyplace.py`](../scripts/broadcast/skyplace.py) | Where a target is over the skyline, for the stream |
| [`broadcast/guidefeed.py`](../scripts/broadcast/guidefeed.py) | PHD2's guiding for the stream's graph; only listens |
| [`broadcast/ekosfeed.py`](../scripts/broadcast/ekosfeed.py) | Ekos's own log for the stream, with what may not be shown left out |
| [`broadcast/streamchat.py`](../scripts/broadcast/streamchat.py) | Chat commands |
| [`broadcast/narrator.py`](../scripts/broadcast/narrator.py) | Its voice |
| [`broadcast/mission.py`](../scripts/broadcast/mission.py) | Programmes as missions |
| [`broadcast/clips.py`](../scripts/broadcast/clips.py) | Cuts clips |
| [`broadcast/cutlist.py`](../scripts/broadcast/cutlist.py) | Logs what was on the stream, for editing its recording (`./ty stream cuts`) |
| [`broadcast/recut.py`](../scripts/broadcast/recut.py) | Makes the edited video of a stream's recording from its plan |
| [`broadcast/filmtalk.py`](../scripts/broadcast/filmtalk.py) | Makes a filmed test into a video with the conversation beside it, from its plan |
| [`broadcast/overwrite.py`](../scripts/broadcast/overwrite.py) | Changes words of the conversation in a stream's recording |
| [`broadcast/twitch.py`](../scripts/broadcast/twitch.py) | Twitch details |
| [`youtube.py`](../scripts/youtube.py) | YouTube details |
| [`testmode.py`](../scripts/testmode.py) | Keeps tests off air |
| [`movesound.py`](../scripts/movesound.py) | While on, records the microphone and the webcam pointed at the mount for every `mount.py` move, on one clock: the board's orders, the counts read during the move, loud moments in three bands placed by the nearest count, and when the picture shows the tube moving; recordings under a size cap; `on` expires |
| **Simulation and project tools** | |
| [`simulator.py`](../scripts/simulator.py) | Pretend mount, camera and sky |
| [`planning/pretendsky.py`](../scripts/planning/pretendsky.py) | What the pretend camera sees: a target's real stars (Gaia) and its light from the DSS2 survey, fetched once and kept in the demo |
| [`planning/pretendmoon.py`](../scripts/planning/pretendmoon.py) | The Moon and Jupiter for the pretend camera, from NASA's maps, as they are at that hour |
| [`planning/pretendland.py`](../scripts/planning/pretendland.py) | The roofs, wall and lamp round the pretend telescope: landmarks, a skyline, the Dec slack |
| [`pretendkit.py`](../scripts/pretendkit.py) | The demo's filter wheel, motor focuser and security camera; in true view (`simulator sky --true-view on`) the camera films the tube itself, with the motors heard |
| [`planning/demo.py`](../scripts/planning/demo.py) | Made-up data |
| [`tour.py`](../scripts/tour.py) | Records the README's tour |
| [`release.py`](../scripts/release.py) | Makes a release |

`ty` is the one command over them. `console/` is the application's page, `firmware/` the focuser's, `programmes/` the discovery fields, `schemas/` the JSON shapes, `.claude/` Claude Code's hooks, skills and agents.
