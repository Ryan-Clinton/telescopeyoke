#!/usr/bin/env python3
"""Room on the laptop's disk: finished raw files moved to the storage disk.

    ./ty storage                 free space here and on the storage disk
    ./ty storage --tidy          move finished Moon videos and old raw frames there now
    ./ty storage --tidy --dry-run   what would be moved
    ./ty storage --processed     the same, a session never stacked after three days, unless
                                 the camera or mount is in use
    ./ty storage --processed --install   do that every hour (a systemd user timer)

Raw frames are already Rice-compressed by shoot.py, which is lossless: about
15 MB of a 40 MB frame, and gzip on top saves nothing (21 November 2026).

A Moon video is 0.3 to 12 GB and is finished once its picture is stacked.
Moved, it keeps its path here as a link, so nothing that reads it changes.
The storage disk is [storage] archive in config.toml; with none set,
nothing is moved. 2 November 2026: a 12 GB video filled the laptop's disk
at 06:12 and the Moon time-lapse stopped at its third picture; the same
had been moved by hand on 30 October.

A night's raw frames (light-*.fits, 16 MB each) are moved once nothing
has been written in their session for SESSION_SETTLED_S; the stacked
picture and the session's records stay here. 2 November 2026: a five-hour
transit at 4 s needs about 50 GB, with 15 GB free and 115 GB of old
frames on the laptop.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import config
from planning.disk import LOW, archive, finished_frames, finished_videos, free, tidy, words  # noqa: F401

def processed(say=print):
    """Stacked sessions moved to the storage disk, when it is there and
    nothing is using the camera or mount. An unmounted disk is left alone:
    making its folder would put the archive on the laptop."""
    import keeper
    import schedule
    import backup
    backup.overdue()
    store = archive()
    if not store or not store.exists():
        say(f"storage disk {store or '(none set)'} is not there: nothing moved")
        return 0
    if schedule.busy() or keeper.SOCKET.exists():     # the keeper holds the camera from setup to the night's end
        say("the camera or mount is in use: nothing moved")
        return 0
    return tidy(store, say=say, stacked=True)


def install(say=print):
    """processed() every hour, as a systemd user timer."""
    place = Path.home() / ".config" / "systemd" / "user"
    place.mkdir(parents=True, exist_ok=True)
    (place / "ty-archive.service").write_text(
        "[Unit]\nDescription=TelescopeYoke: stacked sessions' raw frames to the storage disk\n\n"
        f"[Service]\nType=oneshot\nWorkingDirectory={config.ROOT}\n"
        f"ExecStart={sys.executable} {config.SRC / 'jobs.py'} bg archive-frames --wait --kind routine -- "
        f"{sys.executable} {config.SRC / 'storage.py'} --processed\nNice=15\nIOSchedulingClass=idle\n",
        encoding="utf-8")
    (place / "ty-archive.timer").write_text(
        "[Unit]\nDescription=TelescopeYoke: archive stacked sessions every hour\n\n"
        "[Timer]\nOnBootSec=15min\nOnUnitActiveSec=1h\n\n[Install]\nWantedBy=timers.target\n",
        encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "ty-archive.timer"], check=True)
    say("Stacked sessions are archived every hour. Stop it: systemctl --user disable --now ty-archive.timer")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tidy", action="store_true", help="move finished Moon videos and old raw frames to the storage disk")
    ap.add_argument("--dry-run", action="store_true", help="say what would be moved")
    ap.add_argument("--processed", action="store_true",
                    help="move sessions already stacked, unless the camera or mount is in use")
    ap.add_argument("--install", action="store_true", help="with --processed: do it every hour (a systemd user timer)")
    args = ap.parse_args(argv)
    if args.processed and args.install:
        return install()
    if args.processed and not args.dry_run:
        return processed()
    store = archive()
    print(f"laptop: {free() / 1e9:.0f} GB free"
          + (f"; storage disk {store}: {free(store) / 1e9:.0f} GB free" if store else "; no storage disk set"))
    if args.tidy or args.processed:
        tidy(store, dry_run=args.dry_run, stacked=args.processed)


if __name__ == "__main__":
    main()
