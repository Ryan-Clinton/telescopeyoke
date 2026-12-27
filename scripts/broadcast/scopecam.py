"""The security camera's view of the telescope, for the stream.

Shown only once [stream] camera_crop in config.toml says which part of the
picture is the telescope: [left, top, right, bottom] as shares of the
picture once it is turned (camera_turn, 0 or 180). Everything outside it (the
house's doors and windows) is cut off as the feed is read, so it never
reaches the stream. A window left inside the crop is painted black as the
feed is read: camera_hide, a list of [left, top, right, bottom] as shares of
the cropped picture.

One ffmpeg reads the feed on its own thread, without sound. Nothing waits for
it, and it never touches the camera's lights: a picture too dark to show the
telescope is not shown, and the feed is then looked at once a minute rather
than read all night.
"""
import subprocess
import threading
import time

import numpy as np

import config
import records

SIZE = (1274, 870)         # as large as the stream shows it (streamlook.STACK_BOX)
FPS = 5
STALE_S = 5                # a picture older than this is not now
DARK_S = 20                # dark for this long: stop reading
LOOK_S = 60                # and look again this often
BRIGHT, SHARE = 24, 0.25   # enough light: this share of the picture above this level of 255


def settings():
    """{"crop", "turn", "feed"}, or None when no crop is set."""
    found = config.hardware().get("stream", {})
    crop = found.get("camera_crop")
    try:
        left, top, right, bottom = (float(v) for v in crop)
    except (TypeError, ValueError):
        return None
    if not (0 <= left < right <= 1 and 0 <= top < bottom <= 1):
        return None
    return {"crop": (left, top, right, bottom), "turn": int(found.get("camera_turn", 0)),
            "hide": [tuple(float(v) for v in box) for box in found.get("camera_hide", [])],
            "feed": "sub" if found.get("camera_feed") == "sub" else "main"}


WAITING = config.DATA / "cache" / "stream-waiting.json"
WINDOW, WINDOWS = 150, 0.0005   # a lit window: more than this share of the picture above this level of 255
TURNED, SETTLE_S = 10, 8        # a patch of sky this many levels from its average: the camera turning; held back so long


def waiting():
    """The sky by this camera while the stream waits for it to clear, as settings() gives a view, or None: asked for
    with ./ty stream waiting (the owner, 26 December 2026: "broadcast the security cam and say waiting for the sky
    to clear"). Its crop holds sky alone, on the camera's "sky" framing. Only while the kit is recorded bagged: once it
    is out again the telescope has the stream."""
    import kitwatch
    found = records.read(WAITING, None) if WAITING.exists() and kitwatch.status().get("state") == "bagged" else None
    return {"crop": tuple(found["crop"]), "turn": int(found["turn"]), "feed": "main"} if found else None


def filters(s, size=SIZE, fps=FPS):
    left, top, right, bottom = s["crop"]
    turn = "hflip,vflip," if s["turn"] == 180 else ""
    return (f"fps={fps},{turn}crop=iw*{right - left:.4f}:ih*{bottom - top:.4f}:iw*{left:.4f}:ih*{top:.4f},"
            f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]}"
            + "".join(f",drawbox=x={round(a * size[0])}:y={round(b * size[1])}:w={round((c - a) * size[0])}"
                      f":h={round((d - b) * size[1])}:color=black:t=fill" for a, b, c, d in s.get("hide", ())))


def command(source, s, size=SIZE, one=False):
    rtsp = ["-rtsp_transport", "tcp", "-timeout", "10000000"] if source.startswith("rtsp") else []
    return ["ffmpeg", "-loglevel", "error", *rtsp, "-i", source, "-an", "-vf", filters(s, size),
            *(["-frames:v", "1"] if one else []), "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]


def useful(picture, share=SHARE):
    """Whether there is light to see the telescope by: a lit laptop screen in
    a black garden is not enough."""
    return float((np.asarray(picture)[::8, ::8].mean(axis=2) > BRIGHT).mean()) >= share


def _source(feed):
    import reolink
    with reolink.Camera() as camera:
        return camera.rtsp_url(feed), camera.safe


class ScopeCam:
    hides = False           # a picture that is not useful is never kept (SkyView)

    """The newest picture of the telescope while `wanted`. `picture(now)` is
    it, or None when there is none worth showing."""

    def __init__(self, s, source=_source, run=subprocess.Popen, say=print):
        self.s, self.source, self.popen, self.say = s, source, run, say
        self.wanted, self.newest, self.at, self.lit_at = False, None, 0.0, 0.0
        self.stopped, self.process, self.told = threading.Event(), None, None
        self.nudge = threading.Event()
        self.useful, self.shown = useful, lambda picture: picture

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def want(self, wanted, now_please=False):
        """Read it or not; `now_please` does not wait for the next look (a
        slew is starting)."""
        self.wanted = wanted
        if now_please:
            self.nudge.set()

    def run(self):
        while not self.stopped.is_set():
            if self.wanted:
                self.nudge.clear()
                try:
                    self.read()
                except (Exception, SystemExit) as error:     # noqa: BLE001 - reolink ends with SystemExit when it is off
                    if not self.stopped.is_set() and str(error) != self.told:              # said once, not every minute
                        self.say(f"telescope camera: {error}")
                        self.told = str(error)
                self.nudge.wait(LOOK_S)
            self.stopped.wait(1)

    def read(self):
        """Read the feed until it ends, is not wanted or has been dark for DARK_S."""
        address, safe = self.source(self.s["feed"])
        n = SIZE[0] * SIZE[1] * 3
        self.process = self.popen(command(address, self.s), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            began = time.time()
            while self.wanted and not self.stopped.is_set():
                data = self.process.stdout.read(n)
                if len(data) < n:
                    raise RuntimeError(safe("the feed stopped"))
                picture, now = np.frombuffer(data, np.uint8).reshape(SIZE[1], SIZE[0], 3), time.time()
                if self.useful(picture):
                    self.lit_at, self.told = now, None
                    self.newest, self.at = self.shown(picture), now
                elif self.hides:
                    self.newest = None
                else:
                    self.newest, self.at = picture, now
                if now - max(began, self.lit_at) > DARK_S:
                    return
        finally:
            self.process.kill()
            self.process.wait()
            self.process.stdout.close()

    def picture(self, now=None):
        now = now or time.time()
        return self.newest if self.newest is not None and now - self.at < STALE_S and now - self.lit_at < STALE_S \
            else None

    def stop(self):
        self.stopped.set()
        self.nudge.set()
        if self.process is not None:
            self.process.kill()


LIFT = 5, 70                # a dark garden is brightened up to so many times, towards this mean level of 255
DIM_SHARE = 0.1             # the telescope against a dim wall, brightened, was 0.20 (27 December 2026)
SEEN_S = 20                 # someone at the telescope stays on the picture so long after the camera last saw them


class ScopeView(ScopeCam):
    """The telescope by night: brightened, so a slew in a dark garden shows."""

    def __init__(self, s, **more):
        super().__init__(s, **more)
        self.useful, self.shown = (lambda picture: useful(lifted(picture), DIM_SHARE)), lifted


def lifted(picture):
    """The picture brightened towards LIFT by its darker nine tenths: a lit window beside it does not hold it back."""
    small = np.asarray(picture)[::8, ::8].mean(axis=2)
    dark = small[small <= np.percentile(small, 90)].mean()
    times = min(LIFT[0], max(1.0, LIFT[1] / max(float(dark), 1.0)))
    return np.clip(np.asarray(picture).astype(np.float32) * times, 0, 255).astype(np.uint8)


class Visitor:
    """Whether someone is at the telescope, by the camera's own person detection (gearcam.py watch uses the same),
    asked every 3 s while `wanted`. Not known counts as nobody."""

    def __init__(self, camera=None):
        self.camera, self.wanted, self.seen_at = camera, False, 0.0
        self.stopped = threading.Event()

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def here(self, now=None):
        return (now or time.time()) - self.seen_at < SEEN_S

    def run(self):
        import reolink
        while not self.stopped.is_set():
            if self.wanted:
                try:
                    with (self.camera or reolink.Camera)() as cam:
                        began = time.time()
                        while self.wanted and not self.stopped.is_set() and time.time() - began < 1800:   # its login lasts an hour
                            if cam._call("GetAiState", {"channel": 0})["value"]["people"]["alarm_state"]:
                                self.seen_at = time.time()
                            self.stopped.wait(3)
                except (Exception, SystemExit):      # noqa: BLE001 - off, or busy: asked again in a while
                    self.stopped.wait(30)
            self.stopped.wait(1)

    def stop(self):
        self.stopped.set()


def patches(picture, n=58):
    """The picture's mean level in squares of `n` pixels: a star or the grain does not show in one, a turn does."""
    grey = picture.mean(axis=2)
    h, w = (v // n * n for v in grey.shape)
    return grey[:h, :w].reshape(h // n, n, w // n, n).mean(axis=(1, 3))


class SkyView(ScopeCam):
    """The night sky for the waiting screen: the last seconds averaged, so faint stars stand out of the grain, and
    brightened. A picture with a lit window in it, or unlike the last ones, is withheld at once and until SETTLE_S
    after: the camera is being turned (26 December 2026: a window's edge was on air for two seconds)."""
    hides = True

    def __init__(self, s, **more):
        super().__init__(s, **more)
        self.mean, self.turned_at = None, 0.0
        self.useful, self.shown = self.dark_sky, self.brightened

    def dark_sky(self, picture):
        lit = float((picture[::4, ::4].max(axis=2) > WINDOW).mean()) > WINDOWS
        if lit or (self.mean is not None and np.abs(patches(picture) - patches(self.mean)).max() > TURNED):
            self.mean, self.turned_at = None, time.time()
        return time.time() - self.turned_at > SETTLE_S

    def brightened(self, picture):
        self.mean = picture.astype(np.float32) if self.mean is None else self.mean + 0.1 * (picture - self.mean)
        return np.clip((self.mean - np.median(self.mean[::8, ::8])) * 3 + 55, 0, 255).astype(np.uint8)


def still(source, s, at=None):
    """One picture from a feed or a recording, as the stream would show it."""
    cmd = command(source, s, one=True)
    if at is not None:
        cmd[3:3] = ["-ss", str(at)]
    data = subprocess.run(cmd, capture_output=True, timeout=30).stdout
    return np.frombuffer(data, np.uint8).reshape(SIZE[1], SIZE[0], 3) if len(data) == SIZE[0] * SIZE[1] * 3 else None
