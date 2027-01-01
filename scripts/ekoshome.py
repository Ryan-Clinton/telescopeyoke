"""True home in our own KStars, run and judged: `./ty ekosmount home` (ekosmount.py has KStars, the mount and the pretend ones).

It is started over the link to Ekos, or (`--window`) by its own button, which is the way for the branch offered to KStars: that
has no command of ours. Every run on the real mount is kept in cache/ekosmount/home-runs/, with what was tested and what came of it."""
import math
import re
import time

import config
import kstarsdev
from interface import Refusal

# The last thing True home says, for a KStars built before 28 December 2026: since then its log has a line of its own for the end.
ENDED = "True home ended:"
ENDS = re.compile(r"Done\.|Stopped|Not measured|Measured only|No mount|This mount|The mount|The place at|The telescope did not|"
                  r"The declination|The polar alignment|That is|It works only|The Align|Two places")
TITLE = "True Home"
# Degrees that may be left on either axis. Ekos calls home done under 0.15; the pretend mount has no slack, and has to do better.
LEFT, LEFT_SIM = 0.15, 0.05
FOUND, FOUND_SIM = 0.1, 0.05        # and how near it has to find a home put out on purpose
PUT_OUT_MOST = 1.0      # degrees that home is put out on purpose, at most: near home nothing can be in the way


def night_site(site):
    """The same latitude where it is midnight now: the pretend run is by night at any hour, as True home refuses by day."""
    now = time.gmtime()
    east = -15 * (now.tm_hour + now.tm_min / 60)
    return dict(site, longitude=round((east + 180) % 360 - 180, 3))


def heard(line, said):
    """A line of KStars's log: what True home says goes into `said`; its last words once it has ended, else None."""
    if ENDED in line:
        return said[-1] if said else line.split(ENDED)[1].strip()
    if got := re.search(r'True home: "(.*)"', line):
        said.append(got[1])
        return got[1] if ENDS.match(got[1]) else None
    return None


def passed(said, limit):
    """Whether home was set, checked and left within `limit` degrees on both axes."""
    now = re.search(r"is now ([\d.]+)° and ([\d.]+)°", " ".join(said))
    return bool(said) and said[-1].startswith("Done") and bool(now) and max(float(now[1]), float(now[2])) <= limit


def found_out(said):
    """What True home measured home to be out by, RA and Dec with their signs, and its margin; None before that."""
    got = re.search(r"Home is (-?[\d.]+)° out in RA and (-?[\d.]+)° in declination(?:, give or take ([\d.]+)°)?", " ".join(said))
    return got and [float(x) if x else None for x in got.groups()]


def as_put_out(result, limit, say):
    """Whether it found what home had been put out by, on top of what was left before."""
    should = [result["left_before"][axis] + by for axis, by in zip(("ra", "dec"), result["put_out"])]
    result["should_find"], found = should, result["found"]
    good = bool(found) and all(abs(a - b) <= limit for a, b in zip(found, should))
    say("  {} it should find {:+.2f}° and {:+.2f}° (the put-out and what was left before), within {:g}°: ".format(
        "ok  " if good else "FAIL", *should, limit) + ("{:+.2f}° and {:+.2f}°".format(*found[:2]) if found else "it found nothing"))
    return good


def left_before(mount):
    """What the last findhome, still in force, left home out by: a run put out on purpose starts from there and not from nothing."""
    import json
    try:
        fit = json.loads(mount.HOME_FILE.read_text(encoding="utf-8"))
        return {"ra": fit["ra_home_error_deg"], "dec": fit["dec_home_error_deg"], "margin": fit["ra_home_sigma_deg"]} if fit["fits"] else None
    except (OSError, ValueError, KeyError):
        return None


def home_moved(said):
    """Whether home is, or may be, somewhere else than it was: every error kept was measured against the old one."""
    return any(text.startswith(("Home is set", "Home was set")) or "Home is set" in text or "may have been set" in text for text in said)


def mount_now(client):
    """The motor counts and the park position, asked of EQMod."""
    import indimount
    client.pump(1)
    items = (client.props.get((indimount.DEVICE, "TELESCOPE_PARK_POSITION")) or {}).get("items") or {}
    return {"counts": indimount.counts_of(client), "park": [float(items[axis]) for axis in ("PARK_RA", "PARK_DEC") if axis in items]}


def put_out(client, scope, site, ra, dec, say, timeout=180):
    """Home set wrong on purpose by this many degrees of each axis, for True home to find: the mount is driven off its home by its
    counts and home is set there. RA goes a degree too far east first, so that it ends turning west with its slack taken up, as
    tracking leaves it. It says how far the motors turned; how far the tube did is for the stars. Returns the two, in degrees."""
    import indimount
    device = indimount.DEVICE
    if not (abs(ra) <= PUT_OUT_MOST and abs(dec) <= PUT_OUT_MOST) or not (ra or dec):
        raise Refusal("INVALID_REQUEST", f"--put-out RA DEC: degrees, at most {PUT_OUT_MOST:g} on each axis and not both 0")
    client.pump(1)                      # what the driver has is told one by one
    if indimount.home_switch(client) is None:
        raise Refusal("INVALID_REQUEST", "This driver cannot set home: [mount] eqmod_driver")
    turns = [float(client.get(device, "STEPPERS", name) or 0) for name in ("RASteps360", "DESteps360")]
    home = mount_now(client)
    if not indimount.at_pole_home(home["counts"], turns[1]):
        raise Refusal("GOTO_REFUSED", "Only from home: ./ty mount home first")
    west = 1 if site["latitude"] > 0 else -1
    places = [[at + side * degrees * turn / 360 for at, side, degrees, turn in zip(home["counts"], (west, 1), out, turns)]
              for out in ((ra - 1, dec), (ra, dec))]

    def wait(what, done):
        end = time.monotonic() + timeout
        while not done():
            scope.still_allowed()
            if time.monotonic() > end:
                raise Refusal("SLEW_TIMED_OUT", f"{what} was not done in {timeout} s")
            client.pump(0.5)

    def parked(is_so):
        was = client.props[(device, "TELESCOPE_PARK")].get("updates", 0)
        client.set(device, "TELESCOPE_PARK", **{"PARK" if is_so else "UNPARK": "On"})
        client.pump(1)
        now = client.props[(device, "TELESCOPE_PARK")]
        if now["state"] == "Alert" and now.get("updates", 0) > was:
            # 28 December 2026: True Home had been started at its window meanwhile, and this waited three minutes for nothing.
            raise Refusal("GOTO_REFUSED", "EQMod refused to " + ("park" if is_so else "unpark") + ": is something else moving the mount "
                          "(True Home started at its own window)? Home is as it was")
        wait("Parking" if is_so else "Unparking", lambda: client.props[(device, "TELESCOPE_PARK")]["state"] != "Busy" and
             client.get(device, "TELESCOPE_PARK", "PARK" if is_so else "UNPARK") == "On")

    def park_at(place):
        client.set(device, "TELESCOPE_PARK_POSITION", PARK_RA=round(place[0]), PARK_DEC=round(place[1]))
        client.pump(1)
        if any(abs(a - b) > 2 for a, b in zip(mount_now(client)["park"], place)):
            raise Refusal("GOTO_REFUSED", "EQMod did not take the place to go to")
    set_there = False
    with scope.stopped_if_it_fails():
        try:
            parked(False)
            for place in places:
                park_at(place)
                parked(True)
                parked(False)
            client.set(device, "TELESCOPE_TRACK_STATE", TRACK_OFF="On")
            client.pump(1)
            before = mount_now(client)["counts"]
            if any(abs(a - b) > 50 for a, b in zip(before, places[1])):
                raise Refusal("GOTO_REFUSED", f"It stopped at counts {before}, not {places[1]}: home is as it was")
            set_there = indimount.home_set_here(client, lambda text: None)
            if not set_there:
                raise Refusal("GOTO_REFUSED", "EQMod did not set home there: ./ty mount status before anything else")
        finally:
            if not set_there:
                client.set(device, "TELESCOPE_PARK_POSITION", PARK_RA=home["park"][0], PARK_DEC=home["park"][1])
    out = [side * (at - was) / turn * 360 for at, was, side, turn in zip(before, home["counts"], (west, 1), turns)]
    say("  Home put out on purpose: RA {:+.0f} counts ({:+.3f}°, west +), Dec {:+.0f} counts ({:+.3f}°)".format(
        (before[0] - home["counts"][0]), out[0], before[1] - home["counts"][1], out[1]))
    return out


def tested():
    """What ran: the KStars and the driver, by commit and checksum, as versions alone do not say."""
    import indimount
    driver = config.hardware().get("mount", {}).get("eqmod_driver") or "indi_eqmod_telescope"
    return {"kstars": kstarsdev.installed(), "kstars_app": str(kstarsdev.APP),
            "kstars_program": indimount.build_of(str(kstarsdev.APP / "files/bin/kstars")), "driver": indimount.build_of(driver)}


class Runs:
    """True home started and stopped, over the link or by its window."""

    def __init__(self, session, args, pretend, say):
        self.session, self.args, self.say = session, args, say
        self.window, self.pressed = args.window, bool(args.window and pretend)
        self.pictures = session.home / "pictures"
        for old in self.pictures.glob("*.png") if self.pressed else ():      # those of the run before are not this one's
            old.unlink()

    def start(self, hours, check):
        if not self.window:
            self.session.live.tell("true_home_start", hours=hours, checkHours=check, dec=self.args.dec, measureOnly=self.args.measure)
        elif not self.pressed:
            self.say("  Ready. In Ekos's Align tab press True Home, " + ("tick Measure only, " if self.args.measure else "") +
                     "read the window and press Start. This follows it from there.")
        else:
            import kstarswindow as kw
            kw.press(TITLE, "push button" if self._role("push button") else "button")
            window = kw.find(TITLE, "dialog")
            time.sleep(1)
            if not (self.pictures / "true-home-1-before.png").exists():     # started again, it shows the last one's end
                self.picture("1-before")
            if self.args.measure:
                kw.press("Measure only", under=window)
            kw.press("Start", under=window)

    def _role(self, role):
        import kstarswindow as kw
        try:
            return kw.find(TITLE, role, timeout=5)
        except TimeoutError:
            return None

    def stop(self):
        if not self.window:
            self.session.live.tell("true_home_stop")
        elif self.pressed:
            import kstarswindow as kw
            kw.press("Stop", under=kw.find(TITLE, "dialog"))

    def failed(self):
        """Stopped if it can be, without hiding what went wrong first."""
        try:
            if self.pressed:
                import kstarswindow as kw
                kw.screen(self.pictures / "failed.png")
            self.stop()
        except Exception as error:      # noqa: BLE001  the first fault is the one raised
            self.say(f"  True home could not be told to stop: {error}")

    def picture(self, name):
        if self.pressed:
            import kstarswindow as kw
            self.say(f"  picture: {kw.picture(TITLE, self.pictures / f'true-home-{name}.png')}")


CLOUDED = "Too few places solved"
LONGEST = 280         # minutes: it waits up to two hours for a cloud as it measures, and two more as it checks


def until_clear(session, say, wait=time.sleep, since=0):
    """KStars kept open and the mount still until the security camera's watch (`skycam watch`) sees stars: a gap can be three
    minutes long, and KStars takes most of one to open. Its few stars are enough to try: a place lost to cloud is gone back to."""
    import records
    import skycam
    say("  Ready, waiting for the security camera to see stars. It starts by itself.")
    said = time.time()
    while True:
        if session.kstars.poll() is not None:
            return "KStars was closed"
        look = records.read(skycam.PLAIN_LOOK, {}) or {}
        if look.get("sky") in ("clear", "patchy") and look.get("t", 0) > max(since, time.time() - 180):
            say(f"  {look['words']}: starting.")
            return None
        if time.time() - said > 300:            # silent for ten minutes it is taken for stalled
            said = time.time()
            say(f"  still waiting: {look.get('words', 'the security camera has given no look')}")
        wait(3)


def went_back(said, say):
    """Whether places were lost to the cloud, gone back to, and none left out."""
    lost = sum("no plate solve" in text for text in said)
    back = any("Going back to" in text for text in said)
    good = bool(lost) and back and not any("left out" in text for text in said)
    say(f"  {'ok  ' if good else 'FAIL'} {lost} pictures lost to cloud, {'gone' if back else 'NOT gone'} back to, every place measured in the end")
    return good


def true_home(session, scope, site, skyline, args, say, pretend=None):
    import indi
    import indimount
    import mount
    from ekosmount import MOUNT_PORT, camera_settings, follow, keep
    hours, notes = mount.plan_survey(site, mount.SURVEY_HOURS, args.dec, skyline, for_home=True)
    check, _ = mount.plan_survey(site, mount.CHECK_HOURS, args.dec, skyline, for_home=True, check=True)
    if args.window and len(hours) < len(mount.SURVEY_HOURS):
        say("  The window has places of its own, all eight, and will refuse: some are out of sight from here.")
    for note in notes:
        say("  " + note)
    client = pretend.indi if pretend else indi.Indi(port=MOUNT_PORT)
    client.wait_for(indimount.DEVICE, "CURRENTSTEPPERS", 10)
    # The pretend mount's polar axis stands east of the pole, which turns the RA axis's zero with it.
    was_left = left_before(mount) if not pretend else {
        "ra": pretend.now[0] + pretend.now[2] * math.sin(math.radians(site["latitude"])), "dec": pretend.now[1]}
    if args.put_out and not was_left:
        raise Refusal("INVALID_REQUEST", "--put-out starts from a home that has been measured: ./ty mount findhome first")
    put = put_out(client, scope, site, *args.put_out, say) if args.put_out else None
    if put and not pretend:
        mount.forget_pointing()
    if pretend and (args.measure or args.window):        # a park position of someone's own has to be there after it
        park = mount_now(client)["park"]
        client.set(indimount.DEVICE, "TELESCOPE_PARK_POSITION", PARK_RA=park[0] + 100000, PARK_DEC=park[1] + 100000)
    result = {"at": time.time(), "tested": tested(), "site_latitude": site["latitude"], "dec": args.dec, "measure_only": args.measure,
              "by_window": args.window, "put_out": put, "left_before": was_left, "before": mount_now(client), "said": []}
    session.live.tell("align_set_all_settings", **({"alignExposure": 2} if pretend else camera_settings(args, pretend)))
    time.sleep(2)
    runs, over = Runs(session, args, pretend, say), []

    def seen(line):
        before = len(result["said"])
        last = heard(line, result["said"])
        for text in result["said"][before:]:
            say("  " + text)
        if last and not over:
            over.append(last)

    def kept(now):
        good = bool(now) and all(abs(a - b) < 2 for a, b in zip(now["park"], result["before"]["park"]))
        say(f"  {'ok  ' if good else 'FAIL'} the park position is as it was before")
        return good

    def places(n):
        return sum("in hour angle" in text for text in result["said"]) >= n
    good, why = True, None
    try:
        if runs.pressed and not args.measure and not put:       # broken off twice first, and started again
            def broken_off(what, name, by, starts, words=""):
                runs.start(hours, check)
                cut = follow(session, scope, 10, seen, lambda: bool(over) or places(2))
                if not cut:
                    by()
                    cut = follow(session, scope, 1, seen, lambda: bool(over))
                ended = bool(over) and over[0].startswith(starts) and words in over[0] and not home_moved(result["said"])
                say(f"  {'ok  ' if ended else 'FAIL'} {what} ends it, with home as it was")
                ended = kept(mount_now(client)) and ended
                runs.picture(name)
                result.setdefault("broken_off", []).append(result.pop("said"))
                result["said"] = []
                over.clear()
                return ended, cut
            good, why = broken_off("its Stop", "4-stopped", runs.stop, "Stopped")
            if not why:
                try:
                    gave_way, why = broken_off("the polar alignment assistant, started beside it,", "6-gave-way",
                                               lambda: session.live.tell("polar_start"), "The polar alignment", "start it again")
                    if not why:
                        # And the other way round: not started while that is going. Ending the run stopped it, so it is started
                        # again; it may ask about the meridian first, and goes on by itself after 15 seconds.
                        at = len(session.live.said)
                        session.live.tell("polar_start")
                        session.live.wait(lambda kind, said: kind == "new_polar_state" and said.get("stage") not in (None, "Idle") or None,
                                          40, at, "the polar alignment assistant going")
                        runs.start(hours, check)
                        why = follow(session, scope, 1, seen, lambda: bool(over))
                        refused = bool(over) and not places(1) and over[0].startswith(("The polar alignment", "The Align"))
                        say(f"  {'ok  ' if refused else 'FAIL'} it does not start while that is running: {over[0] if over else 'nothing said'}")
                        good = good and gave_way and refused
                        runs.picture("7-refused")
                finally:
                    at = len(session.live.said)
                    session.live.tell("polar_stop")
                # KStars's assistant goes on by itself when it is stopped while the mount settles (1 January 2027: it turned the mount
                # again, and True home rightly would not start). Its own fault, with a mend of its own: here it is stopped again.
                for _ in range(6):
                    time.sleep(5)
                    stages = [said.get("stage") for kind, said in session.live.said[at:] if kind == "new_polar_state" and said.get("stage")]
                    if not stages or stages[-1] == "Idle":
                        break
                    say(f"  KStars's assistant went on after it was stopped ({stages[-1]}): stopped again")
                    at = len(session.live.said)
                    session.live.tell("polar_stop")
                result["said"] = []
                over.clear()
        waits, since = getattr(args, "when_clear", False), 0
        while not why:
            if waits:
                why = until_clear(session, say, since=since)
                if why:
                    break
            runs.start(hours, check)
            silent = None if runs.window else follow(session, scope, 0.5, seen, lambda: bool(result["said"]))
            if silent and silent.endswith("minutes were up"):
                # The branch offered to KStars has no such command: it was waited for in silence (28 December 2026).
                raise Refusal("INVALID_REQUEST", f"{kstarsdev.APP} did not answer: its True home may only start from its window (--window)")
            why = silent or follow(session, scope, LONGEST, seen, lambda: bool(over) or (runs.pressed or args.cloud) and places(3))
            if (runs.pressed or args.cloud) and not over and not why:
                runs.picture("2-measuring")
                if args.cloud:
                    pretend.cloud(args.cloud, say)
                why = follow(session, scope, LONGEST, seen, lambda: bool(over))
            time.sleep(1)
            runs.picture("5-measured-only" if args.measure else "3-done")
            if why or not waits or not (over and CLOUDED in over[0]) or home_moved(result["said"]):
                break
            # The cloud came over: KStars kept open for the next stars, seen after this.
            result.setdefault("clouded", []).append(result["said"])
            result["said"], since = [], time.time()
            over.clear()
    except BaseException:
        runs.failed()
        time.sleep(1)
        raise
    finally:
        moved = home_moved(result["said"])
        if moved and not pretend:
            mount.forget_pointing()
        try:
            result.update(ended=time.time(), after=mount_now(client), why=why)
        except (OSError, indi.IndiError) as error:
            result.update(ended=time.time(), after=None, why=why or str(error))
        result["found"], agrees = found_out(result["said"]), True
        if put:
            agrees = as_put_out(result, FOUND_SIM if pretend else FOUND, say)
        back = went_back(result["said"], say) if args.cloud else True
        result["passed"] = bool(good and agrees and back and not why and (passed(result["said"], LEFT_SIM if pretend else LEFT) if not args.measure else
                                                      bool(over) and over[0].startswith("Measured only") and not moved))
        keep(session.home / "last-home.json", result)
        if not pretend:
            keep(session.home / "home-runs" / time.strftime("%Y%m%d-%H%M%S.json", time.localtime(result["at"])), result)
            client.close()
    if why:
        if session.kstars.poll() is None and not over:
            runs.stop()
        say(f"  Stopped: {why}")
        scope.stop()
        return False
    if args.measure:
        return kept(result["after"]) and result["passed"]       # read before the link was closed
    if pretend:
        say(f"  {'ok  ' if result['passed'] else 'FAIL'} home left within {LEFT_SIM}° on both axes")
    return result["passed"]


