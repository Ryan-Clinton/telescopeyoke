# Waiting to be prepared for INDI and KStars

The one list of what is still to go to INDI or KStars. Every session adds what it finds here. Begun 1 January 2027 from
[that day's review](../audits/kstars-ekos-migration-2027-01-01.md) (a record, not kept up) and what had been added since.

**A line here starts nothing.** The owner decides when `upstream-preparer` runs and on which line, by asking for it by name
([how it works](../agents/upstream-submission.md)). No session, job or finding starts it because something is listed.

**To add one**: a line in the table for its project, with what is wrong, where the detail is, and what it waits for. The detail goes on
[INDI's page](offering-to-indi.md) or [KStars's](offering-to-kstars.md), never here, and where the two differ, that page is right.
**When it is sent or dropped**, its line comes out: what was sent is `./ty offer list`.
**Never here**: anything an attacker could use, or a report sent in private ([bug hunting](../agents/bug-hunting.md), "The ledger").

## INDI

| What | Detail | Waits for |
|---|---|---|
| The Inbuilt alignment plugin is not given the mount's type or the sync points when it is chosen | [page](offering-to-indi.md#the-inbuilt-alignment-plugin) | **being prepared**, 1 January 2027: the agent's one trial; then the owner |
| EQMod forgets a goto's direction, so its backlash setting does nothing after it | [page](offering-to-indi.md#eqmods-backlash-setting-a-gotos-direction-forgotten-found-1-january-2027-waiting-to-be-prepared) | put here by the owner; preparing; the real mount's test before it is sent |
| The Altair driver: the cooler's start, failed readings, a temperature asked for too soon | [page](offering-to-indi.md#the-altair-driver-the-cooler) | the texts' last reading; who watched the camera; no offer record begun |
| The same driver: a camera unplugged | the same | goes after the cooler, whose test it uses |
| The same driver: readout speed and set temperature in the header | [page](offering-to-indi.md#two-settings-missing-from-the-frames) | goes after the cooler |
| The same driver: a camera this user may not open is said to be connected | the cooler's page, `c3ef51f` | goes with the three above |
| INDI core's temperature ramp: asked twice, cut off, or going on after a reconnect | [page](offering-to-indi.md#a-temperature-asked-for-as-it-connects) | preparing, as a request of its own; the cooler no longer needs it |
| The Starlight Xpress wheel that lost its power | [page](offering-to-indi.md#the-filter-wheels-driver-a-wheel-that-lost-its-power) | a person at the wheel, five minutes; offer `indi-wheel-lost` begun |
| EQMod "This is home" | [page](offering-to-indi.md#where-the-driver-piece-stands) | a time agreed with INDI's maintainers; C5 on the mount |
| The mount's own limits: hour angle and the Sun | [page](offering-to-indi.md#the-mounts-limits) | asking INDI first whether they want it in the driver; passed on the real mount (C11) |
| Weather Watcher takes old readings for new | [page](offering-to-indi.md#weather-watcher-how-old-a-reading-may-be) | preparing |
| A frame's header can give another exposure's time (cameras with a guide chip) | [page](offering-to-indi.md#a-frame-that-says-anothers-exposure-found-30-december-2026-not-begun) | the change and its test: neither begun |
| Finding home is given up when tracking or a direction button interrupts it | `find-home-interrupted`, [page](offering-to-indi.md#where-the-driver-piece-stands) | preparing, as a report and not a change: this mount has no home sensors |
| A filter wheel is left without the kernel's driver when INDI lets it go (`hid_close`) | [page](offering-to-indi.md#the-filter-wheels-driver-a-wheel-that-lost-its-power), its end | the change: not begun, and it would mend a clean disconnect only |
| The myFocuserPro2 driver says connected after its focuser's USB came back under another name | [what was seen](../validation.md) | finding out whether it is the driver's or INDI core's; not looked into |

## KStars

Detail for each: [the table on KStars's page](offering-to-kstars.md#where-each-piece-stands).

| What | Waits for |
|---|---|
| The Scheduler connects a lost device again, and keeps to its limit of tries | a rebase, a build and its tests again; the owner trying it |
| The polar alignment triangle is wrong in the southern hemisphere | the owner's word |
| The polar correction's timeout is not checked after a failed solve | its test run with and without the change (owed job `drift-checks`) |
| The polar alignment assistant turns the mount after Stop | the owner's own try |
| A refocus waits for the stars | a night of the owner's with it on |
| Light frames without stars are taken again | goes after the refocus wait; a night with it on |
| True Home | EQMod "This is home" first ([what is left](true-home.md#left-to-send-it-which-is-not-development)) |
| Align syncs the mount to its last solution after a slew was refused | inside True Home now, with no test of its own; whether it goes alone is not looked into |
| Drift in the polar correction | `drift-checks`, then S4b on the mount; after the triangle |
| Learned bolts | **on hold**, the owner's decision of 30 December 2026 ([handover](learned-bolts-handover.md)) |
| Polar alignment asked for over D-Bus | not written ([roadmap](../roadmap.md#ekos-scheduler-on-simulators)); a proposal first |
| A reason given when a capture sequence ends, not only "aborted" | not written (the same place); a proposal first |

## The bug hunter's findings

`./ty bughunt list` has them, each with how far it was checked. They are not copied here. One is given a line above when the owner wants it taken further.
