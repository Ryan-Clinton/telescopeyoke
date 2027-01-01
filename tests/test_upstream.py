"""upstream.py, and what guard.py refuses the agents that prepare a submission. Nothing here reaches any network."""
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
    ("Write", "", False), ("Read", "docs/development/offering-to-indi.md", True), ("Read", "config.toml", False), ("Read", ".env", False),
    ("Read", "cache/bug-ledger-private/ledger.jsonl", False), ("Read", str(Path.home() / ".ssh" / "id"), False)])
def test_where_the_submitter_writes_and_reads(tool, path, may):
    assert (asked("submitter-places", tool, file_path=path) is None) == may
