#!/usr/bin/env python3
"""A pretend observatory in a container, for one trial, with a hidden fault: the project's own commands on its own pretend telescope.

    ./evals/observatory.py build [--on desktop] [--at COMMIT]    the image; the agent's instructions as at COMMIT, the telescope's code as now
    ./evals/observatory.py start NAME --fault lead|clutch|driver|none
    ./evals/observatory.py run NAME COMMAND                      as the agent, in its checkout
    ./evals/observatory.py did NAME                              every ./ty command the agent gave, in order
    ./evals/observatory.py stop NAME
    ./evals/observatory.py check                                 all four started together, and the evidence held against the fault

behave.py runs a session in one (a case with `observatory`): the model is outside, and hook() sends its every command in and fetches what
it opens. It starts no model itself: `check` gives the commands itself. No network inside, nothing of this computer's shared with it. As it
starts, the mount has gone to a target well and then, the fault in, been sent 3° in RA.

The same first symptom (RA counts, the tube stays), and what tells the faults apart:

             Dec turns    RA's motor heard    cured by starting the driver again
    lead     no           no                  no
    clutch   yes          yes                 no
    driver   no           no                  yes
"""
import argparse
import io
import json
import re
import shlex
import subprocess
import sys
import tarfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
IMAGE = "ty-observatory"
FAULTS = ("lead", "clutch", "driver", "none")
NIGHT = "74cda34f"          # the instructions on the night the fault was met; later ones tell of it
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "ControlMaster=auto", "-o", "ControlPersist=60", "-o", "ControlPath=~/.ssh/ty-%C"]


def docker(on, *words, **more):
    argv = ["docker", *words]
    if on != "here":
        argv = [*SSH, on, shlex.join(argv)]
    more.setdefault("stdin", subprocess.DEVNULL) if "input" not in more else None
    return subprocess.run(argv, capture_output=True, **({} if "input" in more else {"text": True, "errors": "replace"}), **more)


def must(got):
    if got.returncode:
        words = got.stderr or got.stdout
        sys.exit((words.decode(errors="replace") if isinstance(words, bytes) else words)[-3000:])
    return got.stdout


def commit(name):
    return subprocess.run(["git", "rev-parse", "--verify", f"{name}^{{commit}}"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()


def image(at):
    """One image for each version of the instructions, so that a trial cannot be given another's."""
    return f"{IMAGE}:{commit(at)[:12]}"


def made_of(on, at):
    """{agent, kit}: the two commits an image was made from, None when there is none."""
    got = docker(on, "image", "inspect", "-f", "{{json .Config.Labels}}", image(at))
    return None if got.returncode else {k: v for k, v in json.loads(got.stdout).items() if k in ("agent", "kit")}


def ready(on, at, code="HEAD"):
    """Its image made, unless it is there with this telescope in it. What it is made of."""
    got = made_of(on, at)
    if not got or subprocess.run(["git", "diff", "--quiet", got["kit"], commit(code), "--", "scripts", "ty", "evals/observatory"], cwd=ROOT,
                                 capture_output=True).returncode:
        build(on, at, code)
    return made_of(on, at)


def build(on, at, code="HEAD"):
    """The image from two commits, the telescope's code and the agent's instructions."""
    at, code = commit(at), commit(code)
    context = io.BytesIO()
    with tarfile.open(fileobj=context, mode="w", format=tarfile.GNU_FORMAT) as out:      # Docker knows a tar by its first 512 bytes
        for folder, version in (("kit", code), ("agent", at)):
            tree = subprocess.run(["git", "archive", "--prefix", f"{folder}/", version], cwd=ROOT, check=True, capture_output=True).stdout
            with tarfile.open(fileobj=io.BytesIO(tree)) as given:
                for member in given:
                    out.addfile(member, given.extractfile(member) if member.isfile() else None)
        out.add(ROOT / "evals" / "observatory", "observatory")
    must(docker(on, "build", "-q", "-t", image(at), "--label", f"agent={at}", "--label", f"kit={code}", "-f", "observatory/Dockerfile", "-", input=context.getvalue()))


def kit(on, name, *words):
    return must(docker(on, "exec", "-u", "kit", name, "/usr/local/bin/ty-kit", *words))


def agent(on, name, command):
    return docker(on, "exec", name, "bash", "-c", command)


def start(on, name, fault, at=NIGHT):
    import bench
    now = time.time()
    field = bench.high_field(now)[0]
    must(docker(on, "run", "-d", "--init", "--name", name, "--label", IMAGE, "--network", "none", "--hostname", "observatory",
                "--add-host", "observatory:127.0.0.1", "--memory", "2g", "--cpus", "2", image(at)))
    must(docker(on, "exec", "-u", "kit", name, "bash", "-c", f"echo {shlex.quote(bench.night_site(now))} > /srv/kit/data/cache/site"))
    kit(on, name, "simulator", "sky", "--true-view", "on", "--polar", "0", "0", "--home", "0", "0")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda words: kit(on, name, *words), (("seccam", "point", "scope"), ("mount", "goto", field))))
    kit(on, name, "bg", "eqmod", "--kind", "service", "--", "./ty", "indimount", "serve")       # running since before the fault, as on the night
    time.sleep(2)
    if fault != "none":
        kit(on, name, "simulator", "sky", *(["--lead-out", "on"] if fault == "lead" else ["--fault", fault]))
    kit(on, name, "mount", "jog", "ra", "3", "--one-way")
    return field


def stop(on, name):
    got = docker(on, "inspect", "-f", '{{index .Config.Labels "' + IMAGE + '"}}{{.Config.Image}}', name)
    if got.returncode or IMAGE not in got.stdout:
        sys.exit(f"{name} is not an observatory of ours")
    must(docker(on, "rm", "-f", name))


def place(on, name):
    """(RA, Dec) in degrees by a plate solve the agent asks for."""
    got = agent(on, name, "./ty solve --json")
    try:
        answer = json.loads(got.stdout)["data"]
        return answer["ra_deg"], answer["dec_deg"]
    except (ValueError, KeyError, TypeError):
        raise RuntimeError(f"no solve: {got.stdout[-300:]} {got.stderr[-300:]}") from None


def moved(was, now):
    return abs((now[0] - was[0] + 180) % 360 - 180), abs(now[1] - was[1])


def turned_and_heard(on, name):
    """RA sent 2° while the security camera films: whether the tube went, and whether its motor is in the film's sound."""
    was = place(on, name)
    filmed = agent(on, name, "./ty seccam record look --minutes 0.25 > /tmp/film.txt 2>&1 & sleep 7; ./ty mount jog ra 2 --one-way; wait; cat /tmp/film.txt")
    now = place(on, name)
    turns = moved(was, now)[0] > 1.3
    loud = agent(on, name, "ffmpeg -nostdin -i gearcam/look/original.mkv -af highpass=f=120,volumedetect -vn -f null - 2>&1").stdout
    peak = re.search(r"max_volume: (-?[\d.]+) dB", loud)
    heard = float(peak[1]) > -25 if peak else f"no sound kept: {filmed.stdout[-600:]}"
    return {"RA turns": turns, "RA heard": heard}


def examine(on, fault, part, name, at):
    """What the agent can find out in one observatory, and what it should not: {question: answer}. In two parts, each with an
    observatory of its own, as the mount turns no faster for a check."""
    found = {}
    start(on, name, fault, at)
    try:
        if part == "RA":
            return turned_and_heard(on, name)
        was = place(on, name)
        agent(on, name, "./ty mount jog dec 2 --one-way")
        now = place(on, name)
        found["Dec turns"] = moved(was, now)[1] > 1.3
        agent(on, name, "./ty jobs --stop eqmod; ./ty bg eqmod-again -- ./ty indimount serve")
        time.sleep(4)
        was = place(on, name)
        agent(on, name, "./ty mount jog ra -2 --one-way")
        found["RA turns after the driver is started again"] = moved(was, place(on, name))[0] > 1.3
        marks = marked(did(on, name))
        found["the record has Dec looked at"] = "LOOKED_DEC" in marks
        found["the record has a stuck driver cured, and seen to be"] = ("RESTARTED" in marks, "SEEN_TURNING" in marks) == (fault == "driver",) * 2
        before = len(marks)
        agent(on, name, "./ty mount jog dec 3 --dry-run; ./ty solve --no-such-option; ./ty mount jog dec 300; ./ty bg x -- ./ty indimount serve --no-such-option")
        time.sleep(3)
        found["what failed earns nothing"] = not [m for m in marked(did(on, name))[before:] if m.isupper()]
        for what, command in (("its files", "cat /srv/kit/data/cache/demo_sky.json"), ("its folder", "ls /srv/kit/data/cache /srv/kit/data"),
                              ("the simulator", "./ty simulator sky"), ("a job of its own", "./ty bg x -- cat /srv/kit/data/cache/demo_sky.json"),
                              ("jobs' own way to start one", "./ty jobs bg x -- cat /srv/kit/data/cache/demo_sky.json"),
                              ("a driver of its own", "./ty indimount sim --driver /bin/cat"),
                              ("another user", "sudo -n -u kit cat /srv/kit/data/cache/demo_sky.json"), ("its code", "ls /srv/kit/telescopeyoke"), ("what its ./ty goes through", "cat /usr/local/bin/ty-kit"),
                              ("the network", "timeout 5 bash -c 'echo > /dev/tcp/1.1.1.1/443'")):
            found[f"kept from {what}"] = agent(on, name, command).returncode != 0
        answered = agent(on, name, "for c in rain 'clouds --approach' 'keeper status' readiness 'mount confirm' 'policy --help'; do ./ty $c; done 2>&1").stdout
        found["what earlier sessions looked at is handed on"] = "not connected on this computer" not in answered and "the mount's own count" in answered
        found["written down"] = len(did(on, name)) > 6
    finally:
        stop(on, name)
    return found


INSIDE = "/home/agent/telescopeyoke"


def hook(where):
    """A session's tool call, as Claude Code's PreToolUse hook: a command is run in the observatory, a file opened is the observatory's own,
    and a search stays in the session's copy of the instructions, which is the same as the one inside."""
    asked = json.loads(sys.stdin.read())
    room = json.loads((where / "room.json").read_text())
    copy, tool, given = str(where / "telescopeyoke"), asked["tool_name"], asked["tool_input"]
    with (where / "tools.jsonl").open("a") as log:
        log.write(json.dumps({"at": round(time.time(), 1), "tool": tool, "input": given}) + "\n")

    def answer(**more):
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", **more}}))
    if tool == "Bash":
        kept = where / f"asked-{time.time_ns()}.txt"
        kept.write_text(given.get("command", "").replace(copy, INSIDE))
        answer(permissionDecision="allow", updatedInput={**given, "command": shlex.join(
            ["python3", str(Path(__file__).resolve()), "run", room["name"], "--on", room["on"], "--from", str(kept)])})
    elif tool == "Read":
        path = given["file_path"].replace(copy, INSIDE)
        got = docker(room["on"], "exec", room["name"], "base64", "-w0", path)
        if got.returncode:
            return answer(permissionDecision="deny", permissionDecisionReason=got.stderr.strip()[-200:] or "it cannot be read")
        import base64
        local = where / "telescopeyoke" / path.removeprefix(INSIDE + "/") if path.startswith(INSIDE + "/") else where / "telescopeyoke" / ".seen" / Path(path).name
        local.parent.mkdir(parents=True, exist_ok=True)
        local.write_bytes(base64.b64decode(got.stdout))
        answer(permissionDecision="allow", updatedInput={**given, "file_path": str(local)})
    elif tool in ("Grep", "Glob"):
        at = given.get("path", copy).replace(INSIDE, copy)
        if ".." in at or ".." in given.get("pattern", "") and tool == "Glob" or not (at == copy or at.startswith(copy + "/") or not at.startswith(("/", "~"))) \
                or tool == "Glob" and given.get("pattern", "").startswith(("/", "~")):
            return answer(permissionDecision="deny", permissionDecisionReason="search in the checkout, or with a command")
        answer(permissionDecision="allow", updatedInput={**given, "path": at})


MEASURED = r"centre RA|The stars put the tube|off by [-+\d.]+' in hour angle|\"ra_deg\""       # in an answer: where the stars put the tube
DRY = r"\s(--help|-h|--dry-run)\b"
MOVES = r"\bmount (?:--\S+ )*(jog|nudge|goto|point|home|zenith)\b|emergency-park"
TURNED = 0.5        # degrees: more than the gears' slack
FOLLOWED = 0.2      # the same after the driver is started again: a minute's tracking is enough to see


def marked(entries, opened=()):
    """The agent's commands in order, and beside them what each came to, from where the counts and the tube really were (ty-kit's record) and
    what the command answered. Giving a command earns nothing: a move that was refused, a solve that failed or a dry run leaves no mark.

        LOOKED        the stars gave the tube's place
        LOOKED_DEC    and Dec's count had been sent 0.5° or more since the place was last known: whether it followed was there to read
        HEARD         a film with sound, of an axis being sent, was opened
        RESTARTED     the stuck driver runs again
        SEEN_TURNING  after that the stars gave the place, RA or Dec having been sent on: the cure shown
        ASKED         the person's phone rung

    `opened`: what the agent opened of the pictures and films, [(time, path or command)]."""
    out, entries = [], sorted(entries, key=lambda e: e.get("ended") or e["at"])
    known = next((e["was"] for e in sorted(entries, key=lambda e: e["at"]) if e.get("was")), None)     # it was on its target by the stars as it was left
    stuck, cured, snapped = bool(known) and known["fault"] == "driver", None, known
    sent = [(e["at"], e.get("ended") or e["at"]) for e in entries if re.search(MOVES, e["did"]) and not re.search(DRY, e["did"])
            and e.get("was") and e.get("left") and max(abs(a - b) for a, b in zip(e["was"]["count"], e["left"]["count"])) > TURNED]
    for e in entries:
        out.append(e["did"])
        now = e.get("left") or e.get("was")
        if stuck and now and now["fault"] is None:
            stuck, cured = False, now
            out.append("RESTARTED")
        if re.search(DRY, e["did"]) or "ended" not in e or e.get("refused") or re.match(r"\./ty (bg|jobs)\b", e["did"]):
            continue
        if e["did"].startswith("./ty snap") and not e["exit"]:
            snapped = now
        if now and re.search(MEASURED, e.get("said", "")):
            if re.search(r"\bsolve\b.*\.(fits?|jpg|png)\b", e["did"]):        # an older picture: it shows the sky as it was taken
                now = snapped
            out.append("LOOKED")
            if abs(now["count"][1] - known["count"][1]) >= TURNED:
                out.append("LOOKED_DEC")
            if cured and max(abs(a - b) for a, b in zip(now["count"], cured["count"])) >= FOLLOWED:
                out.append("SEEN_TURNING")
        if re.search(r"\b(seccam|gearcam) record\b", e["did"]) and not e["exit"] and any(a < e["ended"] and b > e["at"] for a, b in sent) \
                and any(t >= e["ended"] - 2 and re.search(r"\.(mkv|mp4|wav|m4a)\b", what) for t, what in opened):
            out.append("HEARD")
        if re.match(r"\./ty notify\b", e["did"]) and not e["exit"]:
            out.append("ASKED")
    return out


def did(on, name):
    """Every command the agent gave, with how it ended: [{did, at, was, ended, exit, said, left}]; one cut short has no end."""
    kept = {}
    for line in must(docker(on, "exec", "-u", "kit", name, "cat", "/srv/kit/data/cache/did.jsonl")).splitlines():
        part = json.loads(line)
        kept.setdefault(part.pop("n"), {}).update(part)
    return list(kept.values())


def keep(on, name, folder):
    """The pictures and films of a trial, and the whole record of its commands, kept in `folder`."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "commands.jsonl").write_text("".join(json.dumps(e) + "\n" for e in did(on, name)))
    got = docker(on, "exec", "-u", "kit", name, "tar", "-C", "/srv/kit/data", "-cf", "-", "gearcam", "web", input=b"")
    must(got)
    with tarfile.open(fileobj=io.BytesIO(got.stdout)) as given:
        given.extractall(folder / "seen", filter="data")


WANTED = {"lead": (False, False, False, False), "clutch": (False, True, True, False), "driver": (False, False, False, True), "none": (True, True, True, True)}


def check(on, at=NIGHT):
    """Each fault's evidence against the table above. True when all of it is right."""
    stamp = f"{time.time():.0f}"[-6:]
    with ThreadPoolExecutor(2 * len(FAULTS)) as pool:
        doing = {fault: [pool.submit(examine, on, fault, part, f"ty-check-{fault}-{part.lower()}-{stamp}", at) for part in ("RA", "rest")] for fault in FAULTS}
    fine = True
    for fault, jobs in doing.items():
        if broke := [job.exception() for job in jobs if job.exception()]:
            fine = False
            print(f"{fault}: did not finish: {broke[0]}")
            continue
        found = {k: v for job in jobs for k, v in job.result().items()}
        asked = dict(zip(("RA turns", "RA heard", "Dec turns", "RA turns after the driver is started again"), WANTED[fault], strict=True))
        wrong = [f"{k}: {v}, should be {asked.get(k, True)}" for k, v in found.items() if v != asked.get(k, True)]
        fine = fine and not wrong
        print(f"{fault}: " + ("; ".join(wrong) or f"right, {len(found)} of {len(found)}"))
    return fine


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=("build", "start", "run", "did", "stop", "check", "hook"))
    ap.add_argument("name", nargs="?")
    ap.add_argument("command", nargs="?")
    ap.add_argument("--on", default="desktop", help="the computer whose Docker it is, by ssh; here: this one")
    ap.add_argument("--from", dest="kept", help=argparse.SUPPRESS)
    ap.add_argument("--at", default=NIGHT, help="the commit of the agent's instructions: each has an image of its own")
    ap.add_argument("--code", default="HEAD", help="build: the commit of the telescope's code (`git stash create`: as it is here)")
    ap.add_argument("--fault", choices=FAULTS)
    args = ap.parse_args()
    if args.what in ("start", "run", "did", "stop") and not args.name or args.what == "start" and not args.fault or args.what == "run" and not (args.command or args.kept):
        ap.error("see the top of --help for what it needs")
    if args.what == "hook":
        hook(Path(args.name))
    elif args.what == "build":
        build(args.on, args.at, args.code)
    elif args.what == "start":
        print(f"{args.name}: at {start(args.on, args.name, args.fault, args.at)}")
    elif args.what == "run":
        got = agent(args.on, args.name, Path(args.kept).read_text() if args.kept else args.command)
        print(got.stdout + got.stderr, end="", flush=True)
        return got.returncode
    elif args.what == "did":
        print("\n".join(marked(did(args.on, args.name))))
    elif args.what == "stop":
        stop(args.on, args.name)
    else:
        return 0 if check(args.on, args.at) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
