#!/usr/bin/env python3
"""The software TelescopeYoke uses: what is here, what is missing, and how to get it.

    ./ty software                       everything, by what it is for
    ./ty software --json
    ./ty software --plan stars guiding  what ./install.sh --stars --guiding would do; installs nothing

The list is software.toml. Reads only: ./install.sh does the installing, and
asks here what is missing. Runs before it, with Python alone.
"""
import argparse
import glob
import importlib.metadata
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import config
import interface

LIST = Path(__file__).with_name("software.toml")
GROUPS = {"core": "Python libraries", "window": "The application's window", "telescope": "Using a telescope",
          "stars": "Plate solving's stars", "camera": "Your camera", "guiding": "Guiding", "pictures": "Finished pictures",
          "ekos": "KStars and Ekos"}
ALWAYS = ("core", "window", "telescope")          # what ./install.sh takes without being asked
NEEDED = (*ALWAYS, "stars", "camera")             # for a night's imaging; the rest is for those who want it
# What an observatory already working here runs on: never moved to another version by our installer.
OBSERVATORY = re.compile(r"(lib)?(indi|kstars|stellarsolver|phd2|siril|astap)")
WINDOWS = sys.platform == "win32"


def items():
    return tomllib.loads(LIST.read_text(encoding="utf-8"))["software"]


def modules():
    """The Python libraries the installer brings, by the name they are imported by."""
    return {i["module"]: i["pip"] for i in items() if i.get("pip")}


def numbers(version):
    return [int(n) for n in re.findall(r"\d+", version)[:3]]


def older(version, least):
    return bool(version and least) and numbers(version) < numbers(least)


def fill(text):
    """{solver}, {database} and {driver} from the settings."""
    solver = config.solver()
    return text.format(solver=solver["program"], database=solver["database"], driver=config.hardware()["camera"]["driver"])


def in_kstars(program):
    """Whether Flathub's KStars here brings this INDI driver: its own INDI server runs it, from an Ekos profile."""
    homes = (os.environ.get("FLATPAK_USER_DIR") or Path.home() / ".local/share/flatpak", "/var/lib/flatpak")
    return any((Path(h) / "app/org.kde.kstars/current/active/files/bin" / program).exists() for h in homes)


def same_make():
    """The drivers here for the same make of camera under another name: INDI's Altair one was indi_altair_ccd and is now
    indi_altaircam_ccd (31 December 2026: an owner with the new one was told to install what they had)."""
    named = config.hardware()["camera"]["driver"]
    make = re.fullmatch(r"indi_([a-z0-9]+?)(?:cam)?_ccd", Path(named).name)
    folders = [f for f in os.environ.get("PATH", "").split(os.pathsep) if f]
    return sorted({Path(p).name for f in folders for p in glob.glob(f"{glob.escape(f)}/indi_{make[1]}*_ccd")} - {named}) if make else []


def flatpak(app):
    homes = (os.environ.get("FLATPAK_USER_DIR") or Path.home() / ".local/share/flatpak", "/var/lib/flatpak")
    # "current" is linked last: an install broken off leaves the app's folder without it.
    return any((Path(h) / "app" / app / "current").exists() for h in homes)


def siril():
    """The words that start Siril without its window: TY_SIRIL's, the one on the PATH, or Flathub's. None without one."""
    named = os.environ.get("TY_SIRIL") or shutil.which("siril-cli")
    item = next(i for i in items() if i["name"] == "Siril")
    if flatpak(item["flatpak"]) and not os.environ.get("TY_SIRIL") and (not named or older(version_of(named), item["least"])):
        return ["flatpak", "run", "--command=siril-cli", item["flatpak"]]
    return [named] if named else None


def version_of(program):
    try:
        said = subprocess.run([program, "--version"], capture_output=True, text=True, timeout=10).stdout
        return (re.search(r"\d+\.\d+(\.\d+)?", said) or [None])[0]
    except (OSError, subprocess.TimeoutExpired):
        return None


def here(item):
    """(is it here, its version where that is quick to know)."""
    if item.get("module"):
        if importlib.util.find_spec(item["module"]) is None:
            return False, None
        try:
            return True, importlib.metadata.version(re.split("[>=]", item.get("pip", item["module"]))[0])
        except importlib.metadata.PackageNotFoundError:
            return True, None
    if item.get("typelib"):
        return bool(glob.glob(f"/usr/lib/*/girepository-1.0/{item['typelib']}.typelib")
                    + glob.glob(f"/usr/lib*/girepository-1.0/{item['typelib']}.typelib")), None
    if item.get("files"):
        return bool(glob.glob(fill(item["files"]))), None
    if item.get("flatpak") and flatpak(item["flatpak"]):
        return True, None
    program = shutil.which(fill(item["program"]))
    if WINDOWS and item["name"] == "PHD2" and not program:
        import phd2
        program = phd2.windows_program()
    if item["group"] == "camera" and not program and in_kstars(fill(item["program"])):
        return True, None
    if item["name"] == "Siril" and not program:
        program = shutil.which(os.environ.get("TY_SIRIL") or "")
    return bool(program), version_of(program) if program and item.get("least") else None


def wanted(item):
    """False for the INDI camera driver when the camera is not read through INDI."""
    return not (WINDOWS and item.get("linux_only")) and (
        item["group"] != "camera" or config.hardware()["camera"]["backend"] in ("indi", "ekos"))


def how(item, state="missing"):
    """The way to get it on this system, in words."""
    if item["group"] == "camera" and (named := same_make()):
        return f"nothing to install: the driver here is called {' or '.join(named)}. Put that name as driver under [camera] in config.toml"
    if state == "too old" and not WINDOWS and item.get("apt"):
        # The installer never moves what is here to another version.
        return f"update {item['apt']} with the system's own updates; if there is nothing newer, " + (
            item.get("by_hand") or "this system is older than any TelescopeYoke has been tried on")
    if item["group"] in ALWAYS and not WINDOWS and glob.glob("/var/lib/apt/lists/*_Packages*") and not packaged(item):
        return item.get("by_hand") or f"this system's sources have no {item.get('apt')} (on Ubuntu, turn on \"universe\")"
    if item["group"] in ALWAYS:
        return (r".\install.ps1" if item.get("pip") else item.get("by_hand")) if WINDOWS else "./install.sh"
    if WINDOWS or (item.get("since") and (not ubuntu() or older(ubuntu(), item["since"]))):
        return item.get("by_hand")
    if not WINDOWS and (why := moves_indi(item)):        # never the installer's command for what it would turn down
        return why
    return f"./install.sh --{item['group']}"


def look(item):
    found, version = here(item)
    least = item.get("least") or "".join(item.get("pip", "").split(">=")[1:])
    state = "missing" if not found else "too old" if older(version, least) else "installed"
    return {"name": item["name"], "group": item["group"], "why": item["why"], "state": state, "version": version,
            "tried": item.get("tried"), "needed": item["group"] in NEEDED, "how": None if state == "installed" else how(item, state),
            "administrator": bool(not WINDOWS and (item.get("apt") or item.get("url"))) if state != "installed" else None}


def example_camera():
    """Whether the camera in the settings is still the example's: its driver is then no one's need."""
    import onboard
    return onboard.camera() == onboard.camera(config.example()) and "camera" not in onboard.kept().get("confirmed", {})


def report():
    seen = [look(i) for i in items() if wanted(i)]
    if example_camera():
        for s in seen:
            if s["group"] == "camera" and s["state"] != "installed":
                s.update(state="not known", how="put your camera in the settings first", administrator=None)
    need = [s for s in seen if s["needed"]]
    lacking = [s for s in need if s["state"] in ("missing", "too old")]
    asked = [f"--{g}" for g in GROUPS if g not in ALWAYS and any(s["group"] == g and (s["how"] or "").startswith("./install.sh") for s in lacking)]
    ours = any((s["how"] or "").startswith("./install.sh") for s in lacking)
    command = (r".\install.ps1" if any("install.ps1" in (s["how"] or "") for s in lacking) else None) if WINDOWS else \
        " ".join(["./install.sh", *asked]) if ours else None
    return {"software": seen, "installed": sum(s["state"] == "installed" for s in need), "of": len(need), "command": command,
            "groups": GROUPS}


# --- for install.sh ---------------------------------------------------------------

def packaged(item):
    """Whether this system's packages have it."""
    if not item.get("apt") or not shutil.which("apt-cache"):
        return False
    said = subprocess.run(["apt-cache", "policy", item["apt"]], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout
    candidate = re.search(r"Candidate: (?:\d+:)?(\S+)", said)
    return bool(candidate) and candidate[1] != "(none)"


def missing(groups):
    """What is not here; and what is here too old, where a newer one can go in beside it (Flathub's)."""
    def lacks(item):
        found, version = here(item)
        return not found or bool(item.get("flatpak") and older(version, item.get("least")))
    return [i for i in items() if i["group"] in groups and wanted(i) and lacks(i)]


def ubuntu():
    """This Ubuntu's release ("26.04"), or None on anything else."""
    try:
        said = dict(line.rstrip().split("=", 1) for line in open("/etc/os-release", encoding="utf-8") if "=" in line)
    except OSError:
        return None
    return said.get("VERSION_ID", "").strip('"') if said.get("ID") == "ubuntu" else None


def repositories(item):
    """The makers' repositories it needs that this system does not have yet."""
    here_now = "".join(Path(p).read_text(errors="replace") for p in glob.glob("/etc/apt/sources.list.d/*"))
    return [p for p in item.get("ppas", []) if p.removeprefix("ppa:") not in here_now]


def kstars_here():
    import existing
    return bool(shutil.which("kstars") or flatpak("org.kde.kstars") or existing.kstars())


def built_here():
    """INDI drivers here that no package brought: built against the INDI here, they may not run on another."""
    drivers = glob.glob("/usr/bin/indi_*") + glob.glob("/usr/local/bin/indi_*")
    if not drivers:
        return []
    owned = subprocess.run(["dpkg", "-S", *drivers], capture_output=True, text=True, env={**os.environ, "LC_ALL": "C"}).stdout
    return [d for d in drivers if f": {d}\n" not in owned]


def indi_depended_on():
    """What here needs the INDI it has, in words, or None: INDI's own repository would move it."""
    if kstars_here():
        return "the KStars here uses"
    own = built_here()
    return f"{Path(own[0]).name}, built on this computer, was made for" if own else None


def moves_indi(item):
    """Why the installer leaves this out here, or None: its repository would move an INDI that something here needs."""
    if "ppa:mutlaqja/ppa" in repositories(item) and (needs := indi_depended_on()):
        return (f"it needs INDI's own repository, which could move the INDI that {needs} to another version. "
                "Get it the way that INDI was installed.")
    return None


def refused(group):
    """Why a group cannot be put in here, or None. Known before anything is changed, a repository included."""
    for item in missing([group]):
        if item.get("since") and (not ubuntu() or older(ubuntu(), item["since"])):
            return f"{item['name']}: {item['by_hand']}"
        if group == "camera" and example_camera():
            return "Camera driver: the camera in the settings is still the example's. Put yours in config.toml first."
        if group == "camera" and same_make():
            return f"{item['name']}: {how(item)}."
        if why := moves_indi(item):
            return f"{item['name']}: {why}"
    return None


def disturbed(simulated, indi_may_move=False):
    """The observatory programs apt says it would change or remove ("Inst indi-bin [1.9.9] (2.2 ...)", "Remv ...").
    INDI may move only where nothing here depends on the one there is, for a driver or PHD2 that needs the newer."""
    changed = {a or b for a, b in re.findall(r"^(?:Inst (\S+) \[|Remv (\S+))", simulated, re.M)
               if b or OBSERVATORY.match(a)}
    return sorted(c for c in changed if not (indi_may_move and re.match(r"(lib)?indi", c)))


def plan(groups):
    print(f"./install.sh {' '.join('--' + g for g in groups if g not in ALWAYS)}".rstrip() + " would add:")
    lacking = missing(groups)
    for i in lacking:
        if refused(i["group"]):
            continue
        source = " and ".join(i.get("ppas", [])) or i.get("url") or (f"Flathub's {i['flatpak']}, for this user" if i.get("flatpak") else f"{i['apt']}, from the system's packages")
        print(f"  {i['name']}: {source}{'' if i.get('flatpak') else ' (administrator)'}")
    if not lacking:
        print("  nothing: it is all here")
    for why in filter(None, map(refused, groups)):
        print(f"  but not {why}")


def show(data):
    marks = {"installed": "✓", "missing": "✗", "too old": "✗", "not known": "?"}
    for group, title in GROUPS.items():
        mine = [s for s in data["software"] if s["group"] == group]
        if not mine:
            continue
        print(title + ("" if group in NEEDED else " (if you want it)"))
        short = [s for s in mine if s["state"] != "installed"] if group in ("core", "window") else mine
        if len(short) < len(mine):
            print(f"  ✓ {len(mine) - len(short)} of {len(mine)} installed")
        for s in short:
            print(f"  {marks[s['state']]} {s['name']}{' ' + s['version'] if s['version'] else ''}: {s['why']}"
                  + (f"\n      {s['state']}: {s['how']}" if s["how"] else ""))
    print(f"\n{data['installed']} of the {data['of']} a night's imaging needs are installed."
          + (f" For the rest:  {data['command']}" if data["command"] else ""))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true", help="answer in JSON (see schemas/)")
    choices = [g for g in GROUPS]
    ap.add_argument("--plan", nargs="*", choices=choices, metavar="GROUP", help="what ./install.sh with these would do; installs nothing")
    for name, what in (("missing", "the names of what is missing"), ("packages", "the system packages to install"),
                       ("ppas", "the makers' repositories they come from")):
        ap.add_argument(f"--{name}", nargs="+", choices=choices, metavar="GROUP", help=f"for install.sh: {what}")
    ap.add_argument("--refused", choices=choices, metavar="GROUP", help="for install.sh: why this cannot be put in here")
    ap.add_argument("--disturbed", action="store_true", help="for install.sh: reads apt's simulation, names the observatory programs it would change")
    args = ap.parse_args()
    if args.plan is not None:
        plan([*ALWAYS, *args.plan])
    elif args.missing:
        print("\n".join(i["name"] for i in missing(args.missing)))
    elif args.ppas:
        print("\n".join(sorted({p for i in missing(args.ppas) for p in repositories(i)})))
    elif args.packages:
        for i in missing(args.packages):
            if packaged(i):
                print(i["apt"])
            else:
                print(f"{i['name']}: {i.get('by_hand') or 'this system has no package ' + i.get('apt', '')}", file=sys.stderr)
    elif args.refused:
        print(refused(args.refused) or "")
    elif args.disturbed:
        print(" ".join(disturbed(sys.stdin.read(), indi_may_move=not indi_depended_on())))
    elif args.json:
        sys.exit(interface.emit(interface.run("software", report)))
    else:
        show(report())


if __name__ == "__main__":
    main()
