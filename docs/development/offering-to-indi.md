# Offering a change to INDI: what they expect

Read from `AGENTS.md`, `CONTRIBUTING.md` and `README.md` of INDI's `indi-3rdparty` (master 381aa43, 27 December 2026). Theirs are the
rules and they change: read them again before offering anything (<https://github.com/indilib/indi-3rdparty>). For KStars see
[offering-to-kstars.md](offering-to-kstars.md); the pieces are in [bolt-guide.md](bolt-guide.md).

## The change
- [ ] One logical change on their newest master, following the driver's own patterns.
- [ ] Every command to a device comes from the maker's protocol or a real log, named in the pull request; never a guess.
- [ ] Nothing moves or powers up on connecting, loading settings or polling. Failure, abort and timeout are handled.
- [ ] Properties are never removed, renamed or given another meaning. INDI's standard ones first.
- [ ] **The driver's version goes up with any change in behaviour**, the same in the driver and its XML.
- [ ] No warnings; every driver that shares the code still builds.
- [ ] Style: `scripts/check-codestyle.sh FILE origin/master` (`ASTYLE_BIN=~/kstars-dev/astyle-env/bin/astyle`). It looks at the whole function
      or class touched, so old faults there count.
- [ ] A licence line in every new file, with its real author.

## Tests
- [ ] An automated test without the device, seen to fail without the change; a private server, port and settings folder.
- [ ] **A person's test on the real device, that version, before the pull request is opened**, for anything that changes what is sent to it.
      A simulator does not count. Never "tested on hardware" unless a person did it and said so.
- [ ] The request states: model, firmware, connection, computer, INDI version, what was done and seen, and what was **not** tested.

## Documentation
- [ ] A request to `indilib/drivers-docs` (our clone: `~/kstars-dev/drivers-docs`) for anything a user sees, with the page's `version`, and the
      two requests linked. No user documentation in the driver's own folder.

## The pull request
- [ ] Title begins with the driver (`indi-eqmod: ...`). Description: what was missing and why, the changes, the source of the commands, the
      version, and Testing with automated, hardware and not tested kept apart.
- [ ] AI help is said. Our `Claude-Session` link comes out. Opened only on the owner's go.

## Where the driver piece stands
"This is home" (`set-home` in `~/kstars-dev/eqmod/up`), 27 December 2026: checked against this list. The request, with the test on the mount
as a table, is `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. Left: that test, on the owner's mount.
