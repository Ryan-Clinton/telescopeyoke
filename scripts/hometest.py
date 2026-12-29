#!/usr/bin/env python3
"""The test of EQMod's "this is home" button (C2, steps 2 to 6, of docs/development/ekos-sky-test.md), start to finish in one go, said
aloud and filmed.

    ./ty hometest --sim                 on EQMod's own pretend mount
    ./ty hometest --sim --film NAME     the same, filmed: the rehearsal
    ./ty hometest --check               what a real one needs, looked at; nothing moves
    ./ty hometest --film NAME           THE MOUNT MOVES: a few degrees each way from home, and back

The button is pressed about 4 degrees from home: both counts must become home's and the tube must stay still. It is then pressed whenever it
must refuse (parked, tracking, during a slew of each axis, just as each starts). Then the mount is driven back to where it began, to the
step, home set again there, and parked.

A real run says what it is for: `--offer NAME --go "the owner's words"` for something offered to another project, which does not start until
what it has to bring back is settled and the person it needs has said go (./ty offer test NAME); or `--not-for-offer "why"`, which starts at once
and never counts as proof (docs/development/offering-upstream.md, "Before a test on the real kit"). So for pulsetest.py and leadtest.py.

Everything that can be done beforehand is: the phrases made, the mount and the camera asked. Then the film starts, and nothing waits for
anyone. The mount has to be served by the build under test (./ty indimount serve, `eqmod_driver` in config.toml) and stand parked at home.
In DATA/cache/hometest/TIME/: log.json, every figure and all the driver said; with a film, plan.json for ./ty stream film.
"""
import argparse
import json
import re
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

import config
import indimount
import mount
import offer
import records
import reolink
import voice

D, RA, DEC = indimount.DEVICE, indimount.RA, indimount.DEC
NEAR = 50                       # counts, about 14 arcseconds: at a place
SAY = {
    "hello": "This is a test of a new button, on a real telescope mount. The button tells the mount: this is home.",
    "parked": "First, the mount is parked. The button must refuse.",
    "ra": "Now, away from home. Turning the first axis, three degrees.",
    "dec": "Turning the second axis, three degrees.",
    "watch": "Now watch the telescope. It must not move. Setting home, in three. Two. One.",
    "set": "Home is set, and no motor was started.",
    "next": "Next, the button must refuse, whenever the mount is moving.",
    "tracking": "Following the stars.",
    "slew ra": "Turning the first axis.",
    "starting ra": "Just as the first axis starts.",
    "slew dec": "Turning the second axis.",
    "starting dec": "Just as the second axis starts.",
    "refused": "Refused. That is right.",
    "back": "Going back to where it began.",
    "again": "It is back where it began. Setting home here.",
    "right": "Home is right.",
    "done": "Every check passed. The mount is parked at home.",
    "failed": "A check failed. Stopping here.",
}


class Failed(Exception):
    pass


class Test:
    words = SAY
    title = "“This is home”: a new button in INDI's EQMod driver"
    opening = ["“THIS IS HOME”", "A mount only knows where it points by counting from home. This new button tells it: home is where you are now.",
               "Pressed away from home, the numbers must change and the telescope must not move."]
    proved = ["✓ Pressed about 4° from home: both counts read home, and no motor was started",
              "✓ Refused all six times it should: parked, tracking, and as each axis turns or starts",
              "✓ Driven back to where it began, and home set again there"]
    driver = None                   # of the pretend mount: another build than config.toml's
    owed = "• Still to test: the mount switched off and on, its lead pulled, and a night under the stars"

    def __init__(self, sim, volume=1.0):
        self.sim, self.volume, self.server = sim, volume, None
        self.said, self.voice, self.results, self.notes = [], [], [], []
        self.link()
        self.c.pump(1)
        self.turn = int(float(self.c.wait_for(D, "STEPPERS")["items"]["DESteps360"]))
        self.home = (8388608, 8388608 + self.turn // 4)

    def link(self):
        """The mount, its handset and the client: self.m, .h and .c."""
        if self.sim:
            site = config.example()["site"]
            driver = self.driver or config.load()["mount"].get("eqmod_driver") or "indi_eqmod_telescope"
            self.server, self.c = indimount.simulated(say=self.say, driver=driver)
            self.h = indimount.IndiHandset(self.c, lambda: mount.true_sidereal(site), site=(site["latitude"], site["longitude"]))
            self.h.simulation_ok = True
            self.h.set_site(site["latitude"], site["longitude"])
            self.m = mount.Mount(handset=self.h, watch=False)
        else:
            self.m = mount.Mount(watch=False)
            self.h, self.c = self.m.s, self.m.s.c

    def say(self, words):
        self.said.append([time.time(), words])
        print(time.strftime("%H:%M:%S"), words, flush=True)

    def aloud(self, key):
        self.say(f"ALOUD: {self.words[key]}")
        self.voice.append([time.time(), self.words[key]])
        voice.say(self.words[key], self.volume)

    def note(self, words):
        """A line of the test's own in the video's panel, beside the conversation (the owner, 28 December 2026: it was empty)."""
        self.notes.append([time.time(), words])

    def step(self, title, good, detail, plain=None):
        """A check: kept, and the end of the test when it fails. `plain`: what the video's panel says of it, for the title."""
        self.note((plain or title + ".") if good else f"FAILED: {title}.")
        self.say(f"  {'ok  ' if good else 'FAIL'} {title}: {detail}")
        self.results.append([time.time(), title, bool(good)])
        if not good:
            raise Failed(title)

    def counts(self, wait=0.6):
        self.c.pump(wait)
        return tuple(int(x) for x in indimount.counts_of(self.c))

    def near(self, a, b):
        return all(abs(x - y) <= NEAR for x, y in zip(a, b))

    def park_position(self):
        at = self.c.get(D, "TELESCOPE_PARK_POSITION")
        return tuple(int(float(at[k])) for k in ("PARK_RA", "PARK_DEC"))

    def sent(self, since, letter):
        """The commands of one kind the driver has sent to the motors since then."""
        return [x for x in self.c.messages[since:] if re.search(r'dispatch_command: ":' + letter, x)]

    def answer(self):
        """The button's own answer; what it says in between (Idle, as another command arrives) is not it."""
        p, end = self.c.props[(D, "TELESCOPE_HOME")], time.monotonic() + 6
        while p["state"] not in ("Ok", "Alert") and time.monotonic() < end:
            self.c.pump(0.1)
        self.c.pump(0.6)
        return p["state"]

    def press(self):
        """(the answer, where the driver's messages stood before it)."""
        since = len(self.c.messages)
        self.c.props[(D, "TELESCOPE_HOME")]["state"] = "Sent"
        self.c.set(D, "TELESCOPE_HOME", SET="On")
        return self.answer(), since

    def still(self, title):
        seen = [self.counts(0.8) for _ in range(3)]
        self.step(title, len(set(seen)) == 1, str(seen))
        return seen[-1]

    def parked(self, on):
        self.m.may_move()
        word = "PARK" if on else "UNPARK"
        self.c.set(D, "TELESCOPE_PARK", **{word: "On"})
        self.c.pump(1)
        end = time.monotonic() + 90
        while self.c.props[(D, "TELESCOPE_PARK")]["state"] == "Busy" or self.c.get(D, "TELESCOPE_PARK", word) != "On":
            self.m.still_allowed()
            if time.monotonic() > end:
                raise Failed(f"{word.lower()} not done in 90 s")
            self.c.pump(0.3)

    def track(self, on):
        if on:
            self.m.may_move()
        self.c.set(D, "TELESCOPE_TRACK_STATE", **{"TRACK_ON" if on else "TRACK_OFF": "On"})
        self.c.pump(1)

    def slew(self, axis, degrees, rate=1.0):
        self.m.may_move()
        i = 0 if axis == RA else 1
        began, end = self.counts()[i], time.monotonic() + 20
        self.h._rate(axis, rate)
        while abs(self.counts(0.1)[i] - began) < degrees * self.turn / 360:
            self.m.still_allowed()
            if time.monotonic() > end:
                raise Failed("the axis did not turn as far as asked in 20 s")

    def go(self, place):
        """To a place by its counts: parked there, then unparked, not tracking."""
        self.c.set(D, "TELESCOPE_PARK_POSITION", PARK_RA=place[0], PARK_DEC=place[1])
        self.c.pump(1)
        if self.park_position() != tuple(place):
            raise Failed(f"park position not taken: {self.park_position()}")
        self.parked(True)
        self.parked(False)
        self.track(False)

    def refuses(self, title, state, since, more=True, detail=""):
        self.step(title, state == "Alert" and not self.sent(since, "E") and more, f"{state} {detail}")
        self.aloud("refused")

    def log_commands(self):
        """The driver's commands to the motors into its log, which the checks read."""
        self.c.set(D, "DEBUG", ENABLE="On")
        self.c.pump(1.5)
        for prop in ("DEBUG_LEVEL", "LOGGING_LEVEL"):
            meta = (self.c.props.get((D, prop)) or {}).get("meta", {})
            serial = [k for k, v in meta.items() if v.get("label") == "Serial Port"]
            if serial:
                self.c.set(D, prop, **{serial[0]: "On"})
        self.c.pump(1.5)
        if not self.sent(0, "j"):
            raise SystemExit("the driver's commands are not in its log, so nothing could be judged: not started")

    def ready(self):
        """What is wrong before it starts, in words; [] when nothing is."""
        wrong = []
        if self.c.get(D, "TELESCOPE_HOME", "SET") is None:
            wrong.append("this driver has no button to set home: is eqmod_driver the build under test?")
        if self.c.get(D, "TELESCOPE_PARK", "PARK") != "On":
            wrong.append("the mount is not parked")
        if not self.near(self.counts(), self.home):
            wrong.append(f"the counts are not home's: {self.counts()}, home {self.home}")
        return wrong

    def about(self):
        return {"driver": self.c.get(D, "DRIVER_INFO", "DRIVER_VERSION"), "mount": self.c.get(D, "MOUNTINFORMATION", "MOUNT_TYPE"),
                "motors": self.c.get(D, "MOUNTINFORMATION", "MOTOR_CONTROLLER"), "pretend": self.sim}

    def run(self):
        c, home = self.c, self.home
        self.aloud("hello")
        self.note(f"Counts now: {self.counts()[0]} and {self.counts()[1]}. That is home.")
        self.aloud("parked")
        a = self.counts()
        state, n = self.press()
        b = self.counts()
        self.refuses("Pressed while parked: refused", state, n, b == a and c.get(D, "TELESCOPE_PARK", "PARK") == "On", f"{a} {b}")
        self.parked(False)
        self.track(False)

        self.note("Turning the first axis 3° away from home.")
        self.aloud("ra")
        self.slew(RA, 3)
        self.m.stop()
        self.still("First axis stopped, 3° from home")
        self.note("Turning the second axis 3°.")
        self.aloud("dec")
        self.slew(DEC, 3)
        self.m.stop()
        away = self.still("Second axis stopped, 3° from home")
        self.track(False)

        self.note("About to press the button here, away from home.")
        self.aloud("watch")
        before = self.counts(0.2)
        state, n = self.press()
        after = self.counts(1.5)
        self.step("Pressed: both counts read home, no motor started",
                  state == "Ok" and after == home and len(self.sent(n, "E")) == 2 and not self.sent(n, "J"),
                  f"{state}, {before} -> {after}, set {len(self.sent(n, 'E'))}, motor starts {len(self.sent(n, 'J'))}")
        self.aloud("set")
        began = tuple(2 * h - w for h, w in zip(home, away))        # where it stood at first, in the new counts

        self.aloud("next")
        self.note("Tracking on.")
        self.aloud("tracking")
        self.track(True)
        a = self.counts(1)
        state, n = self.press()
        b, d = self.counts(1.5), self.counts(1.5)
        self.refuses("Pressed while tracking: refused, tracking goes on", state, n, a[0] != b[0] != d[0], f"{a[0]} {b[0]} {d[0]}")
        self.track(False)
        for axis, key, name in ((RA, "ra", "first"), (DEC, "dec", "second")):
            self.note(f"The {name} axis turning.")
            self.aloud(f"slew {key}")
            self.slew(axis, 0.6, -1.0)
            state, n = self.press()
            self.m.stop()
            self.refuses(f"Pressed as the {name} axis turns: refused", state, n)
            self.track(False)
            self.note("The button and the motor's start sent together.")
            self.aloud(f"starting {key}")
            self.m.may_move()
            n = len(c.messages)
            c.props[(D, "TELESCOPE_HOME")]["state"] = "Sent"
            way = ("TELESCOPE_MOTION_WE", "MOTION_WEST") if axis == RA else ("TELESCOPE_MOTION_NS", "MOTION_NORTH")
            # Both in one packet, so that the button reaches the driver as the motor is being started.
            c._send("".join(f'<newSwitchVector device="{D}" name="{prop}"><oneSwitch name="{item}">On</oneSwitch></newSwitchVector>'
                            for prop, item in (way, ("TELESCOPE_HOME", "SET"))))
            state = self.answer()
            self.m.stop()
            self.c.pump(0.5)
            log = " ".join(c.messages[n:])
            self.refuses(f"Pressed just as the {name} axis starts: refused", state, n,
                         "Starting" in log and "Home can only be set while" in log)
            self.track(False)

        self.note("Driving back to where it began.")
        self.aloud("back")
        self.go(began)
        a = self.counts()
        self.step("Back where it began", self.near(a, began), f"{a}, wanted {began}")
        self.aloud("again")
        state, n = self.press()
        b = self.counts(1.5)
        self.step("Pressed there: home and the park position are right", state == "Ok" and b == home == self.park_position(),
                  f"{state}, {b}, park {self.park_position()}")
        own = (home[0] + 10000, home[1] - 10000)
        c.set(D, "TELESCOPE_PARK_POSITION", PARK_RA=own[0], PARK_DEC=own[1])
        c.pump(1)
        state, n = self.press()
        self.step("Pressed again at home: nothing changes", state == "Ok" and not self.sent(n, "E") and self.park_position() == own,
                  f"{state}, park {self.park_position()}")
        c.set(D, "TELESCOPE_PARK_POSITION", PARK_RA=home[0], PARK_DEC=home[1])
        c.pump(1)
        self.aloud("right")
        self.parked(True)
        a = self.counts(1)
        self.step("Parked at home", self.park_position() == home and self.near(a, home), f"{a}")
        self.aloud("done")

    def close(self):
        try:
            self.c.set(D, "DEBUG", DISABLE="On")
        except Exception as e:
            self.say(f"the driver's log level was not put back: {e}")
        if self.server:
            self.server.terminate()
            self.server.wait(10)


class Film:
    """seccam.py filming beside the test. The imaging lock on the camera's lights is lifted for it (night vision is infrared), then put back."""

    def __init__(self, name):
        self.folder, self.log = config.DATA / "gearcam" / name, config.DATA / "cache" / "hometest-film.log"
        self.lock = reolink.LOCK.read_text() if reolink.LOCK.exists() else None
        reolink.LOCK.unlink(missing_ok=True)
        with open(self.log, "w") as log:
            self.run = subprocess.Popen([sys.executable, str(config.SRC / "seccam.py"), "record", name, "--minutes", "30"], stdout=log,
                                        stderr=subprocess.STDOUT, start_new_session=True)
        film, end = self.folder / "original.mkv", time.monotonic() + 60
        while not (film.exists() and film.stat().st_size > 200_000):
            if self.run.poll() is not None or time.monotonic() > end:
                self.stop()
                raise SystemExit("the camera is not filming, so nothing was started: " + self.log.read_text()[-400:])
            time.sleep(0.5)

    def stop(self):
        if self.run.poll() is None:
            self.run.send_signal(signal.SIGINT)
            try:
                self.run.wait(timeout=40)
            except subprocess.TimeoutExpired:
                self.run.kill()
        if self.lock is not None:
            reolink.LOCK.write_text(self.lock)
            with reolink.Camera() as cam:
                cam.set_lights(spotlight=False, ir="Off")
        return self.run.returncode == 0


def film_late(film, laptop, laptop_began, asked, spoken):
    """Seconds from asking the camera for its film to the film's first moment, by the laptop's voice in both: where each phrase it played
    is heard in the film. 0.94 on 28 December 2026, the figure used when the camera heard too little to tell."""
    def loudness(path):
        raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "fatal", "-i", str(path), "-vn", "-f", "s16le", "-ac", "1", "-ar", "8000", "-"],
                             capture_output=True).stdout
        x = np.frombuffer(raw[:len(raw) // 160 * 160], dtype=np.int16).astype(float).reshape(-1, 80)
        return np.sqrt((x ** 2).mean(axis=1))                               # 100 a second

    def level(x):
        return (x - x.mean()) / (x.std() + 1e-9)
    heard, played, found = loudness(film), loudness(laptop), []
    for t, _, lasts in spoken:
        i, n, j = int((t - laptop_began) * 100), int(lasts * 100), int((t - asked) * 100)
        if lasts < 2 or i < 0 or i + n > len(played):
            continue
        a = level(played[i:i + n])
        fits = [(float(a @ level(heard[j - k:j - k + n])) / n, k / 100) for k in range(-50, 301, 2) if 0 <= j - k and j - k + n <= len(heard)]
        if fits and max(fits)[0] > 0.7:
            found.append(max(fits)[1])
    return round(float(np.median(found)), 2) if len(found) >= 3 else 0.94


def plan(test, folder, name, good):
    """The plan of the video, for ./ty stream film: the whole take, nothing cut."""
    where = config.DATA / "gearcam" / name
    film = json.loads((where / "film.json").read_text())
    first, about = film["files"][0], test.about()

    def clock(t):
        return datetime.fromtimestamp(t).strftime("%H:%M:%S.%f")[:-3]
    lasting = [[t, words, voice.length(words)] for t, words in test.voice]
    began, length = first["asked"], first["video"]
    if film.get("laptop"):
        began += film_late(where / first["file"], where / "laptop.wav", film["laptop"]["started"], first["asked"], lasting)
    build = Path(config.load()["mount"].get("eqmod_driver") or "").parent.name.rpartition("-")[2]      # .../candidate-COMMIT/
    exact = (f"INDI EQMod {about['driver']}{f', our commit {build}' if build else ''}, on {'a PRETEND mount' if test.sim else 'a Sky-Watcher ' + str(about['mount'])}. "
             f"{datetime.now():%d %B %Y}.")
    out = {"film": str(where / first["file"]), "date": f"{datetime.fromtimestamp(first['asked']):%Y-%m-%d}", "starts": clock(began),
           "turn": 180, "title": test.title,
           "pieces": [{"card": [*test.opening, exact], "seconds": 10},
                      {"from": clock(began + 2), "to": clock(began + length - 1)},
                      {"card": ["EVERY CHECK PASSED" if good else "IT DID NOT PASS", *(test.proved if good else []),
                                *[f"• Failed: {title}" for _, title, ok in test.results if not ok], test.owed, exact], "seconds": 14}],
           "spoken": [[clock(t), words, round(lasts, 2)] for t, words, lasts in lasting]}   # what is said aloud is the subtitles: once on the picture (the owner, 28 December 2026)
    # The camera's own sound only: it heard the laptop, and the two together are an echo (the owner, 28 December 2026).
    records.write(folder / "plan.json", out)
    return folder / "plan.json"


def main(argv=None, kind=Test, about=__doc__):
    p = argparse.ArgumentParser(description=about, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sim", action="store_true")
    p.add_argument("--check", action="store_true")
    p.add_argument("--film", metavar="NAME")
    p.add_argument("--offer", metavar="NAME", help="what is offered to another project that this run is proof for")
    p.add_argument("--go", metavar="WORDS", help="with --offer: what the owner typed, once told what the run has to bring back")
    p.add_argument("--shot", metavar="PICTURE", help="with --offer, where it is filmed: what the camera sees now, looked at")
    p.add_argument("--not-for-offer", metavar="WHY", help="a run for our own figures: it can never be given as proof")
    p.add_argument("--volume", type=float, default=1.0, help="of the voice, 0 to 1")
    args = p.parse_args(argv)
    if not voice.ready(kind.words.values()):
        raise SystemExit("the voice is not installed (scripts/voice.py)")
    purpose = {}
    if not args.sim and (args.offer or args.not_for_offer or not args.check):
        try:
            purpose = offer.for_what(args.offer, args.go, args.not_for_offer, config.load()["mount"].get("eqmod_driver") or "indi_eqmod_telescope", args.film, args.shot)
        except offer.Refused as problem:
            raise SystemExit(str(problem)) from problem
        if "not_for_offer" in purpose:
            print("NOT FOR AN OFFER: tell the owner, before it is over, that this run can't be used as proof.", flush=True)
    test, film, good, filmed = kind(args.sim, args.volume), None, False, None
    folder = config.DATA / "cache" / "hometest" / (time.strftime("%Y%m%d-%H%M%S") + ("-sim" if args.sim else ""))
    try:
        if args.sim:                            # the pretend one starts elsewhere
            test.go(test.home)
            test.parked(True)
        wrong = test.ready()
        test.say(json.dumps(test.about()))
        if wrong or args.check:
            print("\n".join(f"NOT ready: {w}" for w in wrong) or "ready")
            return 1 if wrong else 0
        test.log_commands()
        folder.mkdir(parents=True)
        test.folder = folder
        if args.film:
            film = Film(args.film)
            test.say("filming")
        try:
            with test.m.stopped_if_it_fails():
                test.run()
            good = True
        except Failed as e:
            test.say(f"stopped: {e}")
            test.aloud("failed")
        if film:
            time.sleep(3)
    finally:
        if film:
            filmed = film.stop()
        test.close()
        if folder.exists():
            (folder / "log.json").write_text(json.dumps({"passed": good, "for": purpose, "said": test.said, "results": test.results,
                                                         "driver_log": test.c.messages}, indent=0))
    test.say(f"{'ALL PASSED' if good else 'NOT PASSED'}: {sum(r[2] for r in test.results)} checks, kept in {folder}")
    if film:
        test.say(f"video: ./ty stream film {plan(test, folder, args.film, good)}" if filmed else f"the FILM is not good: {film.log}")
    return 0 if good and filmed is not False else 1


if __name__ == "__main__":
    sys.exit(main())
