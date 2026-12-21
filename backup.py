#!/usr/bin/env python3
"""A second copy of every observing session on another computer's disk, checked and recorded.

    ./backup.py                 archive every closed session not yet archived, and the calibration library
    ./backup.py status          what is archived, and what is not yet
    ./backup.py verify [N]      check the N archived sessions verified longest ago against their manifests
    ./backup.py rebuild         remake the inventory from the manifests on the archive disk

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
"""
import argparse
import hashlib
import json
import shlex
import subprocess
import sys
import time
from pathlib import Path

import config

QUIET_S = 2 * 3600            # a session untouched this long is closed (no run still writing to it)
PROGRAMMES = ("ssy-", "Tabby", "M31", "M33")   # programme data: SignalSearch, Tabby's Star, the nova fields


def where():
    a = config.load().get("backup", {})
    if not a.get("host") or not a.get("path"):
        raise SystemExit("no [backup] host and path in config.toml")
    return a["host"], a["path"].rstrip("/")


def sh(host, command, check=True):
    done = subprocess.run(["ssh", "-o", "BatchMode=yes", host, command], capture_output=True, text=True)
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
    done = subprocess.run(["rsync", "-a", "-L", "--partial", f"{folder}/", f"{host}:{stage}/"])
    if done.returncode:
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


def archive_all(say=print, now=None):
    import activity
    host, root = where()
    done = inventory(host, root)
    todo = [s for s in sessions(now) if f"observations/{s.parent.name}/{s.name}" not in done]
    failed = []
    with activity.job("backup", steps=[f"{s.parent.name}/{s.name}" for s in todo] + ["calibration"]) as job:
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
    if failed:
        import notify
        notify.send(f"The backup: {len(failed)} could not be archived (the originals are untouched): {failed[0]}")
    return not failed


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


def verify(n=20, say=print):
    """The N archived folders verified longest ago, checked again against their manifests."""
    host, root = where()
    rows = sorted(inventory(host, root).values(), key=lambda r: r.get("verified", 0))[:n]
    bad = []
    for r in rows:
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
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", nargs="?", default="run", choices=["run", "status", "verify", "rebuild"])
    ap.add_argument("n", nargs="?", type=int, default=20, help="verify: how many folders")
    args = ap.parse_args(argv)
    ok = {"run": lambda: archive_all() & verify(10), "status": status, "rebuild": rebuild,
          "verify": lambda: verify(args.n)}[args.action]()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
