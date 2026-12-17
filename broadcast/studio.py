"""The stream's layouts with the conversation and the telescope's camera
(docs/stream-upgrade.md): what is said, what the telescope does and what it
sees, one large and the others beside it. `director.main_view` says which is
large; the canvas and the imaging panel's pieces are streamlook.py's.
"""
from PIL import Image

from broadcast import streamlook as look
from broadcast.streamlook import COLOURS, MARGIN_X, MARGIN_Y, PANEL_BOX, STACK_BOX, WIDTH

NAMES = {"typed": "attention", "claude": "accent"}
# What the stream calls readiness.py's checks, in the order the night does them.
CHECKS = {"outside": "Telescope outside", "rain watch": "Rain watch", "clock": "Clock set",
          "camera": "Camera cooled", "focus": "Focus", "polar": "Polar alignment",
          "calibration": "Calibration frames", "schedule": "Tonight's plan"}


def lines_of(c, text, size, width):
    return [row for line in text.split("\n") for row in look.wrapped(c, line, "sans", size, width)]


def transcript(c, talk, rect, size, on="panel"):
    """The conversation in `rect`, the newest page at the foot and as much of
    what came before as there is room for above it."""
    x, y, w, h = rect
    gap, head = int(size * 1.34), int(size * 1.5)
    blocks, entries = [], talk["entries"]
    room = h
    for i, e in enumerate(reversed(entries)):
        rows = lines_of(c, e["text"], size, w)
        high = head + gap * len(rows) + (0 if i == 0 else int(size * 0.8))
        if high > room:
            if i:
                break
            rows = rows[:max(1, (room - head) // gap)]      # one page always fits the boxes there are
            high = room
        room -= high
        blocks.append((e, rows, i == 0))
    top, above = y, None
    for e, rows, newest in reversed(blocks):
        if above and (above["who"], above["at"]) == (e["who"], e["at"]) and e["part"] == above["part"] + 1:
            # The same message going on: its next part, without the name again.
            c.text((x, top), f"part {e['part']} of {e['parts']}", "sans", int(size * 0.68), "secondary", on=on)
            top += head - int(size * 0.4)
        else:
            top = heading(c, e, x, top, size, on)
        for row in rows:
            c.text((x, top), row, "sans", size, "text" if newest else "secondary", on=on)
            top += gap
        top += int(size * 0.8)
        above = e
    return top


def heading(c, e, x, top, size, on):
    name = c.text((x, top), e["name"], "bold", int(size * 0.85), NAMES[e["who"]], on=on)
    note = look.time.strftime("%H:%M", look.time.localtime(e["at"]))
    if e["parts"] > 1:
        note += f" · part {e['part']} of {e['parts']}"
    c.text((name[2] + 14, top + int(size * 0.1)), note, "sans", int(size * 0.68), "secondary", on=on)
    return top + int(size * 1.5)


def picture_in(c, picture, rect, label=None, fill="panel"):
    x, y, w, h = (int(v) for v in rect)
    c.image.paste(look.fit(picture, (w, h), COLOURS[fill]), (x, y))
    if label:
        width = c.measure(label, "bold", 18) + 24
        under = look.plate(c, (x, y, x + width, y + 34), 0.7)
        c.text((x + 12, y + 6), label, "bold", 18, "text", on=under)


def sky_picture(s, stack, single):
    """The picture the sky's own layout would have large, ready to show."""
    shown = single if (s.get("show_latest") or s.get("lucky") or s.get("live") or stack is None) else stack
    if shown is None:
        return None
    small = look.shrunk(shown, STACK_BOX[2:])
    return small if s.get("kind") == "moon" else look.display(small)


def checks(c, found, x, y, width, size=22):
    """How ready the observatory is, from readiness.py."""
    states = {"ok": ("✓", "live", "text"), "NOT": ("○", "secondary", "secondary"),
              "unknown": ("–", "secondary", "secondary")}
    for check in found or []:
        if check["check"] not in CHECKS:
            continue
        mark, colour, words = states.get(check["state"], states["unknown"])
        c.text((x, y), mark, "bold", size, colour, on="panel")
        c.text((x + int(size * 1.5), y), CHECKS[check["check"]], "sans", size, words, on="panel")
        y += int(size * 1.6)
    return y


def title_of(s):
    if s.get("setup"):
        return "GETTING READY FOR TONIGHT"
    if s.get("cloud"):
        return "WAITING FOR THE CLOUD TO CLEAR"
    return "THE MOON" if s.get("kind") == "moon" else (s.get("target") or "BETWEEN TARGETS")


def compose(s, stack=None, single=None):
    """The picture with `s["view"]` ("conversation", "camera" or "map")
    large, and the rest beside it."""
    c = look.Canvas()
    talk, camera, chart, view = s.get("talk"), s.get("camera"), s.get("map"), s["view"]
    if s.get("setup") or s.get("cloud"):
        look.header(c, dict(s, last_age=None))
        c.text((WIDTH - MARGIN_X, MARGIN_Y), "● LIVE", "bold", 22, "live", anchor="ra")
    else:
        look.header(c, s)
    sky = None if s.get("setup") or s.get("cloud") else sky_picture(s, stack, single)
    x, y, w, h = STACK_BOX
    px, py, pw, ph = PANEL_BOX
    c.box((px, py, px + pw, py + ph), "panel", radius=14)
    inner, width, top, foot = px + 28, pw - 56, py + 24, py + ph - 20
    if view == "conversation":
        c.box((x, y, x + w, y + h), "panel", radius=14)
        c.text((x + 40, y + 26), "AT THE TELESCOPE, LIVE", "bold", 22, "secondary", on="panel")
        transcript(c, talk, (x + 40, y + 76, w - 80, h - 100), 32)
        # Beside it, what the telescope is doing or seeing.
        beside = [(p, label) for p, label in ((camera, "THE TELESCOPE"), (sky, "WHAT IT SEES"),
                                              (chart, "CLOUD NOW")) if p is not None]
        if sky is not None and not s.get("moving"):
            beside.sort(key=lambda b: b[0] is not sky)
        if beside:
            high = round(width * 2 / 3)
            picture_in(c, beside[0][0], (inner, top, width, high), beside[0][1])
            if beside[0][0] is camera:
                c.camera_box = (inner, top, width, high)
            top += high + 22
    else:
        if view == "camera":
            picture_in(c, camera, STACK_BOX, "THE TELESCOPE, NOW")
            c.camera_box = STACK_BOX
        else:
            picture_in(c, chart, STACK_BOX, "CLOUD FROM THE SATELLITE · THE RED RING IS THE TELESCOPE")
    top = c.wrap((inner, top), title_of(s), "bold", 28, width, "accent", on="panel") + 10
    if view != "conversation" and talk and talk["recent"]:
        # The panel's foot, under what the programme needs.
        high = min(480, foot - top - 20)
        transcript(c, talk, (inner, foot - high, width, high), 22)
        foot -= high + 20
    if s.get("setup"):
        if foot - top > 200:
            checks(c, s.get("checks"), inner, top, width, 22 if foot - top > 290 else 17)
    elif s.get("cloud"):
        for at, words in (s.get("hopes") or [])[:5]:
            rows = look.wrapped(c, words, "sans", 22, width - 80)
            if top + 30 * len(rows) > foot:
                break
            c.text((inner, top), at, "mono", 20, "secondary", on="panel")
            top = c.wrap((inner + 80, top - 2), words, "sans", 22, width - 80, "text", on="panel") + 10
    else:
        if s.get("programme_words"):
            top = c.wrap((inner, top), s["programme_words"], "sans", 22, width, "secondary", on="panel") + 12
        look.figures(c, s, inner, top, foot)
    look.footer(c, dict(s, last_age=None) if s.get("setup") or s.get("cloud") else s)
    if not s.get("setup"):
        look.headline_band(c, s)
    return c


def vertical(s, sky=None):
    """The phones' picture with the conversation under it: the telescope's
    camera, the sky or the cloud map above, what is being said below."""
    w, h = look.VERTICAL
    c = look.Canvas(w, h)
    c.text((w // 2, 70), "TELESCOPEYOKE · LIVE", "bold", 30, "accent", anchor="ma")
    words = title_of(s)
    size = next((n for n in (64, 54, 46, 40) if c.measure(words, "bold", n) <= w - 100), 34)
    c.text((w // 2, 124), words, "bold", size, "text", anchor="ma")
    camera, chart, talk = s.get("camera"), s.get("map"), s.get("talk")
    if sky is not None and s.get("kind") != "moon":
        sky = look.display(look.shrunk(sky, (1000, 680)))
    if s.get("setup") or s.get("cloud"):
        sky = None
    picture, label = next(((p, label) for p, label in (
        (camera if s["view"] == "camera" or sky is None else None, "THE TELESCOPE, NOW"), (sky, None),
        (chart if s.get("cloud") else None, "CLOUD NOW")) if p is not None), (None, None))
    top = 230
    if picture is not None:
        box = (40, top, w - 80, 680)
        picture_in(c, picture, box, label, "background")
        if picture is camera:
            c.camera_box = box
        top += 680 + 40
    elif s.get("setup") and s.get("checks"):
        top = checks_wide(c, s["checks"], 60, top + 20, w - 120) + 30
    if talk and talk["entries"]:
        transcript(c, talk, (60, top, w - 120, h - 190 - top), 38, on="background")
    elif s.get("setup") and picture is not None:
        checks_wide(c, s.get("checks"), 60, top, w - 120)
    c.text((w // 2, h - 120), "● LIVE", "bold", 34, "live", anchor="ma")
    return c


def checks_wide(c, found, x, y, width):
    c.box((x - 20, y - 16, x + width + 20, y + 4 * 62 + 4), "panel", radius=14)
    wanted = [k for k in found or [] if k["check"] in CHECKS]
    for i, half in enumerate((wanted[:4], wanted[4:])):
        checks(c, half, x + 10 + i * width // 2, y, width // 2, 38)
    return y + 4 * 62


def as_image(array):
    return None if array is None else Image.fromarray(array)


def example_talk(now, question="How is the guiding looking tonight?"):
    """A made-up conversation, for the look only."""
    answer = ("Guiding is steady: 0.8 arcseconds on both axes together, and nothing lost in the last ten minutes.\n"
              "\u2022 I'll carry on with the hydrogen-alpha frames until the target drops below 30 degrees.\n"
              "\u2022 After that the plan moves on to the next galaxy.")
    return {"entries": [{"who": who, "name": name, "at": now - ago, "text": text, "part": 1, "parts": 1, "lively": True}
                        for who, name, ago, text in (
                            ("typed", "Owner", 300, "That's the telescope outside. How does tonight look?"),
                            ("claude", "Claude", 280, "Clear until about two. I'll focus first, then start imaging."),
                            ("typed", "Owner", 40, question), ("claude", "Claude", 20, answer))],
            "reading": True, "lively": True, "recent": True}


def scenes(out, now, talk=None, camera=None, chart=None, stack=None, single=None, say=print):
    """Each of these layouts as OUT/studio-NAME.png and its 9:16 picture, on
    made-up pictures and words unless given."""
    stacked, one = look.example_pictures()
    stack, single = stack or stacked, single or one
    talk = talk or example_talk(now)
    quiet = dict(talk, lively=False, reading=False)
    blank = Image.new("RGB", STACK_BOX[2:], (58, 66, 78))
    camera, chart = camera or blank, chart or blank
    done = [{"check": k, "state": "ok" if i < 5 else "NOT", "detail": ""} for i, k in enumerate(CHECKS)]
    sky = {"kind": "picture", "target": "IC 405", "now": now, "last_age": 20, "exposure": 120, "kept": 62, "captured": 66,
           "combined": 62, "integration_s": 7440, "fwhm_arcsec": 3.1, "programme_words": "deep-sky imaging"}
    ready = {"kind": "cloud", "target": "", "now": now, "setup": True, "checks": done, "talk": talk}
    hopes = [("21:00", "Photograph IC 405"), ("23:30", "Search the Andromeda Galaxy for novae")]
    for name, s in {
            "setup-camera": dict(ready, view="camera", camera=camera),
            "setup-talk": dict(ready, view="conversation", camera=camera),
            "setup-dark": dict(ready, view="conversation"),
            "imaging-talk": dict(sky, view="conversation", talk=talk),
            "imaging-quiet-talk": dict(sky, view="sky", talk=dict(quiet, reading=True)),
            "slewing": dict(sky, view="camera", camera=camera, talk=talk, moving=True),
            "cloud": dict(ready, setup=False, cloud=True, hopes=hopes, view="map", map=chart, talk=quiet)}.items():
        look.compose(s, stack, single).image.save(out / f"studio-{name}.png")
        look.vertical(s, stack).image.save(out / f"studio-{name}-vertical.png")
        say(f"{out / f'studio-{name}.png'}")
