"""The two parts of a real session on a new mount driver that no other command measures (S8 of docs/development/ekos-sky-test.md):

    ./ty sessiontest sync         tracking on stars: the driver is told where a plate solve says it is, once, and what it then
                                  reports is read back; then the sync is cleared, and what it reports is what it was
    ./ty sessiontest reconnect    parked at home: disconnected and connected again; still parked, the counts as before

The rest of the session is ./ty mount goto NAME --solve, ./ty phd2 guide --minutes 15 and ./ty mount home. Moves nothing: a sync
changes what the driver reports, not where the tube is, and it is cleared whatever happens. The figures are kept in
DATA/cache/hometest/TIME-session-PART.json.
"""
import argparse
import json
import math
import sys
import time

import config
import hometest
import leadtest

D = hometest.D
SOLVED_WITHIN = 1.0             # arcminutes: what is reported after the sync, from what was solved


def apart(a, b):
    """Arcminutes between two (RA in degrees, Dec) places."""
    (r1, d1), (r2, d2) = ([math.radians(x) for x in p] for p in (a, b))
    h = math.sin((d2 - d1) / 2) ** 2 + math.cos(d1) * math.cos(d2) * math.sin((r2 - r1) / 2) ** 2
    return math.degrees(2 * math.asin(math.sqrt(h))) * 60


def now(ra, dec):
    """A J2000 place in degrees as the driver counts it, of today."""
    import astropy.units as u
    from astropy.coordinates import FK5, SkyCoord
    from astropy.time import Time
    c = SkyCoord(ra * u.deg, dec * u.deg, frame="icrs").transform_to(FK5(equinox=Time.now()))
    return c.ra.deg, c.dec.deg


class Session(leadtest.LeadTest):
    def reported(self):
        self.c.pump(1.2)
        at = self.c.get(D, "EQUATORIAL_EOD_COORD")
        return float(at["RA"]) * 15, float(at["DEC"])

    def sync(self):
        if self.c.get(D, "TELESCOPE_TRACK_STATE", "TRACK_ON") != "On":
            raise hometest.Failed("not tracking: ./ty mount goto NAME --solve first")
        if any(self.points()) or self.synced():
            raise hometest.Failed(f"there is a sync or an alignment already: {self.points()}, {self.synced()}")
        before = self.reported()
        found = self.m.where_really(before[0], before[1], radius=10)
        if not found:
            raise hometest.Failed("no plate solve")
        solved = now(found["ra"], found["dec"])
        self.say(f"reported {before[0]:.4f}° {before[1]:+.4f}°, solved {solved[0]:.4f}° {solved[1]:+.4f}° (of today): "
                 f"{apart(before, solved):.2f}' apart")
        was = {p: next((k for k, v in self.c.get(D, p).items() if v == "On"), None) for p in ("ON_COORD_SET", "ALIGNSYNCMODE")}
        counts = self.counts()
        try:
            self.c.set(D, "ALIGNSYNCMODE", ALIGNSTANDARDSYNC="On")
            self.c.set(D, "ON_COORD_SET", SYNC="On")
            self.c.set(D, "EQUATORIAL_EOD_COORD", RA=solved[0] / 15, DEC=solved[1])
            after = self.reported()
        finally:
            self.c.set(D, "SYNCMANAGE", SYNCCLEARDELTA="On")
            for prop, item in was.items():
                if item:
                    self.c.set(D, prop, **{item: "On"})
        self.step("Synced: it reports the solved place", apart(after, solved) <= SOLVED_WITHIN, f"{apart(after, solved):.2f}' from it")
        cleared = self.reported()
        self.step("Cleared: it reports what it did before", apart(cleared, before) <= SOLVED_WITHIN and not self.synced(),
                  f"{apart(cleared, before):.2f}' from it")
        self.step("Still tracking", self.c.get(D, "TELESCOPE_TRACK_STATE", "TRACK_ON") == "On", f"counts {counts} -> {self.counts()}")

    def reconnect(self):
        before = self.counts(1)
        self.step("Parked, before", self.c.get(D, "TELESCOPE_PARK", "PARK") == "On" and self.near(before, self.home), f"{before}")
        self.step("Disconnected", not self.connection("DISCONNECT"), "")
        time.sleep(2)
        self.settle()
        after = self.counts(1)
        self.step("Connected again: still parked, the counts as before",
                  self.c.get(D, "TELESCOPE_PARK", "PARK") == "On" and after == before, f"{before} -> {after}")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("part", choices=["sync", "reconnect"])
    args = p.parse_args(argv)
    test, good = Session(False), False
    file = config.DATA / "cache" / "hometest" / f"{time.strftime('%Y%m%d-%H%M%S')}-session-{args.part}.json"
    try:
        getattr(test, args.part)()
        good = True
    except hometest.Failed as e:
        test.say(f"stopped: {e}")
    finally:
        test.close()
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(json.dumps({"passed": good, "said": test.said, "results": test.results, "driver_log": test.c.messages}, indent=0))
    test.say(f"{'PASSED' if good else 'NOT PASSED'}, kept in {file}")
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
