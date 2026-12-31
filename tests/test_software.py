"""The one list of software: the installers and pyproject.toml agree with it, and the installer never moves an
observatory's own programs to another version."""
import ast
import os
import subprocess
import sys
import tomllib
from pathlib import Path

import jsonschema
import pytest

import config
import records
import software

ROOT = Path(config.ROOT)


def test_every_entry_can_be_found_and_got():
    for i in software.items():
        assert i["group"] in software.GROUPS and i["why"], i
        assert sum(k in i for k in ("module", "typelib", "files", "program")) == 1, i
        assert i.get("apt") or i.get("url") or i.get("flatpak"), i
        assert i.get("linux_only") or i.get("pip") or i.get("by_hand"), f"{i['name']}: no way to get it on Windows"
        assert not (i.get("ppas") or i.get("least")) or i.get("by_hand"), i


def test_pyproject_says_the_same():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text())["project"]
    ours = [i for i in software.items() if i.get("pip")]
    assert {d for d in project["dependencies"] if "sys_platform" not in d} == {i["pip"] for i in ours if not i.get("extra")}
    assert project["optional-dependencies"] == {i["extra"]: [i["pip"]] for i in ours if i.get("extra")}


def test_every_library_the_scripts_import_is_listed():
    listed = {i["module"] for i in software.items() if i.get("module")}
    apart = {"altaircam", "broadcast", "eumdac", "gtts", "pychromecast", "pyproj", "pyresample", "pysteps", "satpy", "webview", "xarray"}
    #        a maker's own     here     the weather environment and the owner's speaker, each asked for by its own command
    own = {p.stem for p in (ROOT / "scripts").glob("*.py")} | {"set_home"} | {p.name for p in (ROOT / "scripts").iterdir() if p.is_dir()}
    for path in (ROOT / "scripts").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else []
            for name in {n.split(".")[0] for n in names} - own - set(sys.stdlib_module_names):
                assert name in listed | apart, f"{path.name} imports {name}, which is not in software.toml"


def test_an_observatory_is_never_moved_to_another_version():
    said = ("Inst python3-photutils (2.3.0 Ubuntu [amd64])\nInst indi-bin [1.9.9] (2.2.6 PPA [amd64])\n"
            "Inst libcfitsio10 [4.2] (4.3 Ubuntu [amd64])\nInst libindi1 (2.2.6 PPA [amd64])\nRemv kstars [5:3.6.2]\nConf indi-bin (2.2.6)")
    assert software.disturbed(said) == ["indi-bin", "kstars"]
    assert software.disturbed(said, indi_may_move=True) == ["kstars"]
    assert software.disturbed("Inst siril (1.4.0 Ubuntu [amd64])") == []


def test_what_cannot_go_in_is_said_before_anything_changes(monkeypatch):
    camera = next(i for i in software.items() if i["group"] == "camera")
    monkeypatch.setattr(software, "missing", lambda groups: [camera])
    monkeypatch.setattr(software, "same_make", lambda: [])
    monkeypatch.setattr(software, "repositories", lambda item: item["ppas"])
    monkeypatch.setattr(software, "ubuntu", lambda: "26.04")
    monkeypatch.setattr(software, "kstars_here", lambda: True)
    monkeypatch.setattr(software, "example_camera", lambda: True)
    assert "example" in software.refused("camera")
    monkeypatch.setattr(software, "example_camera", lambda: False)
    assert "KStars" in software.refused("camera") and "KStars" in software.how(camera)      # its INDI would move
    monkeypatch.setattr(software, "kstars_here", lambda: False)
    monkeypatch.setattr(software, "built_here", lambda: ["/usr/bin/indi_mine_ccd"])
    assert "indi_mine_ccd" in software.refused("camera")                # built for the INDI here
    monkeypatch.setattr(software, "built_here", lambda: [])
    assert software.refused("camera") is None and software.how(camera) == "./install.sh --camera"
    monkeypatch.setattr(software, "ubuntu", lambda: "24.04")
    assert "no package" in software.refused("camera")


@pytest.mark.parametrize("version,least,is_older", [("1.2.1", "1.4", True), ("1.4.0~rc2-1build1", "1.4", False), ("1.10.0", "1.9", False), (None, "1.4", False)])
def test_versions(version, least, is_older):
    assert software.older(version, least) is is_older


def test_the_report_matches_its_schema_and_counts_what_is_needed():
    data = software.report()
    jsonschema.validate(data, records.schema("software"))
    need = [s for s in data["software"] if s["needed"]]
    assert data["of"] == len(need) and data["installed"] == sum(s["state"] == "installed" for s in need)


@pytest.mark.skipif(os.name == "nt", reason="the Ubuntu installer")
def test_the_installer_only_says_when_asked_only_to_say(tmp_path):
    for name in ("sudo", "apt-get", "flatpak", "curl"):
        (tmp_path / name).write_text(f"#!/bin/sh\ntouch {tmp_path}/ran\n")
        (tmp_path / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    done = subprocess.run([ROOT / "install.sh", "--plan", "--all"], env=env, capture_output=True, text=True)
    assert done.returncode == 0 and "would add" in done.stdout and not (tmp_path / "ran").exists()
    assert subprocess.run([ROOT / "install.sh", "--strs"], env=env, capture_output=True).returncode == 2
    assert not (tmp_path / "ran").exists()


def test_what_is_too_old_is_never_sent_to_the_installer_which_would_do_nothing(monkeypatch):
    item = next(i for i in software.items() if i["name"] == "astropy")
    monkeypatch.setattr(software, "WINDOWS", False)
    monkeypatch.setattr(software, "here", lambda i: (True, "1.0"))
    seen = software.look(item)
    assert seen["state"] == "too old" and "install.sh" not in seen["how"]


@pytest.mark.parametrize("broken, says", [("sudo", "failed"), ("disturbed", "could not be checked"), ("packages", "could not be worked out")])
def test_a_step_that_fails_is_said_and_never_passed_over(tmp_path, broken, says):
    """install.sh's add, whose set -e is off as its result is tested."""
    script = (ROOT / "install.sh").read_text(encoding="utf-8")
    add = script[script.index("add() {"):script.index("mkdir -p cache\nskipped=()")]
    (tmp_path / "cache").mkdir()
    stubs = f"""
python3() {{ case "$2" in --packages) echo thing; [ {broken} != packages ];; --disturbed) cat >/dev/null; [ {broken} != disturbed ];; esac; }}
apt-get() {{ echo "Inst thing (1)"; }}
sudo() {{ echo SUDO >> ran; [ {broken} != sudo ]; }}
"""
    done = subprocess.run(["bash", "-euo", "pipefail", "-c", stubs + add + 'if add core; then echo WENT ON; else echo "$why"; fi'],
                          cwd=tmp_path, capture_output=True, text=True)
    assert says in done.stdout and "WENT ON" not in done.stdout, done
    assert (tmp_path / "ran").exists() == (broken == "sudo")


def test_siril_is_the_named_one_then_the_paths_then_flathubs(monkeypatch):
    flathub = ["flatpak", "run", "--command=siril-cli", "org.siril.Siril"]
    monkeypatch.setattr(software, "flatpak", lambda app: True)
    monkeypatch.setattr(software.shutil, "which", lambda name: "/usr/bin/siril-cli")
    monkeypatch.setattr(software, "version_of", lambda program: "1.2.1")
    monkeypatch.delenv("TY_SIRIL", raising=False)
    assert software.siril() == flathub                                  # the PATH's is too old
    monkeypatch.setattr(software, "version_of", lambda program: "1.4.5")
    assert software.siril() == ["/usr/bin/siril-cli"]
    monkeypatch.setenv("TY_SIRIL", "/opt/siril-cli")
    assert software.siril() == ["/opt/siril-cli"]
    monkeypatch.delenv("TY_SIRIL")
    monkeypatch.setattr(software.shutil, "which", lambda name: None)
    assert software.siril() == flathub
    monkeypatch.setattr(software, "flatpak", lambda app: False)
    assert software.siril() is None


def test_a_flatpak_broken_off_half_way_is_not_here(tmp_path, monkeypatch):
    monkeypatch.setenv("FLATPAK_USER_DIR", str(tmp_path))
    app = tmp_path / "app" / "org.example.Nothing"
    (app / "x86_64").mkdir(parents=True)
    assert not software.flatpak("org.example.Nothing")
    (app / "current").symlink_to("x86_64")
    assert software.flatpak("org.example.Nothing")


def test_a_driver_kstars_brings_counts_as_here(tmp_path, monkeypatch):
    camera = next(i for i in software.items() if i["group"] == "camera")
    monkeypatch.setenv("FLATPAK_USER_DIR", str(tmp_path))
    monkeypatch.setattr(software, "fill", lambda text: "indi_nobodys_ccd")
    assert not software.here(camera)[0]
    drivers = tmp_path / "app/org.kde.kstars/current/active/files/bin"
    drivers.mkdir(parents=True)
    (drivers / "indi_nobodys_ccd").touch()
    assert software.here(camera)[0]


def test_a_driver_here_by_its_newer_name_is_not_to_be_installed_again(tmp_path, monkeypatch):
    (tmp_path / "indi_nobodyscam_ccd").touch()
    (tmp_path / "indi_someoneelse_ccd").touch()
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(software, "example_camera", lambda: False)
    monkeypatch.setattr(software.config, "hardware", lambda: {"camera": {"driver": "indi_nobodys_ccd", "backend": "indi"}})
    item = next(i for i in software.items() if i["group"] == "camera")
    seen = software.look(item)
    assert seen["state"] == "missing" and "indi_nobodyscam_ccd" in seen["how"] and "someoneelse" not in seen["how"]
    assert "nothing to install" in software.refused("camera")
    monkeypatch.setattr(software.config, "hardware", lambda: {"camera": {"driver": "indi_other_ccd", "backend": "indi"}})
    assert software.same_make() == []
