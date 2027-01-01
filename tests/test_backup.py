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
    monkeypatch.setattr(backup, "ROOM", 0)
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


@pytest.mark.parametrize("left_out", [False, True])
def test_a_disk_that_refuses_something_is_judged_by_what_is_in_the_files(setup, monkeypatch, left_out):
    """rsync's 23 is a refused permission or a refused file (30 December 2026 to 1 January 2027): all there counts, one missing does not."""
    s, root = setup
    film = config.DATA / "frames/lucky/Moon a.fits"
    film.parent.mkdir(parents=True)
    film.write_bytes(b"video")
    os.utime(film, (time.time() - 7200,) * 2)
    copy = backup.subprocess.run

    def refused(args, **kw):
        done = copy(args, **kw)
        if list(args)[0] == "rsync":
            if left_out:
                for f in [*root.rglob("light-0001.fits"), *root.rglob("Moon a.fits")]:
                    f.unlink()
            done.returncode = 23
        return done
    monkeypatch.setattr(backup.subprocess, "run", refused)
    assert backup.archive_all(say=lambda x: None) is not left_out
    assert (root / "observations/Tabby/20261220-180800").exists() is not left_out
    assert (root / "library/frames/lucky/Moon a.fits").exists() is not left_out
    assert len(list(s.iterdir())) == 4 and film.exists()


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


def test_the_rest_is_copied_once_checked_and_a_changed_file_keeps_its_former_copy(setup):
    s, root = setup
    data, old = config.DATA, time.time() - 3 * 3600

    def put(name, text):
        f = data / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
        os.utime(f, (old, old))
        return f
    put("frames/lucky/Moon a.fits", "video")
    put("frames/lucky/Moon a.ser", "a raw video is not copied")
    put("frames/Tabby/combined/final.fits", "stack")
    put("cache/camera.key", "secret")
    put("cache/focus.json", "{}")
    put("web/now.jpg", "new").touch()                           # still being written
    names = set(backup.rest())
    assert names == {"frames/lucky/Moon a.fits", "frames/Tabby/combined/final.fits", "cache/focus.json"}
    assert backup.archive_all(say=lambda x: None)
    assert (root / "library/frames/lucky/Moon a.fits").read_text() == "video"
    assert backup.library_todo(backup.rest(), backup.library_index("desktop", str(root))) == []
    put("frames/Tabby/combined/final.fits", "a newer stack")
    assert backup.archive_all(say=lambda x: None)
    assert (root / "library/frames/Tabby/combined/final.fits").read_text() == "a newer stack"
    assert [f.read_text() for f in (root / "library-versions").rglob("final.fits")] == ["stack"]
    rotten = root / "library/frames/lucky/Moon a.fits"
    kept = rotten.stat().st_mtime
    rotten.write_text("rot!!")
    os.utime(rotten, (kept, kept))
    assert not backup.verify_library(share=1, say=lambda x: None)
    assert backup.library("desktop", str(root), say=lambda x: None) == []           # damage found is put right
    assert (root / "library/frames/lucky/Moon a.fits").read_text() == "video"


def test_an_archive_that_does_not_answer_is_not_taken_for_an_empty_one(setup, monkeypatch):
    said = []
    import notify
    monkeypatch.setattr(notify, "send", said.append)
    monkeypatch.setattr(backup, "archive_all", lambda *a: pytest.fail("tried"))
    assert not backup.run(say=lambda x: None)                   # no observations/ there
    assert not said
    assert "ok" not in backup.state()[1] and backup.state()[1]["problem"]      # a first run that failed is no good copy
