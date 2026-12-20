"""Everything the evening's talk needs about a night, gathered the same way
every time: the conditions, and every candidate with its windows, its best
time, what it would establish and what was done before (docs/night-planner.md).

Reads only; nightplan.py keeps the result. Each source is asked on its own,
so one that fails is a line in `sources` and never loses the rest. Nothing
here ranks one candidate against another.
"""
import json
import math
import re
import tomllib
from datetime import datetime, time, timedelta, timezone

import numpy as np

import config
from planning import blockcost

BASELINE = timedelta(minutes=30)   # steady light wanted either side of a dated event, as transits.BASELINE
LEAST_PICTURE = 30                 # minutes of a picture's light worth the GoTo. A default: nobody has said one
NO_AMOUNT = 60                     # minutes offered for a picture whose aim has no amount. A default
NEW_PICTURES = 20
MOON_NEAR = 30                     # degrees: the Moon this close is named as a limit
LATER_NIGHTS = (1, 7, 30)          # how soon the same chance comes again is read from these nights
OTHER_EVENTS = 20                  # how many later events are tried for the next one seen from here


def slug(*words):
    return "-".join(filter(None, (re.sub(r"[^a-z0-9.]+", "-", str(w).lower()).strip("-") for w in words)))


def hm(t):
    return f"{t:%H:%M}"


def minutes_of(span):
    return (span[1].timestamp() - span[0].timestamp()) / 60


def overlap(a, b):
    s, e = max(a[0], b[0]), min(a[1], b[1])
    return (s, e) if s < e else None


class Context:
    """The night, its clear spells (None: no forecast) and what is shared."""

    def __init__(self, cfg, date=None, now=None, spells=None, costs=None, later=True):
        import sky
        self.cfg, self.now = cfg, now or datetime.now(timezone.utc)
        self.night = sky.Night(cfg, date, now=self.now)
        self.spells = spells
        self.costs = costs
        self.fog = []
        self.later = [(d, sky.Night(cfg, self.night.date + timedelta(days=d), now=self.now))
                      for d in LATER_NIGHTS] if later else []
        wheel = str((cfg.get("filterwheel") or {}).get("filters") or "")
        self.wheel = [f.strip() for f in wheel.split(",") if f.strip()]
        self.guided = bool(cfg.get("guider"))

    def windows(self, ra, dec, start=None, end=None, dark=None, night=None):
        """[(start, end)] a place can be seen in, from now on."""
        night = night or self.night
        out = []
        for a, b in night.stretches(ra, dec, start, end, dark)[0]:
            s, e = night.local(a), night.local(b)
            if start:
                s, e = max(s, start.astimezone(s.tzinfo)), min(e, end.astimezone(s.tzinfo))
            s = max(s, self.now.astimezone(s.tzinfo))
            if s < e:
                out.append((s, e))
        return out

    def clear(self, windows):
        """Those windows cut to each clear spell."""
        if self.spells is None:
            return []
        return [x for w in windows for s in self.spells if (x := overlap(w, s))]

    def sample(self, values, t):
        return float(np.interp(t.timestamp(), self.night.unix, values))


def blocked_by(ctx, ra, dec, event=None):
    """Why a place has no window tonight: the one thing in the way."""
    night = ctx.night
    _, alt, _az = night.stretches(ra, dec)
    when = np.ones(len(alt), bool)
    if event:
        when = (night.unix >= event[0].timestamp()) & (night.unix <= event[1].timestamp())
    if ctx.windows(ra, dec, *(event[:2] if event else (None, None)), dark=night.sun_alt < -12):
        return "only in twilight"
    high = when & night.dark & (alt >= night.min_alt)
    if not high.any():
        return "not up"
    from mount import MAX_HOUR_ANGLE
    reach = high & (np.abs(night.hour_angle(ra)) <= MAX_HOUR_ANGLE)
    if not reach.any():
        return "beyond the mount's reach"
    if not (high & night.future).any():
        return "over for tonight"
    return "behind the skyline"


def best_time(ctx, spans, alt, length, event=None, moon_down=False):
    """The stretch to observe in, and why: {"start", "end", "why"} or None.
    An event's own time, then the conditions the work has, then the stretch
    that stays highest. `spans` are windows, or windows cut to clear spells."""
    if not spans:
        return None
    if event:
        middle = event[2]
        holds = next((s for s in spans if s[0] <= middle <= s[1]), None)
        span = holds or max(spans, key=minutes_of)
        why = ("the event itself" + (", its middle in it" if holds else "; its middle cannot be seen")
               + (", with steady light either side" if span[0] < event[0] or span[1] > event[1] else ""))
        return {"start": span[0], "end": span[1], "why": why}
    night, notes = ctx.night, []
    moonless = []
    if moon_down:
        for s, e in spans:
            at = [s + timedelta(minutes=m) for m in range(0, int(minutes_of((s, e))) + 1, 5)]
            run = []
            for t in [*at, None]:
                if t is not None and ctx.sample(night.moon_alt, t) <= 0:
                    run.append(t)
                    continue
                if len(run) > 1:
                    moonless.append((run[0], run[-1]))
                run = []
        if moonless:
            spans = moonless
            notes.append("the Moon down")
        else:
            notes.append("the Moon is up all through it, and this wants it down")
    best = None
    for s, e in spans:
        room = minutes_of((s, e))
        take = min(length, room)
        for shift in range(0, int(room - take) + 1, 5):
            a = s + timedelta(minutes=shift)
            b = a + timedelta(minutes=take)
            height = np.mean([ctx.sample(alt, a), ctx.sample(alt, a + (b - a) / 2), ctx.sample(alt, b)])
            key = (take, height)
            if best is None or key > best[0]:
                best = (key, a, b)
    _, a, b = best
    notes.append(f"highest then ({ctx.sample(alt, a + (b - a) / 2):.0f}° up)")
    if minutes_of((a, b)) < length - 1:
        notes.append(f"all of the {minutes_of((a, b)):.0f} min there is")
    return {"start": a, "end": b, "why": ", ".join(notes)}


def next_chance(ctx, ra, dec, tonight_min, moon_down=False):
    """What missing tonight costs a target with no date of its own."""
    from mount import MAX_HOUR_ANGLE

    def usable(night):
        alt, az, hours = rough(ctx, night.unix, ra, dec)
        good = night.dark & (alt >= night.horizon(az, night.min_alt)) & (np.abs(hours) <= MAX_HOUR_ANGLE)
        return int((good & (night.moon_alt <= 0) if moon_down else good).sum()) * 10
    rows = [(d, usable(n)) for d, n in ctx.later]
    if not rows:
        return None
    words = "; ".join(f"in {d} day{'s' if d > 1 else ''} {m / 60:.1f} h" for d, m in rows)
    return {"words": ("moonless: " if moon_down else "") + words,
            "soon": any(m >= max(30, 0.7 * tonight_min) for d, m in rows if d <= 7)}


def rough(ctx, unix, ra, dec):
    """Height, bearing and hour angle by plain arithmetic, good to about half
    a degree: for saying which date, never for a step's window."""
    site = ctx.cfg["site"]
    days = np.asarray(unix) / 86400 - 10957.5                       # from 2000 January 1, noon
    hours = ((280.46062 + 360.98564737 * days + site["longitude"] - ra + 180) % 360 - 180) / 15
    turn, d, lat = np.radians(hours * 15), np.radians(dec), math.radians(site["latitude"])
    alt = np.degrees(np.arcsin(math.sin(lat) * np.sin(d) + math.cos(lat) * np.cos(d) * np.cos(turn)))
    az = np.degrees(np.arctan2(-np.cos(d) * np.sin(turn),
                               np.sin(d) * math.cos(lat) - np.cos(d) * math.sin(lat) * np.cos(turn))) % 360
    return alt, az, hours


def sun_height(ctx, unix):
    """The Sun's height to about 0.1 degrees (the Astronomical Almanac's short formula)."""
    days = np.asarray(unix) / 86400 - 10957.5
    g = np.radians(357.528 + 0.9856003 * days)
    along = np.radians(280.460 + 0.9856474 * days + 1.915 * np.sin(g) + 0.020 * np.sin(2 * g))
    tilt = math.radians(23.439)
    return rough(ctx, unix, np.degrees(np.arctan2(math.cos(tilt) * np.sin(along), np.cos(along))),
                 np.degrees(np.arcsin(math.sin(tilt) * np.sin(along))))[0]


def next_event(ctx, ra, dec, events, least):
    """The first of `events` [(start, end, least minutes)] with enough of it
    seen from here: (its index, minutes of it), or None."""
    from mount import MAX_HOUR_ANGLE
    for k, (start, end, want) in enumerate(events):
        unix = np.arange(start.timestamp(), end.timestamp() + 1, 600)
        alt, az, hours = rough(ctx, unix, ra, dec)
        good = ((sun_height(ctx, unix) < -18) & (alt >= ctx.night.horizon(az, ctx.night.min_alt))
                & (np.abs(hours) <= MAX_HOUR_ANGLE))
        longest = run = 0
        for ok in good:
            run = run + 1 if ok else 0
            longest = max(longest, run)
        if (longest - 1) * 10 >= (want or least):
            return k, (longest - 1) * 10
    return None


def candidate(ctx, *, id, name, kind, source, question, ra=None, dec=None, minutes, least, command=None, asked_by="us",
              event=None, band=None, guided=None, fields=1, dither=0, moon_down=False, photometry=False, spans=None,
              done=(), missing=None, records=(), limits=(), settings=None, following=None, history=None, state=None):
    """One candidate's row. `minutes` is the light wanted in each of
    `fields`, `command` its words or a function of those minutes. `event` is
    (start, end, middle, extra fields), its middle None for one visit inside
    something longer than a night. `spans` are given for what has no fixed
    place; `state` overrides what is worked out."""
    night, limits = ctx.night, list(limits)
    alt = None
    if ra is not None:
        _, alt, _ = night.stretches(ra, dec)
    if spans is not None:
        windows = spans
    elif event:
        spare = BASELINE if event[2] else timedelta(0)
        windows = ctx.windows(ra, dec, event[0] - spare, event[1] + spare)
    else:
        windows = ctx.windows(ra, dec)
    inside = [x for w in windows if (x := overlap(w, event[:2]))] if event else windows
    in_clear = ctx.clear(windows)
    clear_inside = ctx.clear(inside)
    guided = ctx.guided if guided is None else guided
    through = bool(event and event[2])          # watched for as long as it can be seen
    if through and windows:
        fixed = blockcost.block(0, guided, band, costs=ctx.costs)["overhead"]
        minutes = max(least, math.floor(max(map(minutes_of, windows)) - fixed))
    cost = blockcost.block(minutes, guided, band, minutes * 60 // dither if dither else 0, fields, ctx.costs, not through)
    one = blockcost.block(least, guided, band, 0, 1, ctx.costs, not through)["minutes"]
    if callable(command):
        command = command(minutes)
    if state is None:
        if not inside:
            state = blocked_by(ctx, ra, dec, event) if ra is not None else "not up"
        elif max(map(minutes_of, inside)) < least or max(map(minutes_of, windows)) < one:
            state = "too short"
        elif ctx.spells is not None and max(map(minutes_of, clear_inside), default=0) < least:
            state = "not while clear"
        elif band and ctx.wheel and band not in ctx.wheel:
            state = "not ready"
        else:
            state = "possible"
    highest = meridian = None
    if ra is not None:
        hours = night.hour_angle(ra)
        crossing = np.flatnonzero((hours[:-1] < 0) & (hours[1:] >= 0) & (np.diff(hours) < 12))
        meridian = night.local(crossing[0]) if len(crossing) else None
    if alt is not None and windows:
        up = np.zeros(len(alt), bool)
        for s, e in windows:
            up |= (night.unix >= s.timestamp() - 300) & (night.unix <= e.timestamp() + 300)
        if up.any():
            i = int(np.argmax(np.where(up, alt, -99)))
            highest = {"at": night.local(i), "altitude_deg": round(float(alt[i]), 1)}
            import sky
            apart = float(sky.separation(ra, dec, night.moon_ra[i], night.moon_dec[i]))
            moon_up = any(ctx.sample(night.moon_alt, t) > 0 for w in windows for t in w)
            if moon_up and (moon_down or apart < MOON_NEAR):
                limits.append(f"the Moon is {100 * float(night.moon_illum[i]):.0f}% lit, {apart:.0f}° away, up for part of it"
                              + ("; this wants it down" if moon_down else ""))
    if photometry and any(w[0] <= f < w[1] for f in ctx.fog for w in windows):
        limits.append("fog forecast: brightness needs a steady sky")
    best = None
    if alt is not None:
        watched = event if through else None
        best = best_time(ctx, windows, alt, cost["minutes"], watched, moon_down)
        if best:
            best["if_clear"] = best_time(ctx, in_clear, alt, cost["minutes"], watched, moon_down)
    tonight_min = sum(map(minutes_of, windows))
    return {
        "id": id, "name": name, "kind": kind, "from": asked_by, "question": question, "source": source,
        "state": state, "ra": ra, "dec": dec, "done": list(done), "missing": missing, "windows": windows,
        "in_clear": in_clear, "highest": highest, "meridian": meridian, "best": best,
        "event": {"start": event[0], "end": event[1], "middle": event[2], **event[3]} if event else None,
        "least_minutes": round(least), "wanted_minutes": round(minutes * fields), "field_minutes": round(minutes),
        "block_minutes": cost["minutes"], "overhead_minutes": cost["overhead"], "overhead": cost["parts"],
        "cost": {"guided": guided, "band": band, "dither": dither, "fields": fields, "lost": not through},
        "settings": {"filter": band, "guided": guided, **(settings or {})}, "limits": limits,
        "next_chance": following or (next_chance(ctx, ra, dec, tonight_min, moon_down) if ra is not None else None),
        "command": command, "records": list(records), "history": history}


def block_of(c, light, costs=None):
    """The whole block for `light` minutes of a kept candidate."""
    k = c["cost"]
    each = max(c["field_minutes"], 1)
    fields = max(1, round(light / each)) if k["fields"] > 1 else 1
    per = light / fields
    return blockcost.block(per, k["guided"], k["band"], per * 60 // k["dither"] if k["dither"] else 0, fields, costs,
                           k["lost"])


def light_in(c, room, most, costs=None):
    """The most minutes of light, up to `most`, whose whole block fits in
    `room` minutes; None when less than its least does."""
    if c["cost"]["fields"] > 1:            # whole panels only
        each = max(c["field_minutes"], 1)
        tries = [each * n for n in range(round(most / each), 0, -1)]
    else:
        tries = [most, *range(int(most) - 1, 0, -1)]
    return next((m for m in tries if m >= c["least_minutes"] and block_of(c, m, costs)["minutes"] <= room + 1e-6), None)


# --- what was done before ----------------------------------------------------

def link(words, path):
    """A record to open: its name, and its path from the data folder."""
    return {"words": words, "path": str(path)}


def runs(fields, star=None):
    """Every kept run of these fields, newest first: the stages each reached.
    A stage with no record is None ("not known"), never False."""
    import outcome
    import stacking
    out = []
    for field in fields:
        for s in (config.DATA / "frames" / stacking.folder_name(field)).glob("*/"):
            if not re.fullmatch(r"\d{8}-\d{6}", s.name):
                continue
            log = outcome.frames_log(s)
            plan, pass_ = outcome._json(s / "session.json") or {}, outcome._json(s / "restack.json") or {}
            kept = outcome._json(s / "outcome.json") or {}
            stack = pass_.get("summary") or {}
            points = None
            if star:
                points = points_of(s, star)
            searched = {"searched": True, "stopped": False, "failed": False}.get(kept.get("search"))
            taken = len(log) or stack.get("captured")
            if not taken:
                continue
            out.append({"session": s.name, "field": field, "taken": taken,
                        "accepted": len(pass_["kept"]) if "kept" in pass_ else
                        sum(1 for f in log if f.get("accepted")) if log else None,
                        "judged_by": "the quality pass" if "kept" in pass_ else "the run",
                        "calibrated": (pass_.get("calibration") or {}).get("calibrated"),
                        "measured": points if star else searched,
                        "minutes": round(stack["total_exposure_s"] / 60) if stack.get("total_exposure_s") else None,
                        "exposure": plan.get("exposure"), "gain": plan.get("gain"),
                        "result": kept.get("search_stopped") or (f"reached G {kept['depth_g']:.1f}"
                                                                 if kept.get("depth_g") else None)})
    return sorted(out, key=lambda r: r["session"], reverse=True)


def points_of(session, star):
    """How many points of a light curve variables.py's measurements of a
    session hold for a star, or None when it has not been measured."""
    from variables import BIN
    record = None
    try:
        record = json.loads((session / f"variables-{BIN}.json").read_text(encoding="utf-8"))
        at = np.array([x[:2] for x in record["stars"]], dtype=float)
        apart = np.hypot((at[:, 0] - star["ra"]) * np.cos(np.radians(star["dec"])), at[:, 1] - star["dec"]) * 3600
        i = int(np.argmin(apart))
        return sum(1 for row in record["flux"] if row[i]) if apart[i] < 3 else 0
    except (OSError, ValueError, KeyError, IndexError):
        return None


def records_for(field, done):
    """The last run's folder and our own picture of a field, where kept."""
    import stacking
    name = stacking.folder_name(field)
    out = [link(f"last run, {done[0]['session']}", f"frames/{name}/{done[0]['session']}")] if done else []
    web = config.DATA / "web"
    found = [p for p in (web / f"{name}-final.jpg", web / f"{name}.jpg") if p.exists()]
    return out + [{"words": f"our picture of {field}", "path": f"web/{p.name}", "picture": p.name} for p in found[:1]]


def opening(text):
    """The comment a programme's file opens with: why it is run, in its own words."""
    lines = []
    for line in text.splitlines():
        if not line.startswith("#"):
            break
        lines.append(line.lstrip("# ").strip())
    return " ".join(lines)


# --- the sources ---------------------------------------------------------------

def programmes(ctx, inst):
    """The discovery programmes and planned targets."""
    import goals
    from planning import programmeplan, targets
    from tylib import watchedstars
    states = {p["programme"]: p for p in inst.get("programmes", [])}
    out = []
    for name, path in goals.files():
        text = path.read_text(encoding="utf-8")
        p = tomllib.loads(text)
        field = p.get("target") or p.get("mosaic")
        found = next((s for s in watchedstars.STARS.values() if s["name"] == field), None) or targets.find_target(field)
        purpose, g = goals.purpose_of(p), p.get("goals") or {}
        exposure = p.get("exposure") or 60
        frames = g.get("desired_frames") or 30
        light = p.get("minutes") or math.ceil(frames * exposure / 60 / goals.STACKED_SHARE)
        need = g.get("searchable_frames")
        least = min(light, math.ceil(need * exposure / 60 / goals.STACKED_SHARE)) if need else light
        columns = [int(n) for n in p.get("grid", "1x1").split("x")] if p.get("mosaic") else [1, 1]
        fields = programmeplan.programme_fields(path.stem, p)
        star = {"ra": found["ra"], "dec": found["dec"]} if purpose == "lead" else None
        done = runs(fields, star)
        band = (p.get("filter") or g.get("filter") or goals.FILTER) if ctx.wheel else None
        command = re.search(r"then (\./\S+ \S+)", text)
        command = command.group(1) if command else (
            f'./shoot.py "{field}" --exposure {exposure:g} --gain {p.get("gain")} --minutes {light:g}'
            + (f" --filter {band}" if band else "") + (" --guide" if ctx.guided else ""))
        state = states.get(name) or states.get(path.stem) or {}
        night = ctx.night
        watch = programmeplan.watches(p, night.times.jd[0], night.times.jd[-1])
        tonight = next((w for w in watch if w["tonight"]), None)
        ahead = sorted((w["next"][0], w["what"]) for w in watch if w["next"])
        limits = [] if state.get("state") in (None, "ready") else [f"{state['state']}: {state['why']}"]
        if tonight:
            limits.append(f"dated: inside a watch window tonight, {tonight['what']}")
        question = goals.PURPOSES.get(purpose, purpose)
        if tonight or ahead:
            question += "; " + (tonight["what"] if tonight else f"next dated window {ahead[0][0]}: {ahead[0][1]}")
        out.append(candidate(
            ctx, id=slug(path.stem), name=f"{field}" + (f", {columns[0]}x{columns[1]} panels" if p.get("mosaic") else ""),
            kind="regular monitoring" if purpose == "lead" else "patrol" if purpose == "nova-patrol" else "planned target",
            source=f"programmes/{name}.toml", question=question, ra=found["ra"], dec=found["dec"],
            minutes=light, least=least, command=command, band=band, guided=bool(p.get("guide")) and ctx.guided,
            fields=columns[0] * columns[1], dither=(p.get("dither") or 0) * exposure,
            photometry=purpose in ("lead", "known-transient"), done=done,
            missing="a look every clear night" if purpose == "lead" else "a visit this often finds what is new"
            if purpose == "nova-patrol" else f"{frames} frames kept",
            records=[link("the programme, with its reasons", f"programmes/{name}.toml")] + records_for(fields[0], done),
            limits=limits, settings={"exposure_s": exposure, "gain": p.get("gain")}, history=opening(text)))
        out[-1]["watch"] = watch
    return out


def owed(ctx):
    """Second looks, follow-ups and fields that fell short, and what closed lately for the same fields."""
    import goals
    import obligations
    from planning import targets
    store = obligations.load()
    out = []
    for o in obligations.open_ones(store):
        if o.get("telescope") is False:
            continue                       # processing: it never takes the telescope
        try:
            found = targets.find_target(o["field"])
        except Exception:                  # noqa: BLE001 - a place no catalogue holds is said, not lost
            found = None
        shut = [f"{x['what']}: {x['state']} {x.get('closed', '')[:10]}" for x in store["obligations"]
                if x["field"] == o["field"] and x.get("state") != "open"]
        done = runs([o["field"]])
        row = dict(id=slug(o["kind"], o["field"], o.get("ref")), name=o["what"], kind="follow-up",
                   source="obligations.py", question=o["why"], minutes=10, least=10,
                   band=goals.FILTER if ctx.wheel else None, done=done, missing=f"wanted by {o['until']}",
                   command=f"./patrol.py {o['field']} --minutes 10", history="; ".join(shut) or None,
                   records=records_for(o["field"], done),
                   following={"words": f"it stops counting on {o['until']}", "soon": False})
        if found:
            out.append(candidate(ctx, ra=found["ra"], dec=found["dec"], **row))
        else:
            out.append(candidate(ctx, spans=[], state="not ready", limits=[f"no place known for {o['field']}"], **row))
    return out


def asked(ctx):
    """Every star another project asks for, tonight's events and the later ones."""
    import askedfor
    base = askedfor.folder(ctx.cfg)
    if not base:
        return [], {}
    good, bad = askedfor.read(base)
    out = []
    first, last = ctx.night.local(0), ctx.night.local(-1)
    for r in good:
        events = [(askedfor.when(e["start"]), askedfor.when(e["end"]), e) for e in r.get("events", [])]
        tonight = next((e for e in events if e[0] < last and e[1] > first), None)
        later = [e for e in events if e[0] > last]
        done = askedfor.sessions(r)
        want = r.get("baseline")
        nights = askedfor.baseline_nights(r, done, ctx.cfg)
        settings = askedfor.settings_for(r, ctx.cfg)
        band, _ = askedfor.band_of(r, ctx.cfg)
        event, state = None, None
        if tonight:
            start, end, e = tonight
            middle = askedfor.when(e["middle"]) if e.get("middle") else None
            event = (start, end, middle, {"what": e["what"], "error_minutes": e.get("error_minutes"), "depth": e.get("depth")})
            least = e.get("least_minutes", askedfor.LEAST)
            light = least
            missing = e["what"]
        else:
            least = light = want["minutes"] if want else askedfor.LEAST
            missing = (f"its usual brightness on {max(0, want['nights'] - len(nights))} more night(s) of {want['nights']}"
                       if want else "nothing tonight: only its events are wanted")
            if r["status"] != "open" or not want or len(nights) >= want["nights"]:
                state = "done" if r["status"] != "open" or want else "not up"
        following = {"words": "no later event is listed", "soon": False}
        ahead = later[:OTHER_EVENTS]
        if ahead:
            found = next_event(ctx, r["ra"], r["dec"], [(a, b, e.get("least_minutes")) for a, b, e in ahead], askedfor.LEAST)
            following["words"] = f"none of the next {len(ahead)} events can be seen well from here"
            if found:
                at = ahead[found[0]][0]
                following = {"words": f"the next event seen from here starts {at:%d %b %Y}, {found[1]} min of it in one piece",
                             "soon": (at - ctx.now).days <= 7}
        if not tonight and want:            # a night of usual brightness has its own next chance
            again = next_chance(ctx, r["ra"], r["dec"], least)
            if again:
                following = {"words": f"up {again['words']}; {following['words']}", "soon": again["soon"]}
        facts = [r.get("note"), f"G {r['g']:g}"]
        if r.get("ephemeris"):
            p = r["ephemeris"]
            facts.append(f"period {p['period_days']:g} d" + (f" ± {p['period_error']:g}" if p.get("period_error") else ""))
        out.append(candidate(
            ctx, id=r["id"], name=r["name"], kind="asked for", asked_by=r["from"], source=r["source"], question=r["why"],
            ra=r["ra"], dec=r["dec"], minutes=light, least=least, event=event, band=band, photometry=True,
            command=lambda m, r=r, settings=settings: askedfor.command(r, math.floor(m), ctx.cfg, settings), state=state, missing=missing, limits=settings[2],
            done=[{"session": s["session"], "taken": s["frames"], "accepted": s["kept"], "calibrated": None,
                   "measured": s["points"],
                   "result": "; ".join(filter(None, ("in an event" if s["in_event"] else "outside its events", s["quality"],
                                                     s["why"], s["found"])))}
                  for s in reversed(done)],
            records=[link("the request", base / "requests" / f"{r['id']}.json")],
            settings={"exposure_s": settings[0], "gain": settings[1]}, following=following,
            history=". ".join(filter(None, facts))))
        out[-1]["later_events"] = [{"start": s, "end": e, "what": w["what"]} for s, e, w in later]
    return out, bad


def transit_rows(ctx):
    """Known planets' transits that can be taken whole."""
    import transits
    from astropy.time import Time
    start = datetime.combine(ctx.night.date, time(12), tzinfo=ctx.night.tz)
    answer = transits.tonight(ctx.cfg, transits.planets(), now=max(ctx.now, start), listed=transits.exoclock())
    out = []
    for t in answer["transits"]:
        middle = Time(t["middle"], format="jd").to_datetime(timezone.utc)
        half = timedelta(hours=t["hours"] / 2)
        star = t["star"].replace(" ", "")
        light = t["hours"] * 60 + 2 * BASELINE.total_seconds() / 60
        done = runs([star])
        out.append(candidate(
            ctx, id=slug("transit", t["planet"]), name=t["planet"], kind="transit", source="NASA Exoplanet Archive, ExoClock",
            question="when its middle falls, against the predicted time"
            + (f"; ExoClock asks for timings ({t['exoclock_priority']})" if t.get("exoclock_priority") else "; nobody has asked for it"),
            ra=t["ra"], dec=t["dec"], minutes=light, least=t["hours"] * 60, band="L" if "L" in ctx.wheel else None,
            event=(middle - half, middle + half, middle, {"what": f"transit, {t['depth']:.1f}% deep",
                                                          "error_minutes": t.get("timing_error_min"), "depth": t["depth"] / 100}),
            photometry=True, done=done, missing="the whole transit with light either side",
            command=lambda m, star=star, t=t: shoot(ctx, star, "L", m, t["exposure"]), settings={"exposure_s": t["exposure"]}, records=records_for(star, done),
            following={"words": "its next whole transit is not worked out: ./ty plan --date", "soon": None}))
    return out


def leads(ctx):
    """Every research lead this telescope can watch."""
    import investigate
    taken = investigate.done()
    out = []
    for row in investigate.intriguing(taken, most=len(taken) + 1):
        rec = taken.get(row["lead"], {})
        if not row["can_watch"] or rec.get("ra") is None:
            continue
        out.append(candidate(
            ctx, id=slug("lead", row["lead"]), name=row["star"] or row["lead"], kind="research lead", source=row["report"],
            question="; ".join(row["why_interesting"]), ra=rec["ra"], dec=rec["dec"], minutes=10, least=10, photometry=True,
            missing=", ".join(row["open"]) or None, limits=["only a pointing command so far: nothing observes it yet"],
            history=f"{row['verdict']}. Could be: {'; '.join(row['explanations']) or 'nothing found yet'}. "
                    + " ".join(row["notes"]), records=[link("the research report", row["report"])]))
    return out


def transients(ctx, rep, planned=()):
    """Bright supernovae and the AAVSO's wanted stars, as tonight.py has them.
    Stars asked for in V are not listed for a camera with no V (campaigns_note)."""
    out = []
    for s in rep.get("supernovae", []):
        if slug(s["id"]).replace("-", "") in planned:
            continue                       # it has its own file in programmes/targets
        out.append(candidate(
            ctx, id=slug(s["id"]), name=f"{s['id']} in {s['name']}", kind="supernova", source="Rochester supernova list",
            question=f"its brightness now: type {s['type']}, mag {s['mag']:g} on {s['last_seen']}, peak {s['peak_mag']}",
            ra=s["ra"], dec=s["dec"], minutes=10, least=10, photometry=True, band="L" if "L" in ctx.wheel else None,
            command=shoot(ctx, s["name"], "L", 10), done=runs([s["name"], s["id"]])))
    import instrument
    band = instrument.photometry_band(ctx.cfg["camera"], ctx.wheel)
    for c in rep.get("campaigns", []) if band["v_campaigns"] else []:
        out.append(candidate(
            ctx, id=slug("aavso", c["id"]), name=c["id"], kind="AAVSO campaign", source=c["link"], asked_by="AAVSO",
            question=f"{c['var_type']}, {c['range'][0]} to {c['range'][1]} mag; " + c["note"].replace("[", "").replace("]", ""),
            ra=c["ra"], dec=c["dec"], minutes=10, least=10, photometry=True,
            missing=f"a measurement every {c['cadence_days'] or '?'} days; the last was {c['days_since_measured'] or '?'} days ago"))
    return out


def campaigns_note(ctx, rep):
    """Why the AAVSO's stars are not candidates, or None when they are."""
    import instrument
    band = instrument.photometry_band(ctx.cfg["camera"], ctx.wheel)
    n = len(rep.get("campaigns", []))
    return None if band["v_campaigns"] or not n else (
        f"{n} AAVSO stars are up and ask for V; this camera measures in {band['band']}")


def shoot(ctx, target, band, minutes, exposure=None, gain=None):
    words = ["./shoot.py", f'"{target}"' if " " in target else target]
    if exposure:
        words += ["--exposure", f"{exposure:g}"]
    if gain:
        words += ["--gain", f"{gain:g}"]
    if band and band in ctx.wheel:
        words += ["--filter", band]
    if ctx.guided:
        words += ["--guide"]
    return " ".join([*words, "--minutes", f"{minutes:g}"])


def pictures_wanted(ctx):
    """A row for each filter a picture in progress still wants."""
    from planning import pictures, targets
    out = []
    for p in pictures.aims():
        found = targets.find_target(p["target"])
        done = runs([p["target"]])
        last = next((r for r in done if r["exposure"]), {})
        rows = pictures.progress(p)
        for r in rows:
            band = "R" if r["filter"] == "RGB" else r["filter"]
            left = (r["most"] - r["added"]) if r["most"] else NO_AMOUNT
            state = "done" if r["state"] != "wanted" else None
            limits = ["paused"] if p.get("status") == "paused" else []
            light = max(LEAST_PICTURE, left)
            command = shoot(ctx, p["target"], band, light, last.get("exposure"), last.get("gain"))
            if r["filter"] == "RGB":       # the three in turn, in one run
                each = max(1, round(light / 3))
                command = command.replace(f" --filter {band}", "").replace(f" --minutes {light:g}", f" --blocks R:{each},G:{each},B:{each}")
            out.append(candidate(
                ctx, id=slug("picture", p["target"], r["filter"]), name=f"{p['target']} in {r['filter']}", kind="picture in progress",
                source="programmes/pictures/aims.toml", question=p["aim"], ra=found["ra"], dec=found["dec"],
                minutes=light, least=LEAST_PICTURE, band=band, moon_down=r["moon"] == "down", done=done,
                missing=r["wanted"] + (f", {r['added']} min kept since {p['since']:%d %b}" if p.get("since") else ""),
                limits=limits, state="not ready" if limits and not state else state, command=command,
                settings={"exposure_s": last.get("exposure"), "gain": last.get("gain")},
                records=records_for(p["target"], done), history="this filter before the others" if r["first"] else None))
            out[-1]["picture"] = {"target": p["target"], "rows": rows}
    return out


def new_pictures(ctx, rep, taken):
    """The planner's best deep-sky targets not already being built up."""
    import stacking
    out = []
    solar = ("moon", "planet", "comet")
    for t in rep["targets"]:
        if len(out) == NEW_PICTURES:
            break
        if stacking.folder_name(t["id"]) in taken:
            continue
        words = (t["name"] + ", " if t["name"] else "") + t["kind"] + (f", {t['size']:g}' across" if t.get("size") else "")
        row = dict(id=slug("new", t["id"]), name=t["id"], kind="new picture", source="the planner's catalogue",
                   question=words + (f". {t['note']}" if t.get("note") else ""), minutes=NO_AMOUNT, least=LEAST_PICTURE)
        if t["kind"] in solar:
            out.append(candidate(ctx, spans=[(t["start"], t["end"])], **row))
            out[-1]["limits"].append("its own command: ./ty moon" if t["kind"] == "moon" else "no imaging command in the plan")
            continue
        advice = t.get("moon_filter") or {}
        band = (advice.get("filters") or [None])[0]
        done = runs([t["id"]])
        out.append(candidate(ctx, ra=t["ra"], dec=t["dec"], band=band, done=done, records=records_for(t["id"], done),
                             command=shoot(ctx, t["id"], band, NO_AMOUNT),
                             limits=[advice["why"]] if advice.get("why") else [], **row))
    return out


def kit_tests(ctx, inst):
    """Commissioning owed that needs the sky."""
    night = ctx.night
    dark = night.span(night.dark & night.future)
    return [candidate(ctx, id=slug("kit", s["step"]), name=s["step"], kind="kit test", source="instrument.py",
                      question=s["why"], minutes=20, least=20, spans=[dark] if dark else [],
                      limits=[f"by hand: {s['command']}"])
            for s in inst.get("commissioning", []) if s["needs_sky"]]


# --- the conditions ---------------------------------------------------------------

def skyline_doubts(skyline, near=2.0, apart=10.0):
    """Bearings where the measured skyline's own readings disagree."""
    points = sorted(skyline, key=lambda p: p["az"])
    return [{"from": round(a["az"], 1), "to": round(b["az"], 1), "readings": [round(a["alt"], 1), round(b["alt"], 1)]}
            for a, b in zip(points, points[1:]) if b["az"] - a["az"] <= near and abs(a["alt"] - b["alt"]) > apart]


def sky_now():
    """The satellite, airports, radar and camera as last saved, each with its time."""
    import records
    cache = config.DATA / "cache"
    sat, rain = records.read(cache / "cloud_approach.json", {}), records.read(cache / "rain.json", {})
    out = {"satellite": {"at": sat.get("picture"), "says": sat.get("here")} if sat else None,
           "airports": [{"name": a["name"], "km": a["km"], "from": a["from"], "says": a["says"], "age_min": a["age_min"]}
                        for a in sat.get("airports_near") or []],
           "radar": {"at": rain.get("picture_at"), "says": (rain.get("lines") or [None])[0]} if rain else None,
           "camera": None, "disagree": None}
    looks = [r for r in records.lines(cache / "sky_seen.jsonl", last=40) if r.get("source") == "camera"]
    if looks:
        out["camera"] = {"at": datetime.fromtimestamp(looks[-1]["t"], timezone.utc).isoformat(timespec="minutes"),
                         "says": f"{looks[-1].get('stars')} stars"}
    cloudy = [a["name"] for a in out["airports"] if re.search(r"broken|overcast", a["says"])]
    if cloudy and "clear" in str(sat.get("here")):
        out["disagree"] = f"the satellite says {sat['here']}; {', '.join(cloudy)} report cloud over half the sky or more"
    return out


def conditions(ctx, rep, inst, real=True):
    night, w = ctx.night, rep.get("weather")
    hours = [{"time": h["time"], "cloud": h["cloud"], "rain_chance": h.get("rain_chance"), "fog": h["fog"],
              "dew_gap": None if h.get("temp") is None or h.get("dew_point") is None else round(h["temp"] - h["dew_point"], 1),
              "gust": h.get("gust"), "wind": h.get("wind"), "seeing": h.get("seeing"), "clear": h["clear"],
              "centres_clear": (h.get("centres") or {}).get("clear"), "centres": (h.get("centres") or {}).get("of")}
             for h in (w or {}).get("hours", [])]
    at, stop, moon = rep["sunset"], rep["sunrise"], []
    while at and stop and at <= stop:
        moon.append({"time": at, "altitude_deg": round(ctx.sample(night.moon_alt, at), 1)})
        at += timedelta(hours=1)
    horizon = ctx.cfg["horizon"]
    out = {"sunset": rep["sunset"], "sunrise": rep["sunrise"],
           "darkness": {"level": rep["dark_level"], "start": rep["dark_start"], "end": rep["dark_end"]},
           "verdict": w and w["verdict"], "notes": w["notes"] if w else ["no forecast"], "mean_cloud": w and w["mean_cloud"],
           "spells": w["spells"] if w else None, "hours": hours, "moon": dict(rep["moon"], hours=moon),
           "now": sky_now() if real else None, "spot": config.SPOT if real else None,
           "skyline": {"measured": bool(horizon.get("skyline")), "doubts": skyline_doubts(horizon.get("skyline") or [])}}
    if real:
        import readiness
        from tylib import skyline
        saved = skyline.measured(config.skyline_file()).get("saved")
        out["skyline"]["saved"] = datetime.fromtimestamp(saved, timezone.utc) if saved else None
        out["kit"] = {"stage": readiness.stage(), "instrument": {k: inst.get(k) for k in (
            "camera", "train", "filters", "programmes", "warnings", "commissioning")}}
    return out


STATES = {"fresh": "fresh", "cached": "fresh", "live": "fresh", "stale": "old", "unavailable": "missing"}


def gather(cfg, date=None, demo=False, now=None):
    """The whole report, as plain JSON values."""
    import tonight
    now = now or datetime.now(timezone.utc)
    sources = []

    def ask(name, work, empty):
        try:
            found = work()
            sources.append({"name": name, "state": "fresh", "from": now.isoformat(timespec="minutes"), "why": None})
            return found
        except (Exception, SystemExit) as problem:     # noqa: BLE001 - one source never loses the rest
            sources.append({"name": name, "state": "missing", "from": None, "why": f"{problem.__class__.__name__}: {problem}"})
            return empty

    rep = tonight.build(cfg, date, offline=date is not None, demo=demo, most=None)
    for s in rep.get("sources") or []:
        sources.append({"name": s["source"], "state": STATES.get(s["state"], s["state"]), "from": s.get("fetched"), "why": None})
    w = rep["weather"]
    if not w and date is None:
        sources.append({"name": "Weather forecast", "state": "missing", "from": None, "why": "no forecast could be had"})
    spells = [(s["from"], s["to"]) for s in w["spells"]] if w else None
    costs = None if demo else ask("What our nights cost (history.py)", blockcost.kept_costs, None)
    ctx = Context(cfg, date, now, spells, costs)
    ctx.fog = [h["time"] for h in (w or {}).get("hours", []) if h["fog"]]
    import instrument
    inst = ask("The kit (instrument.py)", lambda: instrument.readiness(config.example() if demo else None), {})
    rows = ask("Discovery programmes and planned targets", lambda: programmes(ctx, inst), [])
    if not demo:
        rows += ask("Follow-ups owed", lambda: owed(ctx), [])
        wanted, refused = ask("Stars asked for", lambda: asked(ctx), ([], {}))
        rows += wanted
        for name, why in refused.items():
            sources.append({"name": f"Request {name}", "state": "missing", "from": None, "why": why})
        rows += ask("Planet transits", lambda: transit_rows(ctx), [])
        rows += ask("Research leads", lambda: leads(ctx), [])
    rows += ask("Supernovae and AAVSO campaigns", lambda: transients(ctx, rep, {c["id"] for c in rows}), [])
    building = ask("Pictures in progress", lambda: pictures_wanted(ctx), [])
    import stacking
    taken = {stacking.folder_name(c["picture"]["target"]) for c in building}
    rows += building
    rows += ask("New pictures", lambda: new_pictures(ctx, rep, taken), [])
    rows += ask("Kit tests owed", lambda: kit_tests(ctx, inst), [])
    rows.sort(key=lambda c: (c["best"]["start"].timestamp() if c["best"] else math.inf, c["id"]))
    report = {"evening": ctx.night.date.isoformat(), "made": now.isoformat(timespec="seconds"), "site": {"name": rep["site"], "timezone": cfg["site"]["timezone"]},
              "later_night": date is not None, "conditions": ask("Conditions", lambda: conditions(ctx, rep, inst, not demo), {}),
              "candidates": rows, "sources": sources, "costs": costs,
              "not_listed": [x for x in (campaigns_note(ctx, rep),) if x]}
    return json.loads(json.dumps(report, default=plain))


def plain(value):
    if hasattr(value, "isoformat"):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return str(value)
