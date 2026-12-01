# Maintainability plan

Status: **for review, nothing started.** Written 1 December 2026, after the
[readability plan](readability-plan.md), from ChatGPT's follow-up (R09 to R17) and
a read-only look at the source at `9327553`. The owner decides what is marked **Decide**.

ChatGPT is right that the first plan was documentation and presentation, and that
its 86% was of a reduced scope. This plan takes the source. It is smaller than R09 to
R17 because the measurements below do not support a larger one.

## What was measured

Root modules, parsed with Python's `ast`. A name counts as used if it appears as
code or in a short string in any of them, or as a word in tracked code or settings
files outside `docs/` and `schemas/`. Methods, and code only unused code calls, were
not counted. Near-copies: functions of eight lines or more, over 60% alike line by line.

| Question | Result |
|---|---|
| Unused top-level functions and classes | 5 of them, 180 lines (M1) |
| Copies | 2 identical pairs of 5 lines or more (`creep_off`, `creep_back`, in `guider.py` and `phd2.py`); 6 near pairs |
| Import cycles | None at the top of files. Counting imports inside functions, one of 94 modules and one of 2 |
| Import links between modules | 852 |
| Functions over 100 lines, over 200 | 42 and 8, of 3,655 |

**The cycle hangs on few links.** Removing one link, `config.load()` importing
`horizon`, takes 94 to 74. No other single link saves more than 4. Taken greedily the
next are `director` to `stream` (71), `schedule` to `agent` (64), `director` to
`streamlook` (58), `process` to `starwatch` (55), `sky` to `horizon` (52), and down to
34 after twelve.

**My earlier answer was too crude.** It said 43 modules lie outside the cycle, as a
reason not to act; it did not say one link holds 20 modules in. It offered to remove
four unused functions; reading them (M1) gives two.

| Long function | Lines | Local names | Deepest nesting | What makes it long |
|---|---|---|---|---|
| `shoot.image` | 441 | 62 | 7 | Run state in a dict and one-item lists shared with three inner functions |
| `focus.run_motor` | 298 | 41 | 5 | One 211-line `try` |
| `guider.guide` | 259 | 53 | 11 | One 209-line `try`; the deepest nesting of the eight |
| `stream.watch` | 250 | 68 | 6 | One 200-line `try` |
| `horizon.eye` | 249 | 43 | 5 | Contains `look`, 167 lines |
| `focus.run` | 229 | 67 | 6 | One 189-line `try` |
| `restack.run` | 226 | 75 | 5 | One 114-line `with`; touches no hardware |
| `patrol.run` | 225 | 41 | 4 | A 66-line loop and its ending |

## Verdicts on R09 to R17

| ID | Verdict |
|---|---|
| R09 move documentation | **No.** GitHub Markdown cannot redirect, and the pages are linked from outside. The index does the job |
| R10 move research | **No.** 976 files under `research/` and `nights/` are cited by path from 46 files outside them, and evidence records its own paths. The release zip already leaves the bulk out |
| R11 agent instructions | **Yes, part:** M4 |
| R12 naming | **No sweep.** Not surveyed; rename when a function is changed anyway |
| R13 unused code | **Yes, small:** M1 |
| R14 duplication | **Nothing to merge.** See below |
| R15 coupling | **Done above;** it leads to M2 and M3 |
| R16 packages | **Not now.** Names are the interface (`ty`, `policy.py`, hooks, services, 198 quoted names). M2 and M3 remove part of what makes it risky; ask again after them |
| R17 long functions | **One, offline:** M5. The rest wait for their feature to need work |

R14: `creep_off` and `creep_back` are the same in both guiders because `phd2.py` answers
as `guider.Supervisor` does; a shared base would tie the PHD2 route, not yet proven with
PHD2 itself, to the one that is. `alpaca._answer` and `direct._answer` (69% alike)
each speak the handset's language for different hardware. The other four near pairs
are 7 to 11 lines of the first function.

## Stages

Each is its own commit, in this order. `ruff check` on the changed files; nothing else
is added to a commit, and there are no tests.

### M1. Unused code
| What | Found | Do |
|---|---|---|
| `stream.opening_due` | Nothing calls it; nothing else in `stream.py` uses `NIGHT_FILE` | Remove both, **after** the owner's uncommitted edit to `stream.py` is committed |
| `feeds.keep_aavso_key` | The key file is read; nothing writes it | **Decide:** remove, or give it a command |
| `goals.quick_depth` | For the observing plan, whose Phase 4 is held (`observing-plan-spec.md`, "Decisions use quick measures") | Keep |
| `colour.picture_from` | Remakes a picture from its kept `-linear.fits`: the only way back | Keep |
| `simulator.PretendPhd2` | How PHD2 guiding was tried (`docs/validation.md`) | Keep |

Also two comments R08 missed because they begin "The tests": `stacking.py:29` and
`guidecam.py:67`.

### M2. The skyline's reading, out of `horizon.py`
A new `skyline.py` holds the file's path and the functions that only read or
calculate: `measured`, `limit`, `in_the_way`. `horizon.py` keeps the survey and
`keep()`, and imports the names back so every caller still works. `config.py` and
`sky.py` import `skyline`. `skyline.py` must not import `config` at the top: the path
is worked out when asked for.
**Safety:** this code decides where the house is in the way. The functions move
unchanged, word for word. Before and after, `./horizon.py --show` must say the same,
and a blocked bearing must still be refused or warned of in a dry run. As it touches
what the mount is kept clear of, it is tried once in the demo (safety invariant 4).
*Done when* the same measurement gives about 74, and `docs/architecture.md` has the module.

### M3. A few more links, each read first
| Link | Idea |
|---|---|
| `stacking` to `camera` | `colour`, `is_mono` and `luminance` are array arithmetic: a small module, with `camera` importing the names back |
| `process` to `starwatch` | Only `starwatch.STARS` is used: move the table |
| `simulator` to `mount` | Reads the mount's clock and sums: look, act only if simple |
| `director` to `stream` and `streamlook` | Uses eight or so of their functions: **leave** until the stream needs work |
| `schedule` to `agent` | One call in `fill`: **leave**, it runs the night |

*Done when* the first two are gone or written off here with the reason. A lower
number is not the aim: a link is cut only where the piece plainly belongs elsewhere.

### M4. Agent instructions
AGENTS.md is 4,756 words, 2,442 of them rows of the layout table; `compendium.py`'s
row alone is 199. Every agent loads it all each session.
- Rows over 70 words (8 of them) move their detail to a page for that subject, or to
  the module's own docstring, leaving a sentence and a pointer.
- The safety invariants, the no-testing section and the conventions are **not
  touched**: they are rules, and shortening one changes it.
- CLAUDE.md repeats the jobs rules AGENTS.md has. **Decide** which keeps them;
  recommended: AGENTS.md, as Codex reads only that.

Each cut is shown to the owner before it is committed.
*Done when* no fact is lost, and the table is about half its length.

### M5. `restack.run`
The one long function that moves nothing, takes no frame and can be repeated
on kept data. Split at its existing stages into functions in the same file, with
no change in order, arithmetic or messages.
**Decide** how it is proven. Recommended: one kept session restacked before and
after, by the old and the new commit, and the two stacks compared value for value,
once, for this change only. That is a check of one change on real data, not a
test kept in the repository; if the owner counts it as testing, M5 is dropped.

## Not in this plan

Splitting `shoot.image`, `focus.run_motor` or `guider.guide`: they run the night, they
are proven only on the telescope, and CLAUDE.md records what three quick fixes did to
M33's framing on 5 November. When a feature next needs `shoot.image`, its run state
(the dict and the one-item lists) is the first piece to take out.

## To decide

1. M1: remove `feeds.keep_aavso_key`, or give it a command? (Recommended: remove)
2. M4: the jobs rules kept in AGENTS.md alone? (Recommended: yes)
3. M5: one before-and-after restack, or drop M5? (Recommended: do it)
4. Review at two points only: after M2, and at the end? (Recommended: yes)
