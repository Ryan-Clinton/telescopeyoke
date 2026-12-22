"""The procedure-first rule in .claude/hooks/guard.py (7 December 2026)."""
import sys

import pytest
from pathlib import Path

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

# The hooks folder leaves the path again: its sky.py would stand in for the
# project's in every test after this one.
sys.path.remove(HOOKS)


def call(command, transcript):
    return guard.check("procedure-first", {"tool_name": "Bash", "tool_input": {"command": command},
                                           "transcript_path": str(transcript)})


def test_focus_refused_until_its_skill_is_read(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text('{"type":"user"}\n')
    for command in ("./ty bg starfocus -- ./focus.py 2>&1", "./focus.py --auto", "python3 focus.py --check"):
        assert "skills/focus/SKILL.md" in call(command, t)
    t.write_text('{"name":"Skill","input":{"skill":"focus"}}\n')
    assert call("./ty bg af -- ./focus.py --auto 2>&1", t) is None


def test_a_summary_forgets_the_reading(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text('{"name":"Skill","input":{"skill":"focus"}}\n{"type":"system","subtype":"compact_boundary"}\n')
    assert call("./focus.py --auto", t)
    t.write_text(t.read_text() + '{"input":{"file_path":".claude/skills/focus/SKILL.md"}}\n')
    assert call("./focus.py --auto", t) is None


def test_polar_and_shoot_have_their_own(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text('{"name":"Skill","input":{"skill":"focus"}}\n')
    assert "polar-align" in call("./ty bg p -- ./polaralign.py 2>&1", t)
    assert "imaging-run" in call("./shoot.py M31", t)


def test_what_only_says_or_reads_goes_through(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text("{}\n")
    for command in ("./focus.py --auto --dry-run", "./polaralign.py --where", "./focus.py --help",
                    "grep -n auto focus.py", "ruff check focus.py mount.py", "git add polaralign.py",
                    "./schedule.py add 'focus' 6 ./focus.py --auto", "TY_DEMO=1 ./focus.py --auto"):
        assert call(command, t) is None, command


def test_a_mention_is_not_a_reading(tmp_path):
    t = tmp_path / "t.jsonl"
    t.write_text('{"content":"read .claude/skills/focus/SKILL.md first"}\n'
                 '{"input":{"command":"grep -n auto .claude/skills/focus/SKILL.md"}}\n')
    assert call("./focus.py --auto", t)
    for reading in ('cat .claude/skills/focus/SKILL.md', 'cd x; echo \\"a\\"; sed -n 1,80p .claude/skills/focus/SKILL.md'):
        t.write_text('{"input":{"command":"' + reading + '"}}\n')
        assert call("./focus.py --auto", t) is None, reading


def test_no_transcript_lets_it_through():
    assert guard.check("procedure-first", {"tool_name": "Bash", "tool_input": {"command": "./focus.py --auto"}}) is None


@pytest.mark.parametrize("command, procedure", [
    ("./ty " + "polar" + "align --step 20", "polar-align"),
    ("./scripts/" + "polar" + "align.py --step 20", "polar-align"),
    ("./scripts/" + "focus.py --auto", "focus"),
    ("./ty " + "shoot M31", "imaging-run"),
    ("./scripts/" + "mount.py settime", "nightly-setup"),
])
def test_every_form_of_a_procedure_is_recognised(command, procedure):
    # 22 December 2026: commands become ./ty NAME and the scripts move to scripts/.
    assert [name for name, rule in guard.PROCEDURES if rule.search(command)] == [procedure]
