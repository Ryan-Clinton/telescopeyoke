#!/usr/bin/env python3
"""Where the kit is: only the owner's word changes it.

    ./ty kitwatch --status     what is recorded: out (since when) or in (when)
    ./ty kitwatch --out        record the kit taken outside (the setup's first step)
    ./ty kitwatch --in         record it brought in (the person's word)

The owner (18 December 2026): "You say the telescope is outside: record it
as outside. You say the telescope is indoors: record it as indoors. Until
you say otherwise, retain the last confirmed status. Warn about rain while
it is recorded outside." Nothing else changes it: not USB, a park, the
camera's warm-up, a power cut or the session ending. present() only lists
what is plugged in, for reports.

The status page (serve.py) runs while the kit is out: --out starts it, --in
stops it (the owner, 25 December 2026: "part of the start and stop tasks for
an observing night").
"""
import argparse
import subprocess
import sys
import time
from pathlib import Path

import config
import records

KIT = config.DATA / "cache" / "kit.json"
USB = Path("/sys/bus/usb/devices")
# Makers of the leads and devices a telescope brings (the handset's FTDI or
# Prolific lead, CH340 and CP210x boards, Altair, ZWO, QHY, Starlight Xpress):
# the laptop's own webcam, hubs and Bluetooth are none of these.
MAKERS = {"0403", "067b", "1a86", "10c4", "16d0", "03c3", "1618", "1278"}


def present(root=USB):
    """The telescope's USB devices plugged in now, as 'vendor:product'."""
    found = set()
    for d in Path(root).glob("*"):
        try:
            vendor = (d / "idVendor").read_text().strip()
            product = (d / "idProduct").read_text().strip()
        except OSError:
            continue
        if vendor in MAKERS:
            found.add(f"{vendor}:{product}")
    return found


def page(on, say=print, run=subprocess.run, home=None):
    """Start or stop the status page's service (serve.py --install), where there is one.
    Enabled too while the kit is out, so a reboot in the night brings it back, and not at
    any other boot. A page that will not start or stop never holds up the record."""
    import serve
    unit = Path(home or Path.home()) / ".config" / "systemd" / "user" / serve.SERVICE
    if config.DEMO or config.RIG or not unit.exists():
        return
    done = run(["systemctl", "--user", "enable" if on else "disable", "--now", serve.SERVICE],
               capture_output=True, text=True)
    if done.returncode:
        say(f"the status page did not {'start' if on else 'stop'}: {done.stderr.strip()}")
    else:
        say("the status page is on, port 8080" if on else "the status page is off")


def status(path=None):
    return records.read(path or KIT, {}) or {}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--status", action="store_true", help="what is recorded, and nothing else")
    ap.add_argument("--out", action="store_true", help="record the kit taken outside: the rain watch is kept "
                    "running (schedule.py's guard) until it is recorded in")
    ap.add_argument("--bagged", action="store_true", help="record the kit outside but covered, on the person's "
                    "word: rain gives one plain notice, no wake or light, until --out or --in")
    ap.add_argument("--in", dest="brought_in", action="store_true", help="record the kit brought in, on the person's word")
    args = ap.parse_args(argv)
    if args.out or args.brought_in or args.bagged:
        # Where the kit is comes from the setup and the person, not from USB
        # or the mount (17 December 2026): darks and mount work indoors have
        # the kit plugged in, and a record left from days before said "in"
        # all night with the scope out.
        rec = {"state": "out" if args.out else "bagged" if args.bagged else "in", "since": time.time(), "by": "said",
               "devices": sorted(present())}
        before = status()
        if before.get("state") == "bagged" and args.out or before.get("state") == "out" and args.bagged:
            # Covered where it stands and uncovered: the tripod has not moved, so the night's polar alignment and home
            # still count (27 December 2026: unbagging would have had them all measured again).
            rec["deployed"] = before.get("deployed") or before["since"]
        records.write(KIT, rec)
        if not args.out and before.get("state") == "out":
            import nightorder
            nightorder.ARMED.unlink(missing_ok=True)      # put away or covered: a chat recording it outside again must not bring the arming back
        if args.brought_in:
            import nightorder
            nightorder.brought_in()     # whatever a chat last pointed is not standing there now, unless it is still turning
        print(f"kit recorded {rec['state']}")
        if not args.bagged:         # covered outside: the page stays as it is
            page(args.out)
        import schedule
        if args.brought_in and before.get("state") in ("out", "bagged") and schedule.unended():
            # The night's frames are in and nobody has ended it: bringing the
            # kit in does (27 December 2026: "as automatic as the night start").
            schedule.end(asked=True)
        elif args.bagged and schedule.ended_at():
            schedule.tidy(say=print, indoors=True)      # covered with the night over: nothing left to watch
        if args.brought_in:
            # Only now, on the person's word that it is in, what was kept
            # running for the kit outside stops: the rain watch, the security
            # camera's watch and the live view (22 December 2026).
            schedule.tidy(say=print, indoors=True)
        return 0
    if args.status:
        rec = status()
        if not rec:
            print("Nothing recorded.")
        else:
            print(f"{rec['state']} since {time.strftime('%Y-%m-%d %H:%M', time.localtime(rec['since']))}"
                  + (f": {', '.join(rec.get('devices', []))}" if rec.get("devices") else ""))
        return 0
    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
