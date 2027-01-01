"""The lock a killed PHD2 leaves (phd2.forget_dead)."""
import os
import subprocess
import time

import phd2


def test_a_lock_whose_number_another_program_has_goes(tmp_path):
    lock = tmp_path / "phd2.9"
    lock.write_text(str(os.getpid()))
    phd2.forget_dead(lock)
    assert not lock.exists()
    phd2.forget_dead(lock)          # none there: nothing to do


def test_a_running_phd2_keeps_its_lock(tmp_path):
    (tmp_path / "phd2").symlink_to("/usr/bin/sleep")
    running = subprocess.Popen([str(tmp_path / "phd2"), "20"])
    try:
        time.sleep(0.2)
        lock = tmp_path / "phd2.1"
        lock.write_text(str(running.pid))
        phd2.forget_dead(lock)
        assert lock.exists()
    finally:
        running.kill()
        running.wait()
