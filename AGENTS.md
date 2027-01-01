# telescopeyoke: notes for coding and operating agents

It makes an ordinary Sky-Watcher SynScan telescope smarter by measuring and
correcting the things that normally have to be set up perfectly by hand:
night planning, SynScan mount control, plate solving, focusing and stacking,
on a laptop left beside the telescope. An Ubuntu application, with a Windows
port on which the camera has taken frames but no mount has been driven. `README.md` is the user's guide; this file is the map for
agents. Deeper notes are in `docs/agents/`.

**What a night is for is the person's choice.** On the owner's rig it is
discovery (`docs/discovery.md`): novae in M31 and M33 (`programmes/`),
Tabby's star and exoplanet transits first, pretty pictures in what is left.
Asked how tonight looks, the agent gathers the facts with `./ty plan`, writes
the evening's briefing and puts it on the page before answering
(`docs/night-planner.md`). `./ty outlook` gives the short answer; the research and papers are `./ty research`.
Someone new is asked what they want; their first night is usually first
light on something big and bright (the `first-night` skill).

The skills choose their steps by what a rig has (`./ty onboard`'s kit);
that one telescope's own devices and figures (a 150P on an EQ3 Pro,
Altair cameras, a home-made motor focuser, a Starlight Xpress wheel) are
in `docs/agents/owner-rig.md`. For another rig, `config.toml`,
`./ty doctor --json`, `./ty newhardware` and `docs/hardware.md` ("What to
expect of other equipment") say what it has and what TelescopeYoke can do
with it.

## Testing

The owner's testing policy (3 December 2026), replacing earlier ones:
- The live safety checks and the dry run before every move stay as they are.
- A change to how the mount moves is tried on the pretend mount first
  (rule 4 below), on the pretend clock (`tests/conftest.py`), so it costs
  seconds.
- Tests aimed at the change in hand run without asking, when all of
  them together take under 5 seconds on an observing night, or under
  2 minutes on any other (the owner, 13 December 2026). No re-running, widening, or mending
  unrelated failures during a live session: write it down for daylight.
- The full suite only when the owner says. Suggest it only in a daytime
  session, with the commits since the last full run and the time until
  dark. Cloud in a live session is not daytime.
- No test runs left going unattended or in the background.
- A passing check is not news: say only failures and warnings.
Before a commit: `ruff check` on the changed files. What is proven is proven on the
telescope and recorded in `docs/validation.md`. The telescope's own
protections (cooling ramp, mount limits, dry runs and motion lock,
calibration refusals, fail-closed checks) are not testing and stay; a change
to how the mount moves is tried in the demo first. Why the ban was there:
`docs/development/why-the-rules.md`.

## Start here

```bash
./ty context            # a short briefing: tonight, hardware, imaging run, the motion rules
./ty capabilities --json
./ty doctor --json      # what is installed and connected
./ty doctor --report    # the same as text to post as a hardware report; the site's name is left out
```

Everything runs without a telescope: `./ty tonight --demo`, `./ty serve --demo`,
`./ty mount --demo goto M27`. `./ty app --demo` (or `TY_DEMO=1` before any
command) is the full demo: a pretend mount, camera and sky from
`simulator.py`, with the real imaging and centring code and the hand-focus aid
running on them and every file kept under `demo/`. A guided run in it goes
through PHD2's own simulator, where PHD2 is installed; `./ty simulator sky
--cloud on`, `--unplugged on` and `--focus N` make the faults, and `--nova 13.5` a new star to find. `TY_BENCH_SITE="LAT,LON"` beside it moves its site to where it is dark, or a target is
high up, now: never wait for the sky in a pretend run (`docs/development/set-up-on-real-kit.md`). It has a filter wheel, a
motor focuser, a security camera, roofs and a lamp to use as landmarks, and the Moon and Jupiter as they are that night;
autofocus and the bolt guide run as Ekos's own, on INDI's simulators, sealed off. Not in it: the camera's cooler and EQMod
(`./ty indimount sim`).

## Setting up someone's telescope

For every agent, asked to install, set up or get started ("help me set up
TelescopeYoke for my telescope"):
1. `./ty onboard` first. It says whether this is a new install or one part
   way, and the next step: go on from there, with nothing done again.
2. Follow `.claude/skills/first-night/SKILL.md`, a plain procedure for any
   agent. The owner's rig (`docs/agents/owner-rig.md`) is not theirs, and nor
   are the example's settings.
3. Look before asking: `./ty onboard` lists the USB devices and any KStars/Ekos
   profile here, `./ty newhardware` the serial ports. Then put what was found in
   front of them to confirm or correct, in the talk or on the application's
   Welcome screen (`./ty app`), and ask only for what is missing.
4. Keep apart what was detected, measured, set, and said by them; `./ty onboard`
   says which. `--confirm`, `--goal`, `--experience` and `--equipment` are their word only, kept
   as they say it and before anything is installed: the next session may be another agent.
   A test is passed on its evidence, never because it was run.
5. "Running now" in `./ty onboard` (KStars/Ekos, INDI, PHD2, N.I.N.A.) means it may be
   observing: install nothing and open no device until they say it is free.
6. Install with `./install.sh` (Windows: `install.ps1`), never your own package commands: `--plan` (Ubuntu) says what it
   would add, they say yes, then it is run. `./ty software` and `./ty services` are the lists of
   what TelescopeYoke uses. The person types keys and codes themselves (`./ty services connect NAME`,
   in their own terminal, or the Welcome screen), never into the conversation. The first moves are
   with them beside the mount ("Safety invariants").

## Public home

TelescopeYoke's public home is https://ryanclinton.uk/projects/telescopeyoke/,
where the owner wants its visitors and search traffic (7 December 2026);
GitHub is the source repository only. No second site for it (GitHub Pages
is off), and every "home page" link points there. Working documents may live here;
anything written for an outside audience other than ChatGPT goes on
ryanclinton.uk through its inbox (`~/ryanclinton.uk/POSTING.md`), and links
given out point there (the owner, 8 December 2026).

## Layout

The scripts are in `scripts/` (since 22 December 2026); the root keeps `ty`,
the installers, the project files and each install's data. Every script runs
as `./ty NAME` (`./ty mount status` is `scripts/mount.py status`), which is
how to type them and how the docs give them. On Windows it is `.\ty NAME`, and
`./ty.cmd NAME` from Git Bash (there `./ty` looks for a python3 that Windows' Python does not have). `config.ROOT` is the checkout,
`config.SRC` the scripts' folder.

The full list of modules is `docs/architecture.md`; what an agent needs
to operate each is `docs/agents/modules.md` (a new module gets its line in
both). Which commands move the telescope is below; `policy.py` classes
every command.

A **rig** is one telescope: `TY_RIG=name`, `ty --rig name` or `app.py --rig
name` makes `config.FILE` `rigs/name.toml` and `config.DATA` `rigs/name/`.
With none named it is `config.toml` and the repository root, as before.
`rigs/` is ignored by git: it holds the user's location.

Keeping it tidy (`tests/test_layout.py` fails on a new file at the root):
- a new script goes in `scripts/` with its line in `policy.py`, `docs/architecture.md` and
  `docs/agents/modules.md`; look there first for one that already does the job;
- a replaced implementation is deleted in the same change, with its callers and docs;
- experiments and scratch work stay outside the tracked tree (a scratch folder, or
  `cache/`, which is ignored), and become a command only once they are kept;
- docs change with the code they describe;
- before ending a piece of work, or saying it is tidied, `./ty jobs --left`: what the session still runs, dead
  jobs, unread events, uncommitted files and unpushed commits, read from what is there and not from the chat.
  It is tidied when that list is empty; what must wait has its owner put on it (`--name ITEM OWNER WHY`), and a
  job another session needs is adopted by that session. Fix what you find yourself; none of this needs anyone's approval.

## Safe without hardware

All of `ty` except `ty run` (an order for the imaging run; `ty run status`
only reads) and the
pass-throughs that drive hardware: `ty mount` with a motion command, `ty
shoot` (it re-centres), `ty focus` (the focuser, and `--field` slews), `ty
moon`, and the camera through `ty lucky capture` and `ty collimation`. Anything with `--demo`; anything with `--dry-run`;
`doctor.py`. `policy.py` is the reference: it classes every command.

## Commands that move the telescope

`emergencypark.py` (home, at once), `nightsetup.py` (the evening's setup, not with `--dry-run`), `mount.py goto | point | zenith | home | compensate | directions`, and `shoot.py` (which
re-centres), `ninanight.py start` and `park` (through N.I.N.A.), `patrol.py` (through those two; not with `--plan`, `--analyse` or `--dry-run`), `focus.py --field` (which goes to a bright star to focus on), `polaralign.py`, `polaris.py find` and `align`, `landmark.py check`, `horizon.py`, `indimount.py limits`. `mount.py drift` and `shoot.py --assist` change
a motor's creep rate. `mount.py stop` is always allowed.

## When something fails

The owner, 1 January 2027; for every session and every kind of work (observing, development, tests, backups), not the camera alone.

- **What was asked for stays asked for.** A fault on the way (a driver that crashed, a lead that dropped, a guard that shut something off,
  a test that failed) is part of the work: find it, mend it, go on, with no second go. Only a changed scope or risk is asked about.
- **A command that failed is not a task that can't be done.** Before anything is called blocked, or theirs to do: read the error itself and
  the log, find which part was refused and whether the work needs that part, and try the other supported ways. A backup was said for
  a day, to 1 January, to need the owner's password. The disk took every file; it refused only their dates and owners, which nothing needed.
- **A guard is satisfied by evidence, not by a yes.** A kept fault, a refusal or a lock of ours is lifted by showing that what it guards against is over
  (the cooler seen off, the place confirmed by the stars), through its own command. Never by deleting its file, and never by asking the owner to say so: their yes shows nothing.
  If no command can show it, that is the thing to build. (Not such guards: `MOTION_LOCKED` and a stop, which a person gave and only they lift, and a tool call refused. They stand.)
- **Tries are counted.** Once by itself; again only with the cause found and something changed; after that it stays shut while the
  cause is looked for without the kit. A fault nobody can explain is not retried in hope.
- **One thing stopped stops only itself.** Everything that does not need it goes on, in the same turn.
- **Theirs to do** is only what nothing here can find out or do: hands on the kit, a fact about the room or the kit that no camera or reading
  shows, a password that is really needed, and what is already theirs (spending, publishing, deleting originals). Then say what was found, what
  was tried, and why it needs them, once. An old note that something waits for them is a claim to check, not the state.
- **Storage:** data first, dates and owners second; a copy counts once its contents are checked; nothing is deleted to make room unless
  its copy is proven (`./ty storage`, `./ty backup status`).

What still stays shut, and what opens each: `docs/agents/safety.md`, "When something fails".

## Safety invariants (do not weaken these)

1. **No approval asking.** What the person asks for, and every slew of the
   night's plan, is made at once: dry-run it and, if the dry run passes,
   send it. (A suggestion for a mount nobody has watched move yet: offer to
   say each move first.) A question ("why did you stop pointing north?") is
   answered, not taken as a move; the night's plan goes on as it was.
   When a move or the link fails twice the same way, stop retrying and
   look at the evidence (`./ty mount status`, the last frames) before the
   next try or before asking for hands on the kit. Where the sky is clear
   is what the camera's stars, the airports and the person say, ahead of
   the skyline: `./ty polaralign --clearest --toward BEARING`. Never remove `MOTION_LOCKED`, and never move on
   the example site (`Mount.may_move` refuses every movement, whichever
   command asks, while the lock is there or until config.toml has the
   person's own site; stopping never goes through it). One command moves
   the mount at a time: `may_move` holds it for the first to move it and
   that command's children, and refuses anyone else's move with
   `MOUNT_IN_USE`; never work round that hold either.
   **"Park it" is `./ty emergency-park`, at once and alone**, before any
   reply or other command, whatever the schedule is doing (the owner, 27
   December 2026). When it says NOT parked, tell them there and then.
2. **The web server is read-only, and the MCP server and a chat elsewhere (`chatlink.py`) read until they are given more at this computer.**
   Add no motion, capture or writes to the web server without authentication designed first. The owner wants a chat to work a real telescope
   (31 December 2026). How it is let to is the agents' design, not a decision of the owner's: a connection is permitted once here
   (`./ty chatlink permit ID`; `permit local` for the MCP server) and stays so until it is taken back, through every conversation it holds; and it
   uses the camera or the mount while the telescope is armed here (`./ty nightorder arm` for a night, `arm --standing` for every night the kit is
   out). No tool a chat reaches may do either. It gives targets and amounts, never a command; the limits, the lock and the dry runs are the
   commands' own. Why this is enough: `docs/development/night-from-a-chat.md` ("What stands between a chat and the mount"). Where each
   restriction comes from: `docs/agents/safety.md` ("Where each limit comes from"). One with no origin there is not added.
   The control console (`console.py`) is the one place with buttons, and it
   keeps to its own rules: it listens on `127.0.0.1` only, needs the key made
   when it starts, runs only the fixed commands in its table, and moves the
   mount only after a person confirms a plan. Do not loosen any of those,
   and do not give it a way to listen on the network.
3. **Limits stay in the code:** minimum altitude 20°, at most 7.5 h from the
   meridian (measured clear of the tripod on the owner's rig, 2 November 2026) and 6 h on a rig where nobody has measured it
   (`[mount] hour_angle_measured`, which only its person sets), 40° from the Sun and 20° on the way there, and refusal when the handset is not set up.
   Without a handset (`direct.py`) the same refusals stand in for it: no
   movement until home has been recorded, and no GoTo until a person has
   watched which way the Dec motor turns. When the person says the tube is
   at home, run `./ty mount sethome` for them: their word is the go;
   `./ty mount truehome` records the home `findhome` measured by itself. Never
   answer the Dec direction for them, nor a `ty onboard --confirm` they have
   not given.
   `doctor.py --probe` sends a port only questions that read, and only a
   port a person named: never try ports in turn to see what is there.
4. **Anything that changes how the mount moves is tried first in the demo
   (`--demo`, against `simulator.py`).**
5. **Each install's data stays out of the code:** `config.toml`, `rigs/`,
   `web/`, `frames/`, `cache/`, `calibration/`, `horizon/` are ignored, so
   someone who copies TelescopeYoke never publishes their own site by
   accident. This is a default for other people's installs, not a secret:
   the owner's location is not private (2 December 2026), and their logs,
   frames and evidence may be shared or put
   on GitHub as working records when they ask (as a release when a file is over
   100 MB); anything for outside readers goes on ryanclinton.uk ("Public home").
6. **A pretend run is kept off the real kit** (29 December 2026: a pretend KStars ended
   the real camera's INDI server twice as it cooled). Whatever starts KStars, Ekos, an
   INDI server or a D-Bus of its own for a trial goes through `ekospolar.sealed`, which
   refuses to start unless its processes, network and mounts are its own (what it still
   shares: `docs/agents/safety.md`); never a bare `kstars`,
   `indiserver` or `dbus-run-session` beside the kit. After a change to it,
   `./ty ekossim seal` passes before anything else is run in it.

## Design principles

- **Autonomous by default, within its safety envelope.** A robotic
  observatory, not one someone stays up to watch (the owner, 5 December
  2026). Sky watching, slews, focus, polar alignment measurement, imaging
  and parking run whether or not anyone is at the telescope or watching;
  a person is needed only for hands-on work (bolts, leads). The limits in
  the code stay. Agents add no rule that makes the system wait for a person
  without the owner asking for it.
- **Rain is a warning, never a stop** (the owner, 26 December 2026). Tell the person rain may be coming; never
  park, home or stop a run for it, as a parked telescope gets just as wet and the gap is lost.
  That is about the agent deciding, from a radar or a forecast. The owner saying it is raining, with the kit outside, is their decision: `./ty emergency-park` at once, which parks it and warms the camera (the hook starts it), and one line in reply (28 December 2026).
- **The duty astronomer's charter** (`docs/charter.md`) is how the agent works with the kit, indoors and by day as well as at night: the owner sets the objective, the agent owns the plan and revises it. Read it before giving the kit to anything long, choosing between jobs owed, or explaining a fault; investigations follow the `investigate` skill. Where an older page has the owner agreeing each step, the charter wins.
- **The agent decides, Python executes.** The agent running the night is its
  scientific and operational decision-maker: what to observe, how long,
  when to stop, defer or come back, by the accepted frames and the sky.
  Python carries the decisions out and keeps the safety limits.
  `docs/ai-operated-night.md` has the controls (`schedule.py extend`,
  `shorten`, `goal`, `defer`, `next`), the all-night run watch, and how a
  fresh session takes the night over (`./ty jobs --adopt`).
- **The schedule runs the night.** The night's observing,
  as settled in the evening's talk, goes into
  `./ty schedule` (`add`, `fill`, `wait PID` for a step already running)
  before it starts, and `./ty schedule run` carries it from step to step;
  the agent plans and changes the schedule, not chains the commands
  itself. What the schedule shows is what is happening. Direct commands
  stay for checks, faults and what the person asks for there and then,
  each registered with `wait` when it is observing.
- **Established solutions first** (the owner, 11 December 2026). TelescopeYoke automates astronomy;
  it does not develop astrophotography software. When a picture is poor, or any job overlaps mature
  astronomy software, the first question is how an experienced user would do it with the established
  tools. In order: (1) the application's documented workflow; (2) its tutorials, examples and community
  solutions; (3) ask experienced people (Discord, forums) when it is unclear, the post going out only
  with the owner's go; (4) use that solution and automate it; (5) our own code only when nothing
  established exists and the practical benefit justifies it. Do not benchmark established algorithms,
  reinvent processing methods or try to outdo mature applications. Prefer removing code to adding it,
  established defaults to experimental settings, and practical results to theoretical improvements.
  This binds the developer and the auditor alike; earlier recommendations against it are superseded.
  Pictures: `docs/picture-workflow.md` (Siril's own workflow).
  Three standing rules with it: never restack existing data without a specific, demonstrable reason
  (a change to the finishing is not one: a picture is finished from the existing stacks); never test
  how well established processing algorithms work (ask their developers and users); never solve an
  image-processing problem with new processing code unless the community has no suitable solution and
  the owner authorises the work. Stop only your own job (`./ty jobs --stop JOB`), never by pattern
  (`pkill`) on a machine others share.
- **What is meant for another project is written to that project's rules from its first line** (28 December 2026),
  not reworked for them at the end: `docs/development/offering-to-kstars.md`, `offering-to-indi.md`. Evidence still
  owed holds up offering it and what may be claimed for it, never writing it. It goes out only through `./ty offer`
  (`docs/development/offering-upstream.md`): the checklist, evidence for that very code, a second reader and the owner's go.
  What a test on the kit for it has to bring back, a person seeing or hearing it included, is settled before it is run (`./ty offer test NAME`).
  **What is still to go to INDI or KStars is one list, `docs/development/upstream-waiting.md`**: add what you find there. Listing it starts nothing; the owner says when `upstream-preparer` runs.
  Loosening that takes the owner's word.
- **Small and specific.** Automation for ordinary SynScan gear, not a general
  observatory suite.
- **Small enough to understand.** One person can read the lot. Prefer a few
  clear lines to an abstraction; do not generalise for hardware nobody has
  reported trying.
- **Honest status.** Say what is proven on real hardware and what is not.
- **Runs without hardware.** `--demo` covers everything it can.
- **One implementation, several interfaces.** The CLI, `--json`, the web API
  and MCP all call the same functions.

## Conventions

- Short scripts, plain functions, comments that say why. Match the file you
  are in. No new dependencies without a strong reason.
- Machine output: `--json` gives one envelope (`schemas/envelope.schema.json`)
  on stdout; progress goes to stderr; exit code 0 only if `ok`. Error codes
  live in `interface.py` and are stable. Bump `SCHEMA_VERSION` for any
  breaking change.
- Keep `--demo` working with every change.
- On another computer (the desktop), everything goes under one folder,
  `~/telescopeyoke-laptop/`: `remote/` for `restack.py --on`. Nothing else
  is made in its home folder.
- A job that runs more than a minute is started with `./ty bg NAME --
  COMMAND` (the guard refuses a project command left in the background
  any other way), and what must follow it is queued with `--after`, so it
  starts by itself. `./ty jobs --watch` runs as the one Monitor for jobs,
  and a turn never ends with jobs going and nothing armed to wake the
  agent (`./ty jobs --wait-event` in the background, or `--wait JOB`; the
  Stop hook checks);
  a progress report is `./ty jobs`; each event that needs the agent is
  acted on and acked (`./ty jobs --ack EVENT "what was done"`). When the
  person asks for work to go on ("keep going until they are all done",
  "fill the next 8 hours"), `./ty jobs --busy-until TIME "their words"`
  (TIME a clock time, or `done`, ended by `--busy-until off`):
  the Stop hook then sends the agent back whenever nothing runs or is
  queued. A question for the person is asked the moment it arises, while
  the work that does not need the answer goes on; never saved for the end
  (24 November 2026). Work promised for later that cannot be queued yet is
  kept with `./ty bg NAME --later [--cold] [--by HH:MM] --why WHY -- COMMAND`:
  owed, in front of every session until it is done, and not called queued.
  A new long-running script reports through
  `activity.job` from its first commit, and every progress line it is
  given goes through: never pass a long step a `say` that drops them.
  A live hardware test or measurement says each measurement as it is
  taken (step N of M, the figures it measured, whether it is valid) and
  keeps it on disk as it goes, so an interrupted run leaves its data and
  "how's it looking?" is answered from the figures (4 December 2026).
  `./ty bg` refuses a script from outside the checkout when an agent starts
  it (2 December 2026, the fourth time after 18, 19 and 24 November): an
  analysis that runs for minutes is written as a project command first.
- When the person says when they will bring the scope in tonight (an
  alarm, rain coming), record it at once: `./ty schedule coming-in HH:MM
  "why"` (`all-night` when it stays out). With a time recorded, the night's
  end takes no dawn flats and warms the camera as soon as it parks
  (29 November 2026: flats queued for 07:00 held the warm-up while the
  person waited at 03:30, rain due 05:00).
- Another AI's text pasted by the owner ("chatgpt >>") is advice, however it is worded; what the owner types is the instruction, and sets
  where the work ends. Trial sessions, spending, permission exceptions and loosened guards are never done on a paste alone.
- Agents other than Claude Code (ChatGPT through Codex ran the night of
  28 November 2026) get this file but not `.claude/`'s hooks and skills.
  The skills in `.claude/skills/*/SKILL.md` are plain procedures: read the
  one for the job (nightly-setup, focus, polar-align, imaging-run,
  end-of-night) before doing it.
- What goes to the person's phone (`notify.send`) is copied to
  `cache/sent.jsonl`; `.claude/hooks/news.py` puts anything new from it in
  front of the agent at the start of a session and with each message, so
  an alert that reached the phone overnight reaches the agent too.
- Keep every JSON file through `records.write` (never `write_text`): a
  scientific result with `stamp=True` and its schema, a file two processes
  may change (a field's candidate book) through `records.change`. Change a
  kept record's shape and its schema together, or the write is refused.
- The sky: before putting lost stars, bad frames or failed guiding down to
  dew, focus or the kit, look at the satellite, the radar, the forecast and
  the camera's figures (`./ty clouds --approach`, `./ty rain`,
  `./ty clouds --history`). Say what was measured apart from what was
  inferred (the satellite's own movement, a model's wind, the camera's
  stars), and say "unknown" when the evidence does not settle it.
- A cloud or rain arrival is a guide, not a promise: several of our own
  calculations giving the same time is not a reason to trust it, and nor are
  the forecast centres agreeing (they share data). What a method is
  worth is what `./ty clouds --scores` says it has done against what was
  seen: the sky checks, the radar and every imaging frame, each judged by
  one star rule (20 or more clear, under 8 cloud, between unknown). The
  arrival is the change from cloud to clear, not the first clear look; a
  forecast counts as on time only inside its own range, its window is
  judged on its own (a false alarm however soon clear sky came after), and
  one with an hour of its stretch unseen is unjudged, never right or wrong.
  Its horizon lines set the satellite beside each forecast centre's hourly
  cloud (Meteosource among them from 16 November 2026), against the same looks.
  `--scores 1 --keep` keeps that night's scores with the scoring code's
  commit, run by `schedule.py` itself as the camera is warmed at the night's end, so a later change to the scoring can be told apart
  from a change in the forecasts.
- What is proven on real hardware is recorded once, in `docs/validation.md`;
  the README and the other pages follow it.
- A result added to `docs/validation.md` also gets an entry in
  `docs/results.md` (question, how, result, limits, record) the same day,
  and the public pages that state it are checked against both: the README,
  `docs/llms.txt`, and the
  ryanclinton.uk project page (`~/ryanclinton.uk/project-pages/telescopeyoke.md`,
  posted through the inbox).
- The table of tried hardware is in `docs/hardware.md`, with a short one in
  the README ("Hardware"). The version is in
  `pyproject.toml` and `agent.VERSION`, each release has a section in
  `CHANGELOG.md`, and the download links in the README and the home page
  name the release's zip. `./ty release` checks that all of these agree and
  builds the zip; `./ty release --publish` tags the commit and publishes it.

## More

- What has really been proven on hardware is `docs/validation.md`
  ("Current conclusions"). Never take it from the README's prose, a guide
  or the changelog: they follow it and can lag.

- `docs/agents/commands.md`: every command, what it returns, whether it moves anything
- `docs/agents/state-model.md`: states, error codes, the envelope
- `docs/agents/safety.md`: why the rules above exist, and the planned approval design
- `docs/agents/mcp.md`: the MCP server and the web API
- `docs/agents/examples.md`: worked examples of answering common requests
- `docs/agents/setup-routine.md`: the order to run things in while a person is at the telescope
- `docs/agents/owner-rig.md`: the owner's rig's devices and figures, which the skills read only there
- `docs/agents/architecture.md`, `hardware.md`
