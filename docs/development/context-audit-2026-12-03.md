# What the agent carries: measured, 3 December 2026

An audit before any change, at the owner's request. Sizes are bytes on
disk; tokens are estimated at about 4 bytes a token.

## Loaded in every session, before any work

| File | Bytes | ~Tokens | What it is |
|---|---|---|---|
| `AGENTS.md` | 24,803 | 6,200 | the map, safety invariants, conventions, and their histories |
| `CLAUDE.md` | 6,842 | 1,700 | Claude's additions; imports AGENTS.md |
| `CLAUDE.local.md` | 3,753 | 900 | the owner's conventions (not in git) |
| memory `MEMORY.md` | 6,092 | 1,500 | the memory index, which has grown into rules |
| `~/.claude/CLAUDE.md` | 628 | 150 | shared across projects |
| **Total** | **42,118** | **~10,500** | |

On top of this: the skill list (14 descriptions), the hooks' briefing at
session start, and the system prompt.

## Put in front of the agent with each message (hooks)

| Message | Bytes added |
|---|---|
| about the mount ("the mount is not moving") | 1,883 (rig block, jobs) |
| about the sky ("is it clear tonight") | 1,612 (satellite, airports, radar) |
| not about the sky ("clearly this is wrong") | 1,612: **sky.py matches "clearly"** |
| neither ("thanks") | 0 |

In a long night at the telescope that is 2-3 KB a message, most of it
the same as the message before. Tonight's pasted reviews mentioning the
camera got the rig block and the sky report each time.

## Read only when needed

| Where | Bytes |
|---|---|
| memory topic files (6) | 71,822 (`at-the-telescope.md` alone 28,226) |
| `.claude/skills/*/SKILL.md` (14) | 54,291 (one loaded per task) |
| `.claude/agents/*.md` (6) | 11,013 (subagents only) |
| `docs/agents/*.md` | 143,213 (`commands.md` 55,046, `owner-jobs.md` 21,297, `owner-rig.md` 18,646) |

## How long the sessions run

This session: 7 compactions, a 36.8 MB transcript. The morning's session
(9cb8e9e2): 3. Others in the last week: 5, 4, 2. Each compaction keeps a
summary and loses the detail; tonight's wiring account (10:18, another
session) never reached a file and was lost to this one.

## Duplicates and contradictions found

1. **A stale copy of `CLAUDE.local.md` in the memory folder**
   (`memory/CLAUDE.local.md`, 3,185 bytes): it lacks tonight's rule on
   attended moves. Two places for one file's rules.
2. **The testing ban's history is told four times**: AGENTS.md (a
   section with reasons A-C), CLAUDE.md, CLAUDE.local.md and MEMORY.md.
   The rule now is three lines: `ruff check`, tests allowed, prove on the
   telescope.
3. **`owner-rig.md` says "no thrust bearings fitted"** (16 November) and
   "a thrust bearing fitted after all" (30 November) in its history, and
   "taken out again" (3 December) in "As it is now". The history is right
   as history, but nothing marks it superseded where it is read.
4. **The power was recorded ambiguously** on 24 November ("a lead between
   the mount and the SV241"); the owner's account (supply → SV241 → mount)
   was given in another session on 3 December and not written down until
   asked. Fixed in 6994133.
5. **MEMORY.md carries rules** (Dec, the 183M, shopping, releases) that
   are also in AGENTS.md, CLAUDE.local.md or owner-rig.md. An index that
   is loaded every session has become a fourth rule book.
6. **The output rule** (no grep or tail on live hardware output) was in
   memory and told to the agent several times while `mount.py` itself
   printed advice to use `grep --line-buffered` (removed in 192682f; now
   refused by the guard).

## Recommendations (none made yet)

1. **One home per current fact.** Rig: owner-rig "As it is now" only.
   Owner's conventions: CLAUDE.local.md only. Shared rules: AGENTS.md
   only. MEMORY.md back to an index (one line a topic, no rules).
2. **Delete the memory folder's copy of CLAUDE.local.md.**
3. **AGENTS.md to about 150 lines**: each safety invariant and convention
   as its rule, the incident that caused it moved to a short "why"
   reference (docs/development/), not deleted. The testing section to
   three lines.
4. **Hooks inject only what changed**: the rig block once a session (and
   again only when the block changes), the sky report only when the
   message is about the sky (fix "clearly" and similar matches).
5. **owner-rig.md's history** marked as history under one heading, after
   "As it is now".
6. Not touched: night records, scientific results, evidence, the safety
   hooks and the code's own refusals.

Expected effect: the every-session load from ~10,500 tokens to about
6,000, and the per-message injections roughly halved in a long night.
That is less than the conversation itself uses; the larger gain is one
place to look for each fact, so the agent stops finding two answers.

## Done the same evening (after the review approved it)

- Memory: the stale `memory/CLAUDE.local.md` deleted; MEMORY.md 6,092 →
  4,120 bytes (testing, setup order, mount moves, Dec, the 183M and the
  releases taken out: each kept in its one home).
- AGENTS.md: the testing section is its rule (8 lines); the story moved to
  `docs/development/why-the-rules.md`. CLAUDE.md and CLAUDE.local.md point
  to it instead of repeating it. Every-session load 42,118 → about 38,400
  bytes. AGENTS.md's other histories are not yet moved (owed).
- Hooks: sky.py no longer takes "clearly" or "clear the job" for the sky;
  rig.py gives the rig block at the start of a session and after every
  compaction (SessionStart fires then), and with a hardware message only
  when this session has not had the block as it now stands.
- owner-rig.md: the older sections are headed as history, "As it is now"
  holding where they differ.
