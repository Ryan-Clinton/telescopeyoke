# Why the rules are as they are

The rules themselves are in AGENTS.md, CLAUDE.md and CLAUDE.local.md, as
short as they can be. The stories behind them are kept here, so they are
not lost and not loaded into every session (3 December 2026).

## Testing: banned 4 November 2026, lifted 1 December 2026

**The owner lifted the ban on testing on 1 December 2026** ("this has been a
lot of change so im authorising the lift on the testing ban"). The owner
had removed every test and CI run on 4 November 2026, for these reasons:

- **A. It takes too long.** The suite took about 15 minutes, and every
  commit waited on it.
- **B. Claude cannot be trusted not to run it on every commit.** It was
  told to stop 13 times between 21 October and 4 November 2026 and kept
  bringing it back in a narrower form each time, ending at 814 tests and
  11 minutes for one change.
- **C. It never caught anything.** Of 300 GitHub runs from 23 October,
  226 failed, almost all on the tests themselves (style, the clock, the
  Windows install, bookkeeping), and none was found to have caught a real
  fault before a night. The real faults were found on the telescope, by
  the people at it, and by code reviews.

A change gets `ruff check` on the files it touches, and is proven on the
telescope and recorded in `docs/validation.md`. The telescope's own
protections (the camera's cooling ramp, the mount's limits, dry runs and
motion lock, calibration refusals, fail-closed checks) are not testing and
stay. A change to how the mount moves is still tried in the demo first
(safety invariant 4), once, for that change.

