"""No script is started from the checkout's root any more (22 December 2026:
after the move into scripts/, launches built as ROOT / script, the sky hook's
root / script and strings like "./NAME.py" were missed by a search for
literal file names, and broke the weather refresh, the mosaic join, and the
patrol's and starwatch's colour steps)."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = {p.stem for p in (ROOT / "scripts").glob("*.py")}
FILES = sorted([*(ROOT / "scripts").rglob("*.py"), *(ROOT / ".claude" / "hooks").glob("*.py"), ROOT / "ty"])

# ROOT joined with a name held in a variable: each one here is checked to be
# data, not a script. A new one fails until it is looked at.
ROOT_JOINS_ALLOWED = {
    ("release.py", "page"),          # a page of the docs
    ("agent.py", "run"),             # a session's folder
    ("config.py", "marker"),         # ty and config.example.toml, the root's own files
    ("variables.py", "f"),           # root is config.SRC there
    ("sky.py", "script"),            # root / "scripts" / script, the old root only when it has the script
    ("camera_probe.py", "port"),     # /sys/bus/usb/devices / port
    ("realsnapshot.py", "name"),     # the install's own data folders
    ("backup.py", "library"),        # a folder of the backup's
    ("jobs.py", "row"),              # a file git names
    ("chattools.py", "found"),       # a picture the security camera made
    ("bughunt.py", "run"),           # the folder that shows what our own kit did
    ("serve.py", "config"), ("stream.py", "config"),   # root / config.SRC...: the scripts' folder itself
}
# The one place that names the old form on purpose: recognising a command
# kept before the move.
OLD_FORM_ALLOWED = {"agent.py"}


def _code(path):
    """The file without its comments and docstrings' prose lines."""
    return path.read_text(encoding="utf-8", errors="replace")


def test_no_script_is_named_by_its_old_place():
    found = []
    for path in FILES:
        if path.name in OLD_FORM_ALLOWED:
            continue
        for n, line in enumerate(_code(path).splitlines(), 1):
            for name in re.findall(r"(?<![\w/])\./([a-z_0-9]+)\.py\b", line):
                if name in SCRIPTS:
                    found.append(f"{path.relative_to(ROOT)}:{n}: ./{name}.py")
    assert not found, "\n".join(found)


def test_no_script_is_started_from_the_root():
    found = []
    for path in FILES:
        for n, line in enumerate(_code(path).splitlines(), 1):
            if re.search(r"\b(?:config\.|settings_of\.)?ROOT\s*/\s*f?[\"'][a-z_0-9]+\.py[\"']", line):
                found.append(f"{path.relative_to(ROOT)}:{n}")
            for name in re.findall(r"\b(?:ROOT|root)\s*/\s*([a-z_]+)\b(?!\s*[\"'(])", line):
                if (path.name, name) not in ROOT_JOINS_ALLOWED:
                    found.append(f"{path.relative_to(ROOT)}:{n}: ROOT / {name}")
    assert not found, "\n".join(found)
