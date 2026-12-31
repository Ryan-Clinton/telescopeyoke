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
motion at all. A chat elsewhere (`chatlink.py`) may ask for a move once its owner has permitted that chat and armed the telescope, both at this
computer; the move is then a command of its own, with every check here, and `chatlink.py` refuses any in its own process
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
the mount whoever moved it. Rule 1 is a convention: nothing in the code can tell a person's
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

## Planned: approval that an agent cannot grant itself

For a chat elsewhere it is built: a permission for that one chat and arming, both given at the computer, stand before its use of the camera and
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
