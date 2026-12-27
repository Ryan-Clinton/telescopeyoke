#!/usr/bin/env python3
"""A measuring camera for the mount's gears: the Pixel 9 on USB, or the
Reolink E1 Outdoor on the house network (`--cam reolink`, docs/gearcam-plan.md).

    ./ty gearcam modes                       what the phone's back camera offers (scrcpy)
    ./ty gearcam still [--cam reolink]       one frame to check framing, focus and light
    ./ty gearcam record NAME --secs 30       a recording, its frame times and host clock kept
    ./ty gearcam record NAME --mode hs240    1080p at 240 fps (high-speed capture)
    ./ty gearcam record NAME --cam reolink   the Reolink's RTSP feed with sound, copied as sent
    ./ty gearcam markers [PNG] [--cam reolink]   the printed ArUco markers found in a frame:
                                             id, size in pixels, angle (the bench test)
    ./ty gearcam preset list|save N NAME|goto N   the Reolink's own saved framings
    ./ty gearcam light status|off|on|ir-auto|ir-off   the Reolink's lights, read back
    ./ty gearcam light lock|unlock           lights off and kept off (LIGHTS_LOCKED), for imaging
    ./ty gearcam watch [--until HH:MM]       the Reolink records while it sees a person
                                             (its own person detection), each visit a clip

Each recording goes to DATA/gearcam/NAME/: original.mkv untouched, frames.csv
(the phone's own presentation time of every frame, from ffprobe, so uneven
frame spacing is seen rather than assumed) and experiment.json (the mode,
and the laptop's UTC and monotonic clocks when scrcpy was started and when it
stopped). The phone's clock and the laptop's are not yet tied together: the
start time is when scrcpy was asked, not when the first frame was exposed.

Moves nothing on the telescope. The phone through scrcpy (USB debugging on);
the Reolink through reolink.py, whose pan, tilt, zoom and lights are its own.
"""
import argparse
import csv
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

import numpy as np
from PIL import Image

import config
import records

MODES = {   # name: scrcpy's camera options
    "4k60": ["--camera-size=3840x2160", "--camera-fps=60"],
    "4k30": ["--camera-size=3840x2160", "--camera-fps=30"],
    "1080p60": ["--camera-size=1920x1080", "--camera-fps=60"],
    "hs120": ["--camera-size=1920x1080", "--camera-high-speed", "--camera-fps=120"],
    "hs240": ["--camera-size=1920x1080", "--camera-high-speed", "--camera-fps=240"],
}


def folder():
    return config.DATA / "gearcam"


def say(text):
    print(text, file=sys.stderr, flush=True)


def phone():
    """The phone's serial, or None: adb sees it only with USB debugging allowed."""
    out = subprocess.run(["adb", "devices"], capture_output=True, text=True).stdout
    found = [ln.split()[0] for ln in out.splitlines()[1:] if ln.strip().endswith("device")]
    return found[0] if found else None


def capture(path, mode, secs):
    """Record `secs` seconds to `path`; return the laptop's clock around it."""
    cmd = ["scrcpy", "--video-source=camera", "--camera-facing=back", *MODES[mode],
           "--video-bit-rate=80M", "--no-audio", "--no-window", "--no-control",
           f"--time-limit={secs}", f"--record={path}"]
    started = {"utc": datetime.now(timezone.utc).isoformat(), "monotonic": time.monotonic()}
    run = subprocess.run(cmd, capture_output=True, text=True)
    stopped = {"utc": datetime.now(timezone.utc).isoformat(), "monotonic": time.monotonic()}
    return cmd, started, stopped, run


def frame_times(path):
    """Each frame's presentation time in seconds, as the phone stamped it."""
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "frame=best_effort_timestamp_time", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True).stdout
    return [float(x) for x in out.split() if x.strip() not in ("", "N/A")]


def look(png):
    """Sharpness (variance of a Laplacian), brightness and clipping of one frame."""
    g = np.asarray(Image.open(png).convert("L"), dtype=float)
    lap = g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:]
    return {"sharpness": round(float(lap.var()), 1), "mean": round(float(g.mean()), 1),
            "clipped_pct": round(float((g >= 250).mean() * 100), 2),
            "dark_pct": round(float((g <= 5).mean() * 100), 2), "size": list(g.shape[::-1])}


def markers(png):
    """The printed markers (docs/gear-markers.pdf, ArUco DICT_4X4_50) in one
    frame, corners refined to a fraction of a pixel by OpenCV itself: each
    one's id, centre, edge length in pixels and angle (degrees, of its top
    edge against the frame's x axis)."""
    import cv2
    grey = cv2.imread(str(png), cv2.IMREAD_GRAYSCALE)
    params = cv2.aruco.DetectorParameters()
    params.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    det = cv2.aruco.ArucoDetector(cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_4X4_50), params)
    corners, ids, _ = det.detectMarkers(grey)
    found = []
    for c, i in zip(corners, [] if ids is None else ids.ravel()):
        c = c.reshape(4, 2)
        edge = float(np.mean([np.linalg.norm(c[k] - c[(k + 1) % 4]) for k in range(4)]))
        top = c[1] - c[0]
        found.append({"id": int(i), "centre": [round(float(v), 2) for v in c.mean(axis=0)],
                      "edge_px": round(edge, 1),
                      "angle_deg": round(float(np.degrees(np.arctan2(top[1], top[0]))), 3)})
    return sorted(found, key=lambda m: m["id"])


def reolink_still(out):
    import reolink
    out.mkdir(parents=True, exist_ok=True)
    jpg = out / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.jpg"
    with reolink.Camera() as cam:
        cam.snap(jpg)
        return jpg, cam.zoom_focus(), cam.lights()


def cmd_markers(args):
    if args.png:
        png, extra = args.png, {}
    else:
        png, zf, lights = reolink_still(folder() / "stills")
        extra = {"zoom_focus": zf, "lights": lights}
    found = markers(png)
    print(json.dumps({"frame": str(png), **extra, "markers": found}))
    return 0 if found else 1


def cmd_preset(args):
    import contextlib
    import reolink
    held = reolink.Steering(f"gearcam.py preset {args.action}") if args.action in ("save", "goto") \
        else contextlib.nullcontext()
    with held, reolink.Camera() as cam:
        if args.action == "save":
            cam.preset_save(args.number, args.name)
        elif args.action == "goto":
            cam.preset_goto(args.number)
            time.sleep(4)     # let it arrive and refocus before the check picture
            jpg = folder() / "presets" / f"{args.number}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.jpg"
            jpg.parent.mkdir(parents=True, exist_ok=True)
            cam.snap(jpg)
            print(json.dumps({"preset": args.number, "check": str(jpg), **cam.zoom_focus()}))
            return 0
        print(json.dumps([{"id": p["id"], "name": p["name"]} for p in cam.presets()]))
    return 0


AIM = {"left": "Left", "right": "Right", "up": "Up", "down": "Down", "in": "ZoomInc", "out": "ZoomDec"}


def cmd_aim(args):
    """Timed pans, tilts and zooms of the Reolink in order ("right 0.3 in 0.5"), then a still."""
    import reolink
    steps = list(zip(args.steps[::2], args.steps[1::2]))
    with reolink.Steering("gearcam.py aim"), reolink.Camera() as cam:
        for way, secs in steps:
            cam.move(AIM[way], min(float(secs), 5.0), args.speed)
        time.sleep(4)             # let it refocus before the picture
        jpg = folder() / "stills" / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}.jpg"
        jpg.parent.mkdir(parents=True, exist_ok=True)
        cam.snap(jpg)
        print(json.dumps({"still": str(jpg), **cam.zoom_focus()}))
    return 0


def cmd_watch(args):
    """Record the Reolink's feed whenever its own person detection fires, until
    `--until` (local time) or stopped. The camera has no card (16 December
    2026), so the laptop keeps the clips: DATA/gearcam/watch/STAMP.mkv, each
    going on `--hold` seconds after the person was last seen. Asks the camera
    every 2 s; logs in again every 30 minutes (its token lasts an hour)."""
    import signal
    import reolink
    import activity

    def _stopped(number, frame):
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _stopped)
    until = None
    if args.until:
        hh, mm = (int(x) for x in args.until.split(":"))
        until = datetime.now().replace(hour=hh, minute=mm, second=0, microsecond=0)
        if until <= datetime.now():
            until = until.replace(day=until.day) + __import__("datetime").timedelta(days=1)
    out = folder() / "watch"
    out.mkdir(parents=True, exist_ok=True)
    clips, run, last_seen, mkv = [], None, 0.0, None
    cam, login_at = None, 0.0

    def end_clip():
        nonlocal run
        run.send_signal(signal.SIGINT)
        try:
            run.wait(timeout=10)
        except subprocess.TimeoutExpired:
            run.kill()
        run = None
        say(f"{datetime.now():%H:%M:%S} clip ended: {mkv.name}")

    dark_at = 0.0
    with activity.job("watch", kind="service") as job:
        say(f"watching for a person{f' until {until:%H:%M}' if until else ''}; clips to {out}")
        try:
            while until is None or datetime.now() < until:
                if cam is None or time.monotonic() - login_at > 1800:
                    if cam is not None:
                        cam.logout()
                    cam, login_at = reolink.Camera().__enter__(), time.monotonic()
                try:
                    seen = bool(cam._call("GetAiState", {"channel": 0})["value"]["people"]["alarm_state"])
                except Exception as e:      # a dropped answer: log in again next time round
                    say(f"camera did not answer: {cam.safe(e)}")
                    cam = None
                    time.sleep(5)
                    continue
                now = time.monotonic()
                if reolink.LOCK.exists() and now - dark_at > 60:   # locked: the app may turn them on
                    lights = cam.lights()
                    if lights["spotlight"] or lights["ir"] != "Off":
                        cam.set_lights(spotlight=False, ir="Off")
                        say(f"{datetime.now():%H:%M:%S} the camera's lights were on ({lights}): turned off")
                    dark_at = now
                if args.spotlight and seen and not reolink.LOCK.exists() and not cam.lights()["spotlight"]:
                    cam.set_lights(spotlight=True)      # the camera puts it off after 3 minutes: on again
                elif args.spotlight and not seen and run is not None and now - last_seen > args.hold:
                    cam.set_lights(spotlight=False)
                if seen:
                    last_seen = now
                    if run is None:
                        mkv = out / f"{datetime.now():%Y%m%d-%H%M%S}.mkv"
                        run = subprocess.Popen(["ffmpeg", "-v", "error", "-rtsp_transport", "tcp", "-i",
                                                cam.rtsp_url(), "-c", "copy", "-y", str(mkv)],
                                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        clips.append(str(mkv))
                        job.milestone(f"person seen: recording {mkv.name}")
                elif run is not None and (now - last_seen > args.hold or run.poll() is not None):
                    end_clip()
                time.sleep(2)
        except KeyboardInterrupt:
            pass
        finally:
            if run is not None:
                end_clip()
            if cam is not None:
                cam.logout()
    print(json.dumps({"clips": clips}))
    return 0


def cmd_light(args):
    import reolink
    if args.action == "lock":
        reolink.LOCK.write_text("the telescope is imaging: no spotlight or infrared.\n")
        args.action = "dark"
    elif args.action == "unlock":
        reolink.LOCK.unlink(missing_ok=True)
        args.action = "status"
    with reolink.Camera() as cam:
        now = {"status": cam.lights,
               "off": lambda: cam.set_lights(spotlight=False),
               "on": lambda: cam.set_lights(spotlight=True),
               "ir-auto": lambda: cam.set_lights(ir="Auto"),
               "ir-off": lambda: cam.set_lights(ir="Off"),
               "dark": lambda: cam.set_lights(spotlight=False, ir="Off")}[args.action]()
    print(json.dumps(now))
    return 0


def record_reolink(out, secs, light=False, stream="main"):
    """The RTSP feed copied as the camera sent it (video and sound), its own
    timestamps kept: no re-encoding, so the frame times are the camera's.
    A line every 30 s while it records (12 December 2026: a silent recording
    read as stalled). With `light`, the spotlight is put back on whenever the
    camera switches it off (it does so 3 minutes after it is put on). Stopped
    part way, ffmpeg is told to finish its file and is never left running."""
    import signal
    import reolink

    def _stopped(number, frame):        # a job's stop (SIGTERM) as Ctrl+C, so ffmpeg is ended below
        raise KeyboardInterrupt
    signal.signal(signal.SIGTERM, _stopped)
    with reolink.Camera() as cam:
        url, info, lights = cam.rtsp_url(stream), cam.info(), cam.lights()
        zf = cam.zoom_focus()
        mkv = out / "original.mkv"
        cmd = ["ffmpeg", "-v", "error", "-rtsp_transport", "tcp", "-i", url, "-t", str(secs),
               "-c", "copy", "-y", str(mkv)]
        if light:
            cam.set_lights(spotlight=True)
        started = {"utc": datetime.now(timezone.utc).isoformat(), "monotonic": time.monotonic()}
        run = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        said = time.monotonic()
        try:
            while run.poll() is None:
                time.sleep(2)
                if light and not cam.lights()["spotlight"]:
                    cam.set_lights(spotlight=True)
                    say("the spotlight had gone off: put back on")
                if time.monotonic() - said >= 30:
                    said = time.monotonic()
                    say(f"recording: {said - started['monotonic']:.0f} of {secs} s")
        except KeyboardInterrupt:
            run.send_signal(signal.SIGINT)          # ffmpeg ends its file cleanly on Ctrl+C
            try:
                run.wait(timeout=10)
            except subprocess.TimeoutExpired:
                run.kill()
            say("stopped part way: the recording so far is kept, with its notes")
        stopped = {"utc": datetime.now(timezone.utc).isoformat(), "monotonic": time.monotonic()}
        safe_cmd = [cam.safe(c) for c in cmd]
        log = cam.safe((run.stderr.read() or "")[-2000:])
    return mkv, safe_cmd, started, stopped, run.returncode, log, {
        "model": info.get("model"), "firmware": info.get("firmVer"), "lights": lights, **zf}


def cmd_modes(_):
    subprocess.run(["scrcpy", "--list-camera-sizes"])


def cmd_still(args):
    out = folder() / "stills"
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    mkv = out / f"{stamp}.mkv"
    _, _, _, run = capture(mkv, args.mode, 2)
    if not mkv.exists():
        say(run.stderr[-800:])
        return 1
    png = out / f"{stamp}.png"
    subprocess.run(["ffmpeg", "-v", "error", "-sseof", "-0.3", "-i", str(mkv), "-frames:v", "1",
                    "-y", str(png)], check=False)
    mkv.unlink()
    if not png.exists():
        say("no frame could be taken from the recording")
        return 1
    print(json.dumps({"still": str(png), **look(png)}))
    return 0


def cmd_record(args):
    out = folder() / args.name
    if out.exists() and any(out.iterdir()):
        say(f"{out} already has a recording: give another name")
        return 1
    out.mkdir(parents=True, exist_ok=True)
    mkv = out / "original.mkv"
    camera = None
    if args.cam == "reolink":
        say(f"recording {args.secs} s from the Reolink to {mkv}")
        mkv, cmd, started, stopped, code, log, camera = record_reolink(out, args.secs, light=args.light, stream=args.stream)
    else:
        say(f"recording {args.secs} s, {args.mode}, to {mkv}")
        cmd, started, stopped, run = capture(mkv, args.mode, args.secs)
        code, log = run.returncode, run.stderr[-2000:]
    times = frame_times(mkv) if mkv.exists() else []
    with open(out / "frames.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["frame", "pts_s", "interval_ms"])
        for i, t in enumerate(times):
            w.writerow([i, f"{t:.6f}", "" if i == 0 else f"{(t - times[i - 1]) * 1000:.3f}"])
    gaps = np.diff(times) * 1000 if len(times) > 1 else np.array([])
    summary = {
        "frames": len(times),
        "span_s": round(times[-1] - times[0], 3) if times else None,
        "fps_measured": round((len(times) - 1) / (times[-1] - times[0]), 2) if len(times) > 1 else None,
        "interval_ms": {"median": round(float(np.median(gaps)), 3), "max": round(float(gaps.max()), 3),
                        "min": round(float(gaps.min()), 3)} if gaps.size else None,
        "dropped_like": int((gaps > 1.5 * np.median(gaps)).sum()) if gaps.size else None,
    }
    records.write(out / "experiment.json", {
        "name": args.name, "cam": args.cam, "mode": None if camera else args.mode, "secs": args.secs,
        "note": args.note, "phone": None if camera else phone(), "camera": camera, "command": cmd,
        "host_started": started, "host_stopped": stopped,
        "exit": code, "log": log, "frames": summary})
    print(json.dumps({"folder": str(out), **summary}))
    return 0 if times else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("modes")
    s = sub.add_parser("still")
    s.add_argument("--mode", choices=MODES, default="4k30")
    s.add_argument("--cam", choices=("pixel", "reolink"), default="pixel")
    r = sub.add_parser("record")
    r.add_argument("--cam", choices=("pixel", "reolink"), default="pixel")
    r.add_argument("name")
    r.add_argument("--secs", type=int, default=30)
    r.add_argument("--mode", choices=MODES, default="4k60")
    r.add_argument("--note", default="")
    r.add_argument("--stream", choices=("main", "sub"), default="main",
                   help="Reolink: sub is its small picture, 640x480 with the same sound, for a weak Wi-Fi")
    r.add_argument("--light", action="store_true",
                   help="Reolink: the spotlight on for colour, put back on whenever it goes off")
    m = sub.add_parser("markers")
    m.add_argument("png", nargs="?", help="a frame already kept; without it, a Reolink still")
    pr = sub.add_parser("preset")
    pr.add_argument("action", choices=("list", "save", "goto"))
    pr.add_argument("number", nargs="?", type=int)
    pr.add_argument("name", nargs="?", default="")
    ai = sub.add_parser("aim")
    ai.add_argument("steps", nargs="+", metavar="WAY SECS", help="left, right, up, down, in or out, and for how long")
    ai.add_argument("--speed", type=int, default=8, help="1 to 64 (8)")
    wa = sub.add_parser("watch")
    wa.add_argument("--until", help="HH:MM, local time, to stop watching")
    wa.add_argument("--hold", type=float, default=60, help="seconds to go on after the person was last seen (60)")
    wa.add_argument("--spotlight", action="store_true",
                    help="the spotlight on while a person is there, unless the lights are locked")
    li = sub.add_parser("light")
    li.add_argument("action", choices=("status", "off", "on", "ir-auto", "ir-off", "lock", "unlock"))
    args = p.parse_args()
    if args.cmd == "aim" and (len(args.steps) % 2 or any(w not in AIM for w in args.steps[::2])):
        ai.error("give pairs: right 0.3 in 0.5")
    if args.cmd == "watch":
        return cmd_watch(args)
    if args.cmd in ("markers", "preset", "light", "aim"):
        if args.cmd == "preset" and args.action != "list" and args.number is None:
            p.error("preset save and goto need a number")
        return {"markers": cmd_markers, "preset": cmd_preset, "light": cmd_light, "aim": cmd_aim}[args.cmd](args)
    reolink = getattr(args, "cam", "pixel") == "reolink"
    for tool in ("ffprobe", "ffmpeg") if reolink else ("adb", "scrcpy", "ffprobe", "ffmpeg"):
        if not shutil.which(tool):
            say(f"{tool} is not installed")
            return 1
    if reolink and args.cmd == "still":
        jpg, zf, lights = reolink_still(folder() / "stills")
        print(json.dumps({"still": str(jpg), **look(jpg), **zf, "lights": lights}))
        return 0
    if not reolink and args.cmd != "modes" and not phone():
        say("no phone: plug the Pixel in, USB debugging on, and allow this computer")
        return 1
    return {"modes": cmd_modes, "still": cmd_still, "record": cmd_record}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
