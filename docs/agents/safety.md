# Safety

## Rules

1. **No approval asking.** What the person asks for, and every slew of the
   night's plan, goes at once after its dry run.
2. **Check first.** `ty mount goto NAME --dry-run --json` says what would
   happen and applies every limit, with no hardware involved.
3. **Never weaken a limit to make a request succeed.** Report the refusal.
4. **Never remove `MOTION_LOCKED`,** and never work round it.
5. **`stop` is always allowed.**
6. **The handset must be set up** after every power-on. `mount.py` refuses
   otherwise (`HANDSET_NOT_SET_UP`).
7. **Never point near the Sun.**

## What enforces them today

The limits, the lock file and the handset check are in `mount.py`, in
`Mount.may_move` and the plan every aimed move passes; a change to them is
tried in the demo against `simulator.py` and proven at the telescope
(`docs/validation.md`). Automated tests cover pieces of this, with the motion lock and
the night's end among them; they are no substitute for either. The web API and the MCP server offer no
motion at all until it is permitted here (`./ty chatlink permit local`). A chat elsewhere (`chatlink.py`) may ask for a move once its owner has
permitted that connection and armed the telescope, both at this computer; the move is then a command of its own, with every check here, and `chatlink.py` refuses any in its own process
([what stands between a chat and the mount](../development/night-from-a-chat.md#what-stands-between-a-chat-and-the-mount)). The control console (`console.py`) offers motion to a person
at this computer only: it listens on `127.0.0.1`, needs a key made at
start-up, shows the dry-run plan and moves only on that plan being
confirmed, and makes the plan again at the moment of confirming. It runs
`mount.py` and the other scripts as they are, so the limits and the lock
apply unchanged. A program on the same computer running `mount.py`
itself gets the same limits and lock, and while another command is moving
the mount its moves are refused (`MOUNT_IN_USE`: one command, with the
children it starts, holds the mount from its first move to its end). The lock
is read before a move and all through it: created while a GoTo, home, a
centring turn or steering is going, it stops that move. It does not reach
tracking with no command running, PHD2's pulses or another INDI client
(`docs/roadmap.md`, "The mount's limits"): `./ty mount stop` is what stops
the mount whoever moved it. A telescope recorded outside and left tracking by any of them is found by the ten-minute guard, and from then on looked
at every two minutes until it is still: past the hour angle's limit it is stopped. Tracking near the Sun is told and not stopped, as the Sun comes
nearer to a tube that stands still. Rule 1 is a convention: nothing in the code can tell a person's
request from an agent's own idea when both run the same command.

**A pretend run is kept off the real kit; it is not a complete sandbox.** Several sessions work on one computer, often with the camera cold, and Ekos ends
every `indiserver` it can see as it starts a profile. `ekospolar.sealed` gives a pretend run its own processes, network, mounts,
session D-Bus and home, and hides the desktop's runtime folder, the USB and serial devices and `/dev/hidraw*` (how the filter wheel is opened). It checks first, from inside, that
its processes, network and mounts are its own, and starts nothing if any is shared. `./ty ekossim seal` tries it: throwaway programs and servers outside are attacked from
inside by name, number, group and address, and the seal is ended in three ways. With no seal the same attack gets through, so a
pass means something. What of this computer it can still reach: the system D-Bus (`/run/dbus/system_bus_socket`), and through it
the system's own services as far as this user may ask them; a serial lead or filter wheel plugged in while a seal is up, and device files other
than USB, `ttyUSB`, `ttyACM` and `hidraw`; the disk, which is shared (a pretend run keeps to its own home by its own code); and the
computer's load. Nor does it cover a KStars somebody starts without it, which only rule 6 of
`AGENTS.md` forbids.

**Weather is advice, not protection.** `clouds.py` and `rain.py` choose
when to observe and warn the house (`alert.py`); nothing here closes a
roof or covers a telescope. A telescope left out unattended needs its own
local protection, and TelescopeYoke should obey it, never stand in for it.

## When something fails

The rule is in [AGENTS.md](../../AGENTS.md), "When something fails". This is every stop in the code that outlasts the command that made it, and what
opens it. Gone through on 1 January 2027: a person's word opened the first, and now a look does.

| What is shut | What opens it | A person? |
|---|---|---|
| The cooler, after a fault of any kind | by itself once in 12 hours: closed ten minutes, its USB power cut, its cooler seen to be off (`altair.seen_off`), then cooled slowly and watched. Or `./ty keeper clear`, which makes the same look | no |
| ...a second fault in 12 hours | `./ty keeper clear --because WHAT`: what was found to cause it and what was changed, kept in `cache/cooler-faults.jsonl`; the same look | no |
| ...a third | twelve hours, or `--hands WHAT`: what a person did to the kit itself. The camera has run away again and again in one night, and each time is a chance of frost on its sensor | only for work on the kit |
| ...a cooler not seen to be off | nothing but its being seen off. Where a driver will not let go, the lights and the phone call for the 12 V lead: no software here can cut it | for the lead |
| A step of the night that failed three times | the night goes on with the next; two such steps running end the run and call somebody | after two |
| A night whose runner was lost | goes on by itself, three tries | no |
| The mount, its count in doubt (a clutch slipped, its power lost) | the stars (`./ty mount confirm`, `sync`), or home recorded. Indoors or under cloud only somebody who can see the tube knows | where no star shows |
| A large swing in a room nobody here has seen | somebody who can see it, or the security camera | yes, unless the camera shows it |
| `MOTION_LOCKED` | the person who made it; no code makes one | yes |
| A job stopped by hand | it was meant: never started again by itself, and never counted as a fault | theirs |
| The same command failed twice in 40 minutes | `--new`: what is different this time | no |
| Work put down as waiting on a person | refused without `--tried` (`./ty bg NAME --later`), and shown to every session where an old one lacks it | no |

What an agent writes after `--because`, `--hands`, `--new` or `--tried` is not checked by anything: it is there to make the question be asked, and for whoever reads
it next. What protects the camera is the look, the count, the ten minutes and the watch on every cooling, which take no words.

## Where each limit comes from

A restriction protects somebody or something from a named harm, or it is the owner's word. One that is neither is not kept: agents add no rule
that makes the telescope wait for a person ([AGENTS.md](../../AGENTS.md), "Autonomous by default"). Gone through on 31 December 2026.

| Restriction | Where it comes from | Now |
|---|---|---|
| 40° from the Sun, and 20° on the way to a place | eyes and the camera | kept; the way there is new, as only its end was checked. A move home is never refused |
| Hours from the meridian | the tube meets a tripod leg: measured on one rig, 7.5 h | 7.5 h there and never more anywhere; 6 h where nobody has measured it |
| 20° up | the picture; and the tripod was measured clear only down to 21° | kept for aimed moves; the watch over a telescope no chat pointed does not stop it for being low |
| The motion lock | a person makes it; no code does | kept, and never lifted by an agent. A fault that can be put right makes a doubt (below), not a lock |
| Handset set up, home recorded, the Dec motor's way seen once | demonstrated faults | once a rig or a power-on, not once a night |
| One command moves it; stop always works and is read back; a dry run first | demonstrated faults | kept: none waits for a person |
| A connection is permitted here | secure sign-in, which both directories ask for | once a connection, not once a conversation; kept till taken back |
| Arming | the agents' design | a night's, or a standing one given once. Never from a chat; but with a standing one, a permitted chat's record that the kit is outside is what brings it into force, and the phone is told |
| A chat's telescope is sent home after two hours unasked | the agents' choice, against one forgotten in the cold | two hours where nobody says; `track_hours` with the GoTo asks for up to 12, and a limit still ends it sooner. Only for what a chat pointed by itself; no night, plan or other command is ended by it |
| The watch | the owner's mount tracks until told to stop | whoever pointed it; ends only when it is seen still |
| No move while the count is in doubt | a clutch that slipped 50° unnoticed | the stars can end it: `./ty mount confirm`, nothing moved. A count they show to be wrong still needs home recorded with the tube there; so does a small move that did not turn the tube, which the stars cannot tell from one that did |
| Rain warns, never parks | the owner, 26 December 2026 | kept |
| Cooling and warming a degree a minute | the camera | kept |
| 12 targets; 5 minutes at the least, 20 for a star; 10 hours at the most; a plan good for 12 hours; a pause for 2 | nothing: agents' guesses | gone. 100 targets is what one message holds; a pause lasts till morning |
| No night resumed after a restart | arming ended with it | under a standing arming it goes on by itself, in the same night's dark, three tries at the most, and only with the mount still tracking: one that lost its power has lost its place. Otherwise the phone is told, as it is after a restart on the EQMod link, whose INDI server went with the computer |
| No chat moving a mount on Windows | the guard was Linux's | the same guard by Task Scheduler. Not yet run on Windows, nor any mount driven there |

**Still true:** nothing on a computer that has died can stop the mount, whoever moved it
([what can](../development/night-from-a-chat.md#if-the-telescopes-own-computer-dies)); and the guard starts when its owner signs in, unless
Ubuntu is told to start it without (`loginctl enable-linger`), which is theirs to choose.

## Planned: approval that an agent cannot grant itself

For a chat elsewhere it is built: a permission for that connection and arming, both given at the computer, stand before its use of the camera and
mount. Real chats have tried it on the pretend telescope, and none yet on a real one. Arming there is an ordinary command, so it holds
against a chat elsewhere, not against an agent working on the same computer. The design, for when motion is ever offered to agents through
MCP: a small daemon owns the serial port and holds `motion_armed_until`;
arming is only possible from a local, human-facing action (a key press at the
laptop, or a confirmation on the handset), never through the agent interface;
an unarmed request returns `MOTION_APPROVAL_REQUIRED`. A `--yes` flag or an
`arm` command that the agent can run itself is not a safety barrier and must
not be added. Arming would authorise the night's plan, not each of its moves.
Once a plan is approved at the telescope, a chat elsewhere could start it and
pause it, and no approval would ever lift a limit. Stopping and parking would
never wait for one. How that would work from a chat, and what it adds to the risk:
[A night started from an ordinary chat](../development/night-from-a-chat.md).
