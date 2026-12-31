#!/usr/bin/env python3
"""Build and test our own copy of KStars, where changes meant for KStars are
made (the polar alignment bolt guide). It is kept in ~/kstars-dev, apart from
the KStars that focuses the telescope, and built inside KDE's SDK, so nothing
of the system's (its INDI is older than KStars needs) is used or changed.

    ./ty bg kstars-build -- ./ty kstarsdev build    KStars and the tests of its alignment
    ./ty kstarsdev build testbolttuner              only what is named
    ./ty kstarsdev install                          put what is built where ./ty boltsim runs it
    ./ty kstarsdev test testbolttuner               run a test that is built
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import activity

HOME = Path(os.environ.get("KSTARS_DEV") or Path.home() / "kstars-dev")     # boltsim.py runs with another home
SOURCE, TMP = HOME / "kstars", HOME / "tmp"
APP = Path(os.environ.get("KSTARS_APP") or HOME / "app")     # a copy of it, to try a change beside the one in use
TREE = "build-testing"          # the only tree KStars's own notes let an agent build in
TARGETS = ["kstars", "testbolttuner", "testboltmounts", "testboltguide", "testpaccorrectionplanner", "test_polaralign"]
CORES = 5                       # of 8: the telescope's own work comes first
CONFIGURE = ["cmake", "-B", TREE, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Debug", "-DBUILD_WITH_QT6=ON", "-DBUILD_TESTING=ON",
             "-DCMAKE_PREFIX_PATH=/app", "-DCMAKE_INSTALL_PREFIX=/app",
             # Linking one of these programs takes over 2 GB: five at once stood still at the memory limit (27 December 2026).
             "-DCMAKE_JOB_POOLS=link=2", "-DCMAKE_JOB_POOL_LINK=link",
             # One tree serves every branch, and each has its own Options.h, which nearly every file includes.
             "-DCMAKE_CXX_COMPILER_LAUNCHER=ccache"]


def inside(*argv):
    """The command that runs `argv` in the SDK, among the libraries built for it. It ends with whatever started it: on 27 December
    2026 builds that had been stopped left their compilers running, 20 at once, and the laptop ran out of memory."""
    return ["flatpak", "build", "--die-with-parent", f"--filesystem={HOME}", f"--env=TMPDIR={TMP}",
            f"--env=CCACHE_DIR={HOME / 'ccache'}", "--env=CCACHE_MAXSIZE=3G", "--env=LD_LIBRARY_PATH=/app/lib",
            "--env=PKG_CONFIG_PATH=/app/lib/pkgconfig:/app/share/pkgconfig", str(APP), *argv]


def run(argv, seen):
    # In the slice that ~/.config/systemd/user/kstarsdev.slice holds to 11 GB, with whatever else is built there.
    held = ["systemd-run", "--user", "--scope", "--quiet", "--collect", "--slice=kstarsdev.slice",
            "env", "DBUS_SESSION_BUS_ADDRESS=disabled:"]     # with a session bus flatpak moves itself out of the slice
    going = subprocess.Popen([*held, *inside(*argv)], cwd=SOURCE, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    for line in going.stdout:
        print(line, end="")
        seen(line)
    if going.wait():
        sys.exit(f"{argv[0]} failed with exit code {going.returncode}")


def git(*argv):
    return subprocess.run(["git", *argv], cwd=SOURCE, capture_output=True, text=True).stdout.strip()


def code():
    """The commit and every change to it, to see that neither moves during a build."""
    return git("rev-parse", "HEAD"), git("diff", "HEAD")


def unfinished():
    """There from a build's start until it has succeeded."""
    return TMP / f"unfinished-{SOURCE.name}"


def build(targets, without=()):
    TMP.mkdir(exist_ok=True)
    with activity.job("kstars-build", steps=["configuring", "compiling"]) as job, open(TMP / "build.lock", "w") as alone:
        # One build at a time, whoever asks: CORES is what the laptop has the memory for.
        import fcntl        # not on Windows, where nothing gets this far
        fcntl.flock(alone, fcntl.LOCK_EX)
        warnings, before = [], code()
        unfinished().touch()

        def seen(line):
            if at := re.match(r"\[(\d+)/(\d+)\]", line):
                job.reading(f"{at[1]} of {at[2]}")
            if "bolttuner" in line and "warning:" in line:
                warnings.append(line)
        job.step(1)
        # Once only: each configuring stamps a new time into KStars's version.h, and 170 files
        # are compiled again for it (25 December 2026). Ninja does it itself when a CMakeLists changes.
        if not (SOURCE / TREE / "build.ninja").exists() or "COMPILER_LAUNCHER" not in (SOURCE / TREE / "CMakeCache.txt").read_text():
            # The one that lacks a library is only to see that it builds and passes: no debug data, a tree of 14 GB otherwise.
            lacking = [f"-DCMAKE_DISABLE_FIND_PACKAGE_{name}=ON" for name in without]
            run([*CONFIGURE, *lacking, *(["-DCMAKE_CXX_FLAGS_DEBUG=-O0"] if without else [])], seen)
        # A test program is 0.6 GB: those this build is not asked for go, or the disk fills (28 December 2026: 3.5 GB left, the kit outside).
        for old in (SOURCE / TREE / "Tests").rglob("test*"):
            if old.is_file() and os.access(old, os.X_OK) and not old.suffix and old.name not in targets:
                old.unlink()
        if (free := shutil.disk_usage(SOURCE).free / 1e9) < 5:
            sys.exit(f"{free:.1f} GB of disk left, and a build needs 5: nothing is built")
        job.step(2, " ".join(targets))
        # KStars's own tests of its windows take 1.5 GB a file to compile: five at once with two links went over
        # the build's memory and it stood still (28 December 2026). So they come last, two at a time.
        heavy = [name for name in targets if name.startswith("test_ekos_")]
        if light := [name for name in targets if name not in heavy]:
            run(["ninja", "-C", TREE, f"-j{CORES}", *light], seen)
        if heavy:
            run(["ninja", "-C", TREE, "-j2", *heavy], seen)
        # 28 December 2026: files put back as a build began left one object of the old code in it, and a test crashed.
        if code() != before:
            sys.exit("The code changed while it was being built: part of it may be the old code. Build it again.")
        unfinished().unlink()
        job.result(f"built {', '.join(targets)}" + (f"; {len(warnings)} warnings in our files" if warnings else ""))


def install():
    """What is built into APP, with the commit it was built from beside it, as a test has to say what it tested."""
    # 28 December 2026: after a build that failed, the KStars of the branch before it was installed under this one's name.
    if unfinished().exists():
        sys.exit("The last build did not finish, so what is there may be another branch's: nothing is installed.")
    done = subprocess.run(inside("cmake", "--install", TREE), cwd=SOURCE, stdout=subprocess.DEVNULL).returncode
    if not done:
        (APP / "installed.json").write_text(json.dumps({"commit": git("rev-parse", "HEAD"), "branch": git("branch", "--show-current"),
                                                        "changed": bool(git("status", "--porcelain", "-uno"))}))
    return done


def installed():
    """The branch and commit in APP, or None for one put there before 27 December 2026."""
    path = APP / "installed.json"
    return json.loads(path.read_text()) if path.exists() else None


def test(name):
    found = sorted((SOURCE / TREE / "Tests").rglob(name))
    if not found:
        sys.exit(f"{name} is not built: ./ty kstarsdev build {name}")
    return subprocess.run(inside("env", "QT_QPA_PLATFORM=offscreen", str(found[0])), cwd=found[0].parent, timeout=600).returncode     # beside its sample files


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["build", "install", "test"])
    parser.add_argument("names", nargs="*")
    parser.add_argument("--without", action="append", default=[], metavar="PACKAGE",
                        help="as on a computer that lacks this optional library (Qt6TextToSpeech): needs a --source of its own")
    parser.add_argument("--source", type=Path, help="another checkout of KStars under ~/kstars-dev, built in a tree of its own")
    args = parser.parse_args()
    global SOURCE
    if args.without and not args.source:
        parser.error("--without needs --source: the usual tree is built with everything")
    SOURCE = args.source.resolve() if args.source else SOURCE
    if not SOURCE.exists():
        sys.exit(f"no copy of KStars in {SOURCE}")
    if args.command == "build":
        build(args.names or TARGETS, args.without)
    elif args.command == "install":
        sys.exit(install())
    elif not args.names:
        parser.error("name the test to run")
    else:
        sys.exit(max(test(name) for name in args.names))


if __name__ == "__main__":
    main()
