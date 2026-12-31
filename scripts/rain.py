#!/usr/bin/env python3
"""Rain at the site: on the radar now, and whether it is due.

    ./ty rain                 the rain now and the next two hours
    ./ty rain --json
    ./ty rain --watch --every 15 --until 06:00 --flash "Living room"
                              look every 15 minutes (every 25 when the forecast
                              is clear and dry to the end and the radar has no
                              rain within 100 km; every 10 with rain that
                              near); a line (and the room's lights pulsed
                              blue) only when rain is due within WARN_MIN,
                              starts, or clears again

What is used, all established and none of it ours (18 December 2026):
- the Met Office's 1 km UK radar composite (rain rate, observed; every 15
  min, about 5 min late; anonymous S3);
- pySTEPS's extrapolation nowcast from its last four frames, at the
  library's defaults, for the next two hours;
- the Met Office IMPROVER blend at its spot site 0.6 km off: the chance of
  rain at each hourly validity time (its own blending of the nowcast and the
  models), guidance beside the radar and the alarm's fallback when the
  radar cannot be read;
- the nearest Met Office station's last hourly report.
metoffice.py reads them in the weather environment (cache/weather-venv);
this file decides. It replaced RainViewer's coloured tiles, our own
movement and arrival code and the UKV model's rain (weather-evaluation.md:
the 7-day replay).

12 November 2026: a shower at about 23:50 had the scope bagged in a hurry;
the person asked for a warning, and whether it is a quick shower or the
night's end.
"""
import argparse
import json
import time
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
from PIL import Image

import config
import host
import interface

WARN_MIN = 45            # rain due within this: a warning
STALE_MIN = 30           # a composite older than this is history, not the rain now (one comes each 15 min)
SHOWER_MIN = 30          # rain lasting no more than this: a shower
STATE = config.DATA / "cache" / "rain.json"
MAP = config.DATA / "cache" / "rain-map.npz"      # the newest composite's rain, for the stream's cloud map
WEATHER_PY = host.WEATHER_PY
IMPROVER_DUE = 0.6       # the blend's chance of rain this high within WARN_MIN: due, whatever the radar.
                         # Over 60% it rained 58% of the time over the site in the 7-day replay; it
                         # caught rain forming in place that extrapolation cannot (14 Dec 09:30, 17 Dec
                         # 12:15: 84% each, the nowcast silent; 18 Dec 2026)


def painted(picture, box, now=None):
    """(`picture` with the radar's rain in blue, when the radar saw it), or
    (picture, None) when there is no radar picture fresh enough. `box` is the
    picture's south, west, north and east; its rows are even in latitude."""
    try:
        with np.load(MAP) as kept:
            rain, north, west, step, taken = (kept["rain"], float(kept["north"]), float(kept["west"]),
                                              float(kept["step"]), float(kept["taken"]))
    except (OSError, ValueError, KeyError):
        return picture, None
    if (now or time.time()) - taken > STALE_MIN * 60:
        return picture, None
    south, west_, north_, east = box
    w, h = picture.size
    col = np.floor((west_ + (np.arange(w) + 0.5) / w * (east - west_) - west) / step).astype(int)
    row = np.floor((north - (north_ - (np.arange(h) + 0.5) / h * (north_ - south))) / step).astype(int)
    inside = ((row >= 0) & (row < rain.shape[0]))[:, None] & ((col >= 0) & (col < rain.shape[1]))[None]
    wet = rain[np.clip(row, 0, rain.shape[0] - 1)][:, np.clip(col, 0, rain.shape[1] - 1)] & inside
    out = np.asarray(picture.convert("RGB")).astype(float)
    wet &= np.ptp(out, axis=2) < 70             # the coast and the telescope's ring stay on top
    out[wet] = out[wet] * 0.55 + np.array((30, 110, 255)) * 0.45
    return Image.fromarray(out.astype(np.uint8)), taken


WET_CODES = range(9, 31)   # Met Office weather codes: showers, drizzle, rain, sleet, hail, snow, thunder


def station_rain(lat, lon):
    """What the nearest Met Office land station saw falling in its last
    hourly report (feeds.station_obs): observed on the ground, the check a
    radar echo is set against. Its weather code says what falls, not how
    much."""
    import feeds
    last = feeds.station_obs(lat, lon)
    if not last:
        return None
    code = last.get("weather_code")
    return {"source": f"Met Office station, {last.get('area') or 'nearest'}", "kind": "observed",
            "at": last["datetime"], "weather_code": code, "wet": code in WET_CODES if code is not None else None}


def look(site=None):
    """One look (metoffice.look, in the weather environment), with the
    station's report; noted for the scores."""
    import subprocess

    import clouds
    site = site or config.load()["site"]
    try:
        if not WEATHER_PY.exists():
            raise FileNotFoundError(WEATHER_PY)
        run = subprocess.run([str(WEATHER_PY), str(Path(__file__).with_name("metoffice.py")), "--look"],
                             capture_output=True, text=True, encoding="utf-8", timeout=240, **host.QUIET)
        if not run.stdout.strip() and "ModuleNotFoundError" in run.stderr:      # made, and its packages not all there
            answer = {"error": f"the weather environment is not complete: still installing, or {host.WEATHER_INSTALL} again"}
        else:
            answer = json.loads(run.stdout.strip().splitlines()[-1])
    except FileNotFoundError:
        answer = {"error": f"the weather environment is not installed: {host.WEATHER_INSTALL}"}
    except (OSError, subprocess.SubprocessError, ValueError, IndexError) as e:
        answer = {"error": f"the Met Office radar could not be read ({type(e).__name__})"}
    try:
        answer["station"] = station_rain(site["latitude"], site["longitude"])
    except Exception:          # noqa: BLE001 - a failing extra source never loses the radar's answer
        answer["station"] = None
    if not answer.get("error") and not answer.get("stale") and answer.get("rain_here") is not None:
        # a stale or unmeasured picture is not a new look at the sky: kept out of the scores
        clouds.note_seen("radar", "rain", answer["rain_here"], f"radar {answer['picture']}", at=answer["picture_at"])
    if answer.get("series") is not None:
        clouds.note_prediction("rain", answer["picture_at"], answer["arrives_min"], None, answer.get("lasts_min"),
                               speed_kmh=answer.get("speed_kmh"), moving_from=answer.get("moving_from"))
    answer["lines"] = lines(answer)
    return answer


def kind(lasts):
    if lasts is None:
        return "its end beyond the radar's reach: more than a shower, maybe the night's end"
    return f"a shower, about {lasts} min" if lasts <= SHOWER_MIN else f"lasting about {lasts} min"


def lines(a):
    if a.get("error"):
        return [f"rain: {a['error']}"] + _improver_lines(a)
    clock = lambda m: (datetime.fromisoformat(a["picture_at"]) + timedelta(minutes=m)).strftime("%H:%M")  # noqa: E731
    here = a.get("rain_here")
    out = [f"radar {a['picture']} (Met Office composite, observed, any echo counts"
           + (f", {a['age_min']:.0f} min old, STALE" if a.get("stale") else "") + "): "
           + ("RAIN OVER THE SITE" if here else "the site not measured" if here is None else "no rain over the site")]
    st = a.get("station")
    if st:
        out.append(f"observed, {st['source']} at {st['at'][11:16]} UT: "
                   + ("unknown" if st["wet"] is None else "rain or showers falling" if st["wet"] else "nothing falling")
                   + f" (weather code {st['weather_code']})")
    if a.get("nearest_km") is None:
        out.append("no rain within about 200 km")
    else:
        out.append(f"nearest rain {a['nearest_km']} km {a['nearest_bearing']}")
    if a.get("series") is None:
        out.append("no nowcast" + (f" ({a['nowcast_error']})" if a.get("nowcast_error") else ""))
    else:
        out.append(f"moving from the {a['moving_from']} at about {a['speed_kmh']} km/h (pySTEPS's motion near the site)")
        if a.get("arrives_min") is None:
            out.append("no rain over the site in the nowcast's 2 h")
        elif a["arrives_min"] > 0:
            out.append(f"rain due about {clock(a['arrives_min'])} ({a['arrives_min']} min after the radar picture): "
                       f"{kind(a.get('lasts_min'))} (pySTEPS nowcast)")
        elif a.get("lasts_min") is not None:
            out.append(f"rain here now: {kind(a['lasts_min'])} more (pySTEPS nowcast)")
        if a.get("unknown_from_min") is not None:
            out.append(f"from {clock(a['unknown_from_min'])} the rain over the site comes from sky the radar did not measure: unknown")
    return out + _improver_lines(a)


def _improver_lines(a):
    imp = a.get("improver") or []
    if not imp:
        return ["Met Office blend (IMPROVER): unavailable"]
    return ["Met Office blend (IMPROVER, spot 0.6 km off), chance of rain at each hour: "
            + ", ".join(f"{r['valid'][11:16]} {r['p_rain']:.0%}" for r in imp if r.get("p_rain") is not None)]


CALM_EVERY_MIN = 25      # forecast clear and dry to the end, no rain on the radar near: this seldom (under
                         # readiness's 30 min, after which a watch with no look reads as hung)
CLOSE_EVERY_MIN = 10     # rain on the radar within CLOSE_KM: this often
CLOSE_KM = 100
CALM_CLOUD, CALM_RAIN = 20, 10   # the forecast's most cloud (%) and rain chance (%) left in the night, for calm


def pace(a, every, until, weather=None):
    """Minutes to the next look, and why: CLOSE_EVERY_MIN with rain near,
    CALM_EVERY_MIN when the forecast says clear and dry to `until` and the
    radar has nothing near, else `every`. 12 November 2026, the person: with
    perfect clear skies forecast all night, these can be turned down."""
    if a and a.get("nearest_km") is not None and a["nearest_km"] <= CLOSE_KM:
        return min(every, CLOSE_EVERY_MIN), f"rain {a['nearest_km']} km away"     # never slower than asked
    if warning_state(a)[0] != "dry":
        return every, "the rain warning is not dry"        # conflicting or missing evidence never relaxes it
    if not a or a.get("error") or a.get("stale"):
        # No fresh radar: never the relaxed pace, which is for a radar that
        # shows nothing near, not for one that cannot be seen.
        return every, "no fresh radar picture"
    try:
        import feeds
        if weather is None:
            site = config.load()["site"]
            weather = feeds.weather(site["latitude"], site["longitude"])
        now = time.time()
        hours = [i for i, t in enumerate(weather["time"]) if now - 3600 <= t <= until.timestamp()]
        clouds_ = [weather["cloud_cover"][i] for i in hours]
        wets = [weather["precipitation_probability"][i] for i in hours]
        stamps = [weather["time"][i] for i in hours]
        # every hour from now to the end, none missing: a gap or a short forecast is not clear and dry
        whole = (stamps and stamps[0] <= now and stamps[-1] >= until.timestamp() - 3600
                 and all(b - a_ == 3600 for a_, b in zip(stamps, stamps[1:])))
        if not whole or None in clouds_ or None in wets:
            return every, "the forecast has hours missing"
        if feeds.used.get("Open-Meteo", {}).get("state") == "stale":
            return every, "the forecast is an old copy"          # a stale forecast never relaxes the watch
        cloud, wet = max(clouds_), max(wets)
    except Exception:            # no forecast: the pace asked for
        return every, "no forecast to go by"
    if cloud <= CALM_CLOUD and wet < CALM_RAIN and (not a or a.get("nearest_km") is None
                                                     or a["nearest_km"] > CLOSE_KM):
        return max(every, CALM_EVERY_MIN), f"forecast clear and dry to the end (cloud at most {cloud}%, rain {wet}%)"
    return every, f"forecast cloud up to {cloud}%, rain chance up to {wet}%"


def _improver_due(a, now):
    """The blend's highest chance of rain at a validity time from an hour ago
    (an instant's rate, so the hour round it) to WARN_MIN ahead, or None."""
    from datetime import timezone as tz
    ps = []
    for r in a.get("improver") or []:
        try:
            t = datetime.fromisoformat(r["valid"].replace("Z", "+00:00")).replace(tzinfo=tz.utc).timestamp()
        except (KeyError, ValueError):
            continue
        if now - 1800 <= t <= now + WARN_MIN * 60 + 1800 and r.get("p_rain") is not None:
            ps.append(r["p_rain"])
    return max(ps) if ps else None


def warning_state(a, now=None):
    """(state, why) from one look: state "here", "due", "unknown" or "dry".
    The one rain decision: the watch and the night end's flats both use it.
    Here: the composite has rain over the site. Due: the Met Office blend's
    chance of rain is IMPROVER_DUE or more within WARN_MIN (rain forming in
    place, which extrapolation cannot see), or the pySTEPS nowcast has it
    over the site within WARN_MIN of now. Unknown: no look, no fresh composite (the blend below that),
    the site or the next WARN_MIN not measured, or no nowcast. Never "dry"
    on anything missing."""
    now = now or time.time()
    if not a:
        return "unknown", "the rain radar could not be read"
    blind = a.get("error") or (f"its newest composite is {a.get('age_min', 0):.0f} min old" if a.get("stale") else None)
    if blind:
        p = _improver_due(a, now)
        if p is not None and p >= IMPROVER_DUE:
            return "due", f"the Met Office blend gives a {p:.0%} chance of rain within {WARN_MIN} min; the radar: {blind}"
        return "unknown", f"the rain radar could not be read: {blind}" + (f"; the Met Office blend gives {p:.0%}" if p is not None else "")
    if a.get("rain_here"):
        return "here", "rain is over the site now"
    p = _improver_due(a, now)
    if p is not None and p >= IMPROVER_DUE:
        return "due", f"the Met Office blend gives a {p:.0%} chance of rain within {WARN_MIN} min"
    if a.get("rain_here") is None:
        return "unknown", "the radar did not measure the site"
    if a.get("series") is None:
        return "unknown", "no nowcast from the radar"
    due = a.get("arrives_in_min")
    if due is not None and due <= WARN_MIN:
        return "due", f"rain is due in about {due:.0f} min (pySTEPS nowcast)"
    gap = a.get("unknown_from_min")
    if gap is not None and gap - a.get("age_min", 0) <= WARN_MIN:
        return "unknown", "the next minutes come from sky the radar did not measure"
    return "dry", None


def _silence():
    """The silence asked for on the phone: {"until": time, "kind": "rain" or
    "blind"}, or None. Kept on disk, so a watch started again keeps to it."""
    try:
        kept = json.loads(SILENCE.read_text(encoding="utf-8"))
        return kept if kept["until"] and kept["kind"] else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def silenced(kind, now=None):
    """Whether an alert of this kind ("rain", or "blind": rain not being
    watched) is silenced now. Silencing "the radar cannot be read" never
    silences rain itself."""
    kept = _silence()
    return bool(kept and (now or time.time()) < kept["until"] and kept["kind"] in ("rain", kind))


def _ring(words, kind, say):
    """Ring the phone, in the background, and keep the silence it answers with."""
    import threading
    import alert

    def ring():
        minutes = alert.wake(words, say_it=say, kind=kind, kinds=("rain",) if kind == "rain" else ("rain", "blind"))
        if minutes:
            import records
            until = time.time() + minutes * 60
            records.write(SILENCE, {"until": until, "kind": kind}, indent=None)
            say(f"  silenced until {datetime.fromtimestamp(until):%H:%M}; it rings again then if it still stands")
    threading.Thread(target=ring, daemon=True).start()


def watch(every, until, room=None, say=print, wake=False):
    """Look every `every` minutes until `until` (HH:MM), more or less often
    as pace() says; say a line only when the warning changes (rain due
    within WARN_MIN, rain here, or clear again) or the pace does."""
    import alert
    import kitwatch
    # "in": until the kit is recorded brought in, however long (17 December
    # 2026: a watch ending at a set hour would leave a kit still out bare).
    till_in = until == "in"
    if till_in:
        end = datetime.now() + timedelta(hours=1)
    else:
        end = datetime.strptime(until, "%H:%M").replace(year=datetime.now().year, month=datetime.now().month,
                                                         day=datetime.now().day)
        if end < datetime.now():
            end += timedelta(days=1)
    last, paced, failed, undecided, bagged = None, None, 0, 0, False
    try:        # a beat at the start: a watch hung before its first look is then seen
        import records
        records.write(WATCH_BEAT, {"t": time.time(), "radar_ok": False, "failed_looks": 0, "started": True},
                      indent=None)
    except (OSError, TypeError, ValueError):
        pass
    while True:
        kit = kitwatch.status().get("state")    # once a look: "in" ends a watch till in; "bagged" quiets it
        # Bagged (kitwatch.py --bagged, the owner's word): covered, so nothing goes to
        # the phone or the lights, only the log (the owner, 27 December 2026: "why would i
        # need rain alerts for a bagged telescope?"; on the 21st the wake rang for two
        # hours over a bag). Off again: judged afresh, so rain already due rings.
        if bagged and kit != "bagged":
            last, undecided = None, 0
        bagged = kit == "bagged"
        if (kit == "in") if till_in else datetime.now() >= end:
            say("the telescope is recorded indoors, so there is nothing to watch over: recorded outside, the watch starts" if till_in else
                "the watch ends at the time it was given")
            break
        if till_in:
            end = datetime.now() + timedelta(hours=1)
        try:
            a = look()
        except Exception as problem:     # noqa: BLE001 - whatever a look trips on, the watch goes on
            say(f"{datetime.now():%H:%M} rain check failed ({problem}); trying again next time")
            a = None
        # The watch's own heartbeat, so a hung or blind watch is told from a
        # working one (readiness.py, schedule.py's guard), and the radar lost
        # three looks running is said to the person (17 December 2026). So is
        # a radar that reads but never lets rain be judged (no nowcast, the
        # site not measured): as blind, with the process and the radar fine.
        failed = 0 if a and not a.get("error") and not a.get("stale") else failed + 1   # stale is not a look
        # A radar read is not yet a warning that can be given: the decision goes with it (readiness.py).
        decided, reason = warning_state(a)
        undecided = undecided + 1 if failed or decided == "unknown" else 0      # one count, so one call
        try:
            import records
            records.write(WATCH_BEAT, {"t": time.time(), "radar_ok": failed == 0, "failed_looks": failed,
                                       "state": decided, "why": reason}, indent=None)
        except (OSError, TypeError, ValueError):
            pass
        kept = _silence()
        ended = bool(kept and time.time() >= kept["until"])     # what still stands rings again, once
        if ended:
            SILENCE.unlink(missing_ok=True)
        if wake and not bagged and (undecided == 3 or (ended and undecided > 3 and last not in ("here", "due"))) \
                and not silenced("blind"):
            _ring(("The rain radar cannot be read" if failed else "Whether rain is coming cannot be told") +
                  ": rain is not being watched. Check the sky or cover the telescope.", "blind", say)
        if a is not None:
            # From now, not from the picture; a stale picture never clears a warning.
            state, why = warning_state(a)
            if state == "unknown" and last in ("here", "due"):
                say(f"{datetime.now():%H:%M} {why}: the rain warning stands until a fresh look says otherwise")
                state = last
            if state == "unknown":
                # Not dry and not an alarm: said once; three such looks wake the person (above).
                if last != "unknown":
                    say(f"{datetime.now():%H:%M} rain not known: {why}")
                last = state
            elif state != last or (ended and state in ("here", "due")):
                alarm = state in ("here", "due")
                if alarm or last is not None:
                    say(f"{datetime.now():%H:%M} " + (f"RAIN WARNING ({why}): " if alarm else "rain warning over: ")
                        + "; ".join(a.get("lines") or [why or "radar clear"]))
                quiet = silenced("rain")
                if alarm and quiet:
                    say("  not rung: silenced from the phone")
                if alarm and wake and not bagged and not quiet:
                    # The phone first and in the background, so neither the lights nor the next look wait on it.
                    words = "Rain is here. Cover the telescope." if state == "here" else \
                        "Rain is on the way. Cover the telescope."
                    _ring(words, "rain", say)
                if alarm and room and not bagged and not quiet:
                    try:
                        alert.flash(room, "Blue")
                    except Exception as problem:        # a light that fails never stops the watch
                        say(f"  the {room} lights could not be pulsed: {problem}")
                if last is None and state == "dry":
                    say(f"{datetime.now():%H:%M} rain watch on: " + "; ".join(a.get("lines") or []))
                last = state
            if not a.get("error"):
                _keep(a)
        minutes, why = pace(a, every, end)
        if minutes != paced:
            say(f"{datetime.now():%H:%M} rain watch: looking every {minutes:g} min ({why})")
            paced = minutes
        kept = _silence()       # look again as a silence ends, not up to half an hour after
        left = kept["until"] - time.time() + 1 if kept else minutes * 60
        time.sleep(max(5, min(minutes * 60, left)))


WATCH_BEAT = config.DATA / "cache" / "rain-watch.json"   # each look of a running watch
SILENCE = config.DATA / "cache" / "rain-silence.json"    # asked for on the phone's alert


def _keep(a):
    try:
        import records      # whole or not at all: the sky hook reads it while it is written
        records.write(STATE, {**a, "t": time.time()}, indent=None)
    except (OSError, TypeError, ValueError):
        pass


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fresh", type=float, default=0, metavar="SECONDS",
                    help="reuse the last look if it is this new (the sky hook's), else look again")
    ap.add_argument("--watch", action="store_true", help="look again every --every minutes until --until")
    ap.add_argument("--every", type=float, default=15)
    ap.add_argument("--until", default="06:00", help="HH:MM, or in: until the kit is recorded brought in (kitwatch.py --in)")
    ap.add_argument("--flash", metavar="ROOM", help="with --watch: pulse this Hue room's lights blue on a warning")
    ap.add_argument("--wake", action="store_true",
                    help="with --watch: on a warning, wake the person by ntfy (./ty alert ntfy) until they answer")
    args = ap.parse_args()
    if args.watch:
        watch(args.every, args.until, args.flash, say=lambda line: print(line, flush=True), wake=args.wake)
        return

    def work():
        if args.fresh:
            try:
                kept = json.loads(STATE.read_text(encoding="utf-8"))
                if time.time() - kept["t"] < args.fresh and kept.get("lines"):
                    if not args.json:
                        print("\n".join(kept["lines"]))
                    return kept
            except (OSError, ValueError, KeyError):
                pass
        a = look()
        _keep(a)
        if not args.json:
            print("\n".join(a.get("lines") or []))
        return a

    interface.main("rain", work, args.json)


if __name__ == "__main__":
    main()
