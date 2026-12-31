#!/usr/bin/env python3
"""The security camera (the Reolink), for everything a person asks of it: one command, checked, instead of commands made up on the
night (the owner, 28 December 2026: a test had been filmed with the sound left out, and its light went off part way).

    ./ty seccam status                  the camera, its card, lights and framings, and whether picture and sound arrive
    ./ty seccam look                    a picture now, the right way up
    ./ty seccam point scope             to a framing saved in it, by name; then a picture
    ./ty seccam lights on|off|night|lock|unlock    night: night vision, no spotlight. Read back; locked, they stay off (imaging)
    ./ty seccam record NAME [--minutes N]    films with sound: ./ty bg film --kind service -- ./ty seccam record NAME
    ./ty seccam card [--test]           what its memory card holds; --test records to it for 40 s and looks for the film
    ./ty seccam card --fetch            the newest day's films copied off it
    ./ty seccam focus [PLACE]           the lens held there (30, the scope from where the camera stands), not hunting in the dark
    ./ty seccam restart                 after its card is changed: it looks for one only as it starts

`record` tries the camera first and will not start without sound (--silent to film without). It takes the full picture when the
Wi-Fi carries it and the small one (640x480, same sound) when not, keeps what the laptop plays in laptop.wav beside the film, films by
night vision (--light: the spotlight, put back on when the camera switches it off after 3 minutes), and goes on in a new file when the link drops. Ended by its time or by
./ty jobs --stop, which closes the files properly. In DATA/gearcam/NAME/: original.mkv as the camera sent it, laptop.wav, film.json.

The film itself is ffmpeg's work, and the camera's settings reolink.py's. Looked at before this was written: Reolink's own reolink-cli
(github.com/reolink/reolink-cli: framings, lights, the card's films) saves a raw stream by its number of packets and does not go on after
a drop; MediaMTX and Frigate are servers for cameras filming all the time. For fetching films off the card, use reolink-cli.

Moves nothing on the telescope.
"""
import argparse
import json
import re
import shutil
import signal
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime

import config
import records
import reolink

TRY_S = 5                       # a stream is tried for this long
ENOUGH = 0.8                    # of the pictures it should have sent in that time
STALL_S = 20                    # no more bytes for this long: the link has dropped
# The camera's own stream is kept as it came; the demo's pretend picture has to be made into one.
COPIED = ["-c", "copy"] if not config.DEMO else ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac"]
FULL_FPS = {"main": 15, "sub": 10}      # at the least, when a stream arrives whole


def say(words):
    print(words, flush=True)


def ffmpeg(*args):
    return ["ffmpeg", "-nostdin", "-hide_banner", *args]


def source(cam, stream):
    if config.DEMO:
        return cam.source(stream)
    return ["-rtsp_transport", "tcp", "-timeout", "15000000", "-i", cam.rtsp_url(stream)]


def tried(cam, stream):
    """What a stream really delivers in TRY_S: {"frames", "whole", "sound" (its loudest, dB, or None for no sound)}."""
    try:
        got = subprocess.run(ffmpeg(*source(cam, stream), "-t", str(TRY_S), "-map", "0:v", *([] if config.DEMO else ["-c", "copy"]), "-f", "null", "-",
                                    "-map", "1:a" if config.DEMO else "0:a?", "-t", str(TRY_S), "-af", "volumedetect", "-f", "null", "-"),
                             capture_output=True, text=True, timeout=TRY_S + 12).stderr
    except subprocess.TimeoutExpired:
        return {"frames": 0, "whole": False, "sound": None}
    frames = [int(n) for n in re.findall(r"frame=\s*(\d+)", got)] or [0]
    loud = re.findall(r"max_volume: (-?[\d.]+) dB", got)
    return {"frames": frames[-1], "whole": frames[-1] >= ENOUGH * TRY_S * FULL_FPS[stream], "sound": float(loud[-1]) if loud else None}


def choose(cam, wanted="auto"):
    """(stream, what it delivered): the full picture when the link carries it, or the small one."""
    for stream in (["main", "sub"] if wanted == "auto" else [wanted]):
        got = tried(cam, stream)
        if got["whole"] or wanted != "auto":
            break
        say(f"the {'full' if stream == 'main' else 'small'} picture does not come through whole ({got['frames']} pictures in {TRY_S} s)")
    if not got["frames"]:
        raise SystemExit("no picture arrives from the security camera")
    return stream, got


def picture(cam, stream="sub"):
    """One picture, turned the right way up (the camera hangs upside down), and where it is."""
    folder = config.DATA / "gearcam" / "stills"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d-%H%M%S}.jpg"
    done = subprocess.run(ffmpeg("-loglevel", "error", "-y", *source(cam, stream), "-frames:v", "1", "-vf", "hflip,vflip", str(path)),
                          capture_output=True, text=True, timeout=30)
    if done.returncode or not path.is_file():
        raise SystemExit(f"no picture: {cam.safe(done.stderr)[-300:]}")
    return path


def card(cam):
    """The memory card in words. The camera marks the days it has films of; it does not always list the films."""
    disks = cam._call("GetHddInfo", {})["value"]["HddInfo"]
    if not disks:
        return ["no memory card in it"]
    now, out = datetime.now(), []
    for d in disks:
        out.append(f"memory card: {d['capacity'] / 1024:.0f} GB, {d['size'] / 1024:.1f} GB free, "
                   f"{'in use' if d.get('mount') and d.get('format') else 'NOT usable'} (formatted: {'yes' if d.get('format') else 'no'}, "
                   f"mounted: {'yes' if d.get('mount') else 'no'})")

    def search(day):
        def moment(h, m, s):
            return {"year": now.year, "mon": now.month, "day": day, "hour": h, "min": m, "sec": s}
        return cam._call("Search", {"Search": {"channel": 0, "onlyStatus": 0, "streamType": "main", "StartTime": moment(0, 0, 0),
                                               "EndTime": moment(23, 59, 59)}})["value"].get("SearchResult", {})
    try:
        marked = search(now.day)
    except RuntimeError as e:                   # no usable card: it has nothing to search
        return [*out, f"the camera cannot look for films on it ({cam.safe(e)})"]
    days = [k + 1 for s in marked.get("Status", []) for k, on in enumerate(s["table"]) if on == "1"]
    if not days:
        return [*out, "no films on it this month"]
    files = search(days[-1]).get("File", [])
    out.append(f"days marked this month: {', '.join(map(str, days))}; films listed for day {days[-1]}: {len(files)}")
    for f in files:
        a, b = f["StartTime"], f["EndTime"]
        out.append(f"  {a['hour']:02d}:{a['min']:02d}:{a['sec']:02d} to {b['hour']:02d}:{b['min']:02d}:{b['sec']:02d}  {f.get('name', '')}")
    if not files:       # 27 December 2026: Reolink's own reolink-cli found none either
        out.append("NOT recording to it, as far as can be seen: a day is marked but there is no film. Do not count on it")
    return out


def restart():
    """Restarts the camera, which looks for its card only then, and waits until it answers. Its figures for the card are the old one's
    until it does (28 December 2026)."""
    with reolink.open_camera() as cam:
        cam._call("Reboot", {})
    say("restarting the camera")
    time.sleep(25)
    end = time.monotonic() + 150
    while time.monotonic() < end:
        try:
            with reolink.open_camera() as cam:
                say("it is back")
                say("\n".join(card(cam)))
                return True
        except (OSError, RuntimeError, SystemExit, KeyError):
            time.sleep(5)
    say("the camera has NOT come back after 3 minutes")
    return False


def card_format(cam):
    """Erases the card, for good, and waits for the camera to take it back into use."""
    disk = cam._call("GetHddInfo", {})["value"]["HddInfo"][0]
    say(f"formatting the memory card, {disk['size']} of {disk['capacity']} MB free before")
    try:
        cam._call("Format", {"HddInfo": {"id": [disk["number"]]}})
    except OSError as e:                        # it may answer only when it is done
        say(f"no answer yet: {cam.safe(e)}")
    for _ in range(18):
        time.sleep(5)
        try:
            disk = cam._call("GetHddInfo", {})["value"]["HddInfo"][0]
        except (OSError, RuntimeError, IndexError):
            continue
        if disk.get("format") and disk.get("mount") and disk["size"] > 0.9 * disk["capacity"]:
            say(f"formatted: {disk['size']} of {disk['capacity']} MB free")
            return True
    say(f"NOT formatted after 90 s: {disk}")
    return False


def fetch(cam, name):
    """A film copied off the card to DATA/gearcam/card/."""
    path = config.DATA / "gearcam" / "card" / name.replace("/", "_")
    path.parent.mkdir(parents=True, exist_ok=True)
    query = urllib.parse.urlencode({"cmd": "Download", "source": name, "output": path.name, "token": cam.token})
    with urllib.request.urlopen(f"https://{cam.host}/cgi-bin/api.cgi?{query}", context=reolink._CTX, timeout=30) as answer, path.open("wb") as f:
        shutil.copyfileobj(answer, f)
    return path


def fetch_day(cam):
    """Every film of the newest day on the card copied off it, those already here left alone. True when all of them are here, whole."""
    now = datetime.now()

    def search(day):
        ends = [{"year": now.year, "mon": now.month, "day": day, "hour": h, "min": m, "sec": m} for h, m in ((0, 0), (23, 59))]
        return cam._call("Search", {"Search": {"channel": 0, "onlyStatus": 0, "streamType": "main", "StartTime": ends[0],
                                               "EndTime": ends[1]}})["value"].get("SearchResult", {})
    days = [k + 1 for s in search(now.day).get("Status", []) for k, on in enumerate(s["table"]) if on == "1"]
    files = search(days[-1]).get("File", []) if days else []
    missed = 0
    for n, f in enumerate(files, 1):
        path = config.DATA / "gearcam" / "card" / f["name"].replace("/", "_")
        if not (path.exists() and path.stat().st_size == int(f["size"])):
            try:
                path = fetch(cam, f["name"])
            except OSError as e:
                say(f"{n} of {len(files)}: {path.name} did not come: {cam.safe(e)}")
                missed += 1
                continue
            if path.stat().st_size != int(f["size"]):
                missed += 1
                say(f"{n} of {len(files)}: {path.name} came short: {path.stat().st_size} of {f['size']} bytes")
                continue
        say(f"{n} of {len(files)}: {path.name}, {int(f['size']) / 1e6:.0f} MB")
    say(f"{len(files) - missed} of {len(files)} films in {config.DATA / 'gearcam' / 'card'}")
    return bool(files) and not missed


def card_test(cam, secs=40):
    """Has the camera record to its card for `secs`, puts its settings back, and looks for the film. True when it is there."""
    if not any(d.get("mount") and d.get("format") for d in cam._call("GetHddInfo", {})["value"]["HddInfo"]):
        say("the card does NOT work: the camera has none it can use, so nothing was recorded to it")
        return False
    rec = cam._call("GetRecV20", {"channel": 0})["value"]["Rec"]
    table = rec["schedule"]["table"]
    keep = config.DATA / "cache" / "seccam-rec-before.json"
    records.write(keep, rec)                    # the way back, should this be cut off
    free = cam._call("GetHddInfo", {})["value"]["HddInfo"][0]["size"]
    began = datetime.now()
    say(f"recording to the card for {secs} s ({'all the time' if 'TIMING' in table else 'no setting for it here'})")
    try:
        cam._call("SetRecV20", {"Rec": {"enable": 1, "schedule": {"enable": 1, "channel": 0, "table": dict(table, TIMING="1" * 168)}}})
        time.sleep(secs)
    finally:
        cam._call("SetRecV20", {"Rec": {"enable": rec.get("enable", 1), "schedule": {
            "enable": rec["schedule"].get("enable", 1), "channel": 0, "table": table}}})
    back = cam._call("GetRecV20", {"channel": 0})["value"]["Rec"]["schedule"]["table"] == table
    say("the camera's own settings are back as they were" if back else f"its settings are NOT back: they are kept in {keep}")
    time.sleep(8)                               # to close its file

    def moment(d, h, m, s):
        return {"year": d.year, "mon": d.month, "day": d.day, "hour": h, "min": m, "sec": s}
    files = cam._call("Search", {"Search": {"channel": 0, "onlyStatus": 0, "streamType": "main", "StartTime": moment(began, 0, 0, 0),
                                            "EndTime": moment(began, 23, 59, 59)}})["value"].get("SearchResult", {}).get("File", [])
    now = cam._call("GetHddInfo", {})["value"]["HddInfo"][0]["size"]
    say(f"films listed for today: {len(files)}; free space {free} MB before, {now} MB after")
    for f in files:
        say(f"  {f.get('name')}  {int(f.get('size', 0)) / 1e6:.1f} MB")
    if not files:
        say("the card does NOT work: nothing was kept")
        return False
    try:
        path = fetch(cam, files[-1]["name"])
        got = streams(path)
        say(f"copied off it: {path}, picture {got['video']} s, sound {got['audio']} s")
        good = got["video"] > 0
    except OSError as e:
        say(f"it is listed but could not be copied: {cam.safe(e)}")
        good = False
    say("the card WORKS" if good else "the card keeps films, but this one could not be played")
    return good


def film(cam, out, secs, light=False, stream="main", laptop=True):
    """Films into `out` until `secs` are up or it is told to stop. {"files", "started", "stopped", "stream", "log"}."""
    state = {"stop": False}

    def told(number, frame):
        state["stop"] = True
    before = [(s, signal.signal(s, told)) for s in (signal.SIGTERM, signal.SIGINT)]
    if light:
        cam.set_lights(spotlight=True)
    player = shutil.which("pw-record") if laptop else None
    heard = subprocess.Popen([player, "-P", "{ stream.capture.sink = true }", str(out / "laptop.wav")], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL) if player else None
    kept = {"files": [], "started": time.time(), "stream": stream, "log": ""}
    if laptop:
        kept["laptop"] = {"file": "laptop.wav", "started": time.time()} if heard else None
        say("the laptop's own sound is kept too" if heard else "NOT keeping the laptop's own sound: pw-record is not installed")
    end = kept["started"] + secs
    try:
        while not state["stop"] and end - time.time() > 1:
            n = len(kept["files"]) + 1
            path = out / ("original.mkv" if n == 1 else f"original-{n}.mkv")
            run = subprocess.Popen(ffmpeg("-loglevel", "error", "-y", *source(cam, stream), "-t", f"{end - time.time():.0f}", *COPIED,
                                          "-flush_packets", "1", str(path)), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            kept["files"].append({"file": path.name, "asked": time.time()})
            size, grew, told_at, looked = 0, time.time(), time.time(), time.time()
            while run.poll() is None and not state["stop"]:
                time.sleep(1)
                now = path.stat().st_size if path.exists() else 0
                if now > size:
                    size, grew = now, time.time()
                if time.time() - grew > STALL_S:
                    say("nothing has come from the camera for 20 s: starting again in a new file")
                    break
                if light and time.time() - looked >= 5:
                    looked = time.time()
                    try:
                        if not cam.lights()["spotlight"]:
                            cam.set_lights(spotlight=True)
                            say("the light had gone off: put back on")
                    except (OSError, RuntimeError) as e:        # a slow answer never ends the film
                        say(f"the light could not be checked: {cam.safe(e)}")
                if time.time() - told_at >= 30:
                    told_at = time.time()
                    say(f"filming: {told_at - kept['started']:.0f} s, {size / 1e6:.1f} MB")
            if run.poll() is None:
                run.send_signal(signal.SIGINT)                  # ffmpeg closes its file properly
            try:
                run.wait(timeout=10)
            except subprocess.TimeoutExpired:
                run.kill()
            kept["log"] = cam.safe((run.stderr.read() or "")[-1000:])
            if not size:
                kept["files"].pop()
                time.sleep(5)
    finally:
        kept["stopped"] = time.time()
        if heard:
            heard.send_signal(signal.SIGINT)
            heard.wait(timeout=10)
        for s, was in before:
            signal.signal(s, was)
    return kept


def streams(path):
    """{"video": seconds, "audio": seconds} really in a file, by its last packets."""
    out = {}
    for kind in ("v", "a"):
        got = subprocess.run(["ffprobe", "-v", "error", "-select_streams", kind, "-show_entries", "packet=pts_time", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True).stdout.replace(",", " ").split()
        times = [float(t) for t in got if t != "N/A"]
        out["video" if kind == "v" else "audio"] = round(times[-1] - times[0], 1) if times else 0
    return out


def record(args):
    out = config.DATA / "gearcam" / args.name
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} already has a film: give another name")
    with reolink.open_camera() as cam:
        stream, got = choose(cam, args.stream)
        if got["sound"] is None and not args.silent:
            raise SystemExit("the picture comes with NO SOUND, so nothing was filmed: turn on Record Audio in the Reolink app, or --silent")
        out.mkdir(parents=True, exist_ok=True)
        say(f"filming to {out}, the {'full' if stream == 'main' else 'small'} picture, " + ("with sound" if got["sound"] is not None else "WITHOUT sound"))
        light = args.light and not reolink.LOCK.exists()
        if not light and not reolink.LOCK.exists():
            cam.set_lights(spotlight=False, ir="Auto")      # night vision: less washed out than the spotlight (the owner, 28 December 2026)
        if reolink.LOCK.exists():
            say("its light and night vision stay OFF: locked for imaging (./ty seccam lights unlock)")
        kept = film(cam, out, args.minutes * 60, light=light, stream=stream, laptop=not config.DEMO)
        if light:
            cam.set_lights(spotlight=False)
    for f in kept["files"]:
        f.update(streams(out / f["file"]))
    records.write(out / "film.json", kept)
    for f in kept["files"]:
        say(f"{out / f['file']}: picture {f['video']} s, sound {f['audio']} s")
    good = kept["files"] and all(f["audio"] or args.silent for f in kept["files"])
    say("kept" if good else "NOT a good film: see above")
    return 0 if good else 1


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("focus").add_argument("place", type=int, nargs="?", default=30)
    for name in ("status", "look", "restart"):
        sub.add_parser(name)
    sub.add_parser("card").add_argument("--test", action="store_true", help="record to it for 40 s and look for the film")
    sub.choices["card"].add_argument("--format", action="store_true", help="ERASE it, on the owner's word only; then --test")
    sub.choices["card"].add_argument("--fetch", action="store_true", help="copy the newest day's films off it, to gearcam/card/")
    sub.add_parser("point").add_argument("where", help="a framing's name, or enough of it")
    sub.add_parser("lights").add_argument("to", choices=("on", "off", "night", "lock", "unlock"))
    r = sub.add_parser("record")
    r.add_argument("name")
    r.add_argument("--minutes", type=float, default=120)
    r.add_argument("--stream", choices=("auto", "main", "sub"), default="auto")
    r.add_argument("--light", action="store_true", help="the spotlight, held on; without it, night vision")
    r.add_argument("--silent", action="store_true", help="film even when no sound arrives")
    args = p.parse_args(argv)
    if args.cmd == "record":
        return record(args)
    if args.cmd == "focus":
        with reolink.open_camera() as cam:
            cam.focus_at(args.place)
            time.sleep(4)
            say(json.dumps(cam.zoom_focus()))
        return 0
    if args.cmd == "restart":
        return 0 if restart() else 1
    if args.cmd == "lights" and args.to == "unlock":
        reolink.LOCK.unlink(missing_ok=True)
    if args.cmd == "lights" and args.to == "lock":
        reolink.LOCK.write_text("the telescope is imaging: no spotlight or infrared.\n")
    with reolink.open_camera() as cam:
        if args.cmd == "look":
            say(str(picture(cam)))
        elif args.cmd == "card" and args.fetch:
            return 0 if fetch_day(cam) else 1
        elif args.cmd == "card" and (args.test or args.format):
            if args.format and not card_format(cam):
                return 1
            return 0 if card_test(cam) else 1
        elif args.cmd == "card":
            say("\n".join(card(cam)))
        elif args.cmd == "lights":
            now = cam.set_lights(spotlight=False, ir="Off") if args.to == "lock" else cam.lights() if args.to == "unlock" \
                else cam.set_lights(spotlight=False, ir="Auto") if args.to == "night" \
                else cam.set_lights(spotlight=args.to == "on")
            say(json.dumps(now))
        elif args.cmd == "point":
            views = [v for v in cam.presets() if args.where.lower() in v["name"].lower()]
            if len(views) != 1:
                raise SystemExit("its framings: " + ", ".join(v["name"] for v in cam.presets()))
            with reolink.Steering("seccam.py point"):
                cam.preset_goto(views[0]["id"])
                time.sleep(4)                   # to arrive and focus
            say(f"at \"{views[0]['name']}\": {picture(cam)}")
        else:
            info, lights = cam.info(), cam.lights()
            say(f"{info.get('model')}, firmware {info.get('firmVer')}")
            say(f"light {'on' if lights['spotlight'] else 'off'}, infrared {lights['ir']}" + (", locked off" if reolink.LOCK.exists() else ""))
            say("framings: " + ", ".join(v["name"] for v in cam.presets()))
            for stream, name in (("main", "full"), ("sub", "small")):
                got = tried(cam, stream)
                say(f"{name} picture: {got['frames']} pictures in {TRY_S} s{'' if got['whole'] else ', NOT whole'}; "
                    + (f"sound arrives, loudest {got['sound']} dB" if got["sound"] is not None else "NO SOUND"))
            say("\n".join(card(cam)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
