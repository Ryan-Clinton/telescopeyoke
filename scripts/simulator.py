"""A pretend SynScan handset and mount, for trying things without hardware.

It answers the same serial commands the real handset does and keeps a pair of
axis angles, so mount.py can be run and tested with nothing plugged in:

    ./ty mount --demo zenith
    ./ty mount --demo goto M27

The demo's pretend sky and camera, as the application's demo panel sets them
(only with TY_DEMO=1; nothing real):

    TY_DEMO=1 ./ty simulator sky                       what it is doing
    TY_DEMO=1 ./ty simulator sky --cloud on            cloud over (no stars)
    TY_DEMO=1 ./ty simulator sky --unplugged on        the camera's lead pulled out
    TY_DEMO=1 ./ty simulator sky --lead-out on         the motors' lead out: counts without movement
    TY_DEMO=1 ./ty simulator sky --fault clutch        RA's clutch slipping; driver: neither axis turns until `indimount serve`
    TY_DEMO=1 ./ty simulator sky --true-view on        pictures, solves, the security camera and its sound follow the tube itself
    TY_DEMO=1 ./ty simulator sky --focus 0             the focuser turned to best focus
    TY_DEMO=1 ./ty simulator sky --replay M31 FOLDER   a real night's kept frames of M31, played back
"""
import functools
import json
import os
import time
from pathlib import Path

SIDEREAL = 360 / 86164.0905  # degrees per second
# Roughly how fast each fixed slew rate (1-9) turns an axis, in degrees/second.
RATES = {0: 0, 1: 0.002, 2: 0.004, 3: 0.008, 4: 0.07, 5: 0.13, 6: 0.27,
         7: 1.0, 8: 2.5, 9: 3.5}


def _hex(degrees):
    return f"{int(round(degrees % 360 / 360 * 2**32)) & 0xFFFFFF00:08X}"


def slack_taken(behind, moved, width):
    """How far the tube is ahead of its motor (degrees) after the motor turns `moved`: nothing while it is pushed forwards, the gears'
    whole slack while it is pushed back, and between the two the tube stands still. `width` None: the motor's lead is out, and the tube
    never goes with it."""
    behind -= moved
    return behind if width is None else min(max(behind, 0.0), width)


def gears():
    """(RA, Dec) slack in degrees of the pretend mount now; None for an axis that does not turn: its motor's lead out, its clutch
    slipping, or the driver stuck."""
    state = sky()
    if state["lead_out"] or state["fault"] == "driver":
        return [None, None]
    return [None, state["slack"][1]] if state["fault"] == "clutch" else state["slack"]


def motors_run():
    """Whether the pretend motors turn when told to: a slipping clutch's does; with no lead, or the driver stuck, they are silent."""
    state = sky()
    return not (state["lead_out"] or state["fault"] == "driver")


def looked_at():
    """The pretend handset as it was last left, brought up to now and never written back: another command may be moving it."""
    scope = SimulatedHandset(state=handset_state())
    scope.right = sky()["true_view"]
    scope.kept_at = None
    scope._advance()
    return scope


def tube_axes(scope):
    """(RA, Dec) axis angles of the tube itself, which the motors' counts are not."""
    out = sky()["home"]
    return (scope.ra_axis + scope.ahead[0] + out[0]) % 360, scope.dec_axis + scope.ahead[1] + out[1]


def driver_started():
    """The pretend mount's driver started again. A stuck one is cured; the tube stays where it was left, out by what it missed."""
    if sky()["fault"] != "driver":
        return False
    scope = SimulatedHandset(state=handset_state())
    scope._advance()
    out = sky()["home"]
    set_sky(fault=None, home=[out[0] + scope.ahead[0], out[1] + scope.ahead[1]])
    scope.ahead = [0.0, 0.0]
    scope._keep()
    return True


class SimulatedHandset:
    """Stands in for the serial port: write() a command, read_until() the reply.

    The geometry matches the real mount: at home the RA axis reads 0° and Dec
    90°; the tube is on the meridian with the RA axis at 90°; and targets west
    of the meridian are reached with the tube swung over the pole, where the
    Dec axis reads past 90°.
    """

    def __init__(self, slew_seconds=2.0, year=26, clock=time.time, state=None):
        self.clock = clock
        self.slew_seconds = slew_seconds
        self.year = year  # 22 imitates a handset left on its version screen
        self.ra_axis, self.dec_axis = 0.0, 90.0
        self.ahead = [0.0, 0.0]          # the tube past its motors, RA and Dec: the gears' slack (slack_taken)
        self.rates = {16: 0.0, 17: 0.0}  # degrees/second from slew commands
        self.tracking = False
        self.busy_until = 0.0
        self.updated = clock()
        self.reply = b""
        # Where the pretend mount is, kept between commands as a real mount
        # keeps it (22 December 2026: each command found it at home again, so
        # a GoTo was lost to the focus check after it, and no night could be
        # rehearsed through ./ty). None: a fresh mount at home each time.
        self.kept_at = state
        if state is not None:
            try:
                kept = json.loads(Path(state).read_text(encoding="utf-8"))
                self.ra_axis, self.dec_axis = kept["axes"]
                self.ahead = kept.get("ahead", self.ahead)
                self.rates = {16: kept["rates"][0], 17: kept["rates"][1]}
                self.tracking, self.updated = kept["tracking"], kept["updated"]
            except (OSError, ValueError, KeyError, TypeError):
                pass

    # --- the serial-port interface mount.py uses ----------------------------

    def reset_input_buffer(self):
        self.reply = b""

    def write(self, command):
        self._advance()
        self.reply = self._answer(bytes(command))
        if self.kept_at is not None:
            self._keep()

    def _keep(self):
        path = Path(self.kept_at)
        path.parent.mkdir(parents=True, exist_ok=True)
        partial = path.with_name(f"{path.name}.{os.getpid()}.part")
        partial.write_text(json.dumps({"axes": [self.ra_axis, self.dec_axis], "ahead": self.ahead, "rates": [self.rates[16], self.rates[17]],
                                       "tracking": self.tracking, "updated": self.updated}), encoding="utf-8")
        partial.replace(path)

    def read_until(self, terminator=b"#", size=64):
        reply, self.reply = self.reply, b""
        return reply

    # --- the pretend mount --------------------------------------------------

    def sidereal(self):
        """The handset's own sidereal time in degrees. Like a real handset
        with a wrongly set clock, it is offset from the true one; right in
        true view, where it sent a trial's sessions after a fault nobody had put in."""
        if self.kept_at is not None and sky()["true_view"] or getattr(self, "right", False):
            import config
            self.right = True
            days = self.clock() / 86400 - 10957.5           # since J2000
            return (280.46061837 + 360.98564736629 * days + config.example()["site"]["longitude"]) % 360
        return (self.clock() * SIDEREAL + 100.0) % 360

    def _advance(self):
        now = self.clock()
        elapsed, self.updated = now - self.updated, now
        ra, dec = self.rates[16] * elapsed + (SIDEREAL * elapsed if self.tracking else 0), self.rates[17] * elapsed
        self.ra_axis = (self.ra_axis + ra) % 360
        self.dec_axis += dec
        self._geared(ra, dec)

    def _geared(self, ra, dec):
        """The motors turned this far: what the tube did about it."""
        if ra or dec:
            self.ahead = [slack_taken(a, m, w) for a, m, w in zip(self.ahead, (ra, dec), gears())]

    def _pointing(self):
        """(RA, Dec) in degrees that the handset believes it is aimed at."""
        if self.dec_axis <= 90:
            hour_angle, dec = self.ra_axis - 90, self.dec_axis
        else:
            hour_angle, dec = self.ra_axis + 90, 180 - self.dec_axis
        return (self.sidereal() - hour_angle) % 360, dec

    def _goto(self, ra, dec):
        hour_angle = (self.sidereal() - ra + 180) % 360 - 180
        was = (self.ra_axis + 180) % 360 - 180, self.dec_axis
        if hour_angle <= 0.5:  # east of the meridian (and a whisker past it)
            self.ra_axis, self.dec_axis = (hour_angle + 90) % 360, dec
        else:                 # west: tube over the pole
            self.ra_axis, self.dec_axis = (hour_angle - 90) % 360, 180 - dec
        # The way round a real one goes: never through the weight above the tube.
        self._geared((self.ra_axis + 180) % 360 - 180 - was[0], self.dec_axis - was[1])
        self.busy_until = self.clock() + self.slew_seconds
        self.tracking = True
        self.rates = {16: 0.0, 17: 0.0}

    def _answer(self, c):
        kind = c[:1]
        if kind == b"K":
            return c[1:2] + b"#"
        if kind == b"V":
            return bytes([2, 2]) + b"#"
        if kind == b"m":                 # the mount's model: 3 is an EQ3
            return bytes([3]) + b"#"
        if kind == b"J":
            return bytes([1]) + b"#"
        if kind == b"H":                 # set the date and time
            self.set_time = list(c[1:9])
            self.year = c[6]
            return b"#"
        if kind == b"W":                 # set where it is
            self.set_place = list(c[1:9])
            return b"#"
        if kind == b"h":
            return bytes(getattr(self, "set_time", [20, 0, 0, 10, 3, self.year, 0, 0])) + b"#"
        if kind == b"L":
            return (b"1" if self.clock() < self.busy_until else b"0") + b"#"
        if kind == b"e":
            ra, dec = self._pointing()
            return f"{_hex(ra)},{_hex(dec)}#".encode()
        if kind == b"z":
            return f"{_hex(self.ra_axis)},{_hex(self.dec_axis)}#".encode()
        if kind == b"r":
            ra, dec = (int(x, 16) / 2**32 * 360 for x in c[1:].decode().split(","))
            self._goto(ra, dec if dec < 180 else dec - 360)
            return b"#"
        if kind == b"T":
            self.tracking = c[1] != 0
            return b"#"
        if kind == b"M":
            self.busy_until = 0.0
            return b"#"
        if kind == b"P":
            axis, command = c[2], c[3]
            if command in (36, 37):      # fixed rate, 0-9
                speed = RATES.get(c[4], 0)
            else:                        # 6, 7: variable, quarter-arcseconds/second
                speed = (c[4] * 256 + c[5]) / 4 / 3600
            self.rates[axis] = speed if command in (36, 6) else -speed
            return b"#"
        return b""


class SimulatedBoard:
    """A pretend motor board, for the link that has no handset (the Wi-Fi
    adapter or an EQDIR lead). It stands where direct.Udp would: exchange()
    takes one message and returns the board's answer.

    It keeps a count for each axis and obeys the orders direct.Board gives:
    turn at a rate, or turn by so many counts and stop. `dec_sign` is which
    way counting up turns the Dec axis on this pretend mount: both
    kinds of mount can be tried.
    """
    COUNTS, CLOCK, RATIO = 4576000, 35477, 16     # an EQ3's, as read from a real one

    def __init__(self, goto_seconds=0.0, clock=time.time, start=(0x800000, 0x800000)):
        self.clock, self.goto_seconds = clock, goto_seconds
        self.axes = {a: {"pos": float(start[i]), "mode": "1", "back": False, "period": 0, "steps": 0,
                         "running": False, "until": 0.0, "from": 0.0, "to": 0.0, "began": 0.0, "ready": False}
                     for i, a in enumerate("12")}
        self.updated = clock()
        self.orders = []      # every message that was not a question

    def name(self):
        return "simulated motor board"

    def close(self):
        pass

    def _advance(self):
        now = self.clock()
        elapsed, self.updated = now - self.updated, now
        for a in self.axes.values():
            if not a["running"]:
                continue
            if a["mode"] in "02":                 # going to a place
                if now >= a["until"]:
                    a["pos"], a["running"] = a["to"], False
                else:
                    share = (now - a["began"]) / max(a["until"] - a["began"], 1e-9)
                    a["pos"] = a["from"] + share * (a["to"] - a["from"])
            elif a["period"]:                     # turning steadily
                rate = self.CLOCK / a["period"] * (self.RATIO if a["mode"] == "3" else 1)
                a["pos"] += (-rate if a["back"] else rate) * elapsed

    def exchange(self, message, again=True):
        self._advance()
        text = message.decode().strip()
        letter, axis, data = text[1], text[2], text[3:]
        a = self.axes[axis]
        number = lambda: int(data[4:6] + data[2:4] + data[0:2], 16)
        code = lambda v: f"{v & 0xFF:02X}{(v >> 8) & 0xFF:02X}{(v >> 16) & 0xFF:02X}"
        if letter in "FKLGHMIJE":
            self.orders.append(text)
        if letter == "e":
            return b"=010703\r"
        if letter == "a":
            return f"={code(self.COUNTS)}\r".encode()
        if letter == "b":
            return f"={code(self.CLOCK)}\r".encode()
        if letter == "g":
            return f"={self.RATIO:02X}\r".encode()
        if letter == "j":
            return f"={code(round(a['pos']))}\r".encode()
        if letter == "f":
            first = (0 if a["mode"] in "02" else 1) | (2 if a["back"] else 0) | (4 if a["mode"] in "03" else 0)
            return f"={first:X}{1 if a['running'] else 0:X}{1 if a['ready'] else 0:X}\r".encode()
        if letter == "F":
            a["ready"] = True
        elif letter in "KL":
            a["running"] = False
        elif letter in "GHIJ" and a["running"] and letter != "I":
            return b"!2\r"                         # the real board refuses these while turning
        elif letter == "G":
            a["mode"], a["back"] = data[0], data[1] == "1"
        elif letter == "H":
            a["steps"] = number()
        elif letter == "I":
            a["period"] = number()
        elif letter == "J":
            if not a["ready"]:
                return b"!4\r"                     # not switched on yet
            a["running"], a["began"] = True, self.clock()
            if a["mode"] in "02":
                a["from"] = a["pos"]
                a["to"] = a["pos"] + (-a["steps"] if a["back"] else a["steps"])
                # A GoTo takes the board's own time whatever period was sent:
                # the real one ignored it (3 December 2026). Never model a speed
                # the real board has not been measured to give.
                a["until"] = a["began"] + self.goto_seconds
        elif letter == "E":
            a["pos"] = float(number())
        return b"=\r"


# --- a pretend camera and sky, for the demo --------------------------------------
#
# The demo runs the real focusing aid, the real imaging run and the real
# plate-solve corrections on frames made here: a field of stars that drifts,
# blurs, clouds over or stops arriving as the demo is told to. It imitates no
# particular camera; it is there so that every screen can be used, and
# tested, with nothing plugged in.

SHAPE = (1100, 1300)              # half-size frame, in pixels: rows, columns
BLACK = 48                        # what a dark pixel reads, by the sensor's offset
SKY_LEVEL = 300.0                 # the sky's own light a half-size pixel, in two seconds
READ_NOISE, GRAIN = 3.0, 2.0      # counts of noise in the dark, and the square of it a count of light adds
BEST_FOCUS = 1.5                  # star width in pixels at best focus
HOME_ERROR = (1.5, -1.0)          # how far a home position set by eye leaves the axes off: RA, Dec (degrees)
SLACK = (0.35, 0.067)             # the gears' slack, RA and Dec (degrees), lost at every reversal: the owner's EQ3 Pro's (0.3-0.4, 11 December 2026; 240", 13 December)
POLAR_ERROR = (1.4, 0.8)          # the pretend mount's polar axis: degrees east of north, degrees too high
SKY = {"focus": 4, "cloud": False, "unplugged": False, "drift": True, "offset": [0.0, 0.0], "frames": 0,
       "cap": False, "panel": False, "dec_tube": None, "nova": None, "target": "demo", "aim": [0.0, 0.0], "aimed_at": 0.0,
       "filter": 1, "filter_there_at": 0.0, "seccam_view": 0, "seccam_light": False, "seccam_ir": "Auto",       # pretendkit.py
       "polar": list(POLAR_ERROR), "home": list(HOME_ERROR), "slack": list(SLACK), "lead_out": False, "fault": None, "true_view": False,
       "replay": {}, "replayed": {}}
REPLAY_S = 10.0                   # a frame this long or longer is a picture's, and may be a real night's kept one (replayed)
DOUGHNUTS = 4.5                   # turns of the knob from focus beyond which a star is a doughnut
SHADOW = (0.36, 0.07)             # the secondary's shadow and how far off the middle it sits, shares of the ring: slightly out of collimation
DEMO_SCOPE = None                 # the simulated mount in this program, if one has been opened


def direct_demo(start, slew_seconds=2.0, top=None):
    """direct.py's stand-in for the handset on a SimulatedBoard, home
    recorded at the board's switch-on counts and the Dec direction checked,
    with the axes starting at `start` ("RA,Dec", the handset's axis angles in
    degrees). Its state is kept apart from the real mount's."""
    import filepaths
    import direct
    import records
    ra, dec = (float(x) for x in start.split(","))
    turn = SimulatedBoard.COUNTS / 360
    at = (direct.POWER_ON + round(ra * turn), direct.POWER_ON + round((dec - 90) * turn))
    state = filepaths.DEMO_DIRECT_MOUNT
    state.parent.mkdir(parents=True, exist_ok=True)
    records.write(state, {"home": [direct.POWER_ON, direct.POWER_ON], "dec_sign": 1}, indent=None)
    board = SimulatedBoard(goto_seconds=slew_seconds, start=at)
    real = direct.Board(board, top)
    real.log = state.parent / "demo-mount-orders.log"     # never the real mount's log
    return direct.DirectHandset(real, lambda: 0.0, state_file=state)


def handset_state():
    """Where the pretend handset keeps its axes between commands."""
    import config
    return config.DATA / "cache" / "demo_handset.json"


def _sky_file():
    import config
    return config.DATA / "cache" / "demo_sky.json"


def sky():
    """What the pretend sky and camera are doing: how far the focuser is from
    best focus (in turns of the knob), cloud, the lead pulled out, drift."""
    import json
    path = _sky_file()
    state = dict(SKY)
    if path.exists():
        try:
            state.update(json.loads(path.read_text(encoding="utf-8")))
        except ValueError:
            pass
    return state


def set_sky(**changes):
    # Under a lock: the camera counts its frames here while a person brings
    # the cloud over (31 December 2026: a frame's count put the cloud away again).
    import records

    def put(kept):
        state = dict(SKY, **kept)
        state.update(changes)
        state["focus"] = max(-12, min(12, round(float(state["focus"]), 3)))
        kept.clear()
        kept.update(state)
        return state
    path = _sky_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    return records.change(path, put, empty={})[1]


def replayed(state, seconds):
    """The next kept frame of a real night, where the target has a folder of them (`sky --replay TARGET FOLDER`) and the
    exposure is a picture's; else None. The frames are light-*.fits as stacking.save_light keeps them, already calibrated
    and set on BLACK. Cloud lets a quarter of the light through, brightens the sky and uses no frame up. The frames were
    taken in focus on a real mount, so the pretend focus and drift do not touch them."""
    folder = state["replay"].get(str(state["target"]))
    kept = sorted(Path(folder).glob("light-*.fits")) if folder and seconds >= REPLAY_S else []
    if not kept:
        return None
    import numpy as np

    import stacking
    done = state["replayed"].get(str(state["target"]), 0)
    mosaic, header = stacking.load_light(kept[done % len(kept)])
    if state["cloud"]:
        light = (mosaic.astype(np.float32) - BLACK) * 0.25 + 60
        noise = np.random.default_rng(time.time_ns()).normal(0, 8, light.shape)
        mosaic = np.clip(np.rint(light + BLACK + noise), 0, 4095).astype(np.uint16)
    else:
        set_sky(replayed=dict(state["replayed"], **{str(state["target"]): done + 1}))
    header["DATE-OBS"] = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    return mosaic, header


def recentred():
    """The mount has just been aimed afresh: the target is back in the middle."""
    set_sky(offset=[0.0, 0.0])


def doughnut(radius):
    """A star far out of focus, `radius` pixels: the mirror's disc with the secondary's shadow in it, its light adding up to 1."""
    import numpy as np
    side = int(radius) + 2
    y, x = np.mgrid[-side:side + 1, -side:side + 1]
    ring = ((np.hypot(y, x) < radius) & (np.hypot(y - SHADOW[1] * radius, x) > SHADOW[0] * radius)).astype(np.float32)
    return ring / ring.sum()


def star_field(name, count=140):
    """The same made-up stars every time for the same target."""
    import zlib

    import numpy as np
    rng = np.random.default_rng(zlib.crc32(str(name).encode()))
    xy = np.column_stack([rng.uniform(40, SHAPE[1] - 40, count), rng.uniform(40, SHAPE[0] - 40, count)])
    return xy, rng.uniform(2e4, 2e5, count)


def spots(xy, light, sigma):
    """(3, rows, columns): a round star at each (x, y) with its light in R, G and B."""
    import numpy as np
    image = np.zeros((3, *SHAPE), np.float32)
    reach = int(5 * sigma) + 2
    near = np.arange(-reach, reach + 1)
    for (x, y), rgb in zip(xy, light, strict=True):
        x0, y0 = int(round(float(x))), int(round(float(y)))
        if not (reach < x0 < SHAPE[1] - reach and reach < y0 < SHAPE[0] - reach):
            continue
        across, down = (np.exp(-(near + whole - at) ** 2 / (2 * sigma ** 2)) for whole, at in ((x0, x), (y0, y)))
        spot = np.outer(down / down.sum(), across / across.sum())
        image[:, y0 - reach:y0 + reach + 1, x0 - reach:x0 + reach + 1] += np.asarray(rgb)[:, None, None] * spot
    return image


@functools.lru_cache(maxsize=1)
def sensor():
    """The pretend sensor's own marks, the same in every frame: how much light each part gets (the corners a quarter
    down, three specks of dust), and its hot pixels, in counts a second."""
    import numpy as np
    rows, columns = SHAPE
    yy, xx = np.mgrid[0:rows, 0:columns].astype(np.float32)
    dim = 1 - 0.25 * ((xx - columns / 2) ** 2 + (yy - rows / 2) ** 2) / ((columns / 2) ** 2 + (rows / 2) ** 2)
    for x, y in ((310, 240), (905, 700), (560, 930)):
        dim -= 0.06 * np.exp(-((np.hypot(xx - x, yy - y) - 16) / 6) ** 2)
    rng = np.random.default_rng(183)
    hot = np.zeros((rows * 2, columns * 2), np.float32)
    hot[rng.integers(0, rows * 2, 1500), rng.integers(0, columns * 2, 1500)] = rng.exponential(60, 1500)
    return dim, hot


class SimulatedCamera:
    """Stands where camera.Camera would: frame(seconds) gives a raw Bayer
    mosaic and a header, as the real one does."""
    name = "simulated camera"
    DRIFT = (1.4, -0.8)        # pixels the stars move between frames while the drift is on

    def __init__(self, port=None, gain=300, wait=None):
        import os
        # TY_DEMO_FAST skips the waiting.
        self.gain, self.wait = gain, os.environ.get("TY_DEMO_FAST") != "1" if wait is None else wait
        self.binning = 1

    def use(self, profile):
        """As camera.Camera.use: the binning its frames now come with."""
        from camerainfo import PROFILES
        self.binning = PROFILES[profile]
        return self.binning

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        pass

    close = __exit__

    def exposed(self, state, offset, seconds, n, region=None):
        """The sensor's reading of the pretend sky, each pixel with noise of its own: the target's real field where it
        has been fetched (planning/pretendsky.py), else made-up stars; dimmer at the corners; a black level and hot
        pixels, which are all there is with the cap on; or an even light, for flats."""
        import numpy as np

        from planning import pretendsky
        from planning import pretendmoon
        rows, columns = SHAPE
        dim, hot = sensor()
        rng = np.random.default_rng(n)
        from planning import pretendland
        ground = None if state["cap"] or state["panel"] else pretendland.view(state, seconds, SHAPE)
        if pretendmoon.ready(state["target"]) and not state["cap"] and not state["panel"] and pretendland.tube() is None:
            shape = pretendmoon.MOON_SHAPE if state["target"] == "Moon" else SHAPE
            return self.read_out(pretendmoon.seen(state, seconds, self.gain, shape, n, region), rng) + BLACK
        planes = np.zeros((3, rows, columns), np.float32)
        light = min(seconds, 4.0) / 2 * (0.25 if state["cloud"] else 1.0)
        if state["panel"]:
            planes = dim * np.array([0.8, 1.0, 0.9], np.float32)[:, None, None] * 24000.0 * seconds
        elif not state["cap"]:
            far = abs(state["focus"]) > DOUGHNUTS
            blur = 0 if far else 0.45 * abs(state["focus"])
            field = pretendsky.load(state.get("target", "demo"))
            if field is None:
                xy, flux = star_field(state.get("target", "demo"))
                stars = np.column_stack([xy + offset, np.repeat(flux[:, None], 3, axis=1)])
            else:
                from scipy.ndimage import gaussian_filter, shift
                m = pretendsky.MARGIN
                stars = field["stars"] + np.array([offset[0] - m, offset[1] - m, 0, 0, 0], np.float32)
                if state["nova"] is not None:       # a new star in it, for the searches to find: 2.6' from the middle
                    shine = pretendsky.ZERO * 10 ** (-0.4 * (state["nova"] - 10))
                    stars = np.vstack([stars, [columns / 2 + 95 + offset[0], rows / 2 - 70 + offset[1], shine, shine, shine]])
                planes = light * np.array([shift(gaussian_filter(g, blur) if blur else g, (offset[1], offset[0]), order=1)
                                           [m:m + rows, m:m + columns] for g in field["glow"]])
            if state.get("trail"):              # the tube is not going with the sky: each star drawn out along RA
                steps = np.linspace(0, state["trail"], min(60, int(state["trail"]) + 2))
                share = np.array([1, 1, *[1 / len(steps)] * 3])
                stars = np.vstack([stars * share + np.array([step, 0, 0, 0, 0]) for step in steps])
            planes = dim * (planes + spots(stars[:, :2], stars[:, 2:] * light, BEST_FOCUS + blur)
                            + SKY_LEVEL * min(seconds, 4.0) / 2)
            if far:                             # the mirror's shape in every star, its shadow a little off the middle
                from scipy.signal import fftconvolve
                ring = doughnut(2.6 * abs(state["focus"]))
                planes = np.array([fftconvolve(p, ring, mode="same") for p in planes])
            if ground is not None:
                planes = np.where(ground[1], 0, planes) + ground[0] * 4
        return self.read_out(planes / 4, rng) + BLACK + hot * min(seconds, 60.0)

    @staticmethod
    def read_out(planes, rng):
        """The three colours' light as the sensor's RGGB pixels, each with noise of its own."""
        import numpy as np
        mosaic = np.empty((planes.shape[1] * 2, planes.shape[2] * 2), np.float32)
        for (row, column), plane in zip(((0, 0), (0, 1), (1, 0), (1, 1)), (0, 1, 1, 2), strict=True):
            mosaic[row::2, column::2] = planes[plane]
        return mosaic + np.sqrt(READ_NOISE ** 2 + GRAIN * np.maximum(mosaic, 0)) * rng.standard_normal(mosaic.shape, np.float32)

    def video(self, seconds, count, roi=None, timeout=5.0):
        """As altair.Camera.video, of the Moon or Jupiter: (mosaic, seconds since the first, frame number). A frame takes the
        time it takes to make, which is slower than a real camera sends them."""
        import numpy as np
        began = time.perf_counter()
        for n in range(1, count + 1):
            state = sky()
            mosaic = self.exposed(state, state["offset"], seconds, state["frames"] + n, roi)
            yield np.clip(mosaic, 0, 4095).astype(np.uint16), time.perf_counter() - began, n
        set_sky(frames=state["frames"] + count)

    def frame(self, seconds):
        import numpy as np

        from indi import IndiError
        state = sky()
        if state["unplugged"]:
            raise IndiError("the camera was unplugged (the demo's pretend camera: plug it back in on the Demo screen)")
        real = replayed(state, seconds)
        if self.wait:
            # A frame takes its exposure (4 s at most, unless a real night is played back) and a little more; a binned one, less more.
            time.sleep((seconds if real else min(seconds, 4.0)) + 0.4 / self.binning)
        if real:
            return real
        n = state["frames"] + 1
        offset = state["offset"]
        taken = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
        if state["true_view"]:
            state = dict(state, **seen_from(state, seconds, taken))
        if state["drift"]:
            offset = [offset[0] + self.DRIFT[0], offset[1] + self.DRIFT[1]]
        set_sky(frames=n, offset=offset)
        mosaic = self.exposed(state, offset, seconds, n)
        if self.binning > 1:
            # Each block of sensor pixels averaged into one, as a binned camera sends it.
            b = self.binning
            mosaic = mosaic.reshape(mosaic.shape[0] // b, b, mosaic.shape[1] // b, b).mean(axis=(1, 3))
        # A FITS header, as the real camera's (22 December 2026: a dict took
        # the guided cards' (value, comment) as values, and the first guided
        # demo frame could not be saved).
        from astropy.io import fits
        header = fits.Header({"EXPTIME": float(seconds), "GAIN": float(self.gain), "BAYERPAT": "RGGB",
                              "DATE-OBS": taken})
        return np.clip(mosaic, 0, 4095).astype(np.uint16), header


class GuideLibrary:
    """The guide camera's library as guidecam.py asks of it, for one frame at a time: a few stars, more light with a longer exposure."""

    def cameras(self):
        import camerainfo
        return [(camerainfo.GUIDE_CAMERA, "pretend")]

    def open(self, _id, **_):
        self.seconds, self.gained, self.frames = 0.5, 100, 0
        return self, (1280, 960)

    def close(self, handle):
        pass

    def gain(self, handle, gain):
        self.gained = gain
        return 0

    def exposure(self, handle, seconds):
        self.seconds = seconds
        return 0

    def pull(self, handle):
        import numpy as np
        time.sleep(self.seconds)
        self.frames += 1
        chance = np.random.default_rng(self.frames)
        frame = chance.normal(12, 2, (960, 1280))
        if not sky().get("cloud") and not sky().get("cap"):
            places = np.random.default_rng(7)
            down, across = np.mgrid[-6:7, -6:7]
            for x, y, light in zip(places.integers(10, 1270, 25), places.integers(10, 950, 25), 900 * places.power(0.4, 25)):
                frame[y - 6:y + 7, x - 6:x + 7] += light * self.seconds * self.gained / 100 * np.exp(-(down ** 2 + across ** 2) / 5)
        return 1280, 960, np.clip(frame, 0, 255).astype("uint8").tobytes()


def tilted(hour_angle, dec, latitude):
    """Where a mount whose polar axis is out by POLAR_ERROR really points
    when its axes say (hour angle, Dec): the whole sky as the mount sees it,
    turned so that its pole lands where its axis actually aims."""
    import math

    import numpy as np
    h, d, lat = math.radians(hour_angle), math.radians(dec), math.radians(latitude)
    believed = np.array([math.cos(d) * math.cos(h), math.cos(d) * math.sin(h), math.sin(d)])
    # The axis as a vector, pole-and-meridian axes: from its height and bearing.
    east_by, high_by = sky().get("polar") or POLAR_ERROR
    alt, az = math.radians(latitude + high_by), math.radians(east_by)
    up, north, east = math.sin(alt), math.cos(alt) * math.cos(az), math.cos(alt) * math.sin(az)
    axis = np.array([up * math.cos(lat) - north * math.sin(lat), -east, up * math.sin(lat) + north * math.cos(lat)])
    pole = np.array([0.0, 0.0, 1.0])
    about = np.cross(pole, axis)
    sine, cosine = np.linalg.norm(about), float(pole @ axis)
    if sine < 1e-12:
        return hour_angle, dec
    k = about / sine
    real = believed * cosine + np.cross(k, believed) * sine + k * (k @ believed) * (1 - cosine)
    return math.degrees(math.atan2(real[1], real[0])), math.degrees(math.asin(max(-1.0, min(1.0, real[2]))))


def restart_handset(state=None):
    """The pretend handset switched off and on: wherever the tube is becomes
    its home, as a real one takes it. So a true home, then this, leaves home
    right; done with the tube elsewhere, it leaves home that far out."""
    scope = SimulatedHandset(state=state or handset_state())
    scope._advance()
    ra_out, dec_out = sky()["home"]
    out = [round((scope.ra_axis + 180) % 360 - 180 + ra_out, 4), round(scope.dec_axis - 90 + dec_out, 4)]
    scope.ra_axis, scope.dec_axis, scope.rates, scope.tracking = 0.0, 90.0, {16: 0.0, 17: 0.0}, False
    scope._keep()
    return set_sky(home=out)


def _pointings():
    import config
    return config.DATA / "cache" / "demo_pointings.json"


def seen_from(state, seconds, taken):
    """What a frame taken now shows, by where the tube is: {"target", "trail"}. The target's own field within 0.3° of it, else the
    stars of that place; drawn out when the tube is not going with the sky. Where it was is kept for a solve of the saved frame."""
    import math

    import mount
    import records
    scope = looked_at()
    ra, dec = pointing(mount.Mount(None, handset=scope, watch=False))
    records.change(_pointings(), lambda kept: kept.update({taken: [ra, dec]}), empty={})
    try:
        there = mount.find_target(state["target"])
        off = math.hypot(((ra - there["ra"] + 180) % 360 - 180) * math.cos(math.radians(dec)), dec - there["dec"])
    except Exception:       # noqa: BLE001 - "demo", or a name no list has
        off = 99.0
    follows = scope.tracking and gears()[0] is not None
    return {"target": state["target"] if off < 0.3 else f"{ra:.0f} {dec:.0f}",
            "trail": 0 if follows else min(300.0, 15.04 * math.cos(math.radians(dec)) * seconds / 1.32)}


def solve_kept(path):
    """A saved frame's place as it was taken (true view only), or None."""
    from astropy.io import fits
    try:
        kept = json.loads(_pointings().read_text(encoding="utf-8")).get(fits.getheader(path).get("DATE-OBS"))
    except (OSError, ValueError):
        kept = None
    return kept and {"ra": kept[0], "dec": kept[1], "rotation": 0.0, "scale": 1.32, "seconds": 0.4}


def solve(image, ra_hint=None, dec_hint=None, radius=30, **_):
    """A pretend plate solve: where the simulated mount is really aimed,
    which is where its handset believes plus the error a home position set by
    eye leaves. So a GoTo with centring has something real to correct."""
    if sky()["cloud"]:
        return None                      # no stars through cloud, as for real
    # Per pixel of the picture given, as a real solve's: 1.32"/px on the
    # unbinned frame's 2x2 pixels (SHAPE), twice that on a binned one's.
    # A stack is a little smaller than its frames: cut, not shrunk.
    scale = 1.32 * max(1, round(SHAPE[1] / image.shape[1]))
    answer = {"rotation": 0.0, "scale": scale, "seconds": 0.4,
              "cd": [[-scale / 3600, 0.0], [0.0, scale / 3600]]}
    scope = DEMO_SCOPE
    if scope is None and sky()["true_view"]:
        import mount
        scope = mount.Mount(None, handset=looked_at(), watch=False)
    if scope is None:
        if ra_hint is None:
            return None
        # A kept frame or stack, with no pretend mount to ask: its stars are the real ones (planning/pretendsky.py), so the
        # real solver finds where it is, or, with none here, the stars it was drawn from do; made-up stars are taken to be where they were aimed.
        from solve import astap
        try:
            found = astap(image, ra_hint, dec_hint, min(radius, 1), round(image.shape[0] * scale / 3600, 3), 45)
        except Exception:       # noqa: BLE001 - not installed, or its star database is not
            found = None
        if not found:
            from planning import pretendsky
            ra, dec = pretendsky.where(image, ra_hint % 360, dec_hint, scale) or (ra_hint % 360, dec_hint)
            found = dict(answer, ra=ra, dec=dec)
        return found
    ra, dec = pointing(scope)
    return dict(answer, ra=ra, dec=dec)


def pointing(scope):
    """(RA, Dec) in degrees where the pretend tube really points, J2000."""

    from astropy import units as u
    from astropy.coordinates import HADec, ICRS, SkyCoord
    from astropy.time import Time

    import config
    import filepaths
    from planning import targets
    site = config.load()["site"]
    offset = json.loads(filepaths.HANDSET_CLOCK.read_text(encoding="utf-8"))["offset_deg"] if filepaths.HANDSET_CLOCK.exists() else 0.0
    ra_handset, dec_handset = scope.radec()
    import mount
    ra_out, dec_out = sky()["home"]
    if mount.over_pole(scope.axes()[1]):        # the Dec axis's error, seen from the other side of the pole
        dec_out = -dec_out
    ahead = getattr(scope.s, "ahead", None) or [0.0, 0.0]        # the counts are the motors'; the tube may be standing in the slack
    dec_out += -ahead[1] if mount.over_pole(scope.axes()[1]) else ahead[1]
    hour_angle = targets.wrap(targets.true_sidereal(site) + offset - ra_handset) + ra_out + ahead[0]
    hour_angle, dec = tilted(hour_angle, targets.wrap(dec_handset) + dec_out, site["latitude"])
    spot = SkyCoord(HADec(ha=hour_angle * u.deg, dec=dec * u.deg,
                          obstime=Time.now(), location=targets.location(site))).transform_to(ICRS())
    return float(spot.ra.deg), float(spot.dec.deg)


class PretendPhd2:
    """A pretend PHD2 for trying phd2.py with no PHD2: its event server's
    protocol (JSON lines on TCP; calls answered by id, events as they
    happen), with guide steps every `cycle` seconds a little off the star,
    dithers, pauses and stops. `lose_star()` makes it lose the star once.
    Not PHD2: its timings and errors are made up."""

    def __init__(self, cycle=0.5, scale=1.5, settle_s=1.0, port=0):
        import socket
        import threading
        self.cycle, self.scale, self.settle_s = cycle, scale, settle_s
        self.state, self.frame, self.lose, self.stalled = "Stopped", 0, False, False
        self.profile = "pretend rig"
        self.server = socket.socket()
        self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.server.bind(("127.0.0.1", port))
        self.server.listen(4)
        self.port = self.server.getsockname()[1]
        self.clients, self.lock = [], threading.Lock()
        threading.Thread(target=self._accept, daemon=True).start()
        threading.Thread(target=self._steps, daemon=True).start()

    def address(self):
        return f"127.0.0.1:{self.port}"

    def lose_star(self):
        self.lose = True

    def stall(self, on=True):
        """Stops sending guide steps while still saying it is guiding."""
        self.stalled = on

    def _send(self, conn, message):
        import json
        try:
            conn.sendall((json.dumps(message) + "\r\n").encode())
        except OSError:
            pass

    def _event(self, name, **fields):
        with self.lock:
            for conn in list(self.clients):
                self._send(conn, {"Event": name, "Timestamp": time.time(), "Host": "pretend", "Inst": 1, **fields})

    def _accept(self):
        import threading
        while True:
            conn, _ = self.server.accept()
            with self.lock:
                self.clients.append(conn)
            self._send(conn, {"Event": "Version", "Timestamp": time.time(), "PHDVersion": "pretend", "MsgVersion": 1})
            self._send(conn, {"Event": "AppState", "Timestamp": time.time(), "State": self.state})
            threading.Thread(target=self._serve, args=(conn,), daemon=True).start()

    def _settle(self, ok=True):
        import threading

        def later():
            self._event("SettleBegin")
            time.sleep(self.settle_s)
            self._event("SettleDone", Status=0 if ok else 1, Error="" if ok else "star lost")
        threading.Thread(target=later, daemon=True).start()

    def _serve(self, conn):
        import json
        pending = b""
        while True:
            try:
                data = conn.recv(4096)
            except OSError:
                return
            if not data:
                return
            pending += data
            while b"\n" in pending:
                line, pending = pending.split(b"\n", 1)
                call = json.loads(line)
                method, ident = call.get("method"), call.get("id")
                result = 0
                if method == "get_app_state":
                    result = self.state
                elif method == "get_connected":
                    result = True
                elif method == "get_pixel_scale":
                    result = self.scale
                elif method == "get_settling":
                    result = False      # its settle is over before guide or dither answers
                elif method == "get_exposure":
                    result = int(max(self.cycle - 0.25, 0.05) * 1000)
                elif method == "get_profile":
                    result = {"id": 1, "name": self.profile}
                elif method == "get_current_equipment":
                    result = {"camera": {"name": "Pretend guide camera", "connected": True},
                              "mount": {"name": "Pretend mount", "connected": True}}
                elif method == "guide":
                    self.state = "Guiding"
                    self._event("StartGuiding")
                    self._settle()
                elif method == "dither":
                    self._event("GuidingDithered", dx=call["params"]["amount"], dy=0)
                    self._settle()
                elif method == "stop_capture":
                    self.state = "Stopped"
                    self._event("GuidingStopped")
                elif method == "set_paused":
                    self.state = "Paused"
                    self._event("Paused")
                elif method not in ("set_exposure", "loop"):
                    self._send(conn, {"jsonrpc": "2.0", "error": {"code": 1, "message": f"no method {method}"},
                                      "id": ident})
                    continue
                self._send(conn, {"jsonrpc": "2.0", "result": result, "id": ident})

    def _steps(self):
        import random
        while True:
            time.sleep(self.cycle)
            if self.state != "Guiding" or self.stalled:
                continue
            self.frame += 1
            if self.lose:
                self.lose = False
                self._event("StarLost", Frame=self.frame, Status=-1, ErrorCode=1)
                continue
            self._event("GuideStep", Frame=self.frame, Time=self.frame * self.cycle, Mount="pretend",
                        RADistanceRaw=random.gauss(0, 0.3), DECDistanceRaw=random.gauss(0, 0.3))


def keep_fields(names):
    """0 when every field named is kept."""
    import focus
    import mount
    import polaralign
    from planning import pretendsky
    names = names or [*polaralign.RICH_FIELDS, *focus.FIELDS, "M13", "M27", "M31", "M33", "M42", "M45", "M51", "M57", "M81"]
    places = [mount.find_target(name) for name in dict.fromkeys(names)]
    missing = [it["id"] for it in places if not pretendsky.fetch(it["id"], it["ra"], it["dec"], kind=it.get("kind") or "")]
    print(f"{len(places) - len(missing)} of {len(places)} fields kept" + (f"; not {', '.join(missing)}" if missing else ""))
    return 1 if missing else 0


def main(argv=None):
    import argparse
    import config
    ap = argparse.ArgumentParser(description="The demo's pretend sky and camera (TY_DEMO=1 only).")
    sub = ap.add_subparsers(dest="what", required=True)
    sk = sub.add_parser("sky", help="say or change what the pretend sky and camera are doing")
    for key in ("cloud", "unplugged", "drift"):
        sk.add_argument(f"--{key}", choices=("on", "off"))
    sk.add_argument("--focus", type=int, help="turns from best focus, -12 to 12 (0: in focus)")
    sk.add_argument("--nova", type=float, metavar="MAG", help="a new star of this magnitude in the target's field, for the searches to find; 99 takes it away")
    sk.add_argument("--polar", type=float, nargs=2, metavar=("EAST", "HIGH"), help="the polar axis's error in degrees: 0 0, the bolts turned right")
    sk.add_argument("--home", type=float, nargs=2, metavar=("RA", "DEC"), help="how far out home is on each axis in degrees: 0 0, right")
    sk.add_argument("--slack", type=float, nargs=2, metavar=("RA", "DEC"), help="the gears' slack on each axis in degrees, lost at every reversal: 0 0, none")
    sk.add_argument("--lead-out", choices=("on", "off"), help="the motors' lead out of the mount: the counts go on and the tube stays")
    sk.add_argument("--fault", choices=("clutch", "driver", "none"), help="clutch: RA counts and its motor runs, and the tube stays; driver: both axes "
                                                                          "count and neither motor runs, until ./ty indimount serve")
    sk.add_argument("--true-view", choices=("on", "off"), help="pictures, solves, the security camera and its sound follow the tube itself")
    sk.add_argument("--replay", nargs=2, metavar=("TARGET", "FOLDER"), help="play a real night's kept frames back for this target, from the first, in exposures of "
                                                                            "10 s and longer; the folder \"off\": stop")
    sub.add_parser("restart", help="switch the pretend handset off and on: where the tube is becomes its home")
    fields = sub.add_parser("fields", help="fetch and keep the real stars of these targets' fields now, so that nothing waits for a catalogue later; none named: "
                                           "those a night's setup may focus in, and some to look at")
    fields.add_argument("target", nargs="*")
    args = ap.parse_args(argv)
    if not config.DEMO:
        print("Only in the demo (TY_DEMO=1): this changes the pretend sky, never a real one.")
        return 2
    if args.what == "restart":
        print(json.dumps(restart_handset()))
        return 0
    if args.what == "fields":
        return keep_fields(args.target)
    changes = {k: getattr(args, k) == "on" for k in ("cloud", "unplugged", "drift", "lead_out", "true_view") if getattr(args, k)}
    if args.fault:
        changes["fault"] = None if args.fault == "none" else args.fault
    if args.focus is not None:
        changes["focus"] = args.focus
    if args.nova is not None:
        changes["nova"] = None if args.nova >= 30 else args.nova
    if args.polar is not None:
        changes["polar"] = args.polar
    if args.slack is not None:
        changes["slack"] = args.slack
    if args.home is not None:
        changes["home"] = args.home
    if args.replay:
        target, folder = args.replay
        now = sky()
        others = {key: {t: v for t, v in now[key].items() if t != target} for key in ("replay", "replayed")}
        changes.update(others)
        if folder != "off":
            if not any(Path(folder).glob("light-*.fits")):
                print(f"No light-*.fits in {folder}.")
                return 2
            changes["replay"][target] = str(Path(folder).resolve())
    print(json.dumps(set_sky(**changes) if changes else sky()))
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
