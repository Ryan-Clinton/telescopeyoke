#!/usr/bin/env python3
"""The Pixel 9 on USB as a measuring camera for the mount's gears.

    ./gearcam.py modes                       what the phone's back camera offers (scrcpy)
    ./gearcam.py still                       one frame to check framing, focus and light
    ./gearcam.py record NAME --secs 30       a recording, its frame times and host clock kept
    ./gearcam.py record NAME --mode hs240    1080p at 240 fps (high-speed capture)

Each recording goes to DATA/gearcam/NAME/: original.mkv untouched, frames.csv
(the phone's own presentation time of every frame, from ffprobe, so uneven
frame spacing is seen rather than assumed) and experiment.json (the mode,
and the laptop's UTC and monotonic clocks when scrcpy was started and when it
stopped). The phone's clock and the laptop's are not yet tied together: the
start time is when scrcpy was asked, not when the first frame was exposed.

Moves nothing. Uses only the phone's camera, through scrcpy (USB debugging on).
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
    say(f"recording {args.secs} s, {args.mode}, to {mkv}")
    cmd, started, stopped, run = capture(mkv, args.mode, args.secs)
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
        "name": args.name, "mode": args.mode, "secs": args.secs, "note": args.note,
        "phone": phone(), "command": cmd, "host_started": started, "host_stopped": stopped,
        "scrcpy_exit": run.returncode, "scrcpy_log": run.stderr[-2000:], "frames": summary})
    print(json.dumps({"folder": str(out), **summary}))
    return 0 if times else 1


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("modes")
    s = sub.add_parser("still")
    s.add_argument("--mode", choices=MODES, default="4k30")
    r = sub.add_parser("record")
    r.add_argument("name")
    r.add_argument("--secs", type=int, default=30)
    r.add_argument("--mode", choices=MODES, default="4k60")
    r.add_argument("--note", default="")
    args = p.parse_args()
    for tool in ("adb", "scrcpy", "ffprobe", "ffmpeg"):
        if not shutil.which(tool):
            say(f"{tool} is not installed")
            return 1
    if args.cmd != "modes" and not phone():
        say("no phone: plug the Pixel in, USB debugging on, and allow this computer")
        return 1
    return {"modes": cmd_modes, "still": cmd_still, "record": cmd_record}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
