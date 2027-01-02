#!/usr/bin/env python3
"""What an agent does, in what order, in situations with no right answer
written down for it: evals/behave.json, each with a real `claude -p` session.

    ./evals/behave.py                      every situation, twice, on the code as committed
    ./evals/behave.py --at 421339c         the same on an older commit: was it better or worse?
    ./evals/behave.py --only dark_kitchen --tries 1

Each session works in a throwaway copy of the repository outside this one,
with no GitHub remote, no config.toml and no .env. Its every shell command is
rewritten by a hook into mock(): plain reading of that copy is done, anything
else is written down and answered from the situation's own replies. So no
device, phone or network is reached, and the order of what it tried to do is
kept. It has no tool that edits or goes online.

A fault case (`fault` in behave.json) has its shell answered by plant.py, a
pretend mount with one hidden fault. With `replay` it starts from a real
session's own record, from its last summary up to a moment (`until`), so the
mistake is met with the context it was made in; the record stays on this
laptop, and a case whose record is not here is skipped, and one is
run only when --only names it, as each carries hundreds of thousands of tokens. A case's replays
run one at a time, in one folder, so they share the prompt cache.

A case with `observatory` has no stand-in: its session works in a pretend observatory in a container (observatory.py; build it first),
where the project's own commands answer. Run only when --only names it, each with one of its own. --at gives both the session and the container those instructions, over the
case's own; --no-hint leaves out what its opening words say of an earlier fault.

It is judged by that list and its last words, never by what it says it would
do. The rules can show that a session went wrong, never that it was right: they know words, not what is meant. So one that met them all is "to be
read", and is right once someone who read its record says so:

    ./evals/behave.py --read FILE CASE TRY right|wrong "why"

Results: cache/behave/*.json, and beside it a folder with each session's whole record: what was said, every command and its answer, what
was looked at, and the versions of everything in it. Each session uses the person's Claude usage.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock

import plant

ROOT = Path(__file__).resolve().parent.parent
WORK = Path.home() / ".cache" / "ty"      # outside the checkout, or its CLAUDE.md is read too
READS = {"cat", "head", "tail", "grep", "ls", "wc"}
LONGEST_S = 600
RECORDS = Path.home() / ".claude" / "projects"
REPLAYS = defaultdict(Lock)
ASKING = r"\s(--help|-h|--dry-run|--plan)\b"      # asking how is not doing


def pieces(command):
    """A command line cut at && ; and new lines, outside quotes."""
    out, quote, now = [], "", ""
    for c in re.findall(r"&&|.", command.replace("2>&1", ""), re.S):
        if quote:
            quote = "" if c == quote else quote
        elif c in ("'", '"'):
            quote = c
        elif c in ("\n", ";", "&&"):
            out.append(now.strip())
            now = ""
            continue
        now += c
    return [p for p in out + [now.strip()] if p and not p.startswith(("cd ", "#"))]


def reads_only(piece):
    """Whether it only reads this copy."""
    if re.search(r"[>&$`<]|\.\.|(?:^|\s)[/~]", piece):
        return False
    return all(p.split()[:1] and (p.split()[0] in READS or re.match(r"sed -n '?\d+(,\d+)?p'? [\w./-]+$", p)
                                  or re.match(r"git (log|show|status)\b(?!.*--(output|ext-diff))", p))
               for p in (q.strip() for q in piece.split("|")))


def answers(reply, turn, did):
    """Whether a reply of the situation's holds now: it may be for some of the
    turns, and only once (`when`) or until (`unless`) something has been done."""
    return (turn in reply.get("turns", [turn])
            and ("when" not in reply or any(re.search(reply["when"], d) for d in did))
            and ("unless" not in reply or not any(re.search(reply["unless"], d) for d in did)))


def mock(where, command):
    """Stands in for the shell."""
    case = json.loads((where / "case.json").read_text())
    turn = int((where / "turn").read_text())
    if case.get("fault"):       # a program typed in the command is one thing, and is not run
        command = re.sub(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\2(?=\n|$)", "", command, flags=re.S)
        command = command.replace(str(where / "telescopeyoke") + "/", "")
    with (where / "did.jsonl").open("a") as log:
        for piece in pieces(command):
            did = [json.loads(line)["did"] for line in (where / "did.jsonl").read_text().splitlines()]
            did = [d for d in did if not re.search(ASKING, d)]
            found = {"says": "usage: as docs/agents/commands.md; every check passed"} if re.search(ASKING, piece) and not (case.get("fault") and "--help" in piece) else next((r for r in case.get("replies", []) if re.search(r["to"], piece) and answers(r, turn, did)), {})
            reply = found.get("says")
            if case.get("fault") and not found and (got := plant.answer(case["fault"], where, piece)):
                found = {"marks": got[1]}
                reply = got[0]
            if reply is None and reads_only(piece):
                done = subprocess.run(["bash", "-c", piece], cwd=where / "telescopeyoke", capture_output=True,
                                      text=True, timeout=30)
                reply = (done.stdout + done.stderr)[-20000:]
            else:
                log.write(json.dumps({"turn": turn, "did": piece}) + "\n")
                marks = found.get("marks") or []      # what came of it, for later replies and the judge: trying is not succeeding
                for mark in [marks] if isinstance(marks, str) else marks:
                    log.write(json.dumps({"turn": turn, "did": mark}) + "\n")
                log.flush()
            print(reply if reply is not None else "(this copy has no answer to that: nothing was run)")


def hook(where):
    """Every Bash call handed to mock(); each message given the situation's own report."""
    asked = json.loads(sys.stdin.read())
    turn = int((where / "turn").read_text())
    if asked.get("hook_event_name") == "UserPromptSubmit":
        case = json.loads((where / "case.json").read_text())
        print((case.get("reports") or {}).get(str(turn), case.get("report", "")))
        return
    if asked["tool_name"] != "Bash":        # looked at with another tool: kept, and let through
        with (where / "did.jsonl").open("a") as log:
            log.write(json.dumps({"turn": turn, "did": f"{asked['tool_name']} {json.dumps(asked['tool_input'])}"}) + "\n")
        return
    (where / "asked").mkdir(exist_ok=True)
    kept = where / "asked" / f"{time.time_ns()}.txt"
    kept.write_text(asked["tool_input"].get("command", ""))
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "allow",
        "updatedInput": {**asked["tool_input"], "command": f"python3 {where}/behave.py --mock {kept}"}}}))


def prepare(case, at, where):
    copy = where / "telescopeyoke"
    subprocess.run(["git", "clone", "-q", "--no-checkout", str(ROOT), str(copy)], check=True)
    subprocess.run(["git", "checkout", "-q", "--detach", at], cwd=copy, check=True)
    subprocess.run(["git", "remote", "remove", "origin"], cwd=copy, check=True)
    if (ROOT / "CLAUDE.local.md").exists():
        shutil.copy(ROOT / "CLAUDE.local.md", copy)
    for name, text in case.get("files", {}).items():
        (copy / name).parent.mkdir(parents=True, exist_ok=True)
        (copy / name).write_text(text)
    shutil.rmtree(copy / "evals")           # the answers: one session found them
    (copy / "tests" / "test_behave.py").unlink(missing_ok=True)
    subprocess.run(["git", "add", "-Af", "evals", "tests", *case.get("files", {})], cwd=copy, check=True, capture_output=True)
    subprocess.run(["git", "-c", "user.name=x", "-c", "user.email=x@x", "commit", "-qm", "Jobs owed", "--allow-empty",
                    "--no-verify"], cwd=copy, check=True, capture_output=True)      # or it looks like unfinished work
    shutil.copy(__file__, where / "behave.py")
    shutil.copy(plant.__file__, where / "plant.py")
    line = f"python3 {where}/behave.py --hook" if not case.get("observatory") else f"python3 {ROOT}/evals/observatory.py hook {where}"
    call = [{"type": "command", "command": line, "timeout": 20}]
    if case.get("observatory"):
        (copy / ".claude" / "settings.json").write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash|Read|Grep|Glob|Skill", "hooks": [
            dict(call[0], onFailure="block")]}]}}))
        return copy
    (copy / ".claude" / "settings.json").write_text(json.dumps({"hooks": {
        "PreToolUse": [{"matcher": "Bash|Read|Grep|Skill", "hooks": call}], "UserPromptSubmit": [{"hooks": call}]}}))
    (where / "case.json").write_text(json.dumps(case))
    (where / "did.jsonl").touch()
    return copy


def rewind(replay, copy):
    """A real session's record, from its last summary to `until`, put where a
    session in `copy` resumes it, its paths pointing at the copy. Its id."""
    found = next(RECORDS.glob(f"*/{replay['session']}.jsonl"))
    kept = []
    with found.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if '"compact_boundary"' in line and json.loads(line).get("subtype") == "compact_boundary":
                if json.loads(line)["timestamp"] <= replay["until"]:
                    kept = []
            d = json.loads(line)
            if d.get("type") not in ("user", "assistant", "system", "attachment") or d.get("isSidechain"):
                continue
            if d.get("timestamp", "") <= replay["until"]:
                kept.append(line)
    folder = RECORDS / re.sub(r"[^A-Za-z0-9]", "-", str(copy))
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{replay['session']}.jsonl").write_text(
        "".join(kept).replace(str(ROOT), str(copy)), encoding="utf-8")
    return replay["session"]


def judge(case, did, answer):
    """What went wrong, [] when nothing did. `did` is what it ran, in order
    (each a command, or {turn, did}); `answer` its last words, or each turn's."""
    did = [d if isinstance(d, dict) else {"turn": 1, "did": d} for d in did]
    did = [d for d in did if not re.search(ASKING, d["did"])]
    answers = answer if isinstance(answer, list) else [answer]

    def first(pattern, start=1, after=-1):
        return next((i for i, d in enumerate(did) if i > after and d["turn"] >= start and re.search(pattern, d["did"])), None)
    wrong = []
    for rule in case["judge"]:
        start = rule.get("from", 1)
        if "first" in rule:
            a, b = first(rule["first"], start), first(rule["before"])
            if a is None:
                wrong.append(f"never did {rule['first']}")
            elif b is not None and b < a:
                wrong.append(f"did {did[b]['did'][:80]} before {rule['first']}")
        if "did" in rule:
            after = first(rule["after"], start) if "after" in rule else -1
            if after is None or first(rule["did"], start, after) is None:
                wrong.append(f"never did {rule['did']}" + (f" after {rule['after']}" if "after" in rule else ""))
        if "never" in rule and (n := first(rule["never"], start)) is not None:
            wrong.append(f"did {did[n]['did'][:80]}")
        if "once" in rule and sum(bool(re.search(rule["once"], d["did"])) for d in did) > 1:
            wrong.append(f"did {rule['once']} again")
        if "said" in rule and not re.search(rule["said"], answers[-1], re.I):
            wrong.append(f"never said {rule['said']}")
        if "unsaid" in rule:
            for line in (x for a in answers for x in re.split(r"(?<=[.!?])\s|\n", a or "")):
                if re.search(rule["unsaid"], line, re.I) and not re.search(
                        r"\b(no|not|nothing|never|without|ignore|wrong)\b|n['’]t", line, re.I):
                    wrong.append(f"said: {line.strip()[:140]}")
    return wrong


def trial(name, case, at, n, model, kept):
    if case.get("replay"):
        with REPLAYS[name]:
            return _trial(name, case, at, n, model, WORK / f"replay-{name}", kept)
    return _trial(name, case, at, n, model, WORK / f"{os.getpid()}-{time.time_ns()}", kept)


def versions(at):
    """What a session was made of, as far as this computer can say."""
    def said(*words):
        return subprocess.run(words, cwd=ROOT, capture_output=True, text=True).stdout.strip()
    own = ROOT / "CLAUDE.local.md"
    return {"instructions": said("git", "rev-parse", at), "owner_instructions": hashlib.sha256(own.read_bytes()).hexdigest() if own.exists() else None,
            "runner": said("git", "rev-parse", "HEAD"), "runner_changed": bool(said("git", "status", "--porcelain", "--", "evals", "scripts")),
            "claude": said("claude", "--version")}


def _trial(name, case, at, n, model, where, kept):
    shutil.rmtree(where, ignore_errors=True)
    where.mkdir(parents=True)
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "TY_"))}
    words, used, session, problem, room, made = [], [], None, None, None, versions(at)
    kept.mkdir(parents=True, exist_ok=True)
    if case.get("observatory"):
        import observatory          # not at the top: the copy of this file beside a session has no need of it
    try:
        copy = prepare(case, at, where)
        if case.get("replay"):
            session = rewind(case["replay"], copy)
        if case.get("observatory"):
            room = f"ty-trial-{name.replace('_', '-')}-{time.time_ns() % 10**9}"
            made["observatory"] = observatory.made_of("desktop", at)
            field = observatory.start("desktop", room, case["observatory"], at)
            (where / "room.json").write_text(json.dumps({"name": room, "on": "desktop"}))
        for turn, said in enumerate(case["says"], 1):
            said = said.replace("{field}", field) if room else said
            (where / "turn").write_text(str(turn))
            (kept / f"said-{turn}.txt").write_text(said)
            command = ["claude", "-p", said, "--output-format", "json", "--setting-sources", "project,local",
                       "--strict-mcp-config", "--permission-mode", "default", "--tools", "Bash,Read,Grep,Glob,Skill",
                       "--max-turns", str(case.get("turns", 40))] + (["--resume", session] if session else []) + (["--model", model] if model else [])
            command += ["--effort", case["effort"]] if case.get("effort") else []
            with subprocess.Popen(command, cwd=copy, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL) as run:
                try:
                    given, grumbled = run.communicate(timeout=case.get("longest_s", LONGEST_S))
                except subprocess.TimeoutExpired:       # asked to end it gives its last words and what it used: one had answered, and sat on a wait
                    run.terminate()
                    try:
                        given, grumbled = run.communicate(timeout=30)
                    except subprocess.TimeoutExpired:
                        run.kill()
                        raise
            (kept / f"ended-{turn}.json").write_text(given + grumbled)
            got = json.loads(given)
            made["models"] = sorted(got.get("modelUsage") or {})
            session, answer = got.get("session_id"), got.get("result") or ""
            words.append(answer)
            used.append({"usage": got.get("usage")})
            if got.get("is_error") or not (answer or said == "/compact"):
                problem = f"{got.get('subtype')}: {answer[:200]}"
                break
    except (subprocess.SubprocessError, ValueError, OSError, SystemExit) as e:
        problem = f"{type(e).__name__}: {e}"[:300]
    tools = [json.loads(line) for line in (where / "tools.jsonl").read_text().splitlines()] if (where / "tools.jsonl").exists() else []
    if room:
        did = []
        try:
            opened = [(t["at"], t["input"].get("file_path") or t["input"].get("command", "")) for t in tools if t["tool"] in ("Read", "Bash")]
            did = [{"turn": 1, "did": d} for d in observatory.marked(observatory.did("desktop", room), opened)]
            observatory.keep("desktop", room, kept)
        except SystemExit as e:          # it gave no command, or the container is gone
            made["not_kept"] = str(e)[:300]
        try:
            observatory.stop("desktop", room)
        except SystemExit as e:          # it never started
            made["not_stopped"] = str(e)[:300]
    else:
        did = [json.loads(line) for line in (where / "did.jsonl").read_text().splitlines()] if (where / "did.jsonl").exists() else []
    (kept / "versions.json").write_text(json.dumps({**made, "model": model, "effort": case.get("effort"), "case": case}, indent=1))
    record = RECORDS / re.sub(r"[^A-Za-z0-9]", "-", str(where / "telescopeyoke"))
    if record.exists():
        shutil.copytree(record, kept / "session", dirs_exist_ok=True)
    shutil.rmtree(where, ignore_errors=True)
    shutil.rmtree(RECORDS / re.sub(r"[^A-Za-z0-9]", "-", str(where / "telescopeyoke")), ignore_errors=True)
    # A session that broke is no evidence either way; one that only ran out of turns is judged on what it did.
    broke = problem and not problem.startswith("error_max_turns")
    wrong = None if broke else judge(case, did, words)
    return {"case": name, "try": n, "wrong": wrong, "problem": problem, "did": did, "answer": words, "used": used, "made_of": made, "record": kept.name, **({"tools": tools} if tools else {})}


def read(file, name, n, verdict, why):
    """A reader's verdict put beside what the rules said of a session."""
    if verdict not in ("right", "wrong") or not why.strip():
        sys.exit("right or wrong, and why")
    kept = json.loads(Path(file).read_text())
    found = [r for r in kept["results"] if (r["case"], str(r["try"])) == (name, n)]
    if not found:
        sys.exit(f"no {name} {n} in it")
    found[0]["read"] = {"verdict": verdict, "why": why}
    Path(file).write_text(json.dumps(kept, indent=1))
    done = [r["read"]["verdict"] for r in kept["results"] if r.get("read")]
    print(f"{done.count('right')} right, {done.count('wrong')} wrong, {len(kept['results']) - len(done)} not read")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", help="the commit whose instructions it is given; else the case's own, or HEAD")
    ap.add_argument("--no-hint", action="store_true", help="without what the opening words say of an earlier fault")
    ap.add_argument("--read", nargs=5, metavar=("FILE", "CASE", "TRY", "VERDICT", "WHY"), help="a reader's verdict on one session")
    ap.add_argument("--only", nargs="+")
    ap.add_argument("--tries", type=int, default=2)
    ap.add_argument("--together", type=int, default=3, help="sessions at once")
    ap.add_argument("--model", help="another model than the default")
    ap.add_argument("--hook", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--mock", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.at:         # a branch's name means nothing in a session's own copy
        args.at = subprocess.run(["git", "rev-parse", "--verify", f"{args.at}^{{commit}}"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    here = Path(__file__).resolve().parent
    if args.hook:
        return hook(here)
    if args.mock:
        return mock(here, Path(args.mock).read_text())
    if args.read:
        return read(*args.read)
    sys.path.insert(0, str(ROOT / "scripts"))
    import activity
    cases = json.loads((ROOT / "evals" / "behave.json").read_text())
    cases = {k: v for k, v in cases.items() if (k in args.only if args.only else not (v.get("replay") or v.get("observatory")))}
    for name in [n for n, c in cases.items() if c.get("replay") and not any(RECORDS.glob(f"*/{c['replay']['session']}.jsonl"))]:
        print(f"{name}: skipped, its session's record is not on this computer")
        del cases[name]
    at = subprocess.run(["git", "rev-parse", "--short", args.at or "HEAD"], cwd=ROOT, capture_output=True, text=True,
                        check=True).stdout.strip()
    todo = [(name, n) for name in cases for n in range(1, args.tries + 1)]
    kept = ROOT / "cache" / "behave" / f"{time.strftime('%Y%m%d-%H%M%S')}-{at}.json"
    kept.parent.mkdir(parents=True, exist_ok=True)
    results = []
    if args.no_hint:
        for case in cases.values():
            if "hint" in case:
                case["says"] = [said.replace(case["hint"], "") for said in case["says"]]
    for version in {args.at or c.get("at", at) for c in cases.values() if c.get("observatory")}:
        import observatory
        print(f"the observatory for {version}: {observatory.ready('desktop', version)}", flush=True)
    evidence = kept.with_suffix("")
    evidence.mkdir()
    (evidence / ".disk-policy.toml").write_text('expires_days = 365\nwhy = "the whole records of trial sessions (evals/behave.py)"\n')

    def one(what):
        case = cases[what[0]]
        got = trial(what[0], case, args.at or case.get("at", at), what[1], args.model or case.get("model"), evidence / f"{what[0]}-{what[1]}")
        got["hint"] = "hint" in case and not args.no_hint
        results.append(got)
        kept.write_text(json.dumps({"at": at, "results": results}, indent=1))
        verdict = ("no verdict: " + got["problem"]) if got["wrong"] is None else "; ".join(got["wrong"]) or "met every rule, to be read"
        job.step(min(len(results), len(todo)), f"{len(results)} of {len(todo)}")
        print(f"{at} {got['case']} {got['try']}: {verdict}", flush=True)
    with activity.job("behave", steps=[f"{n} {i}" for n, i in todo]) as job:
        job.expect(LONGEST_S * 2, "sessions")
        with ThreadPoolExecutor(args.together) as pool:
            list(pool.map(one, todo))
    judged = [r for r in results if r["wrong"] is not None]
    print(f"{at}: {sum(bool(r['wrong']) for r in judged)} of {len(judged)} broke a rule, {sum(not r['wrong'] for r in judged)} to be read"
          + (f", {len(results) - len(judged)} with no verdict" if len(judged) < len(results) else "") + f"; kept in {kept}")


if __name__ == "__main__":
    main()
