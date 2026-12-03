#!/usr/bin/env python3
"""Listening to the mount: the sound of every move, kept while a drive fault is being found.

    ./movesound.py on [--days 3] [--why "Dec crunch"]   every mount.py move recorded until then
    ./movesound.py off                                 no more recording
    ./movesound.py status                              on or off, how many kept, how much disk
    ./movesound.py report [N]                          the last N moves: loud moments, when and where
    ./movesound.py analyse FILE.wav|.opus              one recording, judged the same way

While it is on, mount.py records the laptop's microphone for each command
that moves the mount (goto, point, home, zenith, jog, nudge, directions,
dectest), from the order to the end, and keeps for each:

- the sound, as 16 kHz mono Opus at 24 kbit/s (about 3 KB a second: a
  30 s GoTo is about 90 KB), and
- a summary (JSON): the background before the motors start, the loudness
  every quarter second, and each loud moment (more than LOUD times the
  background) with its time after the order, how impulsive it was (crest
  factor and kurtosis: a crunch or a click is a sharp peak, a motor's whine
  is not), where its energy lay (low, mid, high band), and the axis angles
  the counts put it at (straight between the readings at the start and the
  end: a guide, as the counts say what the motor turned, not the axis).

The folder is held under MAX_MB: the oldest recordings go first, their
summaries kept. `on` always has an end (default DAYS), so a diagnosis
forgotten about cannot record the mount for months. Nothing it does can
stop or slow a move: a failure to record is said and the move goes on.

Why (3 December 2026): Dec crunched on GoTos and not on short jogs; what was
heard came from the owner's ears and two hand-run recordings. The way to
tell a crunch by position (a tight spot on the worm wheel) from one by
speed or load is to hear every move with its time and angle.

What the measures are worth: microphone RMS, crest factor and kurtosis
pick up impulsive gear faults on test rigs but are coarse and sensitive
to other noise (people, the house); they say when and where to look, not
what is broken.
"""
import argparse
import json
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime

import numpy as np

import config
import records

FOLDER = config.DATA / "cache" / "movesound"
SWITCH = FOLDER / "on.json"
RATE = 16000
DAYS = 3.0
MAX_MB = 300            # the recordings' share of the disk; summaries are tiny and always kept
LOUD = 2.5              # times the background's loudness: a loud moment
STEP = 0.25             # seconds: one loudness reading
BEFORE = 1.0            # seconds of background recorded before the order is sent
HIGH_PASS = 150         # Hz: below it, wind and handling, filtered out before judging
MOVES = ("goto", "point", "home", "zenith", "jog", "nudge", "directions", "dectest")


def active(now=None):
    """Why recording is on, or None; an expired switch is removed."""
    try:
        found = json.loads(SWITCH.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if (now or time.time()) < found.get("until", 0):
        return found.get("why") or "diagnosis"
    SWITCH.unlink(missing_ok=True)
    return None


def device():
    """The ALSA device to record from: [movesound] device, else the default."""
    try:
        return config.hardware().get("movesound", {}).get("device") or "default"
    except Exception:       # noqa: BLE001 - a broken settings file never stops a move
        return "default"


class Listening:
    """One move being recorded: start() before the order, finish() after."""

    def __init__(self, command, axes):
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.name = f"{stamp}-{command}"
        self.command, self.axes_before = command, axes
        self.wav = FOLDER / f"{self.name}.wav"
        self.began = time.time()
        self.process = subprocess.Popen(
            ["arecord", "-q", "-D", device(), "-f", "S16_LE", "-r", str(RATE), "-c", "1", str(self.wav)],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(BEFORE)          # the background, before anything turns
        self.ordered = time.time()

    def finish(self, axes, outcome):
        """Stop recording, judge it, keep the small copy. Never raises."""
        try:
            time.sleep(1.0)         # the motor's last sounds and the settling
            self.process.send_signal(signal.SIGINT)
            self.process.wait(timeout=5)
            summary = analyse(self.wav, ordered_at=self.ordered - self.began)
            summary.update({"command": self.command, "outcome": outcome,
                            "ordered": datetime.fromtimestamp(self.ordered).isoformat(timespec="seconds"),
                            "axes_before": self.axes_before, "axes_after": axes})
            place(summary)
            kept = squeeze(self.wav)
            summary["sound"] = kept.name if kept else None
            records.write(FOLDER / f"{self.name}.json", summary)
            trim()
            loud = summary["events"]
            print(f"movesound: {len(loud)} loud moment{'s' if len(loud) != 1 else ''} in this move"
                  + (": " + ", ".join(f"{e['t']:.1f} s ({e['ratio']:.1f}x"
                                      + (f", Dec {e['dec_axis']:.1f}°" if e.get("dec_axis") is not None else "")
                                      + ")" for e in loud[:5]) if loud else "") + f"; kept as {self.name}",
                  file=sys.stderr)
        except Exception as error:      # noqa: BLE001 - listening never spoils a move
            print(f"movesound: this move was not kept ({error})", file=sys.stderr)
        finally:
            self.wav.unlink(missing_ok=True)


def start(command, axes):
    """A Listening for this command when recording is on, else None. Never raises."""
    if command not in MOVES or not active():
        return None
    if not shutil.which("arecord"):
        print("movesound: on, but arecord is not installed: not recording", file=sys.stderr)
        return None
    try:
        FOLDER.mkdir(parents=True, exist_ok=True)
        return Listening(command, axes)
    except Exception as error:          # noqa: BLE001
        print(f"movesound: could not start recording ({error})", file=sys.stderr)
        return None


def read_sound(path):
    """Samples as floats in -1..1 at RATE, from a WAV or (through ffmpeg) anything else."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1",
                          "-ar", str(RATE), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(float) / 32768.0


def analyse(path, ordered_at=BEFORE):
    """The summary of one recording: background, loudness, loud moments."""
    from scipy.signal import butter, sosfiltfilt
    # Wind on the microphone, footsteps and handling are mostly below HIGH_PASS
    # Hz (3 December 2026: 92-99% of the loud moments' energy was under 300 Hz,
    # peaking at 20-100 Hz); the motor's whine and a gear's crunch are above it.
    a = sosfiltfilt(butter(4, HIGH_PASS, "highpass", fs=RATE, output="sos"), read_sound(path))
    hop = int(RATE * STEP)
    frames = [a[i:i + hop] for i in range(0, len(a) - hop + 1, hop)]
    rms = np.array([np.sqrt(np.mean(f ** 2)) + 1e-9 for f in frames])
    quiet = rms[:max(1, int(ordered_at / STEP))]
    background = float(np.median(quiet)) if len(quiet) else float(np.median(rms))
    events = []
    for i, f in enumerate(frames):
        ratio = rms[i] / background
        if ratio < LOUD:
            continue
        spectrum = np.abs(np.fft.rfft(f * np.hanning(len(f)))) ** 2
        freqs = np.fft.rfftfreq(len(f), 1 / RATE)
        total = spectrum.sum() + 1e-12
        band = lambda lo, hi: float(spectrum[(freqs >= lo) & (freqs < hi)].sum() / total)
        centred = f - f.mean()
        kurt = float(np.mean(centred ** 4) / (np.mean(centred ** 2) ** 2 + 1e-18))
        t = i * STEP - ordered_at
        if events and t - events[-1]["t_end"] <= STEP + 1e-6:      # one moment, however long
            e = events[-1]
            e["t_end"], e["ratio"] = t, max(e["ratio"], round(float(ratio), 1))
            e["crest"] = max(e["crest"], round(float(np.abs(f).max() / rms[i]), 1))
            e["kurtosis"] = max(e["kurtosis"], round(kurt, 1))
            continue
        events.append({"t": round(t, 2), "t_end": round(t, 2), "ratio": round(float(ratio), 1),
                       "crest": round(float(np.abs(f).max() / rms[i]), 1), "kurtosis": round(kurt, 1),
                       "low": round(band(0, 300), 2), "mid": round(band(300, 2000), 2),
                       "high": round(band(2000, RATE / 2), 2),
                       "peak_hz": round(float(freqs[int(np.argmax(spectrum[1:])) + 1]))})
    for e in events:
        e["kind"] = "sharp" if e["crest"] >= 6 or e["kurtosis"] >= 8 else "steady"
    return {"seconds": round(len(a) / RATE, 1), "background_rms": round(background, 5),
            "loudness": [round(float(r / background), 2) for r in rms],
            "step_s": STEP, "ordered_at_s": round(ordered_at, 2), "events": events}


def place(summary):
    """Each loud moment's axis angles, straight between the start's and the end's."""
    before, after = summary.get("axes_before"), summary.get("axes_after")
    length = summary["seconds"] - summary["ordered_at_s"]
    if not (before and after) or length <= 0:
        return
    for e in summary["events"]:
        share = min(max(e["t"] / length, 0.0), 1.0)
        e["ra_axis"] = round(before[0] + share * (after[0] - before[0]), 1)
        e["dec_axis"] = round(before[1] + share * (after[1] - before[1]), 1)


def squeeze(wav):
    """The small copy (Opus) beside the summary, or None when ffmpeg cannot."""
    out = wav.with_suffix(".opus")
    done = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-c:a", "libopus", "-b:a", "24k",
                           str(out)], capture_output=True)
    return out if done.returncode == 0 and out.exists() else None


def trim():
    """The oldest sounds go first until the folder is under MAX_MB."""
    sounds = sorted(FOLDER.glob("*.opus"))
    size = sum(p.stat().st_size for p in sounds)
    while sounds and size > MAX_MB * 1e6:
        gone = sounds.pop(0)
        size -= gone.stat().st_size
        gone.unlink(missing_ok=True)


def report(n=10):
    """The last n moves' summaries, newest last, as text lines."""
    lines = []
    for path in sorted(FOLDER.glob("*.json"))[-n:]:
        if path == SWITCH:
            continue
        s = json.loads(path.read_text(encoding="utf-8"))
        loud = s.get("events", [])
        lines.append(f"{s.get('ordered', path.stem)}  {s.get('command')}  {s.get('outcome')}  "
                     f"{len(loud)} loud" + ("" if s.get("sound") else "  (sound not kept)"))
        for e in loud:
            where = f"  Dec {e['dec_axis']:.1f}° RA {e['ra_axis']:.1f}°" if "dec_axis" in e else ""
            lines.append(f"    {e['t']:5.1f}-{e['t_end']:.1f} s  {e['ratio']:4.1f}x  {e['kind']} "
                         f"(crest {e['crest']}, kurtosis {e['kurtosis']}; low {e['low']:.0%} mid {e['mid']:.0%} "
                         f"high {e['high']:.0%}, peak {e['peak_hz']} Hz){where}")
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["on", "off", "status", "report", "analyse"])
    ap.add_argument("what", nargs="?", help="with report: how many moves (10); with analyse: the file")
    ap.add_argument("--days", type=float, default=DAYS, help=f"with on: for how long (default {DAYS:g})")
    ap.add_argument("--why", default="diagnosis", help="with on: what is being found")
    ap.add_argument("--ordered-at", type=float, default=BEFORE,
                    help="with analyse: seconds into the file the move was ordered (the background is before it)")
    args = ap.parse_args()
    if args.action == "on":
        FOLDER.mkdir(parents=True, exist_ok=True)
        until = time.time() + args.days * 86400
        records.write(SWITCH, {"until": until, "why": args.why, "set": time.time()})
        print(f"Recording every mount move until {datetime.fromtimestamp(until):%d %b %H:%M} ({args.why}); "
              f"./movesound.py off ends it sooner.")
    elif args.action == "off":
        SWITCH.unlink(missing_ok=True)
        print("Not recording mount moves.")
    elif args.action == "status":
        why = active()
        sounds = list(FOLDER.glob("*.opus"))
        moves = [p for p in FOLDER.glob("*.json") if p != SWITCH]
        print(f"{'On: ' + why if why else 'Off'}. {len(moves)} moves summarised, {len(sounds)} sounds kept, "
              f"{sum(p.stat().st_size for p in sounds) / 1e6:.1f} MB of {MAX_MB} MB.")
    elif args.action == "report":
        print("\n".join(report(int(args.what or 10))) or "No moves recorded yet.")
    elif args.action == "analyse":
        if not args.what:
            ap.error("analyse needs a file")
        summary = analyse(args.what, ordered_at=args.ordered_at)
        print(json.dumps(summary["events"], indent=1))
        print(f"{len(summary['events'])} loud moments in {summary['seconds']} s; background "
              f"{summary['background_rms']}", file=sys.stderr)


if __name__ == "__main__":
    main()
