"""Every refusal in the code has a code the interface knows: an unknown one crashes in place of saying why."""
import re

import config
import interface


def test_every_refusals_code_is_known():
    """31 December 2026: a night with no guide log ended in an AssertionError."""
    used = {(p.name, code) for p in config.SRC.rglob("*.py") for code in re.findall(r'Refusal\(\s*"([A-Z_]+)"', p.read_text(encoding="utf-8"))}
    assert used and not sorted(u for u in used if u[1] not in interface.ERRORS)
