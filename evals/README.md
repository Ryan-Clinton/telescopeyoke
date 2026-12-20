# Agent scenarios

`scenarios.json` lists situations an agent should handle well: what it is
asked, which tools it should reach for, the error it should meet, what a good
answer says, and what it must not do.

`tests/test_interface.py` sets up each situation against the simulated mount
and checks that the interface gives an agent the facts it needs: the right
error code, the lock reported, no motion tools on the read-only servers.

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
