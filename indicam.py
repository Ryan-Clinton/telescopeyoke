#!/usr/bin/env python3
"""Can INDI's own driver keep the cooled camera all evening, in place of
keeper.py (docs/roadmap.md, "Handing work to established software")?

    ./indicam.py look             what the driver offers and says now; sets nothing
    ./indicam.py bench --dry-run  what the bench check would do, and how long
    ./indicam.py bench            cap on: cool by the driver's own ramp, hold it cold for hours of
                                  frames, open and close Ekos part way, warm up slowly
    ./indicam.py replug           afterwards, warm: the USB lead out and in, and what comes back

Needs the camera on INDI first, and no keeper:
    ./ty bg myfp2 --kind service -- ./myfp2.py serve --camera

Every frame's figures go in cache/indicam/ as they are taken; no frame is
kept. The focuser and the mount are never moved. The sensor is never sent
below altair.py's TEC_LOWEST, and is warmed slowly however the check ends.
"""
import argparse
import io
import signal
import sys
import time

import numpy as np

import activity
import config
import indi
import interface
import records
from altair import TEC_LOWEST
from camera import WHITE

PORT = 7625             # myfp2.py's server
SLOPE = 1.0             # °C a minute, altair.py's own pace
FASTEST = 2.5           # °C lost in a minute: the driver's ramp is not working
ON_TARGET = 0.5
STEP_C, STEP_S = 0.5, 30.0      # our own steps, where the driver's ramp does not hold
LATE_S = 15.0           # a frame this much over its exposure is late


def find(client):
    """The one cooled camera on the server."""
    found = [d for d in client.devices() if client.get(d, "CCD_TEMPERATURE")]
    if len(found) != 1:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"{len(found)} cooled cameras on INDI port {PORT}: "
                                "./ty bg myfp2 --kind service -- ./myfp2.py serve --camera, with no keeper running")
    return found[0]


def open_camera():
    try:
        client = indi.Indi("127.0.0.1", PORT)
    except OSError:
        raise interface.Refusal("CAMERA_NOT_CONNECTED", f"Nothing answers on INDI port {PORT}: "
                                "./ty bg myfp2 --kind service -- ./myfp2.py serve --camera") from None
    for name in client.devices():
        if name != "MyFocuserPro2":
            client.connect(name)        # its cooler and controls appear only once connected
    client.pump(2)
    return client, find(client)


def temperature(client, cam):
    client.pump(0.2)
    return float(client.get(cam, "CCD_TEMPERATURE", "CCD_TEMPERATURE_VALUE"))


def aim(client, cam, degrees):
    if degrees < TEC_LOWEST:
        raise interface.Refusal("INVALID_REQUEST", f"{degrees:g} °C is below {TEC_LOWEST:g} °C, the coldest this "
                                "sensor is set to")
    client.set(cam, "CCD_TEMPERATURE", CCD_TEMPERATURE_VALUE=degrees)


def go(client, cam, target, say, note, limit_s=3600, clock=time.monotonic, wait=5.0):
    """The sensor to `target` by the driver's ramp, or by our own steps once
    that is seen to fall too fast. True when it got there by the ramp."""
    began, native = clock(), True
    seen = [(began, temperature(client, cam))]
    aim(client, cam, target)
    level, stepped, said = None, began, began
    while clock() - began < limit_s:
        client.pump(wait)
        now = temperature(client, cam)
        seen.append((clock(), now))
        note(now)
        if clock() - said >= 60:
            said = clock()
            say(f"  {now:.1f} °C, going to {target:g}")
        if abs(now - target) <= ON_TARGET:
            return native
        minute = [t for at, t in seen if at >= seen[-1][0] - 60]
        if native and max(minute) - now > FASTEST:
            native, level = False, max(now, target)
            # Off, or the two fight: the driver's ramp goes on asking for a
            # degree below the reading, and the sensor sat at -0.9 °C on its
            # way to -5 (19 December 2026).
            client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=0, RAMP_THRESHOLD=0.2)
            aim(client, cam, level)
            say(f"  the driver's ramp is not holding ({max(minute) - now:.1f} °C in a minute): stepped from here")
        if not native and clock() - stepped >= STEP_S and level > target:
            stepped = clock()
            level = max(target, level - STEP_C)
            aim(client, cam, level)
    raise interface.Refusal("CAMERA_NOT_CONNECTED", f"the sensor was at {seen[-1][1]:.1f} °C, not {target:g}, "
                            f"after {limit_s / 60:.0f} min")


def gaps(header, seconds, gain, offset):
    """What a frame's header lacks, or has wrong, of what altair.py writes."""
    out = []
    for name, value in (("EXPTIME", seconds), ("GAIN", gain), ("OFFSET", offset), ("CCD-TEMP", None),
                        ("DATE-OBS", None)):
        if header.get(name) is None:
            out.append(f"no {name}")
        elif value is not None and abs(float(header[name]) - value) > 0.01 * max(value, 1):
            out.append(f"{name} says {header[name]}, not {value:g}")
    return out


def judge(rows, seconds, gain, offset):
    """What the frames show: counts and the widest figures."""
    got = [r for r in rows if "error" not in r]
    late = [r["took_s"] - seconds for r in got]
    return {"asked": len(rows), "arrived": len(got), "late": sum(1 for x in late if x > LATE_S),
            "overhead_s": [round(min(late), 2), round(float(np.median(late)), 2), round(max(late), 2)] if got else None,
            "sensor_c": [min(r["sensor_c"] for r in got), max(r["sensor_c"] for r in got)] if got else None,
            "level_adu": [min(r["level"] for r in got), max(r["level"] for r in got)] if got else None,
            "header_gaps": sorted({g for r in got for g in gaps(r["header"], seconds, gain, offset)})}


def frame(client, cam, seconds):
    from astropy.io import fits
    began = time.monotonic()
    try:
        _, raw = client.expose(cam, seconds, timeout=seconds + 60, attempts=1)
    except indi.IndiError as problem:
        return {"at": time.time(), "error": str(problem)}
    took = time.monotonic() - began
    with fits.open(io.BytesIO(raw)) as hdul:
        data, header = hdul[0].data, dict(hdul[0].header)
    header = {k: v for k, v in header.items() if isinstance(v, (str, int, float, bool))}
    return {"at": time.time(), "took_s": round(took, 2), "sensor_c": temperature(client, cam),
            "shape": list(data.shape), "level": round(float(np.median(data[::8, ::8])), 1), "header": header}


def controls(client, cam, gain, offset):
    """Gain, black level and raw frames, as a run sets them."""
    if client.get(cam, "CCD_AUTO_EXPOSURE"):
        client.set(cam, "CCD_AUTO_EXPOSURE", TC_AUTO_EXPOSURE_OFF="On")     # the driver starts with it on
    if "Gain" in (client.get(cam, "CCD_CONTROLS") or {}):
        client.set(cam, "CCD_CONTROLS", Gain=gain)
    else:
        client.set(cam, "CCD_GAIN", GAIN=gain)
    if client.get(cam, "CCD_OFFSET"):
        client.set(cam, "CCD_OFFSET", OFFSET=offset)
    formats = client.get(cam, "CCD_CAPTURE_FORMAT") or {}
    raw = next((f for f in formats if "RAW" in f.upper() or "MONO_16" in f.upper()), None)
    if raw:
        client.set(cam, "CCD_CAPTURE_FORMAT", **{raw: "On"})
    client.set(cam, "UPLOAD_MODE", UPLOAD_CLIENT="On")


def ekos_visit(client, cam, say):
    """Ekos opened on the camera and closed again, with no focus run: is it
    still connected and cold for us?"""
    import ekos
    before, began, problem = temperature(client, cam), time.monotonic(), None
    try:
        ekos.start()
    except (Exception, SystemExit) as error:      # noqa: BLE001 - reported; the check goes on
        problem = str(error)
    up = round(time.monotonic() - began)
    client.pump(5)
    ramp = dict(client.get(cam, "CCD_TEMP_RAMP") or {})
    try:
        ekos.stop()
    except (Exception, SystemExit) as error:      # noqa: BLE001
        problem = f"{problem or ''} {error}".strip()
    client.pump(15)
    out = {"ekos_up_s": up, "problem": problem, "sensor_c": [before, temperature(client, cam)],
           "ramp_with_ekos": ramp, "connected_after": client.get(cam, "CONNECTION", "CONNECT") == "On",
           "cooler_after": dict(client.get(cam, "CCD_COOLER") or {})}
    say(f"Ekos opened and closed: {out}")
    return out


def warm(client, cam, start, say, ramped=False, clock=time.monotonic):
    """Back to where it started, slowly, then the cooler off: by the driver's
    ramp only where the cooling showed it holds, else by our own steps."""
    if client.get(cam, "CONNECTION", "CONNECT") != "On":
        say("the camera is not connected: nothing to warm")
        return None
    now = level = temperature(client, cam)
    began, track = clock(), []
    if now < start - 1:
        if ramped:
            aim(client, cam, start)
        while level < start - 1 and clock() - began < 2700:
            if not ramped:
                aim(client, cam, max(TEC_LOWEST, min(start, now + SLOPE * (clock() - began) / 60 + STEP_C)))
            client.pump(10)
            level = temperature(client, cam)
            track.append((round(clock() - began), level))
    client.set(cam, "CCD_COOLER", COOLER_OFF="On")
    minutes = (clock() - began) / 60
    say(f"warmed from {now:.1f} to {level:.1f} °C in {minutes:.0f} min, cooler off")
    return {"from_c": now, "to_c": level, "minutes": round(minutes, 1), "track": track[::6]}


def clocked(line, form="%H:%M"):
    print(f"{time.strftime(form)} {line}", flush=True)


def bench(args):
    import keeper
    if keeper.running():
        raise interface.Refusal("CAMERA_NOT_CONNECTED", "the camera keeper has the camera: ./keeper.py stop first")
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(143))     # so it is still warmed slowly
    path = config.DATA / "cache" / "indicam" / f"{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    client, cam = open_camera()
    say = clocked
    kept = {"camera": cam, "exposure_s": args.exposure, "gain": args.gain, "offset": args.offset,
            "target_c": args.target, "frames": [], "cooling": []}

    def keep():
        records.write(path, kept, stamp=True)

    def cool(job, words):
        client.set(cam, "CCD_TEMP_RAMP", RAMP_SLOPE=SLOPE, RAMP_THRESHOLD=0.2)
        job.expect(3600, words)
        began = time.monotonic()
        held = go(client, cam, args.target, say,
                  lambda t: kept["cooling"].append((round(time.monotonic() - began), t)))
        say(f"at {args.target:g} °C after {(time.monotonic() - began) / 60:.0f} min, "
            f"{'by the driver ramp' if held else 'by our own steps'}")
        return held

    with activity.job("indicam bench", steps=["cooling", "frames and Ekos", "warming"]) as job:
        start = kept["start_c"] = temperature(client, cam)
        try:
            controls(client, cam, args.gain, args.offset)
            first = frame(client, cam, 1.0)
            if "error" in first:
                raise interface.Refusal("CAMERA_NOT_CONNECTED", f"no first frame: {first['error']}")
            say(f"{cam}: {first['shape']}, level {first['level']}, sensor {start:.1f} °C")
            if first["level"] > 0.2 * WHITE:
                raise interface.Refusal("INVALID_REQUEST", "that frame is bright: this needs the cap on")
            kept["ramp_held"] = cool(job, f"cooling to {args.target:g} °C at {SLOPE:g} °C a minute")
            keep()
            total = round(args.hold * 60 / args.exposure)
            for n in range(1, total + 1):
                job.expect(args.exposure + 90, f"frame {n} of {total}")
                row = frame(client, cam, args.exposure)
                kept["frames"].append(row)
                keep()
                said = f"frame {n} of {total}: " + (row.get("error") or f"{row['took_s']} s, sensor "
                                                    f"{row['sensor_c']:.1f} °C, level {row['level']}")
                say(said)
                job.reading(said)
                if n >= 3 and all("error" in r for r in kept["frames"][-3:]):
                    say("three frames running did not arrive: the hold ends here")
                    break
                if n == max(1, total // 2):
                    job.expect(400, "Ekos opened and closed on the camera")
                    kept["ekos"] = ekos_visit(client, cam, say)
                    keep()
                    if not kept["ekos"]["connected_after"]:
                        say("closing Ekos disconnected the camera: connected and cooled again from here")
                        client.connect(cam)
                        controls(client, cam, args.gain, args.offset)
                        cool(job, "cooling again after Ekos")
            kept["summary"] = judge(kept["frames"], args.exposure, args.gain, args.offset)
            say(f"frames: {kept['summary']}")
        finally:
            try:
                job.expect(2800, "warming slowly")
                kept["warming"] = warm(client, cam, start, say, ramped=kept.get("ramp_held", False))
            finally:
                kept["driver_said"] = client.messages[-40:]
                keep()
                client.close()
    say(f"kept in {path}")


def replug(args):
    client, cam = open_camera()

    def say(line):
        clocked(line, "%H:%M:%S")
    say(f"before: {frame(client, cam, 1.0).get('took_s')} s a 1 s frame. Pull the camera's USB lead out, count to "
        "ten, put it back.")
    end, lost = time.monotonic() + args.wait * 60, False
    while time.monotonic() < end:
        try:
            row = (frame(client, cam, 1.0) if client.get(cam, "CONNECTION", "CONNECT") == "On"
                   else {"error": "disconnected"})
        except (OSError, indi.IndiError) as problem:
            row = {"error": str(problem)}
        if "error" in row and not lost:
            lost = True
            say(f"lost: {row['error']}")
        elif lost and "error" not in row:
            say("back by itself")
            return
        time.sleep(2)
    say("it did not come back by itself" if lost else "the lead was never seen to go")
    client.close()


def look():
    client, cam = open_camera()
    for (device, name), prop in sorted(client.props.items()):
        if device == cam:
            print(f"{name} ({prop['state']}): " + ", ".join(f"{k}={v}" for k, v in prop["items"].items()))
    client.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=("look", "bench", "replug"))
    ap.add_argument("--hold", type=float, default=120, help="minutes of frames, cold (default 120)")
    ap.add_argument("--exposure", type=float, default=60)
    ap.add_argument("--gain", type=int, default=800)
    ap.add_argument("--offset", type=int, default=50)
    ap.add_argument("--target", type=float, default=TEC_LOWEST)
    ap.add_argument("--wait", type=float, default=5, help="replug: minutes to wait for the lead")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.target < TEC_LOWEST:
        ap.error(f"never below {TEC_LOWEST:g} °C")
    if args.dry_run:
        print(f"Cap on. Cool to {args.target:g} °C at {SLOPE:g} °C a minute, {args.hold:g} min of {args.exposure:g} s "
              f"frames at gain {args.gain}, offset {args.offset}, Ekos opened and closed half way, then a slow "
              f"warm-up: about {(args.hold + 60) / 60:.1f} h. Nothing moves; no frame is kept.")
    elif args.command == "look":
        look()
    elif args.command == "bench":
        bench(args)
    else:
        replug(args)


if __name__ == "__main__":
    main()
