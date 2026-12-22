# Mounts: what works, what is planned, and how to ask for yours

[README](../README.md) · [Hardware](hardware.md) · [Validation](validation.md) · [Research notes](research/mount-protocols-2026-10-20.md)

telescopeyoke has driven one mount so far: the author's Sky-Watcher EQ3
Pro, first through its SynScan handset and since then without one. Nothing in it is meant to stay
Sky-Watcher-only. This page says which mounts can be reached and how, in
the order they are planned, and what a tester would be asked to do. The
facts behind it, with their sources and what is still unconfirmed, are in
the [research notes](research/mount-protocols-2026-10-20.md) (20 October
2026).

**Plugged in something new?** `./ty newhardware` notices it without
sending it anything; `./ty newhardware --probe PORT` (or `--probe wifi` for a
SynScan Wi-Fi network) asks it what it is, only reading, writes the report
with serial numbers left out, and gives you the support form filled in to
send if you choose. `./ty newhardware --watch --install` keeps watching from
boot.

**Your mount is not here, or you would test one?** Open a
[Mount support request](https://github.com/Ryan-Clinton/telescopeyoke/issues/new?template=mount-support.yml).
The first thing asked of you only reads: `./ty doctor --report --probe
PORT` asks the port what it is and tells it to do nothing.

## The rule every mount keeps to

The safety checks are above the mount, not inside it: the motion lock, the
Sun, altitude and hour-angle limits, the dry run before a move, the check
that the camera saw the move, the handset's or mount's state before a move.
A new mount is a new way of saying "where are you, go there, stop, turn
this slowly, track"; it never gets a way round the checks. Each one is
proven in steps, with a person beside it: reading only, then one small
move, then a GoTo, then a night.

## Where each family stands

| Family | How it is reached | Status |
|---|---|---|
| Sky-Watcher with a SynScan handset (EQ3/EQ5/HEQ5/EQ6/EQ6-R/AZ-EQ) | the handset's serial protocol, 9600 baud | ✅ EQ3 Pro, firmware 3.35. Same protocol on the rest: wanted, testers |
| Sky-Watcher with no handset: EQDIR lead, the Wi-Fi adapter, the USB socket on the mount (EQ6-R, newer HEQ5), AZ-GTi, Star Adventurer GTi, Wave | the motor board's own protocol (the one EQMOD speaks): serial at 9600, the mount's USB at 115200, Wi-Fi on UDP 11880 | ✅ on the EQ3 Pro: the Wi-Fi adapter (`direct.py`, nights from 19 November 2026) and an EQDIR lead (from 9 December). The rest of the family: testers wanted |
| Celestron with a NexStar hand controller (NexStar SE, Evolution through its controller, Advanced VX, CGEM, CGX, CPC, StarSense) | the same hand-controller protocol family as SynScan: 9600 baud, the same commands for position, GoTo, stop and slow moves | 🗓️ planned first: a small variant of the SynScan class |
| Any mount INDI drives (about 100 drivers: iOptron, Celestron Wi-Fi, Losmandy, 10Micron, OnStep, ZWO and more) | an INDI client for mounts, beside the one already used for cameras | ⚠️ EQMod only: `indimount.py` drives the author's EQ3 Pro through it so that PHD2 can guide (one guided run, 17-18 December 2026). Other INDI mounts: 🗓️ planned |
| Any mount with an ASCOM or Alpaca driver | ASCOM Alpaca, HTTP and JSON on the network: ASCOM Remote on Windows, INDIGO's Alpaca agent on Linux | ⚠️ built (`alpaca.py`, `link = "alpaca"`); tried against ASCOM's own Alpaca simulator (OmniSim 0.4.0, 19 November 2026): GoTo on both sides of the pier, a stop in mid-slew, home, the RA and Dec rates; no real mount yet. Testers wanted |
| ZWO AM3, AM5, AM7 | ZWO's published LX200-based protocol, serial at 9600 or Wi-Fi on TCP 4030 | 🗓️ planned: the first native driver of the LX200 family (OnStep would follow) |
| iOptron, Losmandy Gemini, 10Micron, Avalon, Rainbow, Celestron Wi-Fi (AUX) | their own languages | through INDI or Alpaca, not native drivers |

## The plan, in order

**0. Done now (20 October 2026).** A SynScan handset on firmware 4.39.21
or later is refused: from that version, by Sky-Watcher's release note
(seen only quoted, not yet confirmed), the question this program reads the
axis angles with ("z") answers with altitude and azimuth instead, which
would put home and the limits in the wrong place. The handset's firmware is
read at every connection; a tester with a newer handset would settle it.

**1. Sky-Watcher, the whole family.** The motor-board path already speaks
the right protocol; it needs its transports named and tested: the USB socket
on the mount at 115200 (already a setting: `[mount] baud`), and Wi-Fi on
UDP 11880 (already `link = "wifi"`). Testers: an EQ6-R or HEQ5 on its USB
socket, an AZ-GTi or Star Adventurer GTi on Wi-Fi, any mount on an EQDIR
lead. The first will be the author's own SynScan Wi-Fi adapter on the EQ3
Pro, which has read it (firmware, gearing, position) and, on 16 November
2026 with no tube on, checked the Dec direction and made one GoTo and home
([validation](validation.md)). Steps: the doctor's probe; `./ty mount status`; `./ty mount
directions` with the person watching (which way the Dec motor turns); one
`nudge`; a GoTo with centring.

**2. Celestron hand controllers.** A variant of the handset class with
Celestron's differences: the version answer, the model table, the tracking
mode numbers (3 is southern equatorial on a Celestron and PEC on a
SynScan), the reply timeout, and the axis angles, which come from the
passthrough rather than "z". The doctor learns to tell a Celestron from a
SynScan by its model answer first. Testers: an Advanced VX, a CGEM or CGX,
a NexStar SE.

**3. INDI mounts (Linux).** A mount client on the existing INDI code using
about fifteen standard properties: position and GoTo
(`EQUATORIAL_EOD_COORD` with `ON_COORD_SET` set to slew, track or sync),
abort, park, tracking state, timed guide pulses north-south and east-west,
pier side, time and site. The checks stay in front of it. Testers: anyone
already running KStars/Ekos with an iOptron, a ZWO, a Losmandy or an
OnStep mount.

**4. Alpaca (Windows and Linux).** A client for the Alpaca telescope
interface (`/api/v1/telescope/N/…`: slew, sync, park, abort, pulse guide,
tracking, side of pier), finding the server by Alpaca's discovery broadcast
(UDP 32227). It reaches every ASCOM driver through ASCOM Remote, so it is
also how the Windows port drives mounts other than SynScan. Testers: any
Windows user with a working ASCOM driver (EQMOD, GS Server, iOptron
Commander, the ZWO and Celestron drivers).

Built 19 November 2026 (`alpaca.py`): `[mount] link = "alpaca"`,
`address = "HOST:PORT"` and `device` (0 unless the server has several);
`./ty alpaca find` lists the servers and their devices, and nothing is ever
picked from that list by itself. `alpaca_name` set to the driver's name
makes a different telescope at that address a refusal. `./ty mount settime`
gives the driver this computer's site and clock, and until it has them a
GoTo is refused (doctor's `SITE_DIFFERS`); a driver that will not say its
site is refused too (`SITE_UNKNOWN`) unless `alpaca_trust_site = true`
says its own is right, and one not yet connected is not counted ready
(`ALPACA_NOT_CONNECTED`; mount.py connects it when used). Without MoveAxis
slow enough for it, the drift creep stays off. It stands in for the handset as
`direct.py` does, so the motion lock, limits and dry runs are unchanged.
German equatorial mounts only. Home is the driver's FindHome, else its
park, each waited for until the driver says it is there (AtHome, AtPark);
a parked mount stays parked until the next GoTo. A driver without MoveAxis
does GoTo and tracking only: the drift creep and small moves are refused
on it. Which way a positive Dec rate turns is the driver's choice
(`alpaca_dec_sign`, -1 as the simulator). The doctor only reads: it never
connects the driver. Tried against ASCOM's own simulator (OmniSim 0.4.0),
not yet a real mount: still to see on one, the reported position against
a plate solve on both sides of the pier, a meridian crossing, a reconnect,
and the Dec direction. Not yet: sync, the driver's own pulse guiding.

**5. ZWO AM3/AM5/AM7 natively.** ZWO's own protocol over USB or Wi-Fi, on
a small LX200 core that OnStep would share. Testers: an AM5 owner.

## Asking for testers

Each step above needs one person with that mount, willing to run the
read-only checks first and to stand beside it for one small move.
Nothing moves until they choose it, and the first reports are useful even
if nothing ever moves. The request form asks for the mount, the
controller and its firmware, the link, the computer, and what the doctor
says.

## Not planned

ASCOM's Windows-only COM interface directly (Alpaca reaches the same
drivers across systems), mobile apps as controllers, and mounts with no
computer interface at all.
