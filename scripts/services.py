#!/usr/bin/env python3
"""The outside services: which are here, which are connected, and connecting one.

    ./ty services                    every service, what it adds and how it stands
    ./ty services --json
    ./ty services test [NAME ...]    ask each (or these) for real data for this site, and keep the answer
    ./ty services connect NAME       open its page, say what to do, take the key and try it before keeping it

A person runs `connect` themselves, in a terminal: the key is typed there,
unseen, and goes nowhere but config.toml and the service. It is never given
to an agent. The Welcome screen has the same.

The list is services.toml. `test telegram` sends one message, so it is only
done when named; no other test sends or changes anything. A test that passed
says the service answered then: how old the weather is now is said by the
commands that use it, and missing data is never taken for a clear sky.
Whether tonight's rain watch is running and can see is ./ty readiness.
"""
import argparse
import getpass
import json
import math
import subprocess
import sys
import tomllib
import webbrowser
from datetime import datetime, timedelta, timezone
from pathlib import Path

import config
import host
import interface
import records

LIST = Path(__file__).with_name("services.toml")
RECORD = config.DATA / "cache" / "services.json"
WEATHER_PY = host.WEATHER_PY
SAYS = {"ready": "answered", "untried": "not tried yet", "set up": "set up; its own command tries it", "not set up": "not set up", "failed": "did not answer", "old": "answered too long ago to count",
        "not here": "does not cover this site", "no site": "waits for your location"}
OLD_DAYS = 30        # an answer older than this no longer counts; services.toml's lasts_days says a shorter life


class Failed(Exception):
    """A service that did not give what it should, in words fit to show: never the address asked, which can hold a key.
    `checks` is what it did get to, for a service that takes more than one step."""

    def __init__(self, says, checks=()):
        super().__init__(says)
        self.checks = list(checks)


def items():
    return tomllib.loads(LIST.read_text(encoding="utf-8"))["service"]


def named(name):
    found = next((s for s in items() if name.lower() in (s["id"], s["name"].lower())), None)
    if not found:
        raise interface.Refusal("INVALID_REQUEST", f"No such service: {name}. They are {', '.join(s['id'] for s in items())}.")
    return found


def site():
    """The person's own site, or None while it is still the example's."""
    if not config.FILE.exists():
        return None
    mine, example = config.load()["site"], config.example()["site"]
    return None if all(mine.get(k) == example.get(k) for k in ("latitude", "longitude")) else mine


def covers(where, at):
    lat, lon = at["latitude"], at["longitude"]
    if where == "uk":
        # The Met Office's radar and stations; the edges are for its own answer to settle.
        return 49.5 <= lat <= 61.5 and -9 <= lon <= 2.5
    if where == "meteosat":
        # Within 65 degrees of the point under the satellite; beyond, it sees too flat to tell cloud.
        return math.cos(math.radians(lat)) * math.cos(math.radians(lon)) >= math.cos(math.radians(65))
    return True


def setting(name):
    section, key = name.split(".")
    if not config.FILE.exists():
        return None
    return config.section_of(config._read(config.FILE), section).get(key)


def set_up(service):
    """Whether what it needs from the person is there."""
    if service["account"] == "none":
        return True
    if service["id"] == "metoffice":
        import feeds
        return bool(feeds.metoffice_key())
    if service["id"] == "telegram":
        import notify
        return bool(notify.settings()[0])
    if service["id"] == "eumetsat":
        return (Path.home() / ".eumdac" / "tokens").exists()
    if service["id"] == "hue":
        return (config.DATA / "cache" / "hue.json").exists()
    if service["id"] == "speaker":
        return bool(setting("alerts.speaker"))
    if service["id"] == "skycam":
        return (config.DATA / "calibration" / "skycam.json").exists()
    return all(setting(v["setting"]) for v in service["values"] if not v.get("optional"))


def weather_put_in():
    """When the weather environment's packages last changed: a failure from before then says nothing of the service."""
    changed = [f.stat().st_mtime for f in (*WEATHER_PY.parents[1].glob("lib/python3*/site-packages"), *WEATHER_PY.parents[1].glob("Lib/site-packages"))]
    return datetime.fromtimestamp(max(changed), timezone.utc) if changed else None


def report():
    at, kept, out = site(), records.read(RECORD, {}) or {}, []
    for s in items():
        last = kept.get(s["id"]) or {}
        lacks = s.get("weather_environment") and not WEATHER_PY.exists()
        if s.get("weather_environment") and last and not last["ok"] and (put := weather_put_in()) and datetime.fromisoformat(last["at"]) < put:
            last = {}
        here = s["kind"] == "here"              # a phone or a lamp: the same wherever the telescope is
        state = ("no site" if at is None and not here else "not here" if at and not covers(s["where"], at) else
                 "not set up" if lacks or not set_up(s) else
                 "set up" if s["id"] not in TESTS else
                 "untried" if not last or (not here and last.get("site") != where(at)) else "failed" if not last["ok"] else
                 "old" if datetime.now(timezone.utc) - datetime.fromisoformat(last["at"]) > timedelta(days=s.get("lasts_days", OLD_DAYS)) else "ready")
        tested = last.get("at") if state in ("ready", "failed", "old") else None
        nxt = None
        if state == "not set up":
            nxt = host.WEATHER_INSTALL if lacks else s.get("command") or f"./ty services connect {s['id']}"
        elif state == "failed":
            nxt = f"./ty services connect {s['id']}" if s["account"] in ("key", "sign-in") else f"./ty services test {s['id']}"
        elif state in ("untried", "old"):
            nxt = f"./ty services test {s['id']}"
        out.append({"id": s["id"], "name": s["name"], "kind": s["kind"], "gives": s["gives"], "account": s["account"],
                    "state": state, "tested": tested, "detail": last.get("detail") if tested else None,
                    "checks": last.get("checks", []) if tested else [], "signed_in": signed_in(s), "next": nxt,
                    "page": s.get("page"), "steps": s.get("steps", []), "kept": s.get("kept"),
                    "values": [{"setting": v["setting"], "label": v["label"], "secret": v["secret"], "optional": bool(v.get("optional"))}
                               for v in s.get("values", [])]})
    rain = next(s for s in out if s["id"] == "radar")
    return {"services": out, "ready": sum(s["state"] == "ready" for s in out), "of": sum(s["state"] != "not here" for s in out),
            "rain_chain_tested": rain["tested"] if rain["state"] == "ready" else None}


def signed_in(service):
    """When a person last signed in, where that is kept: a test since then does not make the sign-in younger."""
    return (records.read(config.DATA / "cache" / "eumetsat-signin.json", {}) or {}).get("at") if service["account"] == "sign-in" else None


def where(at):
    return [round(at["latitude"], 2), round(at["longitude"], 2)] if at else None


# --- asking each for real data ----------------------------------------------------

def _get(url, headers=None, **params):
    import requests
    try:
        reply = requests.get(url, params=params, headers=headers, timeout=25)
    except requests.RequestException as problem:
        raise Failed(f"could not be reached ({type(problem).__name__})") from None
    if reply.status_code in (401, 403):
        raise Failed(f"refused the key (HTTP {reply.status_code})")
    if not reply.ok:
        raise Failed(f"answered HTTP {reply.status_code}")
    return reply


def _fed(key, answer):
    """A feed's answer, only if it is new: feeds.py gives an old copy when the source fails."""
    import feeds
    name = feeds.SOURCES[key][0]
    if not answer or feeds.used.get(name, {}).get("state") not in ("fresh", "cached"):
        raise Failed("gave nothing new")
    return answer


def test_open_meteo(at, given):
    import feeds
    hours = _fed("weather8w", feeds.weather(at["latitude"], at["longitude"]))
    ahead = [t for t in hours["time"] if t > datetime.now(timezone.utc).timestamp()]
    if not ahead:
        raise Failed("its forecast is all in the past")
    return f"a forecast {len(ahead) // 24} days ahead"


def test_seeing(at, given):
    import feeds
    return f"{len(_fed('seeing', feeds.seeing(at['latitude'], at['longitude'])))} steps of three hours"


def test_light(at, given):
    import feeds
    dark = _fed("lightpollution", feeds.light_pollution(at["latitude"], at["longitude"]))
    return f"{dark['sqm']:.1f} magnitudes to the square arcsecond, about Bortle {dark['bortle']}"


def test_airports(at, given):
    import clouds
    import requests
    try:
        near = clouds.airports(at)
    except (requests.RequestException, ValueError, KeyError) as problem:
        raise Failed(f"could not be read ({type(problem).__name__})") from None
    if not near:
        raise Failed("no airport within 150 km has reported in the last three hours")
    return "; ".join(f"{a['name']} ({a['id']}) {a['km']} km {a['from']}, {a['age_min']} min old" for a in near[:3])


def test_radar(at, given):
    """The whole chain a rain warning takes: a new picture that measures the site, the nowcast from it, and
    rain.py's own decision with both. Any one missing and no warning could be trusted."""
    import rain
    seen = rain.look(at)
    picture = not seen.get("error") and not seen.get("stale") and seen.get("rain_here") is not None
    checks = [step("radar picture of this site", picture, seen.get("error") or (f"of {seen.get('picture')}" + (", too old" if seen.get("stale") else "")))]
    if not picture:
        raise Failed(seen.get("error") or "its picture is old, or does not measure this site: rain here is not known", checks)
    checks.append(step("nowcast", seen.get("series") is not None, seen.get("nowcast_error")))
    state, why = rain.warning_state(seen)
    checks.append(step("rain can be judged", state != "unknown", why))
    if not all(c["ok"] for c in checks):
        raise Failed(f"the radar answers, but no rain warning could be given: {why or seen.get('nowcast_error') or 'no nowcast'}", checks)
    says = {"here": "rain here", "due": "rain due", "dry": "no rain due"}[state]
    return f"radar of {seen['picture']}, the nowcast and the warning's decision: {says} then", checks


def step(name, ok, detail=None):
    return {"name": name, "ok": bool(ok), "detail": detail or None}


def test_eumetsat(at, given):
    """Signed in, then the newest cloud mask downloaded and read over the site: the catalogue alone proves neither."""
    try:
        done = subprocess.run([str(WEATHER_PY), "-W", "ignore", str(Path(__file__).with_name("products.py")), "--check"],
                              capture_output=True, text=True, encoding="utf-8", timeout=150, **host.QUIET)
    except (OSError, subprocess.TimeoutExpired):
        raise Failed(f"the weather environment did not answer ({host.WEATHER_INSTALL})") from None
    got = {}
    for line in done.stdout.splitlines():
        if line.startswith("CHECK "):
            row = json.loads(line[6:])
            got[row["step"]] = row
    entry, mask = got.get("sign-in"), got.get("mask", {})
    if not entry:
        raise Failed(f"could not be asked ({host.WEATHER_INSTALL} mends its libraries)")
    checks = [step("sign-in", entry["ok"], entry.get("kind"))]
    if not entry["ok"]:
        raise Failed("the sign-in has run out: sign in again" if entry["refused"] else "could not be reached", checks)
    if not mask.get("ok"):
        raise Failed(f"signed in, but no cloud mask could be read ({mask.get('kind', 'it stopped')})", [*checks, step("cloud mask", False, mask.get("kind"))])
    age = round((datetime.now(timezone.utc) - datetime.fromisoformat(mask["scan_end"])).total_seconds() / 60)
    known = mask["site"] in ("clear", "partly cloudy", "cloud", "dust", "ash", "snow or ice")
    checks += [step("cloud mask", True, f"scan ended {age} min before"), step("this site read from it", known, mask["site"])]
    if not known:
        raise Failed("its cloud mask was read, but says nothing of this site", checks)
    if age > 60:
        raise Failed(f"its newest cloud mask was {age} min old", checks)
    return f"cloud mask {age} min old then, read over this site: {mask['site']}", checks


def test_meteosource(at, given):
    rows = _get("https://www.meteosource.com/api/v1/free/point", lat=f"{at['latitude']:.3f}", lon=f"{at['longitude']:.3f}",
                sections="hourly", timezone="UTC", units="metric", key=given.get("meteosource.key") or setting("meteosource.key"))
    try:
        return f"a forecast {len(rows.json()['hourly']['data'])} hours ahead"
    except (ValueError, KeyError, TypeError):
        raise Failed("answered, but not with a forecast") from None


def test_metoffice(at, given):
    """The nearest station, and a report from it: finding one proves only the key."""
    import feeds
    key = {"apikey": given.get("metoffice.key") or feeds.metoffice_key()}
    checks = []
    try:
        place = _get(feeds.OBS + "nearest", key, lat=round(at["latitude"], 2), lon=round(at["longitude"], 2)).json()[0]
        checks.append(step("nearest station", True, place["area"]))
        last = max(_get(feeds.OBS + place["geohash"], key).json(), key=lambda o: o["datetime"])
        taken = datetime.fromisoformat(last["datetime"])
    except (ValueError, KeyError, TypeError, IndexError):
        raise Failed("found a station, but no report from it" if checks else "answered, but named no station",
                     [*checks, step("its report", False)]) from None
    except Failed as problem:
        raise Failed(str(problem), [*checks, step("its report", False)]) from None
    age = round((datetime.now(timezone.utc) - taken).total_seconds() / 60)
    seen = last.get("temperature") is not None or last.get("weather_code") is not None
    checks.append(step("its report", seen and age <= 180, f"{age} min old"))
    if not seen or age > 180:
        raise Failed(f"the station in {place['area']} has " + ("nothing newer than " + f"{age} min" if seen else "sent an empty report"), checks)
    warm = f"{last['temperature']} °C" if last.get("temperature") is not None else f"weather code {last['weather_code']}"
    return f"the station in {place['area']} reported {warm} at {taken:%H:%M} UT", checks


def _telegram(token, method, **params):
    try:
        reply = _get(f"https://api.telegram.org/bot{token}/{method}", **params).json()["result"]
    except Failed as problem:
        raise Failed("does not know that token" if "404" in str(problem) or "refused" in str(problem) else str(problem)) from None
    except (ValueError, KeyError, TypeError):
        raise Failed("answered, but not as Telegram does") from None
    return reply


def test_telegram(at, given):
    """Finds the chat from the person's own message when it was not given; sends one message."""
    import notify
    token = given.get("telegram.token") or notify.settings()[0]
    bot = _telegram(token, "getMe")["username"]
    chat = given.get("telegram.chat") or (None if given.get("telegram.token") else notify.settings()[1])
    if not chat:
        wrote = {str(u["message"]["chat"]["id"]) for u in _telegram(token, "getUpdates")
                 if u.get("message", {}).get("chat", {}).get("type") == "private"}
        if len(wrote) != 1:
            raise Failed(f"the token is right. Now send @{bot} any message, then try again" if not wrote else
                         "more than one person has written to this bot: give your chat number")
        chat = given["telegram.chat"] = wrote.pop()
    try:
        _telegram(token, "sendMessage", chat_id=chat, text="TelescopeYoke can reach you here.")
    except Failed:
        raise Failed(f"the token is right, but @{bot} may not write to that chat: send it a message first") from None
    return f"@{bot} sent a message: check your phone"


TESTS = {"open-meteo": test_open_meteo, "7timer": test_seeing, "light-pollution": test_light, "airports": test_airports,
         "radar": test_radar, "eumetsat": test_eumetsat, "meteosource": test_meteosource, "metoffice": test_metoffice,
         "telegram": test_telegram}


def test(name, given=None):
    """Ask one service for real data. Kept, unless it was with values not saved yet (given)."""
    service, at = named(name), site()
    if config.DEMO:
        raise interface.Refusal("DEMO_UNSUPPORTED", "The demo asks no outside service.")
    if at is None and service["kind"] != "here":
        raise interface.Refusal("NOT_READY", "Your location comes first: the services are asked about it.")
    if service["id"] not in TESTS:
        raise interface.Refusal("INVALID_REQUEST", f"{service['name']} is tried with its own command: {service['command']}")
    if at and not covers(service["where"], at):
        return {"id": service["id"], "ok": False, "detail": SAYS["not here"]}
    if given is None and not set_up(service):
        return {"id": service["id"], "ok": False, "detail": SAYS["not set up"]}
    try:
        said = TESTS[service["id"]](at, given if given is not None else {})
        detail, checks = said if isinstance(said, tuple) else (said, [])
        answer = {"ok": True, "detail": detail, "checks": checks}
    except Failed as problem:
        answer = {"ok": False, "detail": str(problem), "checks": problem.checks}
    if given is None:
        keep(service["id"], answer, at)
    return {"id": service["id"], **answer}


def keep(name, answer, at):
    entry = {**answer, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "site": where(at)}
    records.change(RECORD, lambda r: r.update({name: entry}), empty={})


# --- connecting one ----------------------------------------------------------------

def connect(name, given):
    """Try a service with what the person typed; kept in config.toml only if it answers."""
    service = named(name)
    allowed = {v["setting"]: v for v in service.get("values", [])}
    if not allowed or set(given) - set(allowed):
        raise interface.Refusal("INVALID_REQUEST", f"{service['name']} does not take those.")
    given = {k: str(v).strip() for k, v in given.items() if v and str(v).strip()}
    for key, value in allowed.items():
        if key not in given and not value.get("optional"):
            raise interface.Refusal("INVALID_REQUEST", f"{value['label']}: nothing was typed.")
    if any(len(v) > 400 or not v.isprintable() for v in given.values()):
        raise interface.Refusal("INVALID_REQUEST", "That does not look like a key: it is too long, or has characters no key has.")
    answer = test(name, given)
    if answer["ok"]:
        config.save({tuple(k.split(".")): v for k, v in given.items()})
        keep(service["id"], {k: answer[k] for k in ("ok", "detail", "checks")}, site())
    return dict(answer, saved=answer["ok"])


def sign_in(code=None):
    """EUMETSAT's own page in the browser; then, with what it copied, the sign-in kept."""
    if not WEATHER_PY.exists():
        raise interface.Refusal("NOT_READY", f"The cloud mask's libraries come first: {host.WEATHER_INSTALL}")
    if code is not None and (len(code) > 4000 or not code.strip().isprintable() or code.strip().startswith("-")):
        raise interface.Refusal("INVALID_REQUEST", "That is not what EUMETSAT's page copies.")
    try:        # the code goes in on stdin: a command's words can be read by anyone on the computer
        done = subprocess.run([str(WEATHER_PY), str(Path(__file__).with_name("eumetsat_login.py")), *(["-"] if code else [])],
                              input=(code or "").strip(), capture_output=True, text=True, encoding="utf-8", timeout=60, **host.QUIET)
    except (OSError, subprocess.TimeoutExpired):
        raise interface.Refusal("NOT_READY", "EUMETSAT's sign-in did not answer. Start it again.") from None
    if done.returncode:
        raise interface.Refusal("NOT_READY", "EUMETSAT did not take it: the code lasts under a minute. Start the sign-in again.")
    return test("eumetsat") if code else {"id": "eumetsat", "opened": done.stdout.split()[0]}


def connect_here(name):
    """The same, in the person's own terminal."""
    service = named(name)
    if service["account"] not in ("key", "sign-in"):
        steps = "\n".join(f"  {i}. {s}" for i, s in enumerate(service.get("steps", []), 1))
        print(f"{service['name']}: " + (f"set up at home:\n{steps}" if steps else "needs no account."))
        return 0
    if not sys.stdin.isatty():
        raise interface.Refusal("INVALID_REQUEST", f"The person runs this themselves, in a terminal: ./ty services connect {service['id']}. "
                                                   "Keys and codes are typed there, never into a conversation.")
    print(f"{service['name']} gives {service['gives']}.\n")
    for i, step in enumerate(service["steps"], 1):
        print(f"  {i}. {step}")
    print(f"\nIts page: {service['page']}")
    if input("Open it now? [Y/n] ").strip().lower() in ("", "y", "yes"):
        webbrowser.open(service["page"])
    if service["account"] == "sign-in":
        input("Press Enter when you have an account, to sign in.")
        sign_in()
        answer = sign_in(getpass.getpass("Paste what the page copied (it is not shown): "))
    else:
        answer = connect(name, {v["setting"]: (getpass.getpass if v["secret"] else input)(f"{v['label']}{' (it is not shown)' if v['secret'] else ''}: ")
                                for v in service["values"]})
    print(f"{'✓' if answer['ok'] else '✗'} {service['name']}: {answer['detail']}"
          + ("" if answer["ok"] else ". Nothing was kept." if service["account"] == "key" else ""))
    return 0 if answer["ok"] else 1


def show(data):
    marks = {"ready": "✓", "set up": "✓", "failed": "✗", "not here": "-"}
    titles = {"forecast": "Forecasts (what a model expects)", "observed": "Observed near the site", "here": "At the site and at home"}
    for kind, title in titles.items():
        print(title)
        for s in (s for s in data["services"] if s["kind"] == kind):
            print(f"  {marks.get(s['state'], '·')} {s['name']}: {s['gives']}\n      {SAYS[s['state']]}"
                  + (f" {s['tested'][:16].replace('T', ' ')} UT: {s['detail']}" if s["tested"] else "")
                  + (f". Signed in {s['signed_in'][:10]}" if s["signed_in"] else "") + (f". Next: {s['next']}" if s["next"] else ""))
    print(f"\n{data['ready']} of {data['of']} answering." + (
          f" The rain warning's parts all worked on {data['rain_chain_tested'][:10]}; whether one is watching now is ./ty readiness."
          if data["rain_chain_tested"] else " No rain warning has been shown to work here: do not leave a telescope outside on the strength of these."))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", nargs="?", choices=("test", "connect"))
    ap.add_argument("names", nargs="*", metavar="NAME")
    ap.add_argument("--json", action="store_true", help="answer in JSON (see schemas/)")
    args = ap.parse_args()
    if args.what == "connect":
        if len(args.names) != 1:
            ap.error("connect takes one service's name")
        try:
            return connect_here(args.names[0])
        except interface.Refusal as refusal:
            sys.exit(str(refusal))
    if args.what == "test":
        def work():
            quiet = [s["id"] for s in items() if s["id"] in TESTS and not s.get("sends") and set_up(s)]
            return {"tested": [test(n) for n in args.names or quiet]}
        done = interface.main("services", work, args.json)
        for t in done["tested"]:
            print(f"{'✓' if t['ok'] else '✗'} {named(t['id'])['name']}: {t['detail']}")
        return 0 if all(t["ok"] for t in done["tested"]) else 1
    data = interface.main("services", report, args.json)
    show(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
