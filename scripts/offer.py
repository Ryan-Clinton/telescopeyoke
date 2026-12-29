#!/usr/bin/env python3
"""What is offered to other people's projects: checked, sent and kept (docs/development/offering-upstream.md).

    ./ty offer new NAME --to indilib/indi-3rdparty --repo ~/kstars-dev/eqmod/up --branch B --title "..." --body FILE
    ./ty offer new NAME --kind words --to OWNER/REPO --title "..." --body FILE     an issue, a comment, a listing
    ./ty offer matrix NAME [--fill < answers.json]     the project's checklist, each line to be answered with its evidence
    ./ty offer proof NAME tests --says "..." FILE...   also: rules, without, hardware, video, review
    ./ty offer proof NAME hardware --says "..." --person "what the owner typed of what they saw or heard" FILE     or --no-person "their rule"
    ./ty offer proof NAME hardware --not-needed "why"
    ./ty offer test NAME --proves "..." --person "what they have to see or hear" --collect "..." [--film] --build FILE...
                                           what a test on the real kit has to bring back, settled before it is run; alone: what is settled
    ./ty offer proof NAME dependencies --on indilib/indi@COMMIT --says "still at fault there without ours" FILE
    ./ty offer others NAME                 their requests, open or merged of late, that touch the same files
    ./ty offer others NAME --answer 1458 --says "what it covers, what of ours is left, how it is credited"
    ./ty offer check NAME                  what still stops it; nothing is sent
    ./ty offer go NAME --words "..."       the owner's go, looked up in what they typed
    ./ty offer send NAME -- gh pr create ...    the check again, then the command
    ./ty offer send NAME --browser         the same, and opens the project's form to the browser for 30 minutes
    ./ty offer outcome NAME merged --url URL --why "..."      ./ty offer list [--markdown]

`send` searches their requests again by itself, and stops at one that has not
been answered or has changed since it was. So it does at what the projects it
builds on (`dependencies`) have added since the fault was last tried on them.

Every proof is tied to the code it was made with: the tests to the commit, the
rest to the change itself (git's patch-id, which a rebase alone does not alter).
Change the code and they lapse. It checks that evidence is there, belongs to
this code and was answered line by line. Whether it is true, it cannot know.

A test that moves the mount asks `may_test` first (hometest.py): it does not start
until what it must bring back is settled and the person it needs has said go.

guard.py refuses the direct ways of sending. The records are in cache/offers/
(ignored by git); owner.json there names the owner's own accounts and turns the
gate on.
"""
import argparse
import concurrent.futures
import datetime
import hashlib
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import config
import policy
import records

BOOK = config.DATA / "cache" / "offers"
TRANSCRIPTS = Path.home() / ".claude" / "projects"
PAGES = config.ROOT / "docs" / "development"
GENERAL = "offering-upstream.md"
OF_PROJECT = {"indilib": "offering-to-indi.md", "education/kstars": "offering-to-kstars.md",
              "documentation/kstars-docs-kde-org": "offering-to-kstars.md"}
RULES = ("AGENTS.md", "CONTRIBUTING.md", ".github/PULL_REQUEST_TEMPLATE.md", ".github/pull_request_template.md")
PROOFS = ("rules", "tests", "without", "dependencies", "hardware", "video", "review")
NEEDED = {"code": PROOFS, "docs": ("rules", "review"), "words": ()}
MAY_BE_WAIVED = ("dependencies", "hardware", "video", "rules")
ANSWERS = ("met", "not applicable", "excepted")
OUTCOMES = ("sent", "changes asked", "merged", "released", "declined", "withdrawn")
WINDOW = datetime.timedelta(minutes=30)
SITTING = datetime.timedelta(hours=1)       # how long the owner's go for a test on the kit holds
BEFORE = datetime.timedelta(days=30)        # what they saw or heard may have been said before the offer was begun
KDE = ("education/kstars", "documentation/kstars-docs-kde-org")
LATELY = datetime.timedelta(days=90)        # a merged or closed request older than this is in the history, which `moved` reads
LOOK = {"open": 60, "merged": 40, "closed": 20}     # requests read of each, the newest first; GitHub fails on 100 at once
SHARED = re.compile(r"(^|/)(CMakeLists\.txt|README[^/]*|ChangeLog|CHANGELOG[^/]*|[^/]+\.kcfg|[^/]+\.h\.cmake|drivers\.xml)$")   # lists that every change adds a line to


class Refused(Exception):
    pass


def now():
    return datetime.datetime.now(datetime.timezone.utc)


def stamp():
    return now().isoformat(timespec="seconds")


def sha(path):
    return hashlib.sha256(Path(path).expanduser().read_bytes()).hexdigest()


def git(offer, *args, given=None):
    done = subprocess.run(["git", "-C", str(Path(offer["repo"]).expanduser()), *args], input=given, capture_output=True, text=True)
    if done.returncode:
        raise Refused(f"git {' '.join(args[:3])}: {done.stderr.strip() or 'failed'}")
    return done.stdout.strip()


def path_of(name):
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name == "owner":
        raise Refused("a name is small letters, figures and hyphens")
    return BOOK / f"{name}.json"


def load(name):
    offer = records.read(path_of(name))
    if not offer:
        raise Refused(f"no offer called {name}")
    return offer


def keep(name, how):
    path = path_of(name)
    load(name)
    return records.change(path, how, schema="offer")[0]


def base(offer):
    return f"{offer['remote']}/{offer['base']}"


def head(offer):
    return git(offer, "rev-parse", "--verify", offer["branch"] + "^{commit}")


def patch(offer, commit):
    """The change itself, as a number: the same after a rebase, another after any edit to a line."""
    root = git(offer, "merge-base", base(offer), commit)
    out = git(offer, "patch-id", "--stable", given=git(offer, "diff", root, commit) + "\n")
    if not out:
        raise Refused(f"{offer['branch']} changes nothing on {base(offer)}")
    return out.split()[0]


def checklist(to):
    """The lines to answer: what every project expects, then this one's own page."""
    own = OF_PROJECT.get(to) or OF_PROJECT.get(to.split("/")[0])
    found = []
    for page in (GENERAL, own):
        if not page:
            continue
        for line in re.findall(r"^- \[ \] (.+(?:\n      .+)*)", (PAGES / page).read_text(encoding="utf-8"), re.M):
            found.append(" ".join(line.split()))
    return found


def key(line):
    return hashlib.sha256(line.encode()).hexdigest()[:10]


def evidence(given):
    """Files that are there, with their sums, and addresses."""
    out = []
    for g in given:
        if re.match(r"https?://", g):
            out.append({"url": g})
        elif Path(g).expanduser().is_file():
            out.append({"file": str(Path(g).expanduser().resolve()), "sha256": sha(g)})
        else:
            raise Refused(f"{g} is neither a file nor an address")
    return out


def gone(proof):
    return [e["file"] for e in proof.get("evidence", []) if "file" in e and
            not (Path(e["file"]).is_file() and sha(e["file"]) == e["sha256"])]


# The owner's go -------------------------------------------------------------

def typed(line):
    """(what the owner wrote, relayed) in one transcript entry, or None. Text they pasted is someone else's."""
    try:
        d = json.loads(line)
    except ValueError:
        return None
    late = d.get("attachment") or {}
    if d.get("type") == "attachment" and late.get("type") == "queued_command":      # typed while the session was at work
        d = {**late, "type": "user", "message": {"content": late.get("prompt")}}
    kind = (d.get("origin") or {}).get("kind")
    if d.get("type") != "user" or kind not in ("human", "peer"):
        return None
    content = (d.get("message") or {}).get("content")
    text = content if isinstance(content, str) else "\n".join(
        c.get("text", "") for c in content or [] if isinstance(c, dict) and c.get("type") == "text")
    text = re.sub(r"<(pasted_content|system-reminder)\b.*?</\1[^>]*>", " ", text, flags=re.S)
    if kind == "peer":      # another session passing on their words, marked and quoted as the owner's own rule has it
        text = "\n".join(re.findall(r"\bsays:\s*[\"“](.+?)[\"”]", text, re.S))
    elif d.get("isMeta"):
        return None
    text = " ".join(text.split())
    return (text, kind == "peer", d.get("timestamp", "")) if text else None


def spoken(words, since):
    """The newest message of the owner's, since a time, that has these words in it."""
    want, found = " ".join(words.split()).lower(), None
    if not want:
        raise Refused("their words, please")
    for path in TRANSCRIPTS.glob("*/*.jsonl"):
        if path.stat().st_mtime < datetime.datetime.fromisoformat(since).timestamp():
            continue
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                said = typed(line) if '"human"' in line or '"peer"' in line else None
                if said and re.search(rf"(?<!\w){re.escape(want)}(?!\w)", said[0].lower()) and \
                        said[2] and datetime.datetime.fromisoformat(said[2]) >= datetime.datetime.fromisoformat(since) and \
                        (not found or said[2] > found["at"]):
                    found = {"message": said[0], "relayed": said[1], "at": said[2], "session": path.stem}
    return found


def told_us(words, since):
    """`spoken`, for what they say of a test: words out of a question are neither a go nor what they saw."""
    said = spoken(words, since)
    if not said:
        raise Refused(f"those words are in nothing the owner has typed on this computer since {since[:16]}")
    after = said["message"].lower().split(" ".join(words.split()).lower(), 1)[1]
    if re.match(r"[^.!?]*\?", words[-1] + after):
        raise Refused(f"that is a question of theirs: {said['message'][:300]!r}\nAnswer it from what the test has to bring back "
                      "(./ty offer test NAME) before anything runs; it is not a go, nor what they saw")
    return said


# A test on the real kit, before it is run -----------------------------------

def brief(test):
    """What was settled, as whoever runs it has to know it and to tell the owner."""
    who = f"A PERSON HAS TO: {test['person']}\n  Without one the run can't be offered, whatever its figures. An offer of theirs to be there, or to set up a camera, is taken." \
        if "person" in test else f"no person needed: {test['no_person']}"
    return "\n  ".join([f"it has to show: {test['proves']}", who, f"to bring back: {test['collect']}", "filmed" if test["film"] else "no film",
                        *(f"build: {f} (sha256 {s[:12]})" for f, s in test["builds"].items())])


def lapsed(offer):
    """Why a test on the kit may not be run as it was settled; [] when it may."""
    test = offer.get("test")
    if not test:
        return [f"what it has to bring back is not settled: ./ty offer test {offer['name']} --proves ... --person ... --collect ... --build ..."]
    bad = []
    if test["change"] != patch(offer, head(offer)):
        bad.append("the change is another since the test was settled")
    there = [r for r in RULES if git(offer, "ls-tree", "--name-only", base(offer), "--", r)]
    if there and git(offer, "diff", "--name-only", test["rules"], base(offer), "--", *there):
        bad.append("the project has changed its own rules since")
    bad += [f"not the build that was settled: {f}" for f, s in test["builds"].items() if not Path(f).is_file() or sha(f) != s]
    return bad + ([f"settle it again, and say to the owner what is different: ./ty offer test {offer['name']} ..."] if bad else [])


def filming():
    """Whether a camera of ours is recording now: a take may be begun before the test and hold two runs."""
    return any(time.time() - f.stat().st_mtime < 20 for f in (config.DATA / "gearcam").glob("*/original*.mkv"))


def may_test(name, words, driver, film, shot=None):
    """Asked by a test before it moves the real mount for an offer. What is to be kept with its figures; Refused, with why, when it may not run."""
    offer = load(name)
    bad = lapsed(offer)
    if bad:
        raise Refused("\n  - ".join(["not started:", *bad]))
    test = offer["test"]
    if str(Path(driver).expanduser().resolve()) not in test["builds"]:
        bad.append(f"the mount is served by {driver}, which is none of the builds settled")
    if test["film"]:
        if not film and not filming():
            bad.append("it was to be filmed, and nothing is recording: --film NAME, or start the recording first")
        if not shot or not Path(shot).is_file() or time.time() - Path(shot).stat().st_mtime > SITTING.total_seconds():
            bad.append("what the camera sees has not been looked at: --shot PICTURE, taken from it within the hour; look at the framing, the colour and the light yourself")
    said = None
    if "person" in test:
        try:
            if not words:
                raise Refused("the owner has not said they are there: --go \"their words\", once they have been told what is below")
            said = told_us(words, max(test["at"], (now() - SITTING).isoformat(timespec="seconds")))
        except Refused as problem:
            bad.append(str(problem))
    if bad:
        raise Refused("\n  - ".join(["not started:", *bad]) + "\n  " + brief(test))
    return {"offer": name, "settled": test["at"], **({"go": said} if said else {"no_person": test["no_person"]}),
            **({"shot": str(Path(shot).resolve())} if test["film"] else {})}


def running(driver):
    """Whether that very file is a program running now: the setting may have been changed since the mount was served."""
    want = str(Path(driver).expanduser().resolve())
    for exe in Path("/proc").glob("[0-9]*/exe"):
        try:
            if str(exe.readlink()) == want:
                return True
        except OSError:         # gone meanwhile, or another user's
            pass
    return False


def for_what(name, words, not_for_offer, driver, film, shot=None):
    """What a run on the real mount is for, kept with its figures. Every run says so where anything is offered to other projects
    (a fresh checkout has no such folder): one that is not for an offer goes at once, and never counts for one."""
    if not (BOOK / "owner.json").exists():
        return {}
    if bool(name) == bool(not_for_offer):
        raise Refused("not started: is this run for something offered to another project? --offer NAME --go \"the owner's words\", or "
                      "--not-for-offer \"why\", which starts at once, needs nobody, and can never be given as proof")
    if not_for_offer:
        return {"not_for_offer": not_for_offer}
    if not running(driver):
        raise Refused(f"not started: {driver} is what config.toml names, and it is not running: serve the mount again")
    return may_test(name, words, driver, film, shot)


# The check ------------------------------------------------------------------

def problems(offer, go=True):
    """Everything that stops it going out, in words. Empty: it may."""
    bad, kind = [], offer["kind"]
    body = Path(offer["body"]).expanduser()
    if not body.is_file():
        return [f"the text to send is not there: {body}"]
    text, commit, change = body.read_text(encoding="utf-8"), None, None
    if kind != "words":
        commit = head(offer)
        change = patch(offer, commit)
        log = git(offer, "log", "--format=%B", f"{base(offer)}..{commit}")
        root = git(offer, "merge-base", base(offer), commit)
        files = git(offer, "diff", "--name-only", root, commit).splitlines()
        moved = git(offer, "log", "--format=%h %s", f"{root}..{base(offer)}", "--", *files)
        if moved:
            bad.append(f"their {offer['base']} has since changed the same files: {moved.splitlines()[0]}")
        if "Claude-Session" in log + text:
            bad.append("a Claude-Session link is in the commits or the text")
        if offer["to"] in KDE and re.search(r"Co-Authored-By:.*Claude", log, re.I):
            bad.append("KDE wants no AI author line in a commit")
        answers = offer.get("matrix", {})
        for line in checklist(offer["to"]):
            a = answers.get(key(line))
            if not a:
                bad.append(f"not answered: {line[:100]}")
            elif gone(a):
                bad.append(f"evidence gone or changed: {gone(a)[0]}")
    for name in NEEDED[kind]:
        p = offer.get("proofs", {}).get(name)
        if not p:
            bad.append(f"no proof of: {name}")
            continue
        if gone(p):
            bad.append(f"{name}: evidence gone or changed since: {gone(p)[0]}")
        if name == "rules":
            there = [r for r in RULES if git(offer, "ls-tree", "--name-only", base(offer), "--", r)]
            if there and git(offer, "diff", "--name-only", p["commit"], base(offer), "--", *there):
                bad.append("rules: the project has changed its own rules since they were read")
        elif name == "tests" and p["commit"] != commit:
            bad.append(f"tests: they ran on {p['commit'][:9]}, and the branch is now {commit[:9]}")
        elif name != "tests" and p["change"] != change:
            bad.append(f"{name}: the code has changed since")
        if name == "hardware" and not any(k in p for k in ("person", "no_person", "not_needed")):
            bad.append("hardware: nobody is said to have seen or heard it, nor why their rules don't ask for it")
        if name == "review" and p["text"] != sha(body):
            bad.append("review: the text to send has changed since")
    if go:
        g = offer.get("go")
        if not g:
            bad.append("the owner has not said go")
        elif g["for"] != (change or sha(body)):
            bad.append("the owner's go was for " + ("other words" if kind == "words" else "the code as it was before"))
        elif not spoken(g["words"], offer["made"]):
            bad.append("the owner's words are not in any transcript here")
    return bad


# Other people's work on the same thing --------------------------------------

def requests(to):
    """Their newest requests: number, title, state, who, url, branch, the commit it stands at, files."""
    if to not in KDE:
        def some(state):
            for _ in range(2):
                done = subprocess.run(["gh", "pr", "list", "-R", to, "--state", state, "--limit", str(LOOK[state]), "--json",
                                       "number,title,state,updatedAt,url,headRefName,headRefOid,author,files"], capture_output=True, text=True, timeout=60)
                if not done.returncode:
                    return json.loads(done.stdout)
            raise Refused(f"their requests could not be read: {done.stderr.strip()[:200]}")
        with concurrent.futures.ThreadPoolExecutor(3) as pool:
            got = {r["number"]: r for part in pool.map(some, LOOK) for r in part}.values()      # "closed" has the merged ones too
        return [{"number": r["number"], "title": r["title"], "state": r["state"].lower(), "at": r["updatedAt"], "url": r["url"],
                 "branch": r["headRefName"], "head": r["headRefOid"], "who": r["author"]["login"], "files": [f["path"] for f in r["files"]]}
                for r in got]
    api = f"https://invent.kde.org/api/v4/projects/{urllib.parse.quote(to, safe='')}/merge_requests"

    def ask(url):
        with urllib.request.urlopen(url, timeout=30) as answer:
            return json.load(answer)

    def files(r):
        return [d["new_path"] for d in ask(f"{api}/{r['iid']}/diffs?per_page=100")]
    try:
        got = ask(f"{api}?state=all&order_by=updated_at&per_page=100")
        got = [r for r in got if fresh(r["state"], r["updated_at"])]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            changed = list(pool.map(files, got))
    except (OSError, ValueError) as problem:
        raise Refused(f"their requests could not be read: {problem}") from problem
    return [{"number": r["iid"], "title": r["title"], "state": r["state"], "at": r["updated_at"], "url": r["web_url"], "branch": r["source_branch"],
             "head": r["sha"], "who": r["author"]["username"], "files": f} for r, f in zip(got, changed)]


def fresh(state, at):
    return state in ("open", "opened") or now() - datetime.datetime.fromisoformat(at) < LATELY


def since(repo, commit):
    """(full number of `commit`, the newest on their main branch, titles of what came between), from GitHub."""
    done = subprocess.run(["gh", "api", f"repos/{repo}/compare/{commit}...HEAD?per_page=100"], capture_output=True, text=True, timeout=60)
    if done.returncode:
        raise Refused(f"{repo} at {commit[:9]} could not be read: {done.stderr.strip()[:200]}")
    d = json.loads(done.stdout)
    if d["status"] not in ("ahead", "identical"):
        raise Refused(f"{commit[:9]} is not on {repo}'s main branch: try the fault on theirs as it is, without our changes")
    full = d["base_commit"]["sha"]
    if d["status"] == "identical":
        return full, full, []
    if d["total_commits"] > len(d["commits"]):
        raise Refused(f"{repo} has {d['total_commits']} commits since {commit[:9]}: too many to read through, try the fault on its newest")
    return full, d["commits"][-1]["sha"], [f"{c['sha'][:9]} {c['commit']['message'].splitlines()[0]}" for c in d["commits"]]


def beneath(offer):
    """The projects this one builds on that have moved since the fault was tried on them: a mend there may be in any file."""
    out = []
    for repo, commit in offer.get("proofs", {}).get("dependencies", {}).get("on", {}).items():
        _, newest, titles = since(repo, commit)
        if titles:
            out.append({"number": repo, "title": f"new since {commit[:9]}", "head": newest, "url": f"https://github.com/{repo}/compare/{commit}...{newest}",
                        "who": repo.split("/")[0], "commits": titles})
    return out


def others(offer):
    """Those of them that touch the files this offer changes, but for its own request and the lists everyone adds to;
    then what is new in the projects it builds on."""
    commit = head(offer)
    files = set(git(offer, "diff", "--name-only", git(offer, "merge-base", base(offer), commit), commit).splitlines())
    files = {f for f in files if not SHARED.search(f)}
    sent = {o.get("url") for o in offer.get("outcome", [])}
    own = [m.lower() for m in owner()]
    return [{**r, "files": sorted(files & set(r["files"]))} for r in requests(offer["to"]) if files & set(r["files"]) and
            fresh(r["state"], r["at"]) and r["url"] not in sent and r["head"] != commit and
            not (r["branch"] == offer["branch"] and r["who"].lower() in own)] + beneath(offer)


def unanswered(offer, found):
    answers = offer.get("others", {})
    return [r for r in found if answers.get(str(r["number"]), {}).get("head") != r["head"]]


def told(r):
    if "commits" in r:
        return f"{r['number']}, which it builds on, {r['title']}  {r['url']}\n      " + "\n      ".join(r["commits"])
    return f"{r['number']} ({r['state']}, {r['who']}, {r['at'][:10]}): {r['title']}  {r['url']}\n      also changes {', '.join(r['files'][:4])}"


# Sending --------------------------------------------------------------------

def owner():
    mine = (records.read(BOOK / "owner.json") or {}).get("mine")
    if not mine:
        raise Refused(f"{BOOK / 'owner.json'} must name the owner's accounts: {{\"mine\": [\"account\"]}}")
    return mine


def option(words, *names):
    for i, w in enumerate(words):
        if w in names and i + 1 < len(words):
            return words[i + 1]
        if any(n.startswith("--") and w.startswith(n + "=") for n in names):
            return w.split("=", 1)[1]
    return None


def fits(offer, words):
    """Refuse a command that would send something other than what was checked."""
    reach = policy.abroad_words(words, str(Path.cwd()), owner())
    if not reach:
        raise Refused("that sends nothing to another project: run it as it is")
    push = reach[0][0] == "git push"
    if offer["kind"] == "words" or not push:
        if any(repo.lower() != offer["to"].lower() for _, repo in reach):
            raise Refused(f"that goes to {reach[0][1]}, and this offer is for {offer['to']}")
        text = option(words, "--body-file", "-F", "--input", "--notes-file")
        if not text or not Path(text).expanduser().is_file() or sha(text) != sha(offer["body"]):
            raise Refused(f"the text must be the one checked, as a file: --body-file {offer['body']}")
    if offer["kind"] == "words":
        if push or words[1:3] == ["pr", "create"]:
            raise Refused("code needs an offer of its own kind (--kind code or docs)")
        return
    commit = head(offer)
    if push:
        if reach[0][1].lower() == offer["to"].lower():
            raise Refused("push to our own fork, never to the project itself")
        specs = [w for w in words[words.index("push") + 1:] if not w.startswith("-")][1:]
        if len(specs) != 1 or ":" not in specs[0] or specs[0].split(":")[0].lstrip("+") != commit or \
                specs[0].split(":")[1].removeprefix("refs/heads/") != offer["branch"]:
            raise Refused(f"push the commit that was checked, by its full number: {commit}:refs/heads/{offer['branch']}")
        if any(w.startswith("-") and w not in ("--force-with-lease", "-q", "--porcelain") for w in words[words.index("push") + 1:]):
            raise Refused("no other options to that push")
    elif words[1:3] in (["pr", "create"], ["pr", "edit"]):
        if option(words, "--title", "-t") not in (offer["title"], None if words[2] == "edit" else ""):
            raise Refused(f"the title is: {offer['title']}")
        if words[2] == "create":
            who, _, branch = (option(words, "--head", "-H") or "").partition(":")
            if branch != offer["branch"]:
                raise Refused(f"--head ACCOUNT:{offer['branch']}, please")
            where = f"https://github.com/{who}/{offer['to'].split('/')[1]}"
            there = git(offer, "ls-remote", where, f"refs/heads/{branch}").split()
            if there[:1] != [commit]:
                raise Refused(f"{where} has {there[0][:9] if there else 'no such branch'}, not {commit[:9]}: push it first")
    else:
        raise Refused("for code: git push, gh pr create or gh pr edit. A comment is an offer of kind words")


def send(name, words, browser):
    offer = load(name)
    if offer["kind"] != "words":
        git(offer, "fetch", "-q", offer["remote"], offer["base"])
    bad = problems(offer)
    if bad:
        raise Refused("not sent:\n  - " + "\n  - ".join(bad))
    if offer["kind"] != "words":
        left = unanswered(offer, others(offer))
        if left:
            raise Refused("not sent: others have worked on the same files, or on what it builds on. Read each, keep only what is still ours, credit theirs, then\n"
                          f"./ty offer others {name} --answer NUMBER --says ...\n  - " + "\n  - ".join(map(told, left)))
    if browser:
        until = (now() + WINDOW).isoformat(timespec="seconds")
        keep(name, lambda o: o.update(open=until))
        return f"{offer['to']}'s form may be opened in the browser until {until}. Send {offer['title']!r} with {offer['body']}, then ./ty offer outcome."
    fits(offer, words)
    done = subprocess.run(words, capture_output=True, text=True)
    out = (done.stdout + done.stderr).strip()

    def note(o):
        o.setdefault("sent", []).append({"at": stamp(), "command": " ".join(words)[:400], "exit": done.returncode, "said": out[-600:],
                                         **({"commit": head(offer)} if offer["kind"] != "words" else {})})
    keep(name, note)
    if done.returncode:
        raise Refused(f"the command failed ({done.returncode}): {out}")
    return out


def listing(markdown=False):
    rows = []
    for path in sorted(BOOK.glob("*.json")):
        if path.name == "owner.json":
            continue
        o = records.read(path)
        last = (o.get("outcome") or [{}])[-1]
        rows.append((o["name"], o["title"], o["to"], last.get("status", "not sent"), last.get("url") or "", last.get("at", "")[:10]))
    if not markdown:
        return "\n".join(f"{n:28} {state:14} {day:10}  {to}: {title}  {url}" for n, title, to, state, url, day in rows) or "nothing yet"
    table = [f"| {title} | {to} | {f'[{state}]({url})' if url else state} | {day} |" for _, title, to, state, url, day in rows if url]
    return "\n".join(["| What | For | Where it stands | Since |", "|---|---|---|---|", *table])


def main():
    argv = sys.argv[1:]
    command = argv[argv.index("--") + 1:] if "--" in argv else []
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="do", required=True)
    p = sub.add_parser("new", help="begin an offer")
    p.add_argument("name")
    p.add_argument("--kind", choices=tuple(NEEDED), default="code")
    p.add_argument("--to", required=True, help="OWNER/REPO")
    p.add_argument("--title", required=True)
    p.add_argument("--body", required=True, help="the file with the text to send")
    p.add_argument("--repo", help="our clone of it")
    p.add_argument("--branch")
    p.add_argument("--base", default="master")
    p.add_argument("--remote", default="origin", help="the clone's name for the project itself")
    for field in ("fault", "cause", "correction"):
        p.add_argument(f"--{field}")
    p = sub.add_parser("matrix", help="the checklist, and the answers to it as JSON on standard input")
    p.add_argument("name")
    p.add_argument("--fill", action="store_true")
    p = sub.add_parser("proof", help="keep a piece of evidence")
    p.add_argument("name")
    p.add_argument("what", choices=PROOFS)
    p.add_argument("evidence", nargs="*")
    p.add_argument("--says")
    p.add_argument("--by", help="review: who made it")
    p.add_argument("--tested", help="the commit it was made with, if not the branch as it is")
    p.add_argument("--differs", help="how that commit differs, and why it still counts")
    p.add_argument("--on", action="append", metavar="OWNER/REPO@COMMIT", help="dependencies: what it builds on, and the commit of it the fault was tried on")
    p.add_argument("--not-needed", metavar="WHY")
    p.add_argument("--person", metavar="WORDS", help="hardware: what the owner typed of what they saw or heard")
    p.add_argument("--no-person", metavar="RULE", help="hardware: the project's own rule by which no person is needed")
    p = sub.add_parser("test", help="what a test on the real kit has to bring back, before it is run")
    p.add_argument("name")
    p.add_argument("--proves")
    p.add_argument("--person", metavar="WHAT", help="what a person has to see or hear")
    p.add_argument("--no-person", metavar="RULE", help="the project's own rule by which none is needed")
    p.add_argument("--collect", help="the figures, sound, film and logs it has to bring back, and how each is taken")
    p.add_argument("--film", action="store_true", help="it is not started unless it is filmed, and the camera's picture was looked at first")
    p.add_argument("--build", action="append", metavar="FILE", help="each driver it is run with, theirs and ours")
    p = sub.add_parser("others", help="their requests on the same files")
    p.add_argument("name")
    p.add_argument("--answer", metavar="NUMBER")
    p.add_argument("--says")
    p = sub.add_parser("check", help="what still stops it")
    p.add_argument("name")
    p = sub.add_parser("go", help="the owner's go")
    p.add_argument("name")
    p.add_argument("--words", required=True)
    p.add_argument("--unchanged", metavar="WHY", help="the same go after a change to the code: why it is not a material one")
    p = sub.add_parser("send", help="check again, then run the command after --")
    p.add_argument("name")
    p.add_argument("--browser", action="store_true")
    p = sub.add_parser("outcome", help="what became of it")
    p.add_argument("name")
    p.add_argument("status", choices=OUTCOMES)
    p.add_argument("--url")
    p.add_argument("--why", default="")
    p.add_argument("--on", metavar="DATE", type=datetime.date.fromisoformat, help="the day it happened, if not today")
    p = sub.add_parser("list", help="every offer and where it stands")
    p.add_argument("--markdown", action="store_true", help="those sent, as a table for the site")
    p = sub.add_parser("show")
    p.add_argument("name")
    a = ap.parse_args(argv[:argv.index("--")] if "--" in argv else argv)
    try:
        print(run(a, command))
    except (Refused, records.Rejected) as problem:
        print(problem, file=sys.stderr)
        return 1
    return 0


def run(a, command):
    if a.do == "list":
        return listing(a.markdown)
    if a.do == "show":
        return json.dumps(load(a.name), indent=1, ensure_ascii=False)
    if a.do == "new":
        offer = {"name": a.name, "kind": a.kind, "to": a.to, "title": a.title, "body": str(Path(a.body).expanduser().resolve()), "made": stamp()}
        offer.update({f: getattr(a, f) for f in ("fault", "cause", "correction") if getattr(a, f)})
        if a.kind != "words":
            if not (a.repo and a.branch):
                raise Refused("code and docs need --repo and --branch")
            offer.update(repo=str(Path(a.repo).expanduser().resolve()), branch=a.branch, base=a.base, remote=a.remote)
            head(offer)
        if path_of(a.name).exists():
            raise Refused(f"{a.name} is there already")
        records.write(path_of(a.name), offer, schema="offer")
        return f"{a.name}: begun. ./ty offer check {a.name} says what it needs."
    offer = load(a.name)
    if a.do == "check":
        bad = problems(offer)
        if bad:
            raise Refused(f"{a.name} may not be sent:\n  - " + "\n  - ".join(bad))
        return f"{a.name}: nothing stops it."
    if a.do == "others":
        if offer["kind"] == "words":
            raise Refused("words change no files")
        git(offer, "fetch", "-q", offer["remote"], offer["base"])
        found = others(offer)
        if a.answer:
            that = next((r for r in found if str(r["number"]) == a.answer), None)
            if not that or not a.says:
                raise Refused("one of the numbers listed, with --says")
            keep(a.name, lambda o: o.setdefault("others", {}).update({a.answer: {"at": stamp(), "says": a.says, **{k: that[k] for k in ("head", "url", "title", "who")}}}))
            return f"{a.answer}: answered, as it stands at {that['head'][:9]}"
        left = [r["number"] for r in unanswered(offer, found)]
        return "\n".join(f"  - {'' if r['number'] in left else '(answered) '}{told(r)}" for r in found) or "none on the same files"
    if a.do == "matrix":
        lines = {key(x): x for x in checklist(offer["to"])}
        if not a.fill:
            got = offer.get("matrix", {})
            return json.dumps([{"key": k, "line": x, **({"answer": got[k]["answer"], "says": got[k]["says"]} if k in got else {"answer": "", "says": "", "evidence": []})}
                               for k, x in lines.items()], indent=1, ensure_ascii=False)
        ready = {}
        for x in json.load(sys.stdin):
            if x.get("key") not in lines or x.get("answer") not in ANSWERS or not str(x.get("says", "")).strip():
                raise Refused(f"{x.get('key')}: a line of the checklist, answered {', '.join(ANSWERS)}, with `says`")
            files = evidence(x.get("evidence", []))
            if x["answer"] == "met" and not files:
                raise Refused(f"{lines[x['key']][:80]}: met needs evidence, a file or an address")
            if x["answer"] == "excepted" and not any("url" in e for e in files):
                raise Refused(f"{lines[x['key']][:80]}: excepted needs the address where their maintainer agreed")
            ready[x["key"]] = {"answer": x["answer"], "says": x["says"], "evidence": files}
        keep(a.name, lambda o: o.setdefault("matrix", {}).update(ready))
        return f"{len(ready)} answers kept"
    if a.do == "test":
        if offer["kind"] != "code":
            raise Refused("only code is tried on the kit")
        given = (a.proves, a.person, a.no_person, a.collect, a.build)
        if any(given):
            if not (a.proves and a.collect and a.build) or bool(a.person) == bool(a.no_person):
                raise Refused("--proves, --collect, --build, and one of --person and --no-person")
            builds = {str(Path(f).expanduser().resolve()): f for f in a.build}
            if missing := [f for f in builds if not Path(f).is_file()]:
                raise Refused(f"no such build: {missing[0]}")
            test = {"at": stamp(), "change": patch(offer, head(offer)), "rules": git(offer, "rev-parse", base(offer)), "proves": a.proves, "collect": a.collect,
                    "film": a.film, "builds": {f: sha(f) for f in builds}, **({"person": a.person} if a.person else {"no_person": a.no_person})}
            offer = keep(a.name, lambda o: o.update(test=test)) or load(a.name)
        bad = lapsed(offer)
        said = f"{a.name}, on the real kit:\n  {brief(offer['test'])}" if offer.get("test") else ""
        if bad:
            raise Refused("\n  - ".join([said or a.name, *bad]))
        return said + "\nTell the owner all of this before asking for their go."
    if a.do == "proof":
        if offer["kind"] == "words":
            raise Refused("words need the owner's go and nothing else")
        proof = {"at": stamp()}
        now_is = head(offer)
        tested = git(offer, "rev-parse", "--verify", (a.tested or now_is) + "^{commit}")
        if a.not_needed:
            if a.what not in MAY_BE_WAIVED:
                raise Refused(f"{a.what} is always needed")
            proof["not_needed"] = a.not_needed
        elif not a.says or not a.evidence:
            raise Refused("--says what it showed, and the files or addresses that show it")
        else:
            proof.update(says=a.says, evidence=evidence(a.evidence))
            if a.what == "hardware":
                if bool(a.person) == bool(a.no_person):
                    raise Refused("--person \"what the owner typed of what they saw or heard\", or --no-person \"the project's rule by which none is needed\"")
                for e in proof["evidence"]:
                    log = records.read(Path(e["file"])) if e.get("file", "").endswith(".json") else None
                    if isinstance(log, dict) and "not_for_offer" in log.get("for", {}):
                        raise Refused(f"{e['file']} was run as not for an offer")
                early = (datetime.datetime.fromisoformat(offer["made"]) - BEFORE).isoformat(timespec="seconds")
                proof.update({"person": told_us(a.person, early)} if a.person else {"no_person": a.no_person})
        if a.what == "review":
            if not a.by:
                raise Refused("--by whom: never the session that wrote the change")
            proof.update(by=a.by, text=sha(offer["body"]))
        if a.what == "dependencies" and not a.not_needed:
            on = [re.fullmatch(r"([\w.-]+/[\w.-]+)@([0-9a-f]{7,40})", x) for x in a.on or []]
            if not on or not all(on):
                raise Refused("--on OWNER/REPO@COMMIT for each project on GitHub it builds on: the commit of theirs the fault was tried on")
            proof["on"] = {m[1]: since(m[1], m[2])[0] for m in on}
        if a.what in ("tests", "without") and tested != now_is:
            raise Refused(f"run them on the branch as it is, {now_is[:9]}")
        if tested != now_is and patch(offer, tested) != patch(offer, now_is):
            if a.what != "hardware" or not a.differs:
                raise Refused(f"{tested[:9]} is not the change in the branch (hardware only: --differs says how, and why it still counts)")
            proof["differs"] = a.differs
        proof.update(commit=git(offer, "rev-parse", base(offer)) if a.what == "rules" else tested, change=patch(offer, now_is))
        keep(a.name, lambda o: o.setdefault("proofs", {}).update({a.what: proof}))
        return f"{a.what}: kept"
    if a.do == "go":
        rest = problems(offer, go=False)
        if rest:
            raise Refused("the owner is asked when the rest is ready:\n  - " + "\n  - ".join(rest))
        said = spoken(a.words, offer["made"])
        if not said:
            raise Refused("those words are in nothing the owner has typed on this computer since the offer was begun")
        what = sha(offer["body"]) if offer["kind"] == "words" else patch(offer, head(offer))
        before = offer.get("go")
        if before and before["for"] != what and said["at"] <= before["at"] and not a.unchanged:
            raise Refused("that go was for it as it was before. Ask again, or, where the change is not a material one, --unchanged says why")
        go = {**said, "words": a.words, "for": what, **({"unchanged": a.unchanged} if a.unchanged else {})}
        keep(a.name, lambda o: o.update(go=go))
        return f"the owner{' (passed on by another session)' if said['relayed'] else ''}, {said['at'][:16]}: {said['message'][:600]}\nRead it whole: it must be a go for this, with nothing left out."
    if a.do == "outcome":
        keep(a.name, lambda o: o.setdefault("outcome", []).append(
            {"at": str(a.on) if a.on else stamp(), "status": a.status, "why": a.why, **({"url": a.url} if a.url or not o.get("outcome") else {"url": o["outcome"][-1].get("url")})}))
        return f"{a.name}: {a.status}"
    return send(a.name, command, a.browser)


if __name__ == "__main__":
    sys.exit(main())
