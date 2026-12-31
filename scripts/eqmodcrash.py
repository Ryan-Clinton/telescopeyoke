#!/usr/bin/env python3
"""EQMod's server killed part way through a move and started again, on a pretend mount.

    ./ty eqmodcrash     the build in config.toml ([mount] eqmod_driver) on the driver's own fake motor board; about a minute

Never the real mount: it runs in ekospolar's seal, with no USB device and no network but its own. It goes through what the real mount
did on 31 December 2026 (docs/validation.md): set up from home, killed in a slew, started again where it stands, stopped, taken home; and
the two starts that must be refused: a board something else has set up, and one with no record. After a change to indimount.serve, or to EQMod.
"""
import argparse
import fcntl
import os
import shutil
import signal
import subprocess
import sys
import termios
import time
from pathlib import Path

import config

PORT = 7641
AWAY = [8378792, 9658432]           # where the real one stopped


def serve(lead, driver):
    """indimount.serve itself, on the fake board: only what it finds for itself is given to it."""
    import host
    import indimount
    import mount
    real = config.hardware()
    mount.own_site_set = lambda: True
    host.one_serial_port = lambda *_: lead
    config.hardware = lambda *_: {**real, "mount": {**real.get("mount", {}), "eqmod_driver": driver}}
    config.ROOT = config.DATA           # no guide camera here
    indimount.serve(port=PORT, say=lambda *words: print(*words, flush=True))


def end(process):
    """As a crash: it and all it started, killed."""
    lines = subprocess.run(["ps", "-eo", "pid,ppid"], capture_output=True, text=True).stdout.splitlines()[1:]
    parent = {int(a): int(b) for a, b in map(str.split, lines)}
    found = [process.pid]
    for one in found:
        found += [child for child, its in parent.items() if its == one]
    for one in reversed(found):
        try:
            os.kill(one, signal.SIGKILL)
        except ProcessLookupError:
            pass
    process.wait()
    time.sleep(0.5)


def trial(driver, fake_folder):
    import indi
    import indimount
    import leadtest
    import mount
    leadtest.FAKE = Path(fake_folder)
    fake, failed = leadtest.fake_mount(), []

    def check(what, good, detail=""):
        print(f"{'ok  ' if good else 'FAIL'} {what}" + (f": {detail}" if detail and not good else ""), flush=True)
        failed.extend([] if good else [what])

    def begin(name):
        # A real lead is free once the driver holding it has gone; the fake's own hold on its end keeps the driver's claim.
        fcntl.ioctl(fake.slave, termios.TIOCNXCL)
        log = config.DATA / f"{name}.log"
        with open(log, "w") as f:
            process = subprocess.Popen([sys.executable, __file__, "--serve", fake.port, driver], stdout=f, stderr=subprocess.STDOUT)
        for _ in range(100):
            said = log.read_text(errors="replace")
            if "INDI holds" in said or "INDI has no" in said or process.poll() is not None:
                break
            time.sleep(0.2)
        return process, log.read_text(errors="replace")

    server, said = begin("fresh")
    check("set up from home, and that is kept", "set up from home" in said and indimount.SET_UP.exists(), said[-500:])
    end(server)
    fake.position[:] = AWAY
    fake.hold = fake.goto[1] = fake.running[1] = True           # still slewing, nobody in charge of it
    fake.commands.clear()
    server, said = begin("left-on")
    check("started again where it stands", "started where it stands" in said, said[-700:])
    check("the slew was stopped", not fake.running[1])
    check("the board was not set up again", not [c for c in fake.commands if c[0] == "F"])
    fake.hold = False
    client = indi.Indi("127.0.0.1", PORT)
    client.pump(1.5)
    check("its counts are as they were", list(map(int, indimount.counts_of(client))) == AWAY, str(indimount.counts_of(client)))
    site = config.example()["site"]
    hand = indimount.IndiHandset(client, lambda: mount.true_sidereal(site), site=(site["latitude"], site["longitude"]))
    hand.simulation_ok = True
    scope = mount.Mount(handset=hand, watch=False)
    check("9.9 degrees of Dec from home", abs(scope.axes()[1] - 99.9) < 0.1, str(scope.axes()))
    try:
        scope.home()
        client.pump(1)
        check("taken home by those counts", scope.at_home() and indimount.at_pole_home(tuple(map(float, fake.position))), str(fake.position))
    except SystemExit as why:
        check("taken home by those counts", False, str(why))
    end(server)
    park = indimount.REAL_HOME / ".indi" / "ParkData.xml"        # home parked it, and a parked mount's place is trusted: these two were not
    park.write_text(park.read_text(encoding="utf-8").replace("true", "false"), encoding="utf-8")
    fake.switch_on()
    fake.ready[:] = [True, True]            # switched off and on, and set up by something else
    server, said = begin("something-else")
    check("a board something else set up is refused", "did not set the board up itself" in said, said[-500:])
    end(server)
    indimount.SET_UP.unlink(missing_ok=True)
    fake.position[:] = AWAY
    server, said = begin("no-record")
    check("with no record it is refused", "did not set the board up itself" in said, said[-500:])
    end(server)
    print("FAILED: " + "; ".join(failed) if failed else "All passed.")
    return bool(failed)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--serve", nargs=2, help=argparse.SUPPRESS)
    ap.add_argument("--trial", nargs=2, help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    if args.serve or args.trial:
        if not os.environ.get("TY_POLAR_SEALED"):
            sys.exit("only inside the seal: ./ty eqmodcrash")
        return serve(*args.serve) if args.serve else sys.exit(trial(*args.trial))
    import ekospolar
    import leadtest
    driver = config.hardware().get("mount", {}).get("eqmod_driver")
    if not driver or not Path(driver).exists() or not leadtest.FAKE.exists():
        sys.exit("this needs an EQMod build ([mount] eqmod_driver) and the driver's own tests beside it")
    home = config.DATA / "cache" / "eqmodcrash"
    shutil.rmtree(home / "data", ignore_errors=True)       # the last run's park and records
    (home / "data" / "cache").mkdir(parents=True, exist_ok=True)
    (home / "config.toml").write_text((config.ROOT / "config.example.toml").read_text(encoding="utf-8"), encoding="utf-8")
    os.environ.update(TY_HOME=str(home), TY_DATA=str(home / "data"))
    sys.exit(ekospolar.sealed(["--trial", driver, str(leadtest.FAKE)], script=Path(__file__).resolve(), home=home / "home"))


if __name__ == "__main__":
    main()
