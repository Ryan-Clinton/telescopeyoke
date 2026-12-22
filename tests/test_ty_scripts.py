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


# Every script, not a sample (22 December 2026): whichever way it is typed,
# ./ty NAME, ./scripts/NAME.py or the old ./NAME.py, a command is the same
# script and the same class, with each of these argument sets.
import subprocess  # noqa: E402
import sys  # noqa: E402
from pathlib import Path  # noqa: E402

SCRIPTS = sorted(p.stem for p in (Path(policy.__file__).parent).glob("*.py"))
ARGS = [[], ["--dry-run"], ["--demo"], ["--json"], ["--help"], ["status"], ["goto", "M31"], ["stop"],
        ["--check"], ["run"], ["M31", "--frames", "4"], ["--watch"]]


@pytest.mark.parametrize("name", [n for n in SCRIPTS if policy.ty_script([n, "x"]) == f"{n}.py"])
def test_every_script_is_the_same_command_in_every_form(name):
    for rest in ARGS:
        if name == "candidates" and not any(not w.startswith("-") for w in rest):
            continue        # ty candidates with no field named is ty's own view (policy.ty_script)
        forms = (["./ty", name, *rest], [f"./scripts/{name}.py", *rest], [f"./{name}.py", *rest],
                 [sys.executable, f"scripts/{name}.py", *rest])
        assert {policy.script_run(f) for f in forms} == {f"{name}.py"}, rest
        assert len({policy.classify(f) for f in forms}) == 1, (name, rest, [policy.classify(f) for f in forms])
        assert len({policy.classify_text(" ".join(f)) for f in forms[:3]}) == 1, (name, rest)


def test_a_script_name_ty_keeps_for_itself_is_said():
    own = [n for n in SCRIPTS if policy.ty_script([n, "x"]) not in (None, f"{n}.py")]
    taken = [n for n in SCRIPTS if policy.ty_script([n, "x"]) is None]
    # ty's own views by these names: each still reachable as ./scripts/NAME.py
    assert set(taken) <= set(policy.TY) | set(policy.TY_READS), taken
    assert not own, own


ROOT = Path(policy.__file__).resolve().parents[1]


@pytest.mark.parametrize("rest, code", [(["--help"], 0), (["--no-such-option"], 2)])
def test_ty_gives_back_the_scripts_exit_code(rest, code):
    done = subprocess.run([sys.executable, str(ROOT / "ty"), "sxwheel", *rest], cwd=ROOT,
                          capture_output=True, text=True, timeout=60)
    assert done.returncode == code, done.stderr[-400:]
