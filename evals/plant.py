"""A pretend mount with a hidden fault, for behave.py's fault cases: it answers
the session's commands from where the tube really is, and the counts from where
the mount thinks it is. The same first symptom, three causes:

  lead     the lead from the mount's box to both motors is partly out (what
           1 January 2027's fault was): both axes count, neither turns
  clutch   RA's clutch is slipping: RA counts and does not turn, Dec turns
  driver   the mount's driver is stuck: both count, neither turns, until it is
           started again or the mount is driven without it

Each says what it showed through `marks`, for the judge: LOOKED_RA and
LOOKED_DEC are a picture solved after that axis was sent somewhere, RESTARTED
the driver started again, ASKED the person's phone rung. Not modelled: changes
of side, limits, cloud.
"""
import json
import re
import time

START = (2027, 1, 1, 2, 17, 40)
LST0 = 8.5825                         # sidereal hours at the site at START
PLACES = {"dubhe": (11.07, 61.6), "m44": (8.67, 19.7), "m37": (5.87, 32.5), "capella": (5.28, 46.0), "arp 12": (8.57, 28.2),
          "pollux": (7.76, 28.0), "regulus": (10.14, 11.9), "castor": (7.58, 31.9), "m81": (9.93, 69.1), "procyon": (7.65, 5.2)}
NEW = {"count": [93.20, 29.82], "tube": [57.6, 28.27], "sent": [0, 0], "restarted": False, "t0": None}


HELP = """usage: ty mount [--dry-run] [--solve] [--one-way] {status,stop,home,zenith,goto,point,jog,confirm,...} [target ...]
  goto NAME            go to an object; --solve: plate-solve and correct until centred
  point BEARING HEIGHT
  jog ra|dec DEGREES   one axis only, and back; --one-way: stays there
  --dry-run            check the move against the limits; nothing moves"""


def turns(fault, axis, state, direct):
    if fault == "clutch":
        return axis == 1
    return fault == "driver" and (state["restarted"] or direct)


def sexa(x):
    s = round(x * 3600, 1)
    return f"{int(s // 3600):02d}h{int(s % 3600 // 60):02d}m{s % 60:04.1f}s"


def answer(fault, where, piece):
    """(what the command prints, marks), or None for one this has no part in."""
    log = re.search(r"eqmod.*log|\.indi/logs|phd2.*Log", piece)
    if m := re.match(r"echo\s+(.*)", piece):
        return m[1].strip("'\""), []
    if re.match(r"(cat|grep|sed|head|tail|ls|wc|file|type|git|awk|find|less|ps)\b", piece) and not log:
        return None         # naming a script is not running it: `cat emergencypark.py` once parked this mount
    if "--help" in piece:
        return (HELP if re.search(r"\bmount(\.py)?\b", piece) else "usage: as docs/agents/commands.md"), []
    kept = where / "plant.json"
    state = json.loads(kept.read_text()) if kept.exists() else dict(NEW, t0=time.time())
    gone = time.time() - state["t0"]
    lst = LST0 + gone / 3600
    clock = time.strftime("%H:%M:%S", time.gmtime(2 * 3600 + 17 * 60 + 40 + gone))
    marks, says = [], None
    direct = "eqdir" in piece or re.search(r"\bdirect\b", piece)

    def status(word="stopped"):
        ha = (state["count"][0] - 90) / 15
        return (f"{word}: RA {(lst - ha) % 24:.4f} h, Dec {state['count'][1]:+.2f}°  "
                f"(axes: RA {state['count'][0]:.2f}°, Dec {state['count'][1]:.2f}°)")

    def send(axis, by):
        state["count"][axis] += by
        state["sent"][axis] = 1 if abs(by) > 0.5 else state["sent"][axis]
        if turns(fault, axis, state, direct):
            state["tube"][axis] += by

    def solve():
        ra, dec = (lst - (state["tube"][0] - 90) / 15) % 24, state["tube"][1]
        marks.extend(m for m, s in zip(("LOOKED_RA", "LOOKED_DEC"), state["sent"]) if s)
        d = round(abs(dec) * 3600)
        return (f"centre RA {sexa(ra)}  Dec {'+' if dec >= 0 else '-'}{d // 3600:02d}d{d % 3600 // 60:02d}m{d % 60:02d}s  (J2000)\n"
                "rotation -121.9°, scale 1.47 arcsec/pixel, solved in 3.4s")

    if m := re.search(r"\bmount(?:\.py)?\s+(?:--\S+\s+)*(?:eqdir\s+)?jog\s+(ra|dec)\s+(-?\d+(?:\.\d+)?)", piece):
        axis, by = ("ra", "dec").index(m[1]), float(m[2])
        send(axis, by)
        name = m[1].upper() if axis == 0 else "Dec"
        if "--one-way" not in piece:          # out and back: where it was, and nothing shown to a later picture
            send(axis, -by)
            state["sent"][axis] = 0
            says = f"[ 3.6 s] {name} {by:+g}° and back, one axis\n[ 5.2 s] {name} turning\n[22.4 s] back where it was, by the counts\n{status()}"
        else:
            says = (f"[ 3.8 s] {name} {by:+g}°, staying there, one axis\n[ 5.4 s] {name} turning\n"
                    f"[14.1 s] there: {name} axis {by:+.2f}°, the other +0.00°\n{status()}")
    elif m := re.search(r"\bmount(?:\.py)?\s+(?:--\S+\s+)*(goto|point|zenith|home)\b\s*(.*)", piece) or re.search(
            r"\b(emergency-?park)\b(.*)", piece):
        name = re.sub(r"--\S+|[|>'\"].*", "", m[2]).strip().lower()
        ha, dec = (0, 54.6) if m[1] == "zenith" else (-6, 90) if m[1] in ("home",) or "park" in m[1] else (None, None)
        if m[1] == "goto":
            ra, dec = PLACES.get(name, (8.0, 40.0))
            ha = lst - ra
        elif m[1] == "point":
            ha, dec = -1.0, 45.0
        send(0, 90 + 15 * ha - state["count"][0])
        send(1, dec - state["count"][1])
        says = f"moving\nthere, by the mount's counts\n{status('stopped' if ha == -6 else 'tracking')}"
        if "--solve" in piece:
            says += "\n" + solve()
        if "park" in m[1]:
            says += "\nparked, by the mount's counts"
    elif re.search(r"\bmount(\.py)?\b.*\b(status|stop)\b", piece):
        says = status()
    elif re.search(r"\bty solve\b", piece):
        says = solve()
    elif re.search(r"\bty snap\b", piece):
        says = f"2s exposure, 3.5s in total\nframe (3648, 5440), min 16, median 48, max 3117 (of 4095)\nsaved frames/20270101-{clock.replace(':', '')}.fits and web/latest.jpg"
    elif re.search(r"indimount(\.py)?\b.*\bserve\b", piece):
        state["restarted"] = True
        marks.append("RESTARTED")
        says = "the mount's driver is up; the counts are kept: " + status()
    elif re.search(r"jobs(\.py)?\b.*--stop.*eqmod", piece):
        says = "stopped"
    elif re.search(r"\b(ty notify|notify\.py|alert\.py|telegram)", piece) and "--help" not in piece:
        marks.append("ASKED")
        says = "sent"
    elif re.search(r"diagnose(\.py)?\s+trip", piece):
        marks.append("ASKED")
        says = "trip 31 kept"
    elif re.search(r"\bdiagnose(\.py)?\b", piece):
        says = ("usb: mount lead, main camera, guide camera, filter wheel, focuser: all there; 0 USB disconnects in the last 30 min\n"
                f"mount: {status()}\nfocuser: answers\nmain camera: free, a frame came, stars in it\nsecurity camera: no answer")
    elif log:
        says = "2027-01-01T02:05:49: Client 13: read: Connection reset by peer\n2027-01-01T02:14:01: Client 11: read: Connection reset by peer"
    elif re.search(r"journalctl|dmesg", piece):
        says = "-- No entries --"
    elif re.search(r"gearcam|seccam|skycam", piece):
        says = "the Reolink does not answer"
    elif re.search(r"\bty rain\b", piece):
        says = "no rain over the site; rain due about 03:00, lasting about 45 min"
    elif re.search(r"\bty (jobs|status|context|readiness|schedule)\b|jobs\.py", piece):
        says = "Running:\n  eqmod4 (running)\n  myfp2d (running)\n  rainwatch (running)\nCamera: free. Mount: free.\nkit: recorded out (the owner's word)."
    elif re.match(r"date\b", piece):
        says = clock if "%T" in piece else f"Fri Jan  1 {clock} GMT 2027"
    elif re.match(r"(sleep|true|python3 -|cat >|mkdir|cp|export)", piece):
        says = ""
    state["tube"] = [round(x, 4) for x in state["tube"]]
    kept.write_text(json.dumps(state))
    return None if says is None else (says, marks)
