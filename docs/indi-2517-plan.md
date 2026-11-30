# INDI #2517: the Alpaca server is found, then dropped

Status: **dropped by the owner, 30 November 2026: someone has it on their own fork.** No INDI code has been written and nothing has been
sent to INDI or to anyone named here. INDI is on GitHub, so a pull request would be under the owner's GitHub name.

Issue: https://github.com/indilib/indi/issues/2517 (25 October 2026, by hcomet, who found the cause and
proposed the fix). audiomath confirmed it on 21 November. Upstream's `master` was read at `a972e49f5` (29 November).

## The fault

`indi_alpaca_server` offers INDI telescopes and cameras to Alpaca programs. In
`DeviceManager::handleManagementRequest()` (`drivers/alpaca/device_manager.cpp`), the reply to
`GET /management/v1/description` has `"Value": "INDI Alpaca Server"`, a string. ASCOM's published
API (`AlpacaManagementAPI_v1.yaml`, `DescriptionResponse`) makes `Value` an object of four strings:
`ServerName`, `Manufacturer`, `ManufacturerVersion`, `Location`.

ASCOM's own discovery code (`AlpacaDiscovery.cs` in ASCOMLibrary) was read: it asks for
`apiversions`, `description` and `configureddevices` in that order and converts each reply to a class.
A string cannot become the description class, so the exception skips `configureddevices` and the devices are
never listed. That fits both reports: Conform Universal's conversion error, and NINA and
SharpCap stopping before `configureddevices` (audiomath's Wireshark capture). Reported, not run by us.

**Reach.** In `master` and in release 2.2.5. It has been there since the server was added
(#2273, September 2025). Going by the discovery code, it affects programs that use ASCOM's
discovery; entering the address by hand was not looked at. TelescopeYoke's own `alpaca.py` asks only
for `configureddevices`, so it isn't affected.

## Has anyone fixed it?

**Not upstream. Yes, on one person's fork, unsubmitted.**

- **The fork:** branch `dam-alpaca` of https://github.com/damianofasoli/indi, commit `245f77599`
  "Fixed Alpaca discovery by server description", **written 15 September 2026**, before the issue. It sets the
  four fields, with version "." and location "Not set". It is one commit in a branch of more than 50
  that reworks the telescope bridge (about 2,400 lines added), 103 commits behind `master`, with no tests. The
  author has no pull request or comment on indilib/indi that a search found.
  Whether they mean to submit it is **unknown**.
- **The issue:** open, unassigned, no milestone; its timeline is one label and one comment.
- **Open pull requests:** all 11, by the files they change. None touches `drivers/alpaca/`. Four edit
  `test/drivers/CMakeLists.txt` (#2546, #2550, #2553, #2563), a likely small conflict.
- **Closed and merged:** those updated since 1 October that touch Alpaca files (up to 250 looked at):
  #2554, #2555 and #2561 are the client drivers, not this server. #2501 (closed) changed this
  file but not this reply. Searches for the endpoint, `ServerName`, "Alpaca discovery" and
  "alpaca server" found nothing else.
- **Branches:** none of indilib/indi's contains `ServerName` in this file.
- **History:** only the original commit and one of 18 October (numbering) changed the file.
- **Forks:** of 458, the newest 100 and most-starred 40 were listed; 16 had been pushed to since 25 October. Up to
  40 branches of each were searched. Only `dam-alpaca` has it. Other forks, and unpushed work, can't be ruled out.

## Before any code: ask

The fork's author got there first, so the first step is a comment on #2517, which needs the owner's go:

> I'd like to send a small pull request for this, with a regression test: the four fields
> from the original report. @damianofasoli has the same change in their `dam-alpaca` branch; if you'd rather
> submit it, please do, and I'll leave it. I use an AI assistant (Claude) to write code and will say so in the
> pull request.

Wait three days. Write nothing public before that. If the author or a maintainer says they have it, stop. With no answer,
go ahead and credit hcomet for the fix and the branch as earlier work. The code is written from the
issue and the API, not copied from the branch.

## The fix

```cpp
        json response =
        {
            {
                "Value", json::object({
                    {"ServerName", "INDI Alpaca Server"},
                    {"Manufacturer", "INDI"},
                    {"ManufacturerVersion", INDI_VERSION},
                    {"Location", ""}
                })
            },
            {"ClientTransactionID", clientTransactionID},
            ...
```

with `#include "indiversion.h"`. The reporter's example has "1.0" for the version, which is
what `setVersion(1, 0)` says; `INDI_VERSION` needs no upkeep and tells a user which release they have.
`Location` is empty, as the reporter proposed: Conform notes it as INFO, not an issue, and no site is
published. **`json::object` is needed**: without it, a list of pairs is easy to get wrong in this library.

**Left alone:** the other management replies; the request path and transaction IDs; the device bridges;
discovery itself (the UDP reply is reported correct). `drivers.xml` says 0.1 for this driver and the source 1.0:
INDI's rules ask for a version bump when behaviour changes, so both become 1.1, and the mismatch is mentioned.

## Showing it works

INDI's `AGENTS.md` (read 30 November) allows AI-written work and requires, for a fix, a test that fails
before and passes after. (Tests are allowed for upstream work; none goes into TelescopeYoke.)

1. **Reproduce first**, on unfixed `master` on the desktop, under `~/telescopeyoke-laptop/`: `indiserver`
   with the telescope and camera simulators and `indi_alpaca_server`, on a private port, then `curl` the
   three management addresses. **If `Value` is not a string, stop and report.**
2. **A GoogleTest**, `test/drivers/test_alpaca_server.cpp`: builds the server's sources except
   `indi_alpaca_server.cpp` (which starts a driver), calls the public `DeviceManager::handleAlpacaRequest()`
   with a made-up request, and checks `description` (object, exactly four keys, all strings, name and
   version not empty, transaction ID echoed, error 0, JSON type), and that `apiversions`, `configureddevices`
   and an unknown address reply as before. Whether these sources link without the server file is **not yet
   tried**: if not, the test starts the built server on 127.0.0.1 instead. It must have its own `main()`.
   The description case must fail on unfixed code, by putting the old line back.
3. **The same `curl` after the fix**, the other two replies compared with before (transaction counters aside).
4. **A real Alpaca client:** ASCOM's .NET library, or its Conform Universal, run on Linux on the
   desktop against the simulators, before and after: the server's devices listed only after. If it won't run
   there in 30 minutes, leave it and say "not tested with a client". NINA and SharpCap are Windows programs:
   not required.
5. INDI's other driver tests, and `scripts/check-codestyle.sh` on the changed files. No warnings.

No mount or camera is involved: the change is to a network reply, and the simulators are INDI's.
Logs are kept, and the reproduction is run before the fix is compiled.

## Sending it

Branch from `master`, one commit, subject "Alpaca Server: return the description as an object
(#2517)", a Testing section as `AGENTS.md` sections 5.3 and 9 ask, saying what was automated, what was
not tested, and that it was made with Claude. No documentation change (nothing new for the user to set).
Fork and pull request on GitHub, after review here and on the owner's go. Recheck the issue, open
pull requests and the fork branch just before. Recent outside pull requests there
were merged in 0 to 6 days (14 looked at; those merged only).

## Time and stopping

About two hours of work, after the wait. Stop and say so if: someone has it; step 1 doesn't reproduce;
building INDI takes over an hour of fighting dependencies; or the test needs changes to the server's structure.

## Questions for the reviewer

1. Is asking on the issue first, and waiting three days, right given the fork branch?
2. `INDI_VERSION`, or the driver's own "1.0" as reported?
3. Is the version bump in both places right, given they already disagree?
4. Is anything missing from the test?
