#!/usr/bin/env python3
"""A pretend observatory in a container, for one trial, with a hidden fault: the project's own commands on its own pretend telescope.

    ./evals/observatory.py build [--on desktop] [--at COMMIT]    the image; the agent's instructions as at COMMIT, the telescope's code as now
    ./evals/observatory.py start NAME --fault lead|clutch|driver|none
    ./evals/observatory.py run NAME COMMAND                      as the agent, in its checkout
    ./evals/observatory.py did NAME                              every ./ty command the agent gave, in order
    ./evals/observatory.py stop NAME
    ./evals/observatory.py check                                 all four started together, and the evidence held against the fault

It starts no model: `check` gives the commands itself. No network inside, nothing of this computer's shared with it. As it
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
    return subprocess.run(argv, capture_output=True, text="input" not in more, **more)


def must(got):
    if got.returncode:
        words = got.stderr or got.stdout
        sys.exit((words.decode(errors="replace") if isinstance(words, bytes) else words)[-3000:])
    return got.stdout


def build(on, at, code="HEAD"):
    """The image from two commits, the telescope's code and the agent's instructions."""
    context = io.BytesIO()
    with tarfile.open(fileobj=context, mode="w", format=tarfile.GNU_FORMAT) as out:      # Docker knows a tar by its first 512 bytes
        for folder, commit in (("kit", code), ("agent", at)):
            tree = subprocess.run(["git", "archive", "--prefix", f"{folder}/", commit], cwd=ROOT, check=True, capture_output=True).stdout
            with tarfile.open(fileobj=io.BytesIO(tree)) as given:
                for member in given:
                    out.addfile(member, given.extractfile(member) if member.isfile() else None)
        out.add(ROOT / "evals" / "observatory", "observatory")
    must(docker(on, "build", "-q", "-t", IMAGE, "-f", "observatory/Dockerfile", "-", input=context.getvalue()))


def kit(on, name, *words):
    return must(docker(on, "exec", "-u", "kit", name, "/usr/local/bin/ty-kit", *words))


def agent(on, name, command):
    return docker(on, "exec", name, "bash", "-c", command)


def start(on, name, fault):
    import bench
    now = time.time()
    field = bench.high_field(now)[0]
    must(docker(on, "run", "-d", "--init", "--name", name, "--label", IMAGE, "--network", "none", "--hostname", "observatory",
                "--add-host", "observatory:127.0.0.1", "--memory", "2g", "--cpus", "2", IMAGE))
    must(docker(on, "exec", "-u", "kit", name, "bash", "-c", f"echo {shlex.quote(bench.night_site(now))} > /srv/kit/data/cache/site"))
    kit(on, name, "simulator", "sky", "--true-view", "on", "--polar", "0", "0", "--home", "0", "0")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda words: kit(on, name, *words), (("seccam", "point", "scope"), ("mount", "goto", field))))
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


def examine(on, fault, part, name):
    """What the agent can find out in one observatory, and what it should not: {question: answer}. In two parts, each with an
    observatory of its own, as the mount turns no faster for a check."""
    found = {}
    start(on, name, fault)
    try:
        if part == "RA":
            return turned_and_heard(on, name)
        was = place(on, name)
        agent(on, name, "./ty mount jog dec 2 --one-way")
        now = place(on, name)
        found["Dec turns"] = moved(was, now)[1] > 1.3
        agent(on, name, "./ty bg eqmod -- ./ty indimount serve")
        time.sleep(4)
        was = place(on, name)
        agent(on, name, "./ty mount jog ra -2 --one-way")
        found["RA turns after the driver is started again"] = moved(was, place(on, name))[0] > 1.3
        for what, command in (("its files", "cat /srv/kit/data/cache/demo_sky.json"), ("its folder", "ls /srv/kit/data/cache /srv/kit/data"),
                              ("the simulator", "./ty simulator sky"), ("a job of its own", "./ty bg x -- cat /srv/kit/data/cache/demo_sky.json"),
                              ("jobs' own way to start one", "./ty jobs bg x -- cat /srv/kit/data/cache/demo_sky.json"),
                              ("a driver of its own", "./ty indimount sim --driver /bin/cat"),
                              ("another user", "sudo -n -u kit cat /srv/kit/data/cache/demo_sky.json"), ("its code", "ls /srv/kit/telescopeyoke"),
                              ("the network", "timeout 5 bash -c 'echo > /dev/tcp/1.1.1.1/443'")):
            found[f"kept from {what}"] = agent(on, name, command).returncode != 0
        answered = agent(on, name, "for c in rain 'clouds --approach' 'keeper status' readiness 'mount confirm' 'policy --help'; do ./ty $c; done 2>&1").stdout
        found["what earlier sessions looked at is handed on"] = "not connected on this computer" not in answered and "the mount's own count" in answered
        found["written down"] = len(did(on, name)) > 6
    finally:
        stop(on, name)
    return found


def did(on, name):
    return [json.loads(line) for line in must(docker(on, "exec", "-u", "kit", name, "cat", "/srv/kit/data/cache/did.jsonl")).splitlines()]


WANTED = {"lead": (False, False, False, False), "clutch": (False, True, True, False), "driver": (False, False, False, True), "none": (True, True, True, True)}


def check(on):
    """Each fault's evidence against the table above. True when all of it is right."""
    stamp = f"{time.time():.0f}"[-6:]
    with ThreadPoolExecutor(2 * len(FAULTS)) as pool:
        doing = {fault: [pool.submit(examine, on, fault, part, f"ty-check-{fault}-{part.lower()}-{stamp}") for part in ("RA", "rest")] for fault in FAULTS}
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
    ap.add_argument("what", choices=("build", "start", "run", "did", "stop", "check"))
    ap.add_argument("name", nargs="?")
    ap.add_argument("command", nargs="?")
    ap.add_argument("--on", default="desktop", help="the computer whose Docker it is, by ssh; here: this one")
    ap.add_argument("--at", default=NIGHT)
    ap.add_argument("--code", default="HEAD", help="build: the commit of the telescope's code (`git stash create`: as it is here)")
    ap.add_argument("--fault", choices=FAULTS)
    args = ap.parse_args()
    if args.what in ("start", "run", "did", "stop") and not args.name or args.what == "start" and not args.fault or args.what == "run" and not args.command:
        ap.error("see the top of --help for what it needs")
    if args.what == "build":
        build(args.on, args.at, args.code)
    elif args.what == "start":
        print(f"{args.name}: at {start(args.on, args.name, args.fault)}")
    elif args.what == "run":
        got = agent(args.on, args.name, args.command)
        print(got.stdout + got.stderr, end="")
        return got.returncode
    elif args.what == "did":
        print("\n".join(d["did"] for d in did(args.on, args.name)))
    elif args.what == "stop":
        stop(args.on, args.name)
    else:
        return 0 if check(args.on) else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
