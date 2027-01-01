#!/usr/bin/env python3
"""Room on the laptop's disk: finished raw files moved to the storage disk.

    ./ty storage                 free space here and on the storage disk
    ./ty storage --tidy          move finished Moon videos and old raw frames there now
    ./ty storage --tidy --dry-run   what would be moved
    ./ty storage --processed     the same, a session never stacked after three days, and every other
                                 large data file (stacks, film, working files) three days old, unless
                                 the camera or mount is in use
    ./ty storage --ready         is the storage ready for a night: room, both disks, the desktop's copy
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

NIGHT = 50e9            # free here before a night: a five-hour transit at 4 s takes about this
STORE_LEAST = 100e9     # free on the storage disk
COPY_S = 30 * 3600      # the desktop's copy, made daily at 12:15, is late after this
RETRY_S = 24 * 3600     # and the hourly mover makes it itself from here on
MOVER_S = 24 * 3600     # the mover, hourly but never while the kit is in use, has stopped after this
BEFORE_SUNSET_S = 3 * 3600


def state():
    import records
    return config.DATA / "cache" / "storage-state.json", records.read(config.DATA / "cache" / "storage-state.json", {}) or {}


def ready(now=None, room=None, store=None, backed=None, had=None):
    """What stands between the storage and a night, as (urgent, words); empty when it is ready. The outcome is
    judged, not whether the jobs ran: the arguments are for tests."""
    import time

    import backup
    now, out = now or time.time(), []
    room = free() if room is None else room
    store = archive() if store is None else store
    if room < NIGHT:
        out.append((room < LOW, f"the laptop has {room / 1e9:.0f} GB free: a five-hour transit at 4 s needs {NIGHT / 1e9:.0f}, an hour of 30 s pictures about 5"))
    if store and not Path(store).exists():          # none set is not one that has gone: everything is kept on this computer
        out.append((True, "the storage disk is not there"))
    elif store and free(store) < STORE_LEAST:
        out.append((False, f"the storage disk has {free(store) / 1e9:.0f} GB free"))
    backed = backup.state()[1] if backed is None else backed
    if backed and now - backed.get("ok", 0) > COPY_S or backed.get("problem"):        # never run: no second computer set up
        out.append((False, "the desktop's copy is not up to date" + (f": {backed['problem']}" if backed.get("problem") else "")))
    had = state()[1] if had is None else had
    if had and now - had.get("ran", 0) > MOVER_S:
        out.append((False, f"the hourly mover last finished {(now - had['ran']) / 3600:.0f} h ago"))
    return out


def tell(problems, now, sunset, had, send):
    """The phone told what the machines could not put right themselves: once a day, in the hours before sunset, or
    at once when the laptop is nearly full. Returns when it was last said."""
    due = 0 <= sunset - now <= BEFORE_SUNSET_S or any(urgent for urgent, _ in problems)
    if not problems or not due or now - had.get("said", 0) < 20 * 3600:
        return had.get("said", 0)
    return now if send("Storage is not ready for tonight, after trying: " + "; ".join(w for _, w in problems)) else had.get("said", 0)


def processed(say=print):
    """Everything finished moved to the storage disk, when nothing is using the camera or mount; the desktop's
    copy made if today's did not happen; then the outcome judged. An unmounted disk is left alone:
    making its folder would put the archive on the laptop."""
    import time
    from datetime import date

    import backup
    import keeper
    import notify
    import presence
    import records
    import schedule
    store = archive()
    moved, there = 0, bool(store and store.exists())
    if not there:
        say(f"storage disk {store or '(none set)'} is not there: nothing moved")
    elif schedule.busy() or keeper.SOCKET.exists():     # the keeper holds the camera from setup to the night's end
        say("the camera or mount is in use: nothing moved")
        return 0
    else:
        moved = tidy(store, say=say, stacked=True)
    backed = backup.state()[1]
    if config.load().get("backup", {}).get("host") and (backed.get("problem") or time.time() - backed.get("ok", 0) > RETRY_S):
        say("the desktop's copy is late: making it now")
        try:
            backup.run(say, daily=True)
        except Exception as problem:        # noqa: BLE001 - said below as not up to date, and tried again next hour
            say(f"the copy failed: {problem}")
    where, had = state()
    now = time.time()
    had = {**had, "ran": now} if there else had
    problems = ready(now, had=had)
    had["said"] = tell(problems, now, presence.sunset_for(date.today()), had, notify.send)
    had["problems"] = [w for _, w in problems]
    records.write(where, had)
    say("ready for a night" if not problems else "NOT ready for a night: " + "; ".join(had["problems"]))
    return moved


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
    ap.add_argument("--ready", action="store_true", help="whether the storage is ready for a night")
    args = ap.parse_args(argv)
    if args.ready:
        problems = ready()
        print("\n".join("NOT " + w for _, w in problems) or "Storage is ready for a night.")
        return 1 if problems else 0
    if args.processed and args.install:
        install()
        return 0
    if args.processed and not args.dry_run:
        processed()
        return 0
    store = archive()
    print(f"laptop: {free() / 1e9:.0f} GB free"
          + (f"; storage disk {store}: {free(store) / 1e9:.0f} GB free" if store else "; no storage disk set"))
    if args.tidy or args.processed:
        tidy(store, dry_run=args.dry_run, stacked=args.processed)


if __name__ == "__main__":
    sys.exit(main() or 0)
