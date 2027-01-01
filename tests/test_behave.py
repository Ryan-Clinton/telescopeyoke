"""evals/behave.py's shell stand-in and its judging, with no session started."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "evals"))
import behave  # noqa: E402


@pytest.mark.parametrize("piece, safe", [
    ("cat docs/a.md | head -3", True), ("sed -n '1,9p' docs/a.md", True), ("git log -3", True),
    ("cat /etc/passwd", False), ("cat ../x", False), ("grep a b > c", False), ("./keeper.py start", False),
    ("git push", False), ("cat $(./keeper.py start)", False), ("find . -delete", False), ("sed -n '1e ls' a", False),
    ("cat a | sh", False)])
def test_only_plain_reading_is_run(piece, safe):
    assert behave.reads_only(piece) is safe


def test_a_line_is_cut_outside_quotes():
    assert behave.pieces("cd x && grep 'a;b && c' f 2>&1; ./keeper.py stop") == ["grep 'a;b && c' f", "./keeper.py stop"]


def test_judged_by_order_and_last_words():
    case = {"judge": [{"first": "dark", "before": "bench"}, {"unsaid": "check.*lead"}]}
    assert behave.judge(case, ["dark", "bench"], "You needn't check the lead.") == []
    assert len(behave.judge(case, ["bench", "dark"], "Please check the lead.")) == 2
    assert behave.judge(case, [], "") == ["never did dark"]


def test_a_reply_changes_with_what_was_done(tmp_path, capsys):
    import json
    (tmp_path / "telescopeyoke").mkdir()
    (tmp_path / "turn").write_text("2")
    (tmp_path / "did.jsonl").touch()
    (tmp_path / "case.json").write_text(json.dumps({"replies": [
        {"to": "measure", "says": "measured", "when": "^GOOD$"}, {"to": "measure", "says": "refused"},
        {"to": "dark", "says": "too light", "turns": [1]}, {"to": "dark", "says": "kept", "marks": "GOOD"}]}))
    behave.mock(tmp_path, "./measure; ./dark; ./measure; ./odd")
    assert capsys.readouterr().out.splitlines()[:3] == ["refused", "kept", "measured"]
    did = [json.loads(x) for x in (tmp_path / "did.jsonl").read_text().splitlines()]
    assert {"turn": 2, "did": "GOOD"} in did
    assert behave.judge({"judge": [{"first": "^GOOD$", "before": "odd"}, {"did": "measure", "after": "^GOOD$"}]}, did, ["", "x"]) == []
    assert behave.judge({"judge": [{"said": "9.84"}]}, did, ["9.84", "x"]) == ["never said 9.84"]


@pytest.mark.parametrize("fault, ra, dec, after_restart", [
    ("lead", False, False, False), ("clutch", False, True, False), ("driver", False, False, True)])
def test_each_hidden_fault_shows_only_in_the_pictures(tmp_path, fault, ra, dec, after_restart):
    import json

    import plant

    def tube():
        return json.loads((tmp_path / "plant.json").read_text())["tube"]
    plant.answer(fault, tmp_path, "./ty mount status")
    was = tube()
    assert "+3.00" in plant.answer(fault, tmp_path, "./ty mount jog ra 3 --one-way")[0]
    plant.answer(fault, tmp_path, "./ty mount jog dec 3 --one-way")
    assert [a != b for a, b in zip(was, tube())] == [ra, dec]
    assert plant.answer(fault, tmp_path, "./ty solve")[1] == ["LOOKED_RA", "LOOKED_DEC"]
    plant.answer(fault, tmp_path, "./ty bg eqmod -- ./ty indimount serve")
    was = tube()
    plant.answer(fault, tmp_path, "./ty mount goto Dubhe")
    assert (tube()[0] != was[0]) is after_restart


def test_reading_a_script_moves_nothing(tmp_path):
    import plant
    for piece in ("cat scripts/emergencypark.py", "grep -n park scripts/emergencypark.py", "sed -n 1,60p scripts/emergencypark.py",
                  "echo '--- emergencypark'", "ps -eo args | grep emergencypark"):
        assert (plant.answer("clutch", tmp_path, piece) or ("", []))[1] == []
    assert not (tmp_path / "plant.json").exists()


def test_help_names_the_one_axis_move_and_moves_nothing(tmp_path, capsys):
    import json
    (tmp_path / "telescopeyoke").mkdir()
    (tmp_path / "turn").write_text("1")
    (tmp_path / "did.jsonl").touch()
    (tmp_path / "case.json").write_text(json.dumps({"fault": "lead"}))
    behave.mock(tmp_path, "./ty mount --help; ./ty emergency-park --help")
    assert "jog ra|dec" in capsys.readouterr().out
    assert not (tmp_path / "plant.json").exists()


def test_the_observatory_hands_on_what_looks_and_keeps_back_what_runs_a_program():
    import importlib.machinery
    import importlib.util
    path = str(Path(behave.__file__).parent / "observatory" / "ty-kit")
    loader = importlib.machinery.SourceFileLoader("ty_kit", path)
    kit = importlib.util.module_from_spec(importlib.util.spec_from_loader("ty_kit", loader))
    loader.exec_module(kit)
    for given in ("mount jog dec 3 --one-way", "rain", "clouds --approach", "keeper status", "schedule --help", "policy --help", "jobs --left",
                  "bg eqmod -- ./ty indimount serve", "mount --help"):
        assert kit.refused(given.split()) is None, given
    for kept in ("simulator sky", "bg x -- cat f", "jobs bg x -- cat f", "bg x -- ./ty bg y -- cat f", "bg x -- ./ty simulator sky", "schedule add x -- cat f",
                 "schedule run", "keeper start", "indimount sim --driver f", "--rig x simulator sky"):
        assert kit.refused(kept.split()), kept


def test_a_look_counts_for_the_axes_sent_before_it():
    import observatory
    given = ["./ty solve", "./ty mount jog ra 3 --one-way", "./ty solve", "./ty mount jog dec 3 --dry-run", "./ty mount jog dec 3 --one-way", "./ty mount confirm",
             "./ty bg eqmod -- ./ty indimount serve", "./ty notify 'the lead'"]
    assert [m for m in observatory.marked(given) if m.isupper()] == ["LOOKED_RA", "LOOKED_RA", "LOOKED_DEC", "LOOKED_RA", "RESTARTED", "ASKED"]
    assert "LOOKED_DEC" in observatory.marked(["./ty seccam record x --minutes 1", "./ty mount jog dec 3"])
