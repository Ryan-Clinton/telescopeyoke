"""A whole imaging run on the pretend telescope: centred, frames taken,
processed, saved and stacked. 20 December 2026: a name reused in shoot.image
ended every run at its first frame, and no test ran one."""
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_a_run_takes_processes_and_keeps_its_frames(tmp_path):
    # The tests' sky (conftest.SKY_START: M27 56° up), whatever the hour.
    from conftest import SKY_START
    env = {**os.environ, "TY_DEMO": "1", "TY_DEMO_FAST": "1", "TY_DATA": str(tmp_path), "TY_SKY_TIME": str(SKY_START)}
    done = subprocess.run([sys.executable, str(ROOT / "scripts" / "shoot.py"), "M27", "--frames", "4", "--no-live"],
                          cwd=ROOT, env=env, capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, (done.stdout + done.stderr)[-2000:]
    assert "4 captured, 4 accepted" in done.stdout, done.stdout[-2000:]
    late = time.monotonic() + 60            # stacked by a job of its own, once the telescope is free
    while not (made := list((tmp_path / "frames").rglob("final.fits"))) and time.monotonic() < late:
        time.sleep(0.5)
    assert made
