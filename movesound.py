#!/usr/bin/env python3
"""Listening to and watching the mount: every move recorded while a drive fault is being found.

    ./movesound.py on [--days 3] [--why "Dec crunch"] [--no-webcam]
                                       every mount.py move recorded until then
    ./movesound.py off                 no more recording
    ./movesound.py status              on or off, how many kept, how much disk
    ./movesound.py report [N]          the last N moves: orders, loud moments, the tube seen moving
    ./movesound.py analyse FILE        one recording (sound, or sound and picture), judged the same way

While it is on, mount.py records each command that moves the mount (goto,
point, home, zenith, jog, nudge, directions, dectest) from 1 s before its
first order to 1 s after the end: the laptop's microphone, and the webcam
as well (point the laptop at the mount), in one file, so sound and picture
share one clock. For each move it keeps:

- the recording (.mkv: Opus sound at 16 kHz, H.264 picture at 480x360, 10
  frames a second; about 18 KB a second, or 3 KB a second without the
  picture), the oldest going first past MAX_MB; and
- a summary (.json):
  - the board's orders in the move, from cache/mount-orders.log, each with
    its time and axis: G sets a move's kind, I a speed, J starts, K and L
    stop. So each sound can be set against which motor was starting,
    turning or stopping;
  - the motor counts read during the move (mount.py's own polling, never a
    second poller), each with its time: where each axis was by the counts
    at each moment. The counts are the motor's, not the axis's;
  - the loudness every 0.1 s in three bands: low (under 150 Hz, where wind,
    footsteps and handling are, but a gear's grinding can be too), mid
    (150 Hz-2 kHz) and high (over 2 kHz), each against its own background
    before the first order;
  - each loud moment (a band over LOUD times its background): its time,
    the bands, how sharp (crest factor and kurtosis: a crunch or a click is
    a sharp peak, a motor's whine is not), its peak frequency at its
    loudest tenth of a second, and the axis angles from the count read
    nearest it (none when no count was read within a second);
  - with the picture: how much the picture changed every 0.1 s, and the
    stretches when it was changing: the tube seen moving, to set against
    the counts going on (the axis that stops while the board counts).

`on` always has an end (default DAYS). Nothing here can stop a move: a
failure to record is said and the move goes on. Not in the demo or a dry
run. A move made inside another command (shoot.py's centring) is not
recorded: only mount.py's own commands. `home` waits inside the Wi-Fi
link's own code, so its counts are read only at its start and end.

Why (3 December 2026): Dec crunched on GoTos; what was heard came from the
owner's ears and two hand-run recordings, and the counts went on while the
tube stayed put. The question is which part stops turning while the board
counts: the motor (lost steps), the gear on its shaft, the gears' teeth,
the worm moving along its length, or the worm against the wheel.

What the measures are worth: microphone loudness, crest factor and
kurtosis pick up impulsive gear faults on test rigs, but they are coarse
and other noise (people, the house, wind) sets them off; the picture's
change is any change in view, the tube's or a person's. They say when and
where to look, not what is broken. A healthy mount's own baselines (RA
alone, Dec each way, starting and stopping) are what a fault is judged
against: record them once the drive runs smoothly.
"""
import argparse
import glob
import json
import shutil
import subprocess
import sys
import time
from datetime import datetime

import numpy as np

import config
import records

FOLDER = config.DATA / "cache" / "movesound"
SWITCH = FOLDER / "on.json"
ORDERS = config.DATA / "cache" / "mount-orders.log"
RATE = 16000
DAYS = 3.0
MAX_MB = 1000           # the recordings' share of the disk; summaries are tiny and always kept
LOUD = 2.0              # times a band's own background: a loud moment
STEP = 0.1              # seconds: one loudness reading, and one picture change
BEFORE = 1.0            # seconds recorded before the first order: the background
AFTER = 1.0             # seconds recorded after the end: the last sounds and the settling
NEAR = 1.0              # seconds: a count read further than this from a moment does not place it
BANDS = (("low", 0, 150), ("mid", 150, 2000), ("high", 2000, RATE / 2))
MOVES = ("goto", "point", "home", "zenith", "jog", "nudge", "directions", "dectest")


def active(now=None):
    """The switch's settings when recording is on, else None; an expired one is removed."""
    try:
        found = json.loads(SWITCH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (now or time.time()) < found.get("until", 0):
        return found
    SWITCH.unlink(missing_ok=True)
    return None


def microphone():
    """The ALSA device to record from: [movesound] device, else the default."""
    try:
        return config.hardware().get("movesound", {}).get("device") or "default"
    except Exception:       # noqa: BLE001 - a broken settings file never stops a move
        return "default"


def webcam():
    """The webcam pointed at the mount: an external one if plugged in, else
    the laptop's own. `on` without --no-webcam is the person's choice to
    use it, for these recordings only ([webcam] in config.toml governs the
    rest)."""
    cameras = sorted(glob.glob("/dev/v4l/by-id/*-video-index0"))
    import host
    external = [c for c in cameras if getattr(host, "BUILT_IN", "\0") not in c]
    return (external or cameras or [None])[0]


class Listening:
    """One move being recorded: made before the first order, finish() after the end."""

    def __init__(self, command, axes, settings):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.name = f"{stamp}-{command}"
        self.command, self.axes_before = command, axes
        self.trace = []                 # [seconds after the order, RA axis, Dec axis] from the counts read
        self.out = FOLDER / f"{self.name}.mkv"
        camera = webcam() if settings.get("webcam", True) else None
        self.process = self._record(camera)
        if camera and self.process.poll() is not None:     # the picture would not start: sound alone
            camera, self.process = None, self._record(None)
        self.camera = camera
        self.began = time.time()
        time.sleep(BEFORE)
        self.ordered = time.time()

    def _record(self, camera):
        sound = ["-thread_queue_size", "512", "-f", "alsa", "-i", microphone()]
        picture = ["-thread_queue_size", "512", "-f", "v4l2", "-video_size", "640x480", "-i", camera] if camera else []
        coding = ["-map", "0:a", "-c:a", "libopus", "-b:a", "24k", "-ac", "1", "-ar", str(RATE)]
        if camera:
            coding += ["-map", "1:v", "-c:v", "libx264", "-preset", "veryfast", "-crf", "32", "-r", "10",
                       "-vf", "scale=480:-2"]
        process = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *sound, *picture,
                                    *coding, str(self.out)],
                                   stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(0.3)
        return process

    def mark(self, axes):
        """A count read by the move's own polling (Mount.axes), with its time."""
        self.trace.append([round(time.time() - self.ordered, 2), round(axes[0], 3), round(axes[1], 3)])

    def finish(self, axes, outcome):
        """Stop recording, judge it, keep it. Never raises."""
        try:
            time.sleep(AFTER)
            ended = time.time()
            try:
                self.process.communicate(b"q", timeout=10)      # ffmpeg ends its file properly
            except subprocess.TimeoutExpired:
                self.process.kill()
            if not self.out.exists():
                raise RuntimeError("ffmpeg kept nothing")
            summary = analyse(self.out, ordered_at=self.ordered - self.began, picture=bool(self.camera))
            summary.update({"command": self.command, "outcome": outcome, "webcam": self.camera,
                            "ordered": datetime.fromtimestamp(self.ordered).isoformat(timespec="seconds"),
                            "axes_before": self.axes_before, "axes_after": axes, "counts": self.trace,
                            "orders": orders_between(self.ordered - BEFORE, ended, self.ordered),
                            "recording": self.out.name})
            place(summary)
            records.write(FOLDER / f"{self.name}.json", summary)
            trim()
            print("movesound: " + one_line(summary) + f"; kept as {self.name}", file=sys.stderr)
        except Exception as error:      # noqa: BLE001 - recording never spoils a move
            print(f"movesound: this move's summary was not made ({error}); the recording, if any, is kept",
                  file=sys.stderr)


def start(command, axes):
    """A Listening for this command when recording is on, else None. Never raises."""
    settings = active()
    if command not in MOVES or not settings:
        return None
    if not shutil.which("ffmpeg"):
        print("movesound: on, but ffmpeg is not installed: not recording", file=sys.stderr)
        return None
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        return Listening(command, axes, settings)
    except Exception as error:          # noqa: BLE001
        print(f"movesound: could not start recording ({error})", file=sys.stderr)
        return None


def orders_between(start, end, ordered):
    """The board's orders logged in [start, end], times from the order:
    [{"t", "axis", "order", "data"}]. The log's times are whole seconds."""
    out = []
    try:
        lines = ORDERS.read_text(encoding="utf-8").splitlines()[-2000:]
    except OSError:
        return out
    for line in lines:
        try:
            when = datetime.strptime(line[:19], "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            continue
        if start - 1 <= when <= end:
            word = line[20:].split(" ", 1)[0]          # e.g. G120, J2, I2240000
            if len(word) >= 2 and word[0] in "GHMIJKL" and word[1] in "12":
                out.append({"t": round(when - ordered, 1), "axis": "RA" if word[1] == "1" else "Dec",
                            "order": word[0], "data": word[2:]})
    return out


def read_sound(path):
    """Samples as floats in -1..1 at RATE, from any file ffmpeg reads."""
    # Gaps the microphone dropped (it does while the webcam records too) are
    # filled with silence by their timestamps, so a time in the file stays a
    # time in the move (3 December 2026: 60 s recorded read back as 37 s).
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                          "-af", "aresample=async=1:first_pts=0", "-f", "s16le", "-ac", "1",
                          "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(float) / 32768.0


def picture_change(path, ordered_at=BEFORE):
    """How far the picture is from the still one before the order, every
    STEP: the mean difference of small grey frames from the frame just
    before the order. A slow tilt hardly changes from one tenth of a second
    to the next, so each frame is set against the start, not the frame
    before (3 December 2026: a 10° Dec jog seen by eye in the frames, missed
    frame to frame). [] without a picture."""
    w, h = 64, 48
    done = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:v:0", "-vf",
                           f"fps={1 / STEP:g},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                          capture_output=True)
    if done.returncode != 0 or not done.stdout:
        return []
    frames = np.frombuffer(done.stdout, dtype=np.uint8).reshape(-1, h, w).astype(float)
    still = frames[max(0, min(len(frames) - 1, int(ordered_at / STEP) - 1))]
    return [round(float(np.mean(np.abs(f - still))), 2) for f in frames]


def analyse(path, ordered_at=BEFORE, picture=True):
    """The summary of one recording: each band's background and loudness,
    the loud moments, and the picture's change with its moving stretches."""
    from scipy.signal import butter, sosfiltfilt
    raw = read_sound(path)
    hop = int(RATE * STEP)
    n = len(raw) // hop
    quiet_frames = max(1, int(ordered_at / STEP))
    bands, loudness = {}, {}
    for name, lo, hi in BANDS:
        if lo <= 0:
            sos = butter(4, hi, "lowpass", fs=RATE, output="sos")
        elif hi >= RATE / 2:
            sos = butter(4, lo, "highpass", fs=RATE, output="sos")
        else:
            sos = butter(4, [lo, hi], "bandpass", fs=RATE, output="sos")
        x = sosfiltfilt(sos, raw)
        rms = np.array([np.sqrt(np.mean(x[i * hop:(i + 1) * hop] ** 2)) + 1e-9 for i in range(n)])
        background = float(np.median(rms[:quiet_frames]))
        bands[name] = {"background_rms": round(background, 6)}
        loudness[name] = rms / background
    events = []
    for i in range(n):
        loud = [name for name, _, _ in BANDS if loudness[name][i] >= LOUD]
        if not loud:
            continue
        t = round(i * STEP - ordered_at, 2)
        f = raw[i * hop:(i + 1) * hop]
        ratio = max(loudness[name][i] for name in loud)
        if events and t - events[-1]["t_end"] <= STEP + 1e-6:      # one moment, however long
            e = events[-1]
            e["t_end"] = t
            e["bands"] = [b for b, _, _ in BANDS if b in set(e["bands"]) | set(loud)]
            if ratio > e["ratio"]:
                e.update(ratio=round(float(ratio), 1), at_loudest=t, **_window(f))
            continue
        events.append({"t": t, "t_end": t, "bands": loud, "ratio": round(float(ratio), 1), "at_loudest": t,
                       **_window(f)})
    for e in events:
        e["kind"] = "sharp" if e["crest"] >= 6 or e["kurtosis"] >= 8 else "steady"
        e["only_low"] = e["bands"] == ["low"]         # wind or handling as likely as the mount
    summary = {"seconds": round(len(raw) / RATE, 1), "step_s": STEP, "ordered_at_s": round(ordered_at, 2),
               "bands": bands, "events": events,
               "loudness": {name: [round(float(v), 2) for v in loudness[name]] for name in loudness}}
    if picture:
        change = picture_change(path, ordered_at)
        if change:
            first = change[:max(1, quiet_frames - 1)] or change
            still = float(np.median(first))     # the camera's own noise against the still frame
            moving, run = [], None
            for i, c in enumerate(change):
                t = round(i * STEP - ordered_at, 2)
                if c > max(3 * still, still + 1.0):
                    run = run or [t, t]
                    run[1] = t
                elif run:
                    moving.append(run)
                    run = None
            if run:
                moving.append(run)
            summary.update(picture_change=change, picture_still=round(still, 2),
                           seen_moving=[r for r in moving if r[1] - r[0] >= 2 * STEP])
    return summary


def _window(f):
    """How sharp one tenth of a second is, and its peak frequency."""
    spectrum = np.abs(np.fft.rfft(f * np.hanning(len(f)))) ** 2
    freqs = np.fft.rfftfreq(len(f), 1 / RATE)
    centred = f - f.mean()
    rms = np.sqrt(np.mean(centred ** 2)) + 1e-12
    return {"crest": round(float(np.abs(centred).max() / rms), 1),
            "kurtosis": round(float(np.mean(centred ** 4) / rms ** 4), 1),
            "peak_hz": round(float(freqs[int(np.argmax(spectrum[1:])) + 1]))}


def place(summary):
    """Each loud moment's axis angles from the count read nearest it in
    time, never further than NEAR; none otherwise. Never a line drawn from
    the start's angles to the end's (an out-and-back jog starts and ends
    at the same angle)."""
    trace = summary.get("counts") or []
    for e in summary["events"]:
        nearest = min(trace, key=lambda c: abs(c[0] - e["at_loudest"]), default=None)
        if nearest and abs(nearest[0] - e["at_loudest"]) <= NEAR:
            e["ra_axis"], e["dec_axis"], e["counts_at"] = nearest[1], nearest[2], nearest[0]


def one_line(s):
    loud = [e for e in s["events"] if not e["only_low"]]
    seen = s.get("seen_moving")
    return (f"{len(loud)} loud moment{'s' if len(loud) != 1 else ''} above the low band"
            + (f", {len(s['events']) - len(loud)} in the low band only" if len(s["events"]) > len(loud) else "")
            + (f"; the picture changing {', '.join(f'{a:.1f}-{b:.1f} s' for a, b in seen)}" if seen else
               ("; the picture never changed" if seen is not None else "")))


def trim():
    """The oldest recordings go first until the folder is under MAX_MB."""
    kept = sorted(FOLDER.glob("*.mkv"))
    size = sum(p.stat().st_size for p in kept)
    while kept and size > MAX_MB * 1e6:
        gone = kept.pop(0)
        size -= gone.stat().st_size
        gone.unlink(missing_ok=True)


def report(n=10):
    """The last n moves' summaries, newest last, as text lines."""
    lines = []
    for path in [p for p in sorted(FOLDER.glob("*.json")) if p != SWITCH][-n:]:
        s = json.loads(path.read_text(encoding="utf-8"))
        kept = (FOLDER / s.get("recording", "")).exists()
        lines.append(f"{s.get('ordered', path.stem)}  {s.get('command')}  {s.get('outcome')}: {one_line(s)}"
                     + ("" if kept else "  (recording gone)"))
        lines.append("    orders: " + (", ".join(f"{o['t']:+.0f} s {o['axis']} {o['order']}"
                                                  for o in s.get("orders", []) if o["order"] in "JKL")
                                        or "none logged"))
        for e in s["events"]:
            where = f"  counts: Dec {e['dec_axis']:.1f}° RA {e['ra_axis']:.1f}°" if "dec_axis" in e else ""
            lines.append(f"    {e['t']:5.1f}-{e['t_end']:.1f} s  {e['ratio']:4.1f}x  {'/'.join(e['bands'])}  "
                         f"{e['kind']} (crest {e['crest']}, kurtosis {e['kurtosis']}, peak {e['peak_hz']} Hz)"
                         f"{where}")
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["on", "off", "status", "report", "analyse"])
    ap.add_argument("what", nargs="?", help="with report: how many moves (10); with analyse: the file")
    ap.add_argument("--days", type=float, default=DAYS, help=f"with on: for how long (default {DAYS:g})")
    ap.add_argument("--why", default="diagnosis", help="with on: what is being found")
    ap.add_argument("--no-webcam", action="store_true", help="with on: sound only")
    ap.add_argument("--ordered-at", type=float, default=BEFORE,
                    help="with analyse: seconds into the file the move was ordered (the background is before it)")
    args = ap.parse_args()
    if args.action == "on":
        FOLDER.mkdir(parents=True, exist_ok=True)
        until = time.time() + args.days * 86400
        records.write(SWITCH, {"until": until, "why": args.why, "set": time.time(), "webcam": not args.no_webcam})
        camera = webcam() if not args.no_webcam else None
        print(f"Recording every mount move until {datetime.fromtimestamp(until):%d %b %H:%M} ({args.why}), "
              + (f"sound and picture ({camera})" if camera else "sound only" + ("" if args.no_webcam else
                                                                                 ": no webcam found"))
              + "; ./movesound.py off ends it sooner.")
    elif args.action == "off":
        SWITCH.unlink(missing_ok=True)
        print("Not recording mount moves.")
    elif args.action == "status":
        settings = active()
        kept = list(FOLDER.glob("*.mkv"))
        moves = [p for p in FOLDER.glob("*.json") if p != SWITCH]
        print(("On: " + settings.get("why", "") + (", with the webcam" if settings.get("webcam", True) else ", sound only")
               if settings else "Off") + f". {len(moves)} moves summarised, {len(kept)} recordings kept, "
              f"{sum(p.stat().st_size for p in kept) / 1e6:.1f} MB of {MAX_MB} MB.")
    elif args.action == "report":
        print("\n".join(report(int(args.what or 10))) or "No moves recorded yet.")
    elif args.action == "analyse":
        if not args.what:
            ap.error("analyse needs a file")
        summary = analyse(args.what, ordered_at=args.ordered_at)
        for key in ("loudness", "picture_change"):
            summary.pop(key, None)
        print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
