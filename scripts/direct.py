"""The mount without its handset: straight to the motor board, through the
SynScan Wi-Fi adapter or an EQDIR lead.

The handset is a small computer that knows the sky: it takes "go to this RA
and Dec" and works the motors itself. The Wi-Fi adapter and the EQDIR lead
plug in where the handset would and reach the motor board directly. The board
knows nothing about the sky. It counts motor steps on each axis and takes
orders such as "turn this axis that many steps" or "turn at this rate".

mount.py is written for the handset. Rather than write the mount logic twice,
DirectHandset stands where the handset's serial port would and answers the
same handset commands, doing the handset's sums itself and passing the result
to the motor board. So the limits, home, GoTo, drift and plate-solve
correction in mount.py are the same code on either link.

Two things the handset knew that this has to be told:

- **Where home is.** The board's counts start from a fixed number when it is
  switched on, and another program may have changed them. `./ty mount sethome`
  records the counts with the mount at its home position.
- **Which way the Dec motor turns.** Counting up tips the tube one way or the
  other depending on the mount. Until `./ty mount directions` has found out,
  with a person watching, a GoTo is refused: the wrong way round would send
  the tube to the mirror-image side of the pole.

    link = Udp("192.168.4.1")           # or Udp.find(), or Serial(port)
    board = Board(link)
    board.position(RA)                  # motor counts; moves nothing

Proven on a real adapter so far: finding it, and the questions that read
(version, gearing, position, status). Nothing here has moved a real mount.
"""
import json
import socket
import sys
import time
from pathlib import Path

from interface import Refusal

import config
import records

ROOT = config.ROOT
STATE_FILE = config.DATA / "cache" / "direct_mount.json"
BOARD_LOOKS = 5           # readings of the board before believing it has been changed
PORT = 11880                 # the Wi-Fi adapter listens here, on UDP
ADAPTER = "192.168.4.1"      # its address on the network it makes itself
RA, DEC = "1", "2"           # the board's names for the axes
POWER_ON = 0x800000          # what both counts read when the board is switched on

SIDEREAL = 360 / 86164.0905  # degrees per second
# The handset's fixed slew rates 1 to 9, in degrees per second.
RATES = {0: 0, 1: 0.002, 2: 0.004, 3: 0.008, 4: 0.07, 5: 0.13, 6: 0.27, 7: 1.0, 8: 2.5, 9: 3.4}
FAST = 128 * SIDEREAL        # above this the motors need their high-speed mode
SLOW = 0.05                 # degrees per second: faster than any tracking, creep or guiding correction
LONG_WAY = 2.5               # degrees: a GoTo longer than this goes at high speed
# A low-speed GoTo's speed times its step period, in degrees a second: one
# measurement, the EQ3 over Wi-Fi on 3 December 2026 (period 6 turned RA 60°
# in under 21 s, about 3°/s). To be measured again on the first capped Dec GoTo.
LOW_GOTO = 18.0
RIDE_THROUGH = 10.0         # seconds a repeatable message is asked again through a Wi-Fi dropout
ARRIVED = 0.05               # degrees: a move to counts that stops further off has not arrived


# --- reaching the board ----------------------------------------------------------

class Udp:
    """The SynScan Wi-Fi adapter. One question, one answer, each in a packet.
    Packets can be lost, so a question is asked again before giving up; an
    order to start a move (`again` False) is sent once: its answer lost does
    not mean the board did not take it, and sent again it could start twice
    (3 December 2026: Board.ask said orders were never sent twice, while
    this sent every message up to three times). Orders that only set a
    value or stop are asked again: twice gives the same result, and the
    garden's Wi-Fi loses packets (the same night, a speed's lost answer
    ended a GoTo's catch-up)."""

    def __init__(self, address, port=PORT, timeout=1.0):
        self.where, self.timeout = (address, port), timeout
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def name(self):
        return f"Wi-Fi adapter at {self.where[0]}"

    def exchange(self, message, again=True):
        self.sock.setblocking(False)
        try:
            while True:
                self.sock.recv(256)     # an answer that came late to an earlier question
        except OSError:
            pass
        self.sock.settimeout(self.timeout)
        # A message safe to send twice is asked again through a short dropout
        # (9 December 2026: the adapter's network went for a second or two and
        # one lost exchange ended a search mid-seek); an order to start, once.
        end = time.monotonic() + (RIDE_THROUGH if again else 0)
        tries = 0
        while tries < 1 or (again and (tries < 3 or time.monotonic() < end)):
            tries += 1
            try:
                self.sock.sendto(message, self.where)
                return self.sock.recv(256)
            except socket.timeout:
                continue
            except OSError:             # the network itself gone for a moment
                time.sleep(0.5)
        raise Refusal("HANDSET_NOT_ANSWERING", f"The mount's {self.name()} is not answering. "
                      "Is the mount switched on, and this computer on the same network?")

    def close(self):
        self.sock.close()

    @staticmethod
    def find(wait=1.5):
        """Addresses of the adapters that answer on this network, by asking
        everyone for the motor board's version. Asking moves nothing."""
        found = []
        for target in ("255.255.255.255", ADAPTER):
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            s.settimeout(wait)
            try:
                s.sendto(b":e1\r", (target, PORT))
                while True:
                    reply, who = s.recvfrom(256)
                    if reply.startswith(b"=") and who[0] not in found:
                        found.append(who[0])
            except OSError:
                pass
            finally:
                s.close()
        return found


PORT_WAIT_S = 4.0      # how long a command waits for the lead: longer than a guide pulse


class Serial:
    """An EQDIR lead: the same conversation over a serial port."""

    def __init__(self, port, baud=9600):
        import serial
        # Exclusive: a second command opening the lead while a job drives the
        # mount is refused at the door, rather than both reading the same
        # answers (9 December 2026: a status read during a search took the
        # search's answer and ended it, "the handset's lead has come out").
        self.port = serial.Serial(None, baud, timeout=1.0, exclusive=True)
        self.port.port = port
        self._open()

    def _open(self):
        """The port opened, waiting PORT_WAIT_S for a command that has it:
        guiding and imaging take turns on one lead (14 December 2026)."""
        import serial
        until = time.monotonic() + PORT_WAIT_S
        while True:
            try:
                self.port.open()
                return
            except serial.SerialException as e:
                if time.monotonic() >= until:
                    raise Refusal("MOUNT_IN_USE", f"The EQDIR lead on {self.port.port} is open in another "
                                  f"command: {e}") from e
                time.sleep(0.05)

    def let_go(self):
        """The port closed until the next question opens it again."""
        self.port.close()

    def name(self):
        return f"EQDIR lead on {self.port.port}"

    def exchange(self, message, again=True):      # a lead sends each message once anyway
        if not self.port.is_open:
            self._open()
        self.port.reset_input_buffer()
        self.port.write(message)
        reply = self.port.read_until(b"\r", 32)
        if not reply:
            raise Refusal("HANDSET_NOT_ANSWERING", f"The mount's {self.name()} is not answering. "
                          "Is the mount switched on?")
        return reply

    def close(self):
        self.port.close()


def open_link(settings, port=None):
    """The link config.toml asks for: [mount] link = "wifi" or "eqdir"."""
    if settings.get("link") == "eqdir":
        import host
        found = port or host.one_serial_port(settings.get("serial_match", "FTDI"), "EQDIR lead")
        if not found:
            raise Refusal("MOUNT_NOT_CONNECTED", "No EQDIR lead found. Plug it in, or name its port "
                          "with --port.")
        return Serial(found, settings.get("baud", 9600))
    address = settings.get("address")
    if not address:
        # Asked again before giving up: 19 November 2026, the adapter missed
        # the first ask three times in a night, and a guider ended on it.
        seen = None
        for attempt in range(3):
            seen = Udp.find()
            if seen:
                break
            time.sleep(1)
        if not seen:
            raise Refusal("MOUNT_NOT_CONNECTED", "No SynScan Wi-Fi adapter answered. Is the mount on with the "
                          "adapter in, and the adapter on this router? Set its address under [mount] "
                          "in config.toml, or join its own network (SynScan_WiFi_xxxx).")
        if len(seen) > 1:
            # Two mounts' adapters on one router: never whichever answered first.
            raise Refusal("MOUNT_NOT_CONNECTED", f"{len(seen)} SynScan Wi-Fi adapters answered "
                          f"({', '.join(seen)}): set the one this rig's mount has as address under [mount] "
                          "in config.toml.")
        address = seen[0]
    return Udp(address)


# --- the motor board's language -----------------------------------------------------

def encode(value):
    """A 24-bit number as the board writes it: six hex digits, low byte first."""
    value &= 0xFFFFFF
    return f"{value & 0xFF:02X}{(value >> 8) & 0xFF:02X}{(value >> 16) & 0xFF:02X}"


def decode(text):
    return int(text[4:6] + text[2:4] + text[0:2], 16)


# The questions that only read, and how many hex digits each answer has
# (0: any number of them).
ANSWER_DIGITS = {"a": 6, "b": 6, "e": 6, "f": 3, "g": 0, "j": 6}
QUESTION_TRIES = 4


def _whole(letter, text):
    """Whether an answer is the shape its question's answer always is."""
    if letter not in ANSWER_DIGITS:
        return not text         # an order's answer is a bare "=": anything else answered something else
    digits = ANSWER_DIGITS[letter]
    return bool(text) and (not digits or len(text) == digits) and all(c in "0123456789ABCDEFabcdef" for c in text)


class Board:
    """The questions and orders the motor board understands."""

    def __init__(self, link, top=None):
        self.link = link
        # Top speed per axis, in degrees a second, or none: [mount] max_slew_dec
        # for Dec alone, RA left at the board's own speeds. Steady turns (the
        # jog, the nudge, the seek) are clamped to it: measured on the EQ3 over
        # Wi-Fi on 3 December 2026, a 10° Dec jog took 27 s with 0.5 set, 13 s
        # without, and ran without the crunch full-speed GoTos made. A GoTo of
        # that axis is one low-speed board GoTo at about that speed (move).
        self.top = {axis: min(float(speed), FAST * 0.95) for axis, speed in (top or {}).items() if speed}
        self.going = {}         # axis: (start, steps) of a move under way, for status() to watch
        # Where each moving order is kept; the demo's board keeps its own
        # (3 December 2026: a demo GoTo's orders went into the real mount's log).
        self.log = config.DATA / "cache" / "mount-orders.log"
        self.counts_per_turn = {a: self.number("a", a) for a in (RA, DEC)}
        self.clock = {a: self.number("b", a) for a in (RA, DEC)}
        self.high_ratio = {a: int(self.ask("g", a), 16) for a in (RA, DEC)}

    def ask(self, letter, axis, data=""):
        # A question that only reads is asked again when its answer comes back
        # garbled (22 November 2026: '03', '85=101' and an empty one each ended
        # a run). An order to start (J) is never sent twice.
        for _ in range(QUESTION_TRIES if letter in ANSWER_DIGITS else 1):
            began = time.monotonic()
            reply = self.link.exchange(f":{letter}{axis}{data}\r".encode(),
                                       again=letter != "J").decode("ascii", "replace").strip()
            if letter in "GHMIJKL":
                self.note(f"{letter}{axis}{data} -> {reply!r} in {time.monotonic() - began:.3f} s")
            if reply.startswith("!"):
                raise Refusal("GOTO_REFUSED", f"The motor board refused '{letter}{axis}{data}' (error "
                              f"{reply[1:] or '?'}).")
            if reply.startswith("=") and _whole(letter, reply[1:]):
                return reply[1:]
            time.sleep(0.05)
        raise Refusal("HANDSET_NOT_ANSWERING", f"The motor board's answer made no sense: {reply!r}")

    def note(self, line):
        """Each order that moves something and its answer, kept to explain a
        move that runs on (1 December 2026). Never stops a move."""
        try:
            with self.log.open("a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")
        except OSError:
            pass

    def number(self, letter, axis):
        return decode(self.ask(letter, axis))

    # -- reading: none of these changes anything

    def version(self):
        """(mount model code, firmware) from the board. Model 3 is an EQ3."""
        text = self.ask("e", RA)
        return int(text[4:6], 16), f"{int(text[0:2], 16)}.{int(text[2:4], 16):02d}"

    def position(self, axis):
        # Believed once two readings agree (1 December 2026: the answer to
        # another question, the firmware's 010703, was read as a position).
        last = self.number("j", axis)
        for _ in range(6):
            here = self.number("j", axis)
            if abs(here - last) <= self.counts(axis, 3):
                return here
            last = here
        raise Refusal("HANDSET_NOT_ANSWERING", "The motor board's position readings do not agree.")

    def status(self, axis):
        a, b, c = (int(ch, 16) for ch in self.ask("f", axis)[:3])
        if axis in self.going:
            if b & 1:
                self.overrun(axis)
            else:
                del self.going[axis]
        return {"running": bool(b & 1), "blocked": bool(b & 2), "goto": not a & 1,
                "backward": bool(a & 2), "fast": bool(a & 4), "ready": bool(c & 1)}

    def overrun(self, axis):
        """Stop a move that has passed where it was told to go, or is going
        the other way (1 December 2026: Dec ran on 18 and 30 degrees)."""
        start, steps = self.going[axis]
        gone = (self.position(axis) - start) * (1 if steps > 0 else -1)
        spare = self.counts(axis, 0.25)
        if -spare <= gone <= abs(steps) + spare:
            return
        del self.going[axis]
        self.note(f"OVERRUN axis {axis}: told {steps}, went {gone}: stopped")
        for letter in ("K", "L"):
            self.ask(letter, axis)
        raise Refusal("SLEW_TIMED_OUT", f"The {'RA' if axis == RA else 'Dec'} motor passed where it was told to go "
                      f"({self.degrees(axis, gone):.2f}° of {self.degrees(axis, abs(steps)):.2f}°): stopped.")

    def degrees(self, axis, counts):
        return 360.0 * counts / self.counts_per_turn[axis]

    def counts(self, axis, degrees):
        return round(degrees * self.counts_per_turn[axis] / 360.0)

    # -- orders

    def ready(self):
        """Switch the motors on if nothing has yet. Nothing turns."""
        for axis in (RA, DEC):
            if not self.status(axis)["ready"]:
                # Set up here, not by EQMod: its counts, if it had any, went with the power (indimount.counts_kept).
                (config.DATA / "cache" / "eqmod-set-up.json").unlink(missing_ok=True)
                self.ask("F", axis)

    def halt(self, axis, wait=6.0):
        """Slow the axis to a stop and wait until it has: the board refuses a
        new kind of movement while the motor is still turning."""
        self.going.pop(axis, None)
        if not self.status(axis)["running"]:
            return
        self.ask("K", axis)
        end = time.monotonic() + wait
        while self.status(axis)["running"]:
            if time.monotonic() > end:
                self.ask("L", axis)     # stop dead
                time.sleep(0.5)
                if self.status(axis)["running"]:
                    raise Refusal("HANDSET_NOT_ANSWERING", f"The {'RA' if axis == RA else 'Dec'} motor was told to "
                                  "stop, twice, and the board says it is still turning. Switch the mount off.")
                break
            time.sleep(0.1)

    def turn(self, axis, rate):
        """Turn steadily at `rate` degrees per second of the counts (negative
        is counting down); 0 stops."""
        if not rate:
            return self.halt(axis)
        if axis in self.top:
            rate = max(-self.top[axis], min(self.top[axis], rate))
        steps = abs(rate) * self.counts_per_turn[axis] / 360.0      # per second
        fast = abs(rate) > FAST
        period = self.clock[axis] / steps * (self.high_ratio[axis] if fast else 1)
        period = max(6, min(round(period), 0xFFFFFF))
        now = self.status(axis)
        same = now["running"] and not now["goto"] and now["fast"] == fast and now["backward"] == (rate < 0)
        if same and not fast:
            return self.ask("I", axis, encode(period))     # only the speed changes
        self.halt(axis)
        self.ask("G", axis, f"{'3' if fast else '1'}{'1' if rate < 0 else '0'}")
        self.ask("I", axis, encode(period))
        self.ask("J", axis)

    def move(self, axis, steps):
        """Turn the axis by a number of counts and stop there."""
        if not steps:
            return
        self.halt(axis)
        self.going[axis] = (self.position(axis), steps)
        if axis in self.top:
            # One low-speed GoTo, the board's own (it stops there by itself, link
            # or no link; no stop and start on the way), its speed set by the
            # step period: about LOW_GOTO / period degrees a second.
            self.ask("G", axis, f"2{'1' if steps < 0 else '0'}")
            self.ask("H", axis, encode(abs(steps)))
            self.ask("M", axis, encode(min(abs(steps), 200)))
            self.ask("I", axis, encode(max(6, min(round(LOW_GOTO / self.top[axis]), 0xFFFFFF))))
            self.ask("J", axis)
            return
        far = abs(steps) > self.counts(axis, LONG_WAY)
        self.ask("G", axis, f"{'0' if far else '2'}{'1' if steps < 0 else '0'}")
        self.ask("H", axis, encode(abs(steps)))
        self.ask("M", axis, encode(min(abs(steps), 3200 if far else 200)))   # where to start slowing
        self.ask("J", axis)


# --- standing in for the handset -------------------------------------------------------

def _hex(degrees):
    return f"{int(round(degrees % 360 / 360 * 2**32)) & 0xFFFFFF00:08X}"


class DirectHandset:
    """Answers the handset's serial commands that mount.py uses, by working
    the motor board. `sidereal` gives the true local sidereal time in degrees.

    Axis angles are the handset's: at home the RA axis reads 0° and Dec 90°;
    the tube is on the meridian with the RA axis at 90°; west of the meridian
    the tube is swung over the pole and the Dec axis reads past 90°.
    """

    def __init__(self, board, sidereal, state_file=None):
        self.board, self.sidereal = board, sidereal
        self.state_file = Path(state_file or STATE_FILE)
        self.reply = b""
        self.tracking = False
        self.target = None          # (ra, dec, corrections left) while a GoTo is under way
        # Catch-up moves after a GoTo, for the sky turned on while it slewed.
        # A survey sets 0: it measures from wherever the mount believes it
        # is, so the catch-up (a second start and stop) only costs time.
        self.catch_up = 1
        self.slew = {RA: 0.0, DEC: 0.0}    # degrees/second asked for by fixed-rate slews
        self.state = self._load()

    # -- what the handset knew and this has to be told

    def _load(self):
        state = {"home": None, "dec_sign": None}
        if self.state_file.exists():
            state.update(json.loads(self.state_file.read_text(encoding="utf-8")))
        # Home and the Dec direction belong to the board they were found on:
        # another board (a different model, firmware or gearing) answering
        # the same link has them found again, with someone watching. A
        # rewired motor on the same board is not seen here: the person says
        # so, and `./ty mount directions` is run again.
        model, firmware = self.board.version()
        board = [model, firmware, self.board.counts_per_turn[RA]]
        if state.get("board") not in (None, board) and self._same_board(state["board"]):
            board = state["board"]
        if state.get("board") not in (None, board):
            model, firmware = board[:2]
            print(f"A different motor board answers (model {model}, firmware {firmware}) from the one home and "
                  "the Dec direction were found on: both are forgotten. With the mount at home, "
                  "./ty mount sethome, then ./ty mount directions with someone watching.", file=sys.stderr)
            state["home"], state["dec_sign"] = None, None
        if state.get("board") != board:
            state["board"] = board
            self._save(state)
        now = [self.board.position(RA), self.board.position(DEC)]
        if now == [POWER_ON, POWER_ON] and state["home"] != now and not state.get("home_forgotten"):
            # (Not after EQMod has had the board: its Dec counts read 0x800000
            # a quarter turn from the pole, so a person sets home again.)
            # Just switched on, and nothing has moved it or changed its counts:
            # the mount is at home by its own convention, as the handset assumes.
            if state["home"]:
                import readiness
                readiness.disturb(["home"], "the mount was switched off and on")
            state["home"] = now
            self._save(state)
        return state

    def _same_board(self, kept):
        """Whether the board that home was found on is still the one here,
        after a first reading that differed. One garbled answer must not
        forget home (22 November 2026: it erased home and the Dec direction
        in the middle of a night). Any reading that matches says it is, and
        its gearing replaces the bad one. Only BOARD_LOOKS readings that all
        agree on something else say it is not; anything less is refused with
        the record left alone."""
        seen = []
        for _ in range(BOARD_LOOKS):
            try:
                model, firmware = self.board.version()
                counts = {a: self.board.number("a", a) for a in (RA, DEC)}
            except (Exception, SystemExit):     # a Refusal is a SystemExit
                time.sleep(0.2)
                continue
            if [model, firmware, counts[RA]] == kept:
                self.board.counts_per_turn = counts
                return True
            seen.append((model, firmware, counts[RA], counts[DEC]))
            time.sleep(0.2)
        if len(seen) == BOARD_LOOKS and len(set(seen)) == 1:
            self.board.counts_per_turn = {RA: seen[0][2], DEC: seen[0][3]}
            return False
        raise Refusal("HANDSET_NOT_ANSWERING", "The motor board's answers about itself do not agree from one "
                      "reading to the next. Home and the Dec direction are kept; try again.")

    @staticmethod
    def forget_home(why, state_file=None):
        """Home forgotten before another driver (INDI's EQMod) takes the
        board: EQMod may rewrite the Dec counts to its own convention (the pole
        a quarter turn from 0x800000, docs/development/phd2-plan.md section 6),
        and the power-on check here would not notice. Every move is then
        refused until ./ty mount sethome at home. Moves nothing."""
        path = Path(state_file or STATE_FILE)
        state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        state.update(home=None, home_forgotten=why)
        path.parent.mkdir(exist_ok=True)
        records.write(path, state, indent=None)

    def _save(self, state=None):
        self.state_file.parent.mkdir(exist_ok=True)
        records.write(self.state_file, state or self.state, indent=None)

    def set_home(self):
        """Record that the mount is at its home position now. Moves nothing."""
        self.state["home"] = [self.board.position(RA), self.board.position(DEC)]
        self.state["home_saved"] = time.time()      # readiness: a truehome after tonight's findhome
        self.state.pop("home_forgotten", None)
        self._save()
        return self.state["home"]

    def go_home(self, timeout=150):
        """Turn both axes back to the recorded home with the board's own
        moves, which start slowly, speed up and slow down to stop, as a GoTo
        does. Both axes turn at once, as every GoTo out from home does, so
        the way back is a GoTo's way out in reverse: the counterweight comes
        down as the tube comes up. (Dec first, then RA, swung the tube's
        mirror end down past the south-west leg from low in the south on 17
        November 2026, with the RA axis still a quarter turn round.) The
        counts are turned back by their plain difference, the way they came,
        so the counterweight bar never goes over the top.

        If the link stops answering while the motors turn, it keeps trying
        to reach the board, for a minute, and stops both axes the moment it
        answers: the board would otherwise carry on with nothing to stop it."""
        self._need_home()
        self._move_to(list(self.state["home"]), timeout, "home")

    def go_axes(self, ra_axis, dec_axis, timeout=150):
        """Turn both axes to these angles (the handset's: home is RA 0°, Dec
        90°) with the board's own moves, as go_home does: for `truehome`'s
        small step from home, which the fixed-rate seek made with a jolt."""
        self._need_home()
        sign = self.state["dec_sign"] or 1      # as axes() reads them, so the two agree
        self._move_to([self.state["home"][0] + self.board.counts(RA, (ra_axis + 180) % 360 - 180),
                       self.state["home"][1] + sign * self.board.counts(DEC, dec_axis - 90)],
                      timeout, "the measured home")

    def _move_to(self, want, timeout, where):
        """Turn both axes to these counts by their plain difference, wait for
        both to stop, and refuse unless the counts read there: a stop is not
        an arrival."""
        self._stop()
        self.board.ready()
        for axis, index in ((RA, 0), (DEC, 1)):
            self.board.move(axis, want[index] - self.board.position(axis))
        began = time.monotonic()
        while True:
            self.still_allowed()        # the motion lock, made after the move began
            try:
                if not (self.board.status(RA)["running"] or self.board.status(DEC)["running"]):
                    break
            except Refusal as lost:
                # Said either way: with the link gone, nothing here can stop
                # a move the board has already taken.
                if self._stop_when_back():
                    raise Refusal(lost.code_name, f"{lost.message} The link came back and both motors were "
                                                  "told to stop.") from None
                raise Refusal(lost.code_name, f"{lost.message} The link did not come back in a minute: whether "
                                              "the motors stopped is not known, and the board may still be "
                                              "finishing its move. Look at the mount, and switch its power off "
                                              "if it is still turning or pressing on anything.") from None
            if time.monotonic() - began > timeout:
                self._stop()
                raise Refusal("SLEW_TIMED_OUT", f"The mount did not get to {where} in time; stopped.")
            time.sleep(0.5)
        off = [abs(self.board.degrees(axis, want[index] - self.board.position(axis)))
               for axis, index in ((RA, 0), (DEC, 1))]
        if max(off) > ARRIVED:
            raise Refusal("SLEW_TIMED_OUT", f"The motors stopped {off[0]:.2f}° (RA) and {off[1]:.2f}° (Dec) short "
                          f"of {where}, by their own counts: stalled or held. Check it is free to move.")

    def still_allowed(self):
        """Mount's own check, put here by Mount.home(); nothing on its own."""

    def _stop_when_back(self, wait=60.0):
        """Keep trying to stop both motors until the board answers or `wait`
        seconds pass. True if they were stopped."""
        end = time.monotonic() + wait
        while time.monotonic() < end:
            try:
                for axis in (RA, DEC):
                    self.board.ask("K", axis)
                return True
            except Refusal:
                time.sleep(1)
        return False

    def set_dec_sign(self, sign):
        self.state["dec_sign"] = sign
        self._save()

    def _need_home(self):
        if self.state["home"] is None:
            raise Refusal("HANDSET_NOT_SET_UP",
                          "The mount has no handset to say where home is. Put it at its home "
                          "position (counterweight bar down, tube pointing at the pole) and run: "
                          "./ty mount sethome")

    # -- angles

    def axes(self):
        self._need_home()
        sign = self.state["dec_sign"] or 1
        ra = self.board.degrees(RA, self.board.position(RA) - self.state["home"][0])
        dec = 90 + sign * self.board.degrees(DEC, self.board.position(DEC) - self.state["home"][1])
        return ra % 360, dec

    def pointing(self):
        ra_axis, dec_axis = self.axes()
        if dec_axis <= 90:
            hour_angle, dec = ra_axis - 90, dec_axis
        else:
            hour_angle, dec = ra_axis + 90, 180 - dec_axis
        return (self.sidereal() - hour_angle) % 360, dec

    def _axes_for(self, ra, dec):
        """The axis angles that aim at a sky position, on the handset's choice of side."""
        hour_angle = (self.sidereal() - ra + 180) % 360 - 180
        if hour_angle <= 0.5:      # east of the meridian (and a whisker past it)
            return (hour_angle + 90) % 360, dec
        return (hour_angle - 90) % 360, 180 - dec     # west: the tube over the pole

    # -- movement

    def _goto(self, ra, dec, corrections=1):
        if self.state["dec_sign"] is None:
            raise Refusal("GOTO_REFUSED",
                          "Which way the Dec motor turns has not been checked on this mount, so a "
                          "GoTo could go to the wrong side of the pole. With the mount at home and "
                          "someone watching it, run: ./ty mount directions")
        self.board.ready()
        want_ra, want_dec = self._axes_for(ra, dec)
        have_ra, have_dec = self.axes()
        # Both as angles either side of home. Every aim the handset makes has
        # the RA axis within a quarter turn of home, so the axis is turned by
        # the plain difference: never the other way round, which would take
        # the counterweight bar over the top.
        signed = lambda angle: (angle + 180) % 360 - 180
        turn_ra = signed(want_ra) - signed(have_ra)
        self.tracking = False
        self.slew = {RA: 0.0, DEC: 0.0}
        self.board.move(RA, self.board.counts(RA, turn_ra))
        self.board.move(DEC, self.state["dec_sign"] * self.board.counts(DEC, want_dec - have_dec))
        self.target = (ra, dec, corrections)

    def _slewing(self):
        """Whether a GoTo is still under way. When both motors have stopped,
        the sky has moved on a little: close the gap once, then follow it."""
        if self.target is None:
            # No GoTo of this process's: the board is asked all the same (one
            # sent by a command that has ended, or a fixed-rate turn). Tracking,
            # creep and guiding are slow turns that are not a GoTo.
            states = [self.board.status(RA), self.board.status(DEC)]
            return any(s["running"] and (s["goto"] or s["fast"]) for s in states) or \
                max(abs(rate) for rate in self.slew.values()) > SLOW
        if self.board.status(RA)["running"] or self.board.status(DEC)["running"]:
            return True
        ra, dec, corrections = self.target
        self.target = None
        if corrections:
            self._goto(ra, dec, corrections - 1)
            return True
        self._track(True)
        return False

    def _track(self, on):
        self.tracking = on
        self._ra_rate()

    def _ra_rate(self):
        """Tracking and a fixed-rate slew add up on the RA axis, as on the handset."""
        self.board.turn(RA, self.slew[RA] + (SIDEREAL if self.tracking else 0))

    def _stop(self):
        """Both axes halted, each tried whether or not the other answered."""
        self.target, self.tracking, self.slew = None, False, {RA: 0.0, DEC: 0.0}
        first = None
        for axis in (RA, DEC):
            try:
                self.board.halt(axis)
            except (Exception, SystemExit) as error:    # a Refusal is a SystemExit
                first = first or error
        if first:
            raise first

    # -- the serial-port interface mount.py uses

    def reset_input_buffer(self):
        self.reply = b""

    def write(self, command):
        self.reply = self._answer(bytes(command))

    def read_until(self, terminator=b"#", size=64):
        reply, self.reply = self.reply, b""
        return reply

    def close(self):
        self.board.link.close()

    def let_go(self):
        """An EQDIR lead let go between orders; nothing to do on any other link."""
        let_go = getattr(self.board.link, "let_go", None)
        if let_go:
            let_go()

    def _answer(self, c):
        kind = c[:1]
        if kind == b"K":
            self.board.version()
            return c[1:2] + b"#"
        if kind == b"h":
            # The handset's clock. This link has none to set, so it is today's:
            # mount.py takes a year of 22 to mean "not set up".
            t = time.localtime()
            return bytes([t.tm_hour, t.tm_min, t.tm_sec, t.tm_mon, t.tm_mday, t.tm_year % 100, 0, 0]) + b"#"
        if kind == b"L":
            return (b"1" if self._slewing() else b"0") + b"#"
        if kind == b"e":
            ra, dec = self.pointing()
            return f"{_hex(ra)},{_hex(dec)}#".encode()
        if kind == b"z":
            ra_axis, dec_axis = self.axes()
            return f"{_hex(ra_axis)},{_hex(dec_axis)}#".encode()
        if kind == b"r":
            ra, dec = (int(x, 16) / 2**32 * 360 for x in c[1:].decode().split(","))
            self._goto(ra, dec if dec < 180 else dec - 360, self.catch_up)
            return b"#"
        if kind == b"T":
            if c[1] != 0:                # stopping must work with no home recorded
                self._need_home()
                self.board.ready()
            self._track(c[1] != 0)
            return b"#"
        if kind == b"M":
            self._stop()
            return b"#"
        if kind == b"P":
            axis, order = RA if c[2] == 16 else DEC, c[3]
            if order in (36, 37):        # fixed rate, 0 to 9
                speed = RATES.get(c[4], 0)
            else:                        # 6, 7: variable, in quarter-arcseconds a second
                speed = (c[4] * 256 + c[5]) / 4 / 3600
            speed = speed if order in (36, 6) else -speed
            if speed:                    # a rate of 0 is a stop: it needs no home
                self._need_home()
                self.board.ready()
            self.target = None
            if axis == RA:
                self.slew[RA] = speed
                self._ra_rate()
            else:
                # "Positive" raises the Dec axis readout, whichever way the motor counts.
                self.slew[DEC] = speed
                self.board.turn(DEC, (self.state["dec_sign"] or 1) * speed)
            return b"#"
        return b""


def describe(link):
    """What is on the other end, for the doctor and for status. Reads only."""
    board = Board(link)
    model, firmware = board.version()
    names = {0: "EQ6", 1: "HEQ5", 2: "EQ5", 3: "EQ3", 4: "EQ8", 5: "AZ-EQ6", 6: "AZ-EQ5"}
    return {"link": link.name(), "model": names.get(model, f"model {model}"), "firmware": firmware,
            "counts_per_turn": board.counts_per_turn[RA],
            "position_counts": [board.position(RA), board.position(DEC)],
            "moving": [board.status(RA)["running"], board.status(DEC)["running"]]}
