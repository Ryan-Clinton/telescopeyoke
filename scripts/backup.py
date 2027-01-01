#!/usr/bin/env python3
"""A second copy of every observing session on another computer's disk, checked and recorded.

    ./ty backup                 archive all that is new: sessions, the calibration library, and the rest (below)
    ./ty backup --install       do that every day too (a systemd user timer), not only at a night's end
    ./ty backup status          what is archived, and what is not yet
    ./ty backup verify [N]      check the N archived sessions verified longest ago against their manifests
    ./ty backup rebuild         remake the inventory from the manifests on the archive disk

docs/storage.md is the design. Where: config.toml's [backup] host (an SSH host, "desktop") and path
(the archive folder on it). The frames themselves may be on this computer's storage disk (storage.py
moves them there and leaves links): the copy follows the links, so it is of the frames. Nothing here deletes anything on this computer, and nothing already
committed on the archive is overwritten.

A session is copied into `.staging/` on the archive with rsync, checked file by file against a SHA-256
manifest made here before the copy, and only then moved (one rename, on the same disk) to
`observations/TARGET/SESSION/`, with the manifest beside it as `MANIFEST.sha256`. A copy that is
interrupted stays in staging and is finished by the next run; one that fails its check is never
moved. A session already there with a different manifest is refused and said, never replaced.
The inventory (`inventory.jsonl` on the archive) can be remade from the manifests at any time.

The calibration library (`calibration/`) is kept the same way as dated snapshots, a new one only when
any master has changed, so every master a session was measured with stays.

The rest (`rest()`: Moon and planet stacks but not their raw videos, single frames, target stacks, finished pictures, the skyline,
the other camera's calibration, the gear camera's film, the records in cache/, and every other
large file the hourly mover takes) goes file by file into `library/`, new and changed
ones only, each checked by SHA-256 on the archive and listed in `library.jsonl`. A file that changed has
its former copy kept in `library-versions/DATE/` for VERSIONS_DAYS. A file gone from here stays there.
"""
import argparse
import fnmatch
import hashlib
import os
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

import config

QUIET_S = 2 * 3600            # a session untouched this long is closed (no run still writing to it)
VERSIONS_DAYS = 90            # how long the former copy of a changed file is kept
BATCH = 2e9                   # copied and checked this much at a time, so an interrupted run keeps what it did
ROOM = 100e9                  # the archive disk is never filled past this
OVERDUE_S = 3 * 86400         # the phone is told when nothing has been archived without fault for this long
PROGRAMMES = ("ssy-", "Tabby", "M31", "M33")   # programme data: SignalSearch, Tabby's Star, the nova fields


def where():
    a = config.load().get("backup", {})
    if not a.get("host") or not a.get("path"):
        raise SystemExit("no [backup] host and path in config.toml")
    return a["host"], a["path"].rstrip("/")


def sh(host, command, check=True, timeout=None):
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", host, command], capture_output=True, text=True, timeout=timeout)
    if check and done.returncode:
        raise RuntimeError(f"{host}: {command.split()[0]} failed: {(done.stderr or done.stdout).strip()[-300:]}")
    return done


def manifest(folder):
    """Each file under FOLDER (links followed, as rsync -L copies them): path, size, SHA-256."""
    rows = []
    for f in sorted(p for p in folder.rglob("*") if p.is_file()):
        h = hashlib.sha256()
        with open(f, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        rows.append((f.relative_to(folder).as_posix(), f.stat().st_size, h.hexdigest()))
    return rows


def as_text(rows):
    return "".join(f"{h}  {p}\n" for p, _, h in rows)


def sessions(now=None):
    """Closed sessions on this computer: frames/TARGET/SESSION, nothing in it changed for QUIET_S."""
    now = now or time.time()
    out = []
    for s in sorted((config.DATA / "frames").glob("*/2*")):
        if not s.is_dir() or s.parent.name.startswith("."):
            continue
        newest = max((f.stat().st_mtime for f in s.rglob("*")), default=s.stat().st_mtime)
        if now - newest >= QUIET_S:
            out.append(s)
    return out


# What is in the files, and nothing about them: a Windows disk that WSL mounted without an owner refuses dates, groups and modes, and
# rsync then leaves the file out (30 December 2026 to 1 January 2027). The index keeps each date. -c: never taken as there by date and size.
COPY = ["rsync", "-rL", "-c"]
TOOK = (0, 23)      # 23: some file or some permission refused, which rsync does not tell apart; the SHA-256 check after each copy does


def store(folder, dest, host, root, say=print):
    """FOLDER copied to ROOT/DEST through staging, checked, then committed. Returns its inventory line,
    or None when it was already there, identical."""
    rows = manifest(folder)
    text = as_text(rows)
    final, stage = f"{root}/{dest}", f"{root}/.staging/{dest}"
    there = sh(host, f"cat {shlex.quote(final)}/MANIFEST.sha256 2>/dev/null", check=False).stdout
    if there:
        if there == text:
            return None
        raise RuntimeError(f"{dest}: already archived with different contents; left as it is, for a look")
    sh(host, f"mkdir -p {shlex.quote(stage)}")
    done = subprocess.run([*COPY, "--partial", f"{folder}/", f"{host}:{stage}/"])
    if done.returncode not in TOOK:
        raise RuntimeError(f"{dest}: the copy failed (rsync exit {done.returncode}); the original is untouched")
    if manifest(folder) != rows:
        raise RuntimeError(f"{dest}: changed while it was being copied; tried again next time")
    subprocess.run(["ssh", "-o", "BatchMode=yes", host, f"cat > {shlex.quote(stage)}/MANIFEST.sha256"],
                   input=text, text=True, check=True)
    count = sh(host, f"cd {shlex.quote(stage)} && find . -type f ! -name MANIFEST.sha256 | wc -l").stdout.strip()
    checked = sh(host, f"cd {shlex.quote(stage)} && sha256sum --quiet -c MANIFEST.sha256", check=False)
    if checked.returncode or int(count) != len(rows):
        raise RuntimeError(f"{dest}: the archive's copy does not match ({checked.stdout.strip()[-200:]} "
                           f"{count} files for {len(rows)}); left in staging, not committed")
    sh(host, f"mkdir -p {shlex.quote(str(Path(final).parent))} && mv -T {shlex.quote(stage)} {shlex.quote(final)}")
    line = {"path": dest, "files": len(rows), "bytes": sum(r[1] for r in rows), "archived": time.time(),
            "verified": time.time(), "programme": any(n in dest for n in PROGRAMMES)}
    add_line(host, root, line)
    say(f"{dest}: archived and checked, {len(rows)} files, {line['bytes'] / 1e9:.1f} GB")
    return line


def rest(now=None):
    """What is worth keeping outside the sessions and calibration/: {path in the library: file here}.
    Not raw videos (.ser, gigabytes each): their stacks and pictures are kept, the video stays on this computer only."""
    from planning.disk import BULKY, BULKY_S, archive, movable, tracked
    now, data, out = now or time.time(), config.DATA, {}
    keep = archive()

    def take(base, top, wanted=lambda rel: True):
        for folder, dirs, names in os.walk(base / top):
            rel = Path(folder).relative_to(base)
            dirs[:] = [d for d in dirs if not d.startswith(".") and not d.endswith("venv") and d != "__pycache__"
                       and not (rel.parts[:1] == ("frames",) and len(rel.parts) == 2 and d.startswith("2"))]
            for n in names:
                f = Path(folder) / n
                name = (rel / n).as_posix()
                if n.startswith(".") or n.endswith((".lock", ".partial", ".ts", ".m3u8", ".key", ".ser")):
                    continue
                try:
                    if wanted(name) and now - f.stat().st_mtime >= QUIET_S:
                        out.setdefault(name, f)
                except OSError:
                    pass                    # a link to a disk that is not there, or gone as it was read
    # A target's sessions are archived whole by store(): os.walk leaves them (frames/TARGET/2...), as above.
    for top in ("frames", "web", "horizon", "183m", "gearcam"):
        take(data, top)
    # Everything else the mover takes, a kind nobody has thought of yet included: no large file has one copy only.
    ours = tracked(data)
    for top in sorted(d.name for d in data.iterdir() if d.is_dir() and not d.name.startswith(".")) if data.exists() else ():
        take(data, top, lambda n: movable(n) and n not in ours and (data / n).stat().st_size >= BULKY
             and now - (data / n).stat().st_mtime >= BULKY_S)
    take(data, "cache", lambda n: fnmatch.fnmatch(n, "*.json*") and n.count("/") == 1 or n.startswith("cache/dec-lash/"))
    if keep and keep.exists():
        take(keep, "frames/lucky")          # moved there whole, with no links left here
    return out


def library_index(host, root):
    text = sh(host, f"cat {shlex.quote(root)}/library.jsonl 2>/dev/null", check=False).stdout
    out = {}
    for row in text.splitlines():
        try:
            line = json.loads(row)
        except ValueError:
            continue
        out[line["path"]] = {**out.get(line["path"], {}), **line}
    return out


def library_todo(files, index):
    out = []
    for name, f in sorted(files.items()):
        try:
            st = f.stat()
        except OSError:
            continue
        had = index.get(name, {})
        if (had.get("size"), had.get("mtime")) != (st.st_size, int(st.st_mtime)) or had.get("failed", 0) > had["verified"]:
            out.append((name, f, st))
    return out


def sums(host, root, hashes):
    """The names in {name: sha256} whose copy in the library does not match."""
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", host, f"cd {shlex.quote(root)}/library && sha256sum --quiet -c -"],
                          input="".join(f"{h}  {n}\n" for n, h in hashes.items()), capture_output=True, text=True)
    if not done.returncode:
        return []
    bad = [n for n in hashes if f"{n}: FAILED" in done.stdout]
    return bad or list(hashes)              # it did not run at all: nothing is taken as checked


def add_rows(host, root, rows):
    subprocess.run(["ssh", "-o", "BatchMode=yes", host, f"cat >> {shlex.quote(root)}/library.jsonl"],
                   input="".join(json.dumps(x) + "\n" for x in rows), text=True, check=True)


def library(host, root, say=print, step=lambda words: None):
    """New and changed files of rest() copied to ROOT/library and checked there. Returns what went wrong."""
    from planning.disk import digest
    todo = library_todo(rest(), library_index(host, root))
    size, room = sum(t[2].st_size for t in todo), int(sh(host, f"df -B1 --output=avail {shlex.quote(root)} | tail -1").stdout)
    if room - size < ROOM:
        return [f"the archive disk has {room / 1e9:.0f} GB free and {size / 1e9:.0f} GB waits: nothing more copied"]
    batches, now, wrong, sent = [[]], 0, [], 0
    for t in todo:
        if now and now + t[2].st_size > BATCH:
            batches.append([])
            now = 0
        batches[-1].append(t)
        now += t[2].st_size
    old = f"{root}/library-versions/{time.strftime('%Y%m%d')}"
    sh(host, f"mkdir -p {shlex.quote(root)}/library")
    for batch in filter(None, batches):
        step(f"the rest: {sent / 1e9:.1f} of {size / 1e9:.1f} GB")
        hashes = {name: digest(f) for name, f, _ in batch}
        by_base = {}
        for name, f, _ in batch:
            by_base.setdefault(str(f)[:-len(name)], []).append(name)
        for base, names in by_base.items():     # a copy damaged on the archive has its old date and size: COPY's -c
            done = subprocess.run([*COPY, "--partial", "--backup", f"--backup-dir={old}", "--files-from=-",
                                   base, f"{host}:{root}/library/"], input="\n".join(names) + "\n", text=True)
            if done.returncode not in TOOK:
                wrong.append(f"the library: the copy failed (rsync exit {done.returncode}); the originals are untouched")
        bad = set(sums(host, root, hashes))
        for name, f, st in batch:           # changed while it was copied: not a fault, tried again next time
            if name in bad and (not f.exists() or f.stat().st_mtime != st.st_mtime):
                bad.discard(name)
                hashes.pop(name)
        add_rows(host, root, [{"path": n, "size": st.st_size, "mtime": int(st.st_mtime), "sha256": hashes[n],
                               "verified": time.time()} for n, _, st in batch if n in hashes and n not in bad])
        wrong += [f"library/{n}: the archive's copy does not match" for n in sorted(bad)]
        sent += sum(t[2].st_size for t in batch)
    versions = shlex.quote(f"{root}/library-versions")
    sh(host, f"[ ! -d {versions} ] || find {versions} -mindepth 1 -maxdepth 1 -type d -name '20[0-9][0-9][0-9][0-9][0-9][0-9]' "
             f"! -newermt '{VERSIONS_DAYS} days ago' -exec rm -r {{}} +")
    say(f"the rest: {len(todo)} new or changed files, {size / 1e9:.1f} GB" + (f"; {len(wrong)} FAILED" if wrong else ", checked"))
    return wrong


def verify_library(share=30, say=print):
    """A thirtieth of the library's bytes, those checked longest ago, read again: all of it about monthly."""
    host, root = where()
    rows = sorted((r for r in library_index(host, root).values() if r.get("sha256")), key=lambda r: r["verified"])
    left, pick = sum(r["size"] for r in rows) / share, {}
    for row in rows:
        if left <= 0:
            break
        pick[row["path"]] = row["sha256"]
        left -= row["size"]
    if not pick:
        return True
    bad = set(sums(host, root, pick))
    add_rows(host, root, [{"path": n, "failed" if n in bad else "verified": time.time()} for n in pick])
    say(f"checked {len(pick)} library files: {len(bad)} failed")
    if bad:
        import notify
        notify.send(f"The backup: {len(bad)} archived files no longer match and are copied again next time: {min(bad)}")
    return not bad


def state():
    f = config.DATA / "cache" / "backup-state.json"
    try:
        return f, json.loads(f.read_text())
    except (OSError, ValueError):
        return f, {}


def overdue(now=None):
    """The phone told, once a day, when no backup has finished without fault for OVERDUE_S. Asked by the hourly
    mover (storage.py), so it is said even when the backup's own timer has stopped."""
    import notify
    import records
    now = now or time.time()
    f, had = state()
    if not config.load().get("backup", {}).get("host") or now - had.get("ok", now) < OVERDUE_S or now - had.get("said", 0) < 86400:
        return False
    notify.send(f"The telescope data has not been fully archived for {(now - had['ok']) / 86400:.0f} days. "
                f"Is the desktop on? {had.get('problem', '')}".strip())
    records.write(f, {**had, "said": now})
    return True


def run(say=print, daily=False):
    """Everything new archived, and some of the old checked again. One at a time."""
    import fcntl
    import records
    if daily:
        import keeper
        import schedule
        if schedule.busy() or keeper.SOCKET.exists():
            say("the camera or mount is in use: the night's end archives instead")
            return True
    f, had = state()
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f.with_suffix(".lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            say("another backup is running")
            return True
        host, root = where()
        # Off, or the disk not there: an unread inventory must not pass for an empty archive.
        try:
            there = sh(host, f"test -d {shlex.quote(root)}/observations", check=False, timeout=45).returncode == 0
        except subprocess.TimeoutExpired:       # it took the connection and said nothing (28 December 2026)
            there = False
        ok = there and archive_all(say, check=True)
        if not there:
            say(f"{host}: the archive is not there")
        f, had = state()
        records.write(f, {**had, "ok": time.time(), "problem": ""} if ok else
                      {"ok": time.time(), **had, "problem": "some of it failed, the job's log says what." if there else f"{host} did not answer."})
    return ok


def install(say=print):
    """run() every day, as a systemd user timer; one missed while the laptop was off is made up at its next start."""
    place = Path.home() / ".config" / "systemd" / "user"
    place.mkdir(parents=True, exist_ok=True)
    (place / "ty-backup.service").write_text(
        "[Unit]\nDescription=TelescopeYoke: all new telescope data to the backup disk\n\n"
        f"[Service]\nType=oneshot\nWorkingDirectory={config.ROOT}\n"
        f"ExecStart={sys.executable} {config.SRC / 'jobs.py'} bg backup-daily --wait --kind routine -- "
        f"{sys.executable} {config.SRC / 'backup.py'} --daily\nNice=15\nIOSchedulingClass=idle\n", encoding="utf-8")
    (place / "ty-backup.timer").write_text(
        "[Unit]\nDescription=TelescopeYoke: archive the telescope data every day\n\n"
        "[Timer]\nOnCalendar=*-*-* 12:15\nPersistent=true\n\n[Install]\nWantedBy=timers.target\n", encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "ty-backup.timer"], check=True)
    say("Archived every day at 12:15. Stop it: systemctl --user disable --now ty-backup.timer")
    return True


def add_line(host, root, line):
    subprocess.run(["ssh", "-o", "BatchMode=yes", host, f"cat >> {shlex.quote(root)}/inventory.jsonl"],
                   input=json.dumps(line) + "\n", text=True, check=True)


def inventory(host, root):
    text = sh(host, f"cat {shlex.quote(root)}/inventory.jsonl 2>/dev/null", check=False).stdout
    out = {}
    for row in text.splitlines():
        try:
            r = json.loads(row)
        except ValueError:
            continue
        out[r["path"]] = {**out.get(r["path"], {}), **r}
    return out


def archive_all(say=print, now=None, check=False):
    """Everything new archived; with `check`, some of the old read again after it, in the same job, so that half
    an hour of checksums reads as work and not as a job that hangs (27 December 2026)."""
    import activity
    host, root = where()
    done = inventory(host, root)
    todo = [s for s in sessions(now) if f"observations/{s.parent.name}/{s.name}" not in done]
    failed = []
    with activity.job("backup", steps=[f"{s.parent.name}/{s.name}" for s in todo] + ["calibration", "the rest"]
                      + (["checking old copies"] if check else [])) as job:
        for k, s in enumerate(todo):
            job.step(k, f"{s.parent.name}/{s.name} ({k + 1} of {len(todo)})")
            try:
                store(s, f"observations/{s.parent.name}/{s.name}", host, root, say)
            except (RuntimeError, OSError, subprocess.SubprocessError) as problem:
                failed.append(str(problem))
                say(str(problem))
        job.step(len(todo), "calibration")
        try:
            calibration(host, root, done, say)
        except (RuntimeError, OSError, subprocess.SubprocessError) as problem:
            failed.append(str(problem))
            say(str(problem))
        job.step(len(todo) + 1, "the rest")
        try:
            wrong = library(host, root, say, lambda words: job.step(len(todo) + 1, words))
        except (RuntimeError, OSError, ValueError, subprocess.SubprocessError) as problem:
            wrong = [str(problem)]
        failed += wrong
        for w in wrong[:20]:
            say(w)
        sound = True
        if check:
            def note(words):
                job.step(len(todo) + 2, words)
            note("checking old copies")
            sound = all([verify(10, say, note), verify_library(say=say)])
    if failed:
        import notify
        notify.send(f"The backup: {len(failed)} could not be archived (the originals are untouched): {failed[0]}")
    return not failed and sound


def calibration(host, root, done, say=print):
    """The calibration library as a snapshot named by its contents: a new one only when anything changed."""
    lib = config.DATA / "calibration"
    if not lib.is_dir():
        return None
    digest = hashlib.sha256(as_text(manifest(lib)).encode()).hexdigest()[:12]
    dest = f"calibration/{time.strftime('%Y%m%d')}-{digest}"
    if any(p.startswith("calibration/") and p.endswith(digest) for p in done):
        return None
    return store(lib, dest, host, root, say)


def verify(n=20, say=print, note=lambda words: None):
    """The N archived folders verified longest ago, checked again against their manifests."""
    host, root = where()
    rows = sorted(inventory(host, root).values(), key=lambda r: r.get("verified", 0))[:n]
    bad = []
    for k, r in enumerate(rows, 1):
        note(f"checking old copy {k} of {len(rows)}: {r['path']}")
        ok = sh(host, f"cd {shlex.quote(root + '/' + r['path'])} && sha256sum --quiet -c MANIFEST.sha256",
                check=False).returncode == 0
        add_line(host, root, {"path": r["path"], "verified": time.time()} if ok
                 else {"path": r["path"], "failed": time.time()})
        if not ok:
            bad.append(r["path"])
    say(f"checked {len(rows)}: {len(bad)} failed" + (f" ({', '.join(bad[:3])})" if bad else ""))
    if bad:
        import notify
        notify.send(f"The backup: {len(bad)} archived folders no longer match their manifests: {bad[0]}")
    return not bad


def rebuild(say=print):
    """The inventory remade from the manifests: the manifests are the record, the inventory an index."""
    host, root = where()
    listing = sh(host, f"cd {shlex.quote(root)} && for m in observations/*/*/MANIFEST.sha256 "
                       f"calibration/*/MANIFEST.sha256; do [ -f \"$m\" ] && echo \"$(dirname $m) "
                       f"$(wc -l < $m) $(stat -c %Y $m)\"; done", check=False).stdout
    lines = []
    for row in listing.splitlines():
        path, files, when = row.rsplit(" ", 2)
        lines.append({"path": path, "files": int(files), "archived": float(when),
                      "programme": any(n in path for n in PROGRAMMES)})
    subprocess.run(["ssh", "-o", "BatchMode=yes", host,
                    f"cat > {shlex.quote(root)}/inventory.jsonl.new && mv {shlex.quote(root)}/inventory.jsonl.new "
                    f"{shlex.quote(root)}/inventory.jsonl"],
                   input="".join(json.dumps(x) + "\n" for x in lines), text=True, check=True)
    say(f"inventory remade: {len(lines)} folders")
    return True


def status(say=print):
    host, root = where()
    done = inventory(host, root)
    local = sessions()
    missing = [s for s in local if f"observations/{s.parent.name}/{s.name}" not in done]
    failed = [p for p, r in done.items() if r.get("failed", 0) > r.get("verified", 0)]
    say(f"archived: {sum(p.startswith('observations/') for p in done)} sessions; "
        f"not yet: {len(missing)} of {len(local)} closed here; failing their check: {len(failed)}")
    index, files = library_index(host, root), rest()
    todo = library_todo(files, index)
    say(f"the rest: {len(index)} files, {sum(r.get('size', 0) for r in index.values()) / 1e9:.1f} GB; not yet: "
        f"{len(todo)} files, {sum(t[2].st_size for t in todo) / 1e9:.1f} GB")
    ok = state()[1].get("ok")
    say("last full run without a fault: " + (time.strftime("%d %b %H:%M", time.localtime(ok)) if ok else "none yet"))
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", nargs="?", default="run", choices=["run", "status", "verify", "rebuild"])
    ap.add_argument("n", nargs="?", type=int, default=20, help="verify: how many folders")
    ap.add_argument("--daily", action="store_true", help="run: unless the camera or mount is in use")
    ap.add_argument("--install", action="store_true", help="run it every day (a systemd user timer)")
    args = ap.parse_args(argv)
    if args.install:
        return 0 if install() else 1
    ok = {"run": lambda: run(daily=args.daily), "status": status, "rebuild": rebuild,
          "verify": lambda: verify(args.n)}[args.action]()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
