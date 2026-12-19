#!/usr/bin/env python3
"""Steer the telescope by hand from a browser on the home network.

    ./steer.py --demo              the pretend mount, this computer only
    ./steer.py --demo --lan        the pretend mount, from a phone on the LAN
    ./steer.py                     the real mount, this computer only

A wireless handset (docs/manual-steering.md): hold a direction to turn one
motor axis, let go to stop. Running it is the explicitly enabled steering
session: it holds the mount (mount.claim) for as long as it runs, so the
imaging run, a patrol or any other command that moves the mount is refused
with MOUNT_IN_USE, and while anything else holds the mount it will not
start. Closing it stops the mount and lets go.

What keeps a motor from being left turning: every move is a lease of
LEASE seconds that the page renews while the key is held, and a watcher
here stops the mount the moment a lease runs out, whatever the browser did
(closed, asleep, off the Wi-Fi). A move starts only where the tube points
at least 2 degrees up (the Sun and tripod checks dropped at the owner's word), and while it turns the
watcher stops it when where it will be AHEAD seconds on, by the motion it
measures, would be outside them. Which way on the sky a motor turns
depends on the side of the pier, so the motion is measured, not assumed.

The key is a passphrase printed here at the start, typed into the page and
sent with every request in a header: never in a URL or a log. One page at
a time steers; another is refused until the first has been idle IDLE
seconds. Moves carry a rising number, so an old or replayed one is refused.
The buttons are the motor axes (RA, Dec), or up, down, left and right as
someone beside the tube sees the sky (height and bearing): both axes turn
at once in the proportion that makes that direction where the tube points,
worked out again every RESTEER seconds as it moves (the parallactic angle,
by the mount's own geometry, landmark.altaz). Not the picture's directions:
no picture-direction calibration is used yet.
"""
import argparse
import ipaddress
import json
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import config
import interface
import mount as mounts
from mount import Refusal

PAGE = Path(__file__).resolve().parent / "console" / "steer.html"
LEASE = 0.6          # seconds a move lasts unless renewed
JOG_MAX = 2.0        # seconds the longest single tap may run
IDLE = 30.0          # seconds before another page may take the steering over
WATCH = 0.1          # seconds between the watcher's looks at the lease
LIMITS_EVERY = 0.25  # seconds between its limit checks while moving
AHEAD = 1.0          # seconds of the measured motion that must stay inside the limits
SPEEDS = range(1, 9) # the handset's fixed rates; 9 is left out
AXES = {"ra": mounts.RA, "dec": mounts.DEC}
SKY = {"up": (0, 1), "down": (0, -1), "left": (-1, 0), "right": (1, 0)}   # (bearing, height)
DEG_S = {1: 0.002, 2: 0.004, 3: 0.008, 4: 0.07, 5: 0.13, 6: 0.27, 7: 1.0, 8: 2.5}   # the fixed rates' speeds
RESTEER = 0.5        # seconds between working out a sky move's mix again
FASTEST = 3.0        # degrees a second either axis may turn for a sky move (near the pole it grows)
ZENITH = 87.0        # above this height left and right have no meaning


def sky_rates(axes, latitude, way, speed):
    """The two axis rates, in arcseconds a second, that move where the tube
    points `way` (up, down, left, right) at `speed` degrees a second on the
    sky, from the axis readings: the bearing-and-height Jacobian of the
    mount's geometry, inverted. Left is the bearing falling, as someone
    behind the tube sees it."""
    import math

    import numpy as np

    from landmark import altaz
    bearing, height = altaz(*axes, latitude)
    db, dh = SKY[way]
    if db and height > ZENITH:
        raise Refused(f"The tube is {height:.0f}° up: left and right have no meaning at the zenith. Move it down first.")
    step = 0.05

    def look(a):
        b, h = altaz(*a, latitude)
        return np.array([((b - bearing + 180) % 360 - 180) * math.cos(math.radians(h)), h - height])
    jac = np.column_stack([(look(np.add(axes, d)) - look(axes)) / step for d in ((step, 0), (0, step))])
    try:
        rates = np.linalg.solve(jac, np.array([db, dh], float) * speed)
    except np.linalg.LinAlgError:
        raise Refused("That direction cannot be made from here (the tube is at the pole or the zenith).") from None
    if np.abs(rates).max() > max(FASTEST, speed):
        raise Refused(f"Moving {way} here would turn an axis faster than {max(FASTEST, speed):g}°/s (near the "
                      "pole): use the RA and Dec buttons.")
    return float(rates[0] * 3600), float(rates[1] * 3600)


class Refused(Exception):
    def __init__(self, message, status=409, code="INVALID_REQUEST"):
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


class Steering:
    """The steering session: who steers, what is moving, until when. The
    HTTP side only passes requests in; everything is decided here."""

    def __init__(self, scope, site, clock=time.monotonic):
        self.scope, self.site, self.clock = scope, site, clock
        self.lock = threading.RLock()
        self.io = threading.RLock()     # one conversation with the mount at a time; the watcher's
                                        # limit sums run outside both, so a stop never waits on them
        self.client = None       # the page that steers
        self.seen = 0.0          # when it was last heard from
        self.seq = 0             # the last move number it sent
        self.moving = None       # (axis, way, speed)
        self.until = 0.0         # when the move stops unless renewed
        self.checked = 0.0
        self.last = None         # (when, ra, dec) at the last limit check
        self.stopped_why = None
        self.closed = False
        self.steered = 0.0       # when a sky move's mix was last worked out
        self.arrows = arrows()

    # -- who steers

    def take(self, client):
        """The page `client` becomes the one that steers, if no other page
        has been heard from in the last IDLE seconds."""
        with self.lock:
            now = self.clock()
            if self.client not in (None, client) and now - self.seen < IDLE:
                raise Refused("Another page is steering. It gives way after "
                              f"{IDLE:.0f} s without moving.", 409, "MOUNT_IN_USE")
            if self.client != client:
                self.client, self.seq = client, 0
            self.seen = now

    def _ours(self, client, seq):
        if client != self.client:
            raise Refused("This page is not the one steering: open it again.", 409, "MOUNT_IN_USE")
        if not isinstance(seq, int) or seq <= self.seq:
            raise Refused("An old or repeated move was refused.", 409)
        self.seq, self.seen = seq, self.clock()

    # -- moving

    def inside(self, ra, dec, label):
        # Only the height: the owner, 7 December 2026, beside the scope:
        # "1 fine, 2 its night 3 im literally stood beside it". The Sun and
        # tripod checks are dropped for steering; the person steering
        # watches the tube. 2 degrees above the horizon stays.
        _, _, altitude = mounts.where({"ra": ra % 360, "dec": max(-90.0, min(90.0, dec))}, self.site)
        if altitude < 2:
            raise Refusal("TARGET_BELOW_ALTITUDE_LIMIT", f"{label} is only {altitude:.0f}° up; not moving.")

    def move(self, client, seq, axis, way, speed, hold=None):
        """Turn one axis at a fixed rate for LEASE seconds, or `hold`
        seconds (a tap, at most JOG_MAX) when given. The same move sent
        again with a higher number renews it."""
        if not (axis in AXES and way in (1, -1) or axis in SKY and way == 1):
            raise Refused("A move is ra or dec, one way or the other, or up, down, left or right.")
        if speed not in SPEEDS:
            raise Refused(f"Speed is {SPEEDS.start} to {SPEEDS.stop - 1}.")
        if hold is not None and not (isinstance(hold, (int, float)) and 0 < hold <= JOG_MAX):
            raise Refused(f"A tap lasts at most {JOG_MAX:g} s.")
        with self.lock:
            if self.closed:
                raise Refused("Steering has ended.", 409, "MOUNT_IN_USE")
            self._ours(client, seq)
            if mounts.LOCK_FILE.exists():       # a renewal too, not only a new move
                self._halt("motion locked")
                raise Refused("Motion is locked.", 409, "MOTION_LOCKED")
            wanted = (axis, way, speed)
            again = axis in SKY and self.moving == wanted and self.clock() - self.steered >= RESTEER
            if self.moving != wanted or again:
                if self.moving and not again:
                    self._halt("changed direction")
                try:
                    with self.io:
                        ra, dec = self.scope.radec()
                    self.inside(ra, dec, "where it points")
                    with self.io:
                        if axis in SKY:
                            ra_rate, dec_rate = sky_rates(self.scope.axes(), self.site["latitude"], axis, DEG_S[speed])
                            self.scope.axis_rate(mounts.RA, ra_rate)
                            self.scope.axis_rate(mounts.DEC, dec_rate)
                        else:
                            self.scope.rate(AXES[axis], mounts.POSITIVE if way > 0 else mounts.NEGATIVE, speed)
                except Refusal as refusal:
                    self._halt("refused")
                    raise Refused(refusal.message, 409, refusal.code_name) from None
                except Refused:
                    self._halt("refused")
                    raise
                self.steered = self.clock()
                if not again:
                    self.moving, self.checked, self.last = wanted, self.clock(), (self.clock(), ra, dec)
            self.until = self.clock() + (hold if hold is not None else LEASE)
            return self.state()

    def stop(self, why="asked", client=None, seq=None):
        """Stop, from anyone with the key: stopping needs no turn to steer.
        The steering page sends its move number with it, so a renewal it
        sent before the stop but that arrives after is refused as old, and
        cannot start the motor again."""
        with self.lock:
            if client is not None and client == self.client and isinstance(seq, int) and seq > self.seq:
                self.seq = seq
            self._halt(why)
            return self.state()

    def _halt(self, why):
        moving, self.moving, self.until, self.stopped_why = self.moving, None, 0.0, why
        with self.io:
            if moving:      # the turning axis first, one command: it stops at once
                try:
                    axis, way, _ = moving
                    if axis in SKY:     # both axes on variable rates: each ended the same way
                        self.scope.axis_rate(mounts.RA, 0)
                        self.scope.axis_rate(mounts.DEC, 0)
                    else:
                        self.scope.rate(AXES[axis], mounts.POSITIVE if way > 0 else mounts.NEGATIVE, 0)
                except BaseException:   # noqa: BLE001 - a Refusal is a SystemExit; the full stop below still runs
                    pass
            self.scope.stop()

    def tick(self):
        """One look by the watcher: stop a move whose lease has run out, or
        whose tube has gone outside the limits. The limit sums run outside
        the locks, so a move or a stop sent meanwhile is never kept waiting."""
        with self.lock:
            if not self.moving:
                return
            now = self.clock()
            if mounts.LOCK_FILE.exists():
                return self._halt("motion locked")
            if now >= self.until:
                return self._halt("lease ran out")
            if now - self.checked < LIMITS_EVERY:
                return
            self.checked, moving, last = now, self.moving, self.last
        try:
            with self.io:
                ra, dec = self.scope.radec()
            then, ra0, dec0 = last
            self.inside(ra, dec, "where it points")
            if now > then:      # where it will be AHEAD seconds on, at the speed it turns
                k = AHEAD / (now - then)
                dra = (ra - ra0 + 180) % 360 - 180
                self.inside(ra + dra * k, dec + (dec - dec0) * k, f"where it would be in {AHEAD:g} s")
            why = None
        except Refusal as refusal:
            why = f"limit: {refusal.message}"
        except BaseException as error:  # noqa: BLE001 - a lost reply is a stop, never a carry-on
            why = f"no reply from the mount: {error}"
        with self.lock:
            if self.moving == moving:
                if why:
                    self._halt(why)
                else:
                    self.last = (now, ra, dec)

    def watch(self):
        while not self.closed:
            try:
                self.tick()
            except BaseException:   # noqa: BLE001 - the watcher never dies while a motor may turn
                try:                # (a Refusal is a SystemExit: Exception alone let it end the watcher)
                    self.scope.stop()
                except BaseException:   # noqa: BLE001
                    pass
            time.sleep(WATCH)

    def close(self):
        with self.lock:
            self.closed = True
            self._halt("closed")

    def state(self):
        with self.lock:
            axis, way, speed = self.moving or (None, None, None)
            return {"moving": bool(self.moving), "axis": axis, "way": way, "speed": speed,
                    "stopped_why": self.stopped_why, "steering": self.client is not None,
                    "arrows": self.arrows}


def arrows():
    """Which way on the live picture each axis's plus turn takes the view,
    as angles in degrees (0 right, 90 up), from the last mapping landmark.py
    measured (cache/landmark-axes-px.json: how a degree of each axis moves
    the scene, in camera pixels, y down). The view goes the opposite way to
    the scene. None when there is no mapping: the page then shows the axes
    square. The page can turn and mirror them by eye, as the mapping may be
    out of date (the camera turned, the mount restarted)."""
    import math
    kept = config.DATA / "cache" / "landmark-axes-px.json"
    try:
        rows = json.loads(kept.read_text(encoding="utf-8"))["px_per_deg"]
    except (OSError, ValueError, KeyError):
        return None
    out = {}
    for name, (x, y) in zip(("ra", "dec"), rows):
        out[name] = round(math.degrees(math.atan2(y, -x)) % 360, 1)    # view = -scene; y down on the picture
    out["measured"] = time.strftime("%d %b %H:%M", time.localtime(kept.stat().st_mtime))
    return out


# -- the web side ------------------------------------------------------------

HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
           "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
           "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                                      "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                                      # The picture comes from serve.py on 8080, the same machine
                                      # (8 December 2026: default-src 'self' blocked it, the page blank).
                                      "img-src 'self' *:8080"}


def on_lan(address):
    ip = ipaddress.ip_address(address)
    return ip.is_loopback or ip.is_private and not ip.is_global


class Handler(BaseHTTPRequestHandler):
    key = steering = None
    port = 8082
    lan = False
    server_version = "telescopeyoke-steer"

    def log_message(self, *args):
        pass        # nothing that could carry the key goes to a log

    def send(self, status, body, kind="application/json"):
        self.send_response(status)
        for name, value in HEADERS.items():
            self.send_header(name, value)
        self.send_header("Content-Type", kind)
        if kind == "image/jpeg":
            self.send_header("X-Picture-Age", f"{getattr(self, 'age', 0):.1f}")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def answer(self, command, data=None, refused=None):
        if refused:
            error = {"code": refused.code, "message": refused.message, "retryable": False,
                     "advice": interface.ERRORS.get(refused.code, (False, ""))[1]}
            body, status = interface.envelope(command, errors=[error]), refused.status
        else:
            body, status = interface.envelope(command, data), 200
        self.send(status, json.dumps(body, default=interface.jsonable).encode())

    def allowed(self):
        """From this computer, or with --lan from the home network only;
        and addressed by a number, never a name: a page elsewhere whose name
        has been pointed here (DNS rebinding) sends its own name."""
        if not on_lan(self.client_address[0]) or (not self.lan and not ipaddress.ip_address(
                self.client_address[0]).is_loopback):
            return False
        host = self.headers.get("Host", "")
        name, _, port = host.rpartition(":")
        if port != str(self.port):
            return False
        if name == "localhost":
            return True
        try:
            ipaddress.ip_address(name.strip("[]"))
        except ValueError:
            return False
        return True

    def do_GET(self):
        if not self.allowed():
            return self.send(400, b"", "text/plain")
        path = urlparse(self.path).path
        if path == "/":
            return self.send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        if path == "/latest.jpg":       # the live view's newest frame (liveview.py), to steer by
            picture = config.DATA / "web" / "latest.jpg"
            if picture.exists():        # its age by this computer's clock, so the page can say a picture is stale
                self.age = time.time() - picture.stat().st_mtime
                return self.send(200, picture.read_bytes(), "image/jpeg")
        self.send(404, b"", "text/plain")

    def do_POST(self):
        path = urlparse(self.path).path
        name = path[len("/api/"):] if path.startswith("/api/") else ""
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        sent = self.rfile.read(min(max(length, 0), 4096))
        try:
            if not self.allowed():
                raise Refused("Not from this computer or the home network.", 400)
            origin = self.headers.get("Origin")
            if origin is not None and origin != f"http://{self.headers.get('Host')}":
                raise Refused("Requests from other pages are refused.", 403)
            given = self.headers.get("X-Steer-Key", "").encode("utf-8", "replace")
            if self.key and not secrets.compare_digest(given, self.key.encode()):
                time.sleep(0.5)      # a guess costs half a second
                raise Refused("The key is missing or wrong.", 403)
            try:
                params = json.loads(sent or b"{}")
                if not isinstance(params, dict):
                    raise ValueError
            except ValueError:
                raise Refused("The request was not understood.", 400) from None
            client = str(params.get("client", ""))[:64]
            s = self.steering
            if name == "stop":
                data = s.stop(client=client, seq=params.get("seq"))
            elif name == "hello":
                s.take(client)
                data = s.state()
            elif name == "move":
                data = s.move(client, params.get("seq"), params.get("axis"), params.get("way"),
                              params.get("speed"), params.get("hold"))
            elif name == "state":
                data = s.state()
            else:
                raise Refused(f"No such action: {path}", 404)
        except Refused as refused:
            return self.answer(name, refused=refused)
        self.answer(name, data)


def serve(scope, site, port=8082, lan=False, key=None, no_key=False):
    key = "" if no_key else key or "-".join(secrets.token_hex(2) for _ in range(3))
    steering = Steering(scope, site)
    handler = type("SteerHandler", (Handler,), {"key": key, "port": port, "lan": lan,
                                                 "steering": steering})
    server = ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", port), handler)
    handler.port = server.server_address[1]
    threading.Thread(target=steering.watch, daemon=True).start()
    return server, key, steering


def live_view(exposure, stop, say=print):
    """Keep web/latest.jpg the camera's view while steering, the page's only
    picture (10 December 2026: the page showed a frame minutes old while the
    owner steered, and covering the tube changed nothing). Previews only: no
    FITS kept, nothing piles up on disk."""
    import snap
    from camera import Camera
    try:
        with Camera() as cam:
            while not stop.is_set():
                snap.publish(cam.frame(exposure)[0], kind="steering", detail=f"{exposure:g} s", quick=True)
    except Exception as e:      # the camera held elsewhere or gone: say so, steering goes on
        say(f"No live picture: {e}", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8082)
    ap.add_argument("--exposure", type=float, default=0.3, help="seconds a live picture (default 0.3)")
    ap.add_argument("--key", help="keep this key (a restart otherwise makes a new one)")
    ap.add_argument("--no-picture", action="store_true", help="leave the camera alone (another command is using it)")
    ap.add_argument("--lan", action="store_true", help="answer the home network too, not only this computer")
    ap.add_argument("--demo", action="store_true", help="the pretend mount")
    ap.add_argument("--no-key", action="store_true",
                    help="no key asked for, for now (the owner, 7 December 2026): anyone on the network may steer")
    args = ap.parse_args()
    demo = args.demo or config.DEMO
    if demo:
        config.DEMO = True      # the full demo: its mount claim is kept under demo/
    site = config.example()["site"] if demo else config.load()["site"]
    scope = mounts.Mount(None, watch=False, demo=demo)
    if demo:
        scope.goto_target("M31", site)      # somewhere on the sky to steer from
    scope.may_move()        # holds the mount for the session, or refuses as any mover would
    scope.tracking(False)   # steering is at the land: tracking would add the sidereal rate to every RA move
    server, key, steering = serve(scope, site, args.port, args.lan, key=args.key, no_key=args.no_key)
    stop_view = threading.Event()
    if not args.no_picture and not demo:
        threading.Thread(target=live_view, args=(args.exposure, stop_view), daemon=True).start()
    where = "this computer and the home network" if args.lan else "this computer only"
    print(f"Steering at http://{'THIS-LAPTOP-IP' if args.lan else '127.0.0.1'}:{server.server_address[1]}/ "
          f"({where}{', pretend mount' if demo else ''}).\nKey: {key or 'none (--no-key)'}\n"
          "The mount is held for steering until this closes. Ctrl+C stops the mount and ends it.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_view.set()
        steering.close()
        mounts.release()
        print("Stopped and let go of the mount.", flush=True)


if __name__ == "__main__":
    main()
