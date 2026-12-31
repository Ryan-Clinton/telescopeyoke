# For programs and AI agents

[Back to the README](../../README.md)

Everything a person can read, a program can read too, in one stable shape.
Start with [AGENTS.md](../../AGENTS.md); the details are in the pages beside this one.

```
./ty capabilities                         # what is connected, allowed and locked
./ty status                               # mount, camera, imaging run, system
./ty context                              # a short plain-text briefing for an agent
./ty mount goto M27 --dry-run --json      # what a move would do, without moving
```

- **`--json`** on `mount.py`, `doctor.py` and `tonight.py`, and always from
  `ty`. Every answer is the same envelope: `schema_version`, `ok`, `command`,
  `timestamp`, `data`, `warnings`, `errors`. The shapes are JSON Schemas in
  [`schemas/`](../../schemas/).
- **Error codes that stay put**, such as `MOTION_LOCKED`,
  `TARGET_BELOW_ALTITUDE_LIMIT` and `HANDSET_NOT_SET_UP`, each saying whether
  retrying can help and what to do instead.
- **`--dry-run`** on every command that moves the mount: the same checks, the
  planned move and any warning (such as the tube swinging over the pole), and
  the hardware is never opened.
- **Web API**: `GET /api/v1/status`, `/capabilities`, `/night`, `/targets`,
  `/target/NAME`, `/session/current` and `/context` on the status page's port.
- **MCP**: `./ty mcp_server` over stdio; setup in
  [mcp.md](mcp.md).

The web API and the MCP server are read-only: they can report, plan and
simulate, and cannot move the mount or start the camera. Moving the telescope
from an agent means running `mount.py`, with the same limits as a person and
for what a person has asked for or a night plan they agreed.
[`evals/`](../../evals/) holds the situations an agent should handle well. Automated tests cover pieces
of the interface ([what the last full run showed](../validation.md#current-conclusions)).

## Also

- `./ty observing` (also `/api/v1/observing` and the MCP tool
  `get_observing_state`): sky, focus, tracking and the imaging run in one
  snapshot, with a note naming the likely cause when quality falls: wider
  stars with a steady count point at focus, fewer stars at cloud or dew,
  less round stars at tracking or wind.
- `--json` on `shoot.py`, `focus.py`, `solve.py`, `restack.py`,
  `horizon.py` and `panorama.py` too. Progress goes to stderr; stdout carries one envelope at
  the end.
- `shoot.py NAME --dry-run` and `horizon.py --dry-run` say what would happen
  without touching camera or mount.
- Every MCP tool publishes an `outputSchema` built from the files in
  `schemas/`.
- Claiming a find: [claiming.md](claiming.md). The software alerts the
  person and fills the report; an agent fills the Transient Name Server's
  form in the browser and stops for the person
  to press send.

## A person and an AI, together

**A person sets the objective; the agent plans the night and runs it; code
decides what is safe to move.** An AI agent can read
everything the observatory knows, plan a night, run it and change the plan as
the evidence changes ([An AI-operated night](../ai-operated-night.md)), and
investigate a candidate: fifteen skills hold the routines (setup at the
telescope, focusing, polar alignment, a discovery night, a claim) and
six specialist agents do focused jobs (vetting a candidate,
researching a place in catalogues, reviewing a
change that moves the mount, analysing a night). What may move is decided by
code that does not depend on the agent: the Sun and altitude limits, the
motion lock, the handset's state, dry runs, moves checked against the
camera, and hooks that refuse any attempt to work round them. The MCP server
and web API are read-only, every agent action is logged, and every move is
one the person asked for, or part of a night's plan they agreed.
[AGENTS.md](../../AGENTS.md) has the detail, and [worked examples](examples.md) show what an agent is asked and what it runs.

Which AI it is matters less than it might seem. The author mostly uses
Claude, through Claude Code. On 28 November 2026 ChatGPT, through OpenAI's
Codex, ran a whole night instead: focus, polar alignment, Tabby's star,
two nebulae in narrowband, and parking
([validation](../validation.md#the-night-of-28-november-2026-run-by-chatgpt-not-claude)).
The protections in the code held for it just the same. What only Claude
Code has are the extras in `.claude/`: the skills, the specialist agents,
and the hooks that refuse a way round the rules before it runs. Any other
agent reads `AGENTS.md` and works through the same commands. Its pictures
that night were poor, so processing without Claude is not yet proven.

It learns from real nights: a transit
that could not be measured became a precision diagnosis, a hold on the same
pixels and a recipe the same day; a colour picture whose filters drifted
apart became a refusal (`FRAMES_APART`) and a fix by morning.

## Which AI agents, and how

- **What drives the telescope:** an AI coding agent running on the
  computer beside it, reading `AGENTS.md` and running the project's own
  commands in a terminal. The code's limits, motion lock and dry runs stand
  between it and the mount whichever agent it is.
- **Tried on real nights:** Claude Code (most nights since October 2026,
  with the hooks and skills in `.claude/`) and OpenAI's Codex CLI (the
  night of 28 November 2026, from `AGENTS.md` alone).
- **Not tried:** Gemini, DeepSeek or any other agent. Any coding agent
  that can read files and run commands should be able to, but none has.
- **Read only:** the MCP server and the web API ([MCP](mcp.md)) let an
  assistant read the state, the plan and the results; they cannot move
  the mount, take frames or write anything.
- **Operated through an ordinary chat** (Claude or ChatGPT in a browser, no coding agent), through
  [the telescope's own link](../chat.md): it has run whole nights on the simulated telescope (31 December 2026);
  a real one it can ask, and changes nothing. Gemini has not been tried.

## Setting it up with an AI agent

```bash
git clone https://github.com/Ryan-Clinton/telescopeyoke
cd telescopeyoke
claude
```

Then ask it to set up your telescope. It looks at what is plugged in
without sending it anything, says for each device whether TelescopeYoke has
driven one like it, has not yet, or cannot, and only then installs and
writes your settings (the `first-night` skill). On Windows, Claude Code's safety hooks
need Git Bash and Python 3.11 or later as `python` or `py`
([Setup](../setup.md#with-claude-code)).

With ChatGPT, run `codex` in the same folder instead of `claude`. It reads
`AGENTS.md`, which sends it to the same setup steps (not yet tried with Codex on a new install), and
set Codex's own approval rules for the routine commands. Without them it
asks before every script.

## The schemas are a public interface

Field names in `schemas/` do not change casually. New fields may be added
under schema version 1.0. Anything that would break a reader raises the version
to 2.0.

- [Skills, agents and hooks](../skills-and-agents.md): Claude Code skills, subagents and safety hooks for these procedures. All built: the hooks and the decision record (`.claude/settings.json`, `./ty agent-report`), `./ty watch-run`, fifteen skills in `.claude/skills/` and six agents in `.claude/agents/`.
