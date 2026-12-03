"""The unfiltered-hardware-output rule in .claude/hooks/guard.py (3 December 2026)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / ".claude" / "hooks"))
import guard  # noqa: E402

REFUSED = [
    './mount.py goto M31 2>&1 | grep -v "^(Each" | tail -2',   # the command of 3 December
    './mount.py goto M31 --dry-run 2>&1 | head -1 && ./mount.py goto M31',
    './mount.py goto M31 > /dev/null 2>&1',
    './focus.py --check 2>&1 | tail -6',
]
ALLOWED = [
    'cd ~/telescopeyoke; ./mount.py goto M31 --dry-run 2>&1 && ./mount.py goto M31 2>&1',
    './mount.py goto M31 2>&1 | tee cache/x.log',
    './mount.py status 2>&1 | tail -1',
    './ty bg keeper --kind service -- ./keeper.py start 2>&1 | tail -1',
    'grep -n x cache/guide-run.log | tail',
    './ty jobs 2>&1 | grep rain',
]


def verdict(command):
    return guard.check("all", {"tool_name": "Bash", "tool_input": {"command": command}})


def test_refused():
    for command in REFUSED:
        assert verdict(command), command


def test_allowed():
    for command in ALLOWED:
        assert verdict(command) is None, command
