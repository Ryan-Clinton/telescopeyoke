"""The backup to another computer, with the SSH host played by a local folder: a copy is committed only
once every file matches, an interrupted one is finished next time, a different one already there is never
replaced, nothing here is ever removed, and the inventory can be remade from the manifests."""
import json
import os
import subprocess
import time

import pytest

import backup
import config

REAL = subprocess.run


def local_host(monkeypatch, root):
    def run(args, **kw):
        args = list(args)
        if args[:3] == ["ssh", "-o", "BatchMode=yes"]:
            args = ["bash", "-c", args[4]]
        elif args[0] == "rsync":
            args = [a.replace("desktop:", "") for a in args]
        return REAL(args, **kw)
    monkeypatch.setattr(backup.subprocess, "run", run)
    monkeypatch.setattr(config, "load", lambda: {"backup": {"host": "desktop", "path": str(root)}})


@pytest.fixture
def setup(monkeypatch, tmp_path):
    import activity
    import notify

    class Job:
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def step(self, *a): pass
    monkeypatch.setattr(activity, "job", lambda *a, **k: Job())
    monkeypatch.setattr(notify, "send", lambda *a, **k: None)
    data, root = tmp_path / "laptop", tmp_path / "archive"
    root.mkdir()
    monkeypatch.setattr(config, "DATA", data)
    s = data / "frames" / "Tabby" / "20261220-180800"
    s.mkdir(parents=True)
    for i in range(3):
        (s / f"light-{i:04d}.fits").write_bytes(os.urandom(1000))
    (s / "session.json").write_text("{}")
    old = time.time() - 3 * 3600
    for f in [*s.iterdir(), s]:
        os.utime(f, (old, old))
    local_host(monkeypatch, root)
    return s, root


def test_a_session_is_copied_checked_and_committed_and_the_original_stays(setup):
    s, root = setup
    assert backup.archive_all(say=lambda x: None)
    final = root / "observations/Tabby/20261220-180800"
    assert (final / "MANIFEST.sha256").exists() and (final / "session.json").exists()
    assert len(list(s.iterdir())) == 4                          # nothing removed here
    line = json.loads((root / "inventory.jsonl").read_text().splitlines()[0])
    assert line["programme"] and line["files"] == 4
    assert backup.archive_all(say=lambda x: None)               # a second run: nothing to do, nothing changed
    assert len((root / "inventory.jsonl").read_text().splitlines()) == 1


def test_a_copy_that_does_not_match_is_never_committed(setup, monkeypatch):
    s, root = setup
    real_rsync = backup.subprocess.run

    def corrupt(args, **kw):
        done = real_rsync(args, **kw)
        if list(args)[0] == "rsync":
            (root / ".staging/observations/Tabby/20261220-180800/light-0001.fits").write_bytes(b"bad")
        return done
    monkeypatch.setattr(backup.subprocess, "run", corrupt)
    assert not backup.archive_all(say=lambda x: None)
    assert not (root / "observations/Tabby/20261220-180800").exists()
    assert not (root / "inventory.jsonl").exists() and len(list(s.iterdir())) == 4


def test_an_interrupted_copy_is_finished_next_time(setup):
    s, root = setup
    stage = root / ".staging/observations/Tabby/20261220-180800"
    stage.mkdir(parents=True)
    (stage / "light-0000.fits").write_bytes(b"half")            # what an interrupted rsync leaves
    assert backup.archive_all(say=lambda x: None)
    assert (root / "observations/Tabby/20261220-180800/MANIFEST.sha256").exists() and not stage.exists()


def test_something_different_already_there_is_never_replaced(setup):
    s, root = setup
    final = root / "observations/Tabby/20261220-180800"
    final.mkdir(parents=True)
    (final / "MANIFEST.sha256").write_text("other\n")
    assert not backup.archive_all(say=lambda x: None)
    assert (final / "MANIFEST.sha256").read_text() == "other\n"


def test_the_archive_disk_gone_loses_nothing(setup, monkeypatch):
    s, root = setup
    monkeypatch.setattr(config, "load", lambda: {"backup": {"host": "desktop", "path": "/nonexistent/disk"}})
    assert not backup.archive_all(say=lambda x: None)
    assert len(list(s.iterdir())) == 4


def test_verify_finds_damage_and_the_inventory_can_be_remade(setup):
    s, root = setup
    backup.archive_all(say=lambda x: None)
    (root / "inventory.jsonl").unlink()
    assert backup.rebuild(say=lambda x: None)
    assert backup.inventory("desktop", str(root))["observations/Tabby/20261220-180800"]["files"] == 4
    assert backup.verify(say=lambda x: None)
    (root / "observations/Tabby/20261220-180800/light-0002.fits").write_bytes(b"rot")
    assert not backup.verify(say=lambda x: None)
