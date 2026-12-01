#!/usr/bin/env python3
"""Find the camera settings that suit this setup, by trying them.

    ./camera_test.py --capabilities     what the camera and its driver offer
    ./camera_test.py --throughput       time every way of getting frames off the camera
    ./camera_test.py --gain-sweep       try a range of gains on tonight's sky
    ./camera_test.py --gain-sweep --gains 300 900 1500 2500 --exposure 2
    ./camera_test.py --offset-sweep     cap on: where the background sits at each black level and gain
    ./camera_test.py --cooler 0         cap on: the cooler ramped to 0 °C, held, a dark either side, warmed
    ./camera_test.py --timing           does a frame take as long as the exposure asked for?
    ./camera_test.py --trail            how long is the shutter really open? From a star's trail
    ./camera_test.py --cooldown --note "3 m lead, port 2-4"   cap on, outside: do the stripes grow as it cools?
    ./camera_test.py --probe            cap on, while it loses frames: everything about that state (camera_probe.py)
    ./camera_test.py --timed-light      cap off, facing the laptop's screen in a dark room: how long the sensor
                                        really gathers light at each speed, from timed flashes (--light NAME: a Hue light)
    ./camera_test.py --order            cap on: whether the order speed and exposure are set in decides the timing state
    ./camera_test.py --scan             the same light: where each exposure really starts and ends, a flash moved through it
    ./camera_test.py --timed-light --repeat 3 --between replug   again after the camera is closed, or dropped from USB
    ./camera_test.py --power-cycle      the camera jammed: cut its power at the hub's port and give it back,
                                        as the hub's button does (usbpower.py); --off SECONDS without power

With [camera] backend = "altair" the camera is read through Altair's own
library: --capabilities then shows the model, versions and how it is
connected, and --throughput times each readout speed and measures its grain.

Through INDI, --throughput takes a few frames in each mode the driver offers (readout
speeds, smaller resolutions, binning, back-to-back "fast" exposures, native
transfer) and reports how long a frame takes in each and what share of the
time the shutter is open. It puts the camera back as it found it. Nothing
here moves the mount; the cap can be on.

--gain-sweep takes a frame of the sky at each gain and reports the sky level
and grain, how many pixels are burnt out, how many stars it can find and how
strongly they stand out. High gain lowers the camera's own noise but burns
out bright stars sooner; the best setting finds the most stars without
burning many pixels. The gain numbers are this camera's own and do not match
other makes'.

--timing asks for exposures from 0.1 s to 15 s and times how long each frame
takes to arrive. A frame cannot arrive before its shutter has closed, so if
each second asked for adds less than a second to the frame, the camera is
exposing for less than it was asked. The cap can be on.

--trail measures the exposure itself, which timing cannot. It stops the
mount following the sky for one frame, so every star draws a line whose
length is the sky's rate times the time the shutter was open, and starts it
following again. It needs stars, and the mount tracking a field well away
from the pole.
"""
import argparse
import json
import math
from pathlib import Path
import subprocess
import time
from xml.sax.saxutils import quoteattr

import numpy as np

import activity
import config
import interface
import records
import stacking
from camera import BACKEND, WHITE, Camera, luminance

SDK = BACKEND == "altair"   # frames come through Altair's library, not INDI

GAINS = (300, 600, 900, 1200, 1500, 1800)
ASKED = (0.1, 0.5, 1.0, 2.0, 5.0, 10.0, 15.0)     # seconds, for --timing
# What --timing and --trail found, for `ty characterise` and for whoever fixes it.
from camera import TIMING_FILE
SIDEREAL = 15.041       # arcseconds of sky a second, at the celestial equator


def measure(mosaic):
    lum = luminance(mosaic)
    stars = stacking.find_stars(lum)
    q = stacking.quality(lum, stars)
    q["burnt"] = float((mosaic >= WHITE - 1).mean())
    # How far the typical star stands above the sky's grain.
    q["signal"] = float(np.median(stars[:, 2]) / q["noise"]) if len(stars) else 0.0
    return q


def recommend(results):
    """The gain that finds the most stars while burning out under 0.02% of
    pixels; None if no gain found any."""
    usable = [(q["stars"], gain) for gain, q in results if q["burnt"] < 0.0002 and q["stars"]]
    return max(usable)[1] if usable else None


def capabilities(cam):
    """What the driver offers, read from its own description of itself."""
    c, name = cam.client, cam.name
    out = {"camera": name, "controls": {}, "resolutions": [], "options": {}}
    controls = c.get(name, "CCD_CONTROLS") or {}
    for element, value in controls.items():
        out["controls"][element] = {"value": float(value), "range": c.limits(name, "CCD_CONTROLS", element)}
    for mode, state in (c.get(name, "CCD_RESOLUTION") or {}).items():
        out["resolutions"].append({"mode": mode, "current": state == "On"})
    out["binning"] = {"value": (c.get(name, "CCD_BINNING") or {}).get("HOR_BIN"),
                      "range": c.limits(name, "CCD_BINNING", "HOR_BIN")}
    for prop in ("CCD_BINNING_MODE", "CCD_CAPTURE_FORMAT", "CCD_TRANSFER_FORMAT", "CCD_FAST_TOGGLE",
                 "CCD_COMPRESSION", "CCD_VIDEO_STREAM"):
        items = c.get(name, prop)
        if items:
            out["options"][prop] = {"choices": list(items),
                                    "current": next((k for k, v in items.items() if v == "On"), None)}
    return out


def show_capabilities(found):
    print(f"Camera: {found['camera']}\n\nResolution modes:")
    for r in found["resolutions"]:
        print(f"  {r['mode']}{'   current' if r['current'] else ''}")
    low, high = found["binning"]["range"] or ("?", "?")
    print(f"\nBinning: {found['binning']['value']} (range {low:g}-{high:g})\n\nControls:")
    for element, c in found["controls"].items():
        span = f"{c['range'][0]:g}-{c['range'][1]:g}" if c["range"] else "range not given"
        print(f"  {element:<11} {c['value']:g}   ({span})")
    print("\nOptions:")
    for prop, o in found["options"].items():
        print(f"  {prop:<20} {o['current']}   of {', '.join(o['choices'])}")


def duty(exposure, cycle):
    """Share of the time the shutter is open, as a percentage."""
    return round(100 * exposure / cycle) if cycle else 0


def timed(cam, exposure, frames):
    """Seconds per frame over a few ordinary exposures, and what came back."""
    cam.frame(exposure)   # the first frame after a change of settings is often slow
    began = time.monotonic()
    for _ in range(frames):
        mosaic, header = cam.frame(exposure)
    cycle = (time.monotonic() - began) / frames
    # The four positions of the colour pattern: if they differ, the frame is
    # still a colour mosaic; if binning merged them, they come out the same.
    cells = [float(mosaic[i::2, j::2].mean()) for i in (0, 1) for j in (0, 1)]
    return {"cycle_s": round(cycle, 2), "duty_percent": duty(exposure, cycle),
            "size": f"{mosaic.shape[1]} x {mosaic.shape[0]}", "megabytes": round(mosaic.nbytes / 1e6, 1),
            "bayer": header.get("BAYERPAT"), "pattern_means": [round(v) for v in cells]}


def timed_fast(cam, exposure, frames):
    """Back-to-back exposures sequenced by the driver itself."""
    c, name = cam.client, cam.name
    c._send(f"<enableBLOB device={quoteattr(name)}>Also</enableBLOB>")
    c.set(name, "CCD_FAST_COUNT", FRAMES=frames)
    c.set(name, "CCD_FAST_TOGGLE", INDI_ENABLED="On")
    try:
        c.blobs.clear()
        began = time.monotonic()
        c.set(name, "CCD_EXPOSURE", CCD_EXPOSURE_VALUE=exposure)
        c.wait(lambda: len(c.blobs) >= frames, frames * (12 + 6 * exposure), f"{frames} fast frames")
        cycle = (time.monotonic() - began) / frames
    finally:
        c.set(name, "CCD_FAST_TOGGLE", INDI_DISABLED="On")
        c.set(name, "CCD_FAST_COUNT", FRAMES=1)
    return {"cycle_s": round(cycle, 2), "duty_percent": duty(exposure, cycle)}


def timed_native(cam, exposure, frames):
    """Frames sent as the camera gives them, not wrapped as FITS by the driver."""
    c, name = cam.client, cam.name
    c.set(name, "CCD_TRANSFER_FORMAT", FORMAT_NATIVE="On")
    try:
        c.expose(name, exposure, timeout=12 + 6 * exposure)
        began = time.monotonic()
        for _ in range(frames):
            fmt, data = c.expose(name, exposure, timeout=12 + 6 * exposure)
        cycle = (time.monotonic() - began) / frames
    finally:
        # After a time-out the exposure is still running, and the driver
        # ignores a change of format until it is stopped.
        c.set(name, "CCD_ABORT_EXPOSURE", ABORT="On")
        c.pump(1)
        c.set(name, "CCD_TRANSFER_FORMAT", FORMAT_FITS="On")
    return {"cycle_s": round(cycle, 2), "duty_percent": duty(exposure, cycle),
            "format": fmt, "megabytes": round(len(data) / 1e6, 1)}


def throughput(exposure, frames, gain):
    """Time each way of getting frames off the camera. Returns a list of
    {"mode", ...measurements} or {"mode", "failed"}; the camera is put back
    as it was after each."""
    results = []

    def trial(mode, change, restore, measure=timed):
        """Open the camera afresh, apply a setting, measure, put it back."""
        try:
            with Camera(gain=gain) as cam:
                change(cam)
                try:
                    result = measure(cam, exposure, frames)
                finally:
                    restore(cam)
            results.append({"mode": mode, **result})
        except (Exception, SystemExit) as problem:
            results.append({"mode": mode, "failed": str(problem) or type(problem).__name__})
        row = results[-1]
        print(f"{mode:<34} " + (f"failed: {row['failed']}" if "failed" in row else
              f"{row['cycle_s']:>6.2f} s  {row['duty_percent']:>3}%  "
              f"{row.get('size', ''):<12} {row.get('bayer') or ''} {row.get('pattern_means', '')}"),
              flush=True)

    nothing = lambda cam: None
    with Camera(gain=gain) as cam:
        found = capabilities(cam)
    speed = found["controls"].get("Speed")
    full = next((r["mode"] for r in found["resolutions"] if r["current"]), None)
    print(f"{frames} frames of {exposure:g} s in each mode\n"
          f"{'mode':<34} {'cycle':>8} {'open':>4}  {'frame':<12} colour pattern")
    trial("as it is now", nothing, nothing)
    if speed and speed["range"]:
        was = speed["value"]
        for level in range(int(speed["range"][0]), int(speed["range"][1]) + 1):
            if level != was:
                trial(f"readout speed {level}",
                      lambda cam, level=level: cam.client.set(cam.name, "CCD_CONTROLS", Speed=level),
                      lambda cam: cam.client.set(cam.name, "CCD_CONTROLS", Speed=was))
    for r in found["resolutions"]:
        if not r["current"]:
            trial(f"resolution {r['mode']}",
                  lambda cam, mode=r["mode"]: cam.client.set(cam.name, "CCD_RESOLUTION", **{mode: "On"}),
                  lambda cam: cam.client.set(cam.name, "CCD_RESOLUTION", **{full: "On"}))
    for how in (found["options"].get("CCD_BINNING_MODE") or {}).get("choices", []):
        def bin2(cam, how=how):
            cam.client.set(cam.name, "CCD_BINNING_MODE", **{how: "On"})
            cam.client.set(cam.name, "CCD_BINNING", HOR_BIN=2, VER_BIN=2)
        trial(f"binned 2x2 ({how})", bin2,
              lambda cam: cam.client.set(cam.name, "CCD_BINNING", HOR_BIN=1, VER_BIN=1))
    if "CCD_FAST_TOGGLE" in found["options"]:
        trial("fast exposure (driver sequences)", nothing, nothing, timed_fast)
    if "FORMAT_NATIVE" in (found["options"].get("CCD_TRANSFER_FORMAT") or {}).get("choices", []):
        trial("native transfer (no FITS)", nothing, nothing, timed_native)
    return results


def timing_fit(rows):
    """What a run of {"asked_s", "cycle_s"} shows: the fixed time a frame
    costs (`overhead_s`) and what each second asked for adds
    (`seconds_per_second_asked`). That should be 1. Under 1, frames are
    arriving sooner than their exposures could have ended."""
    asked, cycle = np.array([r["asked_s"] for r in rows]), np.array([r["cycle_s"] for r in rows])
    per_second, overhead = np.polyfit(asked, cycle, 1)
    short = bool(per_second < 0.9)
    return {"seconds_per_second_asked": round(float(per_second), 3), "overhead_s": round(float(overhead), 2),
            "exposes_short": short,
            "verdict": (f"Each second asked for adds {per_second:.2f} s to a frame, and a frame cannot arrive "
                        f"before its shutter closes: the camera is exposing for about {per_second:.0%} of the "
                        "time asked, or less. Integration times are overstated by that much. --trail measures "
                        "the exposure itself." if short else
                        f"Each second asked for adds {per_second:.2f} s to a frame, as it should. That does "
                        "not prove the shutter is open that long; --trail measures the exposure itself.")}


def timing(gain, asked=ASKED, frames=3):
    """Time frames at each exposure asked for. Returns timing_fit()'s account
    with the rows, and keeps it."""
    rows = []
    print(f"{'asked':>7} {'frame took':>11} {'more than asked':>16}")
    with Camera(gain=gain) as cam:
        cam.shutter = 1.0            # time what the camera does with exactly what it is asked
        for seconds in asked:
            cam.frame(seconds)       # the first frame after a change is often slow
            began = time.monotonic()
            for _ in range(frames):
                cam.frame(seconds)
            cycle = (time.monotonic() - began) / frames
            rows.append({"asked_s": seconds, "cycle_s": round(cycle, 3)})
            print(f"{seconds:>6g}s {cycle:>10.2f}s {cycle - seconds:>+15.2f}s", flush=True)
    found = dict(timing_fit(rows), rows=rows, saved=time.time())
    print("\n" + found["verdict"])
    remember("timing", found)
    return found


def remember(key, found):
    kept = {}
    if TIMING_FILE.exists():
        try:
            kept = json.loads(TIMING_FILE.read_text(encoding="utf-8"))
        except ValueError:
            pass
    kept[key] = found
    TIMING_FILE.parent.mkdir(parents=True, exist_ok=True)
    records.write(TIMING_FILE, kept)


def trail_length(lum, most=12):
    """(length in pixels, how many trails) of the lines the brightest stars
    drew in a frame taken with the mount not following the sky. A line of
    length L spreads its light along itself with variance L²/12, on top of
    the star's own width, which is read from the line's breadth."""
    from scipy import ndimage
    work = ndimage.gaussian_filter(lum.astype(np.float32), 1.0)
    work -= ndimage.median_filter(work[::4, ::4], 25).repeat(4, axis=0).repeat(4, axis=1)[:work.shape[0], :work.shape[1]]
    noise = 1.4826 * float(np.median(np.abs(work[::4, ::4] - np.median(work[::4, ::4])))) + 1e-6
    mask = work > 6 * noise
    labels, count = ndimage.label(mask)
    if not count:
        return None, 0
    index = np.arange(1, count + 1)
    value = np.where(mask, work, 0)
    flux = ndimage.sum_labels(value, labels, index)
    area = ndimage.sum_labels(mask, labels, index)
    yy, xx = np.indices(lum.shape, dtype=np.float32)
    lengths, boxes, looked_at = [], ndimage.find_objects(labels), 0
    for label in index[np.argsort(-flux)][:3 * most]:
        if area[label - 1] < 12:
            continue
        rows, cols = boxes[label - 1]
        if rows.start == 0 or cols.start == 0 or rows.stop == lum.shape[0] or cols.stop == lum.shape[1]:
            continue     # cut off by the edge of the frame
        looked_at += 1
        weight = np.where(labels[rows, cols] == label, value[rows, cols], 0).astype(np.float64)
        total = weight.sum()
        x, y = (weight * xx[rows, cols]).sum() / total, (weight * yy[rows, cols]).sum() / total
        dx, dy = xx[rows, cols] - x, yy[rows, cols] - y
        a, b, c = (weight * dx * dx).sum() / total, (weight * dy * dy).sum() / total, (weight * dx * dy).sum() / total
        half = math.hypot((a - b) / 2, c)
        along, across = (a + b) / 2 + half, max((a + b) / 2 - half, 0.0)
        if along > 4 * max(across, 0.25):       # a line, not a blob
            lengths.append((math.sqrt(12 * (along - across)), 0.5 * math.atan2(2 * c, a - b)))
        if len(lengths) >= most:
            break
    if len(lengths) < 3:
        return None, len(lengths)
    # Every star trails the same way and as far. Two stars run together make
    # a line too, but in a direction and of a length of their own.
    turned = np.array([np.exp(2j * angle) for _, angle in lengths])
    usual = np.angle(np.median(turned.real) + 1j * np.median(turned.imag))
    along_it = [length for (length, _), t in zip(lengths, turned) if abs(np.angle(t / np.exp(1j * usual))) < math.radians(30)]
    # ...and in a frame taken with the mount stopped, most stars are lines.
    if len(along_it) < max(3, looked_at / 2):
        return None, len(along_it)
    middle = float(np.median(along_it))
    if float(np.median(np.abs(np.array(along_it) - middle))) > 0.15 * middle:
        return None, len(along_it)
    return middle, len(along_it)


def trail(asked, gain, corrected=False):
    """Stop the mount following the sky for one frame and measure the
    exposure from the stars' trails. The mount is set following again
    whatever happens."""
    import mount
    if config.DEMO:
        raise interface.Refusal("DEMO_UNSUPPORTED", "This needs real stars; the demo's sky does not turn.")
    equipment = config.hardware()
    per_pixel = config.scale(equipment, 2)      # the camera in use through its train
    scope = mount.Mount()
    dec = mount.wrap(scope.radec()[1]) + mount.load_pointing_error(scope.axes()[1] > 90)[1]
    if abs(dec) > 70:
        raise interface.Refusal("INVALID_REQUEST", f"The telescope is at Dec {dec:+.0f}°, where the sky barely "
                                "moves. Go to a field nearer the equator first.")
    rate = SIDEREAL * math.cos(math.radians(dec))
    with Camera(gain=gain) as cam:
        if not corrected:
            cam.shutter = 1.0         # measure the camera unhelped: camera.py corrects by what is found
        speed = getattr(cam, "speed", None)
        try:
            scope.tracking(False)
            time.sleep(2)             # let the motor stop
            began = time.monotonic()
            mosaic, _ = cam.frame(asked)
            took = time.monotonic() - began
        finally:
            scope.tracking(True)
    length, count = trail_length(luminance(mosaic))
    if length is None:
        raise interface.Refusal("NO_STARS", f"Only {count} star trails could be measured; it needs three. "
                                "Go to a field with a few bright stars, or ask for a longer --exposure.")
    actual = length * per_pixel / rate
    found = {"asked_s": asked, "open_s": round(actual, 2), "share_of_asked": round(actual / asked, 3),
             "frame_took_s": round(took, 2), "trails": count, "trail_pixels": round(length, 1),
             "dec_deg": round(dec, 1), "speed": speed, "saved": time.time()}
    print(f"Asked for {asked:g} s at Dec {dec:+.0f}°, where the sky moves {rate:.1f} arcseconds a second. "
          f"{count} stars drew lines {length:.0f} pixels long ({length * per_pixel:.0f} arcseconds): the "
          f"shutter was open {actual:.1f} s, {actual / asked:.0%} of what was asked. The mount is following "
          "the sky again.")
    if corrected:
        return found                  # a check of the correction; the measurement it rests on is kept
    if abs(actual / asked - 1) >= 0.05:
        print(f"From now on the camera is asked for {asked / actual:.2f} times the exposure wanted, so the "
              "shutter is open for the time wanted.")
    remember("trail", found)
    return found


def show_details(found):
    """What Altair's library says about the camera and how it is connected."""
    for label, key in (("Camera", "model"), ("Serial number", "serial"), ("SDK version", "sdk_version"),
                       ("Firmware", "firmware"), ("Hardware", "hardware"), ("FPGA", "fpga"),
                       ("Made", "production_date"), ("Revision", "revision"), ("Pixel size", "pixel_um"),
                       ("Fan", "fan"), ("Frame buffer", "frame_buffer"), ("Flags", "flags"),
                       ("Bit depth", "bit_depth"), ("Colour pattern", "bayer")):
        if found.get(key) is not None:
            print(f"{label + ':':<16}{found[key]}")
    print(f"{'Frame:':<16}{found['size'][0]} x {found['size'][1]}")
    print(f"{'Readout speed:':<16}{found['readout_speed']} (range 0-{found['max_readout_speed']})")
    print(f"{'USB:':<16}" + ("a USB 3 camera on a USB 2 port: frames will be slow"
                             if found["usb3_camera_on_usb2_port"] else "not held back by a USB 2 port"))
    names = {"low_power": "Low power", "low_power_above_ms": "Low power above",
             "no_packet_timeout_ms": "No-packet limit", "no_frame_timeout_ms": "No-frame limit"}
    for key, value in (found.get("watched") or {}).items():
        shown = "not reported" if value is None else ("on" if value else "off") if key == "low_power" \
            else "off" if value == 0 else f"{value} ms"
        print(f"{names[key] + ':':<16}{shown}")
    link = found.get("usb_link")
    if link:
        print(f"{'Link:':<16}port {link['port']} at {link['mbps']} Mb/s" + (" (USB 2)" if link["mbps"] < 5000 else ""))


def throughput_sdk(exposure, frames, gain):
    """Through Altair's library: time a frame at each readout speed, and
    measure the grain, so a faster level is only chosen if it costs nothing.
    Put the cap on for the grain figure to mean anything."""
    results = []
    with Camera(gain=gain) as cam:
        was, top = cam.handle.get_Speed(), cam.handle.MaxSpeed()
        print(f"{frames} frames of {exposure:g} s at each readout speed (now {was})\n"
              f"{'mode':<18} {'exposure':>8} {'frame':>8} {'overhead':>9} {'open':>5} {'grain':>7}")
        try:
            for level in range(top + 1):
                mode = f"readout speed {level}"
                try:
                    cam.handle.put_Speed(level)
                    row = timed(cam, exposure, frames)
                    mosaic, _ = cam.frame(exposure)
                    # Grain from the difference of neighbouring same-colour
                    # pixels, so a gradient across the frame does not count.
                    cell = mosaic[0::2, 0::2].astype(np.float32)
                    row["noise"] = round(float(np.std(cell[:, 1:] - cell[:, :-1])) / 2 ** 0.5, 2)
                    row["overhead_s"] = round(row["cycle_s"] - exposure, 2)
                    results.append({"mode": mode, "exposure_s": exposure, **row})
                    print(f"{mode:<18} {exposure:>7g}s {row['cycle_s']:>7.2f}s {row['overhead_s']:>8.2f}s "
                          f"{row['duty_percent']:>4}% {row['noise']:>7.2f}", flush=True)
                except Exception as problem:
                    results.append({"mode": mode, "failed": str(problem) or type(problem).__name__})
                    print(f"{mode:<18} failed: {results[-1]['failed']}", flush=True)
        finally:
            cam.handle.put_Speed(was)
    return results


FAULT_LOG = config.camera_folder() / "cache" / "camera-fault.jsonl"   # each camera its own
VENDOR = "16d0"          # the camera's USB vendor (MCS, which Altair's cameras use)
USB = Path("/sys/bus/usb/devices")


def usb_state(root=None, vendor=VENDOR):
    """Where the camera is on USB and how its link is set, read from sysfs
    (nothing needs root): the port (bus-port, as the kernel names it), the
    link speed in Mb/s, its power control ("on": never suspended), and
    whether USB 3 link power states U1 and U2 are in use (the kernel makes
    their files only when they are). None when the camera is not plugged in.
    On 30 October 2026 the same camera lost frames on port 2-5 and kept
    them on 2-1, so every test records which."""
    root = Path(root or USB)
    for here in sorted(root.iterdir()) if root.exists() else []:      # links: glob would skip them
        seen = here / "idVendor"
        try:
            if not seen.exists():
                continue
            if seen.read_text().strip() != vendor:
                continue

            def read(name):
                f = here / name
                return f.read_text().strip() if f.exists() else None
            return {"port": here.name, "mb_s": read("speed"), "product": read("product"),
                    "power_control": read("power/control"),
                    "lpm_u1": read("power/usb3_hardware_lpm_u1"), "lpm_u2": read("power/usb3_hardware_lpm_u2")}
        except OSError:
            continue
    return None


def keep_fault(result, note="", log=None):
    """One line in the camera-fault log for a speed test, with where the
    camera was on USB: docs/camera-fault.md is written from these."""
    log = Path(log or FAULT_LOG)
    log.parent.mkdir(parents=True, exist_ok=True)
    with open(log, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "note": note, "usb": usb_state(),
                            **result}) + "\n")
    return log


def usb_report(lines, device):
    """What a usbmon text capture (the kernel's usbmon, `Nu` file) says of
    the bulk transfers to and from USB device number `device` on its bus:
    how many were asked for, how many came back and with what status, how
    many were still waiting at the end, and the longest wait between
    completions. A lost frame with requests left waiting means the camera
    never sent it; with no requests at all, nothing asked for it."""
    asked, waiting, done, errors, received, gaps, last = 0, {}, 0, {}, 0, [], None
    for line in lines:
        part = line.split()
        if len(part) < 6 or not part[3][:1] == "B":
            continue
        try:
            kind, bus, dev, endpoint = part[3].split(":")
            when = int(part[1]) / 1e6
            dev = int(dev)
        except ValueError:
            continue
        if dev != int(device):
            continue
        if part[2] == "S":
            asked += 1
            waiting[part[0]] = when
        elif part[2] in ("C", "E"):
            waiting.pop(part[0], None)
            status = part[4]
            if status != "0":
                errors[status] = errors.get(status, 0) + 1
            else:
                done += 1
                if kind == "Bi" and part[5].isdigit():
                    received += int(part[5])
            if last is not None:
                gaps.append(when - last)
            last = when
    return {"asked": asked, "completed": done, "errors": errors, "still_waiting": len(waiting),
            "oldest_waiting_s": round(last - min(waiting.values()), 1) if waiting and last else None,
            "received_mb": round(received / 1e6, 1), "longest_gap_s": round(max(gaps), 1) if gaps else None}


def timed_runs(args, camera=None, lights=None, say=print):
    """--timed-light or --scan, --repeat times, with the camera closed and
    opened again, or replugged by Altair's library, between: whether the
    timing is the same each time the camera starts, or a state it can come
    up in (31 October 2026: speed 2 sent a 16 s frame back after 20.5 s in
    the morning and after 10.3 s from 17:28)."""
    import camera_probe
    lights = lights or {}
    light =(lights[args.light]() if args.light in lights else
             camera_probe.HueLight(args.light) if args.light else camera_probe.Screen())
    measure = camera_probe.scan if args.scan else camera_probe.timed_light
    runs = []
    try:
        with (camera or Camera)(gain=args.gain) as cam:
            if not hasattr(cam, "_expose"):
                raise interface.Refusal("INVALID_REQUEST", "The timed light needs [camera] backend = \"altair\".")
            for n in range(max(1, args.repeat)):
                if n and args.between != "nothing":
                    cam.close()
                    if args.between == "replug":
                        import altair
                        say("replugging the camera" if altair.replug(cam.lib, altair.choose(cam.lib))
                            else "the library could not replug the camera; opened again instead")
                    cam._open()
                seconds = args.exposure or (8.0 if args.scan else 12.0)
                found = measure(cam, light, seconds, say=say)
                found["run"], found["after"] = n + 1, args.between if n else "opened"
                runs.append(found)
    finally:
        light.close()
    summary = "\n".join(f"Run {r['run']} ({r['after']}):\n{r['summary']}" for r in runs)
    say(summary)
    keep_fault({"timed": [r["folder"] for r in runs], "summary": summary}, args.note)
    return {"runs": runs, "summary": summary}


def speed_ladder(exposure, gain, frames=3, keep=False, say=print, speeds=None):
    """The fastest readout speed at which every one of `frames` exposures
    arrives, trying the fastest first and stopping at the first that keeps
    them all. On 23 October 2026 the 183C lost every 2 s frame at Speed 2
    and every 16 s one at Speed 1, and kept 16 s frames at Speed 0. With
    `keep`, the speed found is set in config.toml for every opening.
    `speeds` tries only those (30 October 2026: asked for Speed 0, the
    ladder went on trying Speed 2 first, and ran at it)."""
    rows, best = [], None
    with Camera(gain=gain) as cam:
        handle = getattr(cam, "handle", None)
        top = handle.MaxSpeed() if handle is not None else 2
        say(f"{frames} frames of {exposure:g} s at each readout speed, the fastest first")
        for level in sorted(speeds, reverse=True) if speeds else range(top, -1, -1):
            cam.settings(speed=level)
            arrived = 0
            try:
                cam.frame(1.0)                  # one frame to let the change take
                for _ in range(frames):
                    cam.frame(exposure)
                    arrived += 1
            except Exception as problem:
                # the first frame lost ends that speed: on 30 October 2026 "0 of 8" was read as eight lost
                say(f"  speed {level}: frame {arrived + 1} of {frames} lost ({problem}); "
                    f"{arrived} arrived before it, the rest not tried")
                rows.append({"speed": level, "arrived": arrived, "tried": arrived + 1, "failed": str(problem)})
                continue
            say(f"  speed {level}: {frames} of {frames} arrived")
            rows.append({"speed": level, "arrived": arrived})
            best = level
            break
    if best is None:
        say(f"No readout speed kept every {exposure:g} s frame.")
    elif keep:
        config.save({("camera", "readout_speed"): best})
        say(f"Kept in config.toml: readout speed {best}, set every time the camera is opened.")
    else:
        say(f"Fastest that kept them all: speed {best}. --keep-best sets it in config.toml.")
    return {"exposure_s": exposure, "gain": gain, "frames": frames, "speeds": rows, "best": best,
            "kept": keep and best is not None}


def cooler_on_test(setpoint=None, minutes=15, every=2, below=3.0, still_falling_s=20):
    """Whether the cooler runs away when its 12 V goes in while it is on
    (docs/nights/2026-11-19/cooler.md), safely indoors: the set point only a
    few degrees below the room, so a runaway is seen as the sensor falling
    past it while still far above freezing. Stopped the moment it does: the
    cooler off at once; if the sensor goes on falling for still_falling_s,
    the camera closed and its USB power cut (what cleared it on 19 November).
    The cooler is always off at the end."""
    import os
    import jobs
    import usbpower
    os.environ["TY_COOLER_OFF"] = "1"            # open without the settings' ramp to -5 °C
    job = jobs.current()
    cam = Camera()
    cam.__enter__()
    lib = cam.lib
    option = getattr(lib, "ALTAIRCAM_OPTION_TEC", None)
    cut = False

    def off():
        if option is not None:
            try:
                cam.handle.put_Option(option, 0)
            except Exception as problem:      # closing the camera stops it too
                print(f"the cooler would not be told to go off ({problem})", flush=True)
    try:
        start = None
        for _ in range(15):        # it reads 0.0 for a moment after opening
            start = cam.temperature()
            if start:
                break
            time.sleep(1)
        if not start and setpoint is None:
            raise interface.Refusal("INVALID_REQUEST", "no sensor reading: give --setpoint to start with the 12 V out")
        start = start or setpoint + 4          # the 12 V out: the sensor may not say
        setpoint = round(start - 4) if setpoint is None else setpoint
        if setpoint < 10:
            raise interface.Refusal("INVALID_REQUEST", "this test keeps the set point at 10 °C or warmer, indoors")
        cam.cool(setpoint)
        # Straight to the set point, not the ramp's first step (0.5 °C below
        # the sensor drew nothing): 4 °C from a room is not a frosting jump.
        cam._set_point(setpoint)
        cam.level = setpoint
        say = f"cooler ON, set point {setpoint:g} °C, sensor {start} °C: pull the 12 V out when told"
        print(say, flush=True)
        job.milestone(say, name="on")
        until = time.time() + minutes * 60
        tripped_at = None
        lowest = start
        while time.time() < until:
            now = cam.temperature()
            power = cam.tec_power()
            draw = power[0] if power else None
            if now:
                lowest = min(lowest, now)
            print(f"{time.strftime('%H:%M:%S')} sensor {now} °C, set point {setpoint:g}, cooler {draw} V",
                  flush=True)
            job.reading(f"sensor {now} °C, set point {setpoint:g}, cooler {draw} V")
            if now and now < setpoint - below:
                if tripped_at is None:
                    tripped_at, at_trip = time.time(), now
                    off()
                    said = (f"RUNAWAY: sensor {now} °C, {setpoint - now:.1f} °C below its set point "
                            f"{setpoint:g}: cooler sent OFF")
                    print(said, flush=True)
                    job.milestone(said, name="runaway")
                elif time.time() - tripped_at > still_falling_s and now < at_trip - 0.5:
                    said = "still falling with the cooler sent off: closing the camera and cutting its USB power"
                    print(said, flush=True)
                    job.milestone(said, name="cut")
                    cut = True
                    break
            time.sleep(every)
    finally:
        off()
        cam.close()
    if cut:
        result = usbpower.cycle()
        print(f"USB power cut and given back: {result}", flush=True)
    print(f"done: lowest {lowest} °C against a set point of {setpoint:g}; the cooler is off", flush=True)
    return {"setpoint": setpoint, "lowest_c": lowest, "usb_cut": cut}


def watch_cooler(every=10, drop=2.0):
    """The sensor's temperature and the cooler's draw, with the cooler held
    off: for plugging in the 12 V with the camera already on USB (24
    November 2026; on 19 November the 12 V went in with the cooler running
    and it ran away to -7.3 °C). An alarm, also an event for the agent
    (./ty jobs --watch), if the sensor falls `drop` °C below where it began
    or the cooler draws power. The cooler is sent off again at every look."""
    import os
    import jobs
    os.environ["TY_COOLER_OFF"] = "1"
    job = jobs.current()
    with Camera() as cam:
        start = cam.temperature()
        print(f"watching the cooler, held off: sensor at {start} °C", flush=True)
        alarmed = False
        while True:
            now = cam.temperature()
            if now == 0.0:
                now = None          # 0.0: the 183M says nothing of its sensor without its 12 V
            if start in (None, 0.0) and now is not None:
                start = now         # the first real reading is where it began
                print(f"first real reading: {start} °C (the 12 V is in)", flush=True)
            power = cam.tec_power() if hasattr(cam, "tec_power") else None
            draw = power[0] if power else None
            line = f"{time.strftime('%H:%M:%S')} sensor {now} °C, cooler {draw} V"
            print(line, flush=True)
            job.reading(line)
            fell = start is not None and now is not None and now < start - drop
            drawing = draw is not None and draw > 0.2
            if (fell or drawing) and not alarmed:
                alarmed = True
                said = (f"COOLER ALARM: sensor {now} °C (began {start} °C), cooler {draw} V with the cooler "
                        "held off: take the camera's 12 V out")
                print(said, flush=True)
                job.milestone(said, name="alarm")
            option = getattr(cam.lib, "ALTAIRCAM_OPTION_TEC", None)
            if option is not None:
                try:
                    cam.handle.put_Option(option, 0)
                except Exception as problem:      # the look goes on: the alarm above is what matters
                    print(f"the cooler would not be told to stay off ({problem})", flush=True)
            time.sleep(every)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    what = ap.add_mutually_exclusive_group(required=True)
    what.add_argument("--capabilities", action="store_true",
                      help="what the camera is: model, serial, firmware, hardware, FPGA, when it was made, its frame "
                           "buffer and USB link (the camera's part of Altair's Diagnose File)")
    what.add_argument("--throughput", action="store_true")
    what.add_argument("--gain-sweep", action="store_true")
    what.add_argument("--timing", action="store_true")
    what.add_argument("--trail", action="store_true")
    what.add_argument("--stripes", metavar="SESSION",
                      help="whether a run's stripes are fixed in the sensor or new each frame, from its saved frames")
    what.add_argument("--stripes-weather", action="store_true",
                      help="every saved night's stripes beside its temperature, dew point and humidity")
    what.add_argument("--cooler", type=float, metavar="TARGET",
                      help="cap on, a cooled camera: a dark, the slow ramp down to TARGET °C (-5 or warmer), the "
                           "target held --minutes (default 5) with temperature and cooler power, a dark at it, "
                           "then the gentle warm-up; --exposure is each dark (default 60)")
    what.add_argument("--offset-sweep", action="store_true",
                      help="cap on: a bias frame at each black level for each of --gains: background, grain and "
                           "what is clipped at zero, and the smallest offset that clears it; --keep-best keeps it")
    what.add_argument("--banding", action="store_true",
                      help="how strong the horizontal stripes are with the fan on and off and at two black levels")
    what.add_argument("--probe", action="store_true",
                      help="cap on: look at the camera from every side while it loses frames, about ten "
                           "minutes (camera_probe.py); --exposure is the one lost (default 16)")
    what.add_argument("--order", action="store_true",
                      help="cap on, while frames are lost: the same --exposure (default 16) at speed 2 set four "
                           "ways (speed then time, time then speed, with the stream stopped, by way of speed 0): "
                           "which come back in the fault's short time (camera_probe.py)")
    what.add_argument("--scan", action="store_true",
                      help="as --timed-light, but a 1 s flash moved through the exposure by 1 s: where the sensor "
                           "starts and stops gathering at each speed; --exposure each frame (default 8)")
    what.add_argument("--timed-light", action="store_true",
                      help="cap off, the camera facing the light in a dark room: how long the sensor really "
                           "gathers light at speeds 0, 1 and 2, from flashes of known length (camera_probe.py); "
                           "--exposure each frame (default 12)")
    what.add_argument("--usb-report", metavar="CAPTURE",
                      help="what a usbmon text capture taken during a test says of the camera's bulk transfers")
    what.add_argument("--speed-ladder", action="store_true",
                      help="cap on: the fastest readout speed at which every --frames exposure of --exposure s "
                           "arrives (default 3 of 16 s); --keep-best sets it in config.toml")
    what.add_argument("--power-cycle", action="store_true",
                      help="cut the camera's power at the powered hub's port for --off seconds (default 8) and "
                           "give it back, as pressing the hub's port button twice does: what clears the jam "
                           "(usbpower.py, through uhubctl)")
    what.add_argument("--watch-cooler", action="store_true",
                      help="open the camera with its cooler held off and say its temperature and the cooler's "
                           "draw every 10 s; an alarm if the sensor cools or the cooler draws power, as when its "
                           "12 V goes in (until stopped)")
    what.add_argument("--cooler-on-test", action="store_true",
                      help="the runaway test (24 November 2026): the cooler on at --setpoint (default 4 °C below "
                           "the sensor), watched every 2 s for --minutes (default 15) while a person pulls the 12 V "
                           "out and puts it back; off at once if the sensor falls 3 °C below the set point, and the "
                           "camera's USB power cut if it goes on falling")
    ap.add_argument("--setpoint", type=float, help="with --cooler-on-test: °C")
    what.add_argument("--cooldown", action="store_true",
                      help="cap on: the stripes, failed frames and timing every few minutes as the camera cools, "
                           "with the air temperature, dew point and USB port")
    ap.add_argument("--every", type=float, default=10.0, help="with --cooldown: minutes between sets")
    ap.add_argument("--steps", type=int, default=12, help="with --cooldown: how many sets")
    ap.add_argument("--note", default="", help="with --cooldown or --speed-ladder: what is different in this run "
                                                 "(cable, port, hub, heater)")
    ap.add_argument("--device", type=int, help="with --usb-report: the camera's USB device number, if unplugged now")
    ap.add_argument("--keep-best", action="store_true",
                    help="with --banding: keep the setting with the weakest stripes in config.toml")
    ap.add_argument("--corrected", action="store_true",
                    help="with --trail: leave camera.py's correction on, to check it; nothing is remembered")
    ap.add_argument("--gains", type=int, nargs="+", default=list(GAINS))
    ap.add_argument("--speeds", type=int, nargs="+",
                    help="with --gain-sweep: each at each of these readout speeds (Speed 2 is put back after); "
                         "with --speed-ladder: only these")
    ap.add_argument("--exposures", type=float, nargs="+",
                    help="with --gain-sweep: each gain at each of these exposures, seconds")
    ap.add_argument("--exposure", type=float,
                    help="seconds (default 2 for gains, 1 for throughput, 10 for --trail)")
    ap.add_argument("--frames", type=int,
                    help="frames per mode for --throughput (default 4), per set for --cooldown (20), "
                         "per setting for --gain-sweep (1)")
    ap.add_argument("--gain", type=int, default=1500)
    ap.add_argument("--light", help="with --timed-light or --scan: a Hue light's name, instead of the laptop's screen")
    ap.add_argument("--repeat", type=int, default=1,
                    help="with --timed-light or --scan: how many times, with --between done in between")
    ap.add_argument("--off", type=float, default=None, metavar="SECONDS",
                    help="with --power-cycle: how long the camera is without power (default 8)")
    ap.add_argument("--between", choices=["nothing", "reopen", "replug"], default="reopen",
                    help="with --repeat: the camera closed and opened again, or dropped from USB and found again "
                         "by Altair's library (replug), between the runs")
    ap.add_argument("--dry-run", action="store_true", help="say what it would do; no camera, no mount")
    ap.add_argument("--minutes", type=float, help="with --cooler: how long to hold the target")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    return interface.main("camera_test.dry_run" if args.dry_run else "camera_test", lambda: run(args), args.json)


BANDING_SETTINGS = (("on", 0), ("off", 0), ("on", 50), ("off", 50))   # (fan, offset)


def banding(mosaic):
    """How strong the horizontal stripes are: the spread of each row's
    median brightness once the slow gradient down the frame is taken out,
    in units of what the pixels' own noise would give a row (1 is none
    to speak of). Stars barely move a row's median."""
    from scipy import ndimage
    lum = luminance(mosaic).astype(np.float64)
    rows = np.median(lum, axis=1)
    smooth = ndimage.median_filter(rows, size=301, mode="nearest")
    noise = 1.4826 * np.median(np.abs(lum - np.median(lum, axis=1, keepdims=True))) / np.sqrt(lum.shape[1])
    return round(float(np.std(rows - smooth) / max(noise, 1e-9)), 1)


def row_stripes(mosaic):
    """Each row's median brightness less the slow gradient down the frame:
    the stripes alone, row by row."""
    from scipy import ndimage
    rows = np.median(luminance(mosaic).astype(np.float64), axis=1)
    return rows - ndimage.median_filter(rows, size=301, mode="nearest")


def stripes_picture(mosaic, path, size=(900, 600)):
    """A middle piece of one frame's brightness, scaled by its own noise
    the same way for every frame (sky at grey, -3 to +6 times the noise),
    so one night's stripes can be set beside another's fairly."""
    from PIL import Image
    lum = luminance(mosaic).astype(np.float64)
    h, w = lum.shape
    y0, x0 = (h - size[1]) // 2, (w - size[0]) // 2
    piece = lum[y0:y0 + size[1], x0:x0 + size[0]]
    sky = np.median(piece)
    noise = 1.4826 * np.median(np.abs(piece - sky)) + 1e-9
    scaled = np.clip((piece - sky) / noise, -3, 6)
    Image.fromarray(((scaled + 3) / 9 * 255).astype(np.uint8)).save(path, quality=90)
    return str(path)


def stripes_in(session, most=12, say=print):
    """Whether a run's stripes are fixed in the sensor or new in each frame,
    from its saved frames (the camera is not used): how alike the stripes
    of one frame are to another's, and how big they are in one frame and in
    the average of all. Alike and as big averaged means dark frames take
    them out; unalike and shrinking means stacking and dithering do."""
    from astropy.io import fits
    files = sorted(Path(session).glob("light-*.fits"))[:most]
    if len(files) < 3:
        raise interface.Refusal("NO_SESSION", f"Fewer than three saved frames in {session}.")
    found = []
    for f in files:
        with fits.open(f) as h:
            found.append(row_stripes(next(x.data for x in h if x.data is not None)))
    stripes = np.array(found)
    alike = np.corrcoef(stripes)[~np.eye(len(files), dtype=bool)]
    answer = {"session": str(session), "frames": len(files), "alike": round(float(np.median(alike)), 2),
              "one_frame_adu": round(float(np.std(stripes, axis=1).mean()), 1),
              "averaged_adu": round(float(np.std(stripes.mean(axis=0))), 1)}
    answer["fixed"] = answer["alike"] > 0.5
    with fits.open(files[0]) as h:
        first = next(x.data for x in h if x.data is not None)
    picture = config.DATA / "web" / f"stripes-{Path(session).parent.name}-{Path(session).name}.jpg"
    picture.parent.mkdir(parents=True, exist_ok=True)
    answer["picture"] = stripes_picture(first, picture)
    say(f"{Path(session).parent.name} {Path(session).name}: stripes alike from frame to frame {answer['alike']:g} "
        f"(1 the same, 0 unrelated); {answer['one_frame_adu']:g} ADU in one frame, {answer['averaged_adu']:g} in "
        f"the average of {len(files)}: " + ("fixed in the sensor, for dark frames to take out" if answer["fixed"]
                                            else "new in each frame, for stacking and dithering to spread"))
    return answer


def session_stripes(session, most=6):
    """A saved run's stripes in one frame, ADU: the median over up to `most`
    frames of each frame's row-by-row spread. None with fewer than three."""
    from astropy.io import fits
    files = sorted(Path(session).glob("light-*.fits"))[:most]
    if len(files) < 3:
        return None
    spreads = []
    for f in files:
        with fits.open(f) as h:
            spreads.append(float(np.std(row_stripes(next(x.data for x in h if x.data is not None)))))
    return round(float(np.median(spreads)), 2)


def stripes_weather(weather=None, say=print):
    """Each night's stripes beside its weather: every saved run under
    frames/ measured once (kept in cache/stripes-sessions.json), grouped by
    the evening it began, with the air temperature, dew point and humidity
    at the site in the middle of the night's runs (Open-Meteo's hourly
    analysis), and how closely the stripes follow each across the nights
    (correlation, -1 to 1). Run folders are named in local time."""
    from datetime import datetime, timedelta, timezone
    import feeds
    import records
    kept_path = config.DATA / "cache" / "stripes-sessions.json"
    kept = json.loads(kept_path.read_text()) if kept_path.exists() else {}
    for folder in sorted((config.DATA / "frames").glob("*/20[0-9][0-9]*-*")):
        key = f"{folder.parent.name}/{folder.name}"
        if key not in kept and folder.is_dir():
            kept[key] = session_stripes(folder)
    kept_path.parent.mkdir(parents=True, exist_ok=True)
    records.write(kept_path, kept)
    nights = {}
    for key, adu in kept.items():
        if adu is None:
            continue
        try:
            started = datetime.strptime(key.split("/")[-1], "%Y%m%d-%H%M%S").astimezone()
        except ValueError:
            continue
        nights.setdefault(f"{started - timedelta(hours=12):%Y-%m-%d}", []).append((started.timestamp(), adu))
    if not nights:
        raise interface.Refusal("NO_SESSION", "No saved runs with three or more frames under frames/.")
    if weather is None:
        site = config.load()["site"]
        weather = feeds.weather_past(site["latitude"], site["longitude"], days=92)
    hours = np.array((weather or {}).get("time") or [], dtype=float)
    rows = []
    for night, runs in sorted(nights.items()):
        middle = float(np.median([t for t, _ in runs]))
        row = {"night": night, "runs": len(runs), "stripes_adu": round(float(np.median([a for _, a in runs])), 2)}
        if hours.size and abs(hours - middle).min() <= 3600:
            i = int(np.argmin(abs(hours - middle)))
            row.update(temp_c=weather["temperature_2m"][i], dew_point_c=weather["dew_point_2m"][i],
                       humidity_pct=weather["relative_humidity_2m"][i],
                       at_utc=datetime.fromtimestamp(hours[i], timezone.utc).strftime("%H:%M"))
            if None not in (row["temp_c"], row["dew_point_c"]):
                row["dew_margin_c"] = round(row["temp_c"] - row["dew_point_c"], 1)
        rows.append(row)
    follows = {}
    for name in ("temp_c", "dew_point_c", "humidity_pct", "dew_margin_c"):
        pairs = [(r["stripes_adu"], r[name]) for r in rows if r.get(name) is not None]
        if len(pairs) >= 4:
            a, b = np.array(pairs, dtype=float).T
            if a.std() and b.std():
                follows[name] = round(float(np.corrcoef(a, b)[0, 1]), 2)
    for r in rows:
        air = (f"{r['temp_c']:5.1f}°C  dew {r['dew_point_c']:5.1f}°C  margin {r['dew_margin_c']:4.1f}°  "
               f"humidity {r['humidity_pct']:3.0f}% at {r['at_utc']} UTC" if "dew_margin_c" in r else "no weather")
        say(f"{r['night']}  {r['stripes_adu']:4.2f} ADU from {r['runs']:2d} runs  {air}")
    say("stripes follow: " + (", ".join(f"{k} {v:+.2f}" for k, v in follows.items()) or "too few nights to say")
        + " (1 rises with it, -1 falls as it rises, 0 unrelated)")
    return {"nights": rows, "follows": follows}


def cooler_test(target, hold_minutes=5.0, dark_s=60.0, gain=300, say=print, sleep=time.sleep):
    """Cap on: the cooled camera's cooler end to end. A dark at the sensor's
    starting temperature; the slow ramp down to `target` (altair.py: 1 °C a
    minute, never below -5 °C); the target held `hold_minutes` with the
    temperature and the cooler's power every 30 s; a dark at the target; the
    gentle warm-up. Says how far the sensor wandered while held and what the
    cooling did to the dark. Refuses a camera with no cooler (the 183C)."""
    def dark(cam):
        data = cam.frame(dark_s)[0].astype(np.float32)
        return {"level_adu": round(float(np.median(data)), 1), "grain_adu": round(float(np.std(data[::4, ::4])), 2),
                "hot_pixels": int(np.sum(data > np.median(data) + 200)), "sensor_c": cam.temperature()}
    with Camera(gain=gain) as cam:
        if not hasattr(cam, "cool") or cam.temperature() is None:
            raise interface.Refusal("INVALID_REQUEST", "This camera has no cooler to test (or will not say its "
                                    "temperature).")
        start = cam.temperature()
        say(f"sensor at {start:.1f} °C; a {dark_s:g} s dark before cooling")
        before = dark(cam)
        say(f"  dark at {before['sensor_c']} °C: background {before['level_adu']} ADU, grain {before['grain_adu']}, "
            f"{before['hot_pixels']} hot pixels")
        cam.cool(target)
        say(f"cooling to {target:g} °C, 1 °C a minute")
        cam.settle(say=lambda line: say("  " + line))
        rows, began = [], time.monotonic()
        while time.monotonic() - began < hold_minutes * 60:
            cam.ramp()
            power = cam.tec_power()
            rows.append({"after_s": round(time.monotonic() - began), "sensor_c": cam.temperature(),
                         "cooler_share": None if not power or power[1] is None else round(power[1], 2)})
            say(f"  held {rows[-1]['after_s']:4d} s: sensor {rows[-1]['sensor_c']} °C"
                + (f", cooler at {100 * rows[-1]['cooler_share']:.0f}%" if rows[-1]["cooler_share"] is not None else ""))
            sleep(30)
        say(f"a {dark_s:g} s dark at the target")
        after = dark(cam)
        say(f"  dark at {after['sensor_c']} °C: background {after['level_adu']} ADU, grain {after['grain_adu']}, "
            f"{after['hot_pixels']} hot pixels")
        cam.warm_up(say=lambda line: say("  " + line))
    temps = [r["sensor_c"] for r in rows if r["sensor_c"] is not None]
    wander = round(max(temps) - min(temps), 1) if temps else None
    say(f"held within {wander} °C over {hold_minutes:g} min; hot pixels {before['hot_pixels']} -> {after['hot_pixels']}")
    return {"target_c": target, "start_c": start, "dark_s": dark_s, "gain": gain, "before": before,
            "after": after, "held": rows, "wander_c": wander}


OFFSETS = (0, 10, 20, 30, 40, 60, 80)


def offset_sweep(gains, offsets=OFFSETS, exposure=0.1, keep=False, say=print):
    """Cap on: a bias frame at each black level (offset) for each gain, and
    where the background sits, its grain and how much of it is cut off at
    zero. The smallest offset whose background clears zero by five times its
    grain, with almost nothing clipped, is the pick for each gain; with
    `keep`, the pick for the first gain goes into the camera's own profile.
    4 November 2026: the 183M's dark background sat at 17 ADU."""
    rows, picks = [], {}
    with Camera(gain=gains[0]) as cam:
        for gain in gains:
            cam.gain = gain                              # applied with each exposure
            for offset in offsets:
                cam.settings(offset=offset)
                cam.frame(exposure)                      # one frame to let the change take
                data = cam.frame(exposure)[0].astype(np.float32)
                level, grain = float(np.median(data)), float(np.std(data[::4, ::4]))
                clipped = float(np.mean(data <= 1))
                rows.append({"gain": gain, "offset": offset, "level_adu": round(level, 1),
                             "grain_adu": round(grain, 2), "clipped_share": round(clipped, 6)})
                say(f"  gain {gain:5d}  offset {offset:3d}: background {level:6.1f} ADU, grain {grain:5.2f}, "
                    f"clipped {100 * clipped:.4f}%")
                if gain not in picks and level >= 5 * grain and clipped < 1e-5:
                    picks[gain] = offset
    for gain in gains:
        say(f"gain {gain}: " + (f"offset {picks[gain]} clears zero" if gain in picks
                                else "no offset tried clears zero by five times the grain"))
    name = config.hardware()["camera"].get("name", "183c")
    kept = bool(keep and gains[0] in picks)
    if kept:
        section = "camera" if name == config.LEGACY_CAMERA else f"cameras.{name}"
        config.save({(section, "offset"): picks[gains[0]]})
        say(f"Kept in config.toml: offset {picks[gains[0]]} for the {name}. Take new darks and bias after it.")
    return {"exposure_s": exposure, "gains": list(gains), "rows": rows, "picks": picks, "kept": kept}


def banding_trial(exposure, gain, frames=2, keep=False, settings=BANDING_SETTINGS, say=print):
    """Frames at each (fan, offset) in turn, and how striped each is. The
    mount is not touched. With `keep`, the weakest is kept in config.toml."""
    rows = []
    with Camera(gain=gain) as cam:
        for fan, offset in settings:
            cam.settings(fan, offset)
            cam.frame(1.0)                      # one frame to let the change take
            scores = [banding(cam.frame(exposure)[0]) for _ in range(frames)]
            rows.append({"fan": fan, "offset": offset, "banding": round(float(np.median(scores)), 1)})
            say(f"  fan {fan:3s} offset {offset:3d}: stripes {rows[-1]['banding']:g} (1 is none)")
    best = min(rows, key=lambda r: r["banding"])
    say(f"Weakest stripes: fan {best['fan']}, offset {best['offset']}.")
    if keep:
        config.save({("camera", "fan"): best["fan"], ("camera", "offset"): best["offset"]})
        say("Kept in config.toml: the camera is set so every time it is opened.")
    return {"exposure_s": exposure, "gain": gain, "settings": rows, "best": best, "kept": keep}


def sweep_point(mosaics, gain=None):
    """One gain, exposure and speed of a sweep, from one or more frames: the
    first frame's sky, grain, burnt pixels and stars, and the stripes as the
    median over all of them. `stripes` is against what the pixels' noise
    would give a row (1 is none); `stripes_adu` is the raw row-to-row
    spread; `stripes_per_grain` is that spread over one pixel's sky grain.
    ADU are not comparable between gains (a higher gain gives more ADU for
    the same light), so a sweep is judged on the ratios and what it finds,
    not on ADU."""
    q = measure(mosaics[0])
    q["stripes"] = round(float(np.median([banding(m) for m in mosaics])), 1)
    q["stripes_adu"] = round(float(np.median([np.std(row_stripes(m)) for m in mosaics])), 2)
    q["stripes_per_grain"] = round(q["stripes_adu"] / max(q["noise"], 1e-9), 3)
    q["frames"] = len(mosaics)
    return q


def usb_link(devices=Path("/sys/bus/usb/devices")):
    """Which USB port the Altair camera is on and how fast it is linked, from
    the kernel's own record ({"port": "2-4", "mbps": 5000}); 480 is USB 2.
    None where there is no such record (Windows) or no camera."""
    try:
        for d in sorted(devices.iterdir()):
            product = d / "product"
            if product.exists() and product.read_text().strip().upper().startswith("ALTAIR"):
                return {"port": d.name, "mbps": int((d / "speed").read_text().strip())}
    except OSError:
        pass
    return None


def outdoors(source=None):
    """The forecast's temperature and dew point for this hour at the site,
    {"temp_c", "dew_point_c"}; None without a site or a forecast."""
    import feeds
    try:
        site = config.load()["site"]
        w = (source or feeds).weather(site["latitude"], site["longitude"])
    except Exception:
        return None
    now = time.time()
    i = min(range(len(w["time"])), key=lambda k: abs(w["time"][k] - now))
    temp, dew = w["temperature_2m"][i], w["dew_point_2m"][i]
    # Damp shows when the air nears its dew point, at whatever temperature:
    # a fault that follows this margin, not the temperature, points to damp.
    return {"temp_c": temp, "dew_point_c": dew, "dew_margin_c": round(temp - dew, 1)}


def on_mains(supplies=Path("/sys/class/power_supply")):
    """Whether the laptop is on its charger, from the kernel; None where
    there is no such record."""
    try:
        for d in supplies.iterdir():
            if (d / "type").read_text().strip() == "Mains":
                return (d / "online").read_text().strip() == "1"
    except OSError:
        pass
    return None


def usb_devices(devices=Path("/sys/bus/usb/devices")):
    """The names of the USB devices plugged in (the mount's lead, the
    focuser, hubs), so a record says what shared the bus with the camera."""
    try:
        return sorted({(d / "product").read_text().strip() for d in devices.iterdir()
                       if (d / "product").exists() and "-" in d.name})
    except OSError:
        return None


def conditions(cam, exposure, gain):
    """Everything about a cooldown set that should stay the same between
    sets and runs, written into every record so nothing has to be
    remembered: gain, the exposure (how long the shutter is open) and what
    the driver was asked for to get it (camera.shutter_share, from the
    trail test: camera.frame asks for more), readout speed,
    fan and black level, the USB port and speed, what else is on USB, and
    whether the laptop is on its charger."""
    import camera
    share = getattr(cam, "shutter", None)
    return {"gain": gain, "exposure_s": exposure,
            "exposure_asked_s": None if not share else round(exposure / share, 2),
            "speed": getattr(cam, "speed", None),
            "fan": camera.SETTINGS.get("camera", {}).get("fan"),
            "offset": camera.SETTINGS.get("camera", {}).get("offset"),
            "usb": usb_link(), "usb_devices": usb_devices(), "on_mains": on_mains()}


def camera_temperature(cam, body=None):
    """The camera's temperature in °C: its own thermometer where its library
    reports one, or else the thermistor on its body read through the
    focuser's Nano (`./focuser.py temp`, from 31 October 2026; this camera
    has no thermometer). None when neither answers."""
    try:
        return round(cam.handle.get_Temperature() / 10, 1)
    except Exception:
        pass
    try:
        return round((body or body_temperature)(), 1)
    except (Exception, SystemExit):  # no Nano: focuser.Focuser.open exits
        return None


def body_temperature():
    """The thermistor on the camera's body, through the focuser's Nano."""
    import focuser
    nano = focuser.Focuser.open(full=False, ms=None)
    try:
        return nano.temperature()
    finally:
        nano.close()


def since_plugged_in(run=subprocess.run, now=None):
    """Minutes since the camera last appeared on USB (switched on, plugged
    in or its power cut at the hub), from the kernel's log; None if not
    found. With the camera's temperature: whether failures follow the cold
    or the time since it was powered (1 November 2026)."""
    try:
        out = run(["journalctl", "-k", "-o", "short-unix", "--no-pager", "--since", "-24h", "--grep", "ALTAIRH183C"],
                  capture_output=True, text=True, timeout=30).stdout
        stamps = [float(line.split()[0]) for line in out.splitlines() if line[:1].isdigit()]
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return round(((now or time.time()) - stamps[-1]) / 60, 1) if stamps else None


def cooldown_step(cam, exposure, frames, say=lambda line: None):
    """Capped frames at one moment: the row stripes in ADU (one frame's, the
    median of them) and against the pixels' noise (1 is none), how long each
    frame took against the exposure asked, and how many never arrived.

    With them the sensor's own thermometer, since this camera has no other:
    dark current roughly doubles every 6 °C, so the frames' mean level over
    their median, and the share of pixels far above it (the hot ones, which
    grow fastest), rise and fall with the sensor's temperature."""
    adu, scores, cycles, failed, excess, hot = [], [], [], 0, [], []
    for n in range(frames):
        start = time.monotonic()
        try:
            mosaic, _ = cam.frame(exposure)
        except (Exception, SystemExit):
            failed += 1
            # Each frame said as it ends: on 22 October 2026 a set ran 20
            # minutes in silence, its frames failing one after another.
            say(f"{time.strftime('%H:%M:%S')} frame {n + 1} of {frames}: never arrived "
                f"(gave up after {time.monotonic() - start:.0f} s)")
            continue
        cycles.append(time.monotonic() - start)
        adu.append(float(np.std(row_stripes(mosaic))))
        say(f"{time.strftime('%H:%M:%S')} frame {n + 1} of {frames}: arrived in {cycles[-1]:.1f} s, "
            f"stripes {adu[-1]:.2f} ADU")
        scores.append(banding(mosaic))
        warmth = dark_current(mosaic)
        excess.append(warmth["excess_adu"])
        hot.append(warmth["hot_ppm"])
    pick = lambda v, places: round(float(np.median(v)), places) if v else None
    return {"frames": frames, "failed": failed, "stripes_adu": pick(adu, 2), "stripes": pick(scores, 1),
            "frame_s": pick(cycles, 2), "dark_excess_adu": pick(excess, 3), "hot_ppm": pick(hot, 1)}


def dark_current(mosaic, far=10):
    """How warm a capped frame says the sensor is: its mean over its median
    in ADU (the dark current's tail, as the black level and the read noise
    cancel), and how many pixels in a million stand more than `far` times
    the noise above the median."""
    m = mosaic[::2, ::2].astype(np.float32)      # one Bayer site, a quarter of the work
    median = float(np.median(m))
    noise = 1.4826 * float(np.median(np.abs(m - median))) or 1.0
    return {"excess_adu": float(m.mean()) - median, "hot_ppm": 1e6 * float(np.mean(m > median + far * noise))}


@activity.during("Testing the camera", lambda a: f"{a['steps']} set(s) of {a['frames']} frames of {a['exposure']:g} s" + (f": {a['note']}" if a['note'] else ""))
def cooldown(exposure, gain, frames=20, every_min=10.0, steps=12, note="", say=print, sleep=time.sleep):
    """The cap-on test of whether the stripes grow as the camera cools: the
    same frames every `every_min` minutes, each set with the outdoor
    temperature and dew point, the camera's own temperature where it has
    one, and the USB port and speed. Change one thing at a time between
    runs (cable, port, hub, heater) and say which in `note`. Kept, a line a
    step, in config.DATA/cache/cooldown-DATE.jsonl."""
    log = config.DATA / "cache" / f"cooldown-{time.strftime('%Y%m%d')}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    say(f"{steps} sets of {frames} capped frames of {exposure:g} s at gain {gain}, every {every_min:g} min"
        + (f" ({note})" if note else ""))
    with Camera(gain=gain) as cam:
        for step in range(steps):
            if step:
                sleep(every_min * 60)
            row = {"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "note": note, **conditions(cam, exposure, gain),
                   "camera_c": camera_temperature(cam), "powered_min": since_plugged_in(), "outdoors": outdoors(),
                   **cooldown_step(cam, exposure, frames, say=say)}
            rows.append(row)
            with open(log, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            air = row["outdoors"] or {}
            say(f"  {row['time'][11:16]}  stripes {row['stripes_adu']} ADU ({row['stripes']})  "
                f"frame {row['frame_s']} s  failed {row['failed']}/{frames}  "
                f"dark +{row['dark_excess_adu']} ADU, hot {row['hot_ppm']} ppm  "
                f"air {air.get('temp_c', '?')}°C dew {air.get('dew_point_c', '?')}°C "
                f"(margin {air.get('dew_margin_c', '?')}°)  "
                f"camera {row['camera_c'] if row['camera_c'] is not None else '?'}°C, "
                f"{row['powered_min'] if row['powered_min'] is not None else '?'} min since powered  "
                f"usb {(row['usb'] or {}).get('port', '?')} {(row['usb'] or {}).get('mbps', '?')} Mb/s")
    return {"log": str(log), "steps": rows}


def run(args):
    if getattr(args, "stripes", None):      # saved frames only: nothing to dry-run
        return stripes_in(args.stripes)
    if getattr(args, "stripes_weather", False):
        return stripes_weather()
    if getattr(args, "dry_run", False) and getattr(args, "power_cycle", False):
        import usbpower
        place = usbpower.find() or usbpower.remembered()
        note = (f"Cuts the camera's power at the hub ({place or 'not seen yet'}) for "
                f"{args.off or usbpower.OFF_S:g} s and gives it back. No frames; the mount is not touched.")
        print("Would not move the mount. " + note)
        return {"would_move": False, "safe": True, "camera_place": place}, [note]
    if getattr(args, "dry_run", False):
        note = ("Stops the mount following the sky for one frame of "
                f"{args.exposure or 10.0:g} s, so the stars trail, and starts it following again. Nothing is slewed."
                if args.trail else "Takes frames; the mount is not touched.")
        print(("Would stop the mount's tracking for one frame. " if args.trail else "Would not move the mount. ") + note)
        return {"would_move": False, "safe": True, "tracking_interrupted": bool(args.trail)}, [note]
    if args.capabilities:
        with Camera(gain=args.gain) as cam:
            found = cam.details() if SDK else capabilities(cam)
        if SDK:
            found["usb_link"] = usb_link()
        (show_details if SDK else show_capabilities)(found)
        return found
    if args.timing:
        return timing(args.gain, frames=min(args.frames or 3, 3))
    if args.trail:
        return trail(args.exposure or 10.0, args.gain, args.corrected)
    if args.stripes:
        return stripes_in(args.stripes)
    if args.cooler is not None:
        return cooler_test(args.cooler, args.minutes or 5.0, args.exposure or 60.0, 300)
    if args.offset_sweep:
        return offset_sweep(args.gains, keep=args.keep_best)
    if args.banding:
        return banding_trial(args.exposure or 16.0, args.gain, min(args.frames or 2, 2), args.keep_best)
    if args.speed_ladder:
        try:
            result = speed_ladder(args.exposure or 16.0, args.gain, args.frames or 3, args.keep_best,
                                  speeds=args.speeds)
        except Exception as problem:          # a camera that will not open is a result too (30 October 2026)
            keep_fault({"exposure_s": args.exposure or 16.0, "frames": args.frames or 3, "speeds": args.speeds,
                        "failed_to_open": str(problem)}, args.note)
            raise
        keep_fault(result, args.note)
        return result
    if args.probe:
        import camera_probe
        with Camera(gain=args.gain) as cam:
            if not hasattr(cam, "_expose"):
                raise interface.Refusal("INVALID_REQUEST", "The probe needs [camera] backend = \"altair\".")
            return camera_probe.probe(cam, args.exposure or 16.0)
    if args.order:
        import camera_probe
        with Camera(gain=args.gain) as cam:
            if not hasattr(cam, "_expose"):
                raise interface.Refusal("INVALID_REQUEST", "The order test needs [camera] backend = \"altair\".")
            found = camera_probe.order_test(cam, args.exposure or 16.0, (args.speeds or [2])[0])
        print(found["summary"])
        keep_fault({"order": found["ways"], "summary": found["summary"]}, args.note)
        return found
    if args.timed_light or args.scan:
        return timed_runs(args)
    if args.usb_report:
        lines = Path(args.usb_report).read_text(encoding="utf-8", errors="replace").splitlines()
        state = usb_state()
        device = args.device or (int((USB / state["port"] / "devnum").read_text()) if state else None)
        if device is None:
            raise interface.Refusal(
                "INVALID_REQUEST",
                "--device: the camera's device number (lsusb), as it is not plugged in now")
        found = usb_report(lines, device)
        print(json.dumps(found, indent=1))
        return found
    if args.watch_cooler:
        return watch_cooler()
    if args.cooler_on_test:
        return cooler_on_test(args.setpoint, args.minutes or 15)
    if args.power_cycle:
        import usbpower
        try:
            return usbpower.cycle(off=args.off or usbpower.OFF_S)
        except usbpower.PowerError as problem:
            raise interface.Refusal("CAMERA_NOT_CONNECTED", str(problem))
    if args.cooldown:
        return cooldown(args.exposure or 16.0, args.gain, args.frames or 20, args.every, args.steps, args.note)
    if args.throughput:
        results = (throughput_sdk if SDK else throughput)(args.exposure or 1.0, args.frames or 4, args.gain)
        good = [r for r in results if "failed" not in r]
        if good:
            best = min(good, key=lambda r: r["cycle_s"])
            print(f"\nQuickest: {best['mode']} at {best['cycle_s']} s a frame. A smaller or binned "
                  "frame only helps if its colour pattern survives: check the pattern means differ.")
        return {"results": results}
    exposures = args.exposures or [args.exposure or 2.0]
    results, rows = [], []
    print(f"{'gain':>5} {'exp':>5} {'sky':>6} {'grain':>6} {'burnt':>7} {'stars':>6} {'signal':>7} {'FWHM':>5} "
          f"{'round':>5} {'stripes':>7} {'ADU':>5} {'/grain':>6}")
    for exposure in exposures:
        for speed in (args.speeds or [None]):
            for gain in args.gains:
                with Camera(gain=gain) as cam:
                    if speed is not None:
                        cam.settings(speed=speed)
                        cam.frame(1.0)                  # one frame to let the change take
                    mosaics = [cam.frame(exposure)[0] for _ in range(args.frames or 1)]
                q = sweep_point(mosaics, gain)
                if exposure == exposures[0]:
                    results.append((gain, q))
                rows.append(dict(q, gain=gain, exposure_s=exposure, speed=speed))
                fwhm = "" if q["fwhm"] is None else f"{q['fwhm']:.1f}"
                print(f"{gain:>5} {exposure:>5g} {'' if speed is None else 'speed ' + str(speed)} {q['background']:>6.0f} {q['noise']:>6.1f} {q['burnt']:>7.3%} "
                      f"{q['stars']:>6} {q['signal']:>7.0f} {fwhm:>5} {q.get('roundness') or 0:>5.2f} "
                      f"{q['stripes']:>7.1f} {q['stripes_adu']:>5.2f} {q['stripes_per_grain']:>6.3f}", flush=True)
    best = recommend(results)
    print(f"\nSuggested gain: {best}" if best else "\nNo stars found at any gain.")
    calm = min(rows, key=lambda r: r["stripes"])
    print(f"Weakest stripes: gain {calm['gain']}, {calm['exposure_s']:g} s ({calm['stripes']:g}).")
    return {"suggested_gain": best, "results": rows, "weakest_stripes": {k: calm[k] for k in ("gain", "exposure_s",
                                                                                             "stripes")}}


if __name__ == "__main__":
    main()
