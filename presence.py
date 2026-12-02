#!/usr/bin/env python3
"""Make the house look lived in while the person is out: the Hue lights in
the shared rooms go on and off at random from dusk to a random bedtime.

    ./presence.py away                 tonight only (ends at 06:00 local tomorrow)
    ./presence.py away --until DATE    every evening up to and including DATE (YYYY-MM-DD)
    ./presence.py away --always        every evening until `home`
    ./presence.py home                 stop now; the lights it lit go off
    ./presence.py status               whether it is on, tonight's times, what it has lit
    ./presence.py tick [--dry-run]     one step; the timer runs this every 10 minutes
    ./presence.py install              the systemd user timer that runs tick

Only the rooms in [presence] rooms (config.toml) are touched, by the Hue
app's room: by default Living room, Hallway and Landing, never a bedroom
(on 15 November 2026 a light lit a child's bedroom at night). It turns off
only lights it turned on itself, and forgets any light someone switched by
hand, so a person who comes home and uses a light keeps it. It sets on/off
and brightness only, never colour: the cloud and rain alerts' colours stay
theirs. Each evening's start and bedtime are drawn once and kept in
cache/presence.json, so a reboot or a missed tick changes nothing.
"""
import argparse
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

import alert
import config
import records

STATE = config.DATA / "cache" / "presence.json"
ROOMS = ["Living room", "Hallway", "Landing"]
START_AFTER = (10, 45)        # minutes after sunset that the first light comes on
BEDTIME = (23 * 60, 24 * 60 + 30)   # local minutes from the evening's midnight before: 23:00 to 00:30
CHANGE_CHANCE = 0.35          # each 10-minute tick, the chance one room changes
UNIT = Path.home() / ".config" / "systemd" / "user"


def rooms():
    return config.hardware().get("presence", {}).get("rooms", ROOMS)


def load():
    return records.read(STATE, {}) or {}


def evening_of(now):
    """The date an evening belongs to: before noon it is still last night."""
    return (datetime.fromtimestamp(now) - timedelta(hours=12)).date()


def is_away(state, now):
    until = state.get("until")
    if until == "always":
        return True
    return bool(until) and now < until


def sunset_for(day):
    """Unix seconds of that day's sunset."""
    import schedule
    late = datetime(day.year, day.month, day.day, 23, 0).timestamp()
    return schedule.last_sunset(late) or late


def plan_evening(state, now):
    """Tonight's start and bedtime, drawn once per evening."""
    day = evening_of(now)
    if state.get("evening") != day.isoformat():
        midnight = datetime(day.year, day.month, day.day).timestamp()
        state["evening"] = day.isoformat()
        state["start"] = sunset_for(day) + random.uniform(*START_AFTER) * 60
        state["bedtime"] = midnight + random.uniform(*BEDTIME) * 60
    return state["start"], state["bedtime"]


def lights_by_room(bridge):
    found = {}
    for room in rooms():
        try:
            found[room] = alert.room_lights(bridge, room)
        except alert.AlertError as error:
            print(f"{room}: {error}", file=sys.stderr)
    return found


def forget_hand_changes(state, found):
    """A light of ours that is now off, or one whose brightness someone
    changed, is theirs again."""
    now_on = {light["id"]: light for lights in found.values() for light in lights}
    for room, kept in list(state.get("lit", {}).items()):
        still = {}
        for light_id, level in kept.items():
            light = now_on.get(light_id)
            if light and light.get("on", {}).get("on") and \
                    abs(float(light.get("dimming", {}).get("brightness", level)) - level) <= 5:
                still[light_id] = level
        if still:
            state["lit"][room] = still
        else:
            state["lit"].pop(room, None)


def turn_on(bridge, state, room, lights, dry_run, say):
    off = [light for light in lights if not light.get("on", {}).get("on")]
    if not off:
        return
    level = round(random.uniform(45, 90))
    say(f"{room}: on at {level}%")
    if dry_run:
        return
    for light in off:
        bridge.put(light["id"], {"on": {"on": True}, "dimming": {"brightness": level}})
    state.setdefault("lit", {})[room] = {light["id"]: level for light in off}


def turn_off(bridge, state, room, dry_run, say):
    say(f"{room}: off")
    if dry_run:
        return
    for light_id in state.get("lit", {}).get(room, {}):
        try:
            bridge.put(light_id, {"on": {"on": False}})
        except alert.AlertError as error:
            print(f"{room}: {error}", file=sys.stderr)
    state["lit"].pop(room, None)


def tick(dry_run=False, now=None, say=print):
    now = now or time.time()
    state = load()
    if not is_away(state, now) and not state.get("lit"):
        return
    s = alert.settings()
    bridge = alert.Bridge(s.get("hue_address"), s.get("hue_key"))
    found = lights_by_room(bridge)
    forget_hand_changes(state, found)
    lit = state.get("lit", {})
    if not is_away(state, now):
        for room in list(lit):
            turn_off(bridge, state, room, dry_run, say)
    else:
        start, bedtime = plan_evening(state, now)
        if now < start or now > bedtime + 3 * 3600:
            pass                    # daytime, or long after bedtime: nothing of ours should be on
        elif now >= bedtime:
            # Bedtime: one room goes dark a tick, the landing last, as a person going up would.
            if lit:
                order = sorted(lit, key=lambda room: room == "Landing")
                turn_off(bridge, state, order[0], dry_run, say)
        elif not lit:
            room = "Living room" if "Living room" in found else random.choice(list(found))
            turn_on(bridge, state, room, found[room], dry_run, say)
        elif random.random() < CHANGE_CHANCE:
            # One room stays lit all evening; the others come and go.
            room = random.choice(list(found))
            if room in lit and len(lit) > 1:
                turn_off(bridge, state, room, dry_run, say)
            elif room not in lit:
                turn_on(bridge, state, room, found[room], dry_run, say)
    if not dry_run:
        records.write(STATE, state)


def away(until=None, always=False, now=None):
    now = now or time.time()
    if always:
        end, said = "always", "every evening until ./presence.py home"
    elif until:
        last = datetime.strptime(until, "%Y-%m-%d") + timedelta(days=1, hours=6)
        end, said = last.timestamp(), f"every evening up to {until}"
    else:
        morning = datetime.combine(evening_of(now) + timedelta(days=1), datetime.min.time()) + timedelta(hours=6)
        end, said = morning.timestamp(), "tonight (until 06:00)"
    records.change(STATE, lambda state: state.update(until=end), empty={})
    print(f"Away: the {', '.join(rooms())} lights will come and go {said}.")


def home():
    records.change(STATE, lambda state: state.update(until=None), empty={})
    tick()
    print("Home: no more random lights; any it had lit are off.")


def status(now=None):
    now = now or time.time()
    state = load()
    if not is_away(state, now):
        print("Not away.")
    else:
        until = state["until"]
        print("Away " + ("until ./presence.py home" if until == "always"
                         else "until " + datetime.fromtimestamp(until).strftime("%a %d %b %H:%M")))
        state, (start, bedtime) = records.change(STATE, lambda kept: plan_evening(kept, now), empty={})
        print(f"Tonight: first light {datetime.fromtimestamp(start):%H:%M}, "
              f"bedtime {datetime.fromtimestamp(bedtime):%H:%M}; rooms {', '.join(rooms())}")
    print("Lit by it now: " + (", ".join(state.get("lit", {})) or "nothing"))


def install():
    UNIT.mkdir(parents=True, exist_ok=True)
    here = Path(__file__).resolve().parent
    (UNIT / "ty-presence.service").write_text(
        "[Unit]\nDescription=telescopeyoke: lights on and off while the house is empty\n\n"
        f"[Service]\nType=oneshot\nWorkingDirectory={here}\n"
        f"ExecStart=/usr/bin/python3 {here / 'presence.py'} tick\n", encoding="utf-8")
    (UNIT / "ty-presence.timer").write_text(
        "[Unit]\nDescription=telescopeyoke: the empty-house lights, every 10 minutes\n\n"
        "[Timer]\nOnBootSec=2min\nOnCalendar=*:0/10\nRandomizedDelaySec=120\n\n"
        "[Install]\nWantedBy=timers.target\n", encoding="utf-8")
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "ty-presence.timer"], check=True)
    print("Installed: ty-presence.timer runs ./presence.py tick every 10 minutes; it does nothing unless away.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["away", "home", "status", "tick", "install"])
    ap.add_argument("--until", help="for away: the last evening, YYYY-MM-DD")
    ap.add_argument("--always", action="store_true", help="for away: every evening until home")
    ap.add_argument("--dry-run", action="store_true", help="for tick: say what it would do; no light changes")
    args = ap.parse_args(argv)
    try:
        if args.command == "away":
            away(args.until, args.always)
        elif args.command == "home":
            home()
        elif args.command == "status":
            status()
        elif args.command == "tick":
            tick(args.dry_run)
        else:
            install()
    except alert.AlertError as error:
        sys.exit(str(error))


if __name__ == "__main__":
    main()
