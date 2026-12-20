"""web/planning.html: the agent's written briefing for the evening, with the
figures and our own measurements set beside it (docs/night-planner.md).

The words are the agent's. What is added here is only what can be worked out:
when each target can be seen, how long it takes, our measurements so far.
Nothing is fetched and nothing on the page acts.
"""
import html
import json
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import config


def e(x):
    return html.escape(str(x))


def words(text):
    """A paragraph, with *emphasis* and [links](https://...)."""
    text = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2">\1</a>', e(text))
    return re.sub(r"\*([^*]+)\*", r"<b>\1</b>", text)


def paragraphs(rows):
    return "".join(f"<p>{words(p)}</p>" for p in rows)


def hm(text):
    return f"{datetime.fromisoformat(text):%H:%M}"


def spans(rows):
    return " and ".join(f"{hm(a)} to {hm(b)}" for a, b in rows) or "not tonight"


def length(minutes):
    return f"{minutes:.0f} minutes" if minutes < 100 else f"{minutes / 60:.1f} hours"


# --- our own measurements, drawn ------------------------------------------------

def brightness(field):
    """Every kept measurement of a star (photometry.json): a point a night."""
    import stacking
    rows = []
    for f in sorted((config.DATA / "frames" / stacking.folder_name(field)).glob("*/photometry.json")):
        m = json.loads(f.read_text(encoding="utf-8"))
        if m.get("level") and m.get("quality") in ("good", "doubtful"):
            rows.append((datetime.fromisoformat(m["start"]), m["level"], m["check_scatter"], m["quality"] == "good", m.get("why")))
    if len(rows) < 2:
        return ""
    w, h, left, right, top, foot = 680, 210, 58, 16, 16, 34
    a, b = rows[0][0], rows[-1][0]
    low, high = min(r[1] - r[2] for r in rows) - 0.005, max(r[1] + r[2] for r in rows) + 0.005
    long = max((b - a).total_seconds(), 1)

    def x(t):
        return left + 14 + (w - left - right - 28) * (t - a).total_seconds() / long

    def y(m):
        return top + (h - top - foot) * (m - low) / (high - low)          # brighter is up
    out = ""
    tick = round(low / 0.02 + 0.5) * 0.02
    while tick < high:
        out += f'<line class="grid" x1="{left}" x2="{w - right}" y1="{y(tick):.1f}" y2="{y(tick):.1f}"/><text x="{left - 8}" y="{y(tick) + 4:.1f}" text-anchor="end">{tick:.2f}</text>'
        tick += 0.02
    last = -99
    for t, m, error, good, why in rows:
        tip = f"{t:%d %b}: {m:.3f}, give or take {error:.3f}" + (f" (doubtful: {why})" if not good else "")
        out += (f'<g><title>{e(tip)}</title><line class="error" x1="{x(t):.1f}" x2="{x(t):.1f}" y1="{y(m - error):.1f}" y2="{y(m + error):.1f}"/>'
                f'<circle class="{"good" if good else "doubt"}" cx="{x(t):.1f}" cy="{y(m):.1f}" r="5.5"/></g>')
        if x(t) - last > 48:
            out += f'<text x="{x(t):.1f}" y="{h - 12}" text-anchor="middle">{t.day} {t:%b}</text>'
            last = x(t)
    return (f'<figure><svg viewBox="0 0 {w} {h}" role="img" aria-label="Brightness on each night">{out}</svg>'
            '<figcaption>Our measurements, brighter upwards, in magnitudes. Filled: good. Open: doubtful. '
            'The bars are how far the check stars wandered.</figcaption></figure>')


def light(picture):
    """Minutes stacked in each filter."""
    rows = picture.get("stacked") or {}
    if not rows:
        return ""
    most = max(rows.values())
    bars = "".join(f'<div class="amount"><span>{e(k)}</span><i style="width:{max(1, 62 * v / most):.0f}%"></i><span>{length(v) if v else "none yet"}</span></div>'
                   for k, v in rows.items())
    return f'<figure>{bars}<figcaption>Light in our best stack so far, filter by filter.</figcaption></figure>'


def visits(done):
    """The last few visits, for a patrol."""
    rows = "".join(f"<tr><td>{datetime.strptime(r['session'], '%Y%m%d-%H%M%S'):%-d %b %H:%M}</td><td>{e(r['field'])}</td>"
                   f"<td>{r['accepted'] if r['accepted'] is not None else '?'} of {r['taken']} kept</td></tr>" for r in done[:6])
    return (f'<figure><div class="scroll"><table>{rows}</table></div><figcaption>Our latest visits.</figcaption></figure>') if rows else ""


def evidence(c):
    if c.get("picture"):
        return light(c["picture"])
    if c["kind"] == "patrol":
        return visits(c["done"])
    return brightness(c["field"]) if c.get("field") else ""


# --- a target ------------------------------------------------------------------------

def facts(t, c):
    rows = [("Can be seen", spans(c["windows"]))]
    if c["highest"]:
        rows.append(("Highest", f"{hm(c['highest']['at'])}, {c['highest']['altitude_deg']:.0f}° up"))
    if c["event"]:
        rows.append(("The event", f"{c['event']['what']}, {hm(c['event']['start'])} to {hm(c['event']['end'])}"))
    if t.get("start"):
        rows.append(("Best done", f"{t['start']} to {t['end']}"))
        rows.append(("Exposure", length(t["minutes"])))
    return "<dl>" + "".join(f"<div><dt>{e(k)}</dt><dd>{e(v)}</dd></div>" for k, v in rows) + "</dl>"


def target(t, c):
    pictures = "".join(f'<figure class="photo"><a href="{e(p["file"])}"><img src="{e(p["file"])}" alt="{e(p["caption"])}"></a>'
                       f'<figcaption>{words(p["caption"])}</figcaption></figure>' for p in t.get("pictures", []))
    return (f'<article><h2>{e(t["name"])}</h2><p class="what">{words(t["what"])}</p>{facts(t, c)}{pictures}'
            f'<h3>Why tonight</h3>{paragraphs(t["why"])}<h3>What we have done</h3>{paragraphs(t["previous"])}{evidence(c)}'
            f'<h3>What is still needed</h3>{paragraphs(t["needs"])}</article>')


# --- the night ---------------------------------------------------------------------------

def night(report, brief):
    """Sunset to sunrise on one small strip: cloud by the hour, and the
    recommended targets' times under it."""
    c = report["conditions"]
    start, end = datetime.fromisoformat(c["sunset"]), datetime.fromisoformat(c["sunrise"])
    long = (end - start).total_seconds()

    def x(t):
        return 100 * min(max((t - start).total_seconds() / long, 0), 1)

    def bar(kind, a, b, tip, inside="", style=""):
        return f'<i class="{kind}" style="left:{x(a):.2f}%;width:{max(x(b) - x(a), .5):.2f}%;{style}" title="{e(tip)}">{inside}</i>'
    cloud = "".join(bar("cloud", t, t + timedelta(hours=1), f"{t:%H:%M}: {h['cloud']:.0f}% cloud", f"<b>{h['cloud']:.0f}</b>", f"--c:{h['cloud']:.0f}%")
                    for h in c["hours"] for t in (datetime.fromisoformat(h["time"]),) if t < end)
    rows = [("Cloud, %", cloud)] if cloud else []
    have = {k["id"]: k for k in report["candidates"]}
    from nightplan import moment
    for t in (brief or {}).get("targets", []):
        marks = "".join(bar("seen", datetime.fromisoformat(a), datetime.fromisoformat(b), f"can be seen {hm(a)} to {hm(b)}")
                        for a, b in have[t["candidate"]]["windows"]) if t["candidate"] in have else ""
        if t.get("start"):
            marks += bar("mine", moment(t["start"], report), moment(t["end"], report), f"best done {t['start']} to {t['end']}")
        rows.append((t["name"], marks))
    hour, ticks = start.replace(minute=0, second=0) + timedelta(hours=1), ""
    while hour < end:
        ticks += f'<span style="left:{x(hour):.2f}%">{hour:%H}</span>' if hour.hour % 2 == 0 else ""
        hour += timedelta(hours=1)
    return ('<figure class="night">' + "".join(f'<div class="lane"><span>{e(n)}</span><div>{m}</div></div>' for n, m in rows)
            + f'<div class="lane hours"><span></span><div>{ticks}</div></div><figcaption>Sunset {start:%H:%M} to sunrise {end:%H:%M}. '
            f'Pale: when each can be seen. Solid: when I would do it, given a clear sky.</figcaption></figure>')


def sky_line(c):
    moon, d = c["moon"], c["darkness"]
    out = [f"Dark {hm(d['start'])} to {hm(d['end'])}" if d.get("start") else "No full darkness",
           f"Moon {moon['illumination']}% lit" + (f", sets {hm(moon['set'])}" if moon.get("set") else "")]
    if c["spells"] is not None:
        out.append("clear " + " and ".join(f"{hm(s['from'])} to {hm(s['to'])}" for s in c["spells"]) if c["spells"] else "no clear spell forecast")
    return "; ".join(out) + "."


def others(report, brief):
    """Everything else found, a line each, with the agent's reason where given."""
    told = {t["candidate"] for t in (brief or {}).get("targets", [])}
    why = {x["candidate"]: x["why"] for x in (brief or {}).get("also", [])}
    kinds = {}
    for c in report["candidates"]:
        if c["id"] in told or c["state"] == "done":
            continue
        line = words(why[c["id"]]) if c["id"] in why else e(c["state"] if c["state"] not in ("possible", "not while clear") else c["question"])
        seen = f' <span class="dim">{spans(c["windows"])}</span>' if c["windows"] else ""
        kinds.setdefault(c["kind"], []).append(f'<li><b>{e(c["name"])}</b>{seen}<br>{line}</li>')
    return "".join(f"<h3>{e(k.capitalize())}</h3><ul>{''.join(v)}</ul>" for k, v in kinds.items())


def page(report, brief):
    zone = ZoneInfo(report["site"]["timezone"])
    made = datetime.fromisoformat(report["made"]).astimezone(zone)
    day = datetime.fromisoformat(report["evening"])
    have = {c["id"]: c for c in report["candidates"]}
    c = report["conditions"]
    if not c.get("sunset"):
        return "<!doctype html><meta charset=utf-8><title>Tonight</title><p>Tonight's conditions could not be gathered.</p>"
    if brief:
        # The facts may be newer than the words: a target gone from them is still told, without its figures.
        body = (f'<p class="lead">{words(brief["assessment"])}</p>{paragraphs(brief["night"])}{night(report, brief)}'
                + "".join(target(t, have[t["candidate"]]) if t["candidate"] in have else
                          f'<article><h2>{e(t["name"])}</h2>{paragraphs(t["why"])}</article>' for t in brief["targets"]))
        if brief["changes"]:
            body += "<section><h2>If the night changes</h2>" + "".join(
                f'<h3>{e(x["when"])}</h3><p>{words(x["do"])}</p>' for x in brief["changes"]) + "</section>"
        written = f"Written {datetime.fromisoformat(brief['written']):%H:%M on %d %B}"
    else:
        body, written = f'<p class="lead">The briefing for this evening is not written yet.</p>{night(report, None)}', "No briefing yet"
    missing = [s["name"] for s in report["sources"] if s["state"] == "missing"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Tonight at the observatory, {day.day} {day:%B}</title><style>{STYLE}</style></head><body><main>
<header><h1>Tonight at the observatory</h1><p class="dim">{day:%A} {day.day} {day:%B %Y}. {sky_line(c)}</p></header>
{body}
<section class="others"><h2>What else there is</h2>{others(report, brief)}</section>
<footer class="dim"><p>{written}; figures from {made:%H:%M on %d %B}.{' Could not be read: ' + e(', '.join(missing)) + '.' if missing else ''}
 <a href="./">The telescope now</a></p></footer></main></body></html>
"""


STYLE = """
:root { color-scheme:light dark; --bg:#faf9f6; --text:#22252b; --dim:#666c78; --line:#dddad2; --pale:#c6d5ea; --solid:#24589f; --cloud:#8d95a3; }
@media (prefers-color-scheme:dark) { :root { --bg:#0e1116; --text:#dcdfe5; --dim:#949cab; --line:#2a303b; --pale:#2c405e; --solid:#7fb0f5; --cloud:#7a8291; } }
* { box-sizing:border-box } body { margin:0; background:var(--bg); color:var(--text); font:18px/1.6 Georgia,'Noto Serif',serif }
main { max-width:760px; margin:0 auto; padding:36px 18px 70px } p { margin:0 0 14px } a { color:var(--solid) }
h1 { font-size:34px; line-height:1.2; margin:0 0 6px } h2 { font-size:27px; line-height:1.25; margin:0 0 4px } h3 { font-size:18px; margin:22px 0 4px }
.dim, figcaption, dt { color:var(--dim) } .dim, figcaption, dl, table, .lane, .amount, svg text { font-family:system-ui,sans-serif } .dim { font-size:15px }
.lead { font-size:23px; line-height:1.45; margin:24px 0 18px } article, section { margin-top:48px; padding-top:30px; border-top:1px solid var(--line) } .what { color:var(--dim); margin-bottom:16px }
dl { display:flex; flex-wrap:wrap; gap:12px 30px; margin:0 0 20px } dt { font-size:13px } dd { margin:0; font-size:17px; font-weight:600 }
figure { margin:18px 0 } figcaption { font-size:14px; line-height:1.45; margin-top:8px } .photo img { display:block; width:100%; max-height:520px; object-fit:cover; border-radius:4px }
svg { width:100%; height:auto; display:block } svg text { font-size:12px; fill:var(--dim) } .grid { stroke:var(--line) } .error { stroke:var(--solid); stroke-width:1.5 }
.good { fill:var(--solid) } .doubt { fill:var(--bg); stroke:var(--solid); stroke-width:2 }
.lane { display:grid; grid-template-columns:150px 1fr; gap:12px; align-items:center; font-size:14px; margin:5px 0 } .lane > div { position:relative; height:20px } .lane > span { line-height:1.25 }
.lane i { position:absolute; top:3px; bottom:3px; border-radius:2px; font-style:normal } .lane i.cloud { top:0; bottom:0; border-radius:0; text-align:center; font-size:12px; line-height:20px; background:color-mix(in srgb, var(--cloud) calc(var(--c) * .55), transparent) } .lane i b { font-weight:400 }
.seen { background:var(--pale) } .mine { background:var(--solid) } .hours div span { position:absolute; transform:translateX(-50%); color:var(--dim); font-size:13px }
.amount { display:flex; gap:12px; align-items:center; font-size:15px; margin:6px 0 } .amount > span:first-child { width:44px } .amount i { height:12px; background:var(--solid); border-radius:0 4px 4px 0 }
.scroll { overflow-x:auto } table { border-collapse:collapse; font-size:15px } td { padding:4px 24px 4px 0; border-bottom:1px solid var(--line); white-space:nowrap }
.others { font-size:16px } .others ul { padding-left:18px; margin:6px 0 } .others li { margin:8px 0 } footer { margin-top:48px }
@media (max-width:560px) { body { font-size:17px } h1 { font-size:28px } .lead { font-size:20px } .lane { grid-template-columns:92px 1fr; font-size:12px } .lane i b { display:none } }
"""
