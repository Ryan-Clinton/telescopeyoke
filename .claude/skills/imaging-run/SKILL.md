---
name: imaging-run
description: Within nightly-setup: start, watch or switch an imaging run of one target once the setup has the kit outside, its rain watch running and focus checked ("image M31", "switch to M33"). A request to image tonight with nothing set up goes to nightly-setup first.
compatibility: telescopeyoke at the telescope with the mount and camera plugged in, focused
allowed-tools: Bash(./ty onboard *) Bash(./ty mount goto * --dry-run) Bash(./ty shoot * --dry-run) Bash(./ty watch-run --once) Bash(./ty session *) Bash(./ty tonight *) Bash(./ty clouds) Bash(./ty clouds *)
---

# Imaging run

The kit decides the plan (`./ty onboard --no-check`): a colour camera
takes the target in one go; a mono camera with a filter wheel takes it
filter by filter (below). On the owner's rig, `docs/agents/owner-rig.md`
("Imaging") has its figures.

1. The target: what they asked for there and then, or what the evening's
   talk settled (the objective, `./ty jobs`), a fallback where the sky has changed.
2. `./ty mount goto TARGET --solve --dry-run`, then the GoTo itself, which
   with no approval asked.
3. The run, dry-run first (`--dry-run`: it fails if any later GoTo or
   filter change would be refused), then as a job: `./ty bg shoot-TARGET --
   ./ty shoot ...` registered in the schedule (`./ty schedule wait NAME
   MIN PID`), or better added to it (`./ty schedule add NAME MIN --
   ./ty shoot ...`) for `schedule.py run` to start; anything to follow it
   queued at once with `--after shoot-TARGET` (or `:blockN` to start from a block's end). One of these
   shapes, which `shoot.py` keeps apart:

   | Asked for | Command |
   |---|---|
   | until cloud or dawn | `--frames 0 --recentre 8` |
   | N frames | `--frames N` |
   | M minutes | `--minutes M` (no `--frames`) |
   | N good frames | `--accepted N --minutes M` |
   | filters in turn (mono and wheel) | a schedule step for each filter, `--filter Ha --minutes 90`, then `--filter OIII --minutes 120`: the schedule refuses `--blocks` (the owner, 26 December 2026: nothing combined on it) |

   Then what they asked for and the rig has: `--guide` where the rig has a
   guider (`docs/autoguiding.md`: it calibrates itself if it must), with
   `--exposure ladder` or the length they name and `--dither N`; `--gain`
   only to change it from the rig's own (`[imaging] gain`; 1500, the owner's,
   unless set). Unguided, the 2 s
   default unless `--exposure auto` finds the tracking allows longer. Say
   the plan in one line (target, filters and minutes, exposure, guided or
   not, when it ends), then start it. Tell them it is running and they can
   go in.
4. Start the watch as a job, once a night, if `./ty jobs` shows none:
   `./ty bg watch-run --kind service -- ./ty runwatch --follow`, which
   follows every run in turn; its lines reach you through the one `./ty jobs --watch`
   Monitor (start that if this session has none). It prints nothing while
   all is well and a line when frames stop, stop being kept, the share kept
   halves, the stars dim or come back, or the run ends. Tell the person at
   once about each line; for dimming stars, the satellite and the airports
   first (the watch's line gives both and whether they agree; `./ty clouds`
   for the full reports; the airport upwind, by its wind, says what is
   coming), then ask what the sky looks like before saying haze or dew.
   Beside it, once a night: `./ty bg transients --kind service -- ./ty brokers --watch`, which says a bright
   new transient as it becomes public and is up (`URGENT`: interrupt for it); weigh it as the discovery-night skill says.
5. Whether they are inside, asleep or at the telescope makes no
   difference: the night's plan, its target changes and its recovery go on
   within the limits in the code.

## Planning a picture with a mono camera and filters

A picture needs every filter of its palette on one target, with time for
each: on the owner's 183M about three hours for LRGB (an hour or more of
L, 30 to 40 minutes of each colour). Asked for several targets in one
night, give each its minutes and say what that gets: too little of the
colours is a grey snapshot, not a picture (5 November 2026: five targets
in one night gave 34 minutes of M33 in L and 3 to 8 minutes of the rest,
and no colour). `schedule.py end` reports each block's minutes kept
against those planned. A colour camera has none of this: one block.

The filters: `./ty target TARGET --json` gives `palette` when Gary Imm's
Compendium is here (`./ty compendium status`): the palette he gives for that
kind of nebula (SHO, HOO, Ha+RGB or LRGB) and what his class says of its
light. Use it, saying it is his, with its filters as a step each
(Ha, then OIII, for HOO), without waiting for the person to choose (they
can change it); with no palette, LRGB as above. Nothing in the code picks
a filter from it on its own: the plan does.

OIII only in moonless hours (the owner, 12 December 2026): under the Moon take Ha and SII, and put
OIII where the Moon is down (`./ty night`'s `moon_filter` leaves it out when the Moon brightens the
sky). IC 405's OIII was shot at a 75-96% Moon and came out weak and full of gradient.

## Switching target

Stop the run (`./ty run stop`), GoTo the new one at once and start its
run; restack the old one later (`./ty restack SESSION --on desktop`).
Never wait for the old run's stack first.
