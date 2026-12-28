"""The stream's layouts with the conversation and the telescope's camera
(docs/stream-upgrade.md): what is said, what the telescope does and what it
sees, one large and the others beside it. `director.main_view` says which is
large; the canvas and the imaging panel's pieces are streamlook.py's.
"""
import functools

from PIL import Image

from broadcast import streamlook as look
from broadcast.streamlook import COLOURS, MARGIN_X, MARGIN_Y, PANEL_BOX, STACK_BOX, WIDTH

NAMES = {"typed": "attention", "claude": "accent", "log": "live"}
# What the stream calls readiness.py's checks, in the order the night does them.
CHECKS = {"outside": "Telescope outside", "rain watch": "Rain watch", "clock": "Clock set",
          "camera": "Camera cooled", "focus": "Focus", "polar": "Polar alignment",
          "calibration": "Calibration frames", "schedule": "Tonight's plan"}


LARGE, PANEL_SIZE, PHONE = 32, 24, 44           # the conversation's letters: large, in the side panel, on phones
PANEL_TALK = 500           # its height in the side panel
PHONE_WIDE = (40, 230, 1000, 680)               # the phones' picture, and its height while the talk is what is large
PHONE_SMALL = 540
# The places a page is drawn, width, height and size: what is not yet read fits in every one.
PLACES = ((STACK_BOX[2] - 80, STACK_BOX[3] - 100, LARGE), (PANEL_BOX[2] - 56, PANEL_TALK, PANEL_SIZE),
          (960, look.VERTICAL[1] - 190 - PHONE_WIDE[1] - PHONE_WIDE[3] - 40, PHONE))
_MEASURE = look.Canvas(8, 8)


def lines_of(c, text, size, width):
    """`text` as the rows it is drawn as; a word too long for a row (an
    address, a path) is broken rather than run off the edge."""
    rows = []
    for line in text.split("\n"):
        for row in look.wrapped(c, line, "sans", size, width):
            while c.measure(row, "sans", size) > width:
                n = next(n for n in range(len(row) - 1, 0, -1) if c.measure(row[:n], "sans", size) <= width)
                rows.append(row[:n])
                row = row[n:]
            rows.append(row)
    return rows


@functools.lru_cache(maxsize=2000)
def _rows(text, size, width):
    return len(lines_of(_MEASURE, text, size, width))


def high_of(rows, size, last):
    return int(size * 1.5) + int(size * 1.34) * rows + (0 if last else int(size * 0.8))


def fits(entries):
    """Whether these messages are all on the screen together wherever the
    conversation is drawn, 16:9 and 9:16."""
    return all(sum(high_of(_rows(e["text"], size, w), size, i == len(entries) - 1)
                   for i, e in enumerate(entries)) <= h for w, h, size in PLACES)


def on_show(entries):
    """The newest messages that could be on the 16:9 picture: as many as go in the roomier of its two places."""
    most = 1
    for w, h, size in PLACES[:2]:
        room = h
        for i, e in enumerate(reversed(entries)):
            room -= high_of(_rows(e["text"], size, w), size, i == 0)
            if room < 0 and i:
                break
            most = max(most, i + 1)
    return list(entries[-most:])


def transcript(c, talk, rect, size, on="panel"):
    """The conversation in `rect`, the newest page at the foot and as much of
    what came before as there is room for above it."""
    x, y, w, h = rect
    gap, head = int(size * 1.34), int(size * 1.5)
    blocks, room = [], h
    for i, e in enumerate(reversed(talk["entries"])):
        rows = lines_of(c, e["text"], size, w)
        high = high_of(len(rows), size, i == 0)
        if high > room and i:
            break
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
    if s.get("kind") in ("focus", "polar"):
        return {"focus": "FOCUSING", "polar": "POLAR ALIGNMENT"}[s["kind"]]
    if s.get("parking"):
        return "PARKING THE TELESCOPE"
    if s.get("moving") and s.get("place"):
        return f"MOVING TO {s['place']['name']}".upper()
    if s.get("setup"):
        return "GETTING READY FOR TONIGHT"
    if s.get("cloud"):
        return "WAITING FOR THE SKY TO CLEAR"
    return "THE MOON" if s.get("kind") == "moon" else (s.get("target") or "BETWEEN TARGETS")


SKYLINE_H = 160            # with the side panel's letters


def skyline(c, place, x, y, width, size=18, on="panel"):
    """The horizon all the way round, what stands in front of the sky along
    it, and where the target is: `place` is skyplace.read's."""
    words = f"{place['name']}: {place['alt']:.0f}° up, " + ("behind the skyline" if place["alt"] <= place["top"]
                                                           else "in open sky" if place["tops"] else "")
    c.text((x, y), words.rstrip(", "), "sans", size, "secondary", on=on)
    y, h = y + int(size * 1.6), size * 5
    c.draw.rectangle((x, y, x + width, y + h), fill=COLOURS["raised"])

    def at(az, alt):
        return x + width * az / 360, y + h * (1 - max(0, min(90, alt)) / 90)
    if place["tops"]:
        c.draw.polygon([(x, y + h), *(at(az, top) for az, top in place["tops"]), (x + width, y + h)],
                       fill=COLOURS["muted"])
    px, py = at(place["az"], place["alt"])
    c.draw.ellipse((px - 8, py - 8, px + 8, py + 8), fill=COLOURS["attention"], outline=COLOURS["background"], width=2)
    for i, name in enumerate("NESWN"):
        c.text((x + width * i / 4, y + h + 4), name, "bold", size, "secondary", on=on,
               anchor="la" if i == 0 else "ra" if i == 4 else "ma")
    return y + h + int(size * 1.6) + 12


def guiding_words(s):
    g = (s.get("instruments") or {}).get("guiding")
    if not g:
        return None
    return "GUIDING · star lost" if g["state"] == "lost" or g.get("rms") is None else f"GUIDING · {g['rms']:.2f}″ RMS"


def compose(s, stack=None, single=None):
    """The picture with `s["view"]` ("conversation", "camera" or "map")
    large, and the rest beside it."""
    c = look.Canvas()
    talk, camera, chart, view = s.get("talk"), s.get("camera"), s.get("map"), s["view"]
    card = s.get("setup") or s.get("cloud")
    if card:
        look.header(c, dict(s, last_age=None))
        c.text((WIDTH - MARGIN_X, MARGIN_Y), "● LIVE", "bold", 22, "live", anchor="ra")
    else:
        look.header(c, s)
    sky = None if card else sky_picture(s, stack, single)
    x, y, w, h = STACK_BOX
    px, py, pw, ph = PANEL_BOX
    c.box((px, py, px + pw, py + ph), "panel", radius=14)
    inner, width, top, foot = px + 28, pw - 56, py + 24, py + ph - 20
    if view == "conversation":
        c.box((x, y, x + w, y + h), "panel", radius=14)
        c.text((x + 40, y + 26), "AT THE TELESCOPE, LIVE", "bold", 22, "secondary", on="panel")
        transcript(c, talk, (x + 40, y + 76, w - 80, h - 100), LARGE)
        # Beside it, what the telescope is doing or seeing.
        beside = [(p, label) for p, label in ((camera, s.get("camera_label") or "THE TELESCOPE"), (sky, "WHAT IT SEES"),
                                              (chart, "CLOUD NOW")) if p is not None]
        if sky is not None and not s.get("moving"):
            beside.sort(key=lambda b: b[0] is not sky)
        if beside:
            high = round(width * 2 / 3)
            picture_in(c, beside[0][0], (inner, top, width, high), beside[0][1])
            if beside[0][0] is camera:
                c.camera_box = (inner, top, width, high)
            top += high + 22
    elif view == "camera":
        picture_in(c, camera, STACK_BOX, s.get("camera_label") or "THE TELESCOPE, NOW")
        c.camera_box = STACK_BOX
    else:
        picture_in(c, chart, STACK_BOX, s.get("map_label") or "CLOUD FROM THE SATELLITE · THE RED RING IS THE TELESCOPE")
    top = c.wrap((inner, top), title_of(s), "bold", 28, width, "accent", on="panel") + 10
    if view != "conversation" and talk and talk["recent"]:
        # The panel's foot, under what the programme needs.
        transcript(c, talk, (inner, foot - PANEL_TALK, width, PANEL_TALK), PANEL_SIZE)
        foot -= PANEL_TALK + 20
    place = s.get("place")
    if s.get("moving") and place and foot - top > SKYLINE_H:
        top = skyline(c, place, inner, top, width)
        place = None
    if s.get("setup"):
        if foot - top > 200:
            top = checks(c, s.get("checks"), inner, top, width, 22 if foot - top > 290 else 17) + 14
    elif s.get("cloud"):
        if s.get("note"):
            top = c.wrap((inner, top), s["note"], "sans", 22, width, "secondary", on="panel") + 14
        for at, words in (s.get("hopes") or [])[:5]:
            rows = look.wrapped(c, words, "sans", 22, width - 80)
            if top + 30 * len(rows) > foot:
                break
            c.text((inner, top), at, "mono", 20, "secondary", on="panel")
            top = c.wrap((inner + 80, top - 2), words, "sans", 22, width - 80, "text", on="panel") + 10
    else:
        if s.get("programme_words") and foot - top > 60:
            top = c.wrap((inner, top), s["programme_words"], "sans", 22, width, "secondary", on="panel") + 12
        if guiding_words(s) and foot - top > 40:
            c.text((inner, top), guiding_words(s), "mono", 20, "text", on="panel")
            top += 36
            if foot - top > 110 + look.FIGURE_ROW and s["instruments"]["guiding"]["points"]:
                look.guide_graph(c, s["instruments"]["guiding"], inner, top, width, 90)
                top += 110
        top = look.figures(c, s, inner, top, foot)
    if place and card and foot - top > SKYLINE_H:
        skyline(c, place, inner, top, width)
    look.footer(c, dict(s, last_age=None) if card else s)
    if not s.get("setup"):
        look.headline_band(c, s)
    return c


def vertical(s, sky=None):
    """The phones' picture, led by the same view as the 16:9 one: the
    conversation with a smaller picture over it, or the camera, the cloud map
    or the sky large with what is being said below."""
    w, h = look.VERTICAL
    c = look.Canvas(w, h)
    c.text((w // 2, 70), "TELESCOPEYOKE · LIVE", "bold", 30, "accent", anchor="ma")
    words = title_of(s)
    size = next((n for n in (64, 54, 46, 40) if c.measure(words, "bold", n) <= w - 100), 34)
    c.text((w // 2, 124), words, "bold", size, "text", anchor="ma")
    camera, chart, talk, view = s.get("camera"), s.get("map"), s.get("talk"), s.get("view")
    if s.get("setup") or s.get("cloud"):
        sky = None
    if sky is not None and s.get("kind") != "moon":
        sky = look.display(look.shrunk(sky, PHONE_WIDE[2:]))
    there = {"camera": (camera, s.get("camera_label") or "THE TELESCOPE, NOW"), "map": (chart, s.get("map_short") or "CLOUD NOW"),
             "sky": (sky, "WHAT IT SEES")}
    first = view if view in there else "camera" if s.get("moving") else "sky"
    picture, label = next((there[k] for k in (first, "sky", "map", "camera") if there[k][0] is not None), (None, None))
    x, top, wide, high = PHONE_WIDE
    if view == "conversation":
        high = PHONE_SMALL
    says = talk if talk and talk["entries"] and (talk["recent"] or view == "conversation") else None
    if picture is not None:
        shape = picture.width / picture.height                 # no bars at its sides
        wide = min(wide, round(high * shape))
        box = ((w - wide) // 2, top, wide, min(high, round(wide / shape)))
        picture_in(c, picture, box, label, "background")
        if picture is camera:
            c.camera_box = box
        top += box[3] + 40
    elif s.get("setup") and s.get("checks"):
        top = checks_wide(c, s["checks"], 60, top + 20, w - 120) + 30
    if says:
        transcript(c, says, (60, top, w - 120, h - 190 - top), PHONE, on="background")
    else:
        if s.get("setup") and picture is not None:
            top = checks_wide(c, s.get("checks"), 60, top, w - 120) + 40
        for at, words in (s.get("hopes") or [])[:5] if s.get("cloud") else []:
            if top > h - 420:
                break
            top = c.wrap((60, top), (f"{at}  " if at else "") + words, "sans", 40, w - 120, "text", gap=1.25) + 24
        if s.get("place") and top + SKYLINE_H * 2 < h - 190:
            skyline(c, s["place"], 60, top + 10, w - 120, 30, on="background")
    words = " · ".join(p for p in ("● LIVE", guiding_words(s)) if p)
    c.text((w // 2, h - 120), words, "bold", 34, "live", anchor="ma")
    return c


def checks_wide(c, found, x, y, width):
    c.box((x - 20, y - 16, x + width + 20, y + 4 * 62 + 4), "panel", radius=14)
    wanted = [k for k in found or [] if k["check"] in CHECKS]
    for i, half in enumerate((wanted[:4], wanted[4:])):
        checks(c, half, x + 10 + i * width // 2, y, width // 2, 38)
    return y + 4 * 62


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


def scenes(out, now, talk=None, camera=None, chart=None, stack=None, single=None, say=print, **more):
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
    place = {"name": "IC 405", "az": 95, "alt": 48, "top": 22, "tops": [
        (az, 22 + 14 * (az % 90 > 40) + (30 if 200 < az < 260 else 0)) for az in range(0, 361, 5)]}
    guiding = {"state": "guiding", "rms": 0.82, "ra": 0.6, "dec": 0.56, "points": [
        (i * 4, 0.9 * ((i * 7) % 5 - 2) / 2, 0.8 * ((i * 11) % 7 - 3) / 3) for i in range(140)]}
    sky["instruments"] = {"filter": "Ha", "guiding": guiding}
    hopes = [("21:00", "Photograph IC 405"), ("23:30", "Search the Andromeda Galaxy for novae")]
    for name, s in {
            "setup-camera": dict(ready, view="camera", camera=camera, place=place),
            "setup-talk": dict(ready, view="conversation", camera=camera),
            "setup-dark": dict(ready, view="conversation"),
            "imaging-talk": dict(sky, view="conversation", talk=talk),
            "imaging-quiet": dict(sky, view="sky"),
            "imaging-quiet-talk": dict(sky, view="sky", talk=dict(quiet, reading=True)),
            "slewing": dict(sky, view="camera", camera=camera, talk=talk, moving=True, place=place),
            "parking": dict(sky, view="camera", camera=camera, talk=quiet, moving=True, parking=True),
            "cloud": dict(ready, setup=False, cloud=True, hopes=hopes, view="map", map=chart, talk=quiet),
            "cloud-no-talk": dict(ready, talk=None, setup=False, cloud=True, hopes=hopes, view="map", map=chart,
                                  place=place)}.items():
        s = dict(s, **more)
        look.compose(s, stack, single).image.save(out / f"studio-{name}.png")
        look.vertical(s, stack).image.save(out / f"studio-{name}-vertical.png")
        say(f"{out / f'studio-{name}.png'}")
