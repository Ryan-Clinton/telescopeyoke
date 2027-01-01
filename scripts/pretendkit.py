"""The demo's pretend devices beside the mount and camera (simulator.py): a filter wheel, a motor focuser and a security
camera. Each answers what the real one answers, so the real command runs on it unchanged; sxwheel.py, focuser.py and
reolink.py hand it out only in the demo (TY_DEMO=1). Nothing real is opened, and nothing here is a command."""
import time

import config
import simulator

FILTERS = "L,R,G,B,Ha,OIII,SII"         # the pretend wheel's, where the settings name none
TURN_S = 1.0                            # to the next filter
HALF_STEPS = 400                        # of the motor, to a turn of the knob
VIEWS = {0: "sky", 1: "scope"}          # the pretend security camera's saved framings


class WheelDevice:
    """A Starlight Xpress wheel's two bytes each way (sxwheel.Wheel._say): 0 asks, a filter's number turns to it."""

    def __init__(self):
        self.asked = None

    def write(self, data):
        where = simulator.sky()
        number = data[0] & 0x7F
        if number:
            here, total = where["filter"], len(FILTERS.split(","))
            away = min((number - here) % total, (here - number) % total)
            simulator.set_sky(filter=number, filter_there_at=time.time() + TURN_S * away)
        self.asked = True
        return len(data)

    def read(self, count, timeout_ms=0):
        if not self.asked:
            return []
        self.asked = None
        now = simulator.sky()
        return [now["filter"] if time.time() >= now["filter_there_at"] else 0, len(FILTERS.split(","))]

    def close(self):
        pass


class FocuserLink:
    """The motor focuser's serial line (firmware/focuser): :M turns it, and the pretend stars soften or sharpen with it."""

    def __init__(self):
        self.answer = b""
        self.step_seconds = 0.005

    def write(self, line):
        order = line.decode("ascii").strip()
        if order.startswith(":M"):
            steps = int(order[2:])
            time.sleep(min(3.0, abs(steps) * self.step_seconds))
            simulator.set_sky(focus=simulator.sky()["focus"] + steps / HALF_STEPS)
        said = {":T": "T 512", ":?": "TY focuser 1"}.get(order, f"OK {int(order[2:]) if order.startswith(':M') else order[1:]}")
        self.answer = said.encode("ascii") + b"\n"
        return len(line)

    def read(self, count=1):
        out, self.answer = self.answer[:count], self.answer[count:]
        return out

    def reset_input_buffer(self):
        self.answer = b""

    def close(self):
        pass


def backdrop(now, high=720, wide=1280):
    """The pretend security camera's picture without the telescope: the sky with its stars or cloud."""
    import numpy as np
    from PIL import Image
    rng = np.random.default_rng(7)
    rows = np.linspace(0, 1, high)[:, None]
    image = np.repeat((14 + 16 * rows)[:, :, None], wide, axis=1) * np.array([0.8, 0.95, 1.25])
    if now["cloud"]:
        from scipy.ndimage import gaussian_filter
        image += (gaussian_filter(rng.normal(0, 1, (high, wide)), 45) * 900 + 26)[:, :, None]
    else:
        for x, y, light in zip(rng.integers(0, wide - 2, 170), rng.integers(0, high - 2, 170), rng.exponential(60, 170) + 40, strict=True):
            image[y:y + 2, x:x + 2] += light
    return Image.fromarray(np.clip(image + rng.normal(0, 2, image.shape), 0, 255).astype(np.uint8))


def drawn(now, picture):
    """`picture` (a backdrop) with the telescope as it stands now, where the view is of it. Upside down, as the real camera hangs, so
    the command turns it the right way up."""
    import math

    from PIL import Image, ImageDraw
    draw = ImageDraw.Draw(picture)
    if now["seccam_view"] == 1:
        lit = 190 if now["seccam_light"] else 62
        shade = (lit, lit, lit)
        for foot in (500, 640, 780):
            draw.line([(640, 470), (foot, 715)], fill=shade, width=12)
        # Where the tube is, not the motors' counts: with the motors' lead out the counts go on and it stands still.
        ra, dec = simulator.tube_axes(simulator.looked_at())
        lean = math.radians(dec - 90 + ra / 2)
        x, y = 210 * math.sin(lean), -210 * abs(math.cos(lean))
        draw.line([(640 - x / 3, 450 - y / 3), (640 + x, 450 + y)], fill=shade, width=64)
    words = time.strftime("%d/%m/%Y %H:%M:%S") if now["true_view"] else "PRETEND SECURITY CAMERA (demo)"
    draw.text((20, 20), words, fill=(230, 230, 120), font_size=26)
    return picture.transpose(Image.Transpose.ROTATE_180)


def security_view():
    """What the pretend security camera sees now, as a file."""
    now = simulator.sky()
    path = config.DATA / "cache" / "pretend-seccam.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    drawn(now, backdrop(now)).save(path)
    return path


HEARD_HZ = 16000
WHINE = (190.0, 270.0)                  # Hz, RA's motor and Dec's: made up, not measured
SLEWING = 0.05                          # degrees a second: below it is tracking, not heard over the garden


def film(rate):
    """ffmpeg's inputs for the security camera filming live (true view only): the picture as the tube stands at each moment, and the
    motors heard while they really turn. Two pipes, written for as long as they are read."""
    import os
    import tempfile
    import threading
    from pathlib import Path

    import numpy as np
    folder = Path(tempfile.mkdtemp(prefix="seccam-"))
    seen, heard = folder / "picture", folder / "sound"
    os.mkfifo(seen)
    os.mkfifo(heard)

    def writing(pipe, piece, every):
        try:
            with pipe.open("wb") as out:
                began, n = time.monotonic(), 0
                while True:
                    out.write(piece(n))
                    n += 1
                    time.sleep(max(0.0, began + n * every - time.monotonic()))
        except OSError:             # no longer read: the film is over
            pipe.unlink(missing_ok=True)
    behind = {}

    def picture(n):
        now = simulator.sky()
        if now["cloud"] not in behind:
            behind[now["cloud"]] = backdrop(now)
        return drawn(now, behind[now["cloud"]].copy()).resize((640, 360)).tobytes()
    last = {"axes": None, "at": 0.0, "until": [0.0, 0.0]}
    rng = np.random.default_rng()

    def sound(n):
        scope, at = simulator.looked_at(), time.monotonic()
        axes = scope.ra_axis, scope.dec_axis
        if last["axes"] and simulator.motors_run():
            for k in (0, 1):
                moved = abs((axes[k] - last["axes"][k] + 180) % 360 - 180)
                if moved / max(at - last["at"], 0.01) > SLEWING:
                    last["until"][k] = at + (2.0 if moved > 3 else 0.3)        # a GoTo's counts arrive at once: heard for as long as it takes
        last["axes"], last["at"] = axes, at
        t = (n * HEARD_HZ // 10 + np.arange(HEARD_HZ // 10)) / HEARD_HZ
        wave = rng.normal(0, 0.004, len(t))
        for k in (0, 1):
            if at < last["until"][k]:
                wave += 0.12 * np.sin(2 * np.pi * WHINE[k] * t) + 0.05 * np.sin(6 * np.pi * WHINE[k] * t)
        return (np.clip(wave, -1, 1) * 32767).astype("<i2").tobytes()
    for job in ((seen, picture, 1 / rate), (heard, sound, 0.1)):
        threading.Thread(target=writing, args=job, daemon=True).start()
    return ["-thread_queue_size", "64", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "640x360", "-r", str(rate), "-i", str(seen),
            "-thread_queue_size", "64", "-f", "s16le", "-ar", str(HEARD_HZ), "-ac", "1", "-i", str(heard)]


def driver():
    """The pretend mount's driver, as `./ty indimount serve` runs the real one: until it is stopped."""
    simulator.driver_started()
    print("the mount's driver is up", flush=True)
    while True:
        time.sleep(60)


class SecurityCamera:
    """reolink.Camera's answers, from the demo's own state."""

    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass

    def _call(self, cmd, param):
        if cmd == "GetHddInfo":
            return {"value": {"HddInfo": []}}
        raise RuntimeError(f"the pretend security camera does not do {cmd}")

    def info(self):
        return {"model": "Security camera" if simulator.sky()["true_view"] else "Pretend security camera (demo)", "firmVer": "none"}

    def snap(self, path):
        from PIL import Image
        Image.open(security_view()).save(path)
        return path

    def zoom_focus(self):
        return {"zoom": 0, "focus": 30}

    def presets(self):
        return [{"id": number, "name": name, "enable": 1} for number, name in VIEWS.items()]

    def preset_goto(self, number, speed=32):
        simulator.set_sky(seccam_view=number)

    def lights(self):
        now = simulator.sky()
        return {"spotlight": now["seccam_light"], "mode": 0, "bright": 100 if now["seccam_light"] else 0, "ir": now["seccam_ir"]}

    def set_lights(self, spotlight=None, ir=None, bright=100):
        import reolink
        if (spotlight or ir not in (None, "Off")) and reolink.LOCK.exists():
            raise SystemExit("the security camera's lights are locked off for imaging")
        changes = {} if spotlight is None else {"seccam_light": bool(spotlight)}
        simulator.set_sky(**changes, **({} if ir is None else {"seccam_ir": ir}))
        return self.lights()

    def source(self, stream):
        """What ffmpeg films in place of the camera's stream: the view now, and a quiet hum for its sound."""
        rate = {"main": "15", "sub": "10"}[stream]
        if simulator.sky()["true_view"]:
            return film(int(rate))
        return ["-re", "-loop", "1", "-framerate", rate, "-i", str(security_view()), "-re", "-f", "lavfi", "-i", "anoisesrc=amplitude=0.01"]

    def safe(self, text):
        return str(text)
