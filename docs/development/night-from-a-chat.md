# A night started from an ordinary chat

[Operate from a chat: the guide](../chat.md) · [Safety](../agents/safety.md) · [Roadmap](../roadmap.md)

**The owner wants a chat to be able to work a real telescope, the public connector included** (31 December 2026). The code allows it:
a chat permitted at the telescope's computer, while the telescope is armed there. Until that day the code refused it on a real telescope until a night
with no agent had run whole. That condition was the agents' own, not the owner's or either directory's, and it is gone. What it was
guarding against was looked at case by case instead: [what stands between a chat and the mount](#what-stands-between-a-chat-and-the-mount).

**Shown so far:** whole nights on the pretend telescope; on the real one, each thing asked step by step, and not yet a plan that finishes with the chat closed ([1 January 2027](../validation.md#1-january-2027-the-real-telescope-worked-from-browser-chats)).

**The aim:** say "tonight's imaging, M33 first, use the clear spells, park when
finished" to Claude or ChatGPT on a phone, close it, and go to bed, with no
coding agent running at any point.

## What is there, and what is not

| Needed | Today |
|---|---|
| A chat signed in, reading the telescope and the night's plan | works |
| A plan run from step to step, with waits for cloud, and parked at the end | `schedule.py`, on real nights. Ekos's Scheduler has run on simulators only, and takes over the imaging steps in the [roadmap's order](../roadmap.md#handing-work-to-established-software) |
| The evening's setup: mount link, clock, cooling, focus, polar measurement, home | `./ty nightsetup` does it, with the order, the checks and the second tries an agent used to make. On the pretend telescope only so far, by itself and from a chat |
| A step that fails, put right or passed over | partly: the schedule retries and goes on, but faults have been mended by an agent. The six steps marked failed on 26-27 December are explained [below](#the-six-failed-steps); their mends have not met a real night |
| A chat's way to give, start, pause and stop a plan | `nightorder.py`, and the tools below for a chat permitted at the laptop. Shown on the pretend telescope only |
| Everything else an evening asks for: a move, a focus, the bolts, darks, a fault, a picture | `chattools.py`, [below](#the-rest-of-an-evening). Shown on the pretend telescope only |

So the chat's tools are the smaller part. Without the setup as one command, a
chat could start a plan on a telescope that is not cooled, focused or aligned.

### The six failed steps

From that night's [schedule](../nights/2026-12-26/schedule.md) and
[guiding](../nights/2026-12-26/guiding.md):

- Tabby's star, 20:08: the guide camera stalled and PHD2 stopped.
- IC 405, 20:34 and 20:40: PHD2 stopped guiding; one of them was left running
  by a schedule runner that had gone.
- NGC 281, 20:13 to 20:17: put off and stopped by the agent, not a fault.
- The Flaming Star, 21:02: a dither did not settle, then the agent stopped it.

Mended on 27 December: a step stopped on purpose is not tried again, a second
try goes first and only for the minutes left, a stalled guide camera has its
driver restarted, and stopping the runner stops its step. These pass their tests
and the demo. Step 2 is what shows whether they hold.

## In order

1. **The setup as one command**, `./ty nightsetup`: the
   steps of `docs/agents/setup-routine.md`, each checked by `./ty readiness`,
   tried again only when something has changed, and stopped with the reason on
   the phone where it cannot go on. Useful with or without a chat. **Built; in
   the demo it has gone through whole, and met cloud, soft focus, the camera
   unplugged, the polar axis and home out, and an emergency park. Not yet on
   the real telescope.**
2. **A night with no agent**, started at the laptop. This shows what an agent
   has been putting right by hand, before a chat is added. **Run in the demo
   on 31 December, setup and park in separate runs** ([validation](../validation.md)): `./ty nightorder prepare`,
   `arm` and `start`, or the schedule with `./ty nightsetup` first and
   `./ty schedule end` last. Not yet on the real telescope.
3. **The chat's tools**, in the demo and then on the telescope. **Built, and used
   on the real telescope under the sky on 1 January 2027.** The application's Welcome screen has the buttons for linking, permitting and arming.
4. **The proof:** a whole night begun from a browser chat, with no Claude Code
   or Codex running: setup, imaging, cloud, a fault recovered from, and parked.
   **Done in the demo on 31 December**, by Claude and by ChatGPT
   ([what was shown](../validation.md#31-december-2026-whole-pretend-nights-from-browser-chats)).
   On the real telescope, each thing asked step by step worked on 1 January 2027; the plan left with the chat closed stopped at its first aim. Next: the gears'
   slack no longer taken for a mount that does not turn ([jobs owed](../agents/owner-jobs.md)), then [the clear-sky test](chat-sky-test.md)'s row 6 again.

## The tools

They speak of targets, amounts and the night's state, never of `schedule.py`'s
steps, so that Ekos's Scheduler can take the imaging over behind them with
nothing to change in a chat or its connection.

| Tool | What it does |
|---|---|
| `prepare_night` | takes targets, filters, minutes or good frames wanted, and order; answers with the plan in full and what was refused. Changes nothing. It checks as it goes, so there is no separate validate |
| `start_night` | starts a prepared plan by its number, one made another day too: what stands in the way is worked out again for tonight's sky. It waits a few seconds to see the schedule come up, and is an error with the reason (`NIGHT_NOT_STARTED`) where it does not. Asked twice, it answers with the night already running and starts nothing |
| `change_night` | swaps the steps still queued for a newly prepared plan |
| `pause_night`, `resume_night` | a pause ends the exposure cleanly, queues what the target is still owed and stops the mount's tracking, the picture being stacked apart from it, so a long hold brings it no nearer a limit. Not resumed by the morning, the night is ended and parked. A night that stopped for a fault is resumed the same way once it is put right, the step that failed first |
| `get_night_state` | armed or not and why; the night step by step, and its state: starting, running, waiting, paused, failed or stopped, with the reason; the last night, completed or ended; and a park asked for: requested, in progress, parked, or not parked and why |
| `stop_night` | ends the night in the usual order: park, then warm the camera. Answers at once with its task's number |
| `park_now` | the emergency park, at once. The same |

### The rest of an evening

The requests of thirteen December nights were read through, with the software work left
out, to see what a person really asks for. `chattools.py` answers them: one table of
tools, each naming the project's own command, the values it takes and how far it
reaches. `./ty chattools` lists them, and `./ty chattools --missing` lists every
command no chat reaches, with the reason; a test fails when a command is in neither.

| What for | Some of the tools |
|---|---|
| Setting up a new telescope | `get_setup_progress`, `find_equipment`, `record_answers`, `change_setting` |
| The evening's setup | `set_up_night`, or step by step: `check_focus`, `help_hand_focus`, `autofocus`, `measure_polar_alignment`, `find_true_home` |
| A telescope N.I.N.A. runs | `get_nina`, `run_nina_sequence` (the person's own, as it is open there); `prepare_night`, `start_night`, `go_to`, `stop_mount` and `park_now` go through N.I.N.A. by themselves |
| Moving it | `go_to`, `point_at`, `nudge_axis`, `go_home`; `stop_mount` always |
| Imaging | `image_target`, `take_picture`, `change_filter`, `guide_here`, `take_calibration_frames`, `get_camera_cooling` |
| The sky, and faults | `get_cloud_report`, `get_rain`, `find_fault`, `get_task` |
| Pictures and results | `finish_picture` (Siril), `get_picture`, `get_light_collected`, `get_night_results` |
| Science | `patrol_field`, `watch_star`, `find_transits`, `find_transients`, `get_candidates` |

How far each reaches is its level: *read* is open to any connected chat; the rest only
to one permitted at the computer; what uses the camera or moves the mount needs the
night armed as well. The watches for rain, cloud and bad frames only look and warn, so
they need no arming. A move is tried with `--dry-run` first, and a refusal there ends it. What
takes minutes runs as a job the chat looks in on, so nothing stops when it is closed.
`./ty nightorder arm --indoors` arms the camera, focuser and wheel alone, for darks by day.

**No tool takes a command.** A step in the schedule holds the program it runs,
so passing a chat's steps through would let it run anything on the laptop. The
chat gives targets and amounts; the laptop makes the commands from those.

## Who may do what

- **Off until turned on at the telescope's computer**, and a separate
  permission: a chat connected to read stays reading only until
  `./ty chatlink permit ID` is run there for that one connection. It is kept and
  checked on the laptop, so neither the chat nor the relay can give it.
- **Armed at the laptop**, for a night (`./ty nightorder arm`) or for every night (`arm --standing`), once the
  telescope is recorded outside. Not armed: a plan can be prepared, not started. A
  chat cannot arm it.
- **Arming is a record of its own**, not the record that the kit is out: that one
  stays until the person says the kit is in, through a restart and the night's
  end. Arming ends at the night's end or a set hour, when the kit is
  in, when the laptop restarts, and at once when it is turned off at the laptop.
  A standing one ends only by `disarm`, and holds only while the kit is recorded outside.
  When it ends, a night already running goes on; no chat can start or change one.
- Once armed, starting and changing a plan within it need no further approval.
  Stopping and parking never need any, armed or not.
- A plan is started through the setup's own checks (`./ty readiness`): a chat
  has no way to skip one.
- The altitude, meridian and Sun limits, the motion lock, the dry runs, the
  cooling ramp and one command moving the mount at a time stay where they are.
  No tool reaches them.
- Every start, change, stop and park is told to the phone, saying which chat.
- `./ty chatlink revoke` ends a chat's access. It does not stop a night.

**What this adds to the risk.** Whoever runs the relay, or gets into the
chat account, could until now only read. Once a chat is permitted they could, as that chat, start, change or stop a night
and point the telescope while it is armed, within the limits. Text from elsewhere in a chat could also
mislead it into asking. None of them could pass a limit, run a program, or move
a telescope that is not armed, except to park it.

## What stands between a chat and the mount

Each way a chat could do harm on a real telescope, what stops it, and what shows that. The tests are `tests/test_chattools.py`,
`test_nightorder.py`, `test_hold.py`, `test_publicdoor.py` and `test_chatlink.py`.

| What could go wrong | What stops it |
|---|---|
| A chat nobody meant to let in | It needs a one-time code from the telescope's computer, then a permission for that one connection, then arming. Each is a separate act there |
| It points at the Sun, the ground or the tripod | The same limits as for anyone: every aimed move is planned against them, dry-run first, and planned again as it is made |
| It passes something that is run as a program | It gives names and numbers, checked against a pattern. **Found on 31 December:** two settings are the names of programs (`solver.program`, `camera.driver`), so a chat could have named another. A chat may now change only the settings in `chattools.SETTABLE` |
| It moves the site, so that the Sun limit is worked out for somewhere else | The same: the site, the mount's link and speed, and the focuser's travel are set at the computer only |
| It is closed after a GoTo, and the mount tracks on into the tripod or the morning Sun | **Found on 31 December:** nothing did; the night-end guard ends only a night that has imaged. Before every move a chat asks for, `./ty nightorder hold` is running, or the move is refused. It looks every two minutes. It sends the telescope home after two hours with nothing asked, or ten minutes before a limit; it stops it where it is if the kit has been covered. A stop or a homing that cannot be seen to have worked is a fault: it stays open, is tried again, is told to the phone again (after 15 minutes, then less and less often) and refuses a chat every move but home, until the mount is seen still. The ten-minute guard starts the watch again if it is lost, for as long as the telescope is not seen home. It goes on through a night, a job or another command that has the mount, a night a chat starts included, and ends only when the telescope is seen still. **Its first version took a telescope pointing somewhere else for somebody having it:** that can as well be a fault, so it is told, watched on and stopped at a limit. Past the hour angle's limit it is stopped at the second look, whoever has it; near the Sun it is sent home if it was a chat's alone, and otherwise told; only low, after ten minutes. A telescope no chat pointed is watched the same way, found by the ten-minute guard. If the guard cannot start it again, the phone is told and a chat may only send it home. **Found on 31 December, in the first version:** the watch gave up on a telescope that would not go home; and it ended as a night began, though a night can give up before it parks. Arming, and each move, is refused where that guard is not working |
| The computer restarts as a request is being done, and the relay gives it again | **Found on 31 December:** it would have been done twice. A request that acts is written down before it is done and never done again |
| The mount's counts are wrong (a slipped clutch, a stall) | Once that is suspected no chat may move it until home is recorded. A person at the computer still may. From a chat, home is recorded only while armed, with the mount still, and not where the mount's own count says the tube is elsewhere. While the mount is in doubt it is not recorded from a chat at all. `confirm_pointing` takes one picture where it stands: where the stars bear the count out within 2°, the doubt is over; where they do not, home is recorded at the telescope's computer, by somebody who can see the tube |
| It loosens a protection | The least altitude, the skyline's margin, the use of the skyline and the check of small moves can be made stricter from a chat and never looser |
| It says the kit is indoors, so that the watch ends | Refused while a telescope a chat pointed has not been seen still |
| Two things move it at once | One command holds the mount; a running night, or a schedule made at the computer, has it, and a chat is told so |
| Arming left over from earlier in the evening | It ends at its hour, with the night, when this computer restarts, and when the kit is covered or put away. Recording it outside again does not bring it back |
| The chat, the internet or the relay goes in the middle | Nothing waits for them. A night parks at its end; a single move is held as above |
| It is asked to stop | `stop_mount`, `stop_night` and `park_now` need no arming |

**What is left.** The guard is a timer of the owner's Ubuntu (`./ty schedule guard --install`), and starts when its owner signs in: after a restart with nobody signed in, it waits. If the telescope's own computer dies while the mount tracks, no
program on it can stop the mount, whoever moved it ([below](#if-the-telescopes-own-computer-dies)). And a chat can be nudged by text it has read into asking for a move: within the
limits, on a telescope its owner has armed.

### If the telescope's own computer dies

A mount told to track goes on, 15 degrees an hour, until it is told to stop or loses power. What can stop it then depends on what is there, from
the makers' and projects' own documents (31 December 2026; none of it has been tried on a real mount here):

| The setup | The computer dies while tracking |
|---|---|
| TelescopeYoke on the mount's motor board (Wi-Fi or an EQDirect lead) | **Nothing stops it.** Sky-Watcher's motor command set has no time limit and no watchdog: tracking lasts until a stop |
| Through the SynScan handset | **Nothing stops it.** The handset's height limits are for its slews and GoTos, and it has no timed stop |
| EQMod or another INDI driver on the same computer | **Nothing stops it.** EQMod's limits and INDI's Watchdog die with the computer |
| The INDI server on a second, small computer at the mount, its Watchdog on | The Watchdog can park the mount when the first computer falls silent. If the second one dies, nothing does |
| Power to the mount through a switch that opens by itself unless it is kept being told not to | The mount stops where it is, whatever died. The only one that rests on no computer, and it loses where it was pointing |

What TelescopeYoke can promise by itself, then, is narrower: while its computer runs, the mount is watched and sent home, and after a restart the guard
finds it again. How long there is before the tube meets something
depends on where it was pointing: hours from the meridian, minutes near a limit. The help page says so to anyone who permits a chat.

### The first moves on a real telescope

About ten minutes, indoors, the owner beside it. `./ty nightorder arm --trial` is for this: the telescope stays recorded as indoors, it is armed for one
hour and for single moves only, and a night cannot be started.

1. Permit one chat, then `./ty nightorder arm --trial`.
2. In the chat: "where is the telescope pointing?", "nudge Dec by 3 degrees", "go home". The owner says which way it turned.
3. "Point north-east, 50 degrees up", then "nudge RA by 3 degrees". Then point somewhere else, and "stop" while it is moving: it stops, and says so.
4. Ask for something below 20 degrees and, by day, something near the Sun. Both are refused and nothing turns.
5. Take the arming away and ask for a move: refused. "Park it": it goes home.

**It passes** when every move is the one asked for, both refusals turn nothing, and the stop is felt to be prompt. Kept: the chat, the lines of
`./ty chatlink log` and the owner's words, in [validation](../validation.md).

Outside under a clear sky, with the telescope already set up, the half-hour version is [the clear-sky test](chat-sky-test.md), with the prompts to type.

## If the connection goes

Nothing in a night waits for the chat, the relay or the internet once it has
started. A chat does not wake by itself, so faults go to the phone, and the
schedule's own rules decide what happens until someone answers.
