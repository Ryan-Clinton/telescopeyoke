"""Ekos's own log on the stream, as it writes it, while it works (the owner, 26 December 2026).

Read from what ekos.keep_said keeps for the status page. Two things are kept off: a line that could give the site or
this computer away, and the coordinates of anything that is not an ordinary catalogue object (docs/stream-look.md: no
candidate's position is ever shown), so an unknown target's are left out too.
"""
import json
import re
import time

SHOWN_S = 60            # it leaves the picture this long after Ekos's last line
LINES = 9
PRIVATE = re.compile(r"latitude|longitude|\b(lat|lon|long|alt|az)\b|altitude|azimuth|hour angle|sidereal|\bLST\b|\bHA\b ?[:=(]|"
                     r"(^|[\s\"'(=])[~/][\w.]|\\\\|\d+\.\d+\.\d+\.\d+|token|password|\bkey\b", re.IGNORECASE)
PLACE = re.compile(r"(Solution |Telescope |Target |target )?coordinates: RA \([^)]*\) DEC \([^)]*\)|\bRA\b.*|\bDEC\b.*",
                   re.IGNORECASE)
GOING = re.compile(r"Ekos goes to (.+)")


def catalogued(name):
    """Whether `name` is a star, a planet or a catalogue object everyone knows; False for a transient, a star
    another project asked for, a panel, or anything not found."""
    from planning import targets
    import sky
    wanted = name.replace(" ", "").lower()
    return wanted in {s.lower() for s in targets.STARS} or wanted in targets.PLANETS or \
        any(wanted == t["id"].replace(" ", "").lower() for t in sky.load_targets())


def lines(rows, known=catalogued):
    """[(time, words)] fit for the stream, from keep_said's rows, oldest first."""
    out, public = [], False
    for row in rows:
        said = re.sub(r"^(Ekos \w+: )?(\[[^]]*\] |\d{4}-\d\d-\d\dT[\d:]+ )?", r"\1", row["said"]).removeprefix("Ekos ")
        going = GOING.search(row["said"])
        if going:
            public = known(going[1])
        if PRIVATE.search(said):
            continue
        if not public:
            said = PLACE.sub("", said).strip()
        if said:
            out.append((row["at"], said))
        if row["said"].endswith(" s") and "centred" in row["said"]:
            public = False              # that target is done with
    return out


def now_said(now=None):
    """The newest LINES as [("HH:MM:SS", words)] while Ekos is working, else None. Never stops the picture."""
    now = now or time.time()
    try:
        import ekos
        path = ekos.said_file()
        if now - path.stat().st_mtime > SHOWN_S:
            return None
        rows = []
        for line in path.read_text(encoding="utf-8").splitlines()[-300:]:
            try:
                rows.append(json.loads(line))
            except ValueError:
                continue                # half written
        rows = [r for r in rows if now - r["at"] < 3600]
        shown = lines(rows)[-LINES:]
        return [(time.strftime("%H:%M:%S", time.gmtime(at)), said) for at, said in shown] or None
    except Exception:       # noqa: BLE001 - a log for the picture, never a reason for it to stop
        return None
