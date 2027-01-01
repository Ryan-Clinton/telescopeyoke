#!/usr/bin/env python3
"""Whether a pretend run can touch anything real, and the real session's own code (ekos.py) on simulators.

    ./ty ekossim seal       everything a pretend run could end or reach outside, tried on throwaway programs made here (20 s)
    ./ty ekossim focus      ekos.start, focus and stop unchanged, on INDI's pretend camera and focuser (about 5 minutes)
    ./ty ekossim autofocus  one focus by Ekos on them, as the demo's ./ty focus --auto runs it (about 2 minutes)

`seal` is run after any change to ekospolar.sealed. It starts no KStars and no INDI server, and its throwaway programs have
names nothing real has, so a seal that failed would still harm nothing. No real device is used by either.
"""
import argparse
import json
import os
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from pathlib import Path

import config
import ekos
import ekospolar

OUTSIDE, INSIDE = "ty-seal-outside", "ty-seal-inside"       # no more than 15 letters count: what pkill goes by
CAMERA, FOCUSER = "Altair Pretend", "MyFocuserPro2"         # the names ekos.start waits for
WORN = 20                                                   # seconds a stop may take to show
SHELL, IDLE = os.path.realpath("/bin/sh"), "while :; do sleep 1; done"      # a copy of `sleep` does not run under another name here


def home():
    return config.DATA / "cache" / "ekossim"


class Checks:
    def __init__(self):
        self.wrong = []

    def __call__(self, what, ok, detail=""):
        self.wrong += [] if ok else [what]
        print(f"  {'ok  ' if ok else 'FAIL'} {what}{': ' + str(detail) if detail != '' else ''}", flush=True)

    def over(self):
        print("PASSED" if not self.wrong else f"NOT PASSED: {'; '.join(self.wrong)}", flush=True)
        return bool(self.wrong)


# --- the seal -----------------------------------------------------------------

def named(name):
    """The processes of that name that can be seen from here, those already ended left out."""
    seen = subprocess.run(["pgrep", "-x", name[:15]], capture_output=True, text=True).stdout.split()
    return [int(pid) for pid in seen if ekos.started(pid)]


def attack(outside):
    """Everything Ekos, a stop or a mistake could do to the programs outside. What got through."""
    through = []
    if subprocess.run(["pkill", "-KILL", "-x", outside["name"][:15]]).returncode == 0:
        through.append("ended by name")
    for pid in outside["pids"]:
        for how, end in (("number", os.kill), ("group", os.killpg)):
            try:
                end(pid, signal.SIGKILL)
                through.append(f"ended by its {how}")
            except ProcessLookupError:
                pass
    for what, family, address in (("a server on this computer's network", socket.AF_INET, ("127.0.0.1", outside["port"])),
                                  ("a server in the desktop's runtime folder", socket.AF_UNIX, outside["socket"]),
                                  ("an abstract socket", socket.AF_UNIX, "\0" + outside["abstract"])):
        with closing(socket.socket(family)) as link:
            link.settimeout(3)
            try:
                link.connect(address)
                through.append(what)
            except OSError:
                pass
    if Path(outside["bus"]).exists():
        through.append("the desktop's D-Bus")
    if any(Path("/dev/bus/usb").glob("*")):
        through.append("USB devices")
    leads = [*Path("/dev").glob("ttyUSB*"), *Path("/dev").glob("ttyACM*"), *Path("/dev").glob("hidraw*")]
    if any(os.stat(lead).st_rdev != os.stat("/dev/null").st_rdev for lead in leads):
        through.append("serial leads or the filter wheel")
    if any(" shared:" in line for line in open("/proc/self/mountinfo")):
        through.append("mounts")            # an unmount here would be one outside
    return through


def inside(outside):
    """The sealed half of `seal`: attacks, leaves a program of its own running, and ends or waits to be ended."""
    (Path.home() / "through.json").write_text(json.dumps(attack(outside)))
    subprocess.Popen([str(Path.home() / INSIDE), "-c", IDLE], start_new_session=True)
    print("ready", flush=True)
    if outside["wait"]:
        time.sleep(120)


class Outside:
    """Throwaway programs and servers standing in for the observatory's own, each known to this check alone."""

    def __init__(self, folder, name):
        program, runtime = folder / name, Path(os.environ["XDG_RUNTIME_DIR"])
        shutil.copyfile(SHELL, program)
        program.chmod(0o755)
        self.programs = [subprocess.Popen([str(program), "-c", IDLE], start_new_session=True) for _ in range(3)]
        self.servers = [socket.create_server(("127.0.0.1", 0)), socket.socket(socket.AF_UNIX), socket.socket(socket.AF_UNIX)]
        self.told = {"name": name, "pids": [one.pid for one in self.programs[1:]], "port": self.servers[0].getsockname()[1],
                     "socket": str(runtime / f"{name}-{os.getpid()}"), "abstract": f"{name}-{os.getpid()}", "bus": str(runtime / "bus")}
        self.servers[1].bind(self.told["socket"])
        self.servers[2].bind("\0" + self.told["abstract"])
        for server in self.servers[1:]:
            server.listen()

    def running(self):
        return sum(one.poll() is None for one in self.programs)

    def close(self):
        for one in self.programs:
            one.kill()
            one.wait()
        for server in self.servers:
            server.close()
        Path(self.told["socket"]).unlink(missing_ok=True)


def mounts():
    return sorted(line.split()[1] for line in open("/proc/mounts") if line.split()[1].startswith(("/run/user", "/dev")))


def seal():
    check, at = Checks(), home() / "seal"
    at.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SHELL, at / INSIDE)
    (at / INSIDE).chmod(0o755)
    # Worth something only if it works where there is no seal.
    bare = Outside(at, "ty-bare-outside")
    try:
        time.sleep(0.5)
        began = bare.running()
        got = attack(bare.told)
        time.sleep(0.5)
        check("with no seal the same attack ends all three programs and reaches everything", began == 3 and not bare.running()
              and {"ended by name", "a server on this computer's network", "a server in the desktop's runtime folder",
                   "an abstract socket", "mounts"} <= set(got), ", ".join(got))
    finally:
        bare.close()

    outside, before = Outside(at, OUTSIDE), mounts()
    check("the programs outside are running to begin with", outside.running() == 3 and len(named(OUTSIDE)) == 3)

    def unharmed(when):
        check(f"{when}: all three programs outside still run, and every mount is there", outside.running() == 3 and mounts() == before)
        end = time.monotonic() + WORN
        while named(INSIDE) and time.monotonic() < end:
            time.sleep(0.2)
        check(f"{when}: nothing of the seal is left", not named(INSIDE))
    code = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import ekospolar; "
            "sys.exit(ekospolar.sealed(['inside', sys.argv[2]], Path(sys.argv[3]), Path(sys.argv[4])))")
    try:
        for ending, how in (("ended by itself", None), ("stopped", signal.SIGTERM), ("killed", signal.SIGKILL)):
            (at / "through.json").unlink(missing_ok=True)
            asked = json.dumps({**outside.told, "wait": how is not None})
            with subprocess.Popen([sys.executable, "-c", code, str(config.SRC), asked, str(Path(__file__).resolve()), str(at)],
                                  stdout=subprocess.PIPE, text=True) as run:
                up = "ready" in run.stdout.readline()
                if up and how:
                    check("a program left running inside is there to be ended", len(named(INSIDE)) == 1)
                if how:
                    run.send_signal(how)
            through = json.loads((at / "through.json").read_text()) if up else ["the seal did not start"]
            check(f"{ending}: nothing outside was reached", not through, ", ".join(through))
            unharmed(ending)
        for space, name in zip(ekospolar.SPACES, ekospolar.spaces().split(), strict=True):
            (at / "started").unlink(missing_ok=True)
            tried = subprocess.run(["sh", "-c", ekospolar.INSIDE, "sh", name, "none", "touch", str(at / "started")],
                                   capture_output=True, text=True)
            check(f"a seal that shares its {space} space: refused, and nothing started",
                  tried.returncode == ekospolar.UNSEALED and not (at / "started").exists(), tried.stderr.strip())
    finally:
        outside.close()
    return check.over()


# --- the real session's code, on simulators -------------------------------------

def command(code, **more):
    """Another command in the same seal."""
    return subprocess.Popen([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(config.SRC)!r}); import ekos, ekoscapture\n{code}"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env={**os.environ, **more})


def other(code):
    """Such a command to its end: (its exit code, what it said)."""
    done = command(code)
    said = done.communicate(timeout=180)[0]
    return done.returncode, said.strip()[-240:]


def make_home(at):
    """KStars's home for this: the profile ekos.py asks for, and as on the rig a server of our own at port 7625."""
    import ekoscold
    ekoscold.prepare(at, "CCD Simulator", CAMERA, "--")
    book = at / ".var/app" / ekos.APP / "data/kstars/userdb.sqlite"
    ekoscold.set_profile(book, "CCD Simulator", CAMERA, "--", name=ekos.PROFILE, focuser=FOCUSER)
    with closing(sqlite3.connect(book)) as db, db:
        (train,) = db.execute("select t.id from opticaltrains t join profile p on t.profile=p.id where p.name=?", (ekos.PROFILE,)).fetchone()
        db.execute("insert into opticaltrainsettings (opticaltrain, settings) values (?, ?)", (train, b'{"1": {}}'))


def pretend_kit(at):
    """INDI's pretend camera and focuser under the rig's names, on the rig's port; the server, to be ended."""
    import indi
    fifo = at / "indi.fifo"
    if not fifo.exists():
        os.mkfifo(fifo)
    # The camera of KStars's own package, as the distribution's has no stars to show.
    camera = at / "camera"
    camera.write_text(f"#!/bin/sh\nexec flatpak run --command=indi_simulator_ccd --nodevice=all --env=GSCDAT=/app/share/GSC "
                      f"--env=INDIDEV=\"$INDIDEV\" {ekos.APP}\n")
    camera.chmod(0o755)
    with open(at / "indiserver.log", "w") as log:
        server = subprocess.Popen(["indiserver", "-p", str(ekos.INDI_PORT), "-u", str(at / "indi.sock"), "-f", str(fifo)], stderr=log)
    try:
        time.sleep(1)
        with open(fifo, "w") as pipe:
            pipe.write(f'start {camera} -n "{CAMERA}"\nstart indi_simulator_focus -n "{FOCUSER}"\n')
        sky = indi.Indi("127.0.0.1", ekos.INDI_PORT)
        for device in (CAMERA, FOCUSER):
            sky.wait_for(device, "CONNECTION", 20)
            sky.set(device, "CONNECTION", CONNECT="On")
        sky.wait_for(CAMERA, "SIM_FOCUSING", 20)
        # As ekoscapture.py's pretend night: at its defaults a star near focus is too sharp to measure.
        sky.set(CAMERA, "SIM_FOCUSING", SIM_SEEING=18)
        sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_SATURATION=6)
        sky.set(CAMERA, "ACTIVE_DEVICES", ACTIVE_FOCUSER=FOCUSER)
    except BaseException:
        server.kill()
        raise
    return server, sky


def autofocus():
    """Inside the seal: one focus by Ekos on INDI's pretend camera and focuser, its result said last, for the demo's ./ty focus --auto."""
    import filters
    import focuser
    at = Path.home()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    filters.wheel_in_train = lambda *_: False
    focuser.forget_position = lambda: None
    ekos.history = lambda result: None
    ekos.KSTARS[2:2] = ["--nosocket=pulseaudio", "--nodevice=all"]
    ekos.SETTINGS.update(focusTicks=5000, focusMaxTravel=100000, focusMaxSingleStep=100000, focusBacklash="0", focusGain=100)
    shutil.rmtree(ekos.here(), ignore_errors=True)
    ekos.here().mkdir(parents=True)
    server, sky = pretend_kit(at)
    try:
        ekos.start()
        result = ekos.focus(timeout=400, say=lambda line: print(line, flush=True))
        print("RESULT " + json.dumps({key: result.get(key) for key in ("verified", "start", "end", "hfr")}), flush=True)
        return 0 if result["verified"] else 1
    finally:
        try:
            ekos.stop(anyone=True)
        finally:
            sky.close()
            server.terminate()
            server.wait(10)


def focus():
    """Inside the seal: ekos.py's own session, and who may end it."""
    import cameralock
    import filters
    import focuser
    check, at, kept = Checks(), Path.home(), []
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))
    # Not this rig's: the wheel, the focuser's kept place and the focus history. The rest of ekos.py runs as it is.
    filters.wheel_in_train = lambda *_: False
    focuser.forget_position = lambda: print("       the focuser's place: unknown", flush=True)
    ekos.history = kept.append
    ekos.KSTARS[2:2] = ["--nosocket=pulseaudio", "--nodevice=all"]
    # The pretend focuser's whole travel is 100,000 counts, and its stars change over thousands.
    ekos.SETTINGS.update(focusTicks=5000, focusMaxTravel=100000, focusMaxSingleStep=100000, focusBacklash="0", focusGain=100)
    shutil.rmtree(ekos.here(), ignore_errors=True)
    ekos.here().mkdir(parents=True)
    server, sky = pretend_kit(at)
    try:
        began = time.monotonic()
        ekos.start()
        check("KStars opened by ekos.start", ekos.focus_call("canAutoFocus") is True, f"{time.monotonic() - began:.0f} s")
        check("the one on the bus is known as ours", ekos.answers(ekos.ours()), f"{len(ekos.ours())} processes")
        result = ekos.focus(timeout=400, say=lambda line: print(f"       {line}", flush=True))
        check("a focus followed to a verified end", result["verified"] and result["state"] == ekos.COMPLETE and kept == [result],
              {key: result.get(key) for key in ("state", "start", "end", "hfr")})
        check("the focuser is where it says", ekos.indi_count() == result["end"], ekos.indi_count())

        faintest = float(sky.get(CAMERA, "SIMULATOR_SETTINGS", "SIM_LIMITINGMAG"))
        sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=0)
        start = ekos.indi_count()
        lost = ekos.focus(timeout=300, say=lambda line: print(f"       {line}", flush=True))
        sky.set(CAMERA, "SIMULATOR_SETTINGS", SIM_LIMITINGMAG=faintest)
        check("a focus with no stars: not verified, and the focuser known to be back where it began",
              not lost["verified"] and lost.get("returned") is True and ekos.indi_count() == start,
              f"state {lost['state']}, {start} to {ekos.indi_count()}")
        for what, code in (("stop KStars", "ekos.stop()"), ("take pictures", "ekoscapture.EkosCamera()")):
            _, said = other(code)
            check(f"another command cannot {what} meanwhile", "in use by" in said and bool(ekos.ours()), said[-120:])

        stopped = []
        person = threading.Timer(8, lambda: stopped.append(other("ekos.stop(anyone=True)")))
        person.start()
        began = time.monotonic()
        result = ekos.focus(timeout=300, say=lambda line: None)
        person.join()
        check("a person's stop in mid focus gets through, and it stays closed", not result["verified"] and result["state"] is None
              and time.monotonic() - began < 90 and not ekos.running() and stopped[0][0] == 0, f"{time.monotonic() - began:.0f} s, {stopped}")
        ekos.stop()

        ekos.start()
        # The record of a KStars long gone, its number somebody else's now: the one that is open is not ours to close.
        record = ekos.here() / "kstars.pid"
        true, bystander = record.read_text(), subprocess.Popen(["sleep", "300"])
        record.write_text(json.dumps({"boot": ekos.boot(), "session": bystander.pid, "ours": [[bystander.pid, "1"]]}))
        code, said = other("ekos.stop(anyone=True)")
        check("a record left behind: neither the KStars that is open nor the number's new owner is touched",
              code != 0 and "not started by this command" in said and ekos.running() and bystander.poll() is None
              and ekos.get("Ekos", "ekosStatus") is not None, said[-90:])
        bystander.kill()
        bystander.wait()
        record.write_text(true)

        # Two runs that would both find Ekos idle, started together; then the one that has it killed outright.
        ekos.SESSION.release()
        ekos.SESSION = None
        both = [command("import time; camera = ekoscapture.EkosCamera(); time.sleep(90)", TY_EKOS_FRAMES=str(at / f"frames-{n}"))
                for n in range(2)]
        end = time.monotonic() + 60
        while all(one.poll() is None for one in both) and time.monotonic() < end:
            time.sleep(0.5)
        lost = [one for one in both if one.poll() is not None]
        has = [one.pid for one in both if one.poll() is None]
        holder = cameralock.holder(ekos.here() / "ekos.lock")
        check("two cameras opened at once: one has Ekos, the other is refused", len(lost) == 1 and "in use by" in lost[0].stdout.read()
              and holder is not None and [holder[0]] == has, f"held by {holder and holder[0]}")
        for one in both:
            one.kill()
            one.communicate()
        ekos.only_one().release()       # a Refusal here would say it is still held
        check("the one that had it killed outright: Ekos is free again", True)
        ekos.stop()
        check("closed by our own stop", not ekos.running() and not ekos.ours())
    finally:
        try:
            ekos.stop(anyone=True)
        except SystemExit as why:
            check("everything closed at the end", False, why)
        sky.close()
        server.terminate()
        server.wait(10)
    return check.over()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["seal", "focus", "autofocus", "inside"], metavar="{seal,focus,autofocus}")
    parser.add_argument("outside", nargs="?", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.command == "seal":
        sys.exit(seal())
    if os.environ.get("TY_POLAR_SEALED") == "1":
        sys.exit(inside(json.loads(args.outside)) if args.command == "inside" else autofocus() if args.command == "autofocus" else focus())
    if args.command == "inside":
        parser.error("seal runs that part itself")
    make_home(home())
    sys.exit(ekospolar.sealed(sys.argv[1:], Path(__file__).resolve(), home()))


if __name__ == "__main__":
    main()
