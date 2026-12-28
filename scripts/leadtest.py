#!/usr/bin/env python3
"""The test of EQMod's "this is home" when the power or a lead goes, and after a restart (C2, steps 1 and 7 to 12, of
docs/development/ekos-sky-test.md): said aloud and filmed, as hometest.py, whose workings it uses.

    ./ty leadtest --sim [--film NAME]   the rehearsal: the driver's own fake mount on a pretend serial lead, switched off and pulled out by itself
    ./ty leadtest --check               what a real one needs, looked at; nothing moves
    ./ty leadtest --film NAME           THE MOUNT MOVES: a few degrees each way from home, and back

The voice asks for the owner's hands six times: the mount off, and on; its lead out, and in, twice. Each time it waits until it sees it
done, and asks again if it is slow. The rest needs nobody. The mount has to be served (./ty indimount serve) and stand parked at home.
"""
import termios
import fcntl
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import config
import hometest
import host
import indi
import indimount
import mount

D, RA, DEC = hometest.D, hometest.RA, hometest.DEC
FAKE = Path.home() / "kstars-dev" / "eqmod" / "up" / "indi-eqmod" / "test"      # the driver's own tests, with a fake motor controller
KEY = (D, "TELESCOPE_HOME")
SIM_PORT = 7640
SLOW_MS = 60000                 # between the driver's looks at the mount as the lead is pulled, so that the button finds it gone first


def fake_mount():
    """The driver's own fake mount, turning at the speed it is given, whose lead can be pulled out."""
    sys.path.insert(0, str(FAKE))
    sys.dont_write_bytecode = True
    import set_home

    class Fake(set_home.Mount):
        def __init__(self):
            self.speed, self.high, self.seen = [0, 0], [False, False], [0.0, 0.0]
            super().__init__()

        def move(self, axis):
            if self.goto[axis]:
                return super().move(axis)
            now = time.monotonic()
            if self.speed[axis]:
                steps = min(now - self.seen[axis], 1) * 1500000 / self.speed[axis] * (16 if self.high[axis] else 1)
                self.position[axis] += int(steps) * (-1 if self.backward[axis] else 1)
            self.seen[axis] = now

        def obey(self, letter, axis, value):
            if letter == "I":
                self.speed[axis] = int(value[4:6] + value[2:4] + value[0:2], 16)
            elif letter == "G":
                self.high[axis] = value[0] in "03"
            elif letter == "J":
                self.seen[axis] = time.monotonic()
            return super().obey(letter, axis, value)

        def pull(self, link):
            link.unlink()
            os.write(self.slave, b"quit\r")
            time.sleep(0.3)
            os.close(self.master)               # the driver's open port then fails, as a USB one that has gone does
            os.close(self.slave)

        def push(self, link):
            self.master, self.slave = os.openpty()
            set_home.tty.setraw(self.slave)
            threading.Thread(target=self.run, daemon=True).start()
            link.symlink_to(os.ttyname(self.slave))

    return Fake()


class LeadTest(hometest.Test):
    words = {
        "hello": "This is the second part of the test: when the power goes, or a lead comes out. First, disconnecting, and connecting again.",
        "again": "Connected again, and nothing moved.",
        "off": "Now, please switch the mount off.",
        "still on": "It still answers. Please switch the mount off.",
        "on": "It can not connect, which is right. Now, please switch the mount back on.",
        "still off": "It does not answer yet. Please switch the mount on.",
        "back on": "It is back. It knows that it is at home, and nothing moved.",
        "pull": "Now, please pull out the mount's U S B lead, and leave it out.",
        "still in": "The mount's lead is still in. Please pull it out.",
        "push": "It noticed. Please put the lead back in.",
        "still out": "I can not see the lead yet. Please put it back in.",
        "kept": "It is back, and it kept its place.",
        "pull again": "Please pull the same lead out again, and leave it out. Then I press the button.",
        "push again": "Refused. That is right. Please put the lead back in, for the last time.",
        "kept again": "Nothing was changed. That is everything I need from you. The rest I do alone.",
        "align": "Next, an old star alignment. Turning away from home, and making one.",
        "set": "Setting home here, in three. Two. One.",
        "cleared": "Home is set, and the old alignment is gone.",
        "park": "A short move, and then parking at the new home.",
        "parked": "Parked at the new home.",
        "back": "Going back to where it began, and setting home there.",
        "restart": "Last, the software is closed, and started again.",
        "done": "Every check passed. The mount is parked at home.",
        "failed": "A check failed. Stopping here.",
    }
    title = "“This is home”, part 2: the power goes, the lead comes out"
    opening = ["“THIS IS HOME”, PART 2", "The mount is switched off and on, and its lead pulled out twice, once as the button is pressed.",
               "It must notice, come back knowing where it is, and never move by itself."]
    proved = ["✓ Switched off and on: it could not connect, then was back at home, and nothing moved",
              "✓ Lead pulled out: noticed, and its place kept", "✓ Button pressed with the lead out: refused, and nothing changed",
              "✓ Old alignment cleared; parked at the new home; home remembered after a restart"]
    owed = "• Still to test: a stop during a guide pulse, and a night under the stars"
    # What the rehearsal's own hands do, some seconds after they are asked
    hands = {"off": "off", "on": "on", "pull": "pull", "push": "push", "pull again": "pull", "push again": "push"}

    def link(self):
        self.driver = config.load()["mount"].get("eqmod_driver") or shutil.which("indi_eqmod_telescope")
        if not self.sim:
            super().link()
            self.home_folder = indimount.REAL_HOME / ".indi"
            self.parent = json.loads(indimount.SERVING.read_text())["pid"]
            port = host.one_serial_port(config.hardware().get("mount", {}).get("serial_match", "CP2102"), "EQDIR lead")
            # By its name, which stays: after a pull the number may be another.
            self.lead = next(p for p in Path("/dev/serial/by-id").iterdir() if p.resolve() == Path(port).resolve())
            return
        self.work = Path(tempfile.mkdtemp(prefix="leadtest-", dir=config.DATA / "cache"))
        self.home_folder = self.work / ".indi"
        self.home_folder.mkdir()
        self.fake = fake_mount()
        self.lead = self.work / "lead"
        self.lead.symlink_to(self.fake.port)
        env = dict(os.environ, HOME=str(self.work))
        env.pop("INDICONFIG", None)
        self.server = subprocess.Popen(["indiserver", "-p", str(SIM_PORT), "-u", str(self.work / "sock"), self.driver], env=env,
                                       stdout=open(self.work / "server.log", "w"), stderr=subprocess.STDOUT)
        self.parent = os.getpid()
        time.sleep(1.5)
        self.c = indi.Indi("127.0.0.1", SIM_PORT)
        self.settle()
        site = config.example()["site"]
        self.h = indimount.IndiHandset(self.c, lambda: mount.true_sidereal(site), site=(site["latitude"], site["longitude"]))
        self.h.simulation_ok = True
        self.h.set_site(site["latitude"], site["longitude"])
        self.m = mount.Mount(handset=self.h, watch=False)

    def aloud(self, key):
        super().aloud(key)
        if self.sim and key in self.hands:
            threading.Timer(3, self.hand, [self.hands[key]]).start()

    def hand(self, what):
        if what == "off":
            self.fake.dead = True
        elif what == "on":
            self.fake.switch_on()
            self.fake.dead = False
        else:
            getattr(self.fake, what)(self.lead)

    # -- the connection

    def on(self):
        return self.c.get(D, "CONNECTION", "CONNECT") == "On"

    def connection(self, word, timeout=45):
        """CONNECT or DISCONNECT, and the driver's answer: whether it is connected."""
        p = self.c.wait_for(D, "CONNECTION")
        p["state"] = "Sent"
        self.c.set(D, "CONNECTION", **{word: "On"})
        end = time.monotonic() + timeout
        while p["state"] in ("Sent", "Busy") and time.monotonic() < end:
            self.c.pump(0.2)
        self.c.pump(1)
        return self.on()

    def settle(self):
        """Connected, and as serve leaves it: its lead, no search of other ports, looks four times a second, the 20° floor."""
        self.c.wait_for(D, "SIMULATION", 15)
        self.c.wait_for(D, "DEVICE_PORT", 15)
        self.c.set(D, "DEVICE_AUTO_SEARCH", INDI_DISABLED="On")
        self.c.set(D, "DEVICE_PORT", PORT=str(self.lead))
        if not self.on() and not self.connection("CONNECT"):
            raise hometest.Failed("it did not connect: " + " / ".join(self.c.messages[-3:]))
        self.c.wait_for(D, "CURRENTSTEPPERS", 15)
        self.c.pump(1.5)
        self.looks(250)
        indimount.kept_floor(self.c, mount.MIN_ALTITUDE)

    def looks(self, ms):
        self.c.set(D, "POLLING_PERIOD", PERIOD_MS=ms)
        self.c.pump(0.7)

    def until(self, test, again, seconds=150):
        """Waits for the owner's hands, asking again every 25 s."""
        end, ask = time.monotonic() + seconds, time.monotonic() + 25
        while not test():
            if time.monotonic() > end:
                raise hometest.Failed(f"not done in {seconds} s: {self.words[again]}")
            if time.monotonic() > ask:
                self.aloud(again)
                ask = time.monotonic() + 25
            self.c.pump(0.1)

    def drivers(self):
        """The mount driver's processes under this server."""
        parent, name = {}, {}
        for d in Path("/proc").iterdir():
            if d.name.isdigit():
                try:
                    parent[int(d.name)] = int((d / "stat").read_text(errors="replace").rsplit(")", 1)[1].split()[1])
                    name[int(d.name)] = (d / "cmdline").read_bytes().split(b"\0")[0].decode(errors="replace")
                except (OSError, ValueError, IndexError):
                    continue
        return [pid for pid, n in name.items() if n == self.driver and self.parent in (parent.get(pid), parent.get(parent.get(pid)))]

    # -- what is checked

    def points(self):
        return tuple(int(float(self.c.get(D, p, e) or 0)) for p, e in (("ALIGNCOUNT", "ALIGNCOUNT_POINTS"),
                                                                       ("ALIGNMENT_POINTSET_SIZE", "ALIGNMENT_POINTSET_SIZE")))

    def synced(self):
        return any(abs(float(v)) > 1e-6 for k, v in (self.c.get(D, "STANDARDSYNC") or {}).items() if k in ("STANDARDSYNC_RA", "STANDARDSYNC_DE"))

    def nothing_sent(self, since, letters="EJ"):
        """None of these commands since then, with the driver's log seen to be there."""
        return bool(self.sent(since, "j")) and not any(self.sent(since, x) for x in letters)

    def ready(self):
        wrong = super().ready()
        if len(self.drivers()) != 1:
            wrong.append(f"the mount's driver was not found under its server: {self.drivers()}")
        if (self.home_folder / "AlignData.xml").exists() or any(self.points()) or self.synced():
            wrong.append("the driver has an alignment or a sync already, which the test would clear")
        return wrong

    def lead_back(self, before, park, pid, since, title):
        """The lead put back: connected again, the counts and the park position as they were."""
        self.until(self.lead.exists, "still out")
        self.note("The lead is back. Connecting.")
        self.c.pump(2.5)                        # the driver tries once by itself
        for _ in range(4):
            if self.on() or self.connection("CONNECT"):
                break
            self.c.pump(2)
        if not self.on():
            raise hometest.Failed("it did not connect again: " + " / ".join(self.c.messages[-3:]))
        self.settle()
        now = self.counts(1)
        self.step(title, now == before and self.park_position() == park and self.drivers() == pid and self.nothing_sent(since),
                  f"{before} -> {now}, park {self.park_position()}, same driver running {self.drivers() == pid}",
                  f"Before: {before[0]} and {before[1]}. Now: {now[0]} and {now[1]}. No motor was started.")

    def switched(self, off):
        """The mount seen off (or on) by trying to connect; where the driver's messages stood before the try that showed it."""
        end = time.monotonic() + 150
        while True:
            self.c.pump(7)
            n = len(self.c.messages)
            if self.connection("CONNECT") != off:
                return n
            if off:
                self.connection("DISCONNECT")
            if time.monotonic() > end:
                raise hometest.Failed(f"the mount was not seen switched {'off' if off else 'on'}")
            self.aloud("still on" if off else "still off")

    def run(self):
        c, home = self.c, self.home
        shutil.copytree(self.home_folder, self.folder / "indi-before")
        pid = self.drivers()
        self.aloud("hello")
        n = len(c.messages)
        off = not self.connection("DISCONNECT")
        self.settle()
        now = self.counts(1)
        self.step("Disconnected and connected again: nothing moved", off and self.near(now, home) and self.nothing_sent(n, "J"), f"{now}",
                  f"Connected again. Counts: {now[0]} and {now[1]}, home. No motor was started.")
        self.aloud("again")

        self.parked(False)
        self.track(False)
        self.connection("DISCONNECT")
        self.aloud("off")
        n = self.switched(True)
        # What a person sees, not the log of commands. EQMod gives no reason here (28 December 2026), and that is not our change's doing.
        told = [m for m in c.messages[n:] if m.startswith(("[ERROR]", "[WARNING]"))]
        self.step("Mount switched off: the connection fails cleanly", c.props[(D, "CONNECTION")]["state"] == "Alert" and self.drivers() == pid,
                  f"{c.props[(D, 'CONNECTION')]['state']}, {told[-2:]}",
                  "It would not connect, and the software is still running. " + (f"It says: “{told[-1][:140]}”" if told else "It gives no reason."))
        self.aloud("on")
        n = self.switched(False)
        self.settle()
        now = self.counts(1)
        self.step("Switched back on: at home, nothing moved", self.near(now, home) and self.nothing_sent(n, "J"), f"{now}",
                  f"It answers again. Counts: {now[0]} and {now[1]}, home. No motor was started.")
        self.aloud("back on")

        before, park = self.counts(1), self.park_position()
        n = len(c.messages)
        self.aloud("pull")
        self.until(lambda: not self.lead.exists(), "still in")
        self.note("The lead is out.")
        end = time.monotonic() + 25
        while self.on() and time.monotonic() < end:
            c.pump(0.2)
        told = [m for m in c.messages[n:] if "check connection" in m and "attempt" not in m]
        self.step("Lead pulled out: it says so", not self.on() and bool(told) and self.drivers() == pid, str(told[-1:]),
                  f"The software noticed: “{told[-1].removeprefix('[ERROR] ')[:140] if told else 'nothing'}”")
        self.aloud("push")
        self.lead_back(before, park, pid, n, "Lead back in: its place kept, nothing moved")
        self.aloud("kept")

        self.looks(SLOW_MS)
        n = len(c.messages)
        self.aloud("pull again")
        self.until(lambda: not self.lead.exists(), "still in")
        self.note("The lead is out. Pressing the button.")
        held = c.props[KEY]
        held["state"] = "Sent"
        c._send(f'<newSwitchVector device="{D}" name="TELESCOPE_HOME"><oneSwitch name="SET">On</oneSwitch></newSwitchVector>')

        def answer():               # the driver takes the button away as it disconnects, and may answer after that
            return next((p["state"] for p in (held, c.props.get(KEY, {})) if p.get("state") in ("Ok", "Alert")), None)
        end = time.monotonic() + 25
        while not answer() and time.monotonic() < end:
            c.pump(0.2)
        why = [m for m in c.messages[n:] if "did not answer" in m]
        self.step("Button pressed with the lead out: refused", answer() == "Alert" and bool(why) and not self.sent(n, "E")
                  and self.drivers() == pid, f"{answer()}: {why[-1:]}",
                  f"Refused: “{why[-1].removeprefix('[ERROR] ') if why else 'no reason given'}”")
        self.looks(250)                         # before it connects again, or its next look is a minute away
        self.aloud("push again")
        self.lead_back(before, park, pid, n, "Lead back in: nothing was changed")
        self.aloud("kept again")

        self.aloud("align")
        self.away(3)
        file = self.home_folder / "AlignData.xml"
        self.align(file)
        self.note(f"Made: {self.points()[0]} alignment point, a sync, and their file.")
        self.slew(RA, 1)
        self.m.stop()
        self.track(False)
        c.set(D, "TELESCOPE_PARK_POSITION", PARK_RA=home[0] + 10000, PARK_DEC=home[1] - 10000)
        self.aloud("set")
        away = self.still("Standing still, away from home")
        state, n = self.press()
        now = self.counts(1.5)
        kept = sorted(self.home_folder.glob("AlignData.xml.*"))
        self.step("Home set: old alignment, sync and park place gone", state == "Ok" and now == home == self.park_position()
                  and self.points() == (0, 0) and not self.synced() and not file.exists() and len(kept) == 1 and not self.sent(n, "J"),
                  f"{state}, {away} -> {now}, park {self.park_position()}, points {self.points()}, file {[k.name for k in kept]}",
                  f"Pressed. {away[0]} and {away[1]} became {now[0]} and {now[1]}: home. Alignment points left: {self.points()[0]}. No motor was started.")
        for k in kept:
            shutil.move(k, self.folder / k.name)
        self.aloud("cleared")
        began = tuple(2 * h - a for h, a in zip(home, away))        # where it stood at first, in the new counts

        self.aloud("park")
        self.away(1)
        self.parked(True)
        now = self.counts(1)
        self.step("Parked at the new home", self.near(now, home), f"{now}", f"Parked at {now[0]} and {now[1]}.")
        self.aloud("parked")
        self.aloud("back")
        self.parked(False)
        self.go(began)
        state, n = self.press()
        now = self.counts(1.5)
        self.step("Back where it began, and home set there", state == "Ok" and now == home == self.park_position(), f"{state}, {now}")

        self.aloud("restart")
        c.set(D, "CONFIG_PROCESS", CONFIG_SAVE="On")
        c.pump(1)
        n = len(c.messages)
        for key in [k for k in c.props if k[0] == D]:
            del c.props[key]
        os.kill(pid[0], signal.SIGTERM)
        end = time.monotonic() + 20
        while (new := self.drivers()) in (pid, []) and time.monotonic() < end:
            time.sleep(0.2)
        self.note("The mount's software was closed, and has started again.")
        c.pump(1)
        c.ask_again(D)
        if self.sim:            # a killed driver's sole use of a port goes with a real one's last closing; the pretend one is held open here
            fcntl.ioctl(self.fake.slave, termios.TIOCNXCL)
        self.settle()
        now = self.counts(1)
        self.step("Software restarted: home and park remembered, nothing moved", new != pid and len(new) == 1 and now == home == self.park_position()
                  and self.points() == (0, 0) and not self.synced() and self.nothing_sent(n), f"{now}, park {self.park_position()}, points {self.points()}",
                  f"Counts: {now[0]} and {now[1]}, home. The park position is home. No motor was started.")
        self.parked(True)
        now = self.counts(1)
        self.step("Parked at home, ready", self.near(now, home) and self.park_position() == home and self.points() == (0, 0), f"{now}")
        self.aloud("done")

    def away(self, degrees):
        for axis in (RA, DEC):
            self.slew(axis, degrees)
            self.m.stop()

    def align(self, file):
        """A sync, an alignment point and its file, as a night leaves them: made here, a degree from where the tube is."""
        c = self.c
        was = {p: next((k for k, v in c.get(D, p).items() if v == "On"), None) for p in ("ON_COORD_SET", "ALIGNSYNCMODE")}
        self.track(True)
        for mode in ("ALIGNSTANDARDSYNC", "ALIGNAPPENDSYNC"):
            c.set(D, "ALIGNSYNCMODE", **{mode: "On"})
            c.set(D, "ON_COORD_SET", SYNC="On")
            at = c.get(D, "EQUATORIAL_EOD_COORD")
            c.set(D, "EQUATORIAL_EOD_COORD", RA=float(at["RA"]), DEC=float(at["DEC"]) - 1)
            c.pump(1)
        c.set(D, "ALIGNLIST", ALIGNWRITEFILE="On")
        c.pump(1)
        self.track(False)
        for prop, item in was.items():
            if item:
                c.set(D, prop, **{item: "On"})
        if not (min(self.points()) >= 1 and self.synced() and file.exists()):
            raise hometest.Failed(f"no alignment to clear was made: points {self.points()}, sync {self.synced()}, file {file.exists()}: "
                                  f"{[m for m in c.messages[-60:] if 'dispatch' not in m and 'read_eqmod' not in m][-4:]}")

    def close(self):
        """No alignment of the test's left, whatever happened, and the driver's own settings as they were."""
        try:
            if self.on() and (any(self.points()) or self.synced()):
                self.c.set(D, "SYNCMANAGE", SYNCCLEARDELTA="On")
                self.c.set(D, "ALIGNLIST", ALIGNLISTCLEAR="On")
                self.c.set(D, "ALIGNMENT_POINTSET_ACTION", CLEAR="On")
                self.c.set(D, "ALIGNMENT_POINTSET_COMMIT", ALIGNMENT_POINTSET_COMMIT="On")
        except Exception as e:
            self.say(f"the test's alignment may be left in the driver: {e}")
        super().close()
        folder = getattr(self, "folder", None)
        if folder and (folder / "indi-before").exists():
            if (self.home_folder / "AlignData.xml").exists():
                shutil.move(self.home_folder / "AlignData.xml", folder / "AlignData.xml")
            settings = folder / "indi-before" / "EQMod Mount_config.xml"
            if settings.exists():
                shutil.copy2(settings, self.home_folder / settings.name)
        if self.sim:
            shutil.copy2(self.work / "server.log", folder / "server.log") if folder else None
            shutil.rmtree(self.work)


if __name__ == "__main__":
    sys.exit(hometest.main(kind=LeadTest, about=__doc__))
