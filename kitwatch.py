#!/usr/bin/env python3
"""Has the kit been brought in? Watched from the night's end.

    ./kitwatch.py              note the telescope's USB devices now and keep
                               watching; when they are all unplugged, record
                               the kit as brought in (cache/kit.json) and stop
    ./kitwatch.py --status     what is recorded: out (since when) or in (when)
    ./kitwatch.py --out        record the kit taken outside (the setup's first step)
    ./kitwatch.py --in         record it brought in (the person's word)

Started by the end-of-night steps once the mount has parked for the night,
never by a park during setting up. Only reads which USB devices are present
(/sys/bus/usb), never sends them anything.

Why (8 December 2026, the faults register's trip 2): after the night was
called done, the owner was told for twenty minutes that the scope was still
outside, uncovered, in the rain; it had been brought in and unplugged before
the first warning. Before saying the kit is outside, read `--status`.
"""
import argparse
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
GONE_LOOKS = 2          # unplugged on two looks running, not a lead's flicker
LOOK_S = 10.0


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


def status(path=KIT):
    return records.read(path, {}) or {}


def watch(look=present, now=time.time, sleep=time.sleep, path=KIT, most_s=14 * 3600, say=print):
    """Watch until the kit present at the start is all unplugged, then record
    it brought in. Returns the record kept."""
    kit = look()
    started = now()
    if not kit:
        if status(path).get("state") in ("in", "out"):
            # the person's word or an earlier unplug stands; so does "out": no USB at the
            # night's end is not the kit indoors (a hub or the power gone), and "out" keeps
            # the rain watch kept running
            say(f"No telescope device on USB; the kit stays recorded {status(path)['state']}.")
            return status(path)
        rec = {"state": "unknown", "since": started, "note": "no telescope device on USB at the night's end"}
        records.write(path, rec)
        say("No telescope device on USB now: nothing to watch.")
        return rec
    records.write(path, {"state": "out", "since": started, "devices": sorted(kit)})
    say(f"Watching {len(kit)} telescope device(s) on USB: {', '.join(sorted(kit))}.")
    gone_for = 0
    while now() - started < most_s:
        sleep(LOOK_S)
        left = kit & look()
        gone_for = gone_for + 1 if not left else 0
        if gone_for >= GONE_LOOKS:
            rec = {"state": "in", "since": now(), "devices": sorted(kit)}
            records.write(path, rec)
            say(f"Brought in: every telescope device unplugged by {time.strftime('%H:%M', time.localtime(rec['since']))}.")
            return rec
    say("Still plugged in at the watch's end: recorded as out.")
    return status(path)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--status", action="store_true", help="what is recorded, and nothing else")
    ap.add_argument("--out", action="store_true", help="record the kit taken outside: the rain watch is kept "
                    "running (schedule.py's guard) until it is recorded in")
    ap.add_argument("--in", dest="brought_in", action="store_true", help="record the kit brought in, on the person's word")
    args = ap.parse_args(argv)
    if args.out or args.brought_in:
        # Where the kit is comes from the setup and the person, not from USB
        # or the mount (17 December 2026): darks and mount work indoors have
        # the kit plugged in, and a record left from days before said "in"
        # all night with the scope out.
        rec = {"state": "out" if args.out else "in", "since": time.time(), "by": "said",
               "devices": sorted(present())}
        records.write(KIT, rec)
        print(f"kit recorded {rec['state']}")
        return 0
    if args.status:
        rec = status()
        if not rec:
            print("Nothing recorded.")
        else:
            print(f"{rec['state']} since {time.strftime('%Y-%m-%d %H:%M', time.localtime(rec['since']))}"
                  + (f": {', '.join(rec.get('devices', []))}" if rec.get("devices") else ""))
        if rec and rec.get("state") == "in" and present():
            print(f"but plugged in now: {', '.join(sorted(present()))} (the kit is out)")
        return 0
    import activity
    with activity.job("kitwatch", kind="service") as job:
        rec = watch(say=job.say)
        job.milestone(f"kit {rec['state']}", wake=rec["state"] == "in")
    return 0


if __name__ == "__main__":
    sys.exit(main())
