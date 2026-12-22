"""The checkout's root stays as AGENTS.md ("Layout") says (22 December 2026,
after 300-odd scripts were moved out of it): ty, the installers and the
project files at the top; every script in scripts/. A new file at the root
fails here, and the answer is to put it where it belongs, or, if it really
is a project file, to add it below."""
import shutil
import subprocess

import pytest

import config

ROOT_FILES = {
    ".gitattributes", ".gitignore", "AGENTS.md", "CHANGELOG.md", "CITATION.cff", "CLAUDE.md",
    "CONTRIBUTING.md", "LICENSE", "README.md", "config.example.toml", "install.ps1", "install.sh",
    "llms.txt", "pyproject.toml", "requirements-weather.txt", "stream-targets.toml", "try-demo.cmd",
    "ty", "ty.cmd",
}


def tracked():
    if not shutil.which("git") or not (config.ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(["git", "-C", str(config.ROOT), "ls-files"], capture_output=True, text=True, check=True)
    return out.stdout.splitlines()


def test_nothing_new_at_the_root():
    extra = sorted({p for p in tracked() if "/" not in p} - ROOT_FILES)
    assert not extra, f"files at the checkout's root that belong elsewhere (scripts/, docs/, tests/): {extra}"


def test_no_python_outside_its_folders():
    # Scripts in scripts/, tests in tests/; the hooks and tools have their own.
    stray = [p for p in tracked() if p.endswith(".py") and "/" not in p]
    assert not stray, f"Python at the root: {stray}"
