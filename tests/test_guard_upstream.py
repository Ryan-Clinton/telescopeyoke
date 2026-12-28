"""The upstream-only rule in .claude/hooks/guard.py: what astro-bug-hunter may read."""
import sys
from pathlib import Path

import pytest

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

sys.path.remove(HOOKS)     # its sky.py would stand in for the project's

ROOT = guard.PROJECT
HUNT = str(ROOT / guard.UPSTREAM)


def asked(tool, cwd=str(ROOT), **data):
    return guard.check("upstream-only", {"tool_name": tool, "tool_input": data, "cwd": cwd})


@pytest.mark.parametrize("tool, data", [
    ("Read", {"file_path": HUNT + "/3p/indi-asi/asi_base.cpp"}),
    ("Read", {"file_path": str(ROOT / guard.HUNTING)}),
    ("Grep", {"pattern": "x", "path": HUNT}),
    ("Glob", {"pattern": "**/*.cpp", "path": HUNT + "/3p"}),
    ("Glob", {"pattern": HUNT + "/**/*.h"}),
])
def test_its_own_places(tool, data):
    assert asked(tool, **data) is None


@pytest.mark.parametrize("tool, data", [
    ("Read", {"file_path": str(ROOT / "config.toml")}),
    ("Read", {"file_path": HUNT + "/../../config.toml"}),
    ("Read", {"file_path": HUNT + "-other/x"}),
    ("Read", {}),
    ("Grep", {"pattern": "token"}),                      # no path: the whole checkout
    ("Grep", {"pattern": "token", "path": str(Path.home())}),
    ("Glob", {"pattern": "**/*.toml"}),
    ("Glob", {"pattern": "/etc/*"}),
    ("Glob", {"pattern": "../../*.toml", "path": HUNT}),
])
def test_nowhere_else(tool, data):
    assert asked(tool, **data)


def test_a_link_out_is_followed(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "PROJECT", tmp_path)
    (tmp_path / guard.UPSTREAM).mkdir(parents=True)
    (tmp_path / "config.toml").write_text("secret")
    (tmp_path / guard.UPSTREAM / "innocent.txt").symlink_to(tmp_path / "config.toml")
    assert asked("Read", cwd=str(tmp_path), file_path=str(tmp_path / guard.UPSTREAM / "innocent.txt"))
