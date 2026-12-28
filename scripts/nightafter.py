#!/usr/bin/env python3
"""What follows a night, queued by its end and not by anyone remembering it.

    ./ty nightafter                 what the last night's end queued, and what is still owed
    ./ty nightafter --dry-run       what it would queue now
    ./ty nightafter diary DATE      whether that evening's diary entry is live (ends well only when it is)

The owner, 27 December 2026: "the night end should be as automatic as the
night start routine". That night was called off at 02:34 and its stacks, its
sweep, its scores and its diary entry were all left undone, as they were
steps in a page an agent had to remember.

follow() is called by schedule.py's end() and by its guard every 10 minutes
once a night is recorded as ended, whoever recorded it: it queues only what
that night has not had yet, so calling it again is harmless.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

import config
import records

DONE = config.DATA / "cache" / "night-after.json"   # {evening: {"stacks": {session: job}, "sessions": [...], ...}}
FEWEST = 3              # frames a session needs to be worth a stack
KEEP = 30               # evenings remembered


def evening(now=None):
    """The date a night began on: until noon it is still the day before's."""
    return datetime.fromtimestamp((now or time.time()) - 12 * 3600).strftime("%Y-%m-%d")


def sessions(now=None, hours=16):
    """The night's session folders with frames in them, oldest first."""
    now = now or time.time()
    out = []
    for d in sorted((config.DATA / "frames").glob("*/2*"), key=lambda p: p.name):
        try:
            begun = datetime.strptime(d.name[:15], "%Y%m%d-%H%M%S").timestamp()
        except ValueError:
            continue
        if 0 <= now - begun <= hours * 3600 and sum(1 for _ in d.glob("light-*.fits")) >= FEWEST:
            out.append(d)
    return out


def stacked(session):
    """Whether it has its stack: its own, or one it was put in with others."""
    if (session / "restack.json").exists():
        return True
    for record in session.parent.glob("combined*/restack.json"):
        try:
            kept = json.loads(record.read_text(encoding="utf-8")).get("kept") or []
        except (OSError, ValueError):
            continue
        if any(str(k).startswith(session.name + "/") for k in kept):
            return True
    return False


def live():
    """The jobs queued or going now, whoever's."""
    import jobs
    return [j for j in jobs.look_all() if j["phase"] in jobs.LIVE]


def diary():
    """config.toml's [diary]: the folder of entries and the address of one, or {}."""
    kept = config.load().get("diary") or {}
    return kept if kept.get("entries") and kept.get("page") else {}


def diary_notes(date):
    """Whether running notes were kept that evening: a night without a frame has its entry too."""
    kept = diary()
    return bool(kept.get("notes")) and (Path(kept["notes"]).expanduser() / f"{date}.md").exists()


def posted(date, fetch=None):
    """The address of that evening's diary entry once it is live, or None."""
    def get(url):
        # Named: a site behind Cloudflare answers Python's own name with 403.
        asked = urllib.request.Request(url, headers={"User-Agent": "telescopeyoke"})
        with urllib.request.urlopen(asked, timeout=20) as answer:
            return answer.status == 200
    kept = diary()
    # Named by its night, or by the day after with the night in its header (`night = 2026-12-27`).
    said = re.compile(rf"^night\s*[=:]\s*[\"']?{re.escape(date)}\b", re.M)
    for f in sorted(Path(kept["entries"]).expanduser().glob("*.md")) if kept else []:
        if not f.name.startswith(f"{date}-") and not said.search(f.read_text(encoding="utf-8")[:4000]):
            continue
        url = kept["page"].replace("{name}", f.stem)
        try:
            if (fetch or get)(url):
                return url
        except OSError:
            continue
    return None


def close_diaries(say=print, fetch=None):
    """Each diary entry owed that has gone live since is owed no longer."""
    import jobs
    for o in jobs.owed():
        if o["name"].startswith("diary-") and not o["going"]:
            url = posted(o["name"].removeprefix("diary-"), fetch)
            if url:
                jobs.drop_owed(o["name"], f"live at {url}")
                say(f"{o['name']}: live at {url}")


def follow(say=print, launch=None, now=None, dry_run=False):
    """Queue what the night just ended has not had yet, one after another:
    the pictures, a stack of each session, the search of what was stacked,
    then the word that the diary can be written; the cloud scores and the
    backup beside them. Returns the names queued. One that cannot be queued
    is said, and tried again at the guard's next look."""
    import jobs
    if config.DEMO:
        return []
    launch = launch or jobs.launch
    now = now or time.time()
    date, found, going, cfg = evening(now), sessions(now), live(), config.load()
    host = cfg.get("pictures", {}).get("host")
    names = []

    def queue(name, script, *words, after=(), why=""):
        if dry_run:
            names.append(name)
            return name
        try:
            job = launch(name, [sys.executable, str(config.SRC / script), *words], after=list(after), why=why,
                         cwd=config.ROOT)
        except (Exception, SystemExit) as problem:      # noqa: BLE001 - one that will not start never stops the rest
            say(f"{name} was NOT queued: {problem}")
            return None
        names.append(name)
        return job

    def plan(all_):
        for old in sorted(all_)[:-KEEP]:
            del all_[old]
        had = all_.setdefault(date, {"stacks": {}, "sessions": []})
        folders = [str(s.relative_to(config.DATA)) for s in found]
        fresh = [f for f in folders if f not in had["sessions"]]
        # Behind the dawn flats, and behind what an earlier look queued.
        last = [f"{j['id']}:ended" for j in going
                if j["name"].startswith(("dawn-flats", "night-stack", "night-pictures", "restack"))]
        if found and not had.get("scores"):
            had["scores"] = queue("night-scores", "clouds.py", "--scores", "1", "--keep",
                                  why="the night's cloud forecasts against what was seen")
        if fresh and cfg.get("backup", {}).get("host"):
            queue("night-backup", "backup.py", why="the night's frames to the backup disk")
        if fresh and host:
            job = queue("night-pictures", "picture.py", "--tonight", "--on", host, after=last,
                        why="the night's pictures, made on " + host)
            last = [f"{job}:ended"] if job else last
        new_stacks = False
        for session, folder in zip(found, folders):
            in_hand = any(session.name in " ".join(map(str, j.get("command") or [])) for j in going)
            if folder in had["stacks"] or in_hand or stacked(session):
                continue
            job = queue(f"night-stack-{session.parent.name}", "nightafter.py", "stack", str(session), after=last,
                        why=f"the stack of {folder}")
            if job:
                had["stacks"][folder] = job
                last, new_stacks = [f"{job}:ended"], True
        if fresh or new_stacks:
            job = queue("night-sweep", "patrol.py", "--sweep", after=last, why="the night's fields searched")
            if job:
                last, had["sessions"] = [f"{job}:ended"], folders
        if diary() and (found or diary_notes(date)) and not had.get("diary") and not posted(date):
            job = queue("night-diary-ready", "nightafter.py", "ready", date, after=last,
                        why="the diary entry can be written")
            if job and not dry_run:
                try:
                    jobs.owe(f"diary-{date}", [sys.executable, str(config.SRC / "nightafter.py"), "diary", date],
                             "the night's diary entry: written from the running notes, with the stacks' results, and posted")
                except SystemExit:
                    pass                            # owed already
                had["diary"] = True
    if dry_run:
        plan(records.read(DONE, {}) or {})
    else:
        records.change(DONE, plan, empty={})
        try:
            close_diaries(say)
        except (Exception, SystemExit) as problem:      # noqa: BLE001
            say(f"the diary owed could not be looked at: {problem}")
    if names:
        say(f"after the night{' (dry run, nothing queued)' if dry_run else ', queued'}: " + ", ".join(names))
    return names


def stack(session):
    """restack.py on the other computer; here when that one cannot be
    reached. In this process's place, so its job is this one."""
    host = config.load().get("pictures", {}).get("host")
    command = [sys.executable, str(config.SRC / "restack.py"), str(session)]
    if host:
        try:
            reached = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", host, "true"],
                                     timeout=60, capture_output=True).returncode == 0
        except (OSError, subprocess.SubprocessError):
            reached = False
        if reached:
            command += ["--on", host]
        else:
            print(f"{host} cannot be reached: stacked here instead", flush=True)
    os.execv(command[0], command)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", nargs="?", choices=("show", "diary", "stack", "ready"), default="show")
    ap.add_argument("what", nargs="?", help="a date (diary, ready) or a session folder (stack)")
    ap.add_argument("--dry-run", action="store_true", help="what would be queued now; queues nothing")
    args = ap.parse_args(argv)
    if args.action != "show" and not args.what:
        ap.error(f"{args.action} needs a date or a session")
    if args.action == "stack":
        stack(args.what)
    elif args.action == "ready":
        print(f"The night's stacks and search have ended: look at them, write the {args.what} diary entry and post it. "
              f"diary-{args.what} stays owed until its page is live.")
    elif args.action == "diary":
        url = posted(args.what)
        print(url or f"no diary entry for {args.what} is live")
        return 0 if url else 1
    elif args.dry_run:
        if not follow(dry_run=True):
            print("nothing left to queue")
    else:
        import jobs
        kept = records.read(DONE, {}) or {}
        date = max(kept, default=None)
        if not date:
            print("no night's end has queued anything yet")
            return 0
        print(f"The night of {date}:")
        for folder, job in kept[date]["stacks"].items():
            print(f"  {folder}: {jobs.look(job)['phase']}")
        for o in jobs.owed():
            print(f"  owed: {o['name']} ({o['state']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
