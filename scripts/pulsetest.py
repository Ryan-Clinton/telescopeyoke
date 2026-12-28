#!/usr/bin/env python3
"""EQMod stopped during a guide pulse (C4 of docs/development/ekos-sky-test.md): once told to stop, the mount has to stay stopped.

    ./ty pulsetest --sim [--driver FILE]    on EQMod's own pretend mount
    ./ty pulsetest --check                  what a real one needs, looked at; nothing moves
    ./ty pulsetest --fault                  THE MOUNT MOVES: the driver without the mend, which should run on after the stop
    ./ty pulsetest                          THE MOUNT MOVES: the mended driver, which should not

From home, twice: tracking, a guide pulse of 1.5 s, the driver's own stop sent during it, ten seconds of counts. A west pulse first, then
a north one. Then parked. In the driver without the mend the pulse's timer goes on after the stop, and starts RA again when it ends. The
mount has to be served by the build under test (./ty indimount serve, `eqmod_driver` in config.toml) and stand parked at home.
About a minute. Kept in DATA/cache/hometest/TIME/log.json, as hometest.py's.
"""
import sys

import hometest
from hometest import D

PULSE_MS = 1500
WATCH = 10                      # readings of a second each after the stop
CREEP = 100                     # counts: more than this in the watch is RA running (tracking is about 105 a second)


class Pulse(hometest.Test):
    fault = False
    title = "Stopped during a guide pulse: a mend in INDI's EQMod driver"
    opening = ["STOPPED DURING A GUIDE PULSE", "Told to stop part way through a guide pulse, the mount has to stay stopped."]
    proved = ["✓ Stopped during a west pulse and a north one: both counts stood still for ten seconds"]
    owed = "• Not tested: other mounts"
    words = {"hello": "This is the mended driver. Listen to the motors. Told to stop during a guide pulse, when you hear the word stop, they should go quiet and stay quiet.",
             "west": "West pulse. The motor is starting. Listen.", "north": "North pulse. The motor is starting. Listen.",
             "stop": "Stop.", "over": "That one is over.",
             "done": "That is the end of the whole test. The mount is parked. You can go in.", "failed": "That did not go as it should. The mount is stopped."}

    def ready(self):
        return [w for w in super().ready() if "no button" not in w]

    def pulse(self, key, name, way, other):
        self.aloud(key)
        self.track(True)
        a, b = self.counts(1), self.counts(3)               # long enough for an ear to know the sound
        self.step(f"Tracking before the {key} pulse", a[0] != b[0], f"{a} {b}")
        self.m.may_move()
        self.c.set(D, name, **{way: PULSE_MS, other: 0})
        self.c.pump(0.4)
        busy = self.c.props[(D, name)]["state"]
        self.c.set(D, "TELESCOPE_ABORT_MOTION", ABORT="On")
        self.step(f"Stop sent during the {key} pulse", busy == "Busy", busy)
        self.aloud("stop")                                  # as it is sent; the motors slow to a stop while it is said
        seen = [self.counts(1) for _ in range(WATCH)]
        moved = [max(x) - min(x) for x in zip(*seen)]
        self.m.stop()
        self.aloud("over")
        said = self.c.get(D, "TELESCOPE_TRACK_STATE", "TRACK_ON")
        detail = f"RA {moved[0]} and Dec {moved[1]} counts in {WATCH} s, tracking said to be {said}: {seen}"
        if self.fault and key == "north":       # only RA's own pulses have the timer that starts it again
            self.step("After the north pulse, without the mend", True, detail)
        elif self.fault:
            self.step(f"The fault: RA ran on after the stop, {key} pulse", moved[0] > CREEP, detail)
        else:
            self.step(f"Stayed stopped after the {key} pulse", moved == [0, 0] and said != "On", detail)

    def run(self):
        self.aloud("hello")
        self.parked(False)
        self.pulse("west", "TELESCOPE_TIMED_GUIDE_WE", "TIMED_GUIDE_W", "TIMED_GUIDE_E")
        self.pulse("north", "TELESCOPE_TIMED_GUIDE_NS", "TIMED_GUIDE_N", "TIMED_GUIDE_S")
        self.parked(True)
        at = self.counts(1)
        self.step("Parked at home", self.near(at, self.home), str(at))
        self.aloud("done")


def main(argv):
    if "--fault" in argv:
        Pulse.fault = True
        Pulse.words = {**Pulse.words, "hello": "This is the old driver, part one of two. Listen to the first motor. In the west pulse, "
                                               "when you hear the word stop, it should wrongly run on.",
                       "done": "Part one is done. Stay there. Part two, the mended driver, starts in about a minute."}
        argv.remove("--fault")
    if "--driver" in argv:
        i = argv.index("--driver")
        if "--sim" not in argv or i + 1 == len(argv):
            raise SystemExit("--driver FILE goes with --sim: the real mount's build is eqmod_driver in config.toml")
        Pulse.driver = argv[i + 1]
        del argv[i:i + 2]
    return hometest.main(argv, kind=Pulse, about=__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
