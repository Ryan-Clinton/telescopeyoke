#!/usr/bin/env python3
"""The laptop's voice for tests and films: a natural northern English one, a touch slow (the owner chose both, 28 December 2026).

    ./ty voice "Setting home, in three. Two. One."

Piper (github.com/OHF-Voice/piper1-gpl), which works with no internet, in ~/.local/share/telescopeyoke/voice: its own Python (venv/) and the
voice's file (CC BY-SA 4.0). Each phrase is made once and kept in DATA/cache/voice, so that one made beforehand is said at once
(`ready`). Without Piper the desktop's own voice speaks. The focusing aid's quick numbers are host.speak's.

Words that are heard well: whole short sentences; numbers as words after what they are about ("Move up: three point four"); no two words
that run together ("pressing set").
"""
import hashlib
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import config

HOME = Path.home() / ".local/share/telescopeyoke/voice"
MODEL = HOME / "en_GB-northern_english_male-medium.onnx"
PYTHON = HOME / "venv/bin/python"
SLOW = 1.3                      # 1 is the voice's own speed
PAUSE_S = 0.35                  # between sentences
KEPT = config.DATA / "cache" / "voice"

MAKE = """
import sys, wave
from piper import PiperVoice, SynthesisConfig
voice = PiperVoice.load(sys.argv[1])
slow, pause = float(sys.argv[2]), float(sys.argv[3])
for path, words in zip(sys.argv[4::2], sys.argv[5::2]):
    parts = list(voice.synthesize(words, syn_config=SynthesisConfig(length_scale=slow)))
    with wave.open(path, "wb") as f:
        f.setparams((1, 2, parts[0].sample_rate, 0, "NONE", ""))
        for n, part in enumerate(parts):
            f.writeframes((bytes(2 * int(part.sample_rate * pause)) if n else b"") + part.audio_int16_bytes)
"""


def _path(words):
    return KEPT / (hashlib.sha256(f"{MODEL.name} {SLOW} {PAUSE_S} {words}".encode()).hexdigest()[:20] + ".wav")


def ready(phrases):
    """Makes every phrase not made yet; False without Piper."""
    if not (PYTHON.exists() and MODEL.exists()):
        return False
    KEPT.mkdir(parents=True, exist_ok=True)
    missing = [w for w in dict.fromkeys(phrases) if not _path(w).exists()]
    if missing:
        parts = [str(x) for w in missing for x in (_path(w).with_suffix(".part"), w)]
        subprocess.run([str(PYTHON), "-c", MAKE, str(MODEL), str(SLOW), str(PAUSE_S), *parts], check=True, capture_output=True, timeout=300)
        for w in missing:
            _path(w).with_suffix(".part").rename(_path(w))
    return True


def length(words):
    """Seconds a phrase lasts, once made."""
    with wave.open(str(_path(words))) as f:
        return f.getnframes() / f.getframerate()


def file(words):
    if not ready([words]):
        raise SystemExit(f"the voice is not installed in {HOME}")
    return _path(words)


def say(words, volume=1.0):
    """Says it, and comes back when it has been said."""
    if ready([words]) and shutil.which("pw-play"):
        return subprocess.run(["pw-play", f"--volume={volume}", str(_path(words))], timeout=60).returncode == 0
    return subprocess.run(["spd-say", "--wait", words], timeout=60).returncode == 0


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        raise SystemExit(__doc__)
    sys.exit(0 if say(sys.argv[1]) else 1)
