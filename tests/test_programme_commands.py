"""The planner's command for each programme is the one its file names, whole
(22 December 2026: "./ty starwatch" with no star failed at its start)."""
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_every_programme_command_names_its_programme():
    import planning.nightreport  # noqa: F401 - the module whose pattern this is
    source = (ROOT / "scripts" / "planning" / "nightreport.py").read_text()
    pattern = re.search(r're\.search\(r"(then [^"]+)", text\)', source).group(1)
    files = sorted((ROOT / "programmes").glob("*.toml"))
    assert files
    for path in files:
        text = path.read_text()
        found = re.search(pattern, text)
        if found:
            assert path.stem in found.group(1).split(), (path.name, found.group(1))
