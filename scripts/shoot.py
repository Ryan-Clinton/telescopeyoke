#!/usr/bin/env python3
"""Take a picture: many short exposures, checked, lined up and averaged.

    ./ty shoot M27                          60 frames of 2 s
    ./ty shoot M27 --frames 300 --exposure auto
    ./ty shoot M27 --no-recentre            never move the mount
    ./ty shoot M27 --assist                 also trim the Dec motor's creep as it goes
    ./ty shoot M27 --frames 0 --through-cloud   cloud pauses it; it ends at dawn or
                                            when the target is too far past the meridian

Short exposures keep the stars round on a mount that drifts; averaging many
of them brings out faint detail and smooths the grain. For each frame it:
keeps the raw file, applies the dark and flat frames if calibrate.py has made
them, measures the stars, drops the frame if cloud or a knock spoiled it,
lines it up to a fraction of a pixel (rotation included), and adds it to a
running stack that leaves out satellite trails. The picture on the web page
updates as it goes.

At the end restack.py goes back over all the raw frames for the best result.
Everything is kept under frames/NAME/<date-time>/.

With --assist, the frames themselves act as a slow tracking sensor: every
so often the drift measured from how far frames had to be shifted is used to
trim the Dec motor's creep (see ./ty mount drift). It corrects the steady
slide from a rough polar alignment, not the gears' wobble; it is drift
assist, not guiding.

When the target has drifted well off centre the mount is sent back to it,
which needs serial access:
    sudo -u $USER -g dialout ./ty shoot M27 --frames 300
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

import activity
import config
import live

import numpy as np
from PIL import Image

import host
import interface
import jobs
import records
import process
import restack
import snap
import stacking
import tracking
import sxwheel
import filters
from tylib import guidemath
from camera import Camera, is_mono, stretch
from ekoscapture import EkosCamera, StoppedInEkos
from indi import IndiError as CameraError

ROOT = config.ROOT
WEB = config.DATA / "web"
# Send the mount back to the target once it has drifted this far off centre,
# as a fraction of the frame's height. The drift up to then is welcome: it
# spreads the sensor's fixed pattern around, which averaging then removes.
DRIFT_LIMIT = 0.2
SETTLED_AT_ONCE_S = 1.0     # a guider that needed longer than this to settle had been in trouble
DITHER_SETTLE_S = 10  # seconds after an open-camera dither or plain GoTo back before the next frame
REFERENCE_FEW = 30   # a live reference with fewer stars is replaced when clearer frames will not line up on it
UNSOLVED = [False]   # the last plate-solved centring found no solution (cloud): tried again when stars come
SOLVE_RETRY_FRAMES = 3   # good frames between tries
PLAIN_MISS = 0.08   # a plain GoTo back that leaves the frame this far (frame heights) off its reference: solve
UNALIGNED = 3       # good frames in a row that will not line up on the reference: re-centre with a plate solve
TRIAL_EXPOSURES = (2, 4, 8, 16, 30)   # the tracking test's lengths, in seconds
ASSIST_EVERY = 15   # accepted frames between trims of the Dec creep
# A running run looks here after every frame for an order from "ty run ...".
ORDERS = config.DATA / "cache" / "run_order.txt"
KNOWN_ORDERS = ("stop", "recentre", "assist-on", "assist-off")
RETAKE_GIVE_UP = 3  # with --frames N, no more retakes after this many rejected frames in a row
CLOUD_STOP = 20     # with --frames 0, stop after this many rejected frames in a row
LOST_STOP = 12      # good frames in a row that will not line up, past the re-centre at UNALIGNED: the target is lost
LONG_SUB_S = 60     # subs this long or longer count cloud by time, not by frames
CLOUD_STOP_S = 320  # with long subs: rejected frames in a row covering this long (20 x 16 s) is cloud
JAM_REOPENS = 3     # a jammed camera is opened again this many times in a row before the run stops
JAM_WAIT_S = 20     # seconds before it is opened again
PREVIEW_EVERY = 3.0  # seconds between updates of the picture on the web page
FINISH_FROM = 5      # accepted frames before the live picture is finished like the final one
BACKLOG = 8         # frames allowed to wait for the live stack before it skips some


def clock_state(run=subprocess.run):
    """Whether the system clock is kept to time by network time (systemd's
    timedatectl), and when that was asked; "unknown" where it cannot say."""
    try:
        done = run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"], capture_output=True, text=True,
                   timeout=5)
        synced = {"yes": True, "no": False}.get(done.stdout.strip())
    except (OSError, subprocess.SubprocessError):
        synced = None
    return {"synchronized": "unknown" if synced is None else synced,
            "checked": datetime.now(timezone.utc).isoformat(timespec="seconds")}


class Session:
    """One run on one target: the folder, the running stack and the log."""

    def __init__(self, name, exposure, gain, save=True, frames=None, preview_every=PREVIEW_EVERY, stages=None,
                 guider=None, wanted=None):
        self.name = stacking.folder_name(name)
        self.folder = config.DATA / "frames" / self.name / f"{datetime.now():%Y%m%d-%H%M%S}"
        self.folder.mkdir(parents=True, exist_ok=True)
        # What was asked for, so the web page can say "frame 31 of 200".
        # And whether the computer's clock was kept to time, for timing transits,
        # and what kind of object it is, so the stream shows the Moon as the Moon.
        # And when each stage of getting here ended (`stages`, Unix seconds),
        # so the minutes from asking to a first kept frame are measured, not
        # guessed: ./ty history sums them over the nights.
        import sky
        self.stages = dict(stages or {}, camera=time.time())
        records.write(self.folder / "session.json",
                      {"name": self.name, "frames": frames, "exposure": exposure, "gain": gain,
                       "object_kind": sky.object_kind(name), "clock": clock_state(), "stages": self.stages,
                       **({"step": os.environ["TY_STEP_ID"]} if os.environ.get("TY_STEP_ID") else {}),
                       **({"wanted": wanted} if wanted else {}), **({"guider": guider} if guider else {})},
                      indent=None)
        self.exposure, self.gain, self.save = exposure, gain, save
        self.calibration = stacking.Calibration(exposure, gain)
        self.reference, self.stack = None, None
        self.accepted, self.log = [], []
        self.drift = 0.0   # how far the newest frame was from the first since the last centring, in frame heights
        self.origin = None  # the shift of that first frame: drift is measured from it
        self.unaligned = 0  # good frames in a row that would not line up on the reference (never stacked)
        self.unaligned_solved = False   # and a plate-solved re-centre has been made for them
        self.track = []    # (time, x shift, y shift) of accepted frames since the last trim
        self.shifts = []   # the same for every accepted frame of the run
        self.timings = stacking.Timings()
        self.preview_every, self.published = preview_every, 0.0
        self.size_check, self.refocus = False, None   # set after a filter change (filters.size_check)
        self.filter_name = None

    def stage(self, name):
        """Note the first time `name` happened in session.json's stages.
        Only a record: never raises, never holds a frame up."""
        if name in self.stages:
            return
        self.stages[name] = time.time()
        try:
            records.change(self.folder / "session.json",
                           lambda kept: kept.setdefault("stages", {}).update({name: self.stages[name]}),
                           empty={}, indent=None)
        except Exception:
            pass

    def fault(self, what=None, tries=0):
        """Keep in session.json that the camera stopped (`what`, and which try at opening it again this is), or, with neither, that
        frames came again: the night's results say both. Only a record, as stage() is."""
        def note(kept):
            faults = kept.setdefault("faults", [])
            open_ = faults[-1] if faults and faults[-1]["back"] is None else None
            if what is None:
                if open_:
                    open_["back"] = time.time()
            elif open_:
                open_.update(tries=tries)
            else:
                faults.append({"what": what, "at": time.time(), "tries": tries, "back": None})
        try:
            records.change(self.folder / "session.json", note, empty={}, indent=None)
        except Exception:
            pass

    def job(self, index, mosaic, header):
        """Arguments for stacking.live_frame for this frame, as things stand."""
        cards = {k: header[k] for k in stacking.KEPT if k in header}
        if getattr(self, "first_cards", None) is None:
            # The run's calibration as its frames really have it, from the first
            # frame's own cards: the one made before any frame existed has no
            # offset, binning or filter, matched no dark, and labelled every
            # 183M stack uncalibrated (4 November 2026), though each frame was
            # calibrated from its own header.
            self.first_cards = cards
            self.calibration = stacking.Calibration(self.exposure, self.gain, cards)
            # Said here, not before the first frame: that one had no offset or
            # filter and read UNCALIBRATED on every 183M run (13 November 2026).
            print(f"  calibration: {self.calibration.describe()}", flush=True)
        return (mosaic, cards, self.exposure, self.gain, str(self.folder), index, self.save,
                self.accepted[-30:], self.reference)

    def absorb(self, result, taken=None):
        """Add a processed frame to the stack and the log. Returns its log line."""
        entry, frame = result["entry"], result["frame"]
        entry["taken"] = round(taken or time.time(), 2)
        self.timings.add(result["timings"])
        if entry.get("unaligned"):
            self.unaligned += 1
            few = len(self.reference["stars"]) if self.reference else 0
            if self.unaligned >= 2 and few < REFERENCE_FEW and (entry.get("stars") or 0) >= 2 * max(few, 1):
                # A reference from a frame taken through thin cloud has too few
                # stars for clearer frames to match: 5 November 2026, M81 and
                # M82's was 8 stars, frames of 20-43 would not line up, and a
                # plate-solved re-centre followed that could not help. The live
                # stack starts again from the next good frame; the quality pass
                # uses every raw frame whatever happens here.
                print(f"  the reference has only {few} stars; frames with {entry.get('stars')} will not line up "
                      "on it: the live stack starts again from the next good frame", flush=True)
                self.reference, self.stack, self.origin = None, None, None
                self.unaligned, self.unaligned_solved = 0, True
        elif entry["accepted"]:
            self.unaligned, self.unaligned_solved = 0, False
        if entry["accepted"]:
            with self.timings.phase("stack"):
                if self.reference is None:
                    self.reference = result["reference"]
                    self.stack = stacking.Stack(frame.shape)
                # Measured from the first frame since the last centring, not from the
                # reference: a GoTo past the meridian swings the tube over the pole and
                # the frames come back turned half round, a huge "shift" from the
                # reference with the target dead centre. 2 November 2026: NGC 7331 was
                # re-centred every four frames after the flip, with the aim steady to 1'.
                if self.origin is None:
                    self.origin = tuple(entry["shift"])
                self.drift = float(np.hypot(entry["shift"][0] - self.origin[0],
                                            entry["shift"][1] - self.origin[1])) / frame.shape[0]
                # How far off the reference (taken just after the solved centring), in frame heights.
                self.off_reference = float(np.hypot(*entry["shift"])) / frame.shape[0]
                self.track.append((taken or time.time(), *entry["shift"]))
                self.shifts.append((taken or time.time(), *entry["shift"]))   # never cleared: the hold's
                self.stack.add(frame)
                self.accepted.append({k: entry[k] for k in
                                      ("fwhm", "roundness", "stars", "flux", "background", "noise")})
            if self.size_check and self.refocus is None:
                # After a filter change and its focus offset: the first kept
                # frame's stars against the last run in L (filters.py).
                self.size_check = False
                self.refocus = filters.size_check(entry.get("fwhm"), name=self.filter_name)
            self.publish()
        self.log.append(entry)
        stacking.append_log(self.folder, entry)
        self.stage("first_frame")
        if entry["accepted"]:
            self.stage("first_kept")
        index = entry["index"]
        if entry["accepted"]:
            return (f"{index:03d} ACCEPT  FWHM {entry['fwhm']:.1f}  round {entry['roundness']:.2f}  "
                    f"stars {entry['stars']}")
        detail = "" if entry["fwhm"] is None else f"FWHM {entry['fwhm']:.1f}  "
        return f"{index:03d} REJECT  {detail}{entry['reason']}"

    def process(self, index, mosaic, header):
        """One frame start to finish, in this process. The live run shares
        the first half between worker processes instead."""
        return self.absorb(stacking.live_frame(*self.job(index, mosaic, header)))

    def defer(self, index):
        """Note a frame the live stack had no time for; its raw file is kept
        for the quality pass."""
        entry = {"index": index, "accepted": False, "deferred": True, "fwhm": None, "stars": 0,
                 "reason": "live stack behind; kept for the quality pass"}
        self.log.append(entry)
        stacking.append_log(self.folder, entry)
        return f"{index:03d} LATER   {entry['reason']}"

    def publish(self, force=False):
        """Update the picture on the web page, at most every few seconds: when
        frames arrive quickly the page does not need every one. It is drawn
        by a separate process at low priority, from a copy of the stack, so
        the camera never waits for it: finishing the picture takes half a
        minute, and on 18 October 2026 every panel lost that much after its
        fifth frame, and still lost a minute when it was drawn in a thread of
        this process. While one is being drawn the next is skipped; the last
        one (`force`) waits for it and is drawn here, in full."""
        drawing = getattr(self, "drawing", None)
        if drawing is not None:
            if not drawing.done():
                if not force:
                    return
                drawing.result()
            spent = drawing.result() if drawing.exception() is None else None
            if spent:
                self.preview_every = max(self.preview_every, 5 * spent)
            self.drawing = None
        if not force and time.monotonic() - self.published < self.preview_every:
            return
        stacked, count = self.stack.result(), len(self.accepted)
        self.published = time.monotonic()
        if force:
            with self.timings.phase("update the web page"):
                draw_stack(stacked, count, self.name, self.exposure, WEB)
        elif getattr(self, "drawer", None) is None:
            draw_stack(stacked, count, self.name, self.exposure, WEB, False)    # only brightened: quick
        else:
            # The run's own worker pool, started before the first frame: a new
            # process started mid-run loads the whole program afresh, and the
            # camera waited for it a minute or more after the fifth frame of
            # every run (18 October 2026).
            self.drawing = self.drawer.submit(draw_stack, stacked, count, self.name, self.exposure, WEB, False)

    def picture(self, stacked=None, count=None):
        """The stack so far as a picture to show (finished_picture)."""
        stacked = self.stack.result() if stacked is None else stacked
        return finished_picture(stacked, len(self.accepted) if count is None else count, self.name)[0]

    def finish(self):
        records.write((self.folder / "frames.json"), self.log)
        if not self.accepted:
            return
        self.publish(force=True)
        stacking.write_stack(self.folder / "live.fits", self.stack.result(),
                             {"OBJECT": self.name, "NFRAMES": len(self.accepted),
                              "EXPTIME": self.exposure * len(self.accepted), "GAIN": self.gain,
                              **stacking.stack_cards(self.calibration, getattr(self, "first_cards", None) or {})})


def lowly():
    """A drawing process runs below the camera's: it must never hold up a frame."""
    import os
    try:
        os.nice(10)
    except (AttributeError, OSError):
        pass


def finished_picture(stacked, count, name):
    """(8-bit picture, seconds spent finishing). With enough frames in it,
    the stack is finished the way the final picture will be (the sky's glow
    and slope taken out, the colours balanced), so that what is watched
    looks like what will be kept; before that, or if that fails, plainly
    brightened."""
    if count >= FINISH_FROM:
        began = time.monotonic()
        try:
            return process.process(stacked, background=process.sky_for(name)), time.monotonic() - began
        except Exception as problem:     # never lose a run to its preview
            print(f"  (live picture left plain: {problem})", flush=True)
    return stretch(stacked), 0.0


def draw_stack(stacked, count, name, exposure, web, finish=True):
    """The live stack as the page's picture. Returns the seconds finishing
    took, so the page is updated less often when it is slow. Without
    `finish` it is only brightened: during a run the finishing loads every
    core for half a minute and starves the camera's download even from
    another process (18 October 2026: 93 s between 32 s frames), so it is
    kept for the picture at the end."""
    shown, spent = finished_picture(stacked, count if finish else 0, name)
    image = Image.fromarray(shown)
    web.mkdir(exist_ok=True)
    # The stack has its own picture; web/latest.jpg stays the newest
    # single frame, so the page shows both.
    image.resize((1600, round(1600 * image.height / image.width)), Image.LANCZOS) \
         .save(web / "stack.part.jpg", quality=88)
    host.replace_preview(web / "stack.part.jpg", web / "stack.jpg")
    image.save(web / f"{name}.jpg", quality=92)
    snap.label(f"live stack of {name}", f"{count} accepted frames · {exposure * count:.0f} s integration",
               web, name="stack", target=name)
    return spent


ORDER_STALE_S = 600    # an order not taken within this long is for a run that has gone
# What became of each order: the run notes it when it takes one, so `ty run
# status` can say "taken" and not leave the person guessing (the guider's
# orders have had this; Audit 12, 20 November 2026). The last ORDERS_KEPT.
ORDERS_TAKEN = config.DATA / "cache" / "run_order_taken.json"
ORDERS_KEPT = 20
WHAT_ORDERS_DO = {"stop": "the run stops after this frame", "recentre": "re-centring with a plate solve",
                  "assist-on": "drift assist on", "assist-off": "drift assist off"}


VALUED_ORDERS = ("extend", "accepted")    # with a number: "extend 10", "extend -5", "accepted 24"


def valued(order):
    """Whether an order is one of VALUED_ORDERS with its number."""
    words = str(order or "").split()
    if len(words) != 2 or words[0] not in VALUED_ORDERS:
        return False
    try:
        float(words[1])
    except ValueError:
        return False
    return True


def take_valued(args, asked, exposure):
    """Act on "extend N" (minutes more, less if negative; with a fixed
    number of frames, as many more frames as N minutes hold) or "accepted K"
    (stop once K frames are kept) between frames, from the agent running the
    night (5 December 2026). Says what it did."""
    what, number = asked.split()
    number = float(number)
    if what == "extend":
        if args.minutes:
            args.minutes = max(1.0, args.minutes + number)
        if args.frames:
            args.frames = max(1, args.frames + round(60 * number / max(exposure, 1)))
        note_order(f"now {args.minutes or '-'} minutes, {args.frames or 'no fixed'} frames")
    elif what == "accepted":
        args.accepted, args.most = int(number), None
        if not args.minutes:
            args.minutes = 600.0       # the goal's cap: the step's own backstop ends it sooner
        note_order(f"stops at {args.accepted} accepted frames")


def tell(order, run=None):
    """Leave an order for the run that is going, or with `run` (its target)
    only for that run: on 1 November 2026 a "stop" timed for one run stopped
    the next. An order older than ORDER_STALE_S is never acted on."""
    if order not in KNOWN_ORDERS and not valued(order):
        raise interface.Refusal("INVALID_REQUEST", f"Unknown order '{order}'. Known: "
                                + ", ".join(KNOWN_ORDERS))
    ORDERS.parent.mkdir(exist_ok=True)
    # Added to the orders waiting, under their lock: two close together are
    # both kept, never the second written over the first (a stop included).
    with records.locked(ORDERS):
        waiting = _orders()
        at = time.time()
        given = f"{int(at * 1000):x}"
        waiting.append({"order": order, "run": run, "at": at, "id": given})
        records.write(ORDERS, waiting, indent=None)
    return {"order": order, "run": run, "id": given,
            "note": "The run acts on it after its next frame; ./ty run status says when it is taken."}


def _note_taken(taken, name, done=None):
    """Keep what became of an order, newest last; never fails the run."""
    def add(kept):
        kept.append({"id": taken.get("id"), "order": taken["order"], "run": taken.get("run"),
                     "at": taken.get("at"), "taken": time.time(), "by": name, "pid": os.getpid(),
                     "done": done or WHAT_ORDERS_DO.get(taken["order"])})
        del kept[:-ORDERS_KEPT]
    try:
        records.change(ORDERS_TAKEN, add, empty=[], indent=None)
    except (OSError, ValueError) as why:
        print(f"  the order was taken but not noted ({why})", file=sys.stderr, flush=True)


def note_order(done):
    """Say what the last order taken came to, when it was not done as asked."""
    def change(kept):
        if kept and kept[-1].get("pid") == os.getpid():
            kept[-1]["done"] = done
    try:
        records.change(ORDERS_TAKEN, change, empty=[], indent=None)
    except (OSError, ValueError):
        pass


def order_status(now=None):
    """The orders still waiting (with how long, and whether they have gone
    stale) and what became of the last ones taken: `ty run status`."""
    now = time.time() if now is None else now
    with records.locked(ORDERS):
        waiting = _orders()
    try:
        taken = records.read(ORDERS_TAKEN, []) or []
    except ValueError:
        taken = []
    waiting = [dict(o, waiting_s=round(now - o["at"]) if o.get("at") else None,
                    stale=bool(o.get("at") and now - o["at"] > ORDER_STALE_S)) for o in waiting]
    def clock(t):
        return time.strftime("%H:%M:%S", time.localtime(t)) if t else "?"
    said = [f"{o['order']}: waiting {o['waiting_s']} s" + (" (stale: never acted on)" if o["stale"] else "")
            for o in waiting]
    said += [f"{o['order']}: given {clock(o.get('at'))}, taken {clock(o.get('taken'))} by the {o.get('by')} run: "
             f"{o.get('done')}" for o in taken[-5:]]
    return {"said": said or ["no orders given lately"], "waiting": waiting, "taken": taken[-5:],
            "note": ("An order waiting more than a frame's length means the run is not reading them: "
                     "is it still going? One over 10 minutes old is never acted on.") if waiting else None}


def _orders():
    """The orders waiting, oldest first; the one-order file of before
    20 November 2026 (a dict, or a bare word before 1 November) read too."""
    try:
        text = ORDERS.read_text(encoding="utf-8").strip()
    except OSError:
        return []
    try:
        left = json.loads(text)
    except ValueError:
        # A bare word is an order as written before 1 November 2026; anything
        # else is a broken file, said and never taken for an order.
        if text in KNOWN_ORDERS:
            return [{"order": text, "run": None, "at": None}]
        if text:
            print(f"  the orders file {ORDERS} is not whole; no order taken from it", file=sys.stderr, flush=True)
        return []
    if isinstance(left, dict):
        return [left]
    return [o for o in left if isinstance(o, dict)] if isinstance(left, list) else []


STARTED = time.time()   # when this run began: an order given after it is for this run


def clear_old_orders(since=None):
    """Throw away an order left before this run began. One given since (a
    stop sent while the guider was still calibrating, 10 Nov 2026) is kept
    for the first frame to act on: wiping it lost that stop."""
    since = STARTED if since is None else since
    if not ORDERS.exists():
        return
    with records.locked(ORDERS):
        kept = [o for o in _orders() if o.get("at") is not None and o["at"] >= since]
        if kept:
            records.write(ORDERS, kept, indent=None)
        else:
            ORDERS.unlink(missing_ok=True)


def stop_waiting(name=None):
    """Whether a stop is waiting for this run; taken if so. Any other order
    is left for after the frame, where order() takes it."""
    if not ORDERS.exists():
        return False
    return order(name, only="stop") == "stop"


RUN_BEGAN = time.time()   # this process's start: orders older than it were for an earlier run


def order(name=None, now=None, only=None):
    """The order left for this run, if any; it is taken, so it acts once. An
    order named for another run is left for it, and a stale one thrown away.
    A stop waiting is taken before any other; `only` takes that order alone.
    Read and taken under the orders' lock, so one left meanwhile is kept."""
    if not ORDERS.exists():
        return None
    now = time.time() if now is None else now
    with records.locked(ORDERS):
        # An order left before this run began was for one before it
        # (TY-AUT-31): thrown away, never taken by the next run.
        began = RUN_BEGAN or 0
        waiting = [o for o in _orders() if o.get("at") is None
                   or (now - o["at"] <= ORDER_STALE_S and o["at"] >= began)]
        mine = [o for o in waiting if not (o.get("run") and name and o["run"] != name)
                and (o.get("order") in KNOWN_ORDERS or valued(o.get("order")))
                and (only is None or o["order"] == only)]
        taken = next((o for o in mine if o["order"] == "stop"), mine[0] if mine else None)
        left = [o for o in waiting if o is not taken]
        if left:
            records.write(ORDERS, left, indent=None)
        else:
            ORDERS.unlink(missing_ok=True)
    if taken:
        _note_taken(taken, name)
    return taken["order"] if taken else None


def go(args, target, aim_off=(0.0, 0.0), solve=None, first=False):
    """recentre(), and while guided the guider paused (confirmed) before the
    GoTo and relocked after it, the creep the GoTo set turned off again."""
    supervisor = getattr(args, "supervisor", None)
    if supervisor:
        supervisor.before_move()
    try:
        result = recentre(target, aim_off, solve, first)
    except BaseException as problem:
        # A failed or cut-short move leaves where the mount is unknown:
        # guiding is not started again on it (PHD2 refuses after it).
        if supervisor and hasattr(supervisor, "moved_badly"):
            supervisor.moved_badly(problem)
        elif supervisor:
            supervisor.after_move()
        raise
    if supervisor:
        # False: the mount was not reached, so nothing moved; a refusal
        # before moving returns "refused". Both leave the tube where it was.
        supervisor.after_move()
    return result


def recentre(target, aim_off=(0.0, 0.0), solve=None, first=False):
    """Put the target back in the middle of the frame by plate solving, or
    with `aim_off` (arcminutes east and north) a little off it, for
    dithering. Returns True once it has gone there, "refused" if the move was
    refused before anything turned, False if the mount cannot be reached.
    `first`, the GoTo that brings the mount to a new target: a refusal ends
    the run, as the tube is still on whatever it was on before, whose frames
    would be filed under this name (19 December 2026)."""
    import config
    import mount
    try:
        scope = mount.Mount(watch=False)
    except (OSError, SystemExit) as problem:
        if first and os.environ.get("TY_PATROL"):
            # A patrol's field is reached by this GoTo alone: never imaged under its name without it.
            raise interface.Refusal("MOUNT_UNREACHABLE", f"The mount could not be reached ({problem}), so "
                                    f"{target} was not pointed at and is not imaged.") from None
        print(f"  mount not available ({problem}); carrying on without re-centring", flush=True)
        return False
    try:
        # A dither only has to land somewhere a little different: one GoTo,
        # no plate solving (17 October 2026: a solved dither took 1 to 3
        # minutes for a move of an arcminute). Centring the target solves.
        solving = not any(aim_off) if solve is None else solve
        outcome = scope.goto_target(target, config.load()["site"], solve=solving, aim_off=aim_off)
        if solving:
            UNSOLVED[0] = outcome != "centred"
    except SystemExit as problem:
        if getattr(scope, "move_failed", False) or getattr(problem, "code_name", None) == "MOUNT_NOT_MOVING":
            # The move had begun and failed part way, or the telescope did not
            # turn: the mount was stopped (tracking with it) and where it points
            # is not known, so the run ends here rather than taking frames of
            # wherever it is.
            raise
        if getattr(scope, "went", False):
            print(f"  could not finish centring: {problem}", flush=True)
            return True         # it got there; only what came after (a plate solve) failed
        # Refused before anything moved (a limit, the Sun): the mount still
        # tracks where it was. On the target already, the run goes on, its
        # frames judged as ever. A name not in the catalogue is one a person
        # pointed at by hand: that goes on too, never marked as on target.
        if first and getattr(problem, "code_name", None) != "TARGET_UNKNOWN":
            raise
        print(f"  could not re-centre: {problem}", flush=True)
        return "refused"
    except BaseException:
        scope.stop()
        raise
    finally:
        scope.let_go()      # the guider's pulses may need the same lead
    return True


HOLD_LEARN = 4.0     # seconds of each learning move: at 20"/s, about 60 pixels
HOLD_RATE = 20.0     # arcsec/s of the hold's moves
HOLD_GAIN = 0.7      # share of the miss each correction takes back: a guider's habit, so it never overshoots
HOLD_SETTLE = 3      # frames kept after a move before the next is judged
HOLD_NO_BETTER = 3   # corrections in a row that leave the miss no smaller: the hold stops
HOLD_MOST = 600.0    # seconds of moving in all, in one run: beyond it the hold stops
HOLD_SLACK_RATIO = 1.5   # one Dec lesson this many times the other: the weaker lost its move to slack
HOLD_SLACK_MOST = 4.0    # seconds: the most slack ever taken up in one reversal
LEARNING = (("RA", +1), ("RA", -1), ("Dec", +1), ("Dec", -1))


class Hold:
    """The photometric hold: the target kept on the same pixels all night,
    for transits (20 October 2026: unguided, the field wandered 80 pixels
    and every star crossed different pixels, the first suspect for a 20 mmag
    floor in the photometry).

    It learns first, as a guider calibrates, each direction on its own: a
    move of HOLD_LEARN seconds east in RA, then back, then the same in Dec,
    each measured by how far the next frames' shifts move (the stacker's
    shift onto the first frame: `session.shifts`). Each direction is learnt
    apart because whether the handset adds a variable RA rate to tracking or
    replaces tracking with it is not known for this mount, and the two would
    make one direction several times stronger than the other. Then, when the
    frames have wandered more than `pixels`, it makes the moves that bring
    them back, HOLD_GAIN of the way. It stops itself when HOLD_NO_BETTER
    corrections in a row leave the miss no smaller, or after HOLD_MOST
    seconds of moving; it learns again after any re-centring (a GoTo may
    swing the tube over the pole, which turns the Dec response round). A
    correction is at most PULSE_LONGEST seconds on each axis, so a big miss
    is taken back over several; a frame that has drifted past DRIFT_LIMIT is
    re-centred by GoTo as in any run. No dithering."""

    def __init__(self, pixels, pulse=None):
        self.pixels = pixels
        self.pulse = pulse          # (axis, rate, seconds) -> moves the mount; set when the run starts
        self.reset()
        self.moved = 0.0            # seconds of moving so far
        self.state = "learn"

    def reset(self):
        """Learn again from the start: after a re-centring or a swing over the pole."""
        self.state = "learn"
        self.lesson = 0             # which of LEARNING is next
        self.before = None          # the shift before the learning move
        self.mark = 0               # how many frames had been kept at the last move
        self.columns = {}           # (axis name, sign) -> pixels of shift per second of move
        self.misses = []            # the miss before each correction
        self.dec_slack = 0.0        # seconds of Dec move the gears' slack swallows on a reversal
        self.dec_sign = None        # the way the Dec motor last turned

    @staticmethod
    def where(track, last=3):
        """The latest shift: the mean of the last few frames'."""
        return np.mean([(x, y) for _, x, y in track[-last:]], axis=0) if track else None

    @staticmethod
    def drifting(track, last=6):
        """The frames' own drift, pixels a second, from the last few: what a
        learning move's measurement must not count as the move's."""
        return guidemath.drift_rate(track, last)

    def due(self, track):
        """Whether a move is due now: never in the HOLD_SETTLE frames after one."""
        if self.state == "off" or len(track) - self.mark < HOLD_SETTLE:
            return False
        if self.state == "learn":
            return True
        return math.hypot(*self.where(track)) > self.pixels

    def learn_slack(self, say=print):
        """The Dec gears' slack, from the two Dec lessons. With no tracking in
        Dec the motor moves the frames as fast either way, so a lesson much
        weaker than the other lost part of its move to slack on the reversal:
        the weak direction is given the strong one's strength, and every Dec
        reversal from now on starts with the slack taken up. 2 November 2026:
        +Dec moved the frames 12.3 px a second and -Dec 2.0, the corrections
        never closed the miss, and the hold gave up mid-transit."""
        plus, minus = (float(np.hypot(*self.columns[("Dec", k)])) for k in (1, -1))
        found = guidemath.slack(plus, minus, HOLD_LEARN, HOLD_SLACK_RATIO, HOLD_SLACK_MOST)
        if found is None:
            return
        sign, self.dec_slack = found
        self.columns[("Dec", -sign)] = -self.columns[("Dec", sign)]
        say(f"  hold: Dec gear slack about {self.dec_slack:.1f} s of move; taken up on each reversal")

    def move(self, name, sign, seconds):
        import mount
        if name == "Dec":
            if self.dec_sign is not None and sign != self.dec_sign:
                seconds += self.dec_slack
            self.dec_sign = sign
        if self.moved + seconds > HOLD_MOST:
            raise interface.Refusal("INVALID_REQUEST", f"the hold has moved {self.moved:.0f} s in all this run")
        self.pulse(mount.RA if name == "RA" else mount.DEC, sign * HOLD_RATE, seconds)
        self.moved += seconds

    def step(self, track, say=print):
        """The next move: a learning one, or a correction."""
        try:
            self._step(track, say)
        except interface.Refusal as stopped:
            say(f"  hold: {stopped.message}; the hold is off")
            self.state = "off"

    def _step(self, track, say):
        now = self.where(track)
        if self.state == "learn":
            name, sign = LEARNING[self.lesson]
            if self.before is not None:
                then, drift, when = self.before
                elapsed = np.mean([row[0] for row in track[-3:]]) - when
                moved = (now - then - drift * elapsed) / HOLD_LEARN
                if math.hypot(*moved) < 0.2:
                    say(f"  hold: a move {'+' if sign > 0 else '-'}{name} did not move the frames; the hold is off")
                    self.state = "off"
                    return
                self.columns[(name, sign)] = moved
                say(f"  hold: {'+' if sign > 0 else '-'}{name} moves the frames {moved[0]:+.1f}, "
                    f"{moved[1]:+.1f} px a second")
                self.lesson += 1
                self.before = None
                if self.lesson == len(LEARNING):
                    self.state = "hold"
                    self.learn_slack(say)
                    say("  hold: learnt; holding from here")
                    self.mark = len(track)
                    return
                name, sign = LEARNING[self.lesson]
            # The drift from the frames since the last move only: a move's own jump is not drift.
            self.before = (now, self.drifting(track[self.mark:]), float(np.mean([row[0] for row in track[-3:]])))
            self.move(name, sign, HOLD_LEARN)
            self.mark = len(track)
            return
        self.correct(now, len(track), say)

    def solve(self, now):
        """Seconds of move in RA and Dec (signed) that take back HOLD_GAIN of
        `now`, each direction with its own learnt strength."""
        return guidemath.solve(self.columns, -HOLD_GAIN * np.asarray(now, float))

    def correct(self, now, kept, say=print):
        """Moves that take back HOLD_GAIN of the shift `now`."""
        import mount
        miss = math.hypot(*now)
        self.misses.append(miss)                # only a correction made comes here
        recent = self.misses[-(HOLD_NO_BETTER + 1):]
        if len(recent) > HOLD_NO_BETTER and all(b >= a for a, b in zip(recent, recent[1:])):
            say(f"  hold: {HOLD_NO_BETTER} corrections left the miss no smaller ({miss:.0f} px); the hold is off")
            self.state = "off"
            return
        try:
            seconds = self.solve(now)
        except np.linalg.LinAlgError:
            say("  hold: RA and Dec move the frames the same way; the hold is off")
            self.state = "off"
            return
        longest = float(np.max(np.abs(seconds)))
        if longest > mount.PULSE_LONGEST:
            # A step of the way, the longest move the mount allows; the next corrections do the rest.
            seconds = seconds * (mount.PULSE_LONGEST / longest)
        say(f"  hold: {miss:.1f} px off; moving {seconds[0]:+.1f} s in RA, {seconds[1]:+.1f} s in Dec")
        for name, s in (("RA", seconds[0]), ("Dec", seconds[1])):
            if abs(s) >= 0.1:
                self.move(name, 1 if s > 0 else -1, abs(s))
        self.mark = kept


def hold_mover(name):
    """The hold's moves on the real mount, each through mount.Mount.pulse
    (its rate and length limits, and the motion lock), refused once the
    target is near the mount's limit or the Sun is up (night_over), with the
    Dec creep the tracking assist set put back after each Dec move."""
    import mount
    scope = mount.Mount(watch=False)
    site = config.load()["site"]

    def pulse(axis, rate, seconds):
        why = night_over(name, site)
        if why:
            raise interface.Refusal("INVALID_REQUEST", f"no more holding moves: {why}")
        try:
            creep = scope.drift_model(site).creep or 0.0
        except (OSError, KeyError, AttributeError, ValueError):
            if axis == mount.DEC:
                print("  hold: the Dec creep is not known; a Dec move leaves the creep off", flush=True)
            creep = 0.0
        try:
            return scope.pulse(axis, rate, seconds, creep=creep)
        finally:
            scope.let_go()          # re-centring, and whoever asks where it points, need the same lead
    scope.let_go()
    return pulse


def assist(session):
    """Trim the Dec motor's creep from the drift the frames themselves show.
    Returns False if it cannot be done (no mount, or no plate solve to tell
    which way up the camera is)."""
    import config
    import mount
    cd = (mount.last_solve() or {}).get("cd")
    if not cd:
        print("  drift assist needs a plate solve by this camera first; skipped", flush=True)
        return False
    times = [t for t, _, _ in session.track]
    residual, sigma = tracking.drift_from_shifts(times, [(x, y) for _, x, y in session.track], cd)
    try:
        scope = mount.Mount(watch=False)
    except (OSError, SystemExit):
        return False
    site = config.load()["site"]
    west = scope.west()
    model = scope.drift_model(site)
    creep = model.creep if model.creep is not None else 0.0
    model.observe(scope.true_hour_angle(site), mount.wrap(scope.radec()[1]),
                  residual - tracking.creep_effect(creep, west), sigma)
    wanted, decided = tracking.next_creep(creep, residual, sigma, west)
    new = scope.dec_creep(wanted)
    model.creep = new
    model.save()
    sure = "" if sigma is None else f" ±{sigma:.2f}"
    print(f"  Tracking assist: Dec drift {residual:+.2f}{sure} arcsec/s; creep "
          f"{creep:+.2f} -> {new:+.2f} ({decided})", flush=True)
    session.track.clear()
    return True


def pick_exposure(gain, calibration_for):
    """Try a few exposure lengths and keep the longest whose stars are still
    round and tight: the most light per frame the tracking allows tonight."""
    trials = []
    print("Tracking test:")
    with Camera(gain=gain) as cam:
        for seconds in TRIAL_EXPOSURES:
            mosaic, header = cam.frame(seconds)
            lum = stacking.prepare(mosaic, calibration_for(seconds), mono=is_mono(header)).sum(axis=2)
            q = stacking.quality(lum, stacking.find_stars(lum))
            trials.append((seconds, q))
            shape = "no stars" if q["fwhm"] is None else \
                f"FWHM {q['fwhm']:.1f}  roundness {q['roundness']:.2f}  stars {q['stars']}"
            print(f"  {seconds} s  {shape}", flush=True)
    chosen = stacking.choose_exposure(trials)
    if chosen is None:
        raise interface.Refusal("NO_STARS", "No stars in any trial exposure: cloud, or "
                                "badly out of focus.")
    print(f"Selected exposure: {chosen} s")
    return float(chosen)


def short_changed(taken, exposure):
    """The typical time between frames, if it is less than the exposure
    asked for, which no camera doing as it is told can manage; None
    otherwise. On 6 October 2026 the 183C delivered a "15 s" frame every
    11.6 s: it was exposing for about two-thirds of what it was asked."""
    times = sorted(t for t in taken if t)
    gaps = [b - a for a, b in zip(times, times[1:])]
    if len(gaps) < 5:
        return None
    typical = float(np.median(gaps))
    return typical if typical < 0.97 * exposure else None


def stacks_here():
    """Whether the quality pass runs inside this run. Never in a job or a night's schedule: the camera is held, and the runner stops the mount for a pause, or
    starts the next target, only once the run has ended (31 December 2026: a pause waited six minutes on a stack in the demo)."""
    return bool(config.DEMO and not os.environ.get("TY_SCHEDULED") and not os.environ.get("TY_JOB"))


def restack_later(folder, say=lambda line: print(line, flush=True)):
    """The quality pass (restack.py, which then searches the session) in the
    background at low priority, so the run ends as soon as its frames are in
    and the telescope goes on to the next step. 2 November 2026: the
    person had said many times that processing goes on in the background
    while the scope does the next job; the pass and the search still held
    it after every run. A job of its own (./ty jobs), its lines in its log."""
    folder = Path(folder)
    command = [sys.executable, str(config.SRC / "restack.py"), str(folder)]
    if os.name != "nt":
        command = ["nice", "-n", "19", *command]
    try:
        job_id = jobs.launch(f"restack-{folder.parent.name}", command, why="the run's quality pass and search",
                             cwd=ROOT)
        say(f"The quality pass and the search go on in the background (job {job_id}, ./ty jobs); "
            "the telescope is free.")
    except (OSError, SystemExit) as problem:
        say(f"  (the quality pass would not start in the background: {problem}; restack.py {folder} later)")
        return
    # A star another project asked for is measured after the quality pass, whether
    # that finished or not: every frame is measured, and nothing of the pass is used.
    try:
        import askedfor
        if askedfor.request(folder.parent.name):
            jobs.launch(f"photometry-{folder.parent.name}", ["nice", "-n", "19"][:0 if os.name == "nt" else 3]
                        + [sys.executable, str(config.SRC / "photometry.py"), str(folder)], after=(f"{job_id}:ended",),
                        why="the star asked for, measured from the frames just taken", cwd=ROOT)
            say("Its brightness is measured after that.")
    except (Exception, SystemExit) as problem:      # noqa: BLE001 - the frames are kept; only the measuring waits
        say(f"  (its brightness is not measured yet: {problem}; photometry.py {folder} later)")


LIVE_MINUTES = 120  # how long the live view carries on after cloud has stopped a run


def watch_on():
    """Leave the live view running after cloud has stopped the run, so the
    page shows the sky as it is and not the last spoiled frame. It uses the
    camera only, ends by itself, and gives way to the next run."""
    command = [sys.executable, str(config.SRC / "liveview.py"), "--after-run", "--exposure", "5",
               "--minutes", str(LIVE_MINUTES)]
    try:
        jobs.launch("liveview-after-run", command, kind="routine", why="the sky shown after cloud stopped a run",
                    cwd=ROOT)
        print(f"Live view left running for up to {LIVE_MINUTES} minutes: the page shows the sky now.",
              flush=True)
    except OSError as problem:
        print(f"  (the live view would not start: {problem})", flush=True)


DAWN_SUN = -15.0    # degrees: the Sun higher than this ends a --through-cloud run
LIMIT_MARGIN = 0.25  # hours inside the mount's hour-angle limit at which it ends
NIGHT_CHECK = 300   # seconds between checks of the Sun and the target


def night_over(name, site, when=None):
    """Why a --through-cloud run must end now, or None: the Sun nearly up,
    or the target too far past the meridian for the mount to follow."""
    import mount
    from astropy.coordinates import AltAz, get_sun
    from astropy.time import Time
    when = when or Time.now()
    sun = get_sun(when).transform_to(AltAz(obstime=when, location=mount.location(site))).alt.deg
    if sun > DAWN_SUN and not config.DEMO:              # the pretend sky is a night's at any hour
        return f"the Sun is {sun:.0f}° up"
    return past_limit(name, site, when)


def sky_over(name):
    """The security camera's word on this target's own part of the sky, "unknown" without its map."""
    import mount
    import skycam
    target = mount.find_target(name)
    return skycam.over(target["ra"], target["dec"], config.load()["site"])


def past_limit(name, site, when=None):
    """Why the mount must not follow `name` any longer, or None. Asked in every
    run that moves the mount, however its end was set: until 19 December 2026
    one given --frames or --accepted never asked."""
    import mount
    from astropy.time import Time
    when = when or Time.now()
    try:
        hour_angle, _, _ = mount.where(mount.find_target(name), site, when)
    except interface.Refusal:
        return None                      # not a catalogue name: only dawn ends it
    if hour_angle / 15 > mount.max_hour_angle() - LIMIT_MARGIN:
        return f"{name} is {hour_angle / 15:.1f} h past the meridian, near the mount's limit"
    return None


DITHER = 1.5        # arcminutes a dither aims off the target: tens of pixels, so the
                    # camera's pattern lands on other stars, small enough to keep the framing


GUIDED_DITHER = 12.0   # arcseconds a guided dither moves the guider's lock: about 8 imaging pixels binned
                       # 2x2 (1.47"/px), within forum practice of 5 to 10 (docs/autoguiding.md)


def guided_dither(args, rng):
    """A dither while guided: the guider's lock moved, no GoTo, and its
    settling waited for. Says how far and how long it took."""
    (dx, dy), how = args.supervisor.dither(args.dither_size, rng)
    import guider
    print(f"  dithering: the guider's lock moved {math.hypot(dx, dy) * guider.SCALE:.0f}\" ({how})", flush=True)


def dither_offset(rng, size=DITHER):
    """Arcminutes east and north to aim off the target: a random direction,
    between half and all of `size` away, so no two dithers sit together."""
    angle = rng.uniform(0, 2 * math.pi)
    reach = rng.uniform(size / 2, size)
    return reach * math.cos(angle), reach * math.sin(angle)


SKY_LIT = 1.3       # the sky this much brighter than in the kept frames: cloud lit by the town, or a light
ALL_GONE = 0.05     # stars below this share of their kept brightness: gone, not dimmed
PAUSED_NOTE = 900   # seconds between reminders that a --through-cloud run is still paused


def retakes(log, asked):
    """Frames to take over the `asked` count, one for each frame rejected,
    so a run ends with as many good frames as it can (the person asked for
    this on 18 October 2026, rather than making do with fewer). At most a
    quarter more, and none once RETAKE_GIVE_UP frames in a row have been
    rejected: that is cloud, not bad luck."""
    measured = judged(log)
    latest = measured[-RETAKE_GIVE_UP:]
    if len(latest) == RETAKE_GIVE_UP and not any(f["accepted"] for f in latest):
        return 0
    lost = sum(1 for f in measured if not f["accepted"])
    return min(lost, max(2, asked // 4))


def stop_for(index, frames, log, elapsed_s, minutes=None, cloud_stop=CLOUD_STOP):
    """Why a run takes no more frames after `index` of them, or None to take
    another: "time", its minutes are up, however many frames were lost on
    the way (1 November 2026: lost frames stretched a 75-minute patrol
    towards three hours and the plan's next targets); "frames", its frames
    and their retakes are in; "cloud", with no fixed number, the last
    `cloud_stop` measured frames were all rejected; "lost", the last
    LOST_STOP would not line up. The run's loop and
    nightreplay.py both ask this."""
    if minutes and elapsed_s >= 60 * minutes:
        return "time"
    # "lost": frames that will not line up long after the plate-solved
    # re-centre at UNALIGNED, with or without a frame count (2 December 2026:
    # Tabby, 92 frames with round stars and 1 usable, the field moving).
    lost = judged(log)[-LOST_STOP:]
    if len(lost) == LOST_STOP and all(f.get("unaligned") for f in lost):
        return "lost"
    if frames:
        return None if index < frames + retakes(log, frames) else "frames"
    latest = judged(log)[-cloud_stop:]
    # A frame good enough to keep that would not line up on the reference
    # says the aim or the reference is wrong, not that cloud has come: 5
    # November 2026, M81 and M82's clear frames, after a centring, were
    # counted as twenty rejected and called "haze or thin cloud".
    if len(latest) == cloud_stop and not any(f["accepted"] or f.get("unaligned") for f in latest):
        return "cloud"
    return None


def judged(log):
    """The frames that were measured. A frame the live stack had no time for
    is logged with no figures and no verdict: it says nothing about cloud,
    and counting it as rejected would stop a clear night's run whenever the
    laptop fell behind."""
    return [f for f in log if f.get("flux") is not None]


def what_dimmed(log, last=CLOUD_STOP):
    """What the last rejected frames say about why, with the sky's evidence
    after it: one shared look (clouds.evidence) at the satellite and the
    airports and whether they agree, kept beside the frames' figures in
    cloud_evidence.jsonl (10 November 2026: the cloud data is the first
    thing to look at when the stars go)."""
    levels = dimming(log, last)
    found = None
    try:
        import clouds
        found = clouds.evidence(context=None if levels is None else
                                {"stars_pct": round(100 * levels[0]), "sky_pct": round(100 * levels[1]),
                                 **{k: f.get(k) for f in log[-1:] for k in ("exposure", "filter")
                                    if f.get(k) is not None}})
    except (Exception, SystemExit):     # noqa: BLE001 - no config.toml is a SystemExit: the message goes out without it
        pass
    said = what_dimmed_frames(levels, found["satellite"] if found else None)
    return f"{said}. {clouds.evidence_words(found)}" if found else f"{said}. No cloud data: unknown, not clear"


def dimming(log, last=CLOUD_STOP):
    """The last frames' stars and sky against the frames kept, as fractions,
    or None with fewer than three kept to compare."""
    log = judged(log)
    kept = [f for f in log if f["accepted"]]
    recent = log[-last:]
    if len(kept) < 3 or not recent:
        return None
    stars = float(np.median([f["flux"] for f in recent])) / max(float(np.median([f["flux"] for f in kept])), 1e-6)
    sky = float(np.median([f["background"] for f in recent])) / max(float(np.median([f["background"] for f in kept])), 1e-6)
    return stars, sky


def what_dimmed_frames(levels, seen):
    """What the frames' figures (dimming()) and the satellite's verdict say
    about why, in words, with what to look at. The frames cannot tell high
    haze from dew on the mirrors (both dim the stars and leave the sky no
    brighter); the person outside can, by looking up. On 15 October 2026 it
    was haze, not dew."""
    if levels is None:
        return "cloud?"
    stars, sky = levels
    levels = f"stars at {100 * stars:.0f}% of their kept brightness, sky at {100 * sky:.0f}%"
    # The satellite first: 5 November 2026, dimmed stars were put down to dew
    # and the dawn flats skipped, while Meteosat showed cloud over the site
    # all night. Dew is only mentioned when the satellite sees no cloud.
    if seen in ("cloud", "thin or broken cloud"):
        return f"{levels}: {seen} over the site on the satellite"
    if sky > SKY_LIT:
        return f"{levels}: cloud lit by the town, or a light shining in"
    if stars < ALL_GONE:
        return f"{levels}: thick cloud, or something in front of the telescope"
    if seen is None:
        return f"{levels}: haze or thin cloud (no satellite verdict to tell)"
    return (f"{levels}: the satellite sees clear sky over the site, so haze too thin for it, or dew "
            "on the mirrors. Look up: if the sky is clear, look down the tube for dew")


def capture_rule(args):
    """--accepted's rule (goals.capture_rule's shape): accepted frames
    wanted, the time cap (--minutes) and the frame cap (--most)."""
    import goals
    most = getattr(args, "most", None) or \
        args.accepted + max(2, math.ceil(goals.REJECT_ALLOWANCE * args.accepted))
    return {"accepted": args.accepted, "cap_minutes": args.minutes, "most_frames": most}


def goal_stop(log, taken, elapsed_s, rule):
    """Why a run given a goal (goals.capture_rule's rule) stops now, or None
    to go on: the frame log as the run keeps it. shoot.py and nightreplay.py
    both stop by this.

    A frame the live stack had no time to measure is counted with the
    accepted only at the share of measured frames that were accepted, so
    reaching the goal is not taken on trust. Frames lost to cloud are told
    apart from other rejections (outcome.cause): cloud costs time, the
    others cost frames."""
    import goals
    import outcome
    measured = judged(log)
    kept = sum(1 for f in measured if f["accepted"])
    unmeasured = len(log) - len(measured)
    rate = kept / len(measured) if measured else 1.0
    accepted = kept + int(unmeasured * rate)
    cloud = sum(1 for f in measured if not f["accepted"] and outcome.cause(f) == "cloud")
    in_row = 0
    for f in reversed(measured):
        if f["accepted"]:
            break
        if outcome.cause(f) != "cloud":
            in_row += 1
    go, why = goals.keep_capturing(accepted, taken, in_row, elapsed_s, rule, cloud)
    return None if go else why


def goal_reached(session, taken, elapsed_s, args, keep=True):
    """(go on?, why it stops) for a run given --accepted (Phase 2 of
    docs/observing-plan-spec.md): it keeps going until that many frames are
    accepted. A camera stall costs time, which runs to --minutes; a rejected
    frame costs a frame, which runs to --most. A frame set aside while the
    live stack was behind counts with the accepted: the quality pass judges
    it, and the stacked share is measured over both. When it stops, why is
    kept in capture.json beside the frames."""
    rule = capture_rule(args)
    log = session.log
    why = goal_stop(log, taken, elapsed_s, rule)
    go = why is None
    if not go and keep:
        import outcome
        measured = judged(log)
        rejected = [f for f in measured if not f["accepted"]]
        # Kept apart as the run knew them: the quality pass (restack.json)
        # says how many were stacked, which is what the goal is judged on.
        records.write(session.folder / "capture.json",
                      {"rule": rule, "stopped_by": why, "taken": taken,
                       "accepted": sum(1 for f in measured if f["accepted"]),
                       "unmeasured": len(log) - len(measured),
                       "rejected": len(rejected),
                       "cloud": sum(1 for f in rejected if outcome.cause(f) == "cloud"),
                       "seconds": round(elapsed_s, 1)}, indent=None)
    return go, why


def frames_asked(frames, minutes):
    """The frames a run is asked for: as given; with only --minutes, as many
    as the minutes allow (0: until the time is up or cloud stops it); else
    60. On 4 November 2026 "./ty shoot NGC 3310 --minutes 90" took the
    default 60 frames and their retakes, and would have stopped after half
    an hour had the plan started it on time (found by nightreplay.py)."""
    if frames is not None:
        return frames
    return 0 if minutes else 60


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("name", help="what it is a picture of; a catalogue name allows re-centring")
    ap.add_argument("--frames", type=int, default=None,
                    help="how many to take; 0 carries on until cloud stops it (default: 60, or with --minutes "
                         "and no --frames, as many as the minutes allow)")
    ap.add_argument("--minutes", type=float,
                    help="stop after this many minutes of imaging, however many frames were lost on the way")
    ap.add_argument("--accepted", type=int, metavar="N",
                    help="keep going until N frames are accepted: camera stalls run to --minutes (needed), "
                         "rejected frames to --most; the two counted apart (goals.py)")
    ap.add_argument("--most", type=int, metavar="N",
                    help="with --accepted: the most frames to take (default: half as many again, at least 2 more)")
    ap.add_argument("--exposure", default=None,
                    help="seconds per frame, 'auto' to test what the tracking allows, or with --guide 'ladder' "
                         "for the longest guided sub the kept ladder found round stars at (ladder.py)")
    ap.add_argument("--gain", type=int, default=None,
                    help="the camera's gain (default [imaging] gain, 1500 unless set: the owner's 183M)")
    ap.add_argument("--recentre", type=int, metavar="N", default=0,
                    help="also re-centre every N frames, whatever the drift")
    ap.add_argument("--no-recentre", action="store_true", help="never move the mount")
    ap.add_argument("--no-refocus", action="store_true",
                    help="do not focus again during the run when the stars widen or the focuser's temperature moves "
                         "(refocus.py). Off by itself with --hold, in the demo, and without the camera keeper")
    ap.add_argument("--dither", type=int, metavar="N", default=0,
                    help="every N frames, re-centre a little off the target (about 1.5'), so the camera's "
                         "own pattern falls on different stars and averages away")
    ap.add_argument("--dither-first", action="store_true",
                    help="re-centre a little off the target before the first frame, so a second look at a "
                         "candidate puts it on different pixels from the first")
    ap.add_argument("--through-cloud", action="store_true",
                    help="with --frames 0: cloud pauses the run instead of ending it; it re-centres when "
                         "the stars come back, and ends at dawn or when the target nears the mount's limit")
    ap.add_argument("--assist", action="store_true",
                    help="trim the Dec motor's creep from the drift the frames show")
    ap.add_argument("--dec-one-way", choices=("north", "south"),
                    help="with --guide: pulse Dec only this way, against the drift, so its slack is never "
                         "crossed (10 November 2026: both ways, Dec swung 10\" RMS and trailed the stars)")
    ap.add_argument("--guide", action="store_true",
                    help="autoguide through the guide camera's ST4 lead (docs/autoguiding.md): starts the guider "
                         "or uses one already guiding, pauses it around every GoTo, keeps the Dec creep off, and "
                         "waits for it to settle before each frame. Not with --hold, --assist, --dither or "
                         "--no-recentre. Not yet proven on the sky")
    ap.add_argument("--ladder", nargs="?", const="30,60,120,180,300", metavar="SECONDS,...",
                    help="with --guide: the sub-length ladder (ladder.py): --ladder-frames guided frames at each "
                         "length in turn (default 30,60,120,180,300 s), the sensor kept cold between them, then "
                         "each length judged on its stars against the shortest, and the longest that kept them "
                         "round kept for --exposure ladder. Needs the filter wheel's light path; --filter picks the "
                         "band (default L)")
    ap.add_argument("--ladder-frames", type=int, default=None, metavar="N",
                    help="with --ladder: frames at each length (default 3)")
    ap.add_argument("--dither-size", type=float, metavar="ARCSEC",
                    help=f"with --guide: how far a dither moves the guider's lock, in arcseconds (default "
                         f"{GUIDED_DITHER:g}, about 8 binned imaging pixels); each is a random way, between half "
                         "and all of it, from the lock the last re-centre set, never added to the last")
    ap.add_argument("--hold", type=float, metavar="PX",
                    help="for transits: keep the target within PX pixels of where the first frame had it, "
                         "learning first how small moves shift the frames; no dithering")
    ap.add_argument("--filter", metavar="NAME",
                    help="on a light path with the filter wheel: the filter for the whole run, moved to, read "
                         "back and focused (its offset from L) before the first frame; default the target's goals' "
                         "filter, L when they name none. Refused on a light path without the wheel (the 183C's)")
    ap.add_argument("--blocks", metavar="FILTER:MINUTES,...",
                    help="on a light path with the filter wheel: several filters in turn, such as R:10,G:10,B:10, "
                         "each its own session with its own filter transaction, and the cooled sensor kept cold "
                         "between them (one cool-down, one warm-up); in place of --filter, --minutes and --frames. "
                         "FILTER@TARGET:MINUTES moves on to another target from that block on (its GoTo checked "
                         "in the dry run), still cold")
    ap.add_argument("--focus-as-is", action="store_true",
                    help="approved by the person for this run only: a filter with no measured focus offset is "
                         "imaged at the focus as it stands, nothing moved, every frame labelled focus not proven "
                         "(TY_FOCFIX); the star-size check after the change still stops a run gone soft")
    ap.add_argument("--no-save", action="store_true", help="do not keep the raw frames")
    ap.add_argument("--no-restack", action="store_true", help="skip the final quality pass")
    ap.add_argument("--no-live", action="store_true",
                    help="when cloud stops the run, do not leave the live view running")
    ap.add_argument("--profile", action="store_true", help="report where the time went")
    ap.add_argument("--dry-run", action="store_true",
                    help="say what would be done; no camera, no mount")
    ap.add_argument("--json", action="store_true", help="answer in JSON once the run is over")
    args = ap.parse_args()
    args.asked = time.time()        # the first stage of the run's timings (Session.stage)
    if args.accepted is not None:
        if args.accepted < 1 or not args.minutes:
            ap.error("--accepted needs a count of 1 or more and --minutes, the time it may run to")
        if args.frames is not None:
            ap.error("--accepted takes the place of --frames")
        # What the page shows as asked; the run ends by goal_reached().
        args.frames = capture_rule(args)["most_frames"]
    if args.blocks:
        if args.filter or args.minutes or args.frames is not None or args.accepted is not None:
            ap.error("--blocks gives each filter its minutes: not with --filter, --minutes, --frames or --accepted")
        try:
            args.blocks = filters.blocks(args.blocks)
        except ValueError as problem:
            ap.error(f"--blocks: {problem} (here the number is minutes)")
        others = {name.partition("@")[2] for name, _ in args.blocks} - {"", args.name}
        if others and args.no_recentre:
            # A block of another target with the mount left where it is would
            # be that target's name on this one's frames.
            ap.error(f"--blocks with another target ({', '.join(sorted(others))}) moves the mount to it: "
                     "not with --no-recentre")
    args.frames = frames_asked(args.frames, args.minutes)
    if args.dither and args.no_recentre:
        ap.error("--dither moves the mount between frames; it cannot go with --no-recentre")
    if args.hold and (args.dither or args.dither_first or args.no_recentre):
        ap.error("--hold keeps the stars on the same pixels: not with --dither or --no-recentre")
    if args.guide:
        clash = [name for name, on in (("--hold", args.hold), ("--assist", args.assist),
                                       ("--no-recentre", args.no_recentre)) if on]
        if clash:
            ap.error(f"--guide gives the guider RA and Dec: not with {', '.join(clash)}")
    if args.dither < 0:
        ap.error("--dither N: every N frames, N 1 or more (0, the default, is none)")
    if args.dither_size is not None:
        import guider
        most = guider.DITHER_MOST_PX * guider.SCALE
        if not (math.isfinite(args.dither_size) and 0 < args.dither_size <= most):
            ap.error(f"--dither-size: above 0 and at most {most:.0f}\" (the guider's {guider.DITHER_MOST_PX:g} px)")
    if args.dither_size is not None and not args.guide:
        ap.error("--dither-size is for --guide's dithers; an unguided dither is a GoTo about 1.5' off")
    if args.dither_size is None:
        args.dither_size = GUIDED_DITHER
    # This rig's own usual frame and gain ([imaging] exposure and gain), the
    # owner's 2 s and 1500 unless set: another camera's gain scale is its own.
    asked_exposure = args.exposure is not None
    usual = config.hardware().get("imaging", {})
    if args.exposure is None:
        args.exposure = str(usual.get("exposure") or 2)
    if args.gain is None:
        args.gain = int(usual.get("gain") or 1500)
    if args.exposure == "ladder" and not args.guide:
        ap.error("--exposure ladder is the longest guided sub the ladder found: it needs --guide")
    args.ladder_lengths = None
    if args.ladder_frames is not None and not args.ladder:
        ap.error("--ladder-frames goes with --ladder")
    if args.ladder:
        import ladder
        if not args.guide:
            ap.error("--ladder measures guided subs: it needs --guide")
        if args.blocks or args.minutes or args.accepted is not None or asked_exposure:
            ap.error("--ladder sets each length's exposure and frames itself: not with --blocks, --minutes, "
                     "--frames, --accepted or --exposure")
        if args.no_save:
            ap.error("--ladder judges each length from its raw frames: not with --no-save")
        try:
            args.ladder_lengths = ladder.lengths(args.ladder)
        except ValueError as problem:
            ap.error(f"--ladder: {problem}")
        args.ladder_frames = args.ladder_frames or ladder.FRAMES
        if args.ladder_frames < 1:
            ap.error("--ladder-frames: 1 or more")
        band = args.filter or filters.DEFAULT
        args.filter = None
        args.blocks = ladder.blocks(args.ladder_lengths, args.ladder_frames, band)
        args.block_exposures = list(args.ladder_lengths)
        args.block_frames = args.ladder_frames
        args.ladder_band = band
    work = (lambda: plan(args)) if args.dry_run else (lambda: run(args))
    return interface.main("shoot.dry_run" if args.dry_run else "shoot", work, args.json)


def plan(args):
    """What a run would do, checked against the mount's limits, with nothing
    touched."""
    import config
    import mount
    out = {"target": args.name, "frames": args.frames, "exposure": args.exposure,
           "gain": args.gain, "keeps_raw_frames": not args.no_save,
           "quality_pass": not (args.no_save or args.no_restack), "would_move": False,
           "dither_every": getattr(args, "dither", 0) or None,
           # The hold moves the mount in small steps all through the run.
           "hold_px": getattr(args, "hold", None),
           "guided": bool(getattr(args, "guide", False))}
    if out["guided"] and out["dither_every"]:
        out["dither"] = f"the guider's lock, {args.dither_size:g}\" (half to all of it, a random way), no GoTo"
    if out["guided"]:
        import phd2
        out["guider"] = f"PHD2 at {phd2.address()}: asked to guide after the first GoTo, or used if already guiding"
    site = (config.load() if config.FILE.exists() else config.example())["site"]
    if not args.no_recentre:
        try:
            goto = mount.plan_goto(args.name, site)
            goto.pop("side_note", None)
            out.update(would_move=True, goto=goto)
        except interface.Refusal as refusal:
            needs = [what for what, on in (("--guide", out["guided"]), ("--dither", out["dither_every"]),
                                           ("--hold", out["hold_px"])) if on]
            if needs:
                # Guiding, dithering and the hold need the mount: a run that
                # cannot reach its target is not one of those.
                raise interface.Refusal(refusal.code_name, f"{refusal.message} ({', '.join(needs)} needs the "
                                        "mount at the target)") from None
            # Otherwise shoot.py carries on without the mount when it cannot be moved.
            out["goto"] = {"would_move": False, "error": refusal.as_error()}
    if getattr(args, "blocks", None):
        out["blocks"], target = [], args.name
        for name, minutes in args.blocks:
            name, _, other = name.partition("@")
            if other and other != target:
                target = other
                try:
                    goto = mount.plan_goto(target, site)
                    goto.pop("side_note", None)
                    out.setdefault("later_gotos", []).append(goto)
                except interface.Refusal as refusal:
                    out.setdefault("refused", []).append({"target": target, "why": str(refusal),
                                                          "code": refusal.code_name})
            out["blocks"].append({"target": target, "filter": name, "minutes": round(minutes, 1)})
            if getattr(args, "block_exposures", None):
                out["blocks"][-1].update(exposure_s=args.block_exposures[len(out["blocks"]) - 1],
                                         frames=args.block_frames)
        for name, _ in ((n.partition("@")[0], m) for n, m in args.blocks):
            try:
                if not args.focus_as_is:
                    filters.steps_between(filters.DEFAULT, name)
            except interface.Refusal as refusal:
                out.setdefault("refused", []).append({"filter": name, "why": str(refusal),
                                                      "code": refusal.code_name})
    for key, value in out.items():
        print(f"{key}: {value}")
    if out.get("refused"):
        # A plan with a later GoTo or a filter change that would be refused
        # is not one to start: the dry run fails, with the first reason's
        # code, so a caller cannot take it for a plan that will run.
        first = out["refused"][0]
        raise interface.Refusal(first["code"], "Not a plan to start: " + "; ".join(
            f"{r.get('target') or r.get('filter')}: {r['why']}" for r in out["refused"]))
    return out


RUN_LOCK = config.DATA / "cache" / "imaging.lock"
# A run stops itself with this much disk left: the stack, the quality pass
# and every other program still need room. 24 October 2026: a run of the
# Moon at a frame a second kept 33 MB a frame and left 5 GB in 25 minutes.
MIN_FREE = 3e9


def disk_full(folder, least=None):
    """True when the disk holding `folder` has less than MIN_FREE free."""
    import shutil
    path = Path(folder)
    while not path.exists() and path != path.parent:
        path = path.parent
    return shutil.disk_usage(path).free < (MIN_FREE if least is None else least)


wheel_in_train = filters.wheel_in_train


def in_the_path(expected=None):
    """(position, name) the wheel confirms is in the light path, or a refusal
    (FILTER_NOT_CONFIRMED) saying why there is none, or that it is not the
    `expected` position (the filter the step asked for): a train with the
    wheel keeps no frame without a confirmed filter, never one unlabelled,
    guessed or other than asked for."""
    said = []
    found = sxwheel.confirmed(say=said.append)
    if found is None:
        why = said[-1] if said else "the filter wheel confirmed no position"
        raise interface.Refusal("FILTER_NOT_CONFIRMED", f"Stopped before keeping a frame: {why}. A light path "
                                "with the filter wheel keeps frames only in a filter the wheel has confirmed "
                                "(./ty sxwheel status).")
    if expected is not None and found[0] != expected["position"]:
        raise interface.Refusal("FILTER_NOT_CONFIRMED", f"Stopped before keeping a frame: the wheel says "
                                f"{found[1]} (position {found[0]}), not {expected['name']} (position "
                                f"{expected['position']}), which this step asked for.")
    return found


def warm(cam, say=None):
    """The end of a run, however it ended: a cooled camera's sensor brought up
    gently before its cooler goes off (altair.py's warm_up, which is bounded
    in time and turns the cooler off whatever happens); nothing for any other
    camera. Never raises: a run that stopped on an error keeps that error."""
    say = say or (lambda line: print(f"  {line}", flush=True))
    warm_up = getattr(cam, "warm_up", None)
    if not warm_up:
        return
    try:
        warm_up(say=say)
    except Exception as problem:
        say(f"camera: the warm-up failed ({problem}); closing the camera turns the cooler off")


def hold_the_rig(name, path=None):
    """The mount and camera for this run alone: an open file locked for as
    long as the run lives (the lock goes with the process, however it ends).
    A second run refuses to start rather than share them: on 18 October 2026
    a patrol's second look at M33 started while M34 was imaging, and its
    GoTo swung the tube over the pole in the middle of M34's frames."""
    path = Path(path or RUN_LOCK)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+", encoding="utf-8")
    try:
        if os.name == "nt":
            import msvcrt
            # Windows locks are enforced on reading as well, so the byte
            # locked lies well past the holder's name, which another run
            # must still be able to read to say who has the rig.
            handle.seek(1 << 20)
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        try:
            handle.seek(0)
            holder = handle.read().strip() or "another run"
        except OSError:
            holder = "another run"
        handle.close()
        raise interface.Refusal("INVALID_REQUEST", f"Another imaging run has the mount and camera ({holder}); "
                                "it must finish or be stopped (./ty run stop) first.")
    handle.seek(0)
    handle.truncate()
    handle.write(f"{name}, process {os.getpid()}, since {time.strftime('%H:%M:%S')}")
    handle.flush()
    return handle


def run(args):
    """The run as a job (jobs.py): its blocks the steps, each block ended a
    milestone, so ./ty jobs says where it is and what follows can be queued."""
    blocks = getattr(args, "blocks", None)
    steps = [f"{n} for {m:g} min" for n, m in blocks] if blocks else None
    # Star focus before any sky frame (17 December 2026): a focuser still at a
    # light's focus goes back in; anywhere else it is left as it is.
    import focus
    focus.ready_for_stars()
    with activity.job(f"shoot-{args.name}", steps=steps):
        return _run(args)


def _run(args):
    rig = hold_the_rig(args.name)     # kept open, so locked, for the whole run
    args.supervisor = None
    if getattr(args, "guide", False):
        import guider
        site = (config.load() if config.FILE.exists() else config.example())["site"]
        args.supervisor = guider.supervisor(site=site, say=lambda line: print(line, flush=True),
                                            dec_one_way=getattr(args, "dec_one_way", None))
    try:
        import keeper
        with keeper.session(say=lambda line: print(line, flush=True)):      # cold before, and after
            if getattr(args, "ladder_lengths", None):
                return run_ladder(args)
            if getattr(args, "blocks", None):
                return in_blocks(args)
            return lent_held(args)
    finally:
        try:
            if args.supervisor:
                # The guider stopped (if this run started it) and the Dec creep put back.
                args.supervisor.stop()
        finally:
            # Let go as the run ends, however it ends (the guider's stop
            # failing too): on 1 November 2026 a run stopped by a jammed
            # camera kept the lock while anything still held its error, and
            # the next run in the same process was refused.
            rig.close()


def run_ladder(args):
    """--ladder: the lengths as blocks of one filter, each block's frames
    then judged on their stars, and the result kept (ladder.py)."""
    import ladder
    done, failure = [], None
    try:
        done = in_blocks(args).get("blocks", [])
    except interface.Refusal as refusal:
        failure = refusal
        print(f"  the ladder stopped: {refusal.message}; judging what it took", flush=True)
    # Every length asked for has a row, taken or not: a failed or missing
    # block is a failed rung, never left out.
    by_length = {}
    for r in done:
        if r and r.get("folder"):
            by_length[float(r["exposure_s"])] = r["folder"]
    rows = []
    for length in args.ladder_lengths:
        folder = by_length.get(float(length))
        rows.append(ladder.measure(folder, length, args.ladder_band, args.ladder_frames) if folder
                    else ladder.not_taken(length, args.ladder_frames,
                                          "not taken" + (f" ({failure.message})" if failure else "")))
    rows, longest = ladder.judge(rows)
    result = ladder.keep(args.name, args.ladder_band, rows, longest)
    print()
    ladder.report(result, say=lambda line: print(line, flush=True))
    if failure:
        raise failure
    return {"ladder": result}


def in_blocks(args):
    """--blocks: one session per filter, in turn, under the one rig lock.
    4 November 2026: each filter as its own run warmed the cooled sensor at
    its end and cooled it again from the air's temperature at the next start,
    15-20 minutes lost at every change. Here a block that ends on its minutes
    leaves the sensor cold for the next one (the camera is closed only for the
    filter transaction and the re-centre, as at every dither); the last block,
    and any block that ends otherwise (cloud, a stop, an error, a refusal),
    warms it as every run does. Each filter keeps every check of its own: the
    focus offset (REFOCUS_NEEDED), the wheel's confirmed position."""
    import mount
    results, skipping = [], None
    # Each block on tonight's schedule, so the console shows them with their
    # times and ticks them off (schedule.py add_session); never a reason to stop.
    labels, target = [], args.name
    for name, minutes in args.blocks:
        band, _, other = name.partition("@")
        target = other or target
        labels.append((f"{target} {band}, {minutes:g} min", minutes))
    try:
        import schedule
        ids = schedule.add_session(labels, os.getpid())
    except Exception as problem:
        print(f"  (the blocks are not on the schedule: {problem})", flush=True)
        schedule, ids = None, [None] * len(labels)

    def mark(index, status, kept_minutes=None):
        if schedule is not None and ids[index]:
            try:
                schedule.mark_block(ids[index], status, kept_minutes)
            except Exception as problem:     # the console's, never a reason to stop
                print(f"  (the block is not marked {status} on the schedule: {problem})", flush=True)

    try:
        # The camera opened once for the whole session and lent to every
        # opening in it (camera.lend): the blocks, the re-centres and their
        # plate solves, so the cooled sensor's cooler never stops between them.
        # The wheel turns between frames, with no exposure in flight. A sensor
        # left cold by any way out is warmed before the camera is closed.
        from camera import lend
        if os.environ.get("TY_NO_LEND"):     # each block opens its own camera, as before lend()
            return run_blocks(args, mount, results, skipping, mark)
        with Camera(gain=args.gain) as kept, lend(kept):
            try:
                return run_blocks(args, mount, results, skipping, mark)
            finally:
                warm(kept)
    finally:
        if schedule is not None:
            try:
                schedule.end_session(os.getpid())
            except Exception as problem:
                print(f"  (the session's end is not marked on the schedule: {problem})", flush=True)


def run_blocks(args, mount, results, skipping, mark):
    """in_blocks' loop, each block marked on the schedule by `mark`."""
    for number, (name, minutes) in enumerate(args.blocks, 1):
        last = number == len(args.blocks)
        # FILTER@TARGET: this block and the ones after it are of another
        # target, reached by the project's own GoTo and re-centre with all its
        # checks. A target whose GoTo is refused when its turn comes (too low,
        # past the meridian limit) is skipped with all its blocks: a run that
        # cannot re-centre carries on where it points, which here would be the
        # last target's sky filed under this one's name.
        name, _, target = name.partition("@")
        if target:
            args.name, skipping = target, None
        if not skipping:
            # Every block, not only a new target's: one that reached the
            # mount's limit in its last block is refused here too.
            try:
                mount.plan_goto(args.name, config.load()["site"])
            except interface.Refusal as refusal:
                skipping = args.name
                print(f"\nSkipping {args.name} and its blocks: {refusal}", flush=True)
        if skipping:
            mark(number - 1, "skipped")
            if last and args.ended_on_time and args.keep_cold:
                warm_after_block(args)   # the last block taken left the sensor cold
            continue
        args.same_target = bool(results) and not target and args.ended_on_time
        args.filter, args.minutes, args.frames = name, float(minutes), frames_asked(None, minutes)
        if getattr(args, "block_exposures", None):
            # --ladder: each block its own length, and its own count of frames.
            args.exposure = str(args.block_exposures[number - 1])
            args.frames = args.block_frames
        args.keep_cold, args.ended_on_time = not last, False
        print(f"\nBlock {number} of {len(args.blocks)}: {args.name} in {name} for {minutes:g} min", flush=True)
        mark(number - 1, "running")
        jobs.current().step(number, f"{args.name} in {name} for {minutes:g} min")
        try:
            results.append(held(args))
            jobs.current().milestone(f"block {number} of {len(args.blocks)} done: {args.name} in {name}",
                                     name=f"block{number}", wake=False)
        except interface.Refusal as refusal:
            if refusal.code_name != "NO_USABLE_FRAMES" or not args.ended_on_time:
                mark(number - 1, "failed")
                if args.ended_on_time and args.keep_cold:
                    warm_after_block(args)
                raise
            # Its minutes ran out with nothing kept (cloud or haze all through):
            # the next block goes on. 5 November 2026, M81 and M82's R block
            # kept nothing in haze and ended the session before G, B and the
            # supernova.
            print(f"  block {number}: no usable frames in its {minutes:g} minutes; going on", flush=True)
            mark(number - 1, "skipped")
            if last and args.keep_cold:
                warm_after_block(args)
            continue
        except BaseException:
            mark(number - 1, "failed")
            if args.ended_on_time and args.keep_cold:
                warm_after_block(args)   # left cold for a block that will not now follow
            raise
        mark(number - 1, "done", (results[-1] or {}).get("integration_s", 0) / 60)
        if not last and not args.ended_on_time:
            print(f"  block {number} ended before its minutes: the rest are not taken (the sensor has been warmed)",
                  flush=True)
            break
    return {"blocks": results}


def warm_after_block(args):
    """The warm-up for a sensor a block left cold when no block follows: the
    camera opened again (its cooling taken up where it is, the temperature it
    began at remembered by altair.py) and warmed as at any run's end."""
    try:
        with Camera(gain=args.gain) as cam:
            warm(cam)
    except Exception as problem:
        print(f"  camera: could not be opened to warm the sensor ({problem}); closing it turned the cooler off",
              flush=True)


def filter_for_run(args, say=None):
    """The filter transaction before the run's first frame (filters.change),
    on a light path with the wheel: the filter asked for (--filter), else the
    one the target's goals give (L when none says). None on a light path
    without the wheel, where --filter is refused: the 183C's frames have no
    filter, and a step that says nothing behaves as it always has."""
    say = say or (lambda line: print(f"  {line}", flush=True))
    asked = getattr(args, "filter", None)
    if not filters.wheel_in_train():
        if asked:
            raise interface.Refusal("INVALID_REQUEST", f"--filter {asked}: the light path in use "
                                    f"({config.hardware()['train'].get('name')}) has no filter wheel.")
        return None
    wanted = asked or filters.for_target(args.name)
    done = filters.change(wanted, say=say, as_is=getattr(args, "focus_as_is", False))
    # --focus-as-is: approved by the person for this run; every frame names the
    # filter the focus was really set in (TY_FOCFIX), so it is never taken for
    # a proven focus in this one.
    args.focus_fixed = done["from"] if done.get("as_is") else None
    if args.focus_fixed:
        say(f"filter {wanted} at the focus set for {done['from']}, as approved (--focus-as-is): "
            "its frames are labelled focus not proven")
    # A focus offset in use that rests on one verified measurement: every
    # frame says so (TY_FOCPRV), so it can be told apart later.
    args.focus_provisional = done["steps"] != 0 and (filters.provisional(wanted) or filters.provisional(done["from"]))
    say(f"filter {wanted} in the light path (position {done['position']})"
        + (f", focus moved {done['steps']:+d} half-steps from {done['from']}'s" if done["steps"] else ""))
    return done


def lent_held(args):
    """held(), with a cooled camera opened once and lent to the run's own
    re-centres and their plate solves, as the blocks do, so its cooler is
    never stopped between them. Only where nothing else keeps it cold: the
    camera keeper (keeper.py) already does, and a camera with no cooler is
    opened by each as before. TY_NO_LEND opens it each time, as before."""
    import camera
    if os.environ.get("TY_NO_LEND") or camera._LENT or camera.kept() or args.no_recentre:
        return held(args)
    kept = Camera(gain=args.gain)
    if getattr(kept, "warm_up", None) is None:
        kept.close()                    # no cooler: nothing to keep cold
        return held(args)
    try:
        with camera.lend(kept):
            return held(args)
    finally:
        warm(kept)
        kept.close()


def held(args):
    # When each stage ended, for the session's record: asked (when the
    # command started; for a later block, when the block did), the filter
    # set, on target (the GoTo and its centring), guiding.
    stages = {"asked": args.__dict__.pop("asked", None) or time.time()}
    args.light_path = filter_for_run(args)      # before anything is exposed, the camera closed
    stages["filter"] = time.time()
    moving = not args.no_recentre
    import camera
    if moving and (not getattr(args, "same_target", False) or camera._LENT):
        # A block of the same target, with the camera kept open for the
        # session (camera.lend), is plate-solved back onto the target too, so
        # every filter frames the same field: the solve no longer closes the
        # camera, so it costs seconds, not a re-cooling (proven 5 November
        # 2026: -4.4 °C after a solved re-centre through the kept camera).
        # 5 November 2026: M33's colour failed because nothing checked the
        # framing between blocks and B ended 1070 px from L.
        moving = go(args, args.name, first=not getattr(args, "same_target", False))
    elif moving:
        # Camera not kept open (TY_NO_LEND): back to the target with one
        # plain GoTo (the pointing error the last solve measured applied), no
        # plate solve, which would close the camera and stop its cooler.
        moving = go(args, args.name, solve=False)
        time.sleep(DITHER_SETTLE_S)
    if moving is True:          # not "refused"
        stages["on_target"] = time.time()
    # --blocks, a block of the same target as the one before: already on it,
    # so no plate-solved re-centre. 5 November 2026: the solve kept the camera
    # closed about a minute, the 183M's cooler stopped, and each block began
    # with about 8 minutes of re-cooling from +2 °C. Drift is still taken back
    # between frames, and frames that will not line up still re-centre.
    supervisor = getattr(args, "supervisor", None)
    if supervisor and not supervisor.active:
        if not moving:
            raise interface.Refusal("INVALID_REQUEST", "--guide needs the mount, and it could not be reached.")
        # After the first GoTo, so the guider calibrates on the target.
        supervisor.start()
        stages["guiding"] = time.time()
    holding = None
    if moving and getattr(args, "hold", None):
        try:
            holding = Hold(args.hold, hold_mover(args.name))
            print(f"  hold: keeping {args.name} within {args.hold:g} px; learning from the first frames", flush=True)
        except (OSError, SystemExit, interface.Refusal) as problem:
            print(f"  hold: mount not available ({problem}); imaging without it", flush=True)
    if args.exposure == "auto":
        exposure = pick_exposure(args.gain, lambda s: stacking.Calibration(s, args.gain))
    elif args.exposure == "ladder":
        import ladder
        exposure = ladder.longest_for_now()
        print(f"  exposure: {exposure:g} s, the longest guided sub the kept ladder found round stars at", flush=True)
    else:
        exposure = float(args.exposure)
    if getattr(args, "supervisor", None) is not None:
        # The guider's judgements of Dec drift are per science frame, not per
        # guide frame (6 December 2026: they used the 2 s guide exposure).
        args.supervisor.science_s = exposure

    session = Session(args.name, exposure, args.gain, wanted=args.accepted, save=not args.no_save, frames=args.frames or None,
                      stages=stages, guider="phd2" if getattr(args, "guide", False) else None)
    session.size_check = bool(args.light_path and args.light_path["changed"] and args.light_path["name"]
                              != filters.DEFAULT)
    session.filter_name = args.light_path["name"] if args.light_path else None
    # "Imaging M31-P6: 4 of 19 frames of 16 s" on the status page for as long
    # as the run lives, and a camera that has stopped sending said plainly.
    with activity.imaging(session.name, args.frames or None, exposure, session.folder) as tracker:
        try:
            return image(args, session, exposure, moving, holding, tracker)
        except Exception:
            # A run ended by a fault (the guider, the camera) still gets its
            # quality pass and picture from the frames it kept: on 1-2 December
            # 2026 eight guider faults left 229 min of frames unstacked and
            # nothing sent. The fault itself is raised as before.
            if session.save and session.accepted and not args.no_restack and not config.DEMO:
                print(f"  the run ended on a fault; the {len(session.accepted)} frames kept are stacked anyway",
                      flush=True)
                restack_later(session.folder)
            raise


def exposed_over(cam, header, asked):
    """(start, end) of a frame, for its guiding: from its own header where Ekos took it, as its frames begin as the one
    before ends, not when they are asked for; else from when it was `asked` for until now."""
    if isinstance(cam, EkosCamera):
        from astropy.time import Time
        began = Time(header["DATE-OBS"]).unix
        return began, began + float(header["EXPTIME"])
    return asked, time.time()


def guide_cards(went, settled, waited=None):
    """A guided frame's header cards, {card: (value, comment)} in their order,
    from how guiding `went` (Supervisor.during), whether it had `settled`, and
    the seconds `waited` for that."""
    cards = {}
    # Guided only if the guider was still healthy and guiding as
    # the frame ended, with guide frames during it.
    cards["GUIDED"] = (bool(went["guided"]), f"autoguided by {went.get('by', 'the guider')}"[:68]
                        if went["guided"] else f"not guided to its end: {went['why']}"[:68])
    if not went["guided"]:
        cards["GUIDEWHY"] = (str(went["why"])[:68], "why it is not called guided")
    if went.get("by"):
        cards["GUIDER"] = (str(went["by"])[:68], "what guided")
    if went.get("mode"):
        cards["GUIDEMOD"] = (str(went["mode"]), "axes guided: RA, RA+Dec, RA+Dec north|south, PHD2")
    cards["GUIDESET"] = (bool(settled), "guiding had settled when the frame began")
    if waited is not None:
        cards["GUIDWAIT"] = (round(waited, 1), "seconds waited for that before the frame")
    if went["rms"] is not None:
        cards["GUIDERMS"] = (went["rms"], "guide error RMS during the frame, arcsec")
        cards["GUIDEMAX"] = (went["max"], "largest guide error during it, arcsec")
    cards["GUIDELST"] = (went["lost_s"], "seconds of it no good guide frame covered")
    cards["GUIDEREJ"] = (went["rejected"], "guide frames without the star during it")
    if went["coverage"] is not None:
        cards["GUIDECOV"] = (went["coverage"], "share of it covered by good guide frames")
    return cards


def cloud_step(stop, through_cloud, cloudy, paused_s, last_kept):
    """What cloud asks of a run: "stop" it; "wait" for it to clear, going on
    taking frames; "remind", that it is still waiting; "clear", the stars are
    back; or None. `paused_s` is how long since waiting was last said."""
    if stop == "cloud":
        if not through_cloud:
            return "stop"
        if not cloudy:
            return "wait"
        return "remind" if paused_s >= PAUSED_NOTE else None
    return "clear" if cloudy and last_kept else None


def image(args, session, exposure, moving, holding, tracker):
    """The run's frames, from the first to the quality pass."""
    workers = max(1, stacking.cores() - 1)   # one core stays free for the camera and the stack
    print(f"{session.name}: {args.frames or (f'{args.minutes:g} minutes of' if args.minutes else 'an open-ended run of')} frames of {exposure:g} s at gain {args.gain}; "
          f"calibration: matched to the first frame's own header, said when it comes; {workers} workers", flush=True)
    index, since_centre, since_dither, started = 0, 0, 0, time.monotonic()
    jams = 0          # times in a row the camera was opened again without a frame
    if getattr(args, "dither_first", False):
        args.dither = args.dither or 10 ** 9      # a dither before the first frame, then none unless asked
        since_dither = args.dither
    rng = random.Random()
    clear_old_orders()   # an order left for an earlier run is not for this one
    told = {"stop": False, "recentre": False, "cloud": False, "cloudy": False}
    plain_check = [None]    # after a plain GoTo back: how many frames were kept before it
    plain_failed = [False]  # it missed: the next drift is centred with a plate solve
    solve_retry = [-SOLVE_RETRY_FRAMES]   # frames kept when a failed centring was last tried again
    checked = [0.0]   # when the Sun and the target were last checked
    limit_checked = [0.0]   # when the target's hour angle alone was last checked
    paused = [0.0]    # when the run last said it was paused for cloud
    site = None
    if args.through_cloud or moving:
        site = (config.load() if config.FILE.exists() else config.example())["site"]
    shown = 0.0   # when the newest raw frame was last put on the web page
    waiting = deque()   # (future, time taken) for frames being processed, oldest first
    import refocus
    focus_watch = refocus.start(args)   # focusing again part way through, or None
    if focus_watch:
        focus_watch.over = lambda: sky_over(args.name)

    def more():
        """Whether to take another frame. With no fixed number, carry on
        until a run of frames in a row has been lost, which means cloud (or
        dawn, or dew) has ended the session."""
        if told["stop"]:
            return False
        if stop_waiting(args.name):
            # Before the exposure starts, not after it: a stop sent while the
            # guider was starting would otherwise cost one long frame.
            print("  told to stop", flush=True)
            told["stop"] = True
            return False
        if session.refocus:
            if not told.get("refocus"):
                told["refocus"] = True
                print(f"  stopping: {session.refocus}", flush=True)
            return False
        cloud_stop = live.get("shoot.cloud_stop", CLOUD_STOP)
        if exposure >= LONG_SUB_S:
            # A 300 s frame lost costs 5 minutes: cloud is the same few minutes
            # of starless frames, not 20 of them (100 minutes at 300 s).
            cloud_stop = max(2, math.ceil(CLOUD_STOP_S / exposure))
        stop = stop_for(index, args.frames, session.log, time.monotonic() - started,
                        getattr(args, "minutes", None), cloud_stop)
        if stop == "lost":
            print(f"  the last {LOST_STOP} frames would not line up, after re-centring: the mount is not "
                  "holding the target (tracking, or where it thinks it is); stopping", flush=True)
            told["lost"] = True
            return False
        if stop == "time":
            if not told.get("timed"):
                told["timed"] = True
                print(f"  {args.minutes:g} minutes taken: finishing", flush=True)
            return False
        if moving and time.monotonic() - limit_checked[0] >= NIGHT_CHECK:
            limit_checked[0] = time.monotonic()
            why = past_limit(args.name, site)
            if why:
                print(f"  {why}; stopping", flush=True)
                told["limit"] = True
                return False
        if getattr(args, "accepted", None):
            go, why = goal_reached(session, index, time.monotonic() - started, args)
            if not go:
                print(f"  {why}: finishing", flush=True)
            return go
        if args.frames:
            return stop is None
        if args.through_cloud and time.monotonic() - checked[0] >= NIGHT_CHECK:
            checked[0] = time.monotonic()
            why = night_over(args.name, site)
            if why:
                print(f"  {why}; stopping", flush=True)
                # --blocks: a target at the mount's limit ends its own blocks,
                # not the night; the Sun ends everything.
                told["limit"] = "past the meridian" in why
                return False
        step = cloud_step(stop, args.through_cloud, told["cloudy"], time.monotonic() - paused[0],
                          bool(session.log and session.log[-1]["accepted"]))
        if step == "stop":
            print(f"  the last {cloud_stop} frames were all rejected ({what_dimmed(session.log)}); stopping",
                  flush=True)
            told["cloud"] = True
            return False
        if step == "wait":
            print(f"  the last {cloud_stop} frames were all rejected ({what_dimmed(session.log)}); "
                  "carrying on until it clears", flush=True)
            told["cloudy"], paused[0] = True, time.monotonic()
        elif step == "remind":
            # A pause nobody hears about looks like a run that is working.
            kept = sum(f["accepted"] for f in session.log)
            print(f"  still paused, {kept} frames kept so far ({what_dimmed(session.log)})", flush=True)
            paused[0] = time.monotonic()
        elif step == "clear":
            # The mount kept tracking, but drift went unmeasured: centre again.
            print("  stars again; re-centring", flush=True)
            told["cloudy"], told["recentre"] = False, True
        return True

    asked_more = {}

    def go_on():
        """more(), asked once a frame: the camera block asks it before it
        pauses (so a run whose last frame falls on a re-centre or a dither
        ends warmed, not paused), and the loops ask it again for the same
        frame without saying anything twice."""
        key = (index, told["stop"])
        if asked_more.get("key") != key:
            asked_more.update(key=key, answer=more())
        return asked_more["answer"]

    saving = []         # (future, index) of raw files kept for the quality pass

    def collect(everything=False):
        """Take finished frames into the stack, in the order they were taken.
        With `everything`, wait for all of them. A deferred raw file that
        could not be written is said and logged, never left counted as kept
        for the quality pass."""
        while waiting and (everything or waiting[0][0].done()
                           or session.reference is None):
            future, taken = waiting.popleft()
            print(session.absorb(future.result(), taken), flush=True)
        for job in [j for j in saving if everything or j[0].done()]:
            saving.remove(job)
            problem = job[0].exception()
            if problem is not None:
                entry = {"index": job[1], "accepted": False, "deferred": False, "save_failed": True, "fwhm": None,
                         "stars": 0, "reason": f"raw file not written: {problem}"[:200]}
                # In place of its "kept for the quality pass" entry, here and in
                # the log (stacking.read_log keeps a frame's last entry).
                session.log[:] = [entry if e.get("index") == job[1] else e for e in session.log]
                stacking.append_log(session.folder, entry)
                print(f"{job[1]:03d} LOST    {entry['reason']}", flush=True)

    with stacking.worker_pool(workers) as pool:
        session.drawer = pool       # the page's picture is drawn by these workers, never a new process
        while go_on():
            tracker.pause()      # re-centring or catching up is not the camera keeping it waiting
            if focus_watch and focus_watch.why:
                # Between frames, none in flight. The mount is not moved and
                # the keeper holds the sensor cold (refocus.py).
                collect(everything=True)
                print(f"  focusing again: {focus_watch.why}", flush=True)
                outcome, words = refocus.focus_now(lambda: stop_waiting(args.name))
                print(f"  focus: {outcome} ({words})", flush=True)
                focus_watch.done(session.log)
                if outcome == "stopped":
                    told["stop"] = True
                elif outcome == "failed":
                    session.refocus, session.refocus_when = f"{words}: focus again (./ty focus --auto)", "during the run"
                asked_more.clear()   # the answer for this frame may have changed
                continue
            due = (args.recentre and since_centre >= args.recentre) or told["recentre"]
            if moving and args.dither and since_dither >= args.dither:
                # A dither centres the target again too, a little off.
                told["recentre"] = False
                collect(everything=True)
                if getattr(args, "supervisor", None):
                    # Guided: the guider's lock moves; the mount stays on its re-centre.
                    guided_dither(args, rng)
                    since_dither = 0
                    session.track.clear()     # the dither, not drift, moved the next frames
                else:
                    aim = dither_offset(rng)
                    print(f"  dithering: re-centring {aim[0]:+.1f}' east, {aim[1]:+.1f}' north of {args.name}",
                          flush=True)
                    recentre(args.name, aim)
                    session.drift, session.origin, since_centre, since_dither = 0.0, None, 0, 0
                    session.track.clear()
            elif moving and (session.drift > DRIFT_LIMIT or due):
                told["recentre"] = False
                collect(everything=True)
                print(f"  drifted {session.drift * 100:.0f}% of the frame; re-centring", flush=True)
                go(args, args.name)
                plain_failed[0], plain_check[0] = False, None   # solved: the next drift tries a plain GoTo again
                session.drift, session.origin, since_centre = 0.0, None, 0
                session.track.clear()   # the slew, not drift, moved the next frames
                if holding and holding.state != "off":
                    holding.reset()     # a GoTo may have swung the tube over the pole
                    holding.mark = len(session.shifts)
            elif args.assist and moving and len(session.track) >= live.get("shoot.assist_every", ASSIST_EVERY):
                collect(everything=True)
                if not assist(session):
                    args.assist = False
            elif holding and moving and holding.due(session.shifts):
                collect(everything=True)
                try:
                    holding.step(session.shifts)
                except (OSError, SystemExit) as problem:
                    print(f"  hold: the mount would not move ({problem}); the hold is off", flush=True)
                    holding.state = "off"
            tracker.waiting()
            jammed = None
            run_identity = stacking.run_cards(args.name)
            with Camera(gain=args.gain) as cam:
                # True only when this block ends to be opened again at once: a
                # re-centre, a dither, a trim of the creep, a hold, or a jam that
                # still has reopens left. Every other way out (the run's end, a
                # stop, the disk, an error, Ctrl-C) warms a cooled sensor first.
                reopening = False
                try:
                    # A cooled camera keeps no frame until its sensor is within
                    # 1 °C of its target (altair.py); every other camera, at once.
                    settle = getattr(cam, "settle", None)
                    if settle:
                        settle(say=lambda line: print(f"  {line}", flush=True))
                        if index == 0:
                            # The run's minutes count from its first frame, not from
                            # the cool-down: 5 November 2026, M33's 20-minute L block
                            # spent 14 of them cooling from the air's temperature.
                            started = time.monotonic()
                    # The filter in the light path, each time the camera opens,
                    # when the train has the wheel in it: every frame says the
                    # position the wheel confirmed (FILTPOS, FILTER), and with no
                    # confirmed position no frame is kept at all. A train with no
                    # wheel (the 183C's) is never asked, and its frames carry no
                    # FILTER, as before.
                    in_path = in_the_path(getattr(args, "light_path", None)) if wheel_in_train() else None
                    # Ekos exposes one frame straight after another: it is told
                    # how many are wanted, and to pause before anything moves.
                    # (Asked by its class: the keeper's camera answers to any name.)
                    pause = cam.pause if isinstance(cam, EkosCamera) else lambda: None
                    if isinstance(cam, EkosCamera):
                        cam.ahead(args.frames - index if args.frames else 500)
                    while go_on():
                        supervisor = getattr(args, "supervisor", None)
                        asked_at = time.time()
                        settled = supervisor.settle() if supervisor else None
                        exposed = time.time()
                        if supervisor and exposed - asked_at > SETTLED_AT_ONCE_S:
                            pause()         # Ekos's frame under way began before guiding had settled
                        try:
                            mosaic, header = cam.frame(exposure)
                            if focus_watch and focus_watch.last_c is not None:
                                # The focuser's thermistor, read at most refocus.TEMPERATURE_S
                                # before: each frame keeps the temperature its focus met.
                                header["FOCTEMP"] = (round(focus_watch.last_c, 2), "focuser thermistor, C")
                            for key, value in run_identity.items():
                                header.setdefault(key, value)
                            if "XBINNING" in header:
                                header.setdefault("YBINNING", header["XBINNING"])
                            depth = config.hardware()["camera"].get("bit_depth")
                            if "TY_BITS" not in header and depth and 2 ** depth - 2 <= int(mosaic.max()) < 2 ** depth:
                                header["TY_BITS"] = (int(depth), "native ADC bits; values stored unscaled")     # Ekos's: its full pixels show it
                        except StoppedInEkos as problem:
                            # A person's stop, never a jam to open the camera again for.
                            print(f"  {problem}: this run ends", flush=True)
                            told["stop"] = True
                            break
                        except CameraError as problem:
                            jammed = problem          # the camera is closed on the way out of this block
                            reopening = jams < JAM_REOPENS
                            break
                        if in_path is not None:
                            # And again as each frame ends, before it is kept: the
                            # SX wheel turns to position 1 when its power comes back,
                            # so a wheel asked only every few minutes could label
                            # minutes of L frames Ha. One that moved, or no longer
                            # answers, stops the run with this frame not kept.
                            in_path = in_the_path({"position": in_path[0], "name": in_path[1]})
                        sxwheel.cards(header, in_path)
                        if supervisor:
                            went = supervisor.during(*exposed_over(cam, header, exposed))
                            for card, value in guide_cards(went, settled, exposed - asked_at).items():
                                header[card] = value
                        if getattr(args, "focus_fixed", None):
                            header["TY_FOCFIX"] = (str(args.focus_fixed),
                                                   "focus left as set for this filter, not proven in FILTER")
                        if getattr(args, "focus_provisional", False):
                            header["TY_FOCPRV"] = (True, "focus offset from one verified measurement")
                        if jams:
                            session.fault()             # frames again
                        jams = 0
                        index += 1
                        tracker.took(index)
                        since_centre += 1
                        since_dither += 1
                        if time.monotonic() - shown >= PREVIEW_EVERY:
                            snap.publish(mosaic, kind="newest frame", quick=True, mono=is_mono(header),
                                         detail=f"frame {index} · {exposure:g} s")
                            shown = time.monotonic()
                        collect()
                        if len(waiting) >= BACKLOG:
                            # Capture never waits for processing: this frame's raw
                            # file is kept and the quality pass will use it.
                            cards = {k: header[k] for k in stacking.KEPT if k in header}
                            if session.save:
                                saving.append((pool.submit(stacking.save_only, mosaic, cards, str(session.folder),
                                                           index), index))
                            print(session.defer(index), flush=True)
                        else:
                            # Until the first good frame has become the reference
                            # the others cannot be lined up, so collect() waits for it.
                            waiting.append((pool.submit(stacking.live_frame,
                                                        *session.job(index, mosaic, header)), time.time()))
                        asked = order(args.name)
                        if asked:
                            print(f"  told to {asked}", flush=True)
                        if disk_full(session.folder):
                            print(f"  stopping: under {MIN_FREE / 1e9:.0f} GB left on the disk", flush=True)
                            asked = "stop"
                        if asked == "stop":
                            told["stop"] = True
                            break
                        if asked in ("assist-on", "assist-off"):
                            # Guided, the guider owns Dec: the assist's trims stay off.
                            args.assist = asked == "assist-on" and not getattr(args, "supervisor", None)
                            if asked == "assist-on" and not args.assist:
                                note_order("not done: the run is guided, and the guider owns Dec")
                        if valued(asked):
                            take_valued(args, asked, exposure)
                            if args.accepted:       # what outcome.py judges the run by
                                records.change(session.folder / "session.json", lambda kept: kept.update(wanted=args.accepted), empty={}, indent=None)
                        told["recentre"] = told["recentre"] or asked == "recentre"
                        if moving and session.unaligned >= UNALIGNED and not session.unaligned_solved:
                            # Frames good enough to keep whose stars no longer sit on the
                            # reference's are never stacked (stacking.lined_up): the
                            # target has gone from the field, so it is found again. Once:
                            # if they still will not line up, they are kept raw and the
                            # quality pass judges them.
                            print(f"  {session.unaligned} frames in a row would not line up on the reference; "
                                  "re-centring with a plate solve", flush=True)
                            told["recentre"], session.unaligned_solved = True, True
                        due = (args.recentre and since_centre >= args.recentre) or told["recentre"]
                        dither_due = bool(moving and args.dither and since_dither >= args.dither)
                        drifted = bool(moving and session.drift > DRIFT_LIMIT)
                        other = bool(
                            (moving and due)
                            or (holding and moving and holding.due(session.shifts))
                            or (args.assist and moving
                                and len(session.track) >= live.get("shoot.assist_every", ASSIST_EVERY))
                            or (focus_watch is not None and focus_watch.due(session.log)))
                        if plain_check[0] is not None and len(session.accepted) > plain_check[0]:
                            # The first frame kept after a plain GoTo back: near the
                            # reference (taken just after the solved centring), or
                            # the full re-centre with its plate solve is made.
                            plain_check[0] = None
                            if getattr(session, "off_reference", 0.0) > PLAIN_MISS:
                                print("  the plain GoTo back missed; re-centring with a plate solve", flush=True)
                                plain_failed[0] = True
                                told["recentre"] = True
                                other = True
                        if (moving and UNSOLVED[0] and not other and session.accepted
                                and len(session.accepted) - solve_retry[0] >= SOLVE_RETRY_FRAMES):
                            # The last centring could not plate-solve (cloud): the aim
                            # may be far off, so try again once stars come through.
                            # 5 November 2026: M81 and M82's GoTo was 1.2° off and
                            # the frames were of the wrong field until a later solve.
                            solve_retry[0] = len(session.accepted)
                            print("  the last centring could not plate-solve; stars now: trying again", flush=True)
                            told["recentre"], other = True, True
                        if drifted and not other and not dither_due and not plain_failed[0] and go_on():
                            # Drift back with one plain GoTo, which applies the pointing
                            # error the last plate solve measured, the camera left open
                            # so a cooled sensor stays cold (4 November 2026: each
                            # re-centre cost about 4 minutes of re-cooling).
                            pause()
                            collect(everything=True)
                            print(f"  drifted {session.drift * 100:.0f}% of the frame; back with a plain GoTo, "
                                  "the camera kept open", flush=True)
                            go(args, args.name, solve=False)
                            time.sleep(DITHER_SETTLE_S)
                            session.drift, session.origin, since_centre = 0.0, None, 0
                            session.track.clear()
                            plain_check[0] = len(session.accepted)
                            continue
                        other = other or drifted
                        if dither_due and not other and go_on():
                            # A dither is one GoTo with no plate solve, so it is made
                            # between frames with the camera left open: 4 November
                            # 2026, closing it for each dither stopped the 183M's
                            # cooler and cost about 4 minutes of slow re-cooling.
                            pause()
                            collect(everything=True)
                            if getattr(args, "supervisor", None):
                                # Guided: the guider's lock moves, no GoTo; the next
                                # frame waits for settling as every guided frame does.
                                guided_dither(args, rng)
                                since_dither = 0
                                session.track.clear()
                                continue
                            aim = dither_offset(rng)
                            print(f"  dithering: {aim[0]:+.1f}' east, {aim[1]:+.1f}' north of {args.name}, "
                                  "the camera kept open", flush=True)
                            recentre(args.name, aim)
                            # The gears take a moment to bite again after the move:
                            # 5 November 2026, the frame straight after each open-camera
                            # dither trailed and was thrown away.
                            time.sleep(DITHER_SETTLE_S)
                            session.drift, session.origin, since_centre, since_dither = 0.0, None, 0, 0
                            session.track.clear()
                            continue
                        reopening = other or dither_due
                        if reopening:
                            reopening = go_on()      # the last frame on a pause is the run's end
                            break
                finally:
                    tracker.pause()     # no frame is asked for while it warms and the last ones are stacked: not a silent camera
                    block_over = bool(told.get("timed") or told.get("limit")
                                      # --ladder: a block ends on its frames, as asked
                                      or (getattr(args, "block_frames", None) and args.frames
                                          and index >= args.frames))
                    if block_over:
                        args.ended_on_time = True
                    # --blocks: a block ended on its minutes (or its target at
                    # the mount's limit) leaves the sensor cold for the next
                    # block (in_blocks warms it if none follows).
                    if not reopening and not (getattr(args, "keep_cold", False) and block_over):
                        warm(cam)
            if jammed is not None:
                # A jammed camera is opened again and the run goes on in the same
                # session: on 1 November 2026 a jam ended a transit run, and its
                # restart began a new session from frame 0 ("i dont think we should
                # restart at square 1 and the code should handle it more gracefully").
                jams += 1
                session.fault(str(jammed), min(jams, JAM_REOPENS))
                if jams > JAM_REOPENS:
                    raise jammed
                print(f"  the camera stopped sending frames ({jammed}); opening it again in {JAM_WAIT_S} s, "
                      f"the run goes on ({jams} of {JAM_REOPENS})", flush=True)
                tracker.pause()
                time.sleep(JAM_WAIT_S)
        collect(everything=True)

    session.finish()
    if session.refocus:
        when = getattr(session, "refocus_when", "after a filter change")
        raise interface.Refusal("REFOCUS_NEEDED", f"Stopped {when}: {session.refocus}.")
    if getattr(args, "light_path", None) and args.light_path.get("name") and session.accepted:
        # The stars' width in this filter: what a change to another filter is
        # checked against (L for any filter; this one for its parfocal set).
        widths = [f["fwhm"] for f in session.accepted[-10:] if f.get("fwhm")]
        if widths:
            filters.keep_last(args.light_path["name"], float(np.median(widths)))
            if args.light_path["name"] == filters.DEFAULT:
                filters.keep_last_l(float(np.median(widths)))
    used = len(session.accepted)
    if not used:
        raise interface.Refusal("NO_USABLE_FRAMES", "No usable frames.")
    minutes = (time.monotonic() - started) / 60
    # Frames the live stack had no time for are kept for the quality pass, not
    # rejected (22 December 2026: 19 of Tabby's 28 were called rejected).
    later = sum(1 for f in session.log if f.get("deferred") and not f["accepted"])
    print(f"\n{index} captured, {used} accepted, " + (f"{later} kept for the quality pass, " if later else "")
          + f"{index - used - later} rejected ({100 * used / index:.0f}% kept) in {minutes:.0f} min")
    print(f"Total accepted exposure: {used * exposure:.0f} s")
    short = None if config.DEMO else short_changed([f.get("taken") for f in session.log], exposure)
    if short:
        print(f"  But a frame arrived every {short:.1f} s, less than the {exposure:g} s each was meant to "
              f"take: the camera is exposing for less than it is asked, and the true total is nearer "
              f"{used * short:.0f} s at most. See the README's current status.")
    if args.profile:
        print("Where the processing time went (summed over the workers):")
        print(session.timings.report(time.monotonic() - started))
    if told["cloud"] and not args.no_live and not config.DEMO:
        watch_on()
    if session.save and not args.no_restack:
        if os.environ.get("TY_PATROL") or args.profile or stacks_here():
            # A patrol holding the telescope for its search (--wait) needs the
            # picture before it searches; a profile wants the timings here;
            # a run by itself in the demo ends on its picture.
            print("\nQuality pass over the raw frames:")
            restack.run(session.folder, profile=args.profile)
            import patrol
            patrol.search_later(session.folder)
        else:
            restack_later(session.folder)
    print(f"Session folder: {session.folder}")
    final = session.folder / "final.jpg"
    return {"target": session.name, "folder": str(session.folder), "exposure_s": exposure,
            "captured": index, "accepted": used, "rejected": index - used,
            "integration_s": used * exposure, "minutes": round(minutes, 1),
            "picture": str(final if final.exists() else session.folder / "live.fits")}


if __name__ == "__main__":
    main()
