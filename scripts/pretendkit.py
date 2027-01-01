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


def security_view():
    """What the pretend security camera sees now, as a file: the sky with its stars or cloud, or the telescope under it.
    Upside down, as the real one hangs, so the command turns it the right way up."""
    import math

    import numpy as np
    from PIL import Image, ImageDraw
    now = simulator.sky()
    rng = np.random.default_rng(7)
    high, wide = 720, 1280
    rows = np.linspace(0, 1, high)[:, None]
    image = np.repeat((14 + 16 * rows)[:, :, None], wide, axis=1) * np.array([0.8, 0.95, 1.25])
    if now["cloud"]:
        from scipy.ndimage import gaussian_filter
        image += (gaussian_filter(rng.normal(0, 1, (high, wide)), 45) * 900 + 26)[:, :, None]
    else:
        for x, y, light in zip(rng.integers(0, wide - 2, 170), rng.integers(0, high - 2, 170), rng.exponential(60, 170) + 40, strict=True):
            image[y:y + 2, x:x + 2] += light
    picture = Image.fromarray(np.clip(image + rng.normal(0, 2, image.shape), 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(picture)
    if now["seccam_view"] == 1:
        lit = 190 if now["seccam_light"] else 62
        shade = (lit, lit, lit)
        for foot in (500, 640, 780):
            draw.line([(640, 470), (foot, 715)], fill=shade, width=12)
        scope = simulator.SimulatedHandset(state=simulator.handset_state())
        # Where the tube is, not the motors' counts: with the motors' lead out the counts go on and it stands still.
        ra, dec = (scope.ra_axis + scope.ahead[0]) % 360, scope.dec_axis + scope.ahead[1]
        lean = math.radians(dec - 90 + ra / 2)
        x, y = 210 * math.sin(lean), -210 * abs(math.cos(lean))
        draw.line([(640 - x / 3, 450 - y / 3), (640 + x, 450 + y)], fill=shade, width=64)
    draw.text((20, 20), "PRETEND SECURITY CAMERA (demo)", fill=(230, 230, 120), font_size=26)
    path = config.DATA / "cache" / "pretend-seccam.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    picture.transpose(Image.Transpose.ROTATE_180).save(path)
    return path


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
        return {"model": "Pretend security camera (demo)", "firmVer": "none"}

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
        return ["-re", "-loop", "1", "-framerate", rate, "-i", str(security_view()), "-re", "-f", "lavfi", "-i", "anoisesrc=amplitude=0.01"]

    def safe(self, text):
        return str(text)
