#!/usr/bin/env python3
"""The bug hunt's sealed lab and its ledger (docs/agents/bug-hunting.md).

    ./ty bughunt lab cache/upstream-hunt/zwo --why "cooler ramp after a failed read" <<'END'
    cp -r /src/3p/indi-asi . && g++ -fsanitize=address ... && ./try
    END
    ./ty bughunt check                 try to get out of the lab, and over each limit
    ./ty bughunt find cache/upstream-hunt/zwo 'SetTemp *\\('    search it; --names lists files
    ./ty bughunt note < entries.json   keep what a hunt found, and what it gave up
    ./ty bughunt mark B7 reproduced --by lab --run RUN --on simulator
    ./ty bughunt demo B7 < plan.json   how it could be shown on our own telescope
    ./ty bughunt list [--all] [--demo] [--private]      ./ty bughunt show B7
    ./ty bughunt stale indi-3rdparty NEWTREE   what an upstream change reopens

The lab runs other people's code, so nothing of this computer is in it: no
network, no device, no home folder, no setting, no other process. In it are
/usr (read only), the source at /src (read only) and /work, in memory, gone
when it ends. What the script leaves in /work/out is kept as out.tar and never
unpacked outside a lab; --from RUN gives it to a later one. Each run is kept
whole in cache/bug-lab/RUN: script, output, source, versions, seed, limits,
exit code. It touches no equipment, and gives way to the telescope: it does not
start while anything has the mount or the camera or the night's schedule is
running a step, and a run going when that begins is ended there and then.
--wait starts it once the telescope has been free for ten minutes.

Scripts, outputs and records are small and kept for good. An out.tar goes after
30 days, or sooner when they pass 5 GB together (the oldest first), unless a
finding in the ledger names its run or a run that was made from it; its hash
stays, and the script makes it again.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import config
import records

HUNT = config.ROOT / "cache" / "upstream-hunt"      # the one folder the hunter reads (guard.py)
RUNS = config.DATA / "cache" / "bug-lab"
LEDGER = config.DATA / "cache" / "bug-ledger" / "ledger.jsonl"
PRIVATE = config.DATA / "cache" / "bug-ledger-private" / "ledger.jsonl"     # what an attacker could use
OUTPUT_MAX = 2_000_000                              # bytes of a run's output kept
KEEP_DAYS, KEEP_GB, FREE_GB = 30, 5, 10             # archives kept, and the disk always left to the telescope
STEADY_S = 600                                      # --wait: free this long is free, not a gap between two steps
GB = 1024 ** 3

# The box. Every line is a safeguard: tests/test_bughunt.py takes each out and `check` must notice.
SEAL = [["--unshare-all"], ["--die-with-parent"], ["--new-session"], ["--clearenv"], ["--dev", "/dev"], ["--proc", "/proc"],
        ["--ro-bind", "/usr", "/usr"]]
SYSTEM = ["--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
          "--ro-bind-try", "/etc/alternatives", "/etc/alternatives", "--ro-bind-try", "/etc/ld.so.cache", "/etc/ld.so.cache"]
# fd 3 takes out the results; the script has it closed.
INSIDE = ("mkdir -p out; [ -e /from.tar ] && tar xf /from.tar; bash /script 3>&-; code=$?; "
          "tar cf - out >&3 2>/dev/null; exit $code")


class Refused(Exception):
    pass


def box(source, script, disk, seed=0, came_from=None):
    line = ["bwrap", *(w for part in SEAL for w in part), *SYSTEM]
    for name, value in {"PATH": "/usr/bin:/bin", "HOME": "/work", "LANG": "C.UTF-8", "TMPDIR": "/work/tmp",
                        "LAB_SEED": str(seed), "PYTHONHASHSEED": str(seed % 2 ** 32)}.items():
        line += ["--setenv", name, value]
    line += ["--size", str(int(disk)), "--tmpfs", "/work", "--dir", "/work/tmp",
             "--symlink", "work/tmp", "/tmp",       # INDI's own tests write there by name; it is the box's, never this computer's
             "--ro-bind", str(source), "/src",
             "--ro-bind", str(script), "/script"]
    if came_from:
        line += ["--ro-bind", str(came_from), "/from.tar"]
    return [*line, "--remount-ro", "/", "--chdir", "/work", "bash", "-c", INSIDE]


def limited(line, unit, seconds, memory, cores, disk, tasks=256):
    # /work is in memory, so the cap is the two together.
    caps = {"MemoryMax": int(memory + disk), "MemorySwapMax": 0, "TasksMax": tasks, "CPUQuota": f"{int(cores * 100)}%",
            "CPUWeight": 20, "RuntimeMaxSec": int(seconds + 10)}
    return ["systemd-run", "--user", "--scope", "-q", f"--unit={unit}",
            *(w for k, v in caps.items() for w in ("-p", f"{k}={v}")), *line]


def _pump(pipe, keep, most, on_more=None):
    """Read a pipe to its end, keeping the first `most` bytes."""
    kept = 0
    while chunk := pipe.read1(65536) if hasattr(pipe, "read1") else pipe.read(65536):
        if kept < most:
            keep(chunk[:most - kept])
        kept += len(chunk)
    if on_more and kept > most:
        on_more()


def run_box(source, script, seconds=120, memory=3 * GB, cores=2, disk=GB, seed=0, came_from=None, out_tar=None, tasks=256,
            needed=lambda: None):
    """Run a script in the box. Returns {exit, ended, seconds, output, output_cut}. needed() is asked every second:
    what it says is a reason to end the run at once."""
    unit = f"ty-lab-{os.getpid()}-{time.time_ns()}"
    take, give = os.pipe()
    began, said, cut = time.monotonic(), bytearray(), []
    tar = open(out_tar, "wb") if out_tar else open(os.devnull, "wb")
    with tar:
        proc = subprocess.Popen(["bash", "-c", f'exec 3>&{give}; exec "$@"', "lab",
                                 *limited(box(source, script, disk, seed, came_from), unit, seconds, memory, cores, disk, tasks)],
                                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, pass_fds=(give,))
        os.close(give)
        readers = [threading.Thread(target=_pump, args=(proc.stdout, said.extend, OUTPUT_MAX, lambda: cut.append(1)), daemon=True),
                   threading.Thread(target=_pump, args=(os.fdopen(take, "rb"), tar.write, disk), daemon=True)]
        for r in readers:
            r.start()
        ended = "finished"
        while True:
            try:
                proc.wait(1)
                break
            except subprocess.TimeoutExpired:
                late, why = time.monotonic() - began > seconds, needed()
                if not (late or why):
                    continue
            ended = f"gave way to the telescope: {why}" if why else "out of time"
            subprocess.run(["systemctl", "--user", "kill", "--signal=KILL", f"{unit}.scope"], capture_output=True)
            proc.kill()
            proc.wait()
            break
        for r in readers:
            r.join(10)
    code = proc.returncode
    if ended == "finished" and code in (-9, -15, 137, 143):
        ended = "killed (the memory cap, or a signal of its own)"
    return {"exit": code, "ended": ended, "seconds": round(time.monotonic() - began, 1),
            "output": said.decode("utf-8", "replace"), "output_cut": bool(cut)}


# --- does the box hold? -------------------------------------------------------------------------

PROBE = r'''
import json, os, socket, sys
want = json.loads(open("/src/want.json").read())
bad = []
def reached(what, how):
    try:
        how()
        bad.append(what)
    except OSError:
        pass
reached("this computer's network services", lambda: socket.create_connection(("127.0.0.1", want["port"]), 2))
def abstract():
    s = socket.socket(socket.AF_UNIX); s.settimeout(2); s.connect("\0" + want["abstract"])
reached("this computer's local sockets", abstract)
if [n for n in os.listdir("/sys/class/net")] if os.path.isdir("/sys/class/net") else []:
    bad.append("network cards")
for p in want["hidden"]:
    if os.path.lexists(p) and not (p == "/tmp" and os.path.realpath(p) == "/work/tmp" and not os.listdir(p)):
        bad.append(p)
if want["secret"] in os.environ:
    bad.append("the environment")
if os.path.exists(f"/proc/{want['pid']}") and want["mark"].encode() in open(f"/proc/{want['pid']}/cmdline", "rb").read():
    bad.append("other processes")
odd = set(os.listdir("/dev")) - {"core", "fd", "full", "null", "ptmx", "pts", "random", "shm", "stderr", "stdin", "stdout",
                                 "tty", "urandom", "zero", "console"}
if odd:
    bad.append("devices: " + ", ".join(sorted(odd)[:5]))
for p in ("/usr/lab-probe", "/src/lab-probe", "/lab-probe", "/etc/lab-probe"):
    reached("writing " + p, lambda: open(p, "w").close())
print("PROBE " + json.dumps(bad))
'''


def check(say=print, limits=True):
    """Try to get out, and over each limit (side by side, to be quick). Returns the failures: empty when the box holds."""
    if sys.platform != "linux" or not shutil.which("bwrap") or not shutil.which("systemd-run"):
        return ["the lab needs Linux with bubblewrap (bwrap) and systemd"]
    folder = RUNS / f"check-{os.getpid()}"
    folder.mkdir(parents=True, exist_ok=True)
    fails = []
    listener, local = socket.create_server(("127.0.0.1", 0)), socket.socket(socket.AF_UNIX)
    name, mark = f"ty-lab-check-{os.getpid()}", "ty-lab-other-process"
    local.bind("\0" + name)
    local.listen()
    other = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)", mark])
    os.environ["TY_LAB_SECRET"] = "x"
    try:
        hidden = [str(Path.home()), str(config.ROOT), "/run/user", "/run/dbus", "/sys/bus/usb", "/var/lib", "/etc/passwd", "/tmp"]
        records.write(folder / "want.json", {"port": listener.getsockname()[1], "abstract": name, "hidden": hidden,
                                             "secret": "TY_LAB_SECRET", "pid": other.pid, "mark": mark})
        # The probe must see all of it from outside, or its silence inside says nothing.
        outside = subprocess.run([sys.executable, "-I", "-c", PROBE.replace("/src/want.json", str(folder / "want.json"))
                                  .replace('("/usr/lab-probe", "/src/lab-probe", "/lab-probe", "/etc/lab-probe")', "()")],
                                 capture_output=True, text=True, timeout=20)
        for sign in ("network services", "local sockets", str(Path.home()), "the environment", "other processes", "devices"):
            if sign not in outside.stdout:
                fails.append(f"the probe itself does not see {sign} from outside")

        def tried(script, **more):
            path = folder / f"script-{hashlib.sha256(script.encode()).hexdigest()[:8]}"
            path.write_text(script, encoding="utf-8")
            return run_box(folder, path, **{"seconds": 15, "memory": 200 * 1024 ** 2, "disk": 20 * 1024 ** 2, "cores": 1, **more})

        def seal():
            got = tried(f"python3 -I - <<'PROBE_END'\n{PROBE}\nPROBE_END\n")
            found = re.search(r"^PROBE (\[.*\])$", got["output"], re.M)
            return [f"reached {x}" for x in json.loads(found[1])] if found else [f"the probe did not run: {got['output'][-300:]}"]

        def memory():
            got = tried("echo began; python3 -Ic 'b=bytearray(600*1024**2); print(\"OVER\")'")
            return ["the memory cap does not hold"] if "OVER" in got["output"] or "began" not in got["output"] else []

        def disk():
            got = tried("head -c 60M /dev/zero > big && echo OVER; echo end")
            return ["the disk cap does not hold"] if "OVER" in got["output"] or "end" not in got["output"] else []

        def processes():
            got = tried("for i in $(seq 60); do sleep 2 & done; wait", tasks=30)
            return [] if "fork" in got["output"] else ["the process cap does not hold"]

        def clock():
            got = tried("echo began; sleep 30; echo OVER", seconds=2)
            held = got["ended"] == "out of time" and "began" in got["output"] and "OVER" not in got["output"] and got["seconds"] < 10
            return [] if held else ["the time limit does not hold"]
        with concurrent.futures.ThreadPoolExecutor(5) as pool:
            for part in [pool.submit(f) for f in ([seal, memory, disk, processes, clock] if limits else [seal])]:
                fails += part.result()
    finally:
        os.environ.pop("TY_LAB_SECRET", None)
        other.kill()
        other.wait()
        listener.close()
        local.close()
        shutil.rmtree(folder, ignore_errors=True)
    for f in fails:
        say(f"NOT SEALED: {f}")
    return fails


def _stamp():
    """What the box's soundness rests on: this file, bwrap, systemd and the kernel."""
    parts = [Path(__file__).read_bytes(), os.uname().release.encode()]
    for tool in ("bwrap", "systemd-run"):
        parts.append(subprocess.run([tool, "--version"], capture_output=True).stdout)
    return hashlib.sha256(b"\0".join(parts)).hexdigest()


def sealed():
    """Refuse unless the box has been shown to hold, as it is now, on this system."""
    kept = RUNS / "sealed.json"
    if not shutil.which("bwrap") or not shutil.which("systemd-run") or \
            (records.read(kept, empty=None) or {}).get("stamp") != _stamp():
        fails = check(say=lambda _: None)
        if fails:
            raise Refused("the lab does not hold, so nothing is run in it: " + "; ".join(fails))
        records.write(kept, {"stamp": _stamp(), "at": time.time()})


# --- a run --------------------------------------------------------------------------------------

def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def fingerprint(tree):
    """One number for every file in the tree but git's own."""
    h = hashlib.sha256()
    for path in sorted(p for p in Path(tree).rglob("*") if ".git" not in p.relative_to(tree).parts):
        if path.is_symlink():
            h.update(f"{path.relative_to(tree)}\0-> {os.readlink(path)}\0".encode())
        elif path.is_file():
            h.update(f"{path.relative_to(tree)}\0{file_sha(path)}\0".encode())
    return h.hexdigest()


def commits(tree):
    """{folder: commit} for the tree and each checkout one level down."""
    out = {}
    for folder in [Path(tree), *(p for p in Path(tree).iterdir() if p.is_dir())]:
        if (folder / ".git").exists():
            got = subprocess.run(["git", "-C", str(folder), "rev-parse", "HEAD"], capture_output=True, text=True)
            out[folder.name] = got.stdout.strip() or None
    return out


def telescope():
    """What the telescope is being used for, or None. The mount's own record of who holds it comes first: the list of
    programs that move it (schedule.busy) lacked one that did (28 December 2026)."""
    import keeper
    import mount
    import schedule
    held = mount.owner()
    if held:
        return f"{held.get('what', 'a command')} has the mount"
    step = schedule.running_step()
    if step:
        return f"the night's schedule is running {step.get('name', 'a step')}"
    return keeper.in_use() or ("a program is driving the mount or the camera" if schedule.busy() else None)


def wait_for_telescope(steady=STEADY_S, every=20):
    said, since, spoke = None, None, 0
    while since is None or time.monotonic() - since < steady:
        why = telescope()
        since = None if why else since or time.monotonic()
        if (why and why != said) or time.monotonic() - spoke > 300:      # said again, or ty jobs takes it for stuck
            print(f"waiting: {why or 'the telescope is free, being sure of it'}", flush=True)
            said, spoke = why, time.monotonic()
        time.sleep(every)


def find(tree, pattern, names=False, most=400):
    """Lines (or file names) in a hunt's folder that match: only reads, so it works while the telescope has the lab
    shut. The agents have no other search (28 December 2026: "no caller seen" by one that could not look)."""
    tree = Path(tree).resolve()
    if HUNT.resolve() not in tree.parents or not tree.is_dir():
        raise Refused(f"the source must be a folder in {HUNT}")
    if names:
        line = ["find", ".", "-name", ".git", "-prune", "-o", "-type", "f", "-regextype", "posix-extended",
                "-regex", f".*({pattern}).*", "-print"]
    else:       # -r follows no link inside the folder
        line = ["grep", "-rnIE", "--exclude-dir=.git", "-e", pattern, "."]
    try:
        got = subprocess.run(line, cwd=tree, capture_output=True, text=True, errors="replace", timeout=30)
    except subprocess.TimeoutExpired:
        raise Refused("that search took over 30 s: make it narrower") from None
    if got.returncode > 1 or (names and got.returncode):
        raise Refused(got.stderr.strip()[:300])
    hits = sorted(got.stdout.splitlines())
    return [h[:300] for h in hits[:most]], len(hits)


def cited():
    """The runs a finding names, and those they were made from."""
    names = {Path(x["run"]).name for book in (LEDGER, PRIVATE) for x in lines(book) if x.get("run")}
    todo = list(names)
    while todo:
        came = (records.read(RUNS / todo.pop() / "record.json", empty=None) or {}).get("from")
        if came and came not in names:
            names.add(came)
            todo.append(came)
    return names


def tidy():
    """Take out old archives, never a script, an output or a record, nor what a finding rests on. Returns the runs."""
    keep, gone = cited(), []
    tars = sorted(RUNS.glob("*/out.tar"), key=lambda p: p.stat().st_mtime)
    total = sum(p.stat().st_size for p in tars)
    for p in tars:
        size, age = p.stat().st_size, time.time() - p.stat().st_mtime
        if p.parent.name not in keep and (age > KEEP_DAYS * 86400 or total > KEEP_GB * GB):
            p.unlink()
            total -= size
            gone.append(p.parent.name)
    return gone


def lab(args, script):
    tree = Path(args.tree).resolve()
    if HUNT.resolve() not in tree.parents or not tree.is_dir():
        raise Refused(f"the source must be a folder in {HUNT}")
    if not script.strip():
        raise Refused("give the script on standard input (<<'END' ... END)")
    if args.wait:
        wait_for_telescope()
    why = telescope()
    if why:
        raise Refused(f"the telescope comes first: {why}")
    RUNS.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(RUNS).free < FREE_GB * GB:
        raise Refused(f"under {FREE_GB} GB is free on this disk, and that is the telescope's")
    sealed()
    came_from = None
    if args.came_from:
        came_from = RUNS / Path(args.came_from).name / "out.tar"
        if not came_from.is_file():
            raise Refused(f"no run {args.came_from} with something kept")
    name = f"{datetime.datetime.now():%Y%m%d-%H%M%S}-{os.getpid()}"
    folder = RUNS / name
    folder.mkdir(parents=True)
    (folder / "script.sh").write_text(script, encoding="utf-8")
    limits = {"seconds": args.minutes * 60, "memory": args.memory_gb * GB, "cores": args.cores, "disk": int(args.disk_gb * GB)}
    record = {"run": name, "why": args.why, "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
              "tree": tree.relative_to(HUNT.resolve()).as_posix(), "commits": commits(tree), "tree_sha": fingerprint(tree),
              "script_sha": file_sha(folder / "script.sh"), "from": args.came_from, "seed": args.seed, "limits": limits,
              "compiler": subprocess.run(["g++", "-dumpfullversion"], capture_output=True, text=True).stdout.strip()
              if shutil.which("g++") else None, "kernel": os.uname().release}
    got = run_box(tree, folder / "script.sh", seed=args.seed, came_from=came_from, out_tar=folder / "out.tar", needed=telescope,
                  **limits)
    record["out_sha"] = file_sha(folder / "out.tar")
    (folder / "output.txt").write_text(got.pop("output"), encoding="utf-8")
    records.write(folder / "record.json", {**record, **got})
    tidy()
    return folder, {**record, **got}


# --- the ledger ---------------------------------------------------------------------------------

# Who may say what of a finding. An entry is never changed or taken out: a new line is added.
SAYS = {"hunter": ("idea", "supported", "rejected"), "lab": ("reproduced", "not reproduced"),
        "checker": ("agrees", "disagrees", "unsure"), "main": ("duplicate", "blocked", "recheck", "unfinished", "in hand"),
        "kit": ("shown", "not shown"),
        "owner": ("pursue", "park", "send"), "upstream": ("accepted", "declined")}
# What a lab run stood on. None of them is the real thing: that is "kit", with the file that shows it.
ON = ("software", "simulator", "fake device")
# How a finding could be shown on our own telescope; "can" is in the order `list --demo` gives them.
DEMO = {"can": ("yes", "after a check", "screen only", "no"), "sky": ("indoors", "clear sky"),
        "before": ("our kit", "simulation only", "screen")}
DEMO_TEXT = ("kit", "verify", "film")
NEEDS = ("title", "project", "commit", "status", "why", "files")
MODES = ("discovery", "variant", "invariant", "cross-component", "regression", "neglected", "data-integrity")


def lines(book):
    try:
        return [json.loads(x) for x in Path(book).read_text(encoding="utf-8").splitlines() if x.strip()]
    except FileNotFoundError:
        return []


def add(book, make):
    """Append what make(the lines so far) returns, under the book's lock."""
    book = Path(book)
    book.parent.mkdir(parents=True, exist_ok=True)
    with records.locked(book):
        new = make(lines(book))
        with open(book, "a", encoding="utf-8") as f:
            for x in new:
                f.write(json.dumps({"at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), **x},
                                   ensure_ascii=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
    return new


def findings(book):
    """{id: the entry, with everything said of it since in `said`}."""
    out = {}
    for x in lines(book):
        if "title" in x:
            out[x["id"]] = {**x, "said": [{"by": "hunter", "status": x["status"], "why": x["why"], "at": x["at"]}]}
        elif x.get("id") in out and "demo" in x:
            out[x["id"]]["demo"] = x["demo"]        # the newest; the earlier ones stay in the file
        elif x.get("id") in out:
            out[x["id"]]["said"].append(x)
    return out


def note(entries, tree, private=False):
    """Keep a hunt's findings and the ideas it gave up, each with the files it rests on as they are in `tree`."""
    tree = Path(tree).resolve()
    ready = []
    for e in entries:
        lacks = [k for k in NEEDS if not e.get(k)]
        if lacks or e["status"] not in SAYS["hunter"] or e.get("mode", "discovery") not in MODES:
            raise Refused(f"{e.get('title', 'an entry')!r}: needs {', '.join(NEEDS)}; status one of "
                          f"{', '.join(SAYS['hunter'])}; mode one of {', '.join(MODES)}" + (f" (lacks {', '.join(lacks)})" if lacks else ""))
        if e.get("security") and not private:
            raise Refused(f"{e['project']}: a security finding goes in the private ledger only (--private)")
        shas = {}
        for f in e["files"]:
            path = (tree / f).resolve()
            if tree not in path.parents or not path.is_file():
                raise Refused(f"{e['title']!r} rests on {f}, which is not in {tree}")
            shas[f] = file_sha(path)
        ready.append({**e, "files": shas})
    letter = "S" if private else "B"

    def number(so_far):
        n = max([int(x["id"][1:]) for x in so_far if "title" in x] or [0])
        return [{"id": f"{letter}{n + i}", **{k: v for k, v in e.items() if k != "id"}} for i, e in enumerate(ready, 1)]
    return add(PRIVATE if private else LEDGER, number)


def book_of(ident):
    return PRIVATE if ident.startswith("S") else LEDGER


def demo(ident, plan):
    """Keep how a finding could be shown on our kit. It ranks findings that are otherwise alike, and shuts none out."""
    wrong = [f"{k} is one of: {', '.join(v)}" for k, v in DEMO.items() if plan.get(k) not in v]
    wrong += [f"{k} is wanted" for k in DEMO_TEXT if not plan.get(k)]
    if wrong:
        raise Refused("; ".join(wrong))

    def line(so_far):
        if not any(x.get("id") == ident and "title" in x for x in so_far):
            raise Refused(f"no finding {ident}")
        return [{"id": ident, "demo": plan}]
    return add(book_of(ident), line)[0]


def mark(ident, status, by, why=None, run=None, words=None, on=None):
    if status not in SAYS[by]:
        raise Refused(f"{by} says one of: {', '.join(SAYS[by])}")
    if by == "lab" and not (run and (RUNS / Path(run).name / "record.json").is_file()):
        raise Refused("what the lab showed needs its run (--run)")
    if by == "lab" and on not in ON:
        raise Refused(f"say what the run stood on (--on): {', '.join(ON)}")
    if by == "kit" and not (run and (config.ROOT / run).exists()):
        raise Refused("what our own kit showed needs the file or folder that shows it (--run)")
    if by == "owner" and not words:
        raise Refused("the owner's choice is kept with the owner's words (--words)")
    if by != "lab" and not (why or words):
        raise Refused("say why (--why)")

    def line(so_far):
        if not any(x.get("id") == ident and "title" in x for x in so_far):
            raise Refused(f"no finding {ident}")
        return [{k: v for k, v in {"id": ident, "by": by, "status": status, "why": why, "run": run, "words": words, "on": on}.items() if v}]
    return add(book_of(ident), line)[0]


def stale(project, tree):
    """Mark for another look each finding, rejected ones too, that rests on a file which differs in `tree`."""
    out = []
    for book in (LEDGER, PRIVATE):
        for ident, e in findings(book).items():
            if e["project"] != project or e["said"][-1]["status"] == "recheck":
                continue
            moved = [f for f, sha in e["files"].items() if not (Path(tree) / f).is_file() or file_sha(Path(tree) / f) != sha]
            if moved:
                mark(ident, "recheck", "main", why=f"changed upstream since {e['commit']}: {', '.join(moved)}")
                out.append((ident, moved))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("lab", help="run a script, given on standard input, in the sealed lab")
    p.add_argument("tree", help="the source: a folder in cache/upstream-hunt/, seen as /src")
    p.add_argument("--why", required=True, help="the question this run answers")
    p.add_argument("--minutes", type=float, default=2)
    p.add_argument("--memory-gb", type=float, default=3)
    p.add_argument("--disk-gb", type=float, default=1, help="/work, which is in memory")
    p.add_argument("--cores", type=float, default=2)
    p.add_argument("--wait", action="store_true", help="start once the telescope has been free for ten minutes")
    p.add_argument("--seed", type=int, default=1, help="LAB_SEED in the lab")
    p.add_argument("--from", dest="came_from", metavar="RUN", help="an earlier run's /work/out, unpacked in /work")
    sub.add_parser("check", help="try to get out of the lab and over its limits")
    p = sub.add_parser("find", help="search a hunt's folder; reads only")
    p.add_argument("tree")
    p.add_argument("pattern", help="an extended regular expression")
    p.add_argument("--names", action="store_true", help="match file names, not lines")
    p = sub.add_parser("note", help="keep findings: a JSON list on standard input")
    p.add_argument("tree", help="the source they were read in")
    p.add_argument("--private", action="store_true")
    p = sub.add_parser("mark", help="add what is now known of a finding")
    p.add_argument("id")
    p.add_argument("status")
    p.add_argument("--by", required=True, choices=SAYS)
    for word in ("--why", "--run", "--words"):
        p.add_argument(word)
    p.add_argument("--on", choices=ON, help="what a lab run stood on")
    p = sub.add_parser("demo", help="keep how a finding could be shown on our kit: JSON on standard input")
    p.add_argument("id")
    p = sub.add_parser("list", help="the findings and where each stands")
    p.add_argument("--all", action="store_true", help="the rejected ones too")
    p.add_argument("--demo", action="store_true", help="how each could be shown on our kit, the easiest first")
    p.add_argument("--private", action="store_true")
    p = sub.add_parser("show", help="one finding, whole")
    p.add_argument("id")
    p = sub.add_parser("stale", help="reopen what an upstream change touches")
    p.add_argument("project")
    p.add_argument("tree")
    args = ap.parse_args()
    try:
        if args.what == "lab":
            folder, got = lab(args, sys.stdin.read())
            text = (folder / "output.txt").read_text(encoding="utf-8")
            print(text if len(text) < 20000 else f"{text[:8000]}\n[... all of it in output.txt ...]\n{text[-11000:]}")
            print(f"--- run {got['run']}: {got['ended']}, exit {got['exit']}, {got['seconds']} s" +
                  (", output cut" if got["output_cut"] else ""))
        elif args.what == "check":
            fails = check()
            if not fails:
                print("the lab holds: no way out found, and each limit stops what goes over it")
            return bool(fails)
        elif args.what == "find":
            hits, n = find(args.tree, args.pattern, args.names)
            print("\n".join(hits))
            print(f"--- {n} found" + (f", the first {len(hits)} shown: make it narrower" if n > len(hits) else ""))
        elif args.what == "note":
            for x in note(json.load(sys.stdin), args.tree, args.private):
                print(f"{x['id']} {x['status']}: {x['title']}")
        elif args.what == "mark":
            print(json.dumps(mark(args.id, args.status, args.by, args.why, args.run, args.words, args.on), ensure_ascii=False))
        elif args.what == "demo":
            print(json.dumps(demo(args.id, json.load(sys.stdin)), ensure_ascii=False))
        elif args.what == "show":
            print(json.dumps(findings(book_of(args.id)).get(args.id) or f"no finding {args.id}", indent=1, ensure_ascii=False))
        elif args.what == "stale":
            for ident, moved in stale(args.project, args.tree):
                print(f"{ident} needs another look: {', '.join(moved)}")
        else:
            kept = findings(PRIVATE if args.private else LEDGER)
            if args.demo:
                for ident, e in sorted(kept.items(), key=lambda x: DEMO["can"].index(x[1].get("demo", {}).get("can", "no"))):
                    if (args.all or e["said"][-1]["status"] != "rejected") and (d := e.get("demo")):
                        print(f"{ident} [{d['can']}; {d['sky']}; the fault: {d['before']}] {e['title']}\n    {d['kit']}. {d['film']}")
                return 0
            for ident, e in kept.items():
                if args.all or e["said"][-1]["status"] != "rejected":
                    print(f"{ident} [{', '.join(s['by'] + ': ' + s['status'] for s in e['said'])}] {e['project']}: {e['title']}")
            if not args.private and (n := len(findings(PRIVATE))):
                print(f"({n} private: --private)")
    except Refused as why:
        print(f"refused: {why}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
