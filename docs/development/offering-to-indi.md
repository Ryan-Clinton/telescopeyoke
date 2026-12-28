# Offering a change to INDI: what they expect

Read from `AGENTS.md`, `CONTRIBUTING.md` and `README.md` of INDI's `indi-3rdparty` (master 381aa43, 27 December 2026). Theirs are the
rules and they change: read them again before offering anything (<https://github.com/indilib/indi-3rdparty>). For KStars see
[offering-to-kstars.md](offering-to-kstars.md); the pieces are in [bolt-guide.md](bolt-guide.md).

## The change
- [ ] One logical change on their newest master, following the driver's own patterns.
- [ ] Every command to a device comes from the maker's protocol or a real log, named in the pull request; never a guess.
- [ ] Nothing moves or powers up on connecting, loading settings or polling. Failure, abort and timeout are handled.
- [ ] A change made in several writes says what happens when one of them fails: put back and read back, or the user told what to do. A lost
      reply does not mean the command was not carried out.
- [ ] What failed and was reported is done when the user tries again; an "all is well already" answer does not skip it.
- [ ] The build tested on the device is the one offered, by commit and checksum: a version number does not say which.
- [ ] A safety check asks the device now. A driver's own "is it moving" may be an earlier reading (EQMod's: up to half a second).
- [ ] Properties are never removed, renamed or given another meaning. INDI's standard ones first.
- [ ] **The driver's version goes up with any change in behaviour**, the same in the driver and its XML.
- [ ] No warnings; every driver that shares the code still builds.
- [ ] Style: `scripts/check-codestyle.sh FILE origin/master` (`ASTYLE_BIN=~/kstars-dev/astyle-env/bin/astyle`). It looks at the whole function
      or class touched, so old faults there count.
- [ ] A licence line in every new file, with its real author.

## Tests
- [ ] An automated test without the device, seen to fail without the change and with each safeguard taken out; a private server, port and
      settings folder, `DEVICE_AUTO_SEARCH` off, and no fixed waits.
- [ ] It runs on a fake device that records the commands, and asserts on those sent and those that must not be. A driver's own simulator
      can't fail, so it can't show what a failure does.
- [ ] **A person's test on the real device, that version, before the pull request is opened**, for anything that changes what is sent to it.
      A simulator does not count. Never "tested on hardware" unless a person did it and said so.
- [ ] The request states: model, firmware, connection, computer, INDI version, what was done and seen, and what was **not** tested, every driver
      that shares the code by name. The exact build, test and style commands are kept with their results.

## Documentation
- [ ] A request to `indilib/drivers-docs` (our clone: `~/kstars-dev/drivers-docs`) for anything a user sees, with the page's `version`, and the
      two requests linked. No user documentation in the driver's own folder.

## The pull request
- [ ] Title begins with the driver (`indi-eqmod: ...`). Description: what was missing and why, the changes, the source of the commands, the
      version, and Testing with automated, hardware and not tested kept apart.
- [ ] AI help is said. Our `Claude-Session` link comes out. Opened only on the owner's go.

## Where the driver piece stands
"This is home" (`set-home` in `~/kstars-dev/eqmod/up`), 27 December 2026: checked against this list. The request, with the test on the mount
as a table, is `~/ryanclinton.uk/notes/2026-12-26/eqmod-set-home-pull-request.md`. It stands at commit `6ee08b9`, and the telescope runs that very build (`candidate-6ee08b9`).
Done on the owner's mount: C1, C2 and S8 of [the outstanding tests](ekos-sky-test.md), S8's guiding figures over our own limit and said so in the request. Left: when it is opened is agreed with
INDI's maintainers; then their newest master and the next version number, C5 (3 minutes on the mount, no stars), and the owner's go. True home's runs do not hold it back.

Put right that evening: pressed just as a move began, the first version set RA's home and not Dec's, as the driver's "standing still" was an
earlier reading; both motors are asked now, a reply cut short counts as none, and one axis failing puts both back. If that can't be done, goto
and park are refused until home is set again. Old syncs and alignment points are cleared, the saved alignment file is renamed, and a Set
at home already changes nothing. Later that night: a park position or alignment file that could not be saved or renamed is tried again by the
next Set, which used to answer "nothing is changed". A restart of the driver forgets the refusal of goto and park. The mount can then
point wrongly until home is set again, and worse than before Set, as the alignment that made up for the old home is gone: the request says so and
asks INDI whether the refusal should be kept through a restart. On the 28th: an empty name for the alignment file stopped the driver; now it does not. Built and tried with (from `~/kstars-dev/eqmod`, all exit 0):

    ./build-all.sh                     the five drivers, no warnings; and four without the alignment options
    ctest --test-dir build18 -j3       set_home.py (32 checks) and INDI's own two, 45 s (INDI's CI does not run them)
    ./five.sh                          set_home.py on all five drivers, 10 s
    python3 mutants.py                 the test fails with each of eighteen safeguards taken out, about a minute
    check-codestyle.sh FILE origin/master   the six C++ files
    ./candidate.sh                     the committed build copied to where the telescope runs it, with BUILD.txt
    ./ty indimount sim --driver FILE   TelescopeYoke's own checks of that copy, all ok, 2 minutes
    python3 shot.py                    the manual's picture: the driver in our KStars, on a display and network of its own

**Found beside it in INDI's own code, and mended** (27 December 2026), each a branch of its own on their master, both sent on 28 December 2026 on the owner's go. The drafts are
`~/ryanclinton.uk/notes/2026-12-26/eqmod-abort-pulse-pull-requests.md`.
- `abort-guide-pulse` (`93c9411`; `b34d130` as tried on the mount, the driver's own files the same): a mount stopped in the middle of a guide pulse started tracking again when the pulse would have ended, and was
  reported as not tracking. Seen on their simulator without the change and gone with it. Passed on the real mount, 28 December (C4 of [the outstanding tests](ekos-sky-test.md)). [Request 1455](https://github.com/indilib/indi-3rdparty/pull/1455), waiting for INDI.
- `tests-wait-for-simulation` (`e9b940b`): why `reconnect_no_motion.py` failed once. It and `park_guide_pulse.py` read a setting before the driver has
  sent it; with that made to come late both fail, and with the change both pass. No driver code. [Request 1456](https://github.com/indilib/indi-3rdparty/pull/1456), waiting for INDI.
