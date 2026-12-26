"""Room on the disk: how much there is, and finished raw files moved to the storage disk.

storage.py is the command, and says why.
"""
import os
import shutil
import time
from pathlib import Path

import config

LOW = 20e9          # bytes free below which a schedule step is warned of, and tidying starts
SETTLED_S = 600     # a video untouched this long is not being written
SESSION_SETTLED_S = 12 * 3600   # a session with nothing written this long is finished
LOOSE_S = 7 * 86400             # a frame taken on its own is moved after this long
UNSTACKED_S = 3 * 86400         # and one never stacked is moved after this long all the same (25 December 2026:
                                # 28 of them had stayed on the laptop's full disk for good)


def archive(settings=None):
    """The storage disk's folder for this data, or None when none is set."""
    if settings is None:
        settings = config.load() if config.FILE.exists() and not config.DEMO else config.example()
    folder = (settings.get("storage") or {}).get("archive")
    return Path(folder).expanduser() if folder else None


def free(path=None):
    """Bytes free on the disk holding `path` (the data folder by default)."""
    path = Path(path or config.DATA)
    while not path.exists():
        path = path.parent
    return shutil.disk_usage(path).free


def digest(path):
    """The file's SHA-256, read in pieces."""
    import hashlib
    sha = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            sha.update(block)
    return sha.hexdigest()


def move(path, store, data=None):
    """Move one file to the same place under `store`, leaving a link where
    it was. Returns the new path, or None if it was already moved."""
    path, data = Path(path), Path(data or config.DATA)
    if path.is_symlink() or not path.is_file():
        return None
    target = Path(store).expanduser().resolve() / path.resolve().relative_to(data.resolve())   # absolute: the link works from anywhere
    target.parent.mkdir(parents=True, exist_ok=True)
    # Copied whole under another name and checked, renamed into place, the
    # link made beside the original and swapped in for it: at every moment
    # the frame is at its own path, the original or the link to a whole copy.
    partial = target.with_name(f".{target.name}.partial")
    shutil.copy2(str(path), str(partial))
    with open(partial, "rb") as written:
        os.fsync(written.fileno())          # on the disk before the original goes
    if digest(partial) != digest(path):
        partial.unlink(missing_ok=True)
        raise OSError(f"the copy of {path.name} on the storage disk does not match it; the original stays")
    partial.replace(target)
    link = path.with_name(f".{path.name}.link")
    link.unlink(missing_ok=True)
    link.symlink_to(target)
    link.replace(path)              # the original's name now the link; its data on the storage disk
    return target


def finished_videos(data=None, now=None):
    """Moon videos with their picture made and no longer being written."""
    lucky = Path(data or config.DATA) / "frames" / "lucky"
    now = time.time() if now is None else now
    out = []
    for video in sorted(lucky.glob("*.ser")):
        if video.is_symlink() or now - video.stat().st_mtime < SETTLED_S:
            continue
        if any(lucky.glob(video.stem + ".best*.fits")):
            out.append(video)
    return out


def finished_frames(data=None, now=None, stacked=False):
    """Raw frames of sessions nothing has been written in for
    SESSION_SETTLED_S, as {session folder: [light frames]}; with `stacked`,
    one without its stacked picture waits UNSTACKED_S."""
    frames = Path(data or config.DATA) / "frames"
    now = time.time() if now is None else now
    out = {}
    for session in sorted(p for p in frames.glob("*/*") if p.is_dir() and p.parent.name != "lucky"):
        lights = [f for f in sorted(session.glob("light-*.fits")) if not f.is_symlink()]
        if not lights:
            continue
        settled = UNSTACKED_S if stacked and not (session / "final.fits").exists() else SESSION_SETTLED_S
        newest = max(f.stat().st_mtime for f in session.iterdir() if not f.is_symlink())
        if now - newest >= settled:
            out[session] = lights
    return out


def single_frames(data=None, now=None):
    """Frames taken on their own (frames/*.fits: tests, focus, looks), once LOOSE_S old."""
    now = time.time() if now is None else now
    return [f for f in sorted((Path(data or config.DATA) / "frames").glob("*.fits"))
            if not f.is_symlink() and now - f.stat().st_mtime >= LOOSE_S]


def tidy(store=None, data=None, say=print, dry_run=False, now=None, stacked=False):
    """Every finished Moon video and old session's raw frames moved to the
    storage disk (with `stacked`, those without their picture after three days).
    Returns bytes moved. One tidy at a time: the hourly timer and a schedule
    step could otherwise copy the same file at once."""
    store = archive() if store is None else store
    if not store:
        say("no storage disk set ([storage] archive in config.toml): nothing moved")
        return 0
    if not Path(store).exists() and not dry_run:
        Path(store).mkdir(parents=True, exist_ok=True)
    lock_path = Path(data or config.DATA) / "cache" / "storage-tidy.lock"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    with open(lock_path, "w") as lock:
        import fcntl        # here, as it is Unix's: the rest of this works anywhere
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            say("another tidy is running: nothing moved by this one")
            return 0
        return _tidy(store, data, say, dry_run, now, stacked)


def _tidy(store, data, say, dry_run, now, stacked):
    """tidy()'s moves, with its lock held."""
    moved = 0
    for video in finished_videos(data, now):
        size = video.stat().st_size
        if not dry_run:
            move(video, store, data)
        moved += size
        say(f"{'would move' if dry_run else 'moved'} {video.name} ({size / 1e9:.1f} GB)")
    single = single_frames(data, now)
    if single:
        size = sum(f.stat().st_size for f in single)
        if not dry_run:
            for f in single:
                move(f, store, data)
        moved += size
        say(f"{'would move' if dry_run else 'moved'} {len(single)} single frames ({size / 1e9:.1f} GB)")
    for session, lights in finished_frames(data, now, stacked).items():
        size = sum(f.stat().st_size for f in lights)
        if not dry_run:
            for f in lights:
                move(f, store, data)
        moved += size
        say(f"{'would move' if dry_run else 'moved'} {session.parent.name}/{session.name}: "
            f"{len(lights)} frames ({size / 1e9:.1f} GB)")
    return moved


def words(data=None, low=LOW):
    """A warning when the data disk is low, else None."""
    room = free(data)
    if room >= low:
        return None
    return f"only {room / 1e9:.0f} GB free on the laptop's disk: a Moon video can take 12 GB"
