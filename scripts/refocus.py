"""Focus again during an imaging run, between frames, when the stars have
widened or the tube's temperature has moved (shoot.py).

19 November 2026: focus crept outward about 6 half-steps a minute, and
nothing put it back until the next filter change. On 20 November the same
filter's focus moved about 80 half-steps for each °C the focuser cooled.

What it does to a night:

- Framing: the mount is not moved, and guiding carries on.
- The sensor stays cold: with the frames taken by Ekos (`backend = "ekos"`)
  the camera never changes hands; else it goes to Ekos and back at the keeper's own
  temperature, with KStars's newer driver. With any other driver the keeper
  would have to warm it first, so a run does not refocus itself then (blocked).
- The minutes: about 2 for a focus from near focus (20 December 2026), at most
  every 20; about 5 for one that fails, which stops the run.
- The mount's safety: nothing here sends the mount anything.

`./ty focus --auto --in-run` does the focusing, which is Ekos's since
18 December 2026 (ekos.with_camera). A focus Ekos
does not verify (its final HFR measured where it ended) stops the run
(REFOCUS_NEEDED), as a filter change's does, so no frames are kept at a focus
nobody knows.

Runs measuring brightness over time are left alone (--hold, and the star
watches, which pass --no-refocus): a focus change part way through would
change the stars' shape in the middle of their light curve. The patrols
refocus since 2 December 2026: a drifting focus already mixes star shapes
in the stack they subtract, and a refocus narrows the mix.

WIDER was 1.25, a first estimate from 67 kept runs, until 27 December 2026,
when the owner thought it too generous. Replayed over the 175 runs of 16 s or
longer kept by then, 1.10 fires in 12, 1.15 in 7, 1.20 in 4 and 1.25 in 3: 1.20
costs one more focus than 1.25 (M31-P4) and catches two of the others 1 and 2
frames sooner.
"""
import json
import statistics
import subprocess
import sys
import time

import config
import filepaths
import records

ROOT = config.ROOT

WIDER = 1.20            # the stars this many times the width they began at
BASE_FRAMES = 5         # frames after a focus that say what the width was
SOFT = 1.5              # a run that begins this many times wider than runs usually do began out of focus
RECENT_FRAMES = 4       # newest frames, whose median is compared with it
STARS_KEPT = 0.6        # fewer stars than this share of the start is cloud, not focus
ROUND_KEPT = 0.9        # rounder than this share of the start, or it is trailing, not focus
# °C the focuser's thermistor has moved since the last focus or check. 1 °C
# was a first guess; on 1-2 December 2026 the focuser cooled 4.3 to 1.3 °C
# through NGC 2403's Ha and every check found HFR 1.45-1.51, as good as
# usual, so 1 °C only cost checks. The width trigger catches real softening.
COOLER_C = 3.0
AT_MOST_S = 1200        # never two in-run focuses closer than this
TEMPERATURE_S = 600     # how often the thermistor is read, between frames
LOG_FRESH_S = 6 * 3600  # a focus logged this recently is the one the temperature counts from
CLOUD_WAIT_S = 1200     # a focus due is held at most this long while the security camera's map has cloud over the target
TIMEOUT_S = 1500        # Ekos: KStars up (2-4 min), its run (at most 15), the hand-overs
TERM_WAIT_S = 60        # and killed if it has not ended this long after


def blocked(args):
    """Why this run does not refocus itself, or None."""
    import camera
    import ekos
    if getattr(args, "no_refocus", False):
        return "--no-refocus"
    if config.DEMO:
        return "not in the demo, where autofocus is its own simulators'"
    if getattr(args, "hold", None):
        return "--hold keeps the stars on the same pixels for photometry"
    if getattr(args, "focus_fixed", None):
        return "--focus-as-is"
    if getattr(args, "block_frames", None):
        return "the sub-length ladder compares its frames' stars"
    if camera.BACKEND == "ekos":
        return None         # the KStars that takes the frames focuses too: nothing changes hands
    if not camera.kept():
        return "the camera keeper is not holding the camera, so a focus could let the sensor warm"
    if ekos.driver_name() != str(ekos.NEWER):
        return "this camera driver cannot take the camera over cold, so a focus would warm the sensor"
    return None


def can_read():
    """Whether the focuser's thermistor can be read: a motor focuser plugged
    in, outside the demo (whose readings would come from the real one)."""
    if config.DEMO:
        return False
    import focuser
    try:
        focuser.find_port()
    except (Exception, SystemExit):
        return False
    return True


def start(args, say=print):
    """A Watch for this run, said either way. With focusing off it still
    reads the thermistor where there is one, so every frame carries FOCTEMP
    (Tabby's light curve, 2 December 2026), and still tells the agent when
    focus is going: whether to stop for it is the agent's to judge."""
    why = blocked(args)
    kind = {"band": getattr(args, "filter", None), "path": config.light_path()}
    if why:
        say(f"  focus during the run: off ({why})", flush=True)
        if config.DEMO:
            return None
        # A ladder's frames differ in length, so their widths say nothing.
        tell = None if getattr(args, "block_frames", None) else going
        return Watch(read=temperature if can_read() else lambda: None, focusing=False, tell=tell, **kind)
    say(f"  focus during the run: on (stars {WIDER:g} times wider, or the focuser {COOLER_C:g} °C from its last "
        f"focus; at most every {AT_MOST_S / 60:.0f} min)", flush=True)
    return Watch(**kind)


def going(words):
    """Focus going in a run that does not refocus itself: in its log, and an
    event that wakes the agent."""
    import jobs
    words = f"focus may be going: {words}; the run goes on, as it does not refocus itself"
    print(f"  {words}", flush=True)
    if jobs.CURRENT is not None:
        jobs.CURRENT.milestone(words, name="focus-going")


def temperature():
    """The focuser's thermistor in °C, or None. Opening the port restarts the
    Nano, which is harmless between moves: its driver is off then anyway."""
    import focuser
    try:
        motor = focuser.Focuser.open(full=False, ms=0)
    except (Exception, SystemExit):
        return None
    try:
        return motor.temperature()
    except Exception:
        return None
    finally:
        motor.close()


def temperature_log():
    """Every reading of the focuser's thermistor during runs, one JSON line
    each ({"time", "focuser_c", "position", "event"}: "read", or "checked"
    after a focus during a run), beside the focus log, so each night's
    temperatures are there to set COOLER_C from. Before 2 December 2026 the
    readings were used and thrown away."""
    return filepaths.focus_log().parent / "focuser-temps.jsonl"


def keep_reading(degrees, event="read", clock=time.time):
    """One line of temperature_log(). Never raises: a full disc must not stop
    a run over a thermometer."""
    import focuser
    try:
        kept = focuser.position()
        line = {"time": clock(), "focuser_c": degrees, "event": event,
                "position": kept["position"] if kept else None}
        path = temperature_log()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as out:
            out.write(json.dumps(line) + "\n")
    except Exception:     # noqa: BLE001
        pass


def last_focus(now=None):
    """(when, °C) of the newest motor focus logged lately, or of the newest
    check during a run that left focus as it was, or (None, None). Without
    the checks each new run counted from the last focus that moved the
    motor: on 1-2 December 2026 every restarted run counted from 4.3 °C."""
    now = time.time() if now is None else now
    found = []
    import focus
    line = focus.last_star_focus(filepaths.focus_log())     # a measured end only
    if line:
        found.append((line.get("time"), line.get("focuser_c")))
    try:
        for raw in reversed(temperature_log().read_text(encoding="utf-8").strip().splitlines()):
            line = json.loads(raw)
            if line.get("event") == "checked":
                found.append((line.get("time"), line.get("focuser_c")))
                break
    except (OSError, ValueError):
        pass
    found = [f for f in found if f[0] and now - f[0] <= LOG_FRESH_S]
    return max(found, key=lambda f: f[0]) if found else (None, None)


def widened(log, wider=WIDER):
    """Why the newest frames in `log` (a run's entries since the last focus)
    say focus has gone, or None. Rejected frames count, since the frames that
    have gone softest are the ones rejected; frames with few stars or
    elongated ones do not say anything about focus."""
    frames = [e for e in log if e.get("fwhm") and e.get("stars")]
    if len(frames) < BASE_FRAMES + RECENT_FRAMES:
        return None
    first, last = frames[:BASE_FRAMES], frames[-RECENT_FRAMES:]

    def middle(rows, key):
        values = [r[key] for r in rows if r.get(key) is not None]
        return statistics.median(values) if values else None

    began, now = middle(first, "fwhm"), middle(last, "fwhm")
    if now < wider * began or middle(last, "stars") < STARS_KEPT * middle(first, "stars"):
        return None
    round_then, round_now = middle(first, "roundness"), middle(last, "roundness")
    if round_then and round_now and round_now < ROUND_KEPT * round_then:
        return None
    return f"the stars have widened from {began:.1f} to {now:.1f} px"


def widths():
    """How wide the stars were as each run began well: cache/start-widths.jsonl, by filter and light path."""
    return config.DATA / "cache" / "start-widths.jsonl"


def usual_width(band, path):
    """The middle one of the last five such, or None with fewer than three."""
    kept = [row["fwhm"] for row in records.lines(widths())
            if row.get("filter") == band and row.get("light_path") == list(path) and row.get("fwhm")]
    return statistics.median(kept[-5:]) if len(kept) >= 3 else None


def soft_start(log, usual):
    """Why a run's first frames say it began out of focus, or None: widened() only compares a run with its own beginning, and on
    1 January 2027 one that began at 17 px, usually 6.6, was kept as good."""
    wide = [e["fwhm"] for e in log if e.get("fwhm") and (e.get("stars") or 0) >= 20][:2]
    if not usual or len(wide) < 2 or statistics.median(wide) < SOFT * usual:
        return None
    return f"the run began out of focus: stars {statistics.median(wide):.1f} px wide, usually {usual:.1f}"


class Watch:
    """Whether this run should focus again, asked after each frame."""

    def __init__(self, read=temperature, clock=time.time, focusing=True, tell=None, band=None, path=None):
        self.band, self.path, self.began = band, path, False        # began: its first frames have been judged
        self.usual = usual_width(band, path) if path else None
        self.read, self.clock, self.focusing, self.tell = read, clock, focusing, tell
        self.focused, self.focused_c = last_focus(clock())
        self.since = 0              # the log's length at the last focus
        self.read_at = 0.0
        self.last_c = None          # the newest reading, which each frame's header carries (FOCTEMP)
        self.why = None
        self.over = None            # over(): the security camera's word on the target's own sky (skycam.over)
        self.held = None            # since when a focus due has waited for cloud to pass
        if self.focused is None:
            self.focused = clock()  # no focus logged lately: the run's start is the first chance to judge from

    def due(self, log):
        if self.why:
            return True
        now = self.clock()
        degrees = None
        if now - self.read_at >= TEMPERATURE_S:
            # Read and kept every TEMPERATURE_S, whether a focus may follow or not.
            self.read_at = now
            degrees = self.read()
            if degrees is not None:
                self.last_c = degrees
                keep_reading(degrees, clock=self.clock)
                if self.focused_c is None:
                    self.focused_c = degrees
        if not self.began and (why := soft_start(log, self.usual)):
            if self.focusing and self.clouded(why, now):
                return False
            self.began = True
            if self.focusing:
                self.why = why
                return True
            if self.tell:
                self.tell(why)
        elif not self.began and self.path and len(log) >= BASE_FRAMES:
            self.began = True
            self.keep_width(log[:BASE_FRAMES], now)
        if not (self.focusing or self.tell) or now - self.focused < AT_MOST_S:
            return False
        why = widened(log[self.since:])
        if not why and degrees is not None and abs(degrees - self.focused_c) >= COOLER_C:
            why = f"the focuser has gone from {self.focused_c:.1f} to {degrees:.1f} °C"
        if why and not self.focusing:
            # Told, and again no sooner than AT_MOST_S while it stays so.
            self.tell(why)
            self.focused = now
            if degrees is not None:
                self.focused_c = degrees
            return False
        if why and self.clouded(why, now):
            return False
        self.why = why
        return bool(why)

    def keep_width(self, frames, now):
        """This run's beginning, for the next to be judged by. Never stops a run."""
        good = [e["fwhm"] for e in frames if e.get("fwhm") and (e.get("stars") or 0) >= 20 and (e.get("roundness") or 0) > 0.8]
        if len(good) >= 3:
            try:
                with widths().open("a", encoding="utf-8") as out:
                    out.write(json.dumps({"time": now, "filter": self.band, "light_path": self.path,
                                          "fwhm": round(statistics.median(good), 2)}) + "\n")
            except OSError:
                pass

    def clouded(self, why, now):
        """Whether to wait: a focus into cloud fails, and one that fails stops the run. The focus is still owed: it
        goes when the cloud has passed, or after CLOUD_WAIT_S whatever the camera says (a dirty lens looks like cloud)."""
        try:
            cloud = self.over is not None and self.over() == "cloud"
        except Exception:      # noqa: BLE001 - extra evidence only
            cloud = False
        if not cloud:
            self.held = None
            return False
        if self.held is None:
            self.held = now
            print(f"  focus due ({why}), held while the security camera has cloud over the target", flush=True)
        return now - self.held < CLOUD_WAIT_S

    def done(self, log):
        """After a focus: judged afresh from the next frames and from the
        temperature now. One that found nothing better counts too, so a soft
        night or a focus already good is not tried again every AT_MOST_S."""
        self.why, self.held, self.since, self.focused = None, None, len(log), self.clock()
        degrees = self.read()
        if degrees is not None:
            self.focused_c = self.last_c = degrees
            keep_reading(degrees, "checked", clock=self.clock)


def focus_now(stop, say=print):
    """./ty focus --auto --in-run, waited for. A stop asked meanwhile
    (`stop()`, every couple of seconds) takes effect when the focus has
    finished: a focus stopped part way can leave the drawtube well off
    (17 October 2026: HFR 1.86 before, 3.52 after). Returns ("better" | "left"
    | "stopped" | "failed", words): "left" is the focuser where it began;
    "failed" beats "stopped", so a focus left unknown is always said."""
    import focuser

    def place():
        kept = focuser.position()
        return kept["position"] if kept else None

    before = place()
    child = subprocess.Popen([sys.executable, str(config.SRC / "focus.py"), "--auto", "--in-run", "--json"],
                             stdout=subprocess.PIPE, text=True, cwd=ROOT)
    deadline, asked, killed_at = time.monotonic() + TIMEOUT_S, False, None
    while True:
        try:
            out, _ = child.communicate(timeout=2)
            break
        except subprocess.TimeoutExpired:
            asked = asked or stop()
            if killed_at is None and time.monotonic() > deadline:
                killed_at = time.monotonic() + TERM_WAIT_S
                child.terminate()
            elif killed_at and time.monotonic() > killed_at:
                child.kill()
    if killed_at:
        return "failed", f"the focus did not finish in {TIMEOUT_S / 60:.0f} minutes"
    try:
        answer = json.loads(out)
    except ValueError:
        answer = {"ok": False, "errors": [{"code": "INTERNAL_ERROR", "message": "the focus gave no answer"}]}
    if answer.get("ok"):
        data = answer.get("data") or {}
        if data.get("kept"):
            outcome, words = "better", f"HFR {data.get('ended_hfr')}, verified by Ekos"
        else:
            outcome, words = "left", data.get("why") or "no sharper than it began"
    else:
        error = (answer.get("errors") or [{}])[0]
        words = error.get("message", "the focus failed")
        # Ekos not verifying focus is a failure whatever the counter says: no
        # frames are kept at a focus nobody has measured.
        outcome = ("failed" if error.get("code") == "FOCUS_UNKNOWN" or before is None or place() != before
                   else "left")
    return ("stopped", f"told to stop during the focus; {words}") if asked and outcome != "failed" else (outcome, words)
