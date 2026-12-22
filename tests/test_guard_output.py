"""The unfiltered-hardware-output rule in .claude/hooks/guard.py (3 December 2026)."""
import sys
from pathlib import Path

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

# The hooks folder leaves the path again: its sky.py would stand in for the
# project's in every test after this one.
sys.path.remove(HOOKS)

REFUSED = [
    './mount.py goto M31 2>&1 | grep -v "^(Each" | tail -2',   # the command of 3 December
    './mount.py goto M31 --dry-run 2>&1 | head -1 && ./mount.py goto M31',
    './mount.py goto M31 > /dev/null 2>&1',
    './focus.py --check 2>&1 | tail -6',
    'bash -c "./mount.py goto M31 | tail"',
    'FOO=1 ./mount.py goto M31 | tail',
    '(./mount.py goto M31) | tail',
    '{ ./mount.py goto M31; } | tail',
    './mount.py goto M31 |& tail',
    './mount.py goto M31 | tee x | tail',
    './mount.py goto M31 --dry-run | tee x && ./mount.py goto M31',   # tee would hide the dry run's failure
    './mount.py jog dec 3 2>/dev/null',
    '{ ./mount.py goto M31; } > /dev/null',
    '(./mount.py goto M31) 2> x.log',
    './mount.py goto M31 | tee x > /dev/null',
    'bash -c "./mount.py goto M31 > /dev/null"',
]
ALLOWED = [
    'cd ~/telescopeyoke; ./mount.py goto M31 --dry-run 2>&1 && ./mount.py goto M31 2>&1',
    './mount.py goto M31 2>&1 | tee cache/x.log',
    './mount.py status 2>&1 | tail -1',
    './ty bg keeper --kind service -- ./keeper.py start 2>&1 | tail -1',
    'grep -n x cache/guide-run.log | tail',
    './ty jobs 2>&1 | grep rain',
    './mount.py goto M31 2>&1; ./ty jobs | grep rain',
    './mount.py jog dec 3 2>&1',
]


def verdict(command):
    return guard.check("all", {"tool_name": "Bash", "tool_input": {"command": command}})


def test_refused():
    for command in REFUSED:
        assert verdict(command), command


def test_allowed():
    for command in ALLOWED:
        assert verdict(command) is None, command
