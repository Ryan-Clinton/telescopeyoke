"""A program with a pool of workers, stopped by hand: its workers go with it."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
PROGRAM = """
import os, sys, time
sys.path.insert(0, {scripts!r})
import stacking
if __name__ == "__main__":
    with stacking.worker_pool(2) as pool:
        print(*{{pool.submit(os.getpid).result() for _ in range(4)}}, flush=True)
        time.sleep(60)
"""


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX signals")
@pytest.mark.parametrize("how", (signal.SIGTERM, signal.SIGKILL))
def test_workers_end_with_the_program_that_made_them(tmp_path, how):
    script = tmp_path / "pool.py"
    script.write_text(PROGRAM.format(scripts=str(SCRIPTS)))
    program = subprocess.Popen([sys.executable, script], stdout=subprocess.PIPE, text=True)
    workers = [int(word) for word in program.stdout.readline().split()]
    assert workers and all(os.path.exists(f"/proc/{w}") for w in workers)
    program.send_signal(how)
    assert program.wait(5) == -how
    until = time.time() + 5
    while time.time() < until and any(os.path.exists(f"/proc/{w}") for w in workers):
        time.sleep(0.05)
    assert not [w for w in workers if os.path.exists(f"/proc/{w}")]
    assert program.stdout.read() == ""          # and nobody holds its log open
