#!/usr/bin/env python3
"""Every long job's record, its queue, and the progress report (docs/job-reporting-spec.md).

    ./ty bg NAME [--after JOB[:released|:MILESTONE]] [--needs camera,mount,cpu,gpu]
                 [--kind finite|service|routine] [--why WORDS] [--wait] -- COMMAND ...
                                 start COMMAND as a job, now or once what it waits for is done
    ./ty jobs                    the progress report: what needs the agent, what runs, what waits,
                                 what is queued, the computer, the camera and the mount
    ./ty jobs NAME --tail 20     one job's last lines
    ./ty jobs --watch            one line for each event that needs the agent, nothing else
    ./ty jobs --ack EVENT WORDS  what was done about an event ("all" for every open one)
    ./ty jobs --busy-until 08:00 WORDS   the owner asked for work until then: an idle event when none runs
    ./ty jobs --stop JOB         end a job as a kill would (its own warm-up and tidying run)
    ./ty jobs --left             everything this session still owns or has left behind; exit 0 only when nothing is.
                                 "Tidied up" means this list is empty
    ./ty jobs --clear JOB WHY    a dead entry off the lists ("dead": every one that can never start or whose session ended)
    ./ty jobs --name ITEM OWNER WHY   an item of --left that waits for somebody named, and why

--after JOB alone or JOB:ended, :released or :MILESTONE; --needs takes cpu:N; --quiet MIN
is for long silent steps. Output is never held back. jobs.run_as keeps a job only once it
has run a minute; `activity.job` takes steps, deadlines, milestones and waits.

A job is one run of a command, kept in cache/jobs/ID/: process.json (the
launcher's alone), progress.json and heartbeat (the job's own), events.jsonl
(the job's own), log.txt (what it printed, as it printed it). The reader
decides from those whether it is queued, running, waiting, done, failed,
stalled or vanished. In code: `with activity.job("darktest", steps=[...]) as job:`.

24 November 2026: the colder dark test's log was empty for 30 minutes (its
output held back), and when its darks were done at 03:18 nothing said so
until it exited at 07:28; the Moon video meant to follow never started.
Moves nothing itself: a queued command keeps every protection of its own.
"""
import argparse
from datetime import datetime, timedelta
import atexit
import calendar
import contextlib
import json
import os
import re
import secrets
import signal
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import config
import host
import records

HEARTBEAT_S = 30            # how often a job's heartbeat file is touched
NOT_RESPONDING_S = 180      # a heartbeat this old in a live process: hung (a library call holding it)
QUIET_S = 600               # no output or progress for this long, with no deadline given: stalled
DEADLINE_MARGIN = (1.2, 60)  # a deadline is overrun past deadline x 1.2 + 60 s
QUEUE_EVERY_S = 5           # a queued job looks this often whether it can start
CPU_DEFAULT = 2             # threads a job asking for "cpu" reserves; "cpu:N" asks for N
CPU_SPARE = 2               # of the computer's cores, never reserved: the desktop and its sessions
CPU_STAGGER_S = 45          # between two cpu jobs starting on this computer, so the measure catches up
# What caps a job's threads to what it reserved, unless whoever started it set them already
THREAD_VARS = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS", "RAYON_NUM_THREADS", "POLARS_MAX_THREADS")
KEEP_DAYS = {"routine": 2}  # a finished job's folder is kept this long (30 days otherwise)
LOG_CAP_MB, LOG_CAP_LOW_MB, LOW_DISK_GB = 20, 2, 5
IDLE_AFTER_S = 120          # nothing running for this long, while busy-until stands: idle
REOPEN_S = 1800             # an acked waiting, stall or idle still there this long after: open again,
                            # then after twice as long each time (30, 60, 120 min...)
EXCLUSIVE = ("camera", "mount", "gpu")


def exclusive():
    return EXCLUSIVE
KINDS = ("finite", "service", "routine", "remote")
NEEDS = ("camera", "mount", "cpu", "gpu")
CURRENT = None              # this process's job, once it has one
SCHEMA = 1                  # the shape of the records; readers accept older ones
# The generic core this carries: Ryan-Clinton/common's jobs/jobs.py is its
# authoritative copy for every other project (private); a fix there is
# carried here, and this names the revision (docs/job-reporting-spec.md).
CORE = "2026-11-26.5"


def home():
    return Path(config.DATA) / "cache" / "jobs"


def folder(job_id):
    return home() / job_id


REPEAT_WINDOW_S = 40 * 60


def _same_command(command):
    """What makes two jobs the same command: the script and its first word. A
    schedule step runs inside `schedule.py backstop ... -- COMMAND`, so it is
    the command inside that counts (20 December 2026: two different stars'
    failures refused the second one's last retry, and the schedule stopped)."""
    command = list(command)
    if "backstop" in command[:3] and "--" in command:
        command = command[command.index("--") + 1:]
    return command[:2]


def recent_failures(command, now=None):
    """This machine's jobs of the same command (script and its first word)
    that failed or were stopped within REPEAT_WINDOW_S, newest first."""
    now = now or time.time()
    key = _same_command(command)
    out = []
    if not home().exists():
        return out
    for d in sorted(home().iterdir(), reverse=True):
        try:
            started = calendar.timegm(time.strptime(d.name[:15], "%Y%m%d-%H%M%S"))
        except ValueError:
            continue
        if now - started > REPEAT_WINDOW_S:
            break
        argv = (_read(d / "argv.json", {}) or {}).get("argv") or []
        if _same_command(argv) != key:
            continue
        try:
            j = look(d.name)
            # A job taken off the queue before it ran has not failed.
            if j["phase"] in ("failed", "cancelled", "vanished") and j.get("pid"):
                out.append(d.name.split("-", 2)[2].rsplit("-", 1)[0])
        except Exception:       # noqa: BLE001 - a half-written job folder is not a failure
            continue
    return out


def new_id(name):
    clean = "".join(c if c.isalnum() or c in "-_" else "-" for c in name)[:40] or "job"
    return f"{time.strftime('%Y%m%d-%H%M%S', time.gmtime())}-{clean}-{secrets.token_hex(3)}"


def started_at(pid):
    """The process's start time as the system counts it (Linux's /proc,
    Windows' process times), so a process number given to another process
    since is not taken for this one."""
    if host.WINDOWS:
        try:
            import ctypes
            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, int(pid))     # PROCESS_QUERY_LIMITED_INFORMATION
            if not handle:
                return None
            try:
                times = [ctypes.c_ulonglong() for _ in range(4)]
                if kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times)):
                    return str(times[0].value)
            finally:
                kernel.CloseHandle(handle)
        except Exception:
            return None
        return None
    try:
        return Path(f"/proc/{int(pid)}/stat").read_text().rsplit(")", 1)[1].split()[19]
    except (OSError, ValueError, IndexError):
        return None


def boot_id():
    """This boot of the computer: Linux's boot ID; on Windows the boot time
    to the minute, from how long it has been up."""
    if host.WINDOWS:
        try:
            import ctypes
            up = ctypes.windll.kernel32.GetTickCount64() / 1000
            return f"boot-{int((time.time() - up) // 60)}"
        except Exception:
            return None
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        return None


def running(pid, start=None, boot=None):
    """Whether the process recorded (its number, start time and the boot it
    ran in) is the one running now."""
    if boot and boot_id() and boot != boot_id():
        return False            # recorded before the computer restarted
    if not pid or not host.alive(pid):
        return False
    try:
        if Path(f"/proc/{int(pid)}/stat").read_text().rsplit(")", 1)[1].startswith(" Z"):
            return False        # ended, not yet reaped
    except (OSError, ValueError):
        pass
    return start is None or started_at(pid) in (None, start)


def session():
    """The Claude Code session this process works for (the agent's own
    commands carry it, and their children inherit it), or None: a person at
    a terminal, a timer, the console."""
    return os.environ.get("CLAUDE_CODE_SESSION_ID") or None


def handed(owner, since=0):
    """The session now answering for jobs started by `owner`: a session that
    handed over (`./ty jobs --adopt SESSION`) passes its jobs, events and
    busy-until to the one that took them, followed through any chain. The
    records keep who started them; only who answers changes (TY-AUT-29,
    5 December 2026: a fresh session would not hear the running night's
    events). `since`: when the jobs became `owner`'s; a handover passes on only
    what the session had by then, never what it started or adopted afterwards
    (26 December 2026: two jobs adopted by a session that had handed over its
    others went straight on to the other session)."""
    if owner is None:
        return None
    moves = _read(home() / "handover.json", {}) or {}
    seen = set()
    while owner in moves and owner not in seen and since <= moves[owner].get("when", 0):
        seen.add(owner)
        since, owner = moves[owner].get("when", 0), moves[owner]["to"]
    return owner


def owner_of(j):
    """The session answering for a job now."""
    return handed(j.get("session"), j.get("queued") or j.get("started") or 0)


def adopt(old, sid):
    """This session takes over every job, event and busy-until of `old`."""
    if not sid:
        raise SystemExit("ty jobs --adopt: this session is not known (no CLAUDE_CODE_SESSION_ID)")
    known = {_read(f, {}).get("session") for f in home().glob("*/process.json")} - {None}
    known |= {f.stem.removeprefix("objective-") for f in home().glob("objective-*.json")}   # an operator with no jobs yet
    matches = [k for k in known if k.startswith(old)]
    if len(matches) != 1:
        raise SystemExit(f"ty jobs --adopt: {old!r} names {len(matches)} sessions with jobs; give more of it")
    old = matches[0]
    if handed(old) == sid:
        return old
    import objective                           # the owner's objective goes with the jobs (SUP-03), or nothing does
    theirs = objective.load(home(), old)
    if theirs and objective.load(home(), sid):
        raise SystemExit("ty jobs --adopt: both sessions have an objective open, and one session answers for one: close this "
                         "session's first (./ty jobs --objective-close HOW WHY). Nothing was taken over.")
    records.change(home() / "handover.json",
                   lambda m: m.__setitem__(old, {"to": sid, "when": time.time()}), empty={})
    b = busy(old)
    if b and not busy(sid):
        records.write(busy_file(sid), dict(b, session=sid, adopted_from=old), indent=None)
    busy_file(old).unlink(missing_ok=True)     # the old session is no longer sent back to work
    if theirs:
        records.write(objective.path(home(), sid), dict(theirs, key=objective.key(sid), adopted_from=old, operator=sid))
        objective.path(home(), old).unlink()
    return old


def mine(j, sid, strict=False):
    """Whether a job is this session's to answer for: its own, and (unless
    strict) the house's, which no session started. With no session (a
    person at a terminal) every job is."""
    if sid is None:
        return True
    owner = owner_of(j)
    return owner == sid or (not strict and owner is None)


# ---------------------------------------------------------------- this computer's reservations
# The reservation protocol (version 1), the same in common's jobs.py and
# telescopeyoke's, so every project on a computer, in WSL or native Windows,
# sees what the others hold. The register is a folder: held/JOB.json, one a
# job, written under one lock (a folder made with mkdir, which is atomic on
# Linux, WSL's view of C: and Windows alike, broken when older than
# LOCK_STALE_S). A reservation is alive while its launcher's process is,
# judged by its number, start time and boot on the same system, and by its
# heartbeat (`beat`, every RESERVE_BEAT_S) from the other one: neither system
# can see the other's processes.
REGISTER = 1
RESERVE_BEAT_S = 30
RESERVE_DEAD_S = 120         # a reservation not beaten for this long, from the other system: gone
LOCK_STALE_S = 120


def _system():
    return "windows" if host.WINDOWS else "linux"


def in_wsl():
    """Whether this is WSL: by its variable, or by its kernel where the
    variable is not passed on (a session over ssh to the desktop's WSL got
    a register of its own and 16 cores, 26 November 2026)."""
    if host.WINDOWS:
        return False
    if os.environ.get("WSL_DISTRO_NAME"):
        return True
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def machine():
    """This computer's register, shared by every project on it and, on the
    PC, by WSL and native Windows: JOBS_MACHINE; else, in WSL, the Windows
    user's .local/state/common-jobs (through /mnt/c), so both systems use
    the one; else ~/.local/state/common-jobs."""
    given = os.environ.get("JOBS_MACHINE")
    if given:
        return Path(given)
    if in_wsl():
        windows = _windows_home()
        if windows:
            return windows / ".local" / "state" / "common-jobs"
    state = os.environ.get("XDG_STATE_HOME") or (Path.home() / ".local" / "state")
    return Path(state) / "common-jobs"


def _windows_home():
    """The Windows user's folder as WSL sees it (/mnt/c/Users/NAME), asked
    of Windows once and kept."""
    kept = Path.home() / ".local" / "state" / "common-jobs-windows-home"
    try:
        found = Path(kept.read_text().strip())
        if found.is_dir():
            return found
    except OSError:
        pass
    try:
        win = subprocess.run(["cmd.exe", "/c", "echo %USERPROFILE%"], capture_output=True, text=True,
                             timeout=10, cwd="/mnt/c").stdout.strip()
        unix = subprocess.run(["wslpath", "-u", win], capture_output=True, text=True, timeout=5).stdout.strip()
        if unix and Path(unix).is_dir():
            kept.parent.mkdir(parents=True, exist_ok=True)
            kept.write_text(unix)
            return Path(unix)
    except (OSError, subprocess.SubprocessError):
        pass
    return None


@contextlib.contextmanager
def machine_lock(wait_s=60):
    """The register's lock, the same for WSL and Windows: a folder made with
    mkdir. One left by a process that died is broken after LOCK_STALE_S."""
    lock = machine() / "lock.d"
    lock.parent.mkdir(parents=True, exist_ok=True)
    until = time.time() + wait_s
    while True:
        try:
            os.mkdir(lock)
            break
        except FileExistsError:
            try:
                if time.time() - lock.stat().st_mtime > LOCK_STALE_S:
                    os.rmdir(lock)
                    continue
            except OSError:
                pass
            if time.time() > until:
                raise TimeoutError(f"this computer's job register is locked ({lock})") from None
            time.sleep(0.2)
    try:
        yield
    finally:
        try:
            os.rmdir(lock)
        except OSError:
            pass


def _held_file(job_id):
    return machine() / "held" / f"{job_id}.json"


def reserve(job_id, name, held, pid, cpus=0):
    """This job's exclusive needs, and the threads it runs (cpus), in the
    register, before it starts. Raises OSError when it cannot be kept: the
    job must not start then."""
    if not held and not cpus:
        return
    records.write(_held_file(job_id),
                  {"register": REGISTER, "job": job_id, "name": name, "project": project_name(),
                   "resources": list(held), "cpus": int(cpus or 0), "system": _system(), "host": _hostname(),
                   "pid": pid,
                   "pid_start": started_at(pid), "boot": boot_id(), "session": session(),
                   "at": time.time(), "beat": time.time()}, indent=None)


def _held_change(job_id, how):
    """Change a job's reservation under the register's lock (its launcher
    beats it, the job itself may release part of it)."""
    try:
        with machine_lock():
            f = _held_file(job_id)
            r = _read(f)
            if not r:
                return
            how(r)
            if r.get("resources") or r.get("cpus"):
                records.write(f, r, indent=None)
            else:
                f.unlink()
    except (OSError, TimeoutError):
        pass


def beat_reservation(job_id):
    _held_change(job_id, lambda r: r.update(beat=time.time()))


def release_reservation(job_id, what):
    def let_go(r):
        r.update(resources=[x for x in r.get("resources", []) if x not in what])
        if "cpu" in what:
            r["cpus"] = 0
    _held_change(job_id, let_go)


def _touch(path):
    try:
        path.touch()
    except OSError:
        pass


def _launcher_alive(p, d, now):
    """Whether a job's launcher lives: by its process on the system that
    started it, and from the other system (WSL or native Windows, which
    cannot see each other's processes) by the beat it writes every
    RESERVE_BEAT_S. A record from before records named their system is
    judged by its process, as before."""
    if p.get("system") and p["system"] != _system():
        beat = _mtime(d / "launcher_beat")
        return bool(beat) and now - beat < RESERVE_DEAD_S, True
    return None, False


def unreserve(job_id):
    try:
        with machine_lock():
            _held_file(job_id).unlink()
    except (OSError, TimeoutError):
        pass


def _reservation_alive(r, now):
    if r.get("system") == _system() and r.get("host") == _hostname():
        return running(r.get("pid"), r.get("pid_start"), r.get("boot"))
    return now - (r.get("beat") or 0) < RESERVE_DEAD_S


def machine_holds(now=None):
    """{resource: who} from the register, every project's on this computer
    (WSL's and Windows' alike); a reservation found dead is cleared."""
    now = now or time.time()
    held = {}
    try:
        entries = list((machine() / "held").glob("*.json"))
    except OSError:
        return held
    for f in entries:
        r = _read(f, {}) or {}
        if not _reservation_alive(r, now):
            try:
                f.unlink()
            except OSError:
                pass
            continue
        for resource in r.get("resources") or []:
            held.setdefault(resource, f"{r.get('project')}'s job {r.get('name')} ({r.get('system')})")
    return held


def cpu_threads(needs):
    """The threads a job reserves: N for "cpu:N", CPU_DEFAULT for "cpu", else 0."""
    for n in needs or ():
        word, _, count = str(n).partition(":")
        if word == "cpu":
            return max(1, int(count)) if count.isdigit() else CPU_DEFAULT
    return 0


def machine_cores():
    """The whole computer's logical processors: in WSL, Windows' count (WSL
    may be given fewer, and Windows' jobs run on the rest), asked once and
    kept; elsewhere this system's."""
    if in_wsl():
        kept = Path.home() / ".local" / "state" / "common-jobs-windows-cores"
        try:
            return int(kept.read_text().strip())
        except (OSError, ValueError):
            pass
        try:
            got = subprocess.run(["cmd.exe", "/c", "echo %NUMBER_OF_PROCESSORS%"], capture_output=True, text=True,
                                 timeout=10, cwd="/mnt/c").stdout.strip()
            if got.isdigit():
                kept.parent.mkdir(parents=True, exist_ok=True)
                kept.write_text(got)
                return int(got)
        except (OSError, subprocess.SubprocessError):
            pass
    return os.cpu_count() or 2


def _cpu_ticks():
    """(busy, total) CPU time of this system so far, all cores: /proc/stat
    on Linux (busy is everything but idle and iowait, so processes stuck in
    D state do not count, as they do in the load average), GetSystemTimes
    on Windows (the whole computer, WSL's virtual machine included)."""
    try:
        if host.WINDOWS:
            import ctypes
            from ctypes import wintypes
            idle, kernel, user = wintypes.FILETIME(), wintypes.FILETIME(), wintypes.FILETIME()
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel),
                                                         ctypes.byref(user)):
                return None
            t = [(x.dwHighDateTime << 32) | x.dwLowDateTime for x in (idle, kernel, user)]
            total = t[1] + t[2]             # kernel time includes idle
            return total - t[0], total
        fields = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        idle = fields[3] + (fields[4] if len(fields) > 4 else 0)
        total = sum(fields[:8])
        return total - idle, total
    except (OSError, ValueError, AttributeError, IndexError):
        return None


_CPU_SAMPLE = {}


def busy_cores(fresh=False):
    """This system's cores busy since the last look (a queued job looks every
    QUEUE_EVERY_S), or over a moment now with fresh; None on a first look."""
    now = time.time()
    got = _cpu_ticks()
    if got is None:
        return None
    if fresh:
        time.sleep(0.5)
        again = _cpu_ticks()
        if again is None:
            return None
        before, got = got, again
    else:
        before = _CPU_SAMPLE.get("ticks") if 0.5 < now - _CPU_SAMPLE.get("at", 0) < 120 else None
        _CPU_SAMPLE.update(ticks=got, at=now)
        if before is None:
            return None
    spent = got[1] - before[1]
    return round((got[0] - before[0]) / spent * (os.cpu_count() or 1), 1) if spent > 0 else None


def machine_cpu(now=None):
    """The threads reserved on this computer, every project's in WSL and
    Windows alike: in all, on this system, and by whom; and the budget."""
    now = now or time.time()
    out = {"budget": max(1, machine_cores() - CPU_SPARE), "reserved": 0, "here": 0, "by": []}
    try:
        entries = list((machine() / "held").glob("*.json"))
    except OSError:
        return out
    for f in entries:
        r = _read(f, {}) or {}
        if not r.get("cpus") or not _reservation_alive(r, now):
            continue
        out["reserved"] += r["cpus"]
        if r.get("system") == _system():
            out["here"] += r["cpus"]
        out["by"].append({"project": r.get("project"), "name": r.get("name"), "system": r.get("system"),
                          "cpus": r["cpus"]})
    return out


def cpu_room(n, now=None):
    """Whether a job of n threads may start now: what is reserved on the
    computer and on this system, with n, within their cores, counting the
    busy CPU nothing reserved (work started outside cj) on this system; and
    no other cpu job started on the computer in the last CPU_STAGGER_S. A
    job asking more than there is runs once there is that much free, or the
    whole of it. Returns True, or why not."""
    now = now or time.time()
    last = _mtime(machine() / "cpu_last_start")
    if last and now - last < CPU_STAGGER_S:
        return "another cpu job started under a minute ago"
    c = machine_cpu(now)
    if c["budget"] - c["reserved"] < min(n, c["budget"]):
        return f"{c['reserved']} of the computer's {c['budget']} threads reserved"
    cores = os.cpu_count() or 2
    # On Windows the measure is the whole computer's, so every reservation is
    # in it; in WSL only WSL's own.
    mine = c["reserved"] if host.WINDOWS else c["here"]
    busy = busy_cores()
    if busy is None:
        return "measuring the CPU"
    outside = max(0.0, busy - mine)
    if cores - mine - outside < min(n, max(1, cores - CPU_SPARE)):
        return f"{busy:g} of {cores} cores busy here, {mine} reserved"
    return True


def project_name():
    return "telescopeyoke"


def redact(words):
    try:
        import agentlog
        return agentlog.redact(words)
    except Exception:
        return "(not shown)"


def _read(path, empty=None):
    try:
        return records.read(path, empty)
    except (OSError, ValueError):
        return empty


def _lines(path):
    out = []
    try:
        for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    except OSError:
        pass
    return out


def _mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return None


def _append(path, row):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


# ---------------------------------------------------------------- the job's own side

class Job:
    """One job, from inside the process doing it. Every method is safe to
    call from the main thread; none raises (a record lost is never the
    work's failure)."""

    def __init__(self, name, steps=None, expect_s=None, kind="finite", lazy_s=None):
        launcher = os.environ.get("TY_JOB_ADOPT")
        adopt = launcher and launcher == str(os.getppid()) and os.environ.get("TY_JOB")
        os.environ.pop("TY_JOB_ADOPT", None)
        self.parent = None if adopt else os.environ.get("TY_JOB")
        self.id = adopt or new_id(name)
        self.launched = bool(adopt)
        self.dir = folder(self.id)
        self.name, self.kind = name, kind if kind in KINDS else "finite"
        self.count = len(_lines(self.dir / "events.jsonl"))
        self._lock = threading.Lock()
        now = time.time()
        steps = [str(s) for s in steps] if steps else None
        self.progress = {"name": name, "kind": self.kind if kind != "finite" else None, "steps": steps, "step": None, "of": len(steps) if steps else None,
                         "text": "", "operation": None, "deadline_s": None, "operation_since": None,
                         "waiting": None, "holds": [], "reading": None, "result": None,
                         "last_progress": now, "last_output": now, "started": now,
                         "expect_end": now + expect_s if expect_s else None}
        self._beating = None
        self._ended = False
        # lazy_s: kept only once it has run this long, so a quick look run by
        # hand leaves no record and no event (a launched job is always kept).
        self._shown = not (lazy_s and not adopt)
        self._lazy_s = lazy_s or 0
        self._buffered = []

    # -- starting and ending
    def __enter__(self):
        global CURRENT
        try:
            for stream in (sys.stdout, sys.stderr):
                if hasattr(stream, "reconfigure"):
                    stream.reconfigure(line_buffering=True)
            os.environ["TY_JOB"] = self.id          # what this starts is this job's child
            if self._shown:
                self._show(first=True)
            self._beating = threading.Thread(target=self._heart, daemon=True)
            self._beating.start()
            atexit.register(self._at_exit)
        except Exception:
            pass
        CURRENT = self
        return self

    def __exit__(self, kind, error, tb):
        global CURRENT
        if kind is None or (kind is SystemExit and error.code in (None, 0)):
            self._end(0, self.progress.get("result") or "done")
        elif kind is SystemExit and isinstance(error.code, str):
            self._end(1, f"failed: {error.code}")
        elif kind is KeyboardInterrupt:
            self._end(130, "stopped by hand")
        else:
            last = "".join(traceback.format_exception_only(kind, error)).strip().splitlines()
            self._end(1, f"failed: {last[-1] if last else kind.__name__}")
        CURRENT = None
        return False

    def _at_exit(self):
        self._end(0, self.progress.get("result") or "done")

    def _show(self, first=False):
        """Write the job's record for the first time (at once, or once a
        lazy job has run long enough)."""
        with self._lock:
            self.dir.mkdir(parents=True, exist_ok=True)
            if not self.launched:
                self._process(phase="running", exit_code=None)
            self._shown = True
            for row in self._buffered:
                _append(self.dir / "events.jsonl", row)
            self._buffered = []
        self._save()
        self._beat()

    def _end(self, code, result):
        if self._ended:
            return
        self._ended = True
        if not self._shown:
            return              # a quick run: nothing was kept, nothing to end
        self.progress["result"] = result
        self.progress["waiting"] = None
        self.progress["holds"] = []
        self._save()
        if not self.launched:
            self._process(phase="exited", exit_code=code, ended=time.time())

    def _process(self, **fields):
        # Only a job no launcher started writes its own process record.
        record = _read(self.dir / "process.json", {}) or {}
        if not record:
            record = {"id": self.id, "name": self.name, "kind": self.kind, "own": True,
                      "command": redact(" ".join(sys.argv)), "host": _hostname(), "system": _system(), "pid": os.getpid(),
                      "pid_start": started_at(os.getpid()), "boot": boot_id(), "parent": self.parent,
                      "after": [], "needs": [], "why": None, "queued": None, "started": time.time(),
                      "session": session(), "schema": SCHEMA, "core": CORE}
        record.update(fields)
        try:
            records.write(self.dir / "process.json", record, indent=None)
        except Exception:
            pass

    def _heart(self):
        while not self._ended:
            if not self._shown and time.time() - self.progress["started"] >= self._lazy_s:
                try:
                    self._show()
                except Exception:
                    pass
            self._beat()
            time.sleep(HEARTBEAT_S if self._shown else min(HEARTBEAT_S, max(1, self._lazy_s / 4)))

    def _beat(self):
        if not self._shown:
            return
        try:
            (self.dir / "heartbeat").touch()
        except OSError:
            pass

    def _save(self):
        if not self._shown:
            return
        try:
            with self._lock:
                records.write(self.dir / "progress.json", self.progress, indent=None)
        except Exception:
            pass

    def _event(self, kind, words, wake=False, **extra):
        try:
            with self._lock:
                self.count += 1
                row = {"id": f"{self.id}:{self.count}", "job": self.id, "kind": kind, "words": str(words),
                       "wake": wake, "at": time.time(), **extra}
                if self._shown:
                    _append(self.dir / "events.jsonl", row)
                else:
                    self._buffered.append(row)
        except Exception:
            pass

    def _progressed(self):
        self.progress["last_progress"] = self.progress["last_output"] = time.time()

    # -- what the job says
    def say(self, line):
        """A line for the log only."""
        print(line, flush=True)
        self.progress["last_output"] = time.time()

    def step(self, k, text=""):
        """Step k of the job's steps (1 = the first)."""
        self.progress.update(step=k, text=str(text))
        self._progressed()
        self._save()

    def expect(self, seconds, operation):
        """What it is doing now and the longest that should take: past it
        (with a margin) and nothing done, the job has stalled."""
        self.progress.update(operation=str(operation), deadline_s=float(seconds), operation_since=time.time())
        self._progressed()
        self._save()

    def reading(self, text):
        """A measurement (the sensor at -6.2 °C): progress only when it changes."""
        if text != self.progress.get("reading"):
            self.progress["reading"] = str(text)
            self._progressed()
            self._save()

    def note(self, words):
        """activity.py's line for this process, kept as the operation's text."""
        if words != self.progress.get("operation"):
            # A new description keeps the deadline expect() gave: only
            # expect() sets or ends one.
            self.progress["operation"] = str(words)
            self._progressed()
            self._save()

    def milestone(self, words, name=None, wake=True):
        """A point a plan may go on from: wakes the agent (unless `wake` is
        False: an imaging run's blocks); a queued job `--after ID:NAME`
        starts from it."""
        self._progressed()
        self._save()
        self._event("milestone", words, wake=wake, name=name)

    def waiting(self, why, ask=None, holds=(), most_s=None):
        """Waiting on a person or another command, from now: wakes the agent,
        saying what ends the wait and what it holds meanwhile."""
        self.progress.update(waiting={"why": str(why), "ask": ask, "since": time.time(), "most_s": most_s},
                             holds=list(holds))
        self._save()
        self._event("waiting", why, wake=True, ask=ask, holds=list(holds))

    def resumed(self, words=""):
        self.progress.update(waiting=None)
        self._progressed()
        self._save()
        self._event("resumed", words)

    def release(self, *what):
        """Lets go of what a queued job may need (camera, mount)."""
        self.progress["holds"] = [h for h in self.progress.get("holds", []) if h not in what]
        self.progress["released"] = sorted(set(self.progress.get("released") or []) | set(what))
        self._save()
        release_reservation(self.id, what)      # the computer's register too
        self._event("released", ", ".join(what), released=list(what))

    def result(self, words):
        """The job's answer in one line, kept for the end."""
        self.progress["result"] = str(words)
        self._save()


def job(name, steps=None, expect_s=None, kind="finite", lazy_s=None):
    """This process's job (the one already open, if any)."""
    return CURRENT if CURRENT is not None else Job(name, steps, expect_s, kind, lazy_s)


def run_as(name, work, lazy_s=60):
    """work() as this process's job, kept only if it runs a minute or more:
    for scripts whose long runs said nothing until the end, without a
    record for every quick look at them."""
    with job(name, lazy_s=lazy_s):
        return work()


class _NoJob:
    """Stands in when no job is open: every call does nothing."""

    def __init__(self):
        self.progress = {}      # set by some callers, and read by nobody

    def __getattr__(self, _name):
        return lambda *args, **kwargs: None


def current():
    """This process's job, or one that ignores every call: code deep in a
    script reports through this without being handed the job."""
    return CURRENT if CURRENT is not None else _NoJob()


def _hostname():
    try:
        import socket
        return socket.gethostname()
    except Exception:
        return None


# ---------------------------------------------------------------- the launcher and the queue

def outside_script(command):
    """The script a job's command runs, when it is a file outside this
    checkout (a scratch script), else None."""
    root = config.ROOT
    words = list(command)
    if words and Path(words[0]).name.startswith("python"):
        words = [w for w in words[1:] if not w.startswith("-")]
    if not words:
        return None
    p = Path(words[0]).expanduser()
    if p.suffix not in (".py", ".sh") or not p.exists():
        return None
    try:
        p.resolve().relative_to(root)
        return None
    except ValueError:
        return str(p)


class NotQueued(OSError):
    """A job that could not be made: nothing will run."""


REGISTERED_S = 30       # the longest a launcher may take to write its record


def settled_after(after):
    """Conditions naming jobs by their IDs: a name means the newest job that has it now,
    never one given the same name later."""
    out = []
    for condition in after:
        word, colon, what = condition.partition(":")
        other = find(word)
        if other is None:
            raise NotQueued(f"there is no job {word} to wait for")
        out.append(other + colon + what)
    return out


def launch(name, command, after=(), needs=(), kind="finite", why=None, wait=False, cwd=None, log=None, replaces=None,
           quiet_s=None):
    """Start COMMAND as a job; returns its ID (or its exit code with wait).
    `log`: a file of its own for its lines (a session's patrol.log, which
    others read), instead of the job's log.txt."""
    if not command:
        raise SystemExit("no command given after --")
    if os.environ.get("CLAUDECODE") and not session():
        # Started by an agent that did not say which session it is: the job
        # would pass for the house's, and isolation would fail silently.
        print("ty bg: this agent's session is not known (no CLAUDE_CODE_SESSION_ID): the job is kept "
              "as the house's, shown to every session", file=sys.stderr)
    prune()
    after = settled_after(after)
    job_id = new_id(name)
    folder(job_id).mkdir(parents=True, exist_ok=True)
    if quiet_s:
        # How long it may run without a line (--quiet), written before it
        # starts, so a foreground (--wait) or queued-again job keeps it too.
        records.write(folder(job_id) / "quiet.json", {"seconds": float(quiet_s)})
    argv = [sys.executable, str(Path(__file__).resolve()), "_supervise", job_id, name, kind,
            ",".join(after), ",".join(needs), why or "", "1" if wait else "0", "--", *command]
    if wait:
        return supervise(job_id, name, kind, list(after), list(needs), why, True, command, log)
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL,
               "cwd": str(cwd or os.getcwd()),
               "env": dict(os.environ, TY_JOB_LOG=str(log or ""), TY_JOB_REPLACES=replaces or "")}
    launcher = host.left_running(argv, **options)
    end = time.monotonic() + REGISTERED_S
    while not (folder(job_id) / "process.json").exists():
        ended = launcher.poll()
        if ended is not None or time.monotonic() > end:
            if ended is None:
                launcher.kill()         # never a job that starts after it was called not queued
            raise NotQueued(f"{name} was NOT queued: its launcher " + (f"ended at once (exit {ended})" if ended is not None
                                                                       else f"kept no record in {REGISTERED_S} s"))
        time.sleep(0.1)
    return job_id


class Recorded:
    """A job whose process its parent starts itself, kept in the same
    records: the console, whose Stop must kill the very process holding the
    mount's port. The parent is the one writer of process.json; the child
    adopts the job (its env()). Never raises: the record is a help."""

    def __init__(self, name, command, kind="finite", why=None):
        self.id = new_id(name)
        self.dir = folder(self.id)
        self.log = None
        self.record = {"id": self.id, "name": name, "kind": kind, "own": False,
                       "command": redact(" ".join(map(str, command))), "host": _hostname(), "system": _system(), "boot": boot_id(),
                       "supervisor": os.getpid(), "supervisor_start": started_at(os.getpid()),
                       "parent": os.environ.get("TY_JOB"), "after": [], "needs": [], "why": why,
                       "pid": None, "pid_start": None, "queued": time.time(), "started": None,
                       "phase": "running", "exit_code": None, "ended": None, "blocked": None,
                       "log": str(self.dir / "log.txt"), "session": session(), "schema": SCHEMA, "core": CORE}
        self.lines = 0
        try:
            self.dir.mkdir(parents=True, exist_ok=True)
            self.log = open(self.dir / "log.txt", "ab", buffering=0)
        except OSError:
            pass

    def env(self, base=None):
        return dict(base or os.environ, TY_JOB=self.id, TY_JOB_ADOPT=str(os.getpid()), PYTHONUNBUFFERED="1")

    def _put(self, **fields):
        self.record.update(fields)
        try:
            records.write(self.dir / "process.json", self.record, indent=None)
        except Exception:
            pass

    def started(self, pid):
        self._put(pid=pid, pid_start=started_at(pid), started=time.time())

    def line(self, text):
        try:
            if self.log:
                self.log.write((str(text).rstrip("\n") + "\n").encode("utf-8", "replace"))
                self.lines += 1
                if self.lines % 500 == 0:
                    cap(self.dir / "log.txt")     # this process is the log's one writer
        except OSError:
            pass

    def ended(self, code):
        self._put(phase="exited", exit_code=code, ended=time.time())
        try:
            if self.log:
                self.log.close()
        except OSError:
            pass


def supervise(job_id, name, kind, after, needs, why, wait, command, log_path=None):
    """The launcher's own process: the one writer of process.json. Waits
    for what the job is queued behind, starts it, keeps its log, records
    how it ended."""
    d = folder(job_id)
    d.mkdir(parents=True, exist_ok=True)
    record = {"id": job_id, "name": name, "kind": kind if kind in KINDS else "finite", "own": False,
              "command": redact(" ".join(command)), "host": _hostname(), "system": _system(), "boot": boot_id(),
              "supervisor": os.getpid(), "supervisor_start": started_at(os.getpid()),
              "parent": os.environ.get("TY_JOB"), "after": after, "needs": needs, "why": why or None,
              "pid": None, "pid_start": None, "queued": time.time(), "started": None,
              "phase": "queued", "exit_code": None, "ended": None, "blocked": None,
              "log": str(log_path or d / "log.txt"), "session": session(), "cwd": os.getcwd(), "schema": SCHEMA, "core": CORE,
              "replaces": os.environ.pop("TY_JOB_REPLACES", "") or None}
    log_path = Path(record["log"])

    def put(**fields):
        record.update(fields)
        try:
            records.write(d / "process.json", record, indent=None)
        except Exception:
            pass

    try:
        # The command in full, readable by this user only, for --requeue
        # after a restart (process.json keeps only the redacted words).
        records.write(d / "argv.json", {"argv": list(command), "action": os.environ.get("TY_ACTION") or None},
                      private=True)
    except Exception:
        pass
    records.write(d / "process.json", record, indent=None)      # no record, no job: launch() says so

    def taken_off(_number, _frame):
        # ./ty jobs --stop on a job still queued: cancelled, not vanished.
        put(phase="cancelled", ended=time.time())
        raise SystemExit(0)
    try:
        signal.signal(signal.SIGTERM, taken_off)
    except (OSError, ValueError):
        pass
    env = dict(os.environ, PYTHONUNBUFFERED="1", TY_JOB=job_id, TY_JOB_ADOPT=str(os.getpid()))
    if command and Path(command[0]).name == "ssh" and len(command) > 2 and not command[-1].startswith("-"):
        # SSH does not carry the environment: the other computer's Python
        # would hold its output back, and the job here look stalled while
        # it worked (24 November 2026: clip12b, an hour "stalled" on the
        # desktop at 100% of four cores). The session goes too, so a job
        # started there is the same session's.
        owner = f" CLAUDE_CODE_SESSION_ID={session()}" if session() else ""
        command = [*command[:-1], f"export PYTHONUNBUFFERED=1{owner}; {command[-1]}"]
        if "-t" not in command and "-tt" not in command:
            # A terminal at the far end, so a stop (or a dropped link) hangs
            # the remote command up too: without one, a stopped job's
            # colour.py ran on for ten minutes on the desktop, sharing the GPU
            # with its replacement (24 November 2026). A remote job meant to
            # outlive its link runs under nohup (remote.py), which ignores it.
            command = [command[0], "-tt", *command[1:]]
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log = open(log_path, "ab", buffering=0)
    child = None
    while child is None:
        # Deciding and starting under one lock, the job running before the
        # lock is let go: two queued jobs never take one camera at once.
        with machine_lock(wait_s=300):
            verdict = ready(job_id, after, needs, record["queued"])
            if isinstance(verdict, str):
                put(phase="blocked", blocked=verdict, ended=time.time())
                return 1
            if verdict is True:
                exclusive_needs = [n for n in needs if n in exclusive()]
                cpus = cpu_threads(needs)
                try:
                    # Reserved before it starts, under the lock, in the name of
                    # this launcher (alive as long as the workload): if the
                    # reservation cannot be kept, the job does not start.
                    reserve(job_id, name, exclusive_needs, os.getpid(), cpus)
                    if cpus:
                        _touch(machine() / "cpu_last_start")
                except OSError as problem:
                    put(phase="blocked", blocked=f"could not reserve {', '.join(exclusive_needs)}: {problem}",
                        ended=time.time())
                    return 1
                try:
                    # The output always comes through here: this process is
                    # the log's one writer, so it can cap it safely. Its own
                    # process group (POSIX), so its workers are seen to the end.
                    if cpus:
                        # Its threads capped to what it reserved: numpy and the
                        # like take every core otherwise.
                        env["JOBS_CPUS"] = str(cpus)
                        for var in THREAD_VARS:
                            if var not in os.environ:
                                env[var] = str(cpus)
                    child = subprocess.Popen(host.runnable(command), stdin=subprocess.DEVNULL, env=env,
                                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             start_new_session=not host.WINDOWS)
                except OSError as problem:
                    log.write(f"could not start: {problem}\n".encode())
                    put(phase="exited", exit_code=127, started=time.time(), ended=time.time())
                    unreserve(job_id)
                    return 127
                put(phase="running", pid=child.pid, pid_start=started_at(child.pid), started=time.time())
                try:
                    signal.signal(signal.SIGTERM, signal.SIG_DFL)
                except (OSError, ValueError):
                    pass
        if child is None:
            time.sleep(QUEUE_EVERY_S)
    beating = threading.Event()

    def beat():
        while not beating.wait(RESERVE_BEAT_S):
            beat_reservation(job_id)
            _touch(folder(job_id) / "launcher_beat")
    _touch(folder(job_id) / "launcher_beat")
    threading.Thread(target=beat, daemon=True).start()
    if wait:
        # Run in the foreground (a timer, the console, a parent job): the
        # output goes to the log and on to whoever started it, and a stop
        # sent to this launcher goes on to the command, as if it were the
        # command itself (a schedule's step stopped by its runner).
        for sig in (signal.SIGTERM, signal.SIGINT, getattr(signal, "SIGHUP", None)):
            # One ignored already (nohup: a job on another computer that must
            # outlive its SSH connection) stays ignored.
            if sig is not None and signal.getsignal(sig) is not signal.SIG_IGN:
                try:
                    signal.signal(sig, lambda number, _frame: _signal_group(child, number))
                except (OSError, ValueError):
                    pass
    written = 0
    for line in child.stdout:
        log.write(line)
        written += len(line)
        if written > 1_000_000:
            written = 0
            cap(log_path)
        if wait:
            try:
                sys.stdout.buffer.write(line)
                sys.stdout.flush()
            except (OSError, ValueError):
                pass
    child.wait()
    cap(log_path)
    log.close()
    put(phase="exited", exit_code=child.returncode, ended=time.time())
    # A workload's workers may outlive the command that started them: its
    # reservation stands until the last of its process group has gone.
    if exclusive_needs and not host.WINDOWS:
        until = time.time() + 12 * 3600
        while _group_alive(child.pid) and time.time() < until:
            time.sleep(QUEUE_EVERY_S)
    beating.set()
    unreserve(job_id)
    return child.returncode


def _signal_group(child, number):
    """A stop sent to the launcher, on to the command and its workers."""
    try:
        if host.WINDOWS:
            child.send_signal(number)
        else:
            os.killpg(child.pid, number)
    except OSError:
        pass


def _group_alive(pgid):
    try:
        os.killpg(pgid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def cap(path):
    """A log past its cap keeps its newer half (the cap is smaller when the
    disk is low: 2 November 2026 it filled)."""
    try:
        free = shutil.disk_usage(path.parent).free / 1e9
        limit = (LOG_CAP_LOW_MB if free < LOW_DISK_GB else LOG_CAP_MB) * 1e6
        size = path.stat().st_size
        if size <= limit:
            return
        with open(path, "r+b") as f:
            f.seek(size - int(limit / 2))
            kept = f.read()
            f.seek(0)
            f.write(b"(older lines dropped: the log was over its cap)\n" + kept)
            f.truncate()
    except OSError:
        pass


def find(word):
    """A job by its ID, or the newest job with that name."""
    if (folder(word) / "process.json").exists():
        return word
    # The name exactly: YYYYMMDD-HHMMSS-NAME-xxxxxx (on 24 November "keeper"
    # found "keeper-stop", and the videos queued behind the keeper waited on it).
    try:
        named = sorted((p.name for p in home().iterdir() if p.is_dir() and p.name[16:-7] == word), reverse=True)
    except OSError:
        return None
    # The newest that is still going comes first: on 21 December 2026 "--stop
    # myfp2" found a failed duplicate ("nothing to stop") while the server
    # started at 16:05 ran on and held the focuser's port.
    for job_id in named:
        if look(job_id)["phase"] in ("queued", "running", "waiting", "stalled"):
            return job_id
    return named[0] if named else None


def session_ended(sid):
    """Whether Claude Code says the session `sid` has ended: True only when
    its register (~/.claude/sessions/PID.json) is there and no live process
    of it is. Unknown (another agent, no register) is not ended."""
    folder = Path.home() / ".claude" / "sessions"
    if not sid or not folder.is_dir():
        return False
    for f in folder.glob("*.json"):
        d = _read(f, {}) or {}
        if d.get("sessionId") == sid and host.alive(d.get("pid")):
            return False
    return True


def holds_now(listing=None):
    """{need: who holds it} for camera and mount, from the camera's lock,
    the mount's owner and the jobs that say they hold something."""
    held = dict(machine_holds())       # every project's on this computer
    try:
        import cameralock
        who = cameralock.holder()
        if who and host.alive(who[0]) and "keeper.py" not in who[1]:
            held["camera"] = f"{who[1][:60]} (PID {who[0]})"
    except Exception:
        pass
    owner = _read(Path(config.DATA) / "cache" / "mount-owner.json")
    if isinstance(owner, dict) and host.alive(owner.get("pid")):
        held["mount"] = f"{' '.join(owner.get('argv') or [])[:60]} (PID {owner.get('pid')})"
    for j in listing if listing is not None else look_all():
        if j["phase"] in ("running", "waiting", "stalled"):
            # What it said it holds, and what it was started needing: a job
            # just started holds its camera before its lock is taken.
            released = set(j["progress"].get("released") or [])
            for h in (j.get("holds") or []) + [n for n in (j.get("needs") or []) if n in exclusive()
                                               and n not in released]:
                held.setdefault(h, f"job {j['name']}")
    return held


def after_ok(after):
    """True when every condition a job is queued behind holds, a reason when
    one never will, else None."""
    for condition in after:
        word, _, what = condition.partition(":")
        if what == "done":
            # X:done is X finishing well, as a bare X (13 December 2026: read
            # as a milestone called "done", three queued tests were blocked
            # the moment what they waited on finished).
            what = ""
        other = find(word)
        if other is None:
            return f"no job {word}"
        o = look(other)
        for _ in range(3):
            # Ended a moment ago, its launcher may be writing that down: what is said here is final, so it is looked at again
            # (28 December 2026: a branch switched in half a second was "vanished", and the build behind it was dropped).
            if o["phase"] != "vanished":
                break
            time.sleep(1)
            o = look(other)
        if o["phase"] == "vanished":
            # Lost with a restart and queued again (--requeue): its replacement
            # stands in for it, so a chain rebuilt job by job carries on.
            stand_in = replacement(other)
            if stand_in != other:
                o = look(stand_in)
        if what == "ended":
            if o["phase"] in ("done", "failed", "vanished", "blocked", "cancelled"):
                continue
            return None
        if what == "released":
            if o["phase"] == "done" or any(e["kind"] == "released" for e in o["events"]):
                continue
        elif what:
            if any(e["kind"] == "milestone" and e.get("name") == what for e in o["events"]):
                continue
        elif o["phase"] == "done":
            continue
        if o["phase"] in ("failed", "vanished", "blocked", "cancelled") or (o["phase"] == "done" and what):
            return f"{o['name']} {o['phase']} before {condition}"
        return None
    return True


def ready(job_id, after, needs, queued_at):
    """True when the job may start, a reason when it never will, else None."""
    waits = after_ok(after)
    if waits is not True:
        return waits
    if needs:
        listing = look_all()
        held = holds_now(listing)       # a running, waiting or stalled job keeps what it needs
        if any(n in held for n in needs if n in exclusive()):
            return None
        if cpu_threads(needs) and cpu_room(cpu_threads(needs)) is not True:
            return None
        # First come, first served among jobs queued for the same thing, of
        # those that could start now: one still waiting on its own
        # dependencies, or on another thing it needs (a camera in use), never
        # holds up a later one that could run.
        if any(j["phase"] == "queued" and j["id"] != job_id and (j.get("queued") or 0) < queued_at
               and set(j.get("needs") or []) & set(needs) & set(exclusive())
               and after_ok(j.get("after") or []) is True
               and not any(n in held for n in (j.get("needs") or []) if n in exclusive()) for j in listing):
            return None
    return True


def wanted(need):
    """Whether any queued job waits for `need` (a hold can end early for it)."""
    return any(j["phase"] == "queued" and need in (j.get("needs") or []) for j in look_all())


def claimed(need):
    """The queued or running job that needs `need`, by name, or None; never the job asking."""
    asking = os.environ.get("TY_JOB")
    return next((j["name"] for j in look_all() if j["phase"] in ("queued", "running", "waiting", "stalled") and j["id"] != asking
                 and need in (j.get("needs") or []) and need not in (j["progress"].get("released") or [])), None)


# ---------------------------------------------------------------- work owed
# A piece of work promised but not queued (`./ty bg NAME --later [--cold] [--by HH:MM] -- COMMAND`): its command kept for
# every session, whichever one wrote it, until a job of it has ended well or it is dropped with a reason. Nothing
# starts it by itself, and it is never called queued. 20 December 2026: a test said to be queued behind the darks
# was in no queue, and the camera it needed cold was warmed.

OWED_SOON_S = 3600      # an event this long before the time it is needed by


def owed_file():
    return home() / "owed.json"


# Work said to wait for a person. 1 January 2027: a backup "needs Ryan's password" for a day, and it needed two rsync
# options; a camera's tests "wait only for Ryan's word", and a look at the cooler was what they needed.
ON_A_PERSON = re.compile(r"password|\b(ryan|owner|person|user)\b.{0,40}\b(words?|go|yes|ok|hands?|approval|permission|say[- ]so|decision)\b"
                         r"|\bwait\w*\b.{0,20}\b(for|on) (ryan|the (owner|person|user))\b", re.I)


def owe(name, argv, why, needs=(), cold=False, by=None, tried=None):
    def put(all_):
        if all_.get(name, {}).get("closed") is None and name in all_:
            raise SystemExit(f"{name} is owed already: ./ty jobs --start-owed {name}, or --drop-owed {name} WHY")
        all_[name] = {"argv": list(argv), "cwd": os.getcwd(), "why": why, "needs": list(needs), "cold": cold, "by": by, "tried": tried,
                      "noted": time.time(), "session": session(), "job": None, "closed": None}
    home().mkdir(parents=True, exist_ok=True)
    records.change(owed_file(), put, empty={})


def owed():
    """[{name, state, ...}] still owed. The state is its job's own (queued, running...), or
    "not queued"; one whose job ended well is closed here, and only that closes it by itself."""
    out = []
    for name, o in (_read(owed_file(), {}) or {}).items():
        if o.get("closed"):
            continue
        phase = look(replacement(o["job"]))["phase"] if o.get("job") else None
        if phase == "done":
            records.change(owed_file(), lambda a, n=name: a[n].update(closed=time.time(), how="done"), empty={})
            continue
        going = phase in ("queued", "running", "waiting", "stalled")
        out.append(dict(o, name=name, going=going, state=phase if going else "not queued" + (f"; its last try {phase}" if phase else "")))
    return out


def start_owed(name):
    o = next((o for o in owed() if o["name"] == name), None)
    if not o:
        raise SystemExit(f"nothing owed is called {name}")
    if o["going"]:
        raise SystemExit(f"{name} is {o['state']} already")
    job_id = launch(name, moved(o["argv"]), needs=o["needs"], why=o["why"], cwd=o["cwd"])
    records.change(owed_file(), lambda a: a[name].update(job=job_id), empty={})
    return job_id


def drop_owed(name, why):
    def shut(all_):
        if name not in all_ or all_[name].get("closed"):
            raise SystemExit(f"nothing owed is called {name}")
        all_[name].update(closed=time.time(), how=f"dropped: {why}")
    records.change(owed_file(), shut, empty={})


def owed_events(listing, now):
    """For every session: the camera is cold and something owed needs it so; a time it is needed by is near, or gone."""
    out = []
    cold = next((j for j in listing if j["name"] == "keeper" and j["phase"] == "running"
                 and any(e["kind"] == "milestone" and e.get("name") == "ready" for e in j["events"])), None)
    for o in owed():
        if o["going"]:
            continue
        start = f"./ty jobs --start-owed {o['name']} (or --drop-owed {o['name']} WHY)"
        event = {"job": None, "name": o["name"], "wake": True, "at": now}
        if o["cold"] and cold:
            out.append(dict(event, id=f"owed:{o['name']}:cold:{cold['id']}", kind="owed",
                            words=f"the camera is cold, which this needs; run it before the cold session ends: {start}"))
        if o["by"] and now > o["by"] - OWED_SOON_S:
            late = now > o["by"]
            out.append(dict(event, id=f"owed:{o['name']}:{'missed' if late else 'soon'}:{int(o['by'])}", kind="deadline",
                            words=f"{'was' if late else 'is'} needed by {_clock(o['by'])} and is {o['state']}: {start}"))
    return out


def stopped_by_hand(job_id):
    """Whether a job was stopped or taken off the queue, rather than ending or failing by itself."""
    j = look(job_id)
    return j["phase"] == "cancelled" or j.get("exit_code") in (-signal.SIGINT, -signal.SIGTERM, 130, 143) \
        or "stopped by hand" in str(j["progress"].get("result") or "")


def owned(j, force=False):
    """A job this session may stop or queue again: its own or the house's;
    another session's only with --force (the person's say)."""
    sid = session()
    if force or owner_of(j) in (None, sid):
        return
    if session_ended(owner_of(j)):
        return                  # its session has gone: nobody else answers for it (21 December 2026)
    if sid is None and not os.environ.get("CLAUDECODE"):
        return                  # the person at a terminal
    # An agent whose session is not known gets no more than any other session.
    raise SystemExit(f"{j['name']} is another session's job ({str(j.get('session'))[:8]}): "
                     "leave it to that session, or --force if the person says so")


def stop(word, force=False):
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    j = look(job_id)
    owned(j, force)
    if j["phase"] == "queued" and j.get("supervisor"):
        os.kill(int(j["supervisor"]), signal.SIGTERM)
        return f"{j['name']} taken off the queue"
    if j["phase"] == "blocked":
        return f"{j['name']} can never start: ./ty jobs --clear {job_id} WHY takes it off the lists"
    if j["phase"] not in ("running", "waiting", "stalled") or not j.get("pid"):
        return f"{j['name']} is {j['phase']}: nothing to stop"
    _tell_the_schedule(j)
    records.write(folder(job_id) / "stop.json", {"asked": time.time()}, indent=None)    # its own file: process.json is the supervisor's
    os.kill(int(j["pid"]), signal.SIGTERM)
    return f"{j['name']} told to stop (PID {j['pid']}); its own ending runs"


def _tell_the_schedule(j):
    """A schedule step stopped here, itself or the run inside it, was stopped on purpose: said on the step before the
    stop, so the runner does not take it for a failure and start it again (26 December 2026)."""
    seen = set()
    while j and j["id"] not in seen and not str(j.get("name")).startswith("step-"):
        seen.add(j["id"])
        j = look(j["parent"]) if j.get("parent") else None
    if not j or not str(j.get("name")).startswith("step-"):
        return
    try:
        import schedule
        step = schedule.running_step()
        if step and j["name"] == f"step-{step['id']}":
            schedule.mark_id(step["id"], stop_asked=time.time())
    except Exception as problem:            # noqa: BLE001 - the stop itself goes on
        print(f"the schedule was not told: {problem}", file=sys.stderr)


# ---------------------------------------------------------------- what a session has left behind
# 26 December 2026: told to tidy up all loose ends, a session listed them from its chat and its files, said it was done,
# and still owned the mount's server, which the imaging session then had to ask it to mend. In 17 such requests that month
# the check was always the session reading its own account. This list is read from what is there.

LIVE = ("running", "stalled", "waiting", "queued")


def clear(word, why, force=False):
    """A dead job off the lists: one that can never start is cancelled, one that has ended has its last event marked
    dealt with. "dead": all of those this session may clear. Never a job that is going or queued."""
    if not why.strip():
        raise SystemExit("say why: ./ty jobs --clear JOB \"replaced by kstars-build33\"")
    if word == "dead":
        found = [x["job"] for x in left(session()) if x["dead"]]
    else:
        found = [find(word)]
        if not found[0]:
            raise SystemExit(f"no job {word}")
    for job_id in found:
        j = look(job_id)
        owned(j, force)
        if j["phase"] in LIVE:
            raise SystemExit(f"{j['name']} is {j['phase']}, not dead: --stop ends it")
        if j["phase"] == "blocked":
            records.change(folder(job_id) / "process.json", lambda p: p.update(phase="cancelled", cleared=why), indent=None)
        with records.locked(home() / "acks.jsonl"):
            _append(home() / "acks.jsonl", {"event": f"{job_id}:end", "words": why, "at": time.time(), "session": session()})
    return len(found)


def unsaved():
    """Files not committed and commits not pushed in this checkout, whoever made them: [(item, words, changed at)]."""
    def git(*words):
        try:
            return subprocess.run(["git", "-C", str(config.ROOT), *words], capture_output=True, text=True,
                                  timeout=20, check=True).stdout
        except (OSError, subprocess.SubprocessError):
            return None
    status = git("status", "--porcelain", "-z", "--no-renames")
    if status is None:
        return [("git", "git could not say what is uncommitted", None)]
    out = [(f"file:{row[3:]}", "not in git" if row[:2] == "??" else "changed, not committed", _mtime(config.ROOT / row[3:]))
           for row in status.split("\0") if row]
    ahead = git("rev-list", "--count", "@{upstream}..HEAD")
    if ahead is None:
        out.append(("commits", "git could not say whether every commit is pushed", None))
    elif int(ahead):
        out.append(("commits", f"{int(ahead)} not pushed", None))
    return out


def left(sid, now=None):
    """Everything `sid` still owns or has left behind, and what ended sessions left that nobody answers for:
    [{item, words, how, job, dead, owner, why}]. `owner`: whoever --name says it waits for."""
    now = now or time.time()
    listing = look_all(now)
    acked = _acked()
    named = _read(home() / "named.json", {}) or {}
    out = []

    def add(item, words, how, job_id=None, dead=False, changed=None):
        n = named.get(item) or {}
        if changed and changed > n.get("at", 0):
            n = {}              # changed since it was named: to be looked at again
        out.append({"item": item, "words": words, "how": how, "job": job_id, "dead": dead,
                    "owner": n.get("owner"), "why": n.get("why")})

    for j in listing:
        owner = owner_of(j)
        gone = owner not in (None, sid) and session_ended(owner)
        if (owner is None and not (j["name"].startswith("night-") and j["kind"] != "routine")) or (owner not in (None, sid) and not gone):
            continue            # the house's, or a live session's own to answer for
        whose = f", its session ({owner[:8]}) has ended" if gone else ""
        if j["phase"] in LIVE:
            add(f"job:{j['id']}", f"{j['name']} is {j['phase']}{whose}",
                f"./ty jobs --adopt {owner[:8]}, or --stop it" if gone else
                f"stop it, or whoever needs it runs ./ty jobs --adopt {owner[:8]}" if owner else "it ends by itself: act on what it says", j["id"])
        for e in wake_events(j, now):
            if e["id"] in acked or (j["phase"] in LIVE and gone):
                continue
            ended = e["id"].endswith(":end")
            add(f"event:{e['id']}", f"{j['name']} {e['kind']}{whose}: {str(e['words'])[:110]}",
                f"./ty jobs --clear {j['id']} WHY" if ended else f"./ty jobs --ack {e['id']} WORDS",
                j["id"], ended and (gone or j["phase"] == "blocked"))
        if j["phase"] == "blocked" and f"{j['id']}:end" in acked:
            add(f"job:{j['id']}", f"{j['name']} can never start{whose}: {j.get('blocked')}",
                f"./ty jobs --clear {j['id']} WHY", j["id"], True)
    for o in owed():        # the night's diary entry among them (nightafter.py): everyone's until it is done
        if o["session"] in (None, sid) or o["name"].startswith("diary-") or session_ended(o["session"]):
            add(f"owed:{o['name']}", f"owed, {o['state']}: {o['why']}",
                f"do it, then ./ty jobs --start-owed {o['name']} (or --drop-owed {o['name']} WHY)")
    if sid and busy(sid):
        add("busy-until", f"still busy {until_words(busy(sid))}: {busy(sid).get('why')}", "./ty jobs --busy-until off WORDS")
    import objective
    o = objective.load(home(), sid) if sid else None
    if o:
        add("objective", f"still open: {o['words']}", "./ty jobs --objective-close HOW WHY")
    for item, words, changed in unsaved():
        add(item, f"{item.removeprefix('file:')}: {words}", "commit and push it, delete it if it is yours and not wanted, "
            "or --name its owner (find out from the docs and the history first)", changed=changed)
    return out


def name_owner(item, owner, why, sid):
    """Somebody named answers for an item of `left`, and why it waits. Never for this session's own job still going."""
    found = next((x for x in left(sid) if x["item"] == item), None)
    if not found:
        raise SystemExit(f"{item} is not on the list (./ty jobs --left)")
    if not owner.strip() or not why.strip():
        raise SystemExit("name who it waits for and why: ./ty jobs --name ITEM OWNER WHY")
    if item.startswith("job:"):
        raise SystemExit(f"a job still going is not handed over by a name: {found['how']}")
    records.change(home() / "named.json", lambda m: m.__setitem__(item, {"owner": owner, "why": why, "at": time.time(),
                                                                         "session": sid}), empty={})


def left_text(rows):
    open_ones, named = [x for x in rows if not x["owner"]], [x for x in rows if x["owner"]]
    lines = [f"LEFT, not tidied: {len(open_ones)}" if open_ones else "Nothing left behind."]
    lines += [f"  {x['item']}\n      {x['words']}\n      {x['how']}" for x in open_ones]
    if named:
        lines.append("Waiting for somebody named:")
        lines += [f"  {x['item']}: {x['owner']}: {x['why']}" for x in named]
    return "\n".join(lines)


def prune(now=None):
    """Finished jobs' folders past their keep (30 days; routine 2), and
    never one with an event still open."""
    now = now or time.time()
    try:
        acked = _acked()
        for d in home().iterdir():
            if not d.is_dir():
                continue
            p = _read(d / "process.json", {}) or {}
            ended = p.get("ended") or (_mtime(d) if p.get("phase") not in ("queued", "running") else None)
            days = KEEP_DAYS.get(p.get("kind"), 30)
            if not ended or now - ended < days * 86400:
                continue
            j = look(d.name, now)
            if j["phase"] in ("queued", "running", "waiting", "stalled"):
                continue
            if any(e["id"] not in acked for e in wake_events(j, now)):
                continue
            shutil.rmtree(d, ignore_errors=True)
    except OSError:
        pass


# ---------------------------------------------------------------- reading

def look(job_id, now=None, _again=True):
    """One job as it stands: its records, its phase, and why."""
    now = now or time.time()
    d = folder(job_id)
    p = _read(d / "process.json", {}) or {}
    g = _read(d / "progress.json", {}) or {}
    events = _lines(d / "events.jsonl")
    log_path = Path(p.get("log") or d / "log.txt")
    beat, logged = _mtime(d / "heartbeat"), _mtime(log_path)
    j = {**p, "id": job_id, "name": p.get("name") or g.get("name") or job_id, "kind": g.get("kind") or p.get("kind", "finite"),
         "progress": g, "events": events, "holds": g.get("holds") or [], "heartbeat": beat,
         "last_output": max(filter(None, (logged, g.get("last_output"))), default=None),
         "last_progress": max(filter(None, (g.get("last_progress"), g.get("operation_since"))), default=None),
         "stall": None, "log": str(log_path), "quiet_s": (_read(d / "quiet.json", {}) or {}).get("seconds"),
         "stop_asked": (_read(d / "stop.json", {}) or {}).get("asked")}
    phase = p.get("phase")
    other_alive, other = _launcher_alive(p, d, now)
    alive = other_alive if other else running(p.get("pid"), p.get("pid_start"), p.get("boot"))
    supervised = other_alive if other else running(p.get("supervisor"), p.get("supervisor_start"), p.get("boot"))
    j["system"] = p.get("system")
    if phase == "queued":
        phase = "queued" if supervised else "vanished"
    elif phase in ("blocked", "cancelled"):
        pass
    elif p.get("exit_code") is not None:
        failed = p["exit_code"] != 0 or str(g.get("result") or "").startswith("failed")
        phase = "failed" if failed else "done"
    elif phase == "running" and alive:
        phase = "waiting" if g.get("waiting") else "running"
    elif phase == "running" and p.get("own") and g.get("result") and not alive:
        phase = "failed" if str(g["result"]).startswith("failed") else "done"
    elif phase == "running" and supervised:
        phase = "running"     # the launcher is starting it this moment, or is about to write down how it ended
    elif phase == "running" and _again and (_read(d / "process.json", {}) or {}) != p:
        return look(job_id, now, _again=False)      # it ended, and was written down, between the record being read and its process looked for
    else:
        phase = "vanished" if p or g else "unknown"
    j["phase"] = phase
    if phase == "running":
        j["stall"] = stalled(j, now)
        if j["stall"]:
            j["phase"] = "stalled"
    elif phase == "waiting":
        w = g["waiting"]
        if w.get("most_s") and now - w["since"] > w["most_s"]:
            j["stall"] = f"waiting {_ago(now - w['since'])}, longer than its {_ago(w['most_s'])}"
    return j


def stalled(j, now):
    """Why a live job has stopped making progress, or None."""
    g = j["progress"]
    if j["heartbeat"] and now - j["heartbeat"] > NOT_RESPONDING_S and (g or not j.get("pid")):
        return f"not responding: no heartbeat for {_ago(now - j['heartbeat'])}"
    if j["kind"] == "service":
        return None
    if g.get("deadline_s"):
        # The operation's own deadline, from when expect() began it: new
        # words or changing readings do not move it (a sensor wobbling round
        # its target without reaching it is alive, and still overdue).
        began = g.get("operation_since") or j.get("started") or now
        limit = g["deadline_s"] * DEADLINE_MARGIN[0] + DEADLINE_MARGIN[1]
        if now - began > limit and not _child_working(j, now):
            return f"\"{g.get('operation')}\" has taken {_ago(now - began)}, past its {_ago(g['deadline_s'])}"
    # Apart from any deadline: no output and no progress at all for QUIET_S,
    # or the quiet the job was started with (cj bg --quiet: a step known to
    # run that long without a line), so a quiet job does not wake its session.
    last = max(filter(None, (j["last_output"], j["last_progress"], j.get("started"))), default=now)
    if now - last > (j.get("quiet_s") or QUIET_S):
        # A parent waiting on a child job (a patrol on its shoot.py) is as
        # alive as that child: a child going about its work keeps it from
        # being called stalled. A child that has stalled, failed or overrun
        # raises its own event, so the parent does not raise a second.
        if _child_working(j, now):
            return None
        return f"no output or progress for {_ago(now - last)}"
    return None


def _child_working(j, now):
    """A child job of j still going about its work. Its parent's own
    operation (a patrol's "Plate solving" left from centring) can outlast its
    deadline while the child images (6 December 2026, 00:06: M31-P8 imaging,
    its patrol called stalled)."""
    kids = [look(k, now) for k in children(j["id"])]
    return any(k["phase"] in ("running", "waiting", "stalled") for k in kids)


def children(job_id):
    """The live job IDs whose parent is job_id. A child starts after its
    parent, and job IDs begin with their start time, so only later folders
    are read."""
    try:
        later = sorted(p for p in home().iterdir() if p.is_dir() and p.name > job_id)
    except OSError:
        return []
    out = []
    for d in later:
        p = _read(d / "process.json", {}) or {}
        if p.get("parent") == job_id and p.get("exit_code") is None and p.get("phase") in ("running", None):
            out.append(d.name)
    return out


def look_all(now=None):
    try:
        names = sorted(p.name for p in home().iterdir() if p.is_dir())
    except OSError:
        return []
    return [look(n, now) for n in names]


def wake_events(j, now=None):
    """The events of one job that need the agent, each with a lasting ID."""
    now = now or time.time()
    out = [dict(e, name=j["name"]) for e in j["events"] if e.get("wake")]
    if j["phase"] in ("done", "failed", "vanished", "blocked"):
        if not (j["phase"] == "done" and (j["kind"] == "routine" or j.get("parent"))):
            result = j["progress"].get("result") or j.get("blocked") or _last_line(j["log"]) or ""
            words = {"done": "", "failed": f"exit {j.get('exit_code')}",
                     "vanished": "its process is gone and no ending was recorded"
                                 + (f" (a restart?); ./ty jobs --requeue {j['id']} queues it again"
                                    if (folder(j["id"]) / "argv.json").exists() else ""),
                     "blocked": "what it was queued behind will not happen"}[j["phase"]]
            if j["phase"] == "failed":
                result = "; ".join(w for w in (result, _hidden_cause(j, result), _again(j)) if w)
            out.append({"id": f"{j['id']}:end", "job": j["id"], "name": j["name"], "kind": j["phase"],
                        "words": "; ".join(w for w in (words, result) if w) or "finished", "wake": True,
                        "at": j.get("ended") or j["last_output"] or now})
    if j["stall"]:
        since = int(j["progress"].get("operation_since") or j["last_progress"] or j["last_output"] or 0)
        out.append({"id": f"{j['id']}:stall:{since}", "job": j["id"], "name": j["name"], "kind": "stalled",
                    "words": j["stall"], "wake": True, "at": now})
    return out


_NAMES = []            # the job folders' names, listed once a process (2,000 of them)
REPEAT_S = 3 * 3600    # earlier failures of the same command this recent count as the same trouble


def _hidden_cause(j, result):
    """A cause the log gave on the way that its last line does not: on
    21 December 2026 polar alignment said "out of focus (HFR 25)" mid-run and
    ended "no stars", and the end was read as cloud four times."""
    if "out of focus" in result:
        return ""
    try:
        with open(j["log"], encoding="utf-8", errors="replace") as f:
            said = [line.strip() for line in f if "out of focus" in line]
    except (OSError, TypeError):
        return ""
    return f"its log also said: {said[-1][:160]}" if said else ""


def _again(j):
    """When the same command has failed before, lately: say how often, and
    that the next try wants a look (a frame, the security camera) first, not
    the same attempt again (charter 6)."""
    ended = j.get("ended") or time.time()
    count = 0
    try:
        since = datetime.strptime(j["id"][:15], "%Y%m%d-%H%M%S") - timedelta(seconds=REPEAT_S)
        floor = since.strftime("%Y%m%d-%H%M%S")
        if not _NAMES or time.time() - _NAMES[0][0] > 30:     # a long --watch sees new jobs
            _NAMES[:] = [(time.time(), sorted(d.name for d in home().iterdir()))]
        folders = [home() / n for n in _NAMES[0][1] if floor <= n[:15] and n < j["id"]]
    except (OSError, ValueError):
        return ""
    for d in folders:
        p = _read(d / "process.json", {}) or {}
        if (p.get("command") == j.get("command") and p.get("phase") == "exited" and p.get("exit_code")
                and ended - (p.get("ended") or 0) < REPEAT_S):
            count += 1
    if not count:
        return ""
    return (f"failure {count + 1} of this command in {REPEAT_S // 3600} h: look at a frame and the security "
            "camera before another try, and change what is tried")


def busy_file(sid):
    return home() / f"busy-{sid or 'owner'}.json"


def busy(sid=None):
    """The owner's ask for work until a time, as this session recorded it."""
    return _read(busy_file(sid))


def productive(listing):
    """Whether any of these jobs is getting work done: a finite or remote
    job running, or one queued behind a job that is running (the videos
    behind the keeper cooling). Waiting, stalled and blocked jobs are not
    work getting done, however much they hold."""
    running_ids = {j["id"] for j in listing if j["phase"] == "running"}
    if any(j["phase"] == "running" and j["kind"] in ("finite", "remote") for j in listing):
        return True
    return any(j["phase"] == "queued" and any(find(c.partition(":")[0]) in running_ids for c in j.get("after") or [])
               for j in listing)


def committed(b, now=None):
    """Whether a busy-until stands: until a time, or until done (ended
    only by `./ty jobs --busy-until off`)."""
    now = now or time.time()
    return bool(b) and (bool(b.get("done")) or now <= (b.get("until") or 0))


def until_words(b):
    return "until it is all done" if b.get("done") else f"until {_clock(b.get('until'))}"


def idle_event(listing, now=None, sid=None):
    """An idle event while the owner's busy-until stands and none of this
    session's work is getting done."""
    now = now or time.time()
    b = busy(sid)
    if not committed(b, now):
        return None
    own = [j for j in listing if mine(j, sid, strict=True)]
    if productive(own):
        return None
    since = max([b.get("set", 0)] + [j.get("ended") or 0 for j in own])
    if now - since < IDLE_AFTER_S:
        return None
    # A live job that has gone quiet already has its own stall event: idle
    # is for nothing running at all, not a second alarm for the same quiet.
    if any(j["phase"] == "stalled" for j in own):
        return None
    stuck = [j for j in own if j["phase"] in ("waiting", "stalled", "queued", "blocked")]
    held = f"; {len(stuck)} job{'s' if len(stuck) != 1 else ''} waiting, stalled or queued, none moving" if stuck else ""
    return {"id": f"idle:{sid or 'owner'}:{int(since)}", "job": None, "name": "idle", "kind": "idle", "wake": True,
            "at": now, "condition": True,
            "words": f"no work getting done for {_ago(now - since)}{held}, and the owner asked for work "
                     f"{until_words(b)} ({b.get('why') or 'no reason given'})"}


def _acked():
    """The latest ack of each event, with how many times it has been acked:
    each ack of a condition still there doubles the wait before it reopens."""
    out = {}
    for a in _lines(home() / "acks.jsonl"):
        e = a.get("event")
        out[e] = dict(a, count=(out.get(e) or {}).get("count", 0) + 1)
    return out


def _condition(e, listing):
    """Whether an event's condition is still there (a job still waiting, still
    stalled; idle is judged afresh), so an ack has not resolved it."""
    if e["kind"] == "waiting":
        return any(j["id"] == e.get("job") and j["phase"] == "waiting" for j in listing)
    return e["kind"] in ("stalled", "idle")


def open_events(listing=None, now=None, sid=None, strict=False, acked_too=False):
    """The events that need this session (`strict`: only its own jobs').
    An acked waiting, stall or idle that is still there REOPEN_S after its
    ack is open again: an ack says what was done, not that it worked."""
    now = now or time.time()
    listing = look_all(now) if listing is None else listing
    acked = _acked()
    ours = [j for j in listing if mine(j, sid, strict)]
    out = []
    for e in [e for j in ours for e in wake_events(j, now)] + [i for i in [idle_event(listing, now, sid)] if i]:
        a = acked.get(e["id"])
        if a is None:
            out.append(e)
        elif _condition(e, listing) and now - a.get("at", now) > REOPEN_S * 2 ** (a.get("count", 1) - 1):
            # Reopened REOPEN_S after the first ack, then twice as long after
            # each ack after it (30, 60, 120 min...): counted by acks, since an
            # ack resets the time (25 November 2026: by the time alone, a
            # session acking each reminder still had one every 30 minutes).
            n = a.get("count", 1)
            out.append(dict(e, id=f"{e['id']}:still:{n}",
                            words=f"still, {_ago(now - a['at'])} after it was acked ({a.get('words')}): {e['words']}"))
        elif acked_too and _condition(e, listing):
            out.append(dict(e, acked=a.get("words")))
    # A timer's routine run that keeps failing is one event, its newest, not one every ten minutes.
    routine = {j["id"] for j in listing if j["kind"] == "routine"}
    newest = {}
    for e in out:
        if e.get("job") in routine:
            newest[e["name"]] = e
    out = [e for e in out if e.get("job") not in routine or newest.get(e["name"]) is e]
    out += [e for e in objective_events(listing, now, sid) if e["id"] not in acked]
    if not strict:      # shown to every session and wakes them all; holds no session's turn
        out += [e for e in owed_events(listing, now) if e["id"] not in acked]
    return sorted(out, key=lambda e: e.get("at") or 0)


def _sky_seen(now):
    import filepaths
    try:
        lines = Path(filepaths.SKY_SEEN).read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return []
    return [json.loads(x) for x in lines if x.strip()]


def _clear_minutes(now):
    """The forecast centres' dark clear minutes ahead, from their cached
    hourly cloud only (no fetch here: this runs every few seconds); None
    when there is no cache or no site."""
    import objective
    try:
        site = config.load()["site"]
        cached = Path(config.DATA) / "cache" / f"weathercentres_{site['latitude']:.3f}_{site['longitude']:.3f}.json"
        centres = json.loads(cached.read_text(encoding="utf-8"))
        stamp = int(now // 600)            # worked out once in ten minutes: astropy is slow
        if _CLEAR.get("stamp") == stamp:
            return _CLEAR["minutes"]
        import sky
        from astropy.time import Time
        minutes = objective.clear_minutes(centres, now, lambda t: sky.sun_now(site, Time(t, format="unix"))[0])
        _CLEAR.update(stamp=stamp, minutes=minutes)
        return minutes
    except Exception:
        return None


_CLEAR = {}


def _schedule_steps():
    """The schedule's steps; one that will not read raises (a fault),
    never an empty plan as schedule.load would make it."""
    import schedule
    if not schedule.FILE.exists():
        return []
    return json.loads(schedule.FILE.read_text(encoding="utf-8")).get("steps", [])


def objective_events(listing, now, sid):
    """The open objective's supervisory events (objective.py); a record that
    cannot be read is itself an event, never silence (MON-04)."""
    import objective
    try:
        o = objective.load(home(), sid)
        if o is None:
            return []
        for j in listing:
            if "argv" not in j:
                kept = _read(folder(j["id"]) / "argv.json", {}) or {}
                j["argv"] = kept.get("argv") or []
                j["action"] = kept.get("action")
        return objective.events(o, listing, _sky_seen(now), now, steps=_schedule_steps(), clear=_clear_minutes(now))
    except Exception as problem:
        return [{"id": f"objective:{(sid or 'owner')[:8]}:fault:{int(now // 600)}", "kind": "monitoring fault", "name": "objective",
                 "words": f"the objective's supervision failed: {type(problem).__name__}: {problem}",
                 "wake": True, "at": now}]


def canonical(event_id):
    """An event's lasting ID: a reopened one (ID:still:N) is the same event."""
    return event_id.split(":still:")[0]


def ack(event, words, sid=None):
    """What was done about an event; only one this session can see (its own
    jobs' and the house's), "all" being every one of those open."""
    if not words:
        raise SystemExit("say what was done about it: ./ty jobs --ack EVENT \"started the Moon video\"")
    if event.startswith("objective:") and ":review:" in event:
        raise SystemExit("a review due is cleared by a review, not an ack: "
                         "./ty jobs --review \"what the evidence shows against the criteria\" --next \"the next step\"")
    seen = [e["id"] for e in open_events(sid=sid) if ":review:" not in e["id"] or not e["id"].startswith("objective:")]
    targets = seen if event == "all" else [event]
    if event != "all" and event not in seen:
        raise SystemExit(f"{event} is not an open event of this session's (./ty jobs)")
    # Every session writes here: one at a time, under the file's lock.
    with records.locked(home() / "acks.jsonl"):
        for t in targets:
            _append(home() / "acks.jsonl", {"event": canonical(t), "words": words, "at": time.time(),
                                            "session": sid})
    return len(targets)


def moved(argv):
    """A kept command as it runs now: one kept before the scripts moved into
    scripts/ (22 December 2026) names ./NAME.py, which is ./scripts/NAME.py
    now. Any other command, ./ty NAME among them, runs as it was kept."""
    import policy
    if argv and str(argv[0]).endswith(".py") and "/" not in str(argv[0]).removeprefix("./"):
        return policy.canonical(argv)
    return argv


def requeue(word, force=False):
    """A job lost with a restart (or ended), queued again as it was asked:
    the same command, conditions and needs. A person's or the agent's
    choice, never done by itself: a command for the camera or the mount
    keeps every protection of its own."""
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    owned(look(job_id), force)
    p = _read(folder(job_id) / "process.json", {}) or {}
    argv = (_read(folder(job_id) / "argv.json", {}) or {}).get("argv")
    if not argv:
        raise SystemExit(f"{word}: its command was not kept, so it cannot be queued again")
    return launch(p.get("name") or word, moved(argv), p.get("after") or [], p.get("needs") or [], p.get("kind", "finite"),
                  p.get("why"), cwd=p.get("cwd"), log=p.get("log") if p.get("log", "").endswith("patrol.log") else None,
                  replaces=job_id, quiet_s=(_read(folder(job_id) / "quiet.json", {}) or {}).get("seconds"))


def replacement(job_id):
    """The job queued again in place of one lost (--requeue), newest first,
    followed to the end of the chain."""
    seen = set()
    while job_id not in seen:
        seen.add(job_id)
        later = sorted((d.name for d in home().iterdir() if d.is_dir()
                        and (_read(d / "process.json", {}) or {}).get("replaces") == job_id), reverse=True)
        if not later:
            return job_id
        job_id = later[0]
    return job_id


def _last_line(path):
    try:
        with open(path, "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 4000))
            lines = [ln for ln in f.read().decode("utf-8", "replace").splitlines() if ln.strip()]
        return lines[-1].strip()[:200] if lines else None
    except OSError:
        return None


def _ago(seconds):
    seconds = max(0, round(seconds))
    if seconds < 90:
        return f"{seconds} s"
    if seconds < 5400:
        return f"{round(seconds / 60)} min"
    return f"{seconds / 3600:.1f} h"


def _clock(t):
    return time.strftime("%H:%M UT", time.gmtime(t)) if t else "?"


# ---------------------------------------------------------------- the report

def computer():
    out = {}
    try:
        c = machine_cpu()
        out["cpu_reserved"], out["cpu_budget"] = c["reserved"], c["budget"]
    except Exception:
        pass
    try:
        out["load"] = round(os.getloadavg()[0], 1)
        out["cores"] = os.cpu_count()
    except (OSError, AttributeError):
        pass
    try:
        info = {ln.split(":")[0]: int(ln.split()[1]) / 2 ** 20 for ln in open("/proc/meminfo")}
        out["memory_free_gb"], out["memory_gb"] = round(info["MemAvailable"], 1), round(info["MemTotal"], 1)
    except (OSError, KeyError, ValueError):
        pass
    try:
        out["disk_free_gb"] = round(shutil.disk_usage(config.DATA).free / 1e9, 1)
    except OSError:
        pass
    tool = shutil.which("nvidia-smi")
    if tool:
        try:
            got = subprocess.run([tool, "--query-gpu=utilization.gpu,memory.used", "--format=csv,noheader,nounits"],
                                 capture_output=True, text=True, timeout=5).stdout.split(",")
            out["gpu_pct"], out["gpu_mem_mb"] = float(got[0]), float(got[1])
        except (OSError, subprocess.SubprocessError, ValueError, IndexError):
            pass
    return out


def underused(c, b, now=None):
    """While the owner's busy-until stands: the CPU or GPU mostly idle, said
    so the session can queue more. A note, not a scheduler: what runs where
    is the session's (and desktopqueue's) to decide."""
    now = now or time.time()
    if not committed(b, now):
        return []
    out = []
    if c.get("load") is not None and c.get("cores") and c["load"] < 0.25 * c["cores"]:
        out.append(f"CPU: load {c['load']} on {c['cores']} cores")
    if c.get("gpu_pct") is not None and c["gpu_pct"] < 10:
        out.append(f"GPU: {c['gpu_pct']:.0f}%")
    return out


def calibration_owed():
    """Flats that cannot be used for want of their dark: calibrate.py's own
    assessment, by the matcher the science uses, or that it is out of date."""
    import records
    kept = records.read(Path(config.DATA) / "calibration" / "owed.json", empty=None)
    newest = max((p.stat().st_mtime for p in Path(config.DATA).glob("*/calibration/*.fits")), default=0)
    if newest > ((kept or {}).get("at") or 0):
        return ["not known: masters have been made since it was last looked at (./ty calibrate index, no camera)"]
    by = {}
    for o in (kept or {}).get("owed") or []:
        by.setdefault((o["camera"], o["train"]), []).append(str(o["filter"]))
    return [f"{camera}'s {', '.join(names)} flats ({train}) have no dark, so frames through them cannot be measured. "
            f"`./ty calibrate dark --for-flats {' '.join(names)}`, in the dark" for (camera, train), names in by.items()]


def camera_state(held):
    # From the keeper's own state file, never by asking it: a keeper warming
    # up answers nothing, and the report must not wait on it.
    state = _read(Path(config.DATA) / "cache" / "keeper.json") or {}
    keeper = bool(state) and host.alive(state.get("pid"))
    if keeper:
        sensor, target = state.get("sensor_c"), state.get("target_c")
        # Said, never acted on: only whoever is running the session ends it.
        hours = (time.time() - (state.get("used_at") or state.get("began") or time.time())) / 3600
        idle = f"; unused for {hours:.1f} h (./ty keeper stop ends the session when nothing more needs it)" if hours >= 1 else ""
        return {"by": "the keeper", "sensor_c": sensor, "target_c": target, "ready": state.get("ready"),
                "words": f"the keeper holds it: sensor {sensor} °C, target {target} °C" + idle}
    if "camera" in held:
        return {"by": held["camera"], "words": f"held by {held['camera']}"}
    return {"by": None, "words": "free"}


def report(now=None, sid=None):
    """The progress report for one session: its own jobs and the house's,
    its events and its busy-until; the computer, camera and mount, which
    every session shares; and how many jobs other sessions have going."""
    now = now or time.time()
    everything = look_all(now)
    held = holds_now(everything)
    listing = [j for j in everything if mine(j, sid)]
    others = [j for j in everything if not mine(j, sid) and j["phase"] in ("running", "stalled", "waiting", "queued")]

    def brief(j):
        g = j["progress"]
        return {"id": j["id"], "name": j["name"], "kind": j["kind"], "phase": j["phase"],
                "step": g.get("step"), "of": g.get("of"), "text": g.get("text") or None,
                "operation": g.get("operation"), "deadline_s": g.get("deadline_s"), "reading": g.get("reading"),
                "waiting": g.get("waiting"), "holds": j["holds"], "stall": j["stall"],
                "last_line": _last_line(j["log"]),
                "last_output_s": round(now - j["last_output"]) if j["last_output"] else None,
                "expect_end": g.get("expect_end"), "started": j.get("started"), "ended": j.get("ended"),
                "after": j.get("after") or [], "needs": j.get("needs") or [], "blocked": j.get("blocked"),
                "result": g.get("result"), "log": j["log"]}

    active = [brief(j) for j in listing if j["phase"] in ("running", "stalled", "waiting", "queued", "blocked")
              and not (j["phase"] == "blocked" and (j.get("ended") or 0) < now - 86400)]
    recent = [brief(j) for j in listing if j["phase"] in ("done", "failed", "vanished")
              and not (j["kind"] == "routine" and j["phase"] == "done")
              and (j.get("ended") or j["last_output"] or 0) > now - 12 * 3600]
    events = open_events(everything, now, sid, acked_too=True)
    return {"open_events": [{k: e.get(k) for k in ("id", "name", "kind", "words", "at", "ask")}
                            for e in events if "acked" not in e],
            "acked_unresolved": [{"id": e["id"], "name": e["name"], "kind": e["kind"], "words": e["words"],
                                  "acked": e["acked"]} for e in events if "acked" in e],
            "other_sessions": len(others),
            # Another session's job still going after that session ended: nobody
            # hears its events (21 December 2026: the skyline session's focuser
            # server ran six hours past it and refused every move).
            "ownerless": [{"name": j["name"], "id": j["id"], "session": owner_of(j)}
                          for j in others if j["phase"] in ("running", "stalled", "waiting")
                          and session_ended(owner_of(j))],
            "jobs": active, "recent": recent, "computer": computer(),
            "camera": camera_state(held), "mount": {"by": held.get("mount"),
                                                    "words": f"held by {held['mount']}" if "mount" in held
                                                    else "free"},
            "busy_until": busy(sid), "underused": underused(computer(), busy(sid), now),
            "calibration_owed": calibration_owed(),
            "owed": [{k: o[k] for k in ("name", "state", "why", "cold", "by")} for o in owed()],
            "unarmed": (len(active_own(everything, sid)) if sid and active_own(everything, sid)
                        and not armed(sid, now) else 0)}


def text(r, now=None):
    now = now or time.time()
    lines = []
    if r["open_events"]:
        lines.append("Needs the agent (ack each: ./ty jobs --ack EVENT \"what was done\"):")
        for e in r["open_events"]:
            ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
            lines.append(f"  ! {_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask}  [{e['id']}]")
    for e in r.get("acked_unresolved") or []:
        lines.append(f"  acked, not resolved: {e['name']} {e['kind']}: {e['words'][:100]} (acked: {e['acked']})")
    for word in r.get("calibration_owed") or []:
        lines.append(f"Owed before any trial with the camera: {word}")
    for o in r.get("owed") or []:
        lines.append(f"Owed: {o['name']}, {o['state'].upper() if 'not' in o['state'] else o['state']}: {o['why']}"
                     + ("; needs the camera already cold" if o["cold"] else "") + (f"; by {_clock(o['by'])}" if o["by"] else "")
                     + (f"; tried: {o['tried']}" if o.get("tried") else "; PUT DOWN TO A PERSON WITH NOTHING SAID OF WHAT WAS TRIED: find out "
                        "whether only they can do it before telling them so" if ON_A_PERSON.search(o.get("why") or "") and not o.get("going") else ""))
    groups = (("running", ("running", "stalled")), ("waiting", ("waiting", "blocked")), ("queued", ("queued",)))
    for title, phases in groups:
        rows = [j for j in r["jobs"] if j["phase"] in phases]
        if not rows:
            continue
        lines.append(f"{title.capitalize()}:")
        for j in rows:
            bits = [f"  {j['name']} ({j['phase']})"]
            if j["step"] is not None:
                bits.append(f"step {j['step']} of {j['of']}" + (f" {j['text']}" if j["text"] else ""))
            if j["operation"]:
                bits.append(j["operation"] + (f" (up to {_ago(j['deadline_s'])})" if j["deadline_s"] else ""))
            if j["reading"]:
                bits.append(j["reading"])
            if j["stall"]:
                bits.append(f"STALLED: {j['stall']}")
            if j["waiting"]:
                w = j["waiting"]
                bits.append(f"waiting {_ago(now - w['since'])}: {w['why']}" + (f"; ends with {w['ask']}" if w.get("ask") else ""))
            if j["holds"]:
                bits.append(f"holds {', '.join(j['holds'])}")
            if j["phase"] == "queued":
                bits.append("after " + ", ".join(j["after"]) if j["after"] else "")
                bits.append("needs " + ", ".join(j["needs"]) if j["needs"] else "")
            if j["blocked"]:
                bits.append(j["blocked"])
            if j["expect_end"]:
                bits.append(f"ends about {_clock(j['expect_end'])}")
            if j["last_line"] and j["phase"] != "queued":
                bits.append(f"last line {_ago(j['last_output_s'] or 0)} ago: {j['last_line'][:120]}")
            lines.append(" · ".join(b for b in bits if b))
    if r["recent"]:
        lines.append("Finished in the last 12 h:")
        for j in r["recent"]:
            said = (j["result"] or j["last_line"] or "")[:150]
            when = j["ended"] or (now - j["last_output_s"] if j["last_output_s"] is not None else None)
            lines.append(f"  {j['name']} {j['phase']} at {_clock(when)}" + (f": {said}" if said else ""))
    c = r["computer"]
    if c:
        parts = []
        if "load" in c:
            parts.append(f"load {c['load']} on {c['cores']} cores")
        if "cpu_reserved" in c:
            parts.append(f"{c['cpu_reserved']} of {c['cpu_budget']} threads reserved")
        if "memory_free_gb" in c:
            parts.append(f"memory {c['memory_free_gb']} of {c['memory_gb']} GB free")
        if "disk_free_gb" in c:
            parts.append(f"disk {c['disk_free_gb']} GB free")
        if "gpu_pct" in c:
            parts.append(f"GPU {c['gpu_pct']:.0f}%")
        lines.append("Computer: " + ", ".join(parts))
    lines.append(f"Camera: {r['camera']['words']}. Mount: {r['mount']['words']}.")
    b = r["busy_until"]
    if committed(b, now):
        lines.append(f"Busy {until_words(b)}: {b.get('why')}")
    if r.get("unarmed"):
        lines.append(f"NOTHING ARMED to wake this session for its {r['unarmed']} job(s) going: run "
                     f"`./ty jobs --wait-event` in the background (or a Monitor on `./ty jobs --watch`)")
    for word in r.get("underused") or []:
        lines.append(f"Underused: {word}")
    for o in r.get("ownerless") or []:
        lines.append(f"Ownerless: {o['name']} is still going but its session ({str(o['session'])[:8]}) has ended: "
                     f"./ty jobs --adopt {str(o['session'])[:8]} takes it over")
    if r.get("other_sessions"):
        lines.append(f"Other sessions have {r['other_sessions']} job{'s' if r['other_sessions'] != 1 else ''} "
                     "going (./ty jobs --all).")
    if not r["jobs"] and not r["open_events"]:
        lines.insert(0, "No job of this session's running, waiting or queued.")
    return "\n".join(lines)


TERMINAL = ("done", "failed", "vanished", "blocked", "cancelled")


def _code_stamp():
    try:
        return Path(__file__).resolve().stat().st_mtime
    except OSError:
        return None


def _code_changed(stamp, what):
    """True, said, when this file has changed since the waiter started: an
    old one goes on running the old code and may misread new records (24
    November 2026: a watch from before "until done" raised on every pass).
    Its ending wakes the session, which starts it again on the new code."""
    if stamp is None or _code_stamp() == stamp:
        return False
    print(f"jobs {what}: the job system's code has changed since this started: start it again "
          f"(./ty jobs {'--watch' if what == 'watch' else '--wait-event'})", flush=True)
    return True
WAITER_BEAT_S = 10


def _waiter(kind, sid):
    """Mark this process as something armed to wake the session (a
    --wait, --wait-event or --watch that the harness is tracking): a file
    with its process, beaten every WAITER_BEAT_S, gone when it ends."""
    folder = home() / "waiters"
    folder.mkdir(parents=True, exist_ok=True)
    f = folder / f"{sid or 'owner'}-{os.getpid()}.json"
    record = {"session": sid, "kind": kind, "pid": os.getpid(), "start": started_at(os.getpid()), "boot": boot_id(),
              "since": time.time()}

    def beat():
        while True:
            try:
                records.write(f, dict(record, beat=time.time()), indent=None)
            except OSError:
                pass
            time.sleep(WAITER_BEAT_S)
    threading.Thread(target=beat, daemon=True).start()
    atexit.register(lambda: f.unlink(missing_ok=True))
    return f


def armed(sid, now=None):
    """Whether something tracked by the harness is waiting to wake this
    session: a --wait, --wait-event or --watch of its own still beating."""
    now = now or time.time()
    try:
        files = list((home() / "waiters").glob("*.json"))
    except OSError:
        return False
    for f in files:
        w = _read(f, {}) or {}
        if not running(w.get("pid"), w.get("start"), w.get("boot")) or now - (w.get("beat") or 0) > 3 * WAITER_BEAT_S:
            try:
                f.unlink()
            except OSError:
                pass
            continue
        if w.get("session") == sid:
            return True
    return False


def active_own(listing, sid):
    """This session's jobs still going (running, waiting, stalled, queued)."""
    return [j for j in listing if mine(j, sid, strict=True) and j["phase"] in ("running", "waiting", "stalled", "queued")]


def wait_job(word, every=5):
    """Block until the job has ended, by the reader's own phases (a finished
    job is "done": 24 November 2026, a waiter grepping for "exited" never
    ended on a success); print its ending; exit 0 only for done."""
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    _waiter("wait", session())
    while True:
        j = look(job_id)
        if j["phase"] in TERMINAL:
            said = j["progress"].get("result") or j.get("blocked") or _last_line(j["log"]) or ""
            print(f"{j['name']} {j['phase']}" + (f": {said}" if said else ""), flush=True)
            sys.exit(0 if j["phase"] == "done" else 1)
        time.sleep(every)


def wait_event(sid=None, every=10):
    """Block until an event needs this session, print it and exit: run in
    the background, its ending is what wakes the session. One open already
    is printed at once."""
    _waiter("wait-event", sid)
    stamp = _code_stamp()
    while True:
        if _code_changed(stamp, "wait-event"):
            return
        try:
            events = open_events(sid=sid)
        except Exception as problem:     # never silence: the agent is woken to see it (MON-04)
            events = [{"at": time.time(), "name": "jobs", "kind": "monitoring fault",
                       "words": f"{type(problem).__name__}: {problem}", "id": f"jobs:fault:{int(time.time())}"}]
        if events:
            for e in events:
                ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
                print(f"{_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask} [{e['id']}]", flush=True)
            return
        time.sleep(every)


def watch(every=15, sid=None):
    """One line per event that needs this session, the ones open now first;
    nothing else, ever. It counts as armed while it runs (a Monitor)."""
    _waiter("watch", sid)
    stamp = _code_stamp()
    shown = set()
    while True:
        if _code_changed(stamp, "watch"):
            return
        try:
            for e in open_events(sid=sid):
                if e["id"] in shown:
                    continue
                shown.add(e["id"])
                ask = f" Ends with: {e['ask']}" if e.get("ask") else ""
                print(f"{_clock(e.get('at'))} {e['name']} {e['kind']}: {e['words']}{ask} [{e['id']}]", flush=True)
        except Exception as problem:     # the watch never ends on a bad record
            print(f"jobs watch: {type(problem).__name__}: {problem}", file=sys.stderr, flush=True)
        time.sleep(every)


def until_time(words, now=None):
    """HH:MM (UT, the next one) or a number of hours."""
    now = now or time.time()
    if ":" in words:
        import calendar
        hour, minute = (int(x) for x in words.split(":"))
        day = time.gmtime(now)
        t = calendar.timegm((day.tm_year, day.tm_mon, day.tm_mday, hour, minute, 0))
        return t + 86400 if t <= now else t
    return now + float(words) * 3600


def tail(word, count):
    job_id = find(word)
    if not job_id:
        raise SystemExit(f"no job {word}")
    path = folder(job_id) / "log.txt"
    try:
        with open(path, "rb") as f:
            f.seek(max(0, f.seek(0, 2) - 200 * count))
            print("\n".join(f.read().decode("utf-8", "replace").splitlines()[-count:]))
    except OSError:
        print(f"(no log yet: {path})")


def main():
    argv = sys.argv[1:]
    if sys.argv[0].endswith(" bg"):
        argv = ["bg"] + argv              # ./ty bg NAME ... arrives without its word
    if argv[:1] == ["_supervise"]:
        cut = argv.index("--")
        job_id, name, kind, after, needs, why, wait = argv[1:cut]
        sys.exit(supervise(job_id, name, kind, [a for a in after.split(",") if a],
                           [n for n in needs.split(",") if n], why, wait == "1", argv[cut + 1:],
                           os.environ.pop("TY_JOB_LOG", "") or None))
    if argv[:1] == ["bg"]:
        cut = argv.index("--") if "--" in argv else len(argv)
        ap = argparse.ArgumentParser(prog="ty bg", description="Start a command as a job.")
        ap.add_argument("name")
        ap.add_argument("--after", action="append", default=[],
                        help="JOB or JOB:done (it finished well), JOB:ended (however it ended), JOB:released (it let go of what "
                             "it held), JOB:MILESTONE")
        ap.add_argument("--needs", default="", help=f"comma-separated: {', '.join(NEEDS)}")
        ap.add_argument("--kind", default="finite", choices=KINDS)
        ap.add_argument("--why", help="what it is for (the person's ask)")
        ap.add_argument("--quiet", type=float, metavar="MINUTES",
                        help="how long a step may run without a line before it counts as stalled (default "
                             f"{QUIET_S // 60} min)")
        ap.add_argument("--wait", action="store_true", help="run in the foreground, its output passed on too")
        ap.add_argument("--action", metavar="A3", help="the open objective's action this job carries out")
        ap.add_argument("--new", metavar="WORDS", help="what is different from the same command's recent "
                        "failures, from the evidence: needed after two in the last 40 minutes")
        ap.add_argument("--later", action="store_true", help="not queued: kept as owed, in front of every session, until "
                        "./ty jobs --start-owed NAME; needs --why")
        ap.add_argument("--cold", action="store_true", help="with --later: it needs the camera already cold, which is then not "
                        "warmed without saying why")
        ap.add_argument("--by", metavar="HH:MM", help="with --later: when its result is needed (UT); an event an hour before")
        ap.add_argument("--tried", metavar="WORDS", help="with --later, for work that waits on a person: what was found to be the cause, what "
                        "else was tried, and why only they can do it")
        args = ap.parse_args(argv[1:cut])
        if args.later and not args.tried and ON_A_PERSON.search(args.why or ""):
            ap.error("this is put down as waiting on a person: say with --tried what the cause was found to be, what else was tried and why only "
                     "they can do it. A command that failed is not a task that can't be done (AGENTS.md, \"When something fails\")")
        if (args.cold or args.by) and not args.later:
            ap.error("--cold and --by go with --later")
        if args.later and (not args.why or args.after or args.wait or not argv[cut + 1:]):
            ap.error("--later needs --why and a command, and takes neither --after nor --wait")
        if args.action:
            os.environ["TY_ACTION"] = args.action
        needs = [n for n in args.needs.split(",") if n]
        unknown = [n for n in needs if n not in NEEDS and not (n.startswith("cpu:") and n[4:].isdigit() and int(n[4:]) > 0)]
        if unknown:
            ap.error(f"unknown needs: {', '.join(unknown)}")
        loose = outside_script(argv[cut + 1:])
        if loose and os.environ.get("CLAUDECODE"):
            # 2 December 2026: an agent ran a scratch script as a job, with
            # its progress thrown away, for the fourth time after the person
            # asked (18, 19, 24 November). A job an agent starts runs code
            # kept in the checkout, which reports through activity.job.
            raise SystemExit(f"ty bg: {loose} is outside the checkout. Write it as a project command that "
                             "reports its progress through activity.job (AGENTS.md, Conventions), then run that.")
        if args.later:
            owe(args.name, argv[cut + 1:], args.why, needs, args.cold, until_time(args.by) if args.by else None, args.tried)
            print(f"{args.name} is owed, NOT queued: nothing starts it. ./ty jobs --start-owed {args.name}")
            return
        failed = recent_failures(argv[cut + 1:])
        if len(failed) >= 2 and os.environ.get("CLAUDECODE") and not args.new:
            # 9 December 2026: the same LED search and centring were started
            # again and again for 21 minutes, each patched and rerun, while the
            # LED was in plain view; one picture and one move did it in two.
            # AGENTS.md has said since November to stop after two failures the
            # same way; a rule that is only read did not stop it, so this does.
            raise SystemExit(
                f"ty bg: {' '.join(argv[cut + 1:cut + 3])} has failed or been stopped {len(failed)} times in the "
                f"last {REPEAT_WINDOW_S // 60} min ({', '.join(failed[:4])}). Look at the evidence first: the "
                "last picture (web/landmark.jpg, web/latest.jpg), the log's last lines, what the person said. "
                "Then either do the step another way (by hand: snap.py, one move, snap.py) or say with --new "
                "what is different this time and why it will work.")
        try:
            result = launch(args.name, argv[cut + 1:], args.after, needs, args.kind, args.why, args.wait,
                            quiet_s=args.quiet * 60 if args.quiet else None)
        except NotQueued as problem:
            raise SystemExit(f"ty bg: {problem}") from None
        if args.wait:
            sys.exit(result)
        j = look(result)
        print(f"{result} {j['phase']}  log: {j['log']}")
        return
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name", nargs="?", help="a job, for --tail")
    ap.add_argument("--tail", type=int)
    ap.add_argument("--watch", action="store_true")
    ap.add_argument("--wait", metavar="JOB", help="block until the job has ended (done, failed, vanished, blocked, "
                                                  "cancelled); exit 0 only for done")
    ap.add_argument("--wait-event", action="store_true",
                    help="block until an event needs this session, print it and exit: run it in the background "
                         "so its ending wakes the session")
    ap.add_argument("--ack", nargs=2, metavar=("EVENT", "WORDS"))
    ap.add_argument("--busy-until", nargs=2, metavar=("TIME", "WORDS"))
    ap.add_argument("--stop", metavar="JOB")
    ap.add_argument("--state", metavar="JOB", help="one job's phase and last line, as JSON (remote.py asks it)")
    ap.add_argument("--requeue", metavar="JOB", help="queue a job lost with a restart again, as it was asked")
    ap.add_argument("--start-owed", metavar="NAME", help="queue a piece of owed work now (./ty bg NAME --later)")
    ap.add_argument("--drop-owed", nargs=2, metavar=("NAME", "WHY"), help="owed work no longer wanted, and why")
    ap.add_argument("--adopt", metavar="SESSION", help="take over another session's jobs, events and "
                    "busy-until (the start of its id, as --all shows): a handover to this session")
    ap.add_argument("--left", action="store_true", help="everything this session still owns or has left behind, and what "
                    "ended sessions left; exit 1 while anything is on it without a named owner")
    ap.add_argument("--clear", nargs=2, metavar=("JOB", "WHY"), help="a dead entry off the lists: blocked for good, or ended "
                    "and never acked; \"dead\" for every one")
    ap.add_argument("--name", dest="name_owner", nargs=3, metavar=("ITEM", "OWNER", "WHY"),
                    help="an item of --left that waits for somebody named")
    ap.add_argument("--all", action="store_true", help="every session's jobs and events, not only this one's")
    ap.add_argument("--force", action="store_true", help="with --stop, --clear or --requeue: another session's job, on the person's say")
    ap.add_argument("--objective", metavar="WORDS", help="the owner's objective, supervised until closed "
                    "(objective.py): review due events, clear sky with no work on it, its steps' ends")
    ap.add_argument("--criteria", nargs="+", default=[], metavar="C", help="with --objective: what proves it met")
    ap.add_argument("--mode", choices=["motion", "engineering", "waiting", "observing", "processing"],
                    help="with --objective or --review: how often a review is due (2, 5, 5, 15, 30 min)")
    ap.add_argument("--tag", nargs="+", default=[], metavar="WORD",
                    help="with --objective: words in the names or commands of jobs that work on it")
    ap.add_argument("--contingency", nargs=2, action="append", default=[], metavar=("WHEN", "WHAT"),
                    help="with --objective: the owner's fallback, WHEN cloud, clear or failure")
    ap.add_argument("--evidence", metavar="WORDS", help="a result towards the open objective (with --action A3)")
    ap.add_argument("--action", metavar="A3", help="with --evidence: the action it is the result of")
    ap.add_argument("--real", action="store_true", help="with --evidence: seen on the real equipment, not a simulator")
    ap.add_argument("--review", metavar="ASSESSMENT", help="the reassessment that clears a review due; with --next")
    ap.add_argument("--next", metavar="STEP", help="with --review: the next step towards the objective")
    ap.add_argument("--allow", nargs="+", default=[], metavar="ID",
                    help="with --review: schedule steps let go ahead while the objective is open, on purpose")
    ap.add_argument("--objective-close", nargs=2, metavar=("HOW", "WHY"), help="met, blocked or set-aside, and why")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    sid = None if args.all else session()
    if args.objective or args.evidence or args.review or args.objective_close:
        import objective
        me = session()
        if args.objective:
            if not args.criteria:
                raise SystemExit("--objective needs --criteria: what proves it met")
            o = objective.open_one(home(), me, args.objective, args.criteria, args.mode or "engineering", args.tag,
                                   contingencies=args.contingency)
        elif args.evidence:
            o = objective.evidence(home(), me, args.evidence, action=args.action, real=args.real)
        elif args.review:
            if not args.next:
                raise SystemExit("--review needs --next: the next step towards the objective")
            o = objective.review(home(), me, args.review, args.next, args.mode, allow=args.allow)
        else:
            o = objective.close(home(), me, *args.objective_close)
            print(f"objective closed: {o['status']} ({o['closed_why']})")
            return
        print(objective.brief(o))
        return
    if args.watch:
        return watch(sid=sid)
    if args.requeue:
        print(f"queued again as {requeue(args.requeue, args.force)}")
        return
    if args.start_owed:
        job_id = start_owed(args.start_owed)
        print(f"{job_id} {look(job_id)['phase']}")
        return
    if args.drop_owed:
        drop_owed(*args.drop_owed)
        print(f"{args.drop_owed[0]} is no longer owed")
        return
    if args.adopt:
        took = adopt(args.adopt, session())
        print(f"this session now answers for {took[:8]}'s jobs, events and busy-until")
        return 0
    if args.clear:
        n = clear(*args.clear, force=args.force)
        print(f"{n} dead entr{'ies' if n != 1 else 'y'} cleared")
        return
    if args.name_owner:
        name_owner(*args.name_owner, session())
        print(f"{args.name_owner[0]} waits for {args.name_owner[1]}")
        return
    if args.left:
        rows = left(session())
        print(left_text(rows))
        return 1 if any(not x["owner"] for x in rows) else 0
    if args.ack:
        n = ack(*args.ack, sid=session())       # an ack is always this session's, --all or not
        print(f"{n} event{'s' if n != 1 else ''} marked dealt with")
        return
    if args.busy_until and args.busy_until[0] == "off":
        busy_file(sid).unlink(missing_ok=True)
        print("the commitment is ended: " + args.busy_until[1])
        return
    if args.busy_until and args.busy_until[0] == "done":
        home().mkdir(parents=True, exist_ok=True)
        records.write(busy_file(sid), {"until": None, "done": True, "why": args.busy_until[1], "set": time.time(),
                                       "session": sid})
        print("busy until it is all done: an idle event whenever no work is getting done, until "
              "./ty jobs --busy-until off WORDS")
        return
    if args.wait:
        return wait_job(args.wait)
    if args.wait_event:
        return wait_event(sid=session())
    if args.busy_until:
        until = until_time(args.busy_until[0])
        home().mkdir(parents=True, exist_ok=True)
        records.write(busy_file(sid), {"until": until, "why": args.busy_until[1], "set": time.time(), "session": sid})
        print(f"busy until {_clock(until)}: an idle event whenever nothing runs or is queued before then")
        return
    if args.stop:
        print(stop(args.stop, args.force))
        return
    if args.state:
        found = find(args.state)
        j = look(found) if found else {"phase": "unknown", "log": ""}
        print(json.dumps({"phase": j["phase"], "last_line": _last_line(j["log"]) if j["log"] else None}))
        return
    if args.name:
        return tail(args.name, args.tail or 20)
    import interface
    if args.json:
        return interface.emit(interface.run("jobs", lambda: report(sid=sid)))
    print(text(report(sid=sid)))


if __name__ == "__main__":
    sys.exit(main())
