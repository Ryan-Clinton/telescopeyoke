"""What a night on Windows loads must load there: no module it reaches may import a Unix-only library as it starts
(31 December 2026: guider.py did, and a guided run would have ended at its first dither)."""

import ast

import config

UNIX = {"fcntl", "termios", "pty", "pwd", "grp", "resource"}
# These run KStars, INDI or a pretend serial line, which are Linux only here.
LINUX = {"boltsim", "desktopqueue", "eqmodcrash", "leadtest"}


def at_the_top(path):
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.Import):
            yield from (one.name.split(".")[0] for one in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module.split(".")[0]


def test_no_script_needs_a_unix_library_to_load():
    scripts = {p.stem: set(at_the_top(p)) for p in config.SRC.glob("*.py")}
    assert {name for name, needs in scripts.items() if needs & UNIX} <= LINUX
    assert {name for name, needs in scripts.items() if needs & LINUX} - LINUX <= {"ekosmount", "sessiontest"}
