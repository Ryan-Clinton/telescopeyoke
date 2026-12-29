#!/usr/bin/env python3
"""EQMod stopped during a guide pulse (C4 of docs/development/ekos-sky-test.md): once told to stop, the mount has to stay stopped.

    ./ty pulsetest --sim [--driver FILE]    on EQMod's own pretend mount
    ./ty pulsetest --check                  what a real one needs, looked at; nothing moves
    ./ty pulsetest --fault                  THE MOUNT MOVES: the driver without the mend, which should run on after the stop
    ./ty pulsetest                          THE MOUNT MOVES: the mended driver, which should not
    ./ty pulsetest --track-off [--fault]    THE MOUNT MOVES: the same, with tracking turned off during the pulse in place of a stop;
                                            then two west pulses, the second before the first has ended, and a stop
    ./ty pulsetest --parking [--fault]      THE MOUNT MOVES: tracking turned on while it parks, from 3° away on both axes; it has to park all the same

From home, twice: tracking, a guide pulse of 1.5 s, the driver's own stop sent during it, ten seconds of counts. A west pulse first, then
a north one. Then parked. In the driver without the mend the pulse's timer goes on after the stop, and starts RA again when it ends. The
mount has to be served by the build under test (./ty indimount serve, `eqmod_driver` in config.toml) and stand parked at home.
About a minute. Kept in DATA/cache/hometest/TIME/log.json, as hometest.py's.
"""
import sys
from datetime import datetime

import hometest
from hometest import D

PULSE_MS = 1500
WATCH = 10                      # readings of a second each after the stop
CREEP = 100                     # counts: more than this in the watch is RA running (tracking is about 105 a second)


class Pulse(hometest.Test):
    fault = track_off = False
    title = "Stopped during a guide pulse: a mend in INDI's EQMod driver"
    opening = ["STOPPED DURING A GUIDE PULSE", "Told to stop part way through a guide pulse, the mount has to stay stopped."]
    proved = ["✓ Stopped during a west pulse and a north one: both counts stood still for ten seconds"]
    owed = "• Not tested: other mounts"
    words = {                       # made to be recorded: a listener who knows nothing of it can tell what is happening
        "hello": "Hold the phone to the R A motor. This is part two of two, with the mended driver. It is the same test. "
                 "When you hear the word stop, the motor should go quiet, and stay quiet.",
        "west": "Test one, a west guide pulse. The R A motor starts tracking after this. Quiet, please.",
        "north": "Test two, a north guide pulse. The R A motor starts tracking again, and the other motor will give one short nudge. Quiet, please.",
        "stop": "Stop.",
        "ran on": "The mount was told to stop, but its counts show that the R A motor is still running. That is the fault. I am stopping it properly now.",
        "stayed": "The mount's counts show that both motors stopped, and have stayed stopped.",
        "done": "That is the end of the whole test. The mount is parked at home. You can stop recording, and go in.",
        "failed": "That did not go as it should. The mount is being stopped. The test is over."}
    old = {
        "hello": f"Hold the phone to the R A motor. This is a test of INDI's E Q Mod driver, on a Sky-Watcher E Q 3 mount, on {datetime.now():%-d %B %Y}. "
                 "The R A motor is the one that follows the stars. It will be tracking, a short guide pulse is sent, and during that pulse the mount is told "
                 "to stop. The motor should then stay stopped. This is part one of two, with the driver as it was, before it was mended. "
                 "In the first test, the motor is expected to run on after the word stop.",
        "done": "Part one is done, and the mount is parked at home. Keep recording, and stay there. I am changing to the mended driver. "
                "Part two starts in about half a minute."}
    off = {                         # --track-off: what is said differently
        "hello": "Listen to the R A motor. This is part two of two, with the mended driver. It is the same test. "
                 "When you hear the words tracking off, the motor should go quiet, and stay quiet.",
        "stop": "Tracking off.",
        "two": "Test three, two west guide pulses, the second before the first has ended, and then a stop. The R A motor starts tracking again. Quiet, please.",
        "stop two": "Stop.",
        "ran on two": "The mount was told to stop, but its counts show that the R A motor is still running. That is the fault. I am stopping it properly now.",
        "ran on": "Tracking was turned off, but the mount's counts show that the R A motor is still running. That is the fault. I am stopping it properly now.",
        "done": "That is the end of the whole test. The mount is parked at home. You can go."}
    off_old = {
        "hello": "Listen to the R A motor, the one that follows the stars. It will be tracking, a short guide pulse is sent, and during that pulse "
                 "tracking is turned off. The motor should then stay stopped. This is part one of two, with the driver before it was mended. "
                 "In the first test, the motor is expected to run on after the words tracking off.",
        "done": "Part one is done, and the mount is parked at home. Stay there. I am changing to the mended driver. Part two starts in about a minute."}

    def ready(self):
        return [w for w in super().ready() if "no button" not in w]

    def pulse(self, key, name, way, other, twice=False):
        off = self.track_off and not twice
        self.aloud(key)
        self.track(True)
        a, b = self.counts(1), self.counts(3)               # long enough for an ear to know the sound
        self.step(f"Tracking before the {key} pulse", a[0] != b[0], f"{a} {b}")
        self.m.may_move()
        for _ in range(1 + twice):
            self.c.set(D, name, **{way: PULSE_MS, other: 0})
            self.c.pump(0.4)
        busy = self.c.props[(D, name)]["state"]
        if off:
            self.c.set(D, "TELESCOPE_TRACK_STATE", TRACK_OFF="On")
        else:
            self.c.set(D, "TELESCOPE_ABORT_MOTION", ABORT="On")
        self.step(f"{'Tracking turned off' if off else 'Stop sent'} during the {key} pulse", busy == "Busy", busy)
        self.aloud("stop two" if twice else "stop")                                  # as it is sent; the motors slow to a stop while it is said
        seen = [self.counts(1) for _ in range(WATCH)]
        moved = [max(x) - min(x) for x in zip(*seen)]
        said = self.c.get(D, "TELESCOPE_TRACK_STATE", "TRACK_ON")
        self.aloud(("ran on two" if twice else "ran on") if moved[0] > CREEP else "stayed" if moved == [0, 0] else "failed")     # by the counts, whichever driver it is
        self.m.stop()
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
        if self.track_off:
            self.pulse("two", "TELESCOPE_TIMED_GUIDE_WE", "TIMED_GUIDE_W", "TIMED_GUIDE_E", twice=True)
        self.parked(True)
        at = self.counts(1)
        self.step("Parked at home", self.near(at, self.home), str(at))
        self.aloud("done")


class Parking(Pulse):
    title = "Tracking turned on while parking: a mend in INDI's EQMod driver"
    opening = ["TRACKING TURNED ON WHILE PARKING", "Asked to track on its way home, the mount has to park all the same."]
    proved = ["✓ Tracking turned on while parking: refused, and the mount parked at home"]
    words = {
        "park": "Parking now.",
        "given up": "The mount says it is tracking, but its counts stand still, and it never finished parking. That is the fault. I am parking it properly now.",
        "went on": "The mount refused to track, and has parked at home.",
        "failed": "That did not go as it should. The mount is being stopped. The test is over."}
    words = {**words, "hello": "This is part two of two, with the mended driver. It is the same test. The telescope turns three degrees away from home on both axes. "
                               "Then it parks, and on the way it is told to track. It should refuse, and finish parking.",
             "done": "That is the end of the whole test. The mount is parked at home."}
    old = {"hello": "This is a test of parking, on a Sky-Watcher E Q 3 mount. This is part one of two, with INDI's E Q Mod driver as it is now. "
                    "The telescope turns three degrees away from home on both axes. Then it parks, and on the way it is told to track.",
           "done": "Part one is done, and the mount is parked at home. I am changing to the mended driver. Part two starts in about a minute."}

    def run(self):
        self.aloud("hello")
        self.parked(False)
        self.track(False)
        for axis in (hometest.RA, hometest.DEC):
            self.slew(axis, 3)
            self.m.stop()
        self.still("Standing 3° from home on both axes")
        self.aloud("park")
        self.m.may_move()
        self.c.set(D, "TELESCOPE_PARK", PARK="On")
        self.c.pump(0.7)
        busy = self.c.props[(D, "TELESCOPE_PARK")]["state"]
        self.c.set(D, "TELESCOPE_TRACK_STATE", TRACK_ON="On")
        self.step("Tracking asked for while parking", busy == "Busy", busy)
        self.c.pump(12)
        a, b = self.counts(1), self.counts(3)
        park, said = self.c.props[(D, "TELESCOPE_PARK")]["state"], self.c.get(D, "TELESCOPE_TRACK_STATE", "TRACK_ON")
        detail = f"park {park}, tracking said to be {said}, counts {a} {b}"
        if self.fault:
            self.step("The fault: parking given up, said to track, standing still", park == "Busy" and said == "On" and a == b, detail)
            self.aloud("given up")
            self.m.stop()
            self.parked(True)
        else:
            self.step("Parked all the same, and not said to track", park == "Ok" and said != "On" and a == b, detail)
            self.aloud("went on")
        at = self.counts(1)
        self.step("Parked at home", self.near(at, self.home), str(at))
        self.aloud("done")


def main(argv):
    kind = Pulse
    if "--parking" in argv:
        kind = Parking
        argv.remove("--parking")
    if "--fault" in argv:
        Pulse.fault = True
        Pulse.words, Parking.words = {**Pulse.words, **Pulse.old}, {**Parking.words, **Parking.old}
        argv.remove("--fault")
    if "--track-off" in argv:
        Pulse.track_off = True
        Pulse.words = {**Pulse.words, **Pulse.off, **(Pulse.off_old if Pulse.fault else {})}
        Pulse.title = "Tracking turned off during a guide pulse: a mend in INDI's EQMod driver"
        Pulse.opening = ["TRACKING TURNED OFF DURING A GUIDE PULSE", "Told to stop tracking part way through a guide pulse, the mount has to stay stopped."]
        argv.remove("--track-off")
    if "--driver" in argv:
        i = argv.index("--driver")
        if "--sim" not in argv or i + 1 == len(argv):
            raise SystemExit("--driver FILE goes with --sim: the real mount's build is eqmod_driver in config.toml")
        Pulse.driver = argv[i + 1]
        del argv[i:i + 2]
    return hometest.main(argv, kind=kind, about=__doc__)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
