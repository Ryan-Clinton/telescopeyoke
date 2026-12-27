"""The security camera's view of the telescope, for the stream.

Shown only once [stream] camera_crop in config.toml says which part of the
picture is the telescope: [left, top, right, bottom] as shares of the
picture once it is turned (camera_turn, 0 or 180). The whole picture
is [0, 0, 1, 1]. Nothing in it is hidden (the owner, 27 December 2026).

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
            "feed": "sub" if found.get("camera_feed") == "sub" else "main"}


WAITING = config.DATA / "cache" / "stream-waiting.json"
TURNED = 10                 # a patch of the picture this many levels from its average: the camera is turning


def waiting():
    """The sky by this camera while the stream waits for it to clear, as settings() gives a view, or None: asked for
    with ./ty stream waiting (the owner, 26 December 2026: "broadcast the security cam and say waiting for the sky
    to clear"). Only while the kit is recorded bagged: once it
    is out again the telescope has the stream."""
    import kitwatch
    found = records.read(WAITING, None) if WAITING.exists() and kitwatch.status().get("state") == "bagged" else None
    return {"crop": tuple(found["crop"]), "turn": int(found["turn"]), "feed": "main"} if found else None


def filters(s, size=SIZE, fps=FPS):
    left, top, right, bottom = s["crop"]
    turn = "hflip,vflip," if s["turn"] == 180 else ""
    # The Reolink's levels run 0 to 255 and its feed does not say so: read as the usual 16 to 235, all the shadows
    # of a night garden were cut to black (27 December 2026).
    return (f"fps={fps},scale=in_range=full:out_range=full,{turn}crop=iw*{right - left:.4f}:ih*{bottom - top:.4f}:iw*{left:.4f}:ih*{top:.4f},"
            f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,crop={size[0]}:{size[1]}")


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
SEEN_S = 20                 # someone at the telescope stays on the picture so long after they last moved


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


MOVE_SIZE = 80, 60          # the whole view this small, twice a second, is looked at for movement
MOVED, CELLS = 5, 60        # someone there: this many cells changed by more than this many levels of 255, twice running
#                             in a second (27 December 2026: hundreds with the owner there. The Moon coming out from
#                             cloud lights the whole wall, 1,000 cells, but over several seconds: under 20 in any one)


class Visitor:
    """Whether someone is at the telescope: movement in the camera's small feed, watched while `wanted`. The camera's
    own person detection missed the owner in the dark garden (27 December 2026)."""

    def __init__(self, source=_source, run=subprocess.Popen):
        self.source, self.popen, self.process = source, run, None
        self.wanted, self.seen_at = False, 0.0
        self.before, self.moving = [], 0
        self.stopped = threading.Event()

    def start(self):
        threading.Thread(target=self.run, daemon=True).start()
        return self

    def here(self, now=None):
        return (now or time.time()) - self.seen_at < SEEN_S

    def look(self, small, now=None):
        """One small grey picture against the one a second before."""
        small = np.asarray(small, np.float32)
        self.before = [*self.before[-2:], small]
        change = small - self.before[0]
        cells = int((np.abs(change - np.median(change)) > MOVED).sum())     # less a change of the whole exposure
        self.moving = self.moving + 1 if cells >= CELLS else 0
        if self.moving >= 2:
            self.seen_at = now or time.time()

    def run(self):
        while not self.stopped.is_set():
            if self.wanted:
                try:
                    self.read()
                except (Exception, SystemExit):      # noqa: BLE001 - off, or busy: tried again in a while
                    self.stopped.wait(15)
            self.stopped.wait(1)

    def read(self):
        address, _ = self.source("sub")
        w, h = MOVE_SIZE
        rtsp = ["-rtsp_transport", "tcp", "-timeout", "10000000"] if address.startswith("rtsp") else []
        self.before, self.moving = [], 0
        self.process = self.popen(
            ["ffmpeg", "-loglevel", "error", *rtsp, "-i", address, "-an", "-vf",
             f"fps=2,scale={w}:{h}:flags=area:in_range=full:out_range=full,format=gray", "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        try:
            while self.wanted and not self.stopped.is_set():
                data = self.process.stdout.read(w * h)
                if len(data) < w * h:
                    raise RuntimeError("the feed stopped")
                self.look(np.frombuffer(data, np.uint8).reshape(h, w))
        finally:
            self.process.kill()
            self.process.wait()
            self.process.stdout.close()

    def stop(self):
        self.stopped.set()
        if self.process is not None:
            self.process.kill()


def patches(picture, n=58):
    """The picture's mean level in squares of `n` pixels: a star or the grain does not show in one, a turn does."""
    grey = picture.mean(axis=2)
    h, w = (v // n * n for v in grey.shape)
    return grey[:h, :w].reshape(h // n, n, w // n, n).mean(axis=(1, 3))


class SkyView(ScopeCam):
    """The waiting screen's picture: the last seconds averaged, so faint stars stand out of the grain, and
    brightened. The average starts afresh when the view changes (the camera turning), so nothing smears."""

    def __init__(self, s, **more):
        super().__init__(s, **more)
        self.mean = None
        self.useful, self.shown = (lambda picture: True), self.brightened

    def brightened(self, picture):
        if self.mean is None or np.abs(patches(picture) - patches(self.mean)).max() > TURNED:
            self.mean = picture.astype(np.float32)
        else:
            self.mean = self.mean + 0.1 * (picture - self.mean)
        return np.clip((self.mean - np.median(self.mean[::8, ::8])) * 3 + 55, 0, 255).astype(np.uint8)


def still(source, s, at=None):
    """One picture from a feed or a recording, as the stream would show it."""
    cmd = command(source, s, one=True)
    if at is not None:
        cmd[3:3] = ["-ss", str(at)]
    data = subprocess.run(cmd, capture_output=True, timeout=30).stdout
    return np.frombuffer(data, np.uint8).reshape(SIZE[1], SIZE[0], 3) if len(data) == SIZE[0] * SIZE[1] * 3 else None
