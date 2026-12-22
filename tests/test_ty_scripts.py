"""./ty NAME runs any script by its name, and is classed as that script
(the layout move, 22 December 2026: every command becomes ./ty NAME)."""
import pytest

import policy


@pytest.mark.parametrize("words, script, cls", [
    (["./ty", "mount", "goto", "M31"], "mount.py", "hardware"),
    (["./ty", "mount", "status"], "mount.py", None),
    (["./ty", "polaralign", "--step", "20"], "polaralign.py", "hardware"),
    (["./ty", "polaralign", "--step", "20", "--dry-run"], "polaralign.py", None),
    (["./ty", "--rig", "x", "shoot", "M31"], "shoot.py", "hardware"),
    (["./ty", "doctor", "--json"], "doctor.py", None),
    (["./ty", "candidates", "M31"], "candidates.py", None),
])
def test_a_script_by_its_name_is_classed_as_that_script(words, script, cls):
    assert policy.script_run(words) == script
    direct = policy.classify(["./" + script] + words[words.index(script[:-3]) + 1:])
    assert policy.classify(words) == direct
    if cls:
        assert direct == cls


@pytest.mark.parametrize("words", [["./ty", "status"], ["./ty", "candidates"], ["./ty", "run", "stop"],
                                   ["./ty", "nonesuch"], ["./ty", "../etc/passwd"], ["./ty"]])
def test_tys_own_words_and_unknown_ones_run_no_script(words):
    assert policy.script_run(words) is None


def test_an_unknown_word_is_the_worst_it_could_be():
    assert policy.classify(["./ty", "nonesuch"]) == "hardware"
