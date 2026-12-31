"""The Reolink E1 Outdoor on the house network: its HTTPS API and RTSP feed.

Its address and login are in the repository's `.env` (REOLINK_HOST,
REOLINK_USER, REOLINK_PASSWORD), which git ignores. The camera's certificate
is its own (self-signed), so the check is skipped for that one address.
The password is never printed or logged: `rtsp_url()` holds it, `safe()` is
what goes in a record.

Pan, tilt, zoom and the lights are this camera's own; nothing here touches
the telescope.
"""
import json
import ssl
import time
import urllib.parse
import urllib.request
from pathlib import Path

# While this file is there, the spotlight and the infrared stay off: their
# light reaches the telescope's frames (the owner, 16 December 2026). Its
# text is the reason. Turning them off is always allowed.
import config  # noqa: E402
ENV = config.ROOT / ".env"
LOCK = config.DATA / "LIGHTS_LOCKED"
# One command steers the camera's pan, tilt and zoom at a time: the sky watch
# (skycam.py), a skyline sweep (skysweep.py) and gearcam's moves all hold it.
PTZ_LOCK = config.DATA / "cache" / "skycam.lock"
_CTX = ssl._create_unverified_context()   # the camera's own self-signed certificate


def settings():
    """REOLINK_* from .env (values may be quoted)."""
    out = {}
    for line in ENV.read_text().splitlines() if ENV.exists() else []:
        key, _, value = line.partition("=")
        if key.strip().startswith("REOLINK_"):
            out[key.strip()] = value.strip().strip("'\"")
    missing = [k for k in ("REOLINK_HOST", "REOLINK_USER", "REOLINK_PASSWORD") if not out.get(k)]
    if missing:
        raise SystemExit(f"the Reolink's {', '.join(missing)} are not in .env")
    return out


def find(macs):
    """The address now held by any of these hardware addresses (a whole one, or
    its start), or None: every address on this network is pinged and the
    neighbour table read. The camera's lead and its Wi-Fi have an address
    each, so it moves when it changes over (12 December 2026)."""
    import concurrent.futures
    import ipaddress
    import subprocess
    nets = [ipaddress.ip_network(line.split()[0]) for line in subprocess.run(
        ["ip", "-4", "route", "show", "scope", "link"], capture_output=True, text=True).stdout.splitlines()
        if "/" in line.split()[0]]
    hosts = [str(h) for n in nets if n.is_private and n.prefixlen >= 24 for h in n.hosts()]
    with concurrent.futures.ThreadPoolExecutor(128) as pool:
        list(pool.map(lambda h: subprocess.run(["ping", "-c", "1", "-W", "2", h], capture_output=True), hosts))
    for line in subprocess.run(["ip", "neigh"], capture_output=True, text=True).stdout.splitlines():
        parts = line.lower().split()
        if "lladdr" in parts and parts[parts.index("lladdr") + 1].startswith(tuple(macs)):
            return parts[0]
    return None


class Camera:
    """One login (a token good for an hour), closed with `logout()` or `with`."""

    def __init__(self):
        s = settings()
        self.host, self.user, self._password = s["REOLINK_HOST"], s["REOLINK_USER"], s["REOLINK_PASSWORD"]
        login = {"User": {"Version": "0", "userName": self.user, "password": self._password}}
        try:
            r = self._call("Login", login)
        except OSError:             # not there: it may be on its other link, at another address
            macs = [m.strip().lower() for m in s.get("REOLINK_MACS", "").split(",") if m.strip()]
            self.host = find(macs) if macs else None
            if not self.host:
                raise SystemExit(f"the Reolink is not at {s['REOLINK_HOST']} nor found by its hardware addresses: "
                                 "is it powered, and on the lead or the Wi-Fi?") from None
            r = self._call("Login", login)
        self.token = r["value"]["Token"]["name"]

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.logout()

    def _call(self, cmd, param):
        url = f"https://{self.host}/api.cgi?cmd={cmd}" + (f"&token={self.token}" if getattr(self, "token", None) else "")
        body = json.dumps([{"cmd": cmd, "action": 0, "param": param}]).encode()
        req = urllib.request.Request(url, body, {"Content-Type": "application/json"})
        with urllib.request.urlopen(req, context=_CTX, timeout=10) as answer:
            r = json.load(answer)[0]
        if r.get("code") != 0:
            detail = (r.get("error") or {}).get("detail", "refused")
            raise RuntimeError(f"camera refused {cmd}: {detail}")
        return r

    def logout(self):
        try:
            self._call("Logout", {})
        except Exception:
            pass

    def info(self):
        return self._call("GetDevInfo", {})["value"]["DevInfo"]

    def snap(self, path):
        url = f"https://{self.host}/cgi-bin/api.cgi?cmd=Snap&channel=0&rs={time.time_ns()}&token={self.token}"
        with urllib.request.urlopen(url, context=_CTX, timeout=15) as answer:
            Path(path).write_bytes(answer.read())
        return path

    # The camera's own presets: the only way back to a framing (timed moves drift).
    def presets(self):
        got = self._call("GetPtzPreset", {"channel": 0})["value"]["PtzPreset"]
        return [p for p in got if p.get("enable")]

    def preset_save(self, number, name):
        self._call("SetPtzPreset", {"PtzPreset": {"channel": 0, "enable": 1, "id": number, "name": name}})

    def preset_goto(self, number, speed=32):
        self._call("PtzCtrl", {"channel": 0, "op": "ToPos", "id": number, "speed": speed})

    def move(self, op, secs, speed=32):
        """A timed pan, tilt or zoom (Left, Right, Up, Down, ZoomInc, ZoomDec), then Stop."""
        self._call("PtzCtrl", {"channel": 0, "op": op, "speed": speed})
        try:
            time.sleep(secs)
        finally:
            self._call("PtzCtrl", {"channel": 0, "op": "Stop"})

    def focus_at(self, place):
        """The lens's focus put at `place` and left there: by itself it hunts in the dark (28 December 2026: 30 sharp, 50 a blur)."""
        self._call("SetAutoFocus", {"AutoFocus": {"channel": 0, "disable": 1}})
        self._call("StartZoomFocus", {"ZoomFocus": {"channel": 0, "op": "FocusPos", "pos": int(place)}})

    def zoom_focus(self):
        z = self._call("GetZoomFocus", {"channel": 0})["value"]["ZoomFocus"]
        return {"zoom": z["zoom"]["pos"], "focus": z["focus"]["pos"]}

    # Lights: every change read back (12 December 2026: the first "off" did not take).
    def lights(self):
        led = self._call("GetWhiteLed", {"channel": 0})["value"]["WhiteLed"]
        ir = self._call("GetIrLights", {"channel": 0})["value"]["IrLights"]["state"]
        return {"spotlight": bool(led["state"]), "mode": led["mode"], "bright": led["bright"], "ir": ir}

    def set_lights(self, spotlight=None, ir=None, bright=100):
        if (spotlight or ir not in (None, "Off")) and LOCK.exists():
            raise SystemExit(f"the Reolink's lights are locked off ({LOCK}): {LOCK.read_text().strip()} "
                             "Unlock with ./ty gearcam light unlock.")
        for _ in range(3):
            if spotlight is not None:
                self._call("SetWhiteLed", {"WhiteLed": {"channel": 0, "mode": 0, "state": int(spotlight),
                                                        "bright": bright if spotlight else 0}})
            if ir is not None:
                self._call("SetIrLights", {"IrLights": {"channel": 0, "state": ir}})
            time.sleep(0.5)
            now = self.lights()
            if (spotlight is None or now["spotlight"] == spotlight) and (ir is None or now["ir"] == ir):
                return now
        raise RuntimeError(f"the lights did not take: asked spotlight={spotlight} ir={ir}, read {now}")

    def rtsp_url(self, stream="main"):
        user, pw = urllib.parse.quote(self.user, safe=""), urllib.parse.quote(self._password, safe="")
        return f"rtsp://{user}:{pw}@{self.host}:554/h264Preview_01_{stream}"

    def safe(self, text):
        """`text` with the password taken out, for anything kept or printed."""
        for secret in (self._password, urllib.parse.quote(self._password, safe="")):
            text = str(text).replace(secret, "***")
        return text


def open_camera():
    """The security camera; in the demo a pretend one, and never the real."""
    if config.DEMO:
        import pretendkit
        return pretendkit.SecurityCamera()
    return Camera()


class Steering:
    """Hold the camera's pan, tilt and zoom for this process, or refuse at
    once (SystemExit) when another command holds them."""

    def __init__(self, who):
        self.who = who

    def __enter__(self):
        import fcntl
        PTZ_LOCK.parent.mkdir(parents=True, exist_ok=True)
        self.lock = PTZ_LOCK.open("a+")
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.seek(0)
            raise SystemExit(f"the security camera is being steered by another command "
                             f"({self.lock.read().strip() or 'unknown'}): {self.who} left it alone") from None
        self.lock.truncate(0)
        self.lock.write(f"{self.who}, pid {__import__('os').getpid()}\n")
        self.lock.flush()
        return self

    def __exit__(self, *_):
        self.lock.close()

