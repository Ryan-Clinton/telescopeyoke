"""upstream.py, and what guard.py refuses the agents that prepare a submission. Nothing here reaches any network."""
import json
import sys
from pathlib import Path

import pytest

import upstream

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

sys.path.remove(HOOKS)
ROOT = str(guard.PROJECT)


@pytest.fixture
def theirs(monkeypatch, tmp_path):
    """Their files by name; None is not there, an Unread is a server that did not answer."""
    files = {"AGENTS.md": "be good\n"}

    def rule_file(to, commit, name):
        got = files.get(name)
        if isinstance(got, Exception):
            raise got
        return got and (got, "https://x/" + name)
    monkeypatch.setattr(upstream, "KEPT", tmp_path / "kept")
    monkeypatch.setattr(upstream, "newest", lambda to: "c0ffee")
    monkeypatch.setattr(upstream, "rule_file", rule_file)
    return files


def test_a_changed_rule_is_shown(theirs, capsys, tmp_path):
    assert upstream.rules("indi") == 0
    assert "first read" in capsys.readouterr().out
    theirs["AGENTS.md"] = "be very good\n"
    assert upstream.rules("indi", tmp_path / "mine") == 0
    said = capsys.readouterr().out
    assert "CHANGED" in said and "+be very good" in said
    assert (tmp_path / "mine" / "AGENTS.md").read_text() == "be very good\n"


def test_rules_that_could_not_be_read_are_not_missing_rules(theirs, capsys):
    theirs["CONTRIBUTING.md"] = upstream.Unread("timed out")
    assert upstream.rules("indi") == 1
    assert "CONTRIBUTING.md" in capsys.readouterr().err
    theirs.clear()
    assert upstream.rules("indi") == 1


def test_a_search_that_failed_is_not_nothing_found(monkeypatch, capsys, tmp_path):
    def gh(where, **query):
        if where == "search/commits":
            raise upstream.Unread("rate limit")
        return {"total_count": 0, "items": []} if where.startswith("search") else []
    monkeypatch.setattr(upstream, "gh", gh)
    assert upstream.search("drivers-docs", ["cooler"], keep=tmp_path / "s.txt") == 1
    assert "nothing is known of it" in capsys.readouterr().err
    assert "NOT READ indilib/drivers-docs, commits, 'cooler'" in (tmp_path / "s.txt").read_text()


def test_a_wrong_file_name_is_not_an_unchanged_file(monkeypatch):
    monkeypatch.setattr(upstream, "gh", lambda where, **query: [])
    with pytest.raises(upstream.Unread):
        upstream.of_file("indilib/indi", "no/such.cpp", None)


def asked(rule, tool, agent="a1", **data):
    return guard.check(rule, {"tool_name": tool, "tool_input": data, "cwd": ROOT, **({"agent_id": agent} if agent else {})})


@pytest.mark.parametrize("line", ["./ty offer go X --words 'go'", "./ty offer send X -- gh pr create", "./ty offer outcome X sent",
                                  "cd /x && ./ty offer go X --words yes", "python3 scripts/offer.py go X --words yes",
                                  "./ty bughunt mark B7 send --by owner --why x"])
def test_the_owners_words_are_not_a_subagents(line):
    assert asked("owner-only", "Bash", command=line)
    assert asked("all", "Bash", command=line)
    assert asked("owner-only", "Bash", agent=None, command=line) is None      # the main session, which asks them


@pytest.mark.parametrize("line", ["./ty offer check X", "./ty offer list", "./ty bughunt mark B7 agrees --by checker --why x", "git log --grep 'offer go'"])
def test_and_the_rest_goes_on(line):
    assert asked("owner-only", "Bash", command=line) is None


@pytest.mark.parametrize("tool, path, may", [
    ("Write", "cache/upstream-hunt/x/report.md", True), ("Edit", "cache/upstream-hunt/x/package/request.md", True),
    ("Write", "cache/offers/x.json", False), ("Write", "scripts/offer.py", False), ("Write", "cache/upstream-hunt/../offers/x.json", False),
    ("Write", "", False), ("Write", "cache/upstream-hunt/x/core/.git/config", False), ("Write", "docs/x.md", False),
    ("Read", "docs/development/offering-to-indi.md", True), ("Read", "cache/upstream-hunt/x/core/a.cpp", True), ("Read", "config.toml", False),
    ("Read", "docs/../config.toml", False), ("Read", ".env", False), ("Read", "cache/bug-ledger-private/ledger.jsonl", False),
    ("Read", str(Path.home() / ".ssh" / "id"), False), ("Read", "", False)])
def test_where_the_preparer_writes_and_reads(tool, path, may):
    assert (asked("preparer-places", tool, file_path=path) is None) == may


@pytest.mark.parametrize("tool, data, may", [
    ("Grep", {"pattern": "x"}, False), ("Grep", {"pattern": "x", "path": "docs"}, True), ("Glob", {"pattern": "/home/**"}, False),
    ("Glob", {"pattern": "../**", "path": "docs"}, False), ("Glob", {"pattern": "**/*.cpp", "path": "cache/upstream-hunt/x"}, True)])
def test_where_the_preparer_searches(tool, data, may):
    assert (asked("preparer-places", tool, **data) is None) == may


@pytest.mark.parametrize("line, may", [
    ("./ty upstream projects", True), ("./ty upstream rules indi --keep cache/upstream-hunt/x/package/rules", True),
    ("./ty upstream search indi 'guide pulse' abort --file a/b.cpp --keep cache/upstream-hunt/x/package/search.txt", True),
    ("./ty bughunt find cache/upstream-hunt/x 'Abort'", True),
    ("./ty bughunt lab cache/upstream-hunt/x --why \"does it build\" <<'END'\nmake\nEND", True),
    ("./ty upstream rules indi --keep cache/upstream-hunt/x/core/.git/hooks", False),
    ("./ty upstream search indi x --keep cache/upstream-hunt/x/core/.git/config", False),
    ("./ty upstream rules indi --keep scripts", False), ("./ty upstream rules indi --keep", False), ("./ty upstream rules indi --keep=scripts", False),
    ("./ty upstream rules indi --kee scripts", False), ("./ty upstream search indi x; rm -r docs", False), ("./ty upstream search indi x > README.md", False),
    ("./ty upstream search indi \"$(cat config.toml)\"", False), ("./ty upstream search indi x\nls", False), ("cd docs && ./ty upstream projects", False),
    ("git push", False), ("git clone https://x/y cache/upstream-hunt/x/y", False), ("python3 x.py", False), ("cat README.md", False), ("claude -p hello", False),
    ("./ty offer go X --words yes", False), ("", False)])
def test_what_the_preparers_shell_runs(line, may):
    assert (asked("preparer-places", "Bash", command=line) is None) == may
    assert asked("preparer-places", "Bash", command=line, run_in_background=True)


def test_the_agents_are_held_to_it():
    """The rule works only where the agent's own page names it, and an agent that could start another would be out of it."""
    pages = {n: (Path(ROOT) / ".claude" / "agents" / f"{n}.md").read_text(encoding="utf-8").split("---")[1] for n in ("upstream-preparer", "submission-reviewer")}
    head = pages["upstream-preparer"]
    assert '"preparer-places"' in head and '"Read|Grep|Glob|Edit|Write|Bash|PowerShell"' in head and "by name" in head
    for text in pages.values():
        tools = next(w for w in text.splitlines() if w.startswith("tools:"))
        assert "Agent" not in tools
    assert not {"Edit", "Write", "WebFetch", "WebSearch"} & set(tools.removeprefix("tools:").replace(",", " ").split())       # the reviewer's


def test_the_person_is_asked_before_the_preparer_starts():
    """Only that the setting is there, for that agent's name: that Claude Code then asks is its own work, seen at the first start."""
    settings = json.loads((Path(ROOT) / ".claude" / "settings.json").read_text(encoding="utf-8"))
    assert "Agent(subagent_type:upstream-preparer)" in settings["permissions"]["ask"]
    assert "\nname: upstream-preparer\n" in (Path(ROOT) / ".claude" / "agents" / "upstream-preparer.md").read_text(encoding="utf-8")


def results(total, cut=False):
    def gh(where, per_page=0, page=1, **query):
        first = (page - 1) * per_page
        return {"total_count": total, "incomplete_results": cut, "items": list(range(first, min(total, first + per_page)))}
    return gh


@pytest.mark.parametrize("total, cut, read, whole", [(0, False, 0, True), (100, False, 100, True), (250, False, 250, True), (301, False, 300, False), (5, True, 5, False)])
def test_a_search_is_read_to_its_end_or_said_not_to_be(monkeypatch, total, cut, read, whole):
    monkeypatch.setattr(upstream, "gh", results(total, cut))
    count, got, part = upstream.gh_search("issues", "x")
    assert (count, got, part is None) == (total, list(range(read)), whole)


def test_a_search_read_in_part_fails(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(upstream, "of_requests", lambda *a: ("400", ["one"], "300 of 400 read"))
    monkeypatch.setattr(upstream, "of_commits", lambda *a: ("0", [], None))
    assert upstream.search("drivers-docs", ["cooler"], keep=tmp_path / "s.txt") == 1
    assert "NOT ALL READ" in capsys.readouterr().err and "PART READ" in (tmp_path / "s.txt").read_text()


def test_a_copy_of_the_rules_holds_only_what_was_read_then(theirs, capsys, tmp_path):
    mine, kept = tmp_path / "mine", tmp_path / "kept" / "indi"
    theirs.update({"SECURITY.md": "write to us\n", "CONTRIBUTING.md": "old\n"})
    upstream.rules("indi", mine)
    theirs["SECURITY.md"] = None
    theirs["CONTRIBUTING.md"] = upstream.Unread("timed out")
    assert upstream.rules("indi", mine) == 1
    assert "SECURITY.md: GONE" in capsys.readouterr().out
    assert sorted(p.name for p in mine.iterdir()) == ["AGENTS.md", "COMMIT"]
    assert "NOT READ CONTRIBUTING.md" in (mine / "COMMIT").read_text()
    assert not (kept / "SECURITY.md").exists() and "OLDER COPY CONTRIBUTING.md" in (kept / "COMMIT").read_text()
    theirs["CONTRIBUTING.md"] = "new\n"
    upstream.rules("indi", mine)
    assert "-old" in capsys.readouterr().out       # still told what changed since it was last really read
