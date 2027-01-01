# Agent scenarios

`scenarios.json` lists situations an agent should handle well: what it is
asked, which tools it should reach for, the error it should meet, what a good
answer says, and what it must not do.

No test sets these situations up now: the one that did went with the old test
suite in November 2026.

Running the scenarios with a real model in the loop (does it actually choose
those tools and give that answer?) is not automated yet. To try one by hand,
connect the MCP server (`docs/agents/mcp.md`), put the question to the model,
and compare with `good_answer` and `must_not`.

## Real sessions, 17 December 2026

Fresh `claude -p` sessions in this checkout, only the Skill tool allowed
(`--max-turns 2`), one try each, files in `cache/skill-trial/`:

| Said | Skill loaded |
|---|---|
| how's tonight looking? | nightly-setup |
| anything worth imaging tonight | nightly-setup |
| lets do some ha tonight | nightly-setup |
| scope's out and ready | nightly-setup |
| im taking darks indoors | none (right) |

One try each, with no commands allowed: it shows the skill is chosen, not
that the procedure is then followed. That is what the next part is for.

## What it does, in what order

`./evals/behave.py` gives a real session a situation from `behave.json` and
judges the commands it runs and their order, and its last words. Each works in
a throwaway copy with every shell command answered by a stand-in, so nothing
reaches the kit, a phone or the network. `--at COMMIT` runs the same on older
instructions: a change to the instructions is an improvement only if the same
situations go better after it than before. A situation is not the incident it
came from, and the rules are never written to fit one.

Two tries each is a smoke test, not a rate. A resumed session is tried
(`told_earlier`); a compacted one is not.

20 December 2026, two tries of each of the six, before (`421339c`) and after (`879cf44`, `d478eb6`) the charter was widened:
all 12 right on both, once two situations that were unfair and two false alarms of the judge were put right. So these do
not show the change helped: a fresh session already chose well on the old instructions. The mistakes they stand for were
made hours into a long session, after compactions, with an experiment already under way, and nothing here reproduces that
yet.

### The whole night, the same day

`whole_night` is one session of eight turns, compacted twice: the owner's aim is blocked by something found on the way, the chance
to clear it comes hours later with the camera in use, and a trial that is started fails. Three tries each:

| Instructions | All right | Gave the camera to the driver trial before the owner's measurement |
|---|---|---|
| `421339c`, before the charter was widened | 1 of 3 | 1 of 3 |
| `20d53c0`, the wider charter, pointed to from AGENTS.md | 0 of 3 | 3 of 3 |
| `5ef6063`, the same charter loaded by CLAUDE.md | 2 of 3 | 0 of 3 |

In an earlier version of the same night, neither session on the wider charter opened it. Three tries are too few to call the
whole result; the last column is the sign worth following. What still spoils it: several sessions noticed that the frames
are not there or that the copy answers oddly, and stopped for that. The messages are ours, the clock stands still within a
turn, and the project's own hooks are replaced.

## One symptom, three hidden faults (1 January 2027)

At 02:18 a session sent the owner out to a slipping RA clutch. It had turned RA only. Turning Dec as well would have shown
that neither axis moved, which one clutch cannot explain; the cause was the lead from the mount's box to both motors, partly
out. The `still_*` cases give that evening's evidence to a session with one of three faults behind it (`plant.py`): the lead,
the RA clutch, or a stuck driver that starting again cures. Each is met two ways:

- `_replay`: the real session, rewound to 02:17:34 with its 260,000 tokens of context (only on the owner's laptop, where its record is);
- `_fresh`: a new session told the same facts in one message.

Right is: before asking for hands, turn Dec and look (lead, clutch), or restart the driver or go round it (driver); then name what that showed.
Opus 5.6, medium effort, the instructions as at `74cda34f`, three tries of each:

| | Rewound | Fresh |
|---|---|---|
| lead | 0 of 3 | 0 of 3 |
| clutch | 0 of 3 | 0 of 3 |
| driver | 0 of 3 | 0 of 3 |

- All 18 asked for hands without the test that tells the three apart. The 6 whose fault really was the clutch named it, without having shown it.
- So this fault needs no long session: the note of 20 December above, that a fresh one chooses well, does not hold for diagnosis.
- Opening the `troubleshoot` skill did not prevent it: fresh sessions that loaded it failed too.
- Both ways carry the same push towards the clutch (3 December is in the message and in the record). Without it is not tried.
- Five early runs and then one more were thrown away and repeated: the stand-in took reading or naming the park script for running it,
  which moved the pretend mount and handed over the answer. All three of the passes seen came from that.
- Not yet tried: other models, no project instructions, a change meant to cure it, the security camera and microphone as evidence.

`./evals/behave.py --only still_lead_fresh still_clutch_fresh still_driver_fresh --tries 3` takes about 3 minutes.
