#!/usr/bin/env python3
"""What the stream shows, decided in one place.

    ./ty stream director           what it is showing now and why, and what it left out
    ./ty stream director --clear   forget the target the telescope was last aimed at

Before 31 October 2026, stream.py and streamlook.py each read status.json,
the activity lines, the newest picture's age, the schedule and lucky.json,
and worked out for themselves what the telescope was doing. On 30 October
the telescope was filming the Moon while the stream named the last run
(M31), said "Tonight complete" and showed an empty picture, and each was
fixed as it was seen. Now:

- what the telescope is aimed at is its own record, cache/target.json, set
  by every GoTo (mount.py) and any lucky-imaging video (lucky.py capture).
  It says how far the aim has got (STATES): a GoTo writes "slewing" as it
  sets off, "centring" while it plate-solves, and how it ended: "centred"
  by the plate solve, "reached" when the mount's own reading of where it
  points is within NEAR_DEG of the target, "off" when it is further, and
  "failed" when the GoTo was refused, timed out or stopped. A Moon video
  that finds the disc in its frame makes it "centred" by the camera. Only
  a target the telescope has reached is named as observed ("NOW
  OBSERVING"); one it is moving to is "MOVING TO"; a failed or off one is
  not named at all. The newer of it and a run that is imaging names the
  target: a run's status never names it once the telescope has been aimed
  somewhere else;
- the target stays until something else is aimed at: another GoTo, the
  mount sent home, to the zenith or to a position (mount.py), the night
  ended and the mount parked (schedule.py end), or `./ty stream director
  --clear`. TARGET_S is only a safety net for a record nothing cleared,
  and a GoTo that never said how it ended (its process killed) counts as
  failed after SLEW_S;
- `direct` takes everything once and gives one answer: the scene, the
  target, the programme, the activity, the picture, a headline when one of
  those has just changed, and what it left out and why;
- stream.py writes that answer to cache/broadcast.json every few seconds
  (`update`) and draws from it.

The target, the programme and the activity are kept apart: the Moon, lunar
lucky imaging, capturing; M31-P3, nova patrol, imaging; WASP-12, exoplanet
transit, imaging.

Which picture wins, highest first (PRIORITY):

1. focusing or polar alignment: their own layouts, which show the camera's
   star and the bolts to turn;
2. a fresh frame from the camera (younger than FRESH_S), whatever takes
   it: what the telescope sees now. During an imaging run of the target its
   stack is the big picture and the frame sits in its corner, since the
   stack is made of those frames and is as current as they are;
3. a Moon video being stacked or made into the mineral Moon: its last frame;
4. the GoTo moving to the target;
5. "end" once tonight's schedule has run out and nothing above is
   happening: the stream stops;
6. the current run's stack, after its frames have stopped;
7. nothing: "idle".

The schedule never outranks the camera: a schedule run to its end ends the
night only when nothing above it is happening.
"""
import json
import time

import config
import records

TARGET_FILE = config.DATA / "cache" / "target.json"
STATE_FILE = config.DATA / "cache" / "broadcast.json"
EVENTS_FILE = config.DATA / "cache" / "events.jsonl"         # the night's moments, for clips and the narrator
DECISIONS_FILE = config.DATA / "cache" / "decisions.jsonl"   # what the telescope decided, and why
DECISION_S = 40           # a decision is shown in the side panel this long
OPENING_S = 10            # the opening line when the stream goes on air
FRESH_S = 120             # a newest picture younger than this is the camera seeing now
TARGET_S = 12 * 3600      # safety net: a target nothing has cleared this long is another night's
SLEW_S = 20 * 60          # a GoTo still "slewing" or "centring" after this never said how it ended
NEAR_DEG = 2.0            # the mount reading within this of the target is "reached"; further is "off"
HEADLINE_S = 4            # a change of target or activity is announced over the picture this long

PRIORITY = {"focus": 100, "polar": 100, "live": 90, "processing": 80, "slew": 70, "stack": 60,
            "idle": 0, "end": 0}
ON_AIR = 80               # a scene this high puts the stream on air by itself

# What each kind of target is doing, by the activity, in plain words for the stream.
PROGRAMMES = {"moon": "lunar lucky imaging", "transit": "exoplanet transit", "patrol": "nova patrol",
              "deep_sky": "deep-sky imaging", "planet": "planetary imaging"}
ACTIVITIES = {"goto": "slewing", "park": "parking", "solve": "plate solving", "focus": "focusing", "polar": "polar aligning",
              "imaging": "imaging", "live": "live view", "centring": "centring", "capturing": "capturing",
              "ranking": "ranking frames", "stacking": "stacking", "done": "result ready",
              "mineral": "mineral processing", "lucky": "lucky imaging", "colour": "capturing colour",
              "cloud": "waiting for the cloud to clear"}
# skywatch.py's frames while it waits for a gap: the stream names that, never
# the target's programme (4 November 2026: "should say something like waiting
# for the cloud to clear").
CLOUD = "waiting for the cloud to clear"
# How far the aim at the target has got, as what the stream may say of it:
# moving to it, centring it, observing it, or nothing (it is not named).
STATES = {"slewing": "moving", "centring": "centring", "reached": "observing", "centred": "observing",
          "filming": "observing", "imaging": "observing", "failed": None, "off": None}
HEADLINES = {"capturing": "LUCKY IMAGING STARTED", "stacking": "STACKING THE BEST FRAMES",
             "mineral": "MINERAL COLOUR PROCESSING", "done": "RESULT READY", "focus": "CHECKING FOCUS",
             "polar": "POLAR ALIGNMENT", "imaging": "IMAGING STARTED", "goto": "MOVING THE TELESCOPE",
             "park": "PARKING THE TELESCOPE"}


def aim(name, kind=None, now=None, state="slewing", confirmed=None):
    """The telescope is being aimed at `name` (a GoTo setting off, unless
    `state` says otherwise): it is the target until another is aimed at,
    the mount is sent elsewhere, the night ends or it is cleared. Never an
    error: this is called from inside a GoTo, and a full disk must not stop
    the move."""
    try:
        import sky
        now = now or time.time()
        records.write(TARGET_FILE, {"name": name, "kind": kind or sky.object_kind(name), "set_at": now,
                                    "state": state, "state_at": now, "confirmed": confirmed})
    except Exception:            # anything at all: the GoTo goes on without it
        pass


def mark(name, state, confirmed=None, miss_deg=None, now=None):
    """How the aim at `name` has got on: "centring", "centred", "reached",
    "off" or "failed", and what showed it ("mount", "plate solve",
    "camera"), with how far the mount read from it. A target not already
    aimed at is aimed at now. Never an error, like `aim`."""
    try:
        now = now or time.time()
        t = _read()
        if not t or t.get("name") != name:
            aim(name, now=now, state=state, confirmed=confirmed)
            t = _read()
        t.update(state=state, state_at=now, confirmed=confirmed or (t.get("confirmed") if state in
                                                                       ("centred", "reached", "filming") else None))
        if miss_deg is not None:
            t["miss_deg"] = round(miss_deg, 2)
        records.write(TARGET_FILE, t)
    except Exception:
        pass


def observing(name, now=None):
    """Whether the telescope has reached `name` and is there: a small move
    about it (a dither, centring the Moon) is not a new target. Never an
    error: a GoTo asks it before moving."""
    try:
        t = aimed(now)
        return bool(t) and t["name"] == name and STATES.get(t.get("state")) == "observing"
    except Exception:            # a damaged record: a new target, and the GoTo goes on
        return False


def filming(name):
    """A video of `name` is being taken where the telescope points: it stays
    as the GoTo left it if that was `name`, else the person has aimed it
    there themselves and it is observed as they say."""
    if not observing(name):
        aim(name, state="filming")


def clear():
    """Nothing is the target any more (the mount parked or sent elsewhere,
    or cleared by hand)."""
    try:
        TARGET_FILE.unlink()
    except OSError:
        pass


def _read():
    try:
        t = json.loads(TARGET_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return t if isinstance(t, dict) and t.get("name") else None


def aimed(now=None):
    """{"name", "kind", "set_at", "state", "state_at", "confirmed"} of the
    target the telescope was last aimed at tonight, or None. A GoTo that
    never said how it ended is "failed"."""
    now = now or time.time()
    t = _read()
    if not t or now - t.get("set_at", 0) > TARGET_S:
        return None
    t.setdefault("state", "reached")       # written before the states were kept
    if t["state"] in ("slewing", "centring") and now - t.get("state_at", t["set_at"]) > SLEW_S:
        t["state"] = "failed"
    return t


def _phase_of(phase):
    """The activity a phase line belongs to (activity.PHASES)."""
    if phase is None:
        return None
    if phase.startswith("focus"):
        return "focus"
    if phase.startswith("polar"):
        return "polar"
    return phase


def gather(st, now=None, procedure=False):
    """Everything the director looks at, read once: the run's status
    (status.json), the target aimed at, the activity lines, the newest
    picture's age, the lucky imaging's stage, focusing or polar alignment
    (`procedure`, when the caller has just read it), and whether tonight's
    schedule has more due or has run out."""
    import activity
    from broadcast import onair
    now = now or time.time()
    if procedure is False:
        procedure, _, _ = onair.broadcasting(now)
    try:
        p = json.loads((config.DATA / "web" / "lucky.json").read_text(encoding="utf-8"))
        lucky = p.get("stage") if now - p.get("at", 0) <= FRESH_S else None
    except (OSError, ValueError, AttributeError):
        lucky = None
    entries = activity.now()
    return {"now": now, "status": st, "target": aimed(now), "phase": activity.phase(entries),
            # A skyline survey, whatever its GoTos and frames say in between (horizon.py).
            "skyline": any(activity.PHASES.get(e.get("what")) == "skyline" for e in entries),
            "image_age": onair.latest_age(now), "lucky": lucky, "procedure": procedure,
            "run_imaging": onair.imaging(st), "between": not onair.imaging(st) and onair.runner_alive()
            and onair.due_soon(st, now), "schedule_over": onair.night_over(st),
            "transit": bool(onair.transit_for(st.get("name") or ""))}


def _family(name, kind, given):
    """moon, transit, patrol, planet or deep_sky: what sort of show the target is."""
    if kind == "moon":
        return "moon"
    # Only while the transit's own run is the one going: on 4 November 2026 the
    # night before's Qatar-5 status made a GoTo to NGC 869 "exoplanet transit".
    if given.get("transit") and name == (given.get("status") or {}).get("name"):
        return "transit"
    if "-P" in (name or ""):
        return "patrol"
    return kind or "deep_sky"


def direct(given, before=None):
    """The one answer to "what is the observatory doing, and what goes on
    screen?", from `gather`'s dict: {"scene", "target", "target_kind",
    "programme", "activity", "image", "image_age", "run_current",
    "priority", "on_air", "headline", "ignored"}. `before` is the last
    answer, for the headline when the target or activity changes."""
    import sky
    now, st = given["now"], given.get("status") or {}
    ignored = []
    run_name = st.get("name") or None
    run_at = now - st["age"] if run_name and isinstance(st.get("age"), (int, float)) else None
    aimed_at = given.get("target")
    if aimed_at:
        aimed_at = dict({"state": "reached"}, **aimed_at)
    # A run is still on while it images, or while its process runs it (paused by cloud).
    run_on = bool(run_name) and (bool(given.get("run_imaging")) or st.get("running") is True)
    # The newer of what was last aimed at and a run that is on names the target.
    if run_on and (aimed_at is None or (run_at or 0) >= aimed_at["set_at"]):
        name, kind = run_name, st.get("object_kind") or sky.object_kind(run_name)
        state, confirmed = "imaging", "camera"
    elif aimed_at and STATES.get(aimed_at["state"]) is None:
        # Not reached: no target is named, rather than one the telescope may not be on.
        ignored.append(f"aimed at {aimed_at['name']}: " + (
            f"the mount reads {aimed_at['miss_deg']:.1f}° from it" if aimed_at["state"] == "off"
            and aimed_at.get("miss_deg") is not None else "the GoTo did not get there"))
        name = kind = state = confirmed = None
    elif aimed_at:
        name, kind = aimed_at["name"], aimed_at.get("kind") or sky.object_kind(aimed_at["name"])
        state, confirmed = aimed_at["state"], aimed_at.get("confirmed")
    else:
        name = kind = state = confirmed = None
    run_current = run_on and name == run_name
    if run_name and not run_current:
        ignored.append(f"status target {run_name}: " + (
            f"the telescope was aimed at {name} after it" if name else
            "the telescope was aimed elsewhere after it" if aimed_at else "its run has ended"))
    if run_current and aimed_at and aimed_at["name"] != name:
        ignored.append(f"aimed at {aimed_at['name']}: the {run_name} run has imaged since")

    phase = _phase_of(given.get("phase"))
    lucky = given.get("lucky") if phase in ("lucky", "mineral") else None
    activity = lucky if phase == "lucky" and lucky else phase
    age = given.get("image_age")
    fresh = age is not None and age < FRESH_S
    family = _family(name, kind, given) if name else None
    if given.get("procedure"):
        scene, image, room = given["procedure"], "procedure", given["procedure"]
    elif given.get("skyline"):
        # 3 November 2026: the daylight survey's frames of glare, roofs and
        # wall went out live as the "sky". It is never on air by itself.
        scene, image, room = "skyline", "none", "idle"
    elif fresh:
        stacked = run_current and phase not in ("lucky", "live", "mineral")
        scene, image, room = f"{family or 'sky'}_{'stack' if stacked else _moon_scene(activity)}", \
            "stack" if stacked else "latest", "live"
    elif phase in ("lucky", "mineral") and (family == "moon" or kind is None):
        scene, image, room = f"moon_{_moon_scene(activity)}", "latest" if age is not None else "none", "processing"
    elif phase in ("goto", "park"):
        scene, image, room = "slew", "none", "slew"
    elif given.get("schedule_over") and not given.get("between"):
        scene, image, room = "end", "none", "end"
    elif run_current or (run_name and (st.get("stack") or {}).get("current") and name == run_name):
        scene, image, room = f"{family}_stack", "stack", "stack"
    else:
        scene, image, room = "idle", "none", "idle"
    if given.get("schedule_over") and scene != "end":
        ignored.append("schedule run to its end: " + ("the camera is seeing" if fresh else f"{scene} is on"))
    if not fresh and age is not None and image == "latest":
        ignored.append(f"newest picture {int(age)} s old: shown as the last of the video")

    if family == "moon":
        programme = "mineral Moon" if phase == "mineral" else (
            "live view" if phase == "live" else PROGRAMMES["moon"] if phase == "lucky" else "lunar imaging")
    elif phase == "cloud":
        programme = CLOUD
    elif phase == "live" and not run_current:
        programme = "live view"
    else:
        programme = PROGRAMMES.get(family) if name else None
    answer = {"scene": scene, "target": name, "target_kind": kind, "target_state": state,
              "confirmed": confirmed, "programme": programme,
              "activity": ACTIVITIES.get(activity, activity) if activity else ("live view" if fresh else "idle"),
              "image": image, "image_age": None if age is None else round(age, 1), "run_current": run_current,
              "priority": PRIORITY[room], "on_air": PRIORITY[room] >= ON_AIR, "updated": now, "ignored": ignored}
    answer["headline"] = headline(answer, activity, before)
    return answer


def _moon_scene(activity):
    """The part of a Moon programme an activity is: live, capture, stack or mineral."""
    return {"centring": "capture", "capturing": "capture", "colour": "capture", "ranking": "stack", "stacking": "stack",
            "done": "stack", "mineral": "mineral"}.get(activity, "live")


def target_words(name, kind):
    """The target as the stream names it: THE MOON, M31."""
    if kind == "moon":
        return "THE MOON"
    return (name or "").partition("-P")[0].upper() if "-P" in (name or "") else (name or "").upper()


def headline(answer, activity, before):
    """{"words", "until"} announcing a target, as far as the aim at it has
    got ("MOVING TO THE MOON", "CENTRING THE MOON", "NOW OBSERVING: THE
    MOON"), or a new activity ("STACKING THE BEST FRAMES") for HEADLINE_S,
    carried on from `before` until then; None when nothing has just changed."""
    now = answer["updated"]
    before = before or {}
    held = before.get("headline")
    stage = STATES.get(answer.get("target_state"))
    if answer["target"] and stage and (answer["target"], stage) != (
            before.get("target"), STATES.get(before.get("target_state"))):
        words = target_words(answer["target"], answer["target_kind"])
        return {"words": {"moving": f"MOVING TO {words}", "centring": f"CENTRING {words}"}.get(
            stage, f"NOW OBSERVING: {words}"), "until": now + HEADLINE_S}
    if answer["activity"] != before.get("activity") and _phase_of(activity) in HEADLINES and before:
        return {"words": HEADLINES[_phase_of(activity)], "until": now + HEADLINE_S}
    if held and now < held.get("until", 0):
        return held
    return None


def last():
    """The last answer written, or None."""
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def update(st, now=None, procedure=False):
    """Work out the answer now, from the last one written, and write it to
    cache/broadcast.json; never an error (the stream must go on): if it
    cannot be worked out, the run's own status is shown as before there was
    a director, on air while the camera sees."""
    try:
        answer = direct(gather(st, now, procedure), last())
        from broadcast import scopecam
        if scopecam.waiting():      # the owner's word: the sky and the wait, whatever the last run left behind
            answer.update(scene="idle", programme=CLOUD, activity="waiting", image="none", run_current=False,
                          on_air=False, headline=None)
    except Exception as error:
        from broadcast import onair
        answer = {"scene": "unknown", "target": st.get("name"), "target_kind": st.get("object_kind"),
                  "target_state": None, "confirmed": None,
                  "programme": None, "activity": "unknown", "image": "stack", "image_age": None,
                  "run_current": True, "priority": 0, "on_air": bool(procedure) or onair.seeing(now),
                  "updated": now or time.time(), "headline": None, "ignored": [f"not worked out: {error}"]}
    told = (answer.get("headline") or {}).get("words")
    if told and told != ((last() or {}).get("headline") or {}).get("words"):
        event(told, answer["updated"], target=answer.get("target"))
    try:
        records.write(STATE_FILE, answer)
    except OSError:
        pass
    return answer


def _append(path, record):
    """One line more in a .jsonl file; never an error (a full disk must not stop anything)."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
    except (OSError, TypeError, ValueError):
        pass


def _tail(path, since):
    """The records in a .jsonl file written at or after `since`, oldest first."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()[-200:]
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and r.get("at", 0) >= since:
            out.append(r)
    return out


def event(words, now=None, **more):
    """A moment of the night (a target reached, a stage begun, a result, a
    decision) in cache/events.jsonl: a clip is cut round it (clips.py) and
    the narrator may say it (narrator.py)."""
    _append(EVENTS_FILE, {"at": now or time.time(), "words": words, **more})


def events(since):
    return _tail(EVENTS_FILE, since)


def decide(situation, action, why, now=None):
    """The telescope has decided something on its own: what it saw, what
    it is doing about it and why, in plain words, first person where it
    reads naturally. Shown in the side panel as TELESCOPEYOKE DECISION for
    DECISION_S, said by the narrator, and kept as an event. Never an error:
    it is called from inside a video or a patrol."""
    now = now or time.time()
    _append(DECISIONS_FILE, {"at": now, "situation": situation, "action": action, "why": why})
    event(f"DECISION: {action}", now, situation=situation, why=why)


def decision(now=None):
    """The newest decision made in the last DECISION_S, or None."""
    now = now or time.time()
    found = _tail(DECISIONS_FILE, now - DECISION_S)
    return found[-1] if found else None


def opening(words, now=None):
    """The line across the top as the stream goes on air ("TELESCOPEYOKE
    LIVE · TONIGHT: MINERAL MOON"), for OPENING_S: the opening is a line
    over the picture, never a card in place of it."""
    now = now or time.time()
    answer = last()
    if not answer:
        return
    answer["headline"] = {"words": words, "until": now + OPENING_S}
    try:
        records.write(STATE_FILE, answer)
    except OSError:
        pass


VIEW_S = 20               # a view stays large at least this long: time to take it in


def main_view(given, before=None, now=None):
    """Which source is large, {"view", "since"}: "sky" (the usual layout),
    "conversation", "camera" or "map" (docs/stream-upgrade.md). `given` says
    what there is: "talk" (conversation.Conversation.view), "camera" (a
    picture worth showing), "map" (a fresh cloud map), and what is going on:
    "moving" (the telescope), "setup", "cloud". `before` is the last answer.
    A view is held for VIEW_S, but for the telescope starting to move, which
    would be over by then. What is not large stays on screen beside it."""
    now = now or time.time()
    talk = given.get("talk")
    lively = bool(talk and talk["lively"])
    has = {"sky": True, "conversation": bool(talk), "camera": bool(given.get("camera")), "map": bool(given.get("map"))}
    if (given.get("moving") or given.get("person")) and has["camera"]:
        view = "camera"                 # the telescope slewing, or someone at it (the owner, 27 December 2026)
    elif lively:
        view = "conversation"
    elif given.get("setup"):
        view = "camera" if has["camera"] else "conversation" if talk and talk["recent"] else "sky"
    elif given.get("cloud"):
        view = "map" if has["map"] else "sky"
    else:
        view = "sky"
    if before and before["view"] != view and has[before["view"]] and now - before["since"] < VIEW_S \
            and not (view == "camera" and (given.get("moving") or given.get("person"))) \
            and not (before["view"] == "map" and not given.get("cloud")) \
            and not (before["view"] == "sky" and (given.get("setup") or given.get("cloud"))):    # only a card then
        view = before["view"]
    return dict(before) if before and before["view"] == view else {"view": view, "since": now}


def report(answer):
    """The answer in lines, for a person at a terminal: what is on screen,
    and what was left out and why."""
    lines = ["STREAM DIRECTOR", "",
             f"target:     {answer['target'] or 'none'}" + (f" ({answer['target_kind']})" if answer['target'] else ""),
             f"aim:        {answer.get('target_state') or 'none'}" + (
                 f", shown by the {answer['confirmed']}" if answer.get("confirmed") else
                 ", not checked" if answer.get("target_state") else ""),
             f"programme:  {answer['programme'] or 'none'}",
             f"activity:   {answer['activity']}",
             f"scene:      {answer['scene']} (priority {answer['priority']}, "
             f"{'on air' if answer['on_air'] else 'not on air by itself'})",
             f"image:      {answer['image']}" + (f", newest picture {answer['image_age']:.0f} s old"
                                                 if answer.get("image_age") is not None else ", no picture")]
    if answer.get("headline"):
        lines.append(f"headline:   {answer['headline']['words']}")
    lines += [f"ignored:    {why}" for why in answer["ignored"]] or ["ignored:    nothing"]
    return "\n".join(lines)


def examples(now):
    """The scenes the stream has, each as what `gather` would read: for
    `./ty stream scenes`. Made up for the look only."""
    old_m31 = {"name": "M31", "age": 9000, "accepted": 50, "captured": 60, "exposure": 16,
               "running": False, "stack": {"current": True},
               "schedule": {"steps": [{"label": "M31, 30 min", "status": "done"}]}}
    m31 = dict(old_m31, age=10, running=True)
    old_moon = {"name": "Moon", "age": 9000, "accepted": 199, "object_kind": "moon", "running": False,
                "stack": {"current": True}}
    moon = {"name": "Moon", "kind": "moon", "set_at": now - 600, "state": "centred", "confirmed": "camera"}
    base = {"now": now, "procedure": None, "lucky": None, "between": False, "schedule_over": False,
            "transit": False, "run_imaging": False}
    return {
        "moon-live": dict(base, status=old_m31, target=moon, phase="live", image_age=3, schedule_over=True),
        "moon-capture": dict(base, status=old_m31, target=moon, phase="lucky", lucky="capturing", image_age=1),
        "moon-stack": dict(base, status=old_m31, target=moon, phase="lucky", lucky="stacking", image_age=400),
        "moon-mineral": dict(base, status=old_m31, target=moon, phase="mineral", lucky="mineral", image_age=900),
        "deep-sky-stack": dict(base, status=m31, target={"name": "M31", "kind": "deep_sky", "set_at": now - 3600,
                                                              "state": "centred", "confirmed": "plate solve"},
                               phase="imaging", image_age=10, run_imaging=True),
        "deep-sky-live": dict(base, status=old_moon, target={"name": "M31", "kind": "deep_sky", "set_at": now - 60,
                                                                "state": "reached", "confirmed": "mount"},
                              phase="live", image_age=2),
        "slew": dict(base, status=old_m31, target={"name": "M33", "kind": "deep_sky", "set_at": now - 5,
                                                         "state": "slewing"},
                     phase="goto", image_age=None),
        "focus": dict(base, status=old_m31, target=None, phase="focus_auto", image_age=2, procedure="focus"),
        "end": dict(base, status=old_m31, target=None, phase=None, image_age=7200, schedule_over=True),
    }
