# A night started from an ordinary chat

[Ask from a chat](../chat.md) · [Safety](../agents/safety.md) · [Roadmap](../roadmap.md)

**The owner's go was given on 30 December 2026, in the order below.** Steps 1 to 3
are built and have run on the pretend telescope only. **On the real telescope a
chat can still only read** (`AGENTS.md`, rule 2): the permission is refused there
in the code (`chatlink.runs_a_night`) until a night with no agent (step 2) has
worked.

**The aim:** say "tonight's imaging, M33 first, use the clear spells, park when
finished" to Claude or ChatGPT on a phone, close it, and go to bed, with no
coding agent running at any point.

## What is there, and what is not

| Needed | Today |
|---|---|
| A chat signed in, reading the telescope and the night's plan | works |
| A plan run from step to step, with waits for cloud, and parked at the end | `schedule.py`, on real nights. Ekos's Scheduler has run on simulators only, and takes over the imaging steps in the [roadmap's order](../roadmap.md#handing-work-to-established-software) |
| The evening's setup: mount link, clock, cooling, focus, polar measurement, home | `./ty nightsetup` does it, with the order, the checks and the second tries an agent used to make. On the pretend telescope only so far |
| A step that fails, put right or passed over | partly: the schedule retries and goes on, but faults have been mended by an agent. The six steps marked failed on 26-27 December are explained [below](#the-six-failed-steps); their mends have not met a real night |
| A chat's way to give, start, pause and stop a plan | `nightorder.py`, and the tools below for a chat permitted at the laptop. On the pretend telescope only |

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
3. **The chat's tools**, in the demo and then on the telescope indoors. **Built, for
   the demo.** The button in the application for arming is not.
4. **The proof:** a whole night begun from a browser chat, with no Claude Code
   or Codex running: setup, imaging, cloud, a fault recovered from, and parked.

## The tools

They speak of targets, amounts and the night's state, never of `schedule.py`'s
steps, so that Ekos's Scheduler can take the imaging over behind them with
nothing to change in a chat or its connection.

| Tool | What it does |
|---|---|
| `prepare_night` | takes targets, filters, minutes or good frames wanted, and order; answers with the plan in full and what was refused. Changes nothing. It checks as it goes, so there is no separate validate |
| `start_night` | starts a prepared plan by its number; one that has changed or grown old is refused. Asked twice, it answers with the night already running and starts nothing |
| `change_night` | swaps the steps still queued for a newly prepared plan |
| `pause_night`, `resume_night` | ends the exposure cleanly, queues what the target is still owed and, once that run's picture is stacked (minutes, and up to half an hour), stops the mount's tracking, so a long hold brings it no nearer a limit. Not resumed within two hours, the night is ended and parked |
| `get_night_state` | armed or not and why, and the night running, step by step |
| `stop_night` | ends the night in the usual order: park, then warm the camera |
| `park_now` | the emergency park, at once |

**No tool takes a command.** A step in the schedule holds the program it runs,
so passing a chat's steps through would let it run anything on the laptop. The
chat gives targets and amounts; the laptop makes the commands from those.

## Who may do what

- **Off until turned on at the telescope's computer**, and a separate
  permission: a chat connected to read stays reading only until
  `./ty chatlink permit ID` is run there for that one connection. It is kept and
  checked on the laptop, so neither the chat nor the relay can give it.
- **Each night is armed by hand, at the laptop** (`./ty nightorder arm`), once the
  telescope is recorded outside. Not armed: a plan can be prepared, not started. A
  chat cannot arm it.
- **Arming is a record of its own**, not the record that the kit is out: that one
  stays until the person says the kit is in, through a restart and the night's
  end. Arming ends at the night's end or a set hour, when the kit is
  in, when the laptop restarts, and at once when it is turned off at the laptop.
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

**What this adds to the risk.** Today whoever runs the relay, or gets into the
chat account, can only read. With this they could start, change or stop a night
while it is armed, within the limits. Text from elsewhere in a chat could also
mislead it into asking. None of them could pass a limit, run a program, or move
a telescope that is not armed, except to park it.

## If the connection goes

Nothing in a night waits for the chat, the relay or the internet once it has
started. A chat does not wake by itself, so faults go to the phone, and the
schedule's own rules decide what happens until someone answers.
