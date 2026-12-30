# A night started from an ordinary chat

[Ask from a chat](../chat.md) · [Safety](../agents/safety.md) · [Roadmap](../roadmap.md)

**A design, 30 December 2026. Nothing here is built, and a chat can still only
read.** It changes a safety rule (`AGENTS.md`, rule 2: what a chat elsewhere
reaches has no motion), so it waits for the owner's word.

**The aim:** say "tonight's imaging, M33 first, use the clear spells, park when
finished" to Claude or ChatGPT on a phone, close it, and go to bed, with no
coding agent running at any point.

## What is there, and what is not

| Needed | Today |
|---|---|
| A chat signed in, reading the telescope and the night's plan | works |
| A plan run from step to step, with waits for cloud, and parked at the end | `schedule.py`, on real nights. Ekos's Scheduler has run on simulators only, and takes over the imaging steps in the [roadmap's order](../roadmap.md#handing-work-to-established-software) |
| The evening's setup: mount link, clock, cooling, focus, polar measurement, home | each is a command; the order, the checks and the second tries are an agent's, by the `nightly-setup` skill. **No one command does it** |
| A step that fails, put right or passed over | partly: the schedule retries and goes on, but faults have been mended by an agent. On 26-27 December six steps are marked failed |
| A chat's way to give, start, pause and stop a plan | not built |

So the chat's tools are the smaller part. Without the setup as one command, a
chat could start a plan on a telescope that is not cooled, focused or aligned.

## In order

1. **The setup as one command**, run by the schedule as its first step: the
   steps of `docs/agents/setup-routine.md`, each checked by `./ty readiness`,
   tried again where that is known to help, and stopped with the reason on the
   phone where it is not. Useful with or without a chat. In the demo first.
2. **A night with no agent**, started at the laptop. This shows what an agent
   has been putting right by hand, before a chat is added.
3. **The chat's tools**, in the demo and then on the telescope indoors.
4. **The proof:** a whole night begun from a browser chat, with no Claude Code
   or Codex running.

## The tools

All of them call `schedule.py` and `emergencypark.py`. When Ekos's Scheduler
takes the imaging steps, it does so behind the same tools.

| Tool | What it does |
|---|---|
| `prepare_night` | takes targets, filters, minutes or good frames wanted, and order; answers with the plan in full and what was refused. Changes nothing. It checks as it goes, so there is no separate validate |
| `start_night` | starts a prepared plan by its number; one that has changed or grown old is refused |
| `change_night` | swaps the steps still queued for a newly prepared plan |
| `pause_night`, `resume_night` | ends the exposure cleanly and holds, tracking within the limits; the night's end still parks it |
| `stop_night` | ends the night in the usual order: park, then warm the camera |
| `park_now` | the emergency park, at once |

**No tool takes a command.** A step in the schedule holds the program it runs,
so passing a chat's steps through would let it run anything on the laptop. The
chat gives targets and amounts; the laptop makes the commands from those.

## Who may do what

- **Off until turned on at the telescope's computer**, and a separate
  permission: a chat connected to read stays reading only, and one that may run
  the night is signed in again with a new code.
- **Each night is armed by hand, at the laptop**, by the person saying the
  telescope is outside (a button in the application, or `./ty kitwatch --out`).
  It ends when the night does or the kit is in. Not armed: a plan can be
  prepared, not started. A chat cannot arm it.
- Once armed, starting and changing a plan need no further approval. Stopping
  and parking never need any, armed or not.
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
