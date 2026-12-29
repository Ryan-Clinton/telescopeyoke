"""The bug hunt's lab (it holds, and its check notices each safeguard taken out), its ledger, and the hook on its shell.
The lab's box cannot be made inside the tests' seal: TY_TESTS_UNSEALED=1 runs its tests too."""
import shutil
import sys
from pathlib import Path

import pytest

import bughunt
import conftest

HOOKS = str(Path(__file__).resolve().parent.parent / ".claude" / "hooks")
sys.path.insert(0, HOOKS)
import guard  # noqa: E402

sys.path.remove(HOOKS)

boxed = pytest.mark.skipif(conftest.SEALED or sys.platform != "linux" or not shutil.which("bwrap") or not shutil.which("systemd-run"),
                           reason="needs bubblewrap, systemd and TY_TESTS_UNSEALED=1")


@boxed
def test_the_lab_holds():
    assert bughunt.check() == []


@boxed
@pytest.mark.parametrize("out, instead, noticed", [
    (["--unshare-all"], ["--unshare-pid"], "network services"),
    (["--clearenv"], [], "the environment"),
    (["--dev", "/dev"], ["--dev-bind", "/dev", "/dev"], "devices"),
    (["--proc", "/proc"], ["--ro-bind", "/sys", "/sys", "--proc", "/proc"], "/sys/bus/usb"),
    (["--new-session"], ["--ro-bind", str(Path.home()), str(Path.home())], str(Path.home())),
])
def test_a_missing_safeguard_is_noticed(monkeypatch, out, instead, noticed):
    monkeypatch.setattr(bughunt, "SEAL", [instead if part == out else part for part in bughunt.SEAL])
    assert any(noticed in f for f in bughunt.check(say=lambda _: None, limits=False))


@boxed
def test_no_run_when_it_does_not_hold(monkeypatch):
    monkeypatch.setattr(bughunt, "check", lambda **_: ["reached x"])
    monkeypatch.setattr(bughunt, "_stamp", lambda: "never kept")
    with pytest.raises(bughunt.Refused):
        bughunt.sealed()


@boxed
def test_results_come_out_and_go_into_the_next(tmp_path):
    (tmp_path / "s").write_text("cat /src/s > out/copy; echo $LAB_SEED; exit 3")
    got = bughunt.run_box(tmp_path, tmp_path / "s", seed=7, out_tar=tmp_path / "out.tar", memory=2 ** 28, disk=2 ** 24)
    assert (got["exit"], got["output"].strip(), got["ended"]) == (3, "7", "finished")
    (tmp_path / "s2").write_text("cat out/copy")
    got = bughunt.run_box(tmp_path, tmp_path / "s2", came_from=tmp_path / "out.tar", memory=2 ** 28, disk=2 ** 24)
    assert "LAB_SEED" in got["output"]


@boxed
def test_a_run_gives_way_to_the_telescope(tmp_path):
    (tmp_path / "s").write_text("(sleep 20; echo LATE) & echo began; wait")
    asked = iter([None, "a step has begun"])
    got = bughunt.run_box(tmp_path, tmp_path / "s", memory=2 ** 28, disk=2 ** 24, needed=lambda: next(asked))
    assert got["ended"] == "gave way to the telescope: a step has begun"
    assert got["seconds"] < 5 and got["output"] == "began\n"


@pytest.fixture
def books(tmp_path, monkeypatch):
    monkeypatch.setattr(bughunt, "LEDGER", tmp_path / "a" / "ledger.jsonl")
    monkeypatch.setattr(bughunt, "PRIVATE", tmp_path / "b" / "ledger.jsonl")
    monkeypatch.setattr(bughunt, "RUNS", tmp_path / "runs")
    tree = tmp_path / "tree"
    tree.mkdir()
    (tree / "driver.cpp").write_text("one")
    (tree / "base.h").write_text("base")
    return tree


def entry(**more):
    return {"title": "t", "project": "p", "commit": "abc", "status": "supported", "why": "w", "files": ["driver.cpp", "base.h"], **more}


def test_everything_is_kept_and_nothing_overwritten(books):
    bughunt.note([entry(), entry(status="rejected", title="given up")], books)
    bughunt.mark("B1", "disagrees", "checker", why="the caller holds the lock")
    got = bughunt.findings(bughunt.LEDGER)
    assert [s["status"] for s in got["B1"]["said"]] == ["supported", "disagrees"] and got["B2"]["title"] == "given up"
    assert bughunt.note([entry()], books)[0]["id"] == "B3"


def test_who_may_say_what(books):
    bughunt.note([entry()], books)
    for ident, status, by, more in [("B1", "accepted", "checker", {"why": "x"}), ("B1", "reproduced", "lab", {}),
                                    ("B1", "reproduced", "lab", {"run": "none", "on": "simulator"}), ("B1", "shown", "kit", {"run": "none"}), ("B1", "pursue", "owner", {"why": "x"}),
                                    ("B9", "agrees", "checker", {"why": "x"}), ("B1", "agrees", "checker", {})]:
        with pytest.raises(bughunt.Refused):
            bughunt.mark(ident, status, by, **more)


def test_what_a_run_stood_on_is_said(books):
    bughunt.note([entry()], books)
    (bughunt.RUNS / "r").mkdir(parents=True)
    (bughunt.RUNS / "r" / "record.json").write_text("{}")
    with pytest.raises(bughunt.Refused):
        bughunt.mark("B1", "reproduced", "lab", run="r")
    assert bughunt.mark("B1", "reproduced", "lab", run="r", on="simulator")["on"] == "simulator"
    assert bughunt.mark("B1", "shown", "kit", why="x", run="docs/validation.md")["by"] == "kit"


def test_a_way_to_show_it_hides_no_finding_and_changes_no_verdict(books):
    bughunt.note([entry(), entry(title="not ours")], books)
    plan = {"can": "yes", "sky": "indoors", "before": "our kit", "kit": "k", "verify": "v", "film": "f"}
    bughunt.demo("B1", plan)
    bughunt.demo("B1", {**plan, "can": "no"})
    got = bughunt.findings(bughunt.LEDGER)
    assert got["B1"]["demo"]["can"] == "no" and [s["status"] for s in got["B1"]["said"]] == ["supported"]
    assert "B2" in got and len(bughunt.lines(bughunt.LEDGER)) == 4
    for bad in ({**plan, "can": "maybe"}, {**plan, "verify": ""}):
        with pytest.raises(bughunt.Refused):
            bughunt.demo("B1", bad)


def test_a_changed_base_class_reopens_even_a_rejected_one(books):
    bughunt.note([entry(status="rejected"), entry(files=["driver.cpp"])], books)
    assert bughunt.stale("p", books) == []
    (books / "base.h").write_text("changed")
    assert bughunt.stale("p", books) == [("B1", ["base.h"])]
    assert bughunt.stale("p", books) == []          # said once
    assert bughunt.stale("another", books) == []


def test_security_stays_out_of_the_shared_ledger(books):
    with pytest.raises(bughunt.Refused):
        bughunt.note([entry(security=True)], books)
    assert bughunt.note([entry(security=True)], books, private=True)[0]["id"] == "S1"
    assert not bughunt.LEDGER.exists()


RUN = "./ty bughunt lab cache/upstream-hunt/zwo --why \"does the ramp end?\" --minutes 3 <<'END'\n{}\nEND"


def shell(rule, command, **more):
    return guard.check(rule, {"tool_name": "Bash", "agent_id": "a", "cwd": str(guard.PROJECT),
                              "tool_input": {"command": command, **more}})


@pytest.mark.parametrize("script", ["g++ x.cpp && ./a.out", "x=$(ls /src); ./ty mount home"])
def test_a_lab_run_goes_through(script):
    assert shell("lab-only", RUN.format(script)) is None
    assert shell("no-motion", RUN.format(script)) is None


@pytest.mark.parametrize("command", [
    "ls", "./ty mount home", RUN.format("true") + "\nls ~", RUN.format("true\nEND\nls ~"),
    RUN.format("true").replace("'END'", "END"), RUN.format("true").replace("zwo", "../../x"),
    RUN.format("true").replace("does", "$(id)"), RUN.format("true").replace("'END'\n", "'END' ; id\n"),
    "id; " + RUN.format("true"), "./ty bughunt note x < y", RUN.format("true").replace("--minutes 3", "> ../x")])
def test_nothing_else_does(command):
    assert shell("lab-only", command)
    if "mount home" in command:
        assert shell("no-motion", command)


FIND = "./ty bughunt find cache/upstream-hunt/zwo {}"


@pytest.mark.parametrize("rest", ["'SetTemp *[(]'", "--names 'cpp$'", "'$(id); ls ~'"])
def test_a_search_goes_through(rest):
    assert shell("lab-only", FIND.format(rest)) is None


@pytest.mark.parametrize("command", [
    FIND.format('"$(id)"'), FIND.format("'a' ; id"), FIND.format("'a'\nid"), FIND.format("'a''b' ~/x"), FIND.format("'a' > x"),
    FIND.format("'a'").replace("zwo", "../.."), FIND.format("--files 'a'")])
def test_no_other_search_does(command):
    assert shell("lab-only", command)


def test_find_reads_only_the_hunts_folder(tmp_path, monkeypatch):
    monkeypatch.setattr(bughunt, "HUNT", tmp_path / "hunt")
    tree = tmp_path / "hunt" / "x"
    tree.mkdir(parents=True)
    (tree / "a.cpp").write_text("Park();\n-e me\n")
    (tmp_path / "secret.txt").write_text("Park();")
    (tree / "link.txt").symlink_to(tmp_path / "secret.txt")
    assert bughunt.find(tree, "Park") == (["./a.cpp:1:Park();"], 1)
    assert bughunt.find(tree, "-e me")[1] == 1 and bughunt.find(tree, "none") == ([], 0)
    assert bughunt.find(tree, "cpp$", names=True) == (["./a.cpp"], 1)
    with pytest.raises(bughunt.Refused):
        bughunt.find(tmp_path, "Park")


def test_not_in_the_background():
    assert shell("lab-only", RUN.format("true"), run_in_background=True)
