---
name: investigate
description: Run an engineering investigation on the telescope or its software to a defensible answer (fixed, or shown not fixable). Use when the owner sets an engineering objective (backlash, guiding, focus, tracking, a camera or plate-solve fault, photometric scatter, false candidates), or when an approach has failed and the next must be chosen.
---

# An investigation

The charter (`docs/charter.md`) applies; this is how its points 5-8 are done.

1. **Record it.** `./ty jobs --objective "QUESTION, or shown not fixable"
   --criteria C1 C2 ... --contingency cloud "..." --tag WORDS --mode
   engineering`. Criteria are measurements ("a timed reversal each way
   under 30 s, guiding steady after"), not steps.
2. **Name the unknowns.** Write each assumption the fix rests on and how it
   could be wrong (a direction, a sign, a unit, a side of the pier, a
   setting really in effect). Write the competing explanations for what
   has been seen.
3. **Cheapest decisive test first.** For each unknown: what one-minute
   measurement on the real kit or in the logs settles it? Run those
   before anything that spends clear sky. Prefer the test whose result
   would change what you do next.
4. **Make the schedule say it.** Put the tests in the schedule ahead of
   anything that does not serve the objective; defer the rest
   (`schedule.py defer`, `skip`, `move`). Clear sky goes to tests that
   need stars; under cloud, the owner's fallback, the logs, the code.
5. **Read each result against the criteria.** `./ty jobs --evidence` with
   the figures; `./ty jobs --review "C1 ...: what it shows" --next "the
   next test"`. A result that contradicts an assumption reopens step 2.
6. **Failed?** Change a variable before trying again (speed, side, star,
   order, the method). Two failures the same way: stop and look at the
   evidence (AGENTS.md). Then the fallback, then another approach.
7. **Finish.** `./ty jobs --objective-close met "the evidence"` or
   `blocked "what blocks it, what was tried"`. Write the result where the
   project keeps results (`docs/nights/DATE/`, `docs/validation.md`), and
   tell the owner the answer first.
