#!/usr/bin/env python3
"""Serve the tonight report on the home network so it can be watched from
another computer: run this, then open http://<this laptop's address>:8080

The page is rebuilt every few minutes. Anything else saved into web/ (such as
latest.jpg from the camera) is served alongside it.

    ./ty serve --install    run it as a systemd user service, from boot, restarted if it stops
"""
import argparse
import functools
import os
import re
import subprocess
import sys
import socket
import threading
import time
import traceback
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import json
import math
import shutil
from urllib.parse import parse_qs, unquote, urlparse

import clouds
import companion
import config
import records
import schedule
import activity
import agent
from planning import demo
import host
import sky
import stacking
import tonight

WEB = config.DATA / "web"


def rebuild_forever(minutes, top, demo_mode):
    while True:
        try:
            cfg = config.example() if demo_mode else config.load()
            if demo_mode:
                demo.install_sample_frame(WEB)
            else:
                try:
                    clouds.update(cfg["site"])
                except Exception:
                    traceback.print_exc()  # the satellite picture is optional
            rep = tonight.build(cfg, demo=demo_mode)
            tonight.write_html(rep, top, WEB / "index.html")
        except Exception:
            # Keep serving the last good page.
            traceback.print_exc()
        time.sleep(minutes * 60)


# Pictures in web/ that are part of the page's furniture, not results.
NOT_RESULTS = {"latest.jpg", "stack.jpg", "scope.jpg", "clouds.jpg"}
KINDS = (("-final", "final (quality pass)"), ("-processed-closeup", "processed close-up"),
         ("-processed", "processed"), ("-closeup", "close-up"), ("compare", "comparison"))


def pictures():
    """Finished pictures in web/, newest first, described for the page."""
    found = []
    for path in WEB.glob("*.jpg"):
        if path.name in NOT_RESULTS or path.name.endswith(".part.jpg"):
            continue
        stem = path.stem
        kind = next((label for ending, label in KINDS if stem.endswith(ending) or stem == ending),
                    "live stack")
        target = stem
        for ending, _ in KINDS:
            if stem.endswith(ending):
                target = stem[:-len(ending)]
                break
        found.append({"file": path.name, "target": target.upper() if target != "compare" else "",
                      "kind": kind, "time": path.stat().st_mtime})
    return sorted(found, key=lambda p: -p["time"])


def age(path):
    """Seconds since a file was written, or None if it is not there."""
    return round(time.time() - path.stat().st_mtime) if path.exists() else None


def fresh(seconds, limit):
    """('3 min ago', level) for a data feed that should be newer than `limit`."""
    if seconds is None:
        return "not fetched", "fair"
    text = (f"{seconds} s ago" if seconds < 90 else f"{seconds // 60} min ago"
            if seconds < 5400 else f"{seconds // 3600} h ago")
    return text, "good" if seconds <= limit else "fair"


def system_status(run_age=None):
    """The state of the kit, as rows for the page. Read-only: it looks at
    files and the INDI server, and never opens the mount's serial port,
    which belongs to whatever command is driving the mount."""
    import doctor
    import mount
    rows = []

    def add(label, text, level="good"):
        rows.append({"label": label, "text": text, "level": level})

    lead = doctor.find_serial_port()
    add("Mount lead", "connected" if lead else "not connected", "good" if lead else "bad")
    solved = age(mount.LAST_SOLVE)
    add("Last plate solve", *(fresh(solved, 900) if solved is not None else ("none yet", "fair")))
    marks = {doctor.OK: "good", doctor.WARN: "fair", doctor.FAIL: "bad"}
    if config.hardware()["camera"]["backend"] == "indi":
        status, message = doctor.check_indi_server()
        add("INDI server", "running" if status == doctor.OK else message, marks[status])
    status, message = doctor.check_camera()
    capturing = run_age is not None and run_age < 60
    add("Camera", ("capturing" if capturing else "connected") if status == doctor.OK else message,
        marks[status])
    solver = (doctor.check_solver()[0] == doctor.OK
              and doctor.check_star_database()[0] == doctor.OK)
    add("Plate solver", "ready" if solver else "not installed", "good" if solver else "bad")
    cache = config.DATA / "cache"
    newest = lambda pattern: min((age(p) for p in cache.glob(pattern)), default=None)
    add("Weather forecast", *fresh(newest("weather_*.json"), 3600))
    add("Seeing forecast", *fresh(newest("seeing_*.json"), 6 * 3600))
    add("Satellite image", *fresh(age(WEB / "clouds.jpg"), 1800))
    free = shutil.disk_usage(tonight.ROOT).free / 1e9
    add("Disk free", f"{free:.0f} GB", "good" if free > 20 else "fair" if free > 5 else "bad")
    load = host.processor_load()
    if load is not None:
        add("Processor", f"{load:.0f}% busy", "good" if load < 80 else "fair")
    degrees = host.temperature()
    if degrees is not None:
        add("Temperature", f"{degrees:.0f}°C", "good" if degrees < 80 else "fair" if degrees < 92 else "bad")
    return rows


def image_status(name):
    """What web/<name>.jpg is a picture of, from the note written beside it."""
    note = WEB / f"{name}.json"
    if not (note.exists() and (WEB / f"{name}.jpg").exists()):
        return None
    info = json.loads(note.read_text(encoding="utf-8"))
    info["age"] = age(WEB / f"{name}.jpg")
    return info


def stack_status(stack, name, session):
    """The stack's note, with "current": whether web/stack.jpg is the stack
    of the newest run (`name`, its folder `session`), not of one before it.
    On 22 October 2026 the page showed a WASP-12 stack from two nights
    before under an M31-P6 run that had no frame yet. When it is not,
    "instead" says so for the page."""
    if not stack or not name:
        return stack
    made_for = stack.get("target") or re.sub(r"^live stack of ", "", stack.get("kind", ""))
    try:
        made = (WEB / "stack.jpg").stat().st_mtime
        began = (Path(session) / "session.json").stat().st_mtime if session else 0
    except OSError:
        made, began = 0, 0
    current = made_for == name and made >= began
    return dict(stack, current=current, **({} if current else {"instead": f"no stack yet for {name}"}))


def share_pictures(discovery):
    """Copy tonight's candidate pictures where the page can show them, as
    web/discovery/FIELD-SESSION-patrol-N.png, once each."""
    import shutil
    out = WEB / "discovery"
    for row in discovery["sessions"]:
        for name in row["pictures"]:
            target = out / f"{row['field']}-{row['session']}-{name}"
            if not target.exists():
                out.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(config.DATA / "frames" / row["field"] / row["session"] / name, target)
            row.setdefault("shared", []).append(f"discovery/{target.name}")


def run_now(names=None):
    """The part of web/status.json about what is going on: the newest
    imaging run, whether a process is still running it ("running", and if
    not "stopped_at"), its pictures (a stack of an earlier run marked not
    "current"), and what is being done now ("activity", "activity_last")."""
    # A session is any folder with a frame log or a plan, newest capture
    # last: a run that has not kept its first frame yet is still the newest
    # (22 October 2026, the page showed a WASP-12 run from two nights
    # before while M31-P6 waited for a frame). Only the run's own files
    # count (stacking.last_capture): a search or restack of an old session
    # does not make it the run going on (4 November 2026).
    folders = {p.parent for pattern in ("*/*/frames.json*", "*/*/session.json")
               for p in (config.DATA / "frames").glob(pattern)}
    sessions = sorted(folders, key=stacking.last_capture)
    status = stacking.run_status(sessions[-1]) if sessions else {}
    if status.get("name"):
        full = (names or {}).get(status["name"], "")
        status["title"] = f"{status['name']} — {full}" if full else status["name"]
    status["now"] = image_status("latest")     # the newest single exposure
    status["stack"] = stack_status(image_status("stack"), status.get("name"), sessions[-1] if sessions else None)
    # What is being done now: a GoTo, a plate solve, focusing, a patrol's
    # panel, the imaging run, and whether its camera has gone quiet.
    status["activity"] = activity.now()
    if sessions:
        status.update(activity.run_state(sessions[-1], status["activity"]))
    status["activity_last"] = activity.last()
    return status


def kit_lines(now=None):
    """What PHD2 and Ekos last said, for the lines under "Doing now" (the owner, 26 December 2026): the guiding
    over its last two minutes while PHD2 is guiding, from its own log, and Ekos's last focus tonight."""
    now, lines = now or time.time(), []
    try:
        logs = sorted((config.DATA / "cache" / "phd2-home" / "PHD2").glob("PHD2_GuideLog_*.txt"),
                      key=lambda p: p.stat().st_mtime)
        if logs and now - logs[-1].stat().st_mtime < 60:
            log = companion.GuideLog(logs[-1:])
            begun = log.sessions[-1][0] if log.sessions and log.sessions[-1][1] is None else None
            steps = [d for t, d in log.steps if begun and t >= max(begun, now - 120)]
            seen = [d for d in steps if d is not None]
            scale = log.at(begun)[0] if begun else None
            if seen and scale:
                rms = math.sqrt(sum(d * d for d in seen) / len(seen)) * scale
                lines.append(f'PHD2 guiding: {rms:.1f}" RMS over the last 2 min'
                             + (f", star lost in {len(steps) - len(seen)} of {len(steps)} pictures"
                                if len(seen) < len(steps) else ""))
            elif steps:
                lines.append("PHD2: guide star lost")
    except Exception:
        pass            # a line for the page, never a reason for it to stop
    try:
        import ekos
        path = ekos.here() / "last-focus.json"
        focus = json.loads(path.read_text(encoding="utf-8"))
        if now - path.stat().st_mtime < 12 * 3600 and focus.get("hfr") and focus.get("end"):
            curve = ", ".join(f"{h:.2f} at {c}" for h, c in focus.get("points", []))
            at = time.strftime("%H:%M", time.gmtime(path.stat().st_mtime))
            lines.append(f"Ekos's last focus, {at} UT: HFR {focus['hfr']:.2f} at {focus['end']}"
                         + ("" if focus.get("verified") else " (not verified)") + (f" · sweep: {curve}" if curve else ""))
    except Exception:
        pass
    return lines


LOG_EKOS = 40       # lines the page gets


def ekos_log(now):
    """Ekos's own lines tonight, oldest first (ekos.keep_said writes them as they are said)."""
    import ekos
    rows = []
    for line in ekos.said_file().read_text(encoding="utf-8").splitlines()[-LOG_EKOS * 3:]:
        try:
            row = json.loads(line)
        except ValueError:
            continue                    # half written
        said = re.sub(r"^(Ekos \w+: )?(\[[^]]*\] |\d{4}-\d\d-\d\dT[\d:]+ )?", r"\1", row["said"]).removeprefix("Ekos ")
        if said and now - row["at"] < 12 * 3600:
            rows.append([time.strftime("%H:%M:%S", time.gmtime(row["at"])), said])
    return rows[-LOG_EKOS:]


def ekos_lines(now=None):
    """Ekos's own log under "Doing now", or none (the owner, 26 December 2026)."""
    try:
        return ekos_log(now or time.time())
    except Exception:
        return []           # lines for the page, never a reason for it to stop


GRAPH_S = 300


def guide_graph(now=None):
    """PHD2's guiding graph for the page, from its guide log, or None when it is not guiding: the last GRAPH_S
    seconds as [seconds ago, RA, Dec] in arcseconds (None, None for a lost star), when it dithered, each axis's RMS."""
    now = now or time.time()
    try:
        logs = sorted((config.DATA / "cache" / "phd2-home" / "PHD2").glob("PHD2_GuideLog_*.txt"),
                      key=lambda p: p.stat().st_mtime)
        if not logs or now - logs[-1].stat().st_mtime > 60:
            return None
        begun, at, scale, points, dithers = None, None, None, [], []
        for line in logs[-1].read_text(encoding="utf-8", errors="replace").splitlines():
            if got := re.match(r"Guiding (Begins|Ends) at (.+)", line):
                at = time.mktime(time.strptime(got[2].strip(), "%Y-%m-%d %H:%M:%S"))
                begun = at if got[1] == "Begins" else None
            elif got := re.match(r"Pixel scale = ([\d.]+)", line):
                scale = float(got[1])
            elif at and line.startswith("INFO: DITHER"):
                dithers.append(at)
            elif begun and scale and line[:1].isdigit():
                f = line.split(",")
                try:
                    at = begun + float(f[1])
                    points.append((at, None, None) if "DROP" in f[2] else (at, float(f[5]) * scale, float(f[6]) * scale))
                except (ValueError, IndexError):
                    continue            # half written
        points = [p for p in points if now - p[0] <= GRAPH_S]
        good = [p for p in points if p[1] is not None]
        if not begun or not good:
            return None

        def rms(axis):
            return round(math.sqrt(sum(p[axis] ** 2 for p in good) / len(good)), 1)
        return {"seconds": GRAPH_S, "ra_rms": rms(1), "dec_rms": rms(2),
                "points": [[round(now - t, 1), *(v if v is None else round(v, 1) for v in (ra, dec))] for t, ra, dec in points],
                "dithers": [round(now - t, 1) for t in dithers if now - t <= GRAPH_S]}
    except Exception:
        return None         # a graph for the page, never a reason for it to stop


def status_forever(seconds=2):
    """Keep web/status.json describing the newest imaging run, so the page can
    show how far it has got without being rebuilt."""
    target = WEB / "status.json"
    system, checked, notes, discovery = None, 0.0, [], None
    kit, kit_at, log, graph = [], 0.0, [], None
    names = {t["id"]: t["name"] for t in sky.load_targets()}
    while True:
        try:
            status = run_now(names)
            status["pictures"] = pictures()
            status["scope_age"] = age(WEB / "scope.jpg") if host.webcam_on("show_picture") else None
            status["schedule"] = schedule.view()
            if time.time() - kit_at > 3:
                kit, log, graph, kit_at = kit_lines(), ekos_lines(), guide_graph(), time.time()
            status["kit"], status["ekos_log"], status["guide_graph"] = kit, log, graph
            # The system checks open a connection to INDI, so do them less often.
            if time.time() - checked > 15:
                system, checked = system_status(status.get("age")), time.time()
                try:
                    notes = agent.observing()["notes"]
                except Exception:
                    notes = []
                try:
                    discovery = agent.discovery()
                    share_pictures(discovery)
                except Exception:
                    discovery = None
            status["system"] = system
            status["notes"] = notes
            status["discovery"] = discovery
            partial = target.with_suffix(".part")
            partial.write_text(json.dumps(status), encoding="utf-8")
            host.replace_preview(partial, target)
        except Exception:
            traceback.print_exc()
        time.sleep(seconds)


class Kept:
    """An answer that is slow to work out, worked out by one request at a time and kept a while.

    The night's plan can take the best part of a minute. The live stream gave up on
    it after 20 s and asked again a second later, for three days: two or three plans always being
    worked out, and none ever delivered (found 25 December 2026)."""

    def __init__(self, seconds=600):
        self.seconds, self.kept, self.locks, self.guard = seconds, {}, {}, threading.Lock()

    def get(self, key, work):
        with self.guard:
            lock = self.locks.setdefault(key, threading.Lock())
        with lock:                      # whoever asks meanwhile waits for the same answer
            at, answer = self.kept.get(key, (None, None))
            if at is None or time.monotonic() - at > self.seconds:
                answer = work()
                self.kept[key] = time.monotonic(), answer
            return answer


kept = Kept()


class Handler(SimpleHTTPRequestHandler):
    """The static page, plus a small read-only API with the same answers the
    `ty` command gives:

        /api/v1/status  /api/v1/capabilities  /api/v1/night
        /api/v1/targets?limit=10&kind=galaxy&now=1
        /api/v1/target/M27  /api/v1/session/current  /api/v1/context
        /api/v1/observing

    GET only. Nothing here can move the mount or change anything."""

    demo = False

    def end_headers(self):
        # The landmark search's mosaic reloads itself where the owner already
        # has it open (6 December 2026): a Refresh header, no other page.
        # landmark.jpg too (7 December 2026): the acquire's look now, which the
        # owner looked for and found only yesterday's mosaic.
        if urlparse(self.path).path in ("/landmark-search.jpg", "/landmark.jpg"):
            self.send_header("Refresh", "3")
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ("/landmark.jpg", "/landmark-search.jpg"):
            # One address for the landmark work (7 December 2026: the owner had
            # landmark.jpg open while the mosaic built at the other): either
            # serves whichever of the two was written last.
            web = config.DATA / "web"
            pair = [web / "landmark.jpg", web / "landmark-search.jpg"]
            newest = max((p for p in pair if p.exists()), key=lambda p: p.stat().st_mtime, default=None)
            if newest:
                self.path = "/" + newest.name + ("?" + url.query if url.query else "")
                url = urlparse(self.path)
        if url.path.endswith("/scope.jpg") and not host.webcam_on("show_picture"):
            self.send_error(404)              # the webcam's picture is switched off
            return
        if url.path == "/planning.html" and not self.demo:
            # Laid out as it is asked for, so a briefing overtaken by a new aim
            # or request says so even when no agent is there to notice.
            import nightplan
            try:
                body = nightplan.render(nightplan.newest()).encode()
            except Exception:  # noqa: BLE001 - the page as last written is better than none
                traceback.print_exc()
                return super().do_GET()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if not url.path.startswith("/api/v1/"):
            return super().do_GET()
        import agent
        import interface
        name = url.path[len("/api/v1/"):].strip("/")
        query = {k: v[0] for k, v in parse_qs(url.query).items()}

        def limit(default, most=500):
            # A count from the address: a bad one is the default, a big one capped.
            try:
                return max(1, min(most, int(query.get("limit", default))))
            except ValueError:
                return default
        routes = {
            "status": agent.status,
            "capabilities": agent.capabilities,
            "night": lambda: kept.get(("night", self.demo), lambda: agent.night(self.demo)),
            "targets": lambda: agent.targets(limit(10), query.get("kind"),
                                             query.get("now") in ("1", "true"), self.demo),
            "session/current": lambda: agent.session(query.get("frames") in ("1", "true"),
                                                     limit(50)),
            "context": lambda: {"text": kept.get(("context", self.demo), lambda: agent.context(self.demo))},
            "observing": lambda: agent.observing(self.demo),
        }
        if name.startswith("target/"):
            work = lambda: agent.target(unquote(name[len("target/"):]), self.demo)
        elif name in routes:
            work = routes[name]
        else:
            work = lambda: (_ for _ in ()).throw(
                interface.Refusal("INVALID_REQUEST", f"No such endpoint: /api/v1/{name}"))
        result = interface.run(name, work)
        body = json.dumps(result, default=interface.jsonable).encode()
        self.send_response(200 if result["ok"] else 404 if name not in routes
                           and not name.startswith("target/") else 409)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)


def lan_address():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))  # no packet is sent; this picks the route
            return s.getsockname()[0]
        except OSError:
            return "localhost"


SERVICE = "ty-serve.service"


def unit(root=None, python=None, data=None, port=8080, bind="0.0.0.0"):
    """The systemd user service that keeps the status page served. On 22
    October 2026 the laptop rebooted at 21:51 and nothing started serve.py
    again, so the status page showed nothing through a patrol."""
    root = Path(root or config.ROOT)
    src = root / config.SRC.relative_to(config.ROOT)     # the scripts' folder (scripts/ since 22 December 2026)
    python = python or sys.executable
    env = f"Environment=TY_DATA={data}\n" if data else ""
    extra = (f" --port {port}" if port != 8080 else "") + (f" --bind {bind}" if bind != "0.0.0.0" else "")
    return (f"[Unit]\nDescription=telescopeyoke: the status page on port {port}\n"
            f"After=network-online.target\n\n"
            f"[Service]\nWorkingDirectory={root}\n{env}ExecStart={python} {src / 'jobs.py'} bg serve --wait --kind service "
            f"-- {python} -u {src / 'serve.py'}{extra}\n"
            # 25 December 2026: the page grew to 15.9 GB in 3 days and the kernel
            # killed it with the laptop out of memory. Capped, it restarts alone
            # instead of starving the night's programs (the cause is not known).
            f"Restart=always\nRestartSec=10\nMemoryMax=2G\n\n[Install]\nWantedBy=default.target\n")


def install(port=8080, say=print, run=subprocess.run, home=None, bind="0.0.0.0"):
    place = Path(home or Path.home()) / ".config" / "systemd" / "user"
    place.mkdir(parents=True, exist_ok=True)
    (place / SERVICE).write_text(unit(data=os.environ.get("TY_DATA"), port=port, bind=bind), encoding="utf-8")
    run(["systemctl", "--user", "daemon-reload"], check=True)
    run(["systemctl", "--user", "enable", "--now", SERVICE], check=True)
    say(f"Installed {place / SERVICE}: the status page is served on port {port} from boot, and started "
        f"again if it stops. Stop it: systemctl --user disable --now {SERVICE}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--bind", default="0.0.0.0",
                    help="address to listen on (every network by default: the house's LAN is trusted, "
                         "so firewall others such as a VPN, or give this LAN's own address)")
    ap.add_argument("--every", type=float, default=10, help="minutes between rebuilds")
    ap.add_argument("--top", type=int, default=40, help="targets to list")
    ap.add_argument("--demo", action="store_true",
                    help="made-up weather at the example site; needs no telescope")
    ap.add_argument("--install", action="store_true",
                    help="run it as a systemd user service, from boot, restarted if it stops")
    args = ap.parse_args(argv)
    if args.install:
        if args.demo:
            ap.error("--install serves the real page, not --demo")
        return install(args.port, bind=args.bind)

    WEB.mkdir(exist_ok=True)
    threading.Thread(target=rebuild_forever, args=(args.every, args.top, args.demo),
                     daemon=True).start()
    if args.demo:
        # A made-up imaging run, so the live parts of the page have something to show.
        records.write((WEB / "status.json"), demo.status(), indent=None)
    else:
        threading.Thread(target=status_forever, daemon=True).start()
    # The page is read-only, so it is served to the whole home network without
    # a login. Anything that could move the mount must not be added here
    # without authentication designed in first.
    Handler.demo = args.demo
    handler = functools.partial(Handler, directory=str(WEB))
    print(f"Serving on http://{lan_address()}:{args.port}  (Ctrl+C to stop)", flush=True)
    ThreadingHTTPServer((args.bind, args.port), handler).serve_forever()


if __name__ == "__main__":
    main()
