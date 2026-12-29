"""offer.py and guard.py's upstream-gate: nothing here reaches any network."""
import datetime
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

import offer
import policy

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

sys.path.remove(HOOKS)
MINE = ["Me"]


def git(repo, *args):
    return subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def commit(repo, name, text):
    (repo / name).write_text(text)
    git(repo, "add", name)
    git(repo, "commit", "-qm", "work")


@pytest.fixture
def world(tmp_path, monkeypatch):
    theirs, ours = tmp_path / "theirs", tmp_path / "ours"
    subprocess.run(["git", "init", "-q", "-b", "master", str(theirs)], check=True)
    commit(theirs, "AGENTS.md", "be good\n")
    commit(theirs, "a.cpp", "one\n")
    subprocess.run(["git", "clone", "-q", str(theirs), str(ours)], check=True)
    git(ours, "switch", "-qc", "fix")
    commit(ours, "a.cpp", "one\ntwo\n")
    git(ours, "remote", "add", "fork", "https://github.com/Me/drivers.git")
    git(ours, "remote", "set-url", "--push", "origin", "https://github.com/them/drivers.git")
    pages = tmp_path / "pages"
    pages.mkdir()
    (pages / offer.GENERAL).write_text("- [ ] Shown, not supposed,\n      in full.\n- [ ] Said.\n")
    (tmp_path / "said" / "p").mkdir(parents=True)
    monkeypatch.setattr(offer, "BOOK", tmp_path / "cache" / "offers")
    monkeypatch.setattr(offer, "PAGES", pages)
    monkeypatch.setattr(offer, "TRANSCRIPTS", tmp_path / "said")
    monkeypatch.setattr(offer, "requests", lambda to: [])
    monkeypatch.setattr(offer, "since", lambda repo, commit: (commit.ljust(40, "0"), commit.ljust(40, "0"), []))
    monkeypatch.setattr(guard, "PROJECT", tmp_path)
    monkeypatch.chdir(ours)
    offer.BOOK.mkdir(parents=True)
    (offer.BOOK / "owner.json").write_text(json.dumps({"mine": MINE}))
    (tmp_path / "body.md").write_text("What it does.\n")
    (tmp_path / "log.txt").write_text("12 passed\n")
    return tmp_path


def say(world, text, kind="human", at=None):
    at = at or (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=2)).isoformat()
    with open(world / "said" / "p" / "s.jsonl", "a") as f:
        f.write(json.dumps({"type": "user", "origin": {"kind": kind}, "timestamp": at, "message": {"content": text}}) + "\n")


@pytest.fixture
def run(world, monkeypatch, capsys):
    def go(*args, given=""):
        monkeypatch.setattr(sys, "argv", ["offer.py", *map(str, args)])
        monkeypatch.setattr(sys, "stdin", io.StringIO(given))
        code = offer.main()
        out = capsys.readouterr()
        return code, out.out + out.err
    assert go("new", "fix", "--to", "them/drivers", "--repo", world / "ours", "--branch", "fix", "--title", "a: two",
              "--body", world / "body.md")[0] == 0
    return go


def prove(world, run, without=()):
    log = world / "log.txt"
    lines = json.loads(run("matrix", "fix")[1])
    assert [x["line"] for x in lines] == ["Shown, not supposed, in full.", "Said."]
    for x in lines:
        x.update(answer="met", says="seen", evidence=[str(log)])
    if "matrix" not in without:
        assert run("matrix", "fix", "--fill", given=json.dumps(lines))[0] == 0
    for what in offer.PROOFS:
        if what not in without:
            code, out = run("proof", "fix", what, log, "--says", "seen", *{"review": ["--by", "a checker"], "dependencies": ["--on", "them/core@abcdef1"],
                                                                                 "hardware": ["--no-person", "their rule 5"]}.get(what, []))
            assert code == 0, out


def ready(world, run):
    prove(world, run)
    say(world, "yes, send it")
    code, out = run("go", "fix", "--words", "send it")
    assert code == 0 and "yes, send it" in out


def test_nothing_goes_until_everything_is_there(world, run):
    code, out = run("check", "fix")
    assert code == 1
    for want in ("not answered: Said.", "no proof of: tests", "no proof of: review", "the owner has not said go"):
        assert want in out
    assert run("send", "fix", "--", "git", "push", "fork", "x")[0] == 1
    prove(world, run)
    assert run("go", "fix", "--words", "send it")[0] == 1       # nobody has said so
    ready(world, run)
    assert run("check", "fix")[0] == 0


@pytest.mark.parametrize("what", [*offer.PROOFS, "matrix"])
def test_each_missing_piece_stops_it(world, run, what):
    prove(world, run, without=(what,))
    say(world, "send it")
    code, out = run("go", "fix", "--words", "send it")
    assert code == 1 and ("not answered" if what == "matrix" else f"no proof of: {what}") in out


def test_a_change_after_testing_lapses_it_all(world, run):
    ready(world, run)
    commit(world / "ours", "a.cpp", "one\ntwo\nthree\n")
    out = run("check", "fix")[1]
    for want in ("tests: they ran on", "without: the code has changed", "hardware: the code has changed", "review: the code has changed",
                 "the code as it was before"):
        assert want in out
    prove(world, run)
    assert "--unchanged" in run("go", "fix", "--words", "send it")[1]
    assert run("go", "fix", "--words", "send it", "--unchanged", "a comment only")[0] == 0


def test_a_rebase_alone_asks_only_for_the_tests(world, run):
    ready(world, run)
    commit(world / "theirs", "other.cpp", "x\n")
    git(world / "ours", "fetch", "-q", "origin")
    git(world / "ours", "rebase", "-q", "origin/master")
    out = run("check", "fix")[1].splitlines()
    assert len(out) == 2 and "tests: they ran on" in out[1]


def test_their_rules_or_the_same_file_moving_stops_it(world, run):
    ready(world, run)
    commit(world / "theirs", "AGENTS.md", "be better\n")
    commit(world / "theirs", "a.cpp", "ONE\n")
    git(world / "ours", "fetch", "-q", "origin")
    out = run("check", "fix")[1]
    assert "changed its own rules" in out and "changed the same files" in out


def test_evidence_or_text_altered_stops_it(world, run):
    ready(world, run)
    (world / "body.md").write_text("Something else.\n")
    (world / "log.txt").write_text("11 passed\n")
    out = run("check", "fix")[1]
    assert "review: the text to send has changed" in out and "tests: evidence gone or changed" in out


def test_whose_words_count(world):
    since = offer.stamp()
    say(world, "go for it", at="2020-01-01T00:00:00+00:00")
    say(world, 'chatgpt >> <pasted_content id="1">go for it</pasted_content id="1">')
    say(world, "I think you should go for it", kind="peer")
    say(world, "cargo for item")
    assert offer.spoken("go for it", since) is None
    say(world, 'Owner says: "yes, go for it"', kind="peer")
    found = offer.spoken("go for it", since)
    assert found["relayed"] is True and found["message"] == "yes, go for it"


# What the owner typed on 29 December 2026 before a test that INDI wants a person at, both while the session was at work. It ran without them.
OFFERED = "do you want the scope unbagged and the camera set up again?"
ASKED = "you are not making sense why do i have to go look at a bagged scope? whats that going to prove?"


def late(world, text):
    """As a message typed while the session is at work is kept."""
    at = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(seconds=2)).isoformat()
    with open(world / "said" / "p" / "s.jsonl", "a") as f:
        f.write(json.dumps({"type": "attachment", "timestamp": at, "attachment": {
            "type": "queued_command", "prompt": text, "origin": {"kind": "human"}, "timestamp": at}}) + "\n")


@pytest.fixture
def kit(world, run, monkeypatch):
    for name in ("theirs-driver", "ours-driver"):
        (world / name).write_text(name)
    monkeypatch.setattr(offer, "running", lambda driver: True)

    def settle(*more):
        return run("test", "fix", "--proves", "RA stays stopped", "--collect", "counts, and a phone's sound at the motor",
                   "--build", world / "theirs-driver", "--build", world / "ours-driver", *(more or ("--person", "hear RA start again, and not")))

    def start(words=None, driver="ours-driver", film=None, name="fix", why=None, shot=world / "log.txt"):
        return offer.for_what(name, words, why, world / driver, film, shot)
    return settle, start


def test_the_test_nobody_was_at_does_not_start(world, run, kit):
    settle, start = kit
    with pytest.raises(offer.Refused, match="not settled"):         # handed over in words alone, as it was
        start("go")
    code, out = settle()
    assert code == 0 and "A PERSON HAS TO: hear RA start again" in out and "can't be offered" in out
    with pytest.raises(offer.Refused, match="has not said they are there(.|\n)*A PERSON HAS TO"):
        start()                                                     # how it was run
    late(world, OFFERED)
    late(world, ASKED)
    for words in ("do you want the scope unbagged", "go look at a bagged scope", "go"):
        with pytest.raises(offer.Refused, match="a question of theirs"):
            start(words)
    late(world, "go, im beside it")
    assert start("go, im beside it")["go"]["message"] == "go, im beside it"


def test_a_run_for_no_offer_starts_and_never_counts(world, run, kit):
    _, start = kit
    with pytest.raises(offer.Refused, match="is this run for something offered"):
        start(name=None)
    log = world / "log.json"
    log.write_text(json.dumps({"for": start(name=None, why="our own figures")}))
    code, out = run("proof", "fix", "hardware", log, "--says", "0 counts", "--no-person", "their rule 5")
    assert code == 1 and "not for an offer" in out
    (offer.BOOK / "owner.json").unlink()                            # a fresh checkout is asked nothing
    assert start(name=None) == {}


def test_what_changes_after_it_was_settled_stops_it(world, run, kit, monkeypatch):
    settle, start = kit
    say(world, "go now")
    settle("--no-person", "their rule 5")
    assert start()["no_person"] == "their rule 5"
    settle("--person", "watch it", "--film")
    late(world, "go again")
    monkeypatch.setattr(offer, "filming", lambda: False)
    with pytest.raises(offer.Refused, match="nothing is recording"):
        start("go again")
    with pytest.raises(offer.Refused, match="has not been looked at"):          # the repeat of 29 December, begun on boxes in black and white
        start("go again", film="x", shot=None)
    assert start("go again", film="x")
    (world / "other").write_text("other")
    with pytest.raises(offer.Refused, match="none of the builds"):
        start("go again", film="x", driver="other")
    offer.keep("fix", lambda o: o["test"].update(at="2099-01-01T00:00:00+00:00"))      # settled again after their go
    with pytest.raises(offer.Refused, match="in nothing the owner has typed"):
        start("go again", film="x")
    settle()
    (world / "ours-driver").write_text("built again")
    commit(world / "ours", "a.cpp", "one\ntwo\nthree\n")
    commit(world / "theirs", "AGENTS.md", "a person, twice\n")
    git(world / "ours", "fetch", "-q", "origin")
    out = run("test", "fix")[1]
    assert "not the build that was settled" in out and "the change is another" in out and "changed its own rules" in out


def test_proof_from_the_kit_says_who_was_there(world, run):
    log = world / "log.txt"
    assert "--person" in run("proof", "fix", "hardware", log, "--says", "0 counts")[1]
    late(world, ASKED)
    assert "a question of theirs" in run("proof", "fix", "hardware", log, "--says", "0", "--person", "look at a bagged scope")[1]
    late(world, "yeah thats what i heard , could hear them from the next room")
    assert run("proof", "fix", "hardware", log, "--says", "0", "--person", "thats what i heard")[0] == 0
    offer.keep("fix", lambda o: o["proofs"]["hardware"].pop("person"))      # as one kept before this was asked
    assert "nobody is said to have seen or heard it" in run("check", "fix")[1]


def test_only_what_was_checked_is_sent(world, run, monkeypatch):
    ready(world, run)
    o, sha = offer.load("fix"), git(world / "ours", "rev-parse", "fix")
    offer.fits(o, ["git", "push", "fork", f"{sha}:refs/heads/fix"])
    body = str(world / "body.md")
    make = ["gh", "pr", "create", "-R", "them/drivers", "--head", "Me:fix", "--title", "a: two", "--body-file", body]
    real, holds = offer.git, {}
    monkeypatch.setattr(offer, "git", lambda o, *a, **k: f"{holds['it']}\tx" if a[0] == "ls-remote" else real(o, *a, **k))
    holds["it"] = "0" * 40
    with pytest.raises(offer.Refused, match="push it first"):
        offer.fits(o, make)
    holds["it"] = sha
    offer.fits(o, make)
    (world / "other.md").write_text("not checked")
    for words in (["git", "push", "fork", "fix"], ["git", "push", "origin", f"{sha}:refs/heads/fix"],
                  ["git", "push", "fork", f"{sha}:refs/heads/fix", "-o", "merge_request.create"],
                  [*make[:-1], str(world / "other.md")], [w.replace("them/", "others/") for w in make],
                  [w.replace("a: two", "b") for w in make], [w.replace("Me:fix", "Me:else") for w in make],
                  ["gh", "pr", "comment", "1", "-R", "them/drivers", "--body-file", body], ["ls"]):
        with pytest.raises(offer.Refused):
            offer.fits(o, words)


def test_anothers_work_on_the_same_file_stops_it_when_sent(world, run, monkeypatch):
    ready(world, run)
    today = offer.stamp()

    def theirs(**more):
        return {"number": 7, "title": "same", "state": "open", "at": today, "url": "https://x/7", "branch": "b", "head": "h1", "who": "them",
                "files": ["a.cpp", "z"], **more}
    there = [theirs()]
    monkeypatch.setattr(offer, "requests", lambda to: there)
    assert "7 (open, them" in run("others", "fix")[1]
    code, out = run("send", "fix", "--browser")
    assert code == 1 and "same files" in out and "open" not in offer.load("fix")
    assert run("others", "fix", "--answer", "7", "--says", "half of it is theirs")[0] == 0
    assert run("send", "fix", "--browser")[0] == 0
    there[0] = theirs(head="h2")                # they changed it since
    assert run("send", "fix", "--browser")[0] == 1
    assert offer.SHARED.search("kstars/CMakeLists.txt") and offer.SHARED.search("kstars/kstars.kcfg") and not offer.SHARED.search("a.cpp")
    for passes in (theirs(files=["z"]), theirs(state="merged", at="2020-01-01T00:00:00Z"), theirs(who="me", branch="fix")):
        there[0] = passes
        assert run("send", "fix", "--browser")[0] == 0, passes
    there[0] = theirs(state="merged", number=8)
    assert run("send", "fix", "--browser")[0] == 1


def test_what_it_builds_on_moving_stops_it_when_sent(world, run, monkeypatch):
    log = world / "log.txt"
    for on in ([], ["--on", "them/core"], ["--on", "them/core@master"]):
        assert run("proof", "fix", "dependencies", log, "--says", "seen", *on)[0] == 1
    ready(world, run)
    assert run("send", "fix", "--browser")[0] == 0
    newest = ["b" * 40]
    monkeypatch.setattr(offer, "since", lambda repo, commit: (commit, newest[0], ["bbbbbbbbb mended in another file"]))
    code, out = run("send", "fix", "--browser")
    assert code == 1 and "them/core, which it builds on" in out and "mended in another file" in out
    assert run("others", "fix", "--answer", "them/core", "--says", "another fault")[0] == 0
    assert run("send", "fix", "--browser")[0] == 0
    newest[0] = "c" * 40
    assert run("send", "fix", "--browser")[0] == 1
    assert run("proof", "fix", "dependencies", "--not-needed", "it builds on nothing")[0] == 0
    assert run("send", "fix", "--browser")[0] == 0


def test_a_commit_that_is_not_theirs_is_no_dependency(monkeypatch):
    def github(status, total=1):
        said = json.dumps({"status": status, "total_commits": total, "base_commit": {"sha": "a" * 40},
                           "commits": [{"sha": "b" * 40, "commit": {"message": "mend\n\nmore"}}]})
        monkeypatch.setattr(offer.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, said, ""))
    github("ahead")
    assert offer.since("them/core", "aaaaaaa") == ("a" * 40, "b" * 40, ["bbbbbbbbb mend"])
    for bad in (("diverged",), ("behind",), ("ahead", 300)):
        github(*bad)
        with pytest.raises(offer.Refused):
            offer.since("them/core", "aaaaaaa")


def test_words_need_a_go_for_those_words(world, run):
    note = world / "note.md"
    note.write_text("Thank you.")
    assert run("new", "thanks", "--kind", "words", "--to", "them/drivers", "--title", "a reply", "--body", note)[0] == 0
    say(world, "post it")
    assert run("go", "thanks", "--words", "post it")[0] == 0
    o = offer.load("thanks")
    offer.fits(o, ["gh", "pr", "comment", "1", "-R", "them/drivers", "--body-file", str(note)])
    for words in (["gh", "pr", "comment", "1", "-R", "them/drivers", "--body", "hi"], ["git", "push", "fork", "fix"],
                  ["gh", "pr", "create", "-R", "them/drivers", "--body-file", str(note)]):
        with pytest.raises(offer.Refused):
            offer.fits(o, words)
    note.write_text("No thank you.")
    assert "other words" in run("check", "thanks")[1]


@pytest.mark.parametrize("command, to", [
    ("gh pr create -R them/drivers --title x", "them/drivers"),
    ("U=$(gh pr create --repo=them/drivers --title x)", "them/drivers"),
    ("echo \"$(gh issue create -R them/drivers -t x)\"", "them/drivers"),
    ("bash -c 'gh issue comment 3 -R them/drivers -b hi'", "them/drivers"),
    ("gh pr comment https://github.com/them/drivers/pull/3 -b hi", "them/drivers"),
    ("gh pr create --fill", "them/drivers"),
    ("gh api -X POST repos/them/drivers/security-advisories/reports --input r.json", "them/drivers"),
    ("gh api repos/them/drivers/issues/1/comments -f body=hi", "them/drivers"),
    ("gh api graphql -f query='mutation { x }'", "?"),
    ("git push fork fix", "Me/drivers"),
    ("git push origin fix", "them/drivers"),
    ("cd / && git -C {ours} push -q --force fork fix", "Me/drivers"),
    ("git push git@invent.kde.org:me/kstars.git x", "me/kstars"),
    ("curl -X POST https://invent.kde.org/api/v4/projects/1/merge_requests", "invent.kde.org"),
])
def test_the_direct_ways_are_refused(world, command, to):
    command = command.replace("{ours}", str(world / "ours"))
    assert to in [t for _, t in policy.abroad(command, str(world / "ours"), MINE)]
    said = guard.check("all", {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(world / "ours")})
    assert said and "./ty offer send" in said


@pytest.mark.parametrize("command", [
    "gh pr view 3 -R them/drivers", "gh pr list -R them/drivers", "gh api repos/them/drivers/pulls/3",
    "gh api -X GET search/issues -f q=x", "gh repo fork them/drivers --clone=false", "gh issue create -R Me/own -t x",
    "git push --dry-run fork fix", "git fetch origin", "git commit -m 'gh pr create -R them/drivers'",
    "git push https://github.com/Me/own.git main", "curl -s https://invent.kde.org/api/v4/projects/1",
    "cat > x.md <<'E'\ngh pr create -R them/drivers\nE\n", "./ty offer send fix -- gh pr create -R them/drivers",
])
def test_reading_and_our_own_go_through(world, command):
    assert guard.check("upstream-gate", {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(world / "ours")}) is None


def test_the_browsers_forms(world, run):
    def asked(url):
        return guard.check("upstream-gate", {"tool_name": "mcp__claude-in-chrome__browser_batch",
                                             "tool_input": {"actions": [{"name": "navigate", "input": {"url": url}}]}})
    form = "https://invent.kde.org/me/drivers/-/merge_requests/new?merge_request%5Bsource_branch%5D=fix"
    assert asked(form) and asked("https://github.com/them/drivers/issues/new")
    assert asked("github.com/them/drivers/issues/new") and asked("www.github.com/them/drivers/compare/a...b?expand=1")
    assert asked("https://github.com/them/drivers/pull/3") is None and asked("https://github.com/Me/own/issues/new") is None
    ready(world, run)
    assert run("send", "fix", "--browser")[0] == 0
    assert asked(form) is None and asked("https://invent.kde.org/me/other/-/merge_requests/new")
    offer.keep("fix", lambda o: o.update(open="2020-01-01T00:00:00+00:00"))
    assert asked(form)


def test_off_without_its_folder_and_shut_without_its_owner(world):
    call = {"tool_name": "Bash", "tool_input": {"command": "gh pr create -R them/drivers"}, "cwd": str(world)}
    (offer.BOOK / "owner.json").unlink()
    with pytest.raises(FileNotFoundError):      # main() turns any failure into a refusal
        guard.check("upstream-gate", call)
    offer.BOOK.rmdir()
    assert guard.check("upstream-gate", call) is None


def test_the_real_checklists_are_read():
    general = offer.checklist("somebody/else")
    assert len(general) >= 5
    for to in ("indilib/indi", "indilib/indi-3rdparty", "education/kstars", "documentation/kstars-docs-kde-org"):
        assert len(offer.checklist(to)) > len(general) + 10
