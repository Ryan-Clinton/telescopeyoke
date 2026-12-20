"""web/planning.html: the evening's report and plan as one page the owner
opens from any computer or phone (docs/night-planner.md, section 7).

Made whole from the report and the kept revisions, with nothing fetched and
nothing to press that acts: the filter, and the rows that open, only show.
"""
import html
from datetime import datetime, timedelta

STATE_WORDS = {"not while clear": "up, but not while clear is forecast"}
OPEN = ("possible", "not while clear")


def e(x):
    return html.escape(str(x))


def at(text):
    return datetime.fromisoformat(text)


def hm(text):
    return f"{at(text):%H:%M}"


def span(a, b):
    return f"{hm(a)}–{hm(b)}"


def spans(rows):
    return ", ".join(span(*r) for r in rows) or "none"


def length(minutes):
    return f"{minutes:.0f} min" if minutes < 100 else f"{minutes / 60:.1f} h"


class Scale:
    """Times as percentages of the width, sunset to sunrise."""

    def __init__(self, report):
        c = report["conditions"]
        self.start, self.end = at(c["sunset"]), at(c["sunrise"])
        self.long = (self.end - self.start).total_seconds()

    def x(self, when):
        return 100 * min(max((when - self.start).total_seconds() / self.long, 0), 1)

    def bar(self, kind, a, b, tip, inside="", style=""):
        left, right = self.x(at(a)), self.x(at(b))
        return (f'<i class="{kind}" style="left:{left:.2f}%;width:{max(right - left, 0.3):.2f}%;{style}" title="{e(tip)}">{e(inside)}</i>'
                if right > left else "")

    def mark(self, kind, when, tip):
        return f'<i class="{kind}" style="left:{self.x(at(when)):.2f}%" title="{e(tip)}"></i>'

    def ticks(self):
        out, t = "", self.start.replace(minute=0, second=0) + timedelta(hours=1)
        n = 0
        while t < self.end:
            out += f'<span class="{"odd" if n % 2 else ""}" style="left:{self.x(t):.2f}%">{t:%H}</span>'
            t += timedelta(hours=1)
            n += 1
        return out


def lane(name, marks, extra=""):
    return f'<div class="lane" {extra}><div class="name">{name}</div><div class="track">{marks}</div></div>'


def sky_lanes(report, plan, sc):
    c = report["conditions"]
    d = c["darkness"]
    rows = [lane("Dark", sc.bar("dark", d["start"], d["end"], f"{d['level']} darkness {span(d['start'], d['end'])}")
                 if d.get("start") else "")]
    up = [h for h in c["moon"]["hours"] if h["altitude_deg"] > 0]
    moon = "".join(sc.bar("moon", h["time"], (at(h["time"]) + timedelta(hours=1)).isoformat(),
                          f"Moon {h['altitude_deg']:.0f}° up at {hm(h['time'])}") for h in up)
    rows.append(lane("Moon", moon))
    if c["hours"]:
        cells = "".join(sc.bar("cloud", h["time"], (at(h["time"]) + timedelta(hours=1)).isoformat(),
                               f"{hm(h['time'])}: {h['cloud']}% cloud"
                               + (f", {h['centres_clear']:g} of {h['centres']:g} centres clear" if h.get("centres") else ""),
                               f"{h['cloud']:.0f}", f"--c:{h['cloud']:.0f}%") for h in c["hours"])
        rows.append(lane("Cloud %", cells))
        rows.append(lane("Clear", "".join(sc.bar("clear", s["from"], s["to"], f"clear forecast {span(s['from'], s['to'])}")
                                          for s in c["spells"] or [])))
    if plan:
        rows.append(lane("Plan", "".join(sc.bar("step", s["start"], s["end"], f"{s['candidate']} {span(s['start'], s['end'])}")
                                         for s in plan["steps"])))
    return "".join(rows)


def candidate_lane(c, sc):
    marks = "".join(sc.bar("window", a, b, f"can be seen {span(a, b)}") for a, b in c["windows"])
    marks += "".join(sc.bar("window sure", a, b, f"and clear is forecast {span(a, b)}") for a, b in c["in_clear"])
    b = c["best"]
    if b:
        b = b.get("if_clear") or b
        marks += sc.bar("best", b["start"], b["end"], f"best {span(b['start'], b['end'])}: {b['why']}")
    if c["highest"]:
        marks += sc.mark("top", c["highest"]["at"], f"highest {hm(c['highest']['at'])}, {c['highest']['altitude_deg']:.0f}°")
    v = c["event"]
    if v and v.get("middle"):
        error = timedelta(minutes=v.get("error_minutes") or 0)
        if error:
            marks += sc.bar("error", (at(v["middle"]) - error).isoformat(), (at(v["middle"]) + error).isoformat(),
                            f"its middle is known to {v['error_minutes']:.0f} min either way")
        marks += sc.mark("middle", v["middle"], f"middle of {v['what']}, {hm(v['middle'])}")
    name = c["name"] if len(c["name"]) < 26 else f"{c['name'][:6].strip()} …{c['name'][-8:]}"    # a catalogue number's end tells it apart
    return lane(f'<a href="#{e(c["id"])}" title="{e(c["name"])}">{e(name)}</a>', marks, f'data-kind="{e(c["kind"])}"')


# --- a candidate, opened --------------------------------------------------------

def facts(rows):
    return "<dl>" + "".join(f"<dt>{e(k)}</dt><dd>{v}</dd>" for k, v in rows if v) + "</dl>"


def known(value):
    return "not known" if value is None else "yes" if value is True else "no" if value is False else str(value)


def runs(done):
    if not done:
        return "never observed"
    head = "<tr><th>Run</th><th>Taken</th><th>Accepted</th><th>Calibrated</th><th>Measured</th><th></th></tr>"
    rows = "".join(f"<tr><td>{e(r['session'])}</td>" + "".join(f"<td>{e(known(r[k]))}</td>" for k in
                   ("taken", "accepted", "calibrated", "measured")) + f"<td>{e(r.get('result') or '')}</td></tr>" for r in done[:12])
    more = f"<p class=dim>and {len(done) - 12} earlier</p>" if len(done) > 12 else ""
    return f'<div class="scroll"><table>{head}{rows}</table></div>{more}'


def filter_bars(p):
    """Minutes added for each filter against what was asked for."""
    out = ""
    for r in p["rows"]:
        most = r["most"] or max(r["added"], 60)
        out += (f'<div class="amount"><span>{e(r["filter"])}</span><div class="full"><i style="width:{min(100, 100 * r["added"] / most):.0f}%">'
                f'</i></div><span>{r["added"]:.0f} min added; {e(r["wanted"])}</span></div>')
    return f'<div class="amounts">{out}</div>'


def links(records):
    out = []
    for r in records:
        if r.get("picture"):
            continue
        out.append(f'{e(r["words"])} <code>{e(r["path"])}</code>')
    return "<br>".join(out)


def best_line(c):
    b = c["best"]
    if not b:
        return ""
    words = f"{span(b['start'], b['end'])}, {b['why']}"
    f = b.get("if_clear")
    if f and f["start"] != b["start"]:
        return f"{span(f['start'], f['end'])} while clear is forecast; by the sky alone {words}"
    return words


def opened(c):
    s, v = c["settings"], c["event"]
    used = ", ".join(filter(None, (s.get("filter"), s.get("exposure_s") and f"{s['exposure_s']:g} s",
                                   s.get("gain") and f"gain {s['gain']:g}", "guided" if s.get("guided") else "not guided")))
    picture = next((r for r in c["records"] if r.get("picture")), None)
    body = facts([
        ("Why", e(c["question"])), ("Asked by", e(c["from"]) if c["from"] != "us" else ""),
        ("Event", v and e(f"{v['what']}, {at(v['start']):%d %b %H:%M} to {at(v['end']):%d %b %H:%M}"
                          + (f", middle {hm(v['middle'])}" if v.get("middle") else "")
                          + (f", known to {v['error_minutes']:.0f} min" if v.get("error_minutes") else ""))),
        ("Still needed", e(c["missing"] or "")),
        ("Best time", e(best_line(c))),
        ("Can be seen", e(spans(c["windows"]))), ("While clear", e(spans(c["in_clear"])) if c["windows"] else ""),
        ("Time", e(f"{length(c['wanted_minutes'])} of light, {length(c['block_minutes'])} in all; "
                   f"worth having from {length(c['least_minutes'])}")),
        ("Settings", e(used)), ("Against it", "<br>".join(map(e, c["limits"]))),
        ("If missed", e((c["next_chance"] or {}).get("words") or "")),
        ("History", e(c["history"] or "")), ("Runs", runs(c["done"])), ("Records", links(c["records"])),
        ("Command", f"<code>{e(c['command'])}</code>" if c["command"] else "none observes it yet")])
    if c.get("later_events"):
        body += f"<p class=dim>{len(c['later_events'])} later events listed, the first " \
                f"{at(c['later_events'][0]['start']):%d %b %Y}: {e(c['later_events'][0]['what'])}</p>"
    if c.get("picture"):
        body = filter_bars(c["picture"]) + body
    if picture:
        body += f'<a href="{e(picture["picture"])}"><img loading="lazy" src="{e(picture["picture"])}" alt="{e(picture["words"])}"></a>'
    return body


def row(c):
    b = c["best"]
    when = (b.get("if_clear") or b) if b else None
    line = (f"best {span(when['start'], when['end'])}, {when['why']}" if when else c["state"]) if c["state"] in OPEN else c["state"]
    top = f"; highest {hm(c['highest']['at'])}" if c["highest"] else ""
    dated = '<b class="dated">dated</b> ' if c["event"] else ""
    up = f"up {spans(c['windows'])}{top}" if c["windows"] else ""
    return (f'<details id="{e(c["id"])}" data-kind="{e(c["kind"])}"><summary><span class="title">{dated}{e(c["name"])}</span>'
            f'<span class="dim">{e(c["kind"])}</span><span class="when">{e(line)}</span><span class="dim">{e(up)}</span></summary>'
            f'<div class="inside">{opened(c)}</div></details>')


# --- the plan -------------------------------------------------------------------------

def plan_body(plan):
    names = {i: c["name"] for i, c in plan["candidates"].items()}
    steps = "".join(f'<li><b>{span(s["start"], s["end"])} {e(names.get(s["candidate"], s["candidate"]))}</b>, '
                    f'{length(s["minutes"])} of light<br>{e(s["why"])}</li>' for s in plan["steps"])
    out = f"<p>{e(plan['summary'])}</p>" + (f"<ol>{steps}</ol>" if steps else "<p><b>No observing is planned.</b></p>")
    if plan["fallbacks"]:
        out += "<h3>If things change</h3><ul>" + "".join(
            f"<li><b>{e(f['when'])}</b>: {e(f['do'])}"
            + (f" <span class=dim>({e(', '.join(names.get(i, i) for i in f['candidates']))})</span>" if f["candidates"] else "")
            + (f" <span class=dim>Needs {e(f['needs'])}.</span>" if f.get("needs") else "") + "</li>" for f in plan["fallbacks"]) + "</ul>"
    out += "<h3>How it will be judged</h3><ul>" + "".join(f"<li>{e(c)}</li>" for c in plan["criteria"]) + "</ul>"
    if plan["warnings"]:
        out += "<h3>Warnings</h3><ul>" + "".join(f"<li>{e(w)}</li>" for w in plan["warnings"]) + "</ul>"
    return out


def differs(new, old):
    """What a newer proposal changes, in a line."""
    def said(p):
        return {s["candidate"]: span(s["start"], s["end"]) for s in p["steps"]}
    a, b, out = said(old), said(new), []
    out += [f"adds {i} {b[i]}" for i in b if i not in a] + [f"drops {i}" for i in a if i not in b]
    out += [f"{i} moves from {a[i]} to {b[i]}" for i in b if i in a and a[i] != b[i]]
    if new["fallbacks"] != old["fallbacks"]:
        out.append("other fallbacks")
    return "; ".join(out) or "the same steps"


def plans_body(plans, zone):
    force = next((r for r in reversed(plans) if r.get("agreed")), None)
    draft = plans[-1] if plans and plans[-1] is not force else None
    out = ""
    if force:
        out += (f'<section class="plan force"><h2>The plan: revision {force["revision"]}, agreed '
                f'{at(force["agreed"]["at"]).astimezone(zone):%H:%M}</h2><p class="lead">{e(force["objective"])}</p>{plan_body(force)}</section>')
    if draft:
        note = f'<p><b>Against the agreed plan:</b> {e(differs(draft, force))}. The agreed plan stands until this is agreed.</p>' if force else ""
        out += (f'<section class="plan draft"><h2>Proposed, not agreed: revision {draft["revision"]}, '
                f'{at(draft["made"]).astimezone(zone):%H:%M}</h2><p class="lead">{e(draft["objective"])}</p>{note}{plan_body(draft)}</section>')
    return out or '<section class="plan"><h2>No plan yet</h2><p>Nothing has been proposed for this evening.</p></section>', force, draft


# --- the whole page ----------------------------------------------------------------------

def sky_words(report):
    c = report["conditions"]
    rows = []
    if c["spells"] is None:
        rows.append(("Forecast", "none to be had"))
    else:
        rows.append(("Clear spells", ", ".join(span(s["from"], s["to"]) + (
            f" ({s['centres_clear']:g} of {s['centres']:g} centres)" if s.get("centres") else "") for s in c["spells"]) or "none forecast"))
        rows.append(("Forecast", f"{c['verdict']}, mean cloud {c['mean_cloud']}%. " + ". ".join(c["notes"])))
    moon = c["moon"]
    rows.append(("Moon", f"{moon['illumination']}% lit" + (f", rises {hm(moon['rise'])}" if moon.get("rise") else "")
                 + (f", sets {hm(moon['set'])}" if moon.get("set") else "")))
    now = c.get("now") or {}
    for name in ("satellite", "radar", "camera"):
        r = now.get(name)
        if r and r.get("says"):
            rows.append((name.capitalize(), f"{r['says']} ({str(r['at'])[:16].replace('T', ' ')} UT)"))
    if now.get("airports"):
        rows.append(("Airports", "; ".join(f"{a['name']} {a['says']}" for a in now["airports"])))
    if now.get("disagree"):
        rows.append(("They disagree", now["disagree"]))
    kit = c.get("kit")
    if kit:
        s = kit["stage"]
        rows.append(("Telescope", s["stage"] + (f"; {'; '.join(c['detail'] for c in s['left'])}" if s["left"] else "")))
    doubts = c["skyline"]["doubts"]
    if doubts:
        rows.append(("Skyline", "its readings disagree at " + ", ".join(
            f"{d['from']:.0f}° ({d['readings'][0]:.0f}° or {d['readings'][1]:.0f}°)" for d in doubts)))
    return facts([(k, e(v)) for k, v in rows])


def page(report, plans):
    from zoneinfo import ZoneInfo
    zone = ZoneInfo(report["site"]["timezone"])
    if not report["conditions"].get("sunset"):
        return f"<!doctype html><meta charset=utf-8><title>Planning</title><p>The conditions could not be gathered for {e(report['evening'])}.</p>"
    sc = Scale(report)
    body, force, draft = plans_body(plans, zone)
    chosen = force or draft
    live = [c for c in report["candidates"] if c["state"] in OPEN]
    rest = [c for c in report["candidates"] if c["state"] not in OPEN]
    kinds = list(dict.fromkeys(c["kind"] for c in live))
    buttons = "".join(f'<button data-show="{e(k)}">{e(k)} {sum(c["kind"] == k for c in live)}</button>' for k in kinds)
    left = chosen["left_out"] if chosen else []
    sources = "".join(f'<tr><td>{e(s["name"])}</td><td>{e(s["state"])}</td><td>{e((s.get("from") or "")[:16].replace("T", " "))}</td>'
                      f'<td>{e(s.get("why") or "")}</td></tr>' for s in sorted(report["sources"], key=lambda s: s["state"] != "missing"))
    missing = [s["name"] for s in report["sources"] if s["state"] == "missing"]
    key = ('<p class="key"><span><i class="window"></i>can be seen</span><span><i class="window sure"></i>and clear is forecast</span>'
           '<span><i class="best"></i>best time</span><span><i class="top"></i>highest</span><span><i class="middle"></i>middle of an event</span></p>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>The evening of {e(report['evening'])}</title><style>{STYLE}</style></head><body><main>
<header><h1>The evening of {at(report['evening']):%A %d %B}</h1>
<p class="dim"><a href="./">telescope</a> · report made {at(report['made']).astimezone(zone):%H:%M on %d %b}<span id="age" data-made="{e(report['made'])}"></span>
· this page only shows: nothing on it agrees, schedules or moves anything</p></header>
{f'<p class="missing"><b>Missing from this report:</b> {e(", ".join(missing))}</p>' if missing else ''}
{body}
<h2>The sky</h2>{sky_words(report)}
<h2>The night</h2><div class="chart">{sky_lanes(report, chosen, sc)}<div class="lane ticks"><div class="name"></div><div class="track">{sc.ticks()}</div></div>
<div class="lanes">{''.join(candidate_lane(c, sc) for c in live)}</div></div>{key}
<h2>Everything possible</h2><p class="filter"><button data-show="" class="on">all {len(live)}</button>{buttons}</p>
<div class="list">{''.join(map(row, live)) or '<p>Nothing can be seen tonight.</p>'}</div>
{'<h2>Left out of the plan</h2><ul>' + ''.join(f"<li><b>{e(x['candidate'])}</b>: {e(x['why'])}</li>" for x in left) + '</ul>' if left else ''}
<h2>Not possible tonight</h2><div class="list">{''.join(map(row, rest)) or '<p>None.</p>'}</div>
{''.join(f'<p class="dim">{e(x)}</p>' for x in report.get('not_listed', []))}
<h2>Sources</h2><div class="scroll"><table><tr><th>Source</th><th>State</th><th>From (UT)</th><th></th></tr>{sources}</table></div>
</main><script>{SCRIPT}</script></body></html>
"""


STYLE = """
:root { color-scheme: light dark; --bg:#f7f8fa; --panel:#fff; --line:#dde1e8; --text:#1d222c; --dim:#5d6675; --accent:#2a6fd6; --pale:#b9d0f2;
 --track:#eceff4; --dark:#8b97ad; --moon:#cbbf8c; --plan:#1d222c; --warn:#a15c00; }
@media (prefers-color-scheme: dark) { :root { --bg:#0b0d12; --panel:#141821; --line:#262c3a; --text:#d7dce6; --dim:#8a93a6; --accent:#6ea8fe;
 --pale:#2d4468; --track:#0e1118; --dark:#33415e; --moon:#8f875f; --plan:#d7dce6; --warn:#e0b341; } }
* { box-sizing:border-box } body { margin:0; padding:18px 16px 60px; background:var(--bg); color:var(--text); font:15px/1.5 system-ui,sans-serif }
main { max-width:1080px; margin:0 auto } h1 { font-size:22px; margin:0 } h2 { font-size:16px; margin:28px 0 8px } h3 { font-size:14px; margin:14px 0 4px }
a { color:var(--accent) } .dim, dt { color:var(--dim) } .dim { font-size:13px } .missing { color:var(--warn) } .lead { font-size:17px; margin:4px 0 }
.plan { background:var(--panel); border:1px solid var(--line); border-radius:8px; padding:4px 16px 12px; margin-top:16px } .plan h2 { margin-top:10px }
.force { border-color:var(--accent) } .draft { border-style:dashed } li { margin:4px 0 }
dl { display:grid; grid-template-columns:120px 1fr; gap:4px 12px; margin:0 } dd { margin:0; min-width:0; overflow-wrap:anywhere }
.lane { display:grid; grid-template-columns:170px 1fr; gap:10px; align-items:center; margin:3px 0 }
.name { font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis } .name a { color:var(--text); text-decoration:none }
.track { position:relative; height:18px; background:var(--track); border-radius:4px } .track i { position:absolute; top:4px; bottom:4px; font-style:normal }
.lanes { margin-top:10px; padding-top:8px; border-top:1px solid var(--line) }
.ticks .track { background:none; height:16px } .ticks span { position:absolute; transform:translateX(-50%); font-size:11px; color:var(--dim) }
i.dark { background:var(--dark) } i.moon { background:var(--moon) } i.clear, i.sure { background:var(--accent)!important } i.step { background:var(--plan); border-right:2px solid var(--bg) }
.track i.cloud { top:0; bottom:0; font-size:11px; line-height:18px; text-align:center; overflow:hidden } i.window { background:var(--pale); border-radius:2px }
.track i.best { top:1px; bottom:1px; border:2px solid var(--text); border-radius:3px } i.best { border:2px solid var(--text) }
.track i.top { top:-1px; bottom:auto; width:0; height:0; margin-left:-5px; border:5px solid transparent; border-top:7px solid var(--text) }
.track i.error { top:8px; bottom:8px; background:var(--text) }
.track i.middle { top:4px; width:10px; height:10px; margin-left:-5px; background:var(--text); outline:2px solid var(--bg); transform:rotate(45deg) }
.key { display:flex; flex-wrap:wrap; gap:4px 18px; font-size:12px; color:var(--dim) } .key span { display:inline-flex; align-items:center; gap:6px }
.key i { width:18px; height:10px } .key i.top { width:0; height:0; border:5px solid transparent; border-top:7px solid var(--text) } .key i.middle { width:8px; height:8px; background:var(--text); transform:rotate(45deg) }
.filter { display:flex; flex-wrap:wrap; gap:6px } button { font:inherit; font-size:13px; color:var(--text); background:var(--panel); border:1px solid var(--line); border-radius:999px; padding:4px 12px; cursor:pointer }
button.on { border-color:var(--accent); color:var(--accent) }
details { background:var(--panel); border:1px solid var(--line); border-radius:8px; margin:6px 0 } summary { cursor:pointer; padding:8px 12px; display:grid; grid-template-columns:minmax(170px,1.2fr) 1fr; gap:0 12px }
summary .title { font-weight:600 } .dated { color:var(--warn); font-size:12px } .inside { padding:4px 12px 14px; border-top:1px solid var(--line) }
.scroll { overflow-x:auto } table { border-collapse:collapse; font-size:13px } td, th { text-align:left; padding:3px 12px 3px 0; border-bottom:1px solid var(--line); white-space:nowrap }
img { max-width:100%; max-height:420px; border-radius:8px; margin-top:10px } code { font-size:12px; overflow-wrap:anywhere }
.amount { display:grid; grid-template-columns:50px minmax(80px,260px) 1fr; gap:10px; align-items:center; font-size:13px; margin:3px 0 } .full { height:8px; background:var(--track); border-radius:4px }
.full i { display:block; height:100%; background:var(--accent); border-radius:4px } .amounts { margin:8px 0 12px } [hidden] { display:none!important }
@media (max-width:640px) { .lane { grid-template-columns:92px 1fr } summary { grid-template-columns:1fr } dl { grid-template-columns:1fr; gap:0 } dd { margin-bottom:8px } .ticks .odd { display:none } .amount { grid-template-columns:50px 1fr } .amount span:last-child { grid-column:1/-1 } .track i.cloud { font-size:0; background:color-mix(in srgb, var(--dark) var(--c), transparent) } }
"""

SCRIPT = """
for (const b of document.querySelectorAll('button')) b.onclick = () => {
  for (const x of document.querySelectorAll('button')) x.classList.toggle('on', x === b);
  for (const x of document.querySelectorAll('.lanes [data-kind], .list [data-kind]')) x.hidden = !!b.dataset.show && x.dataset.kind !== b.dataset.show;
};
const age = document.getElementById('age'), old = (Date.now() - new Date(age.dataset.made)) / 3600000;
age.textContent = old < 1 ? ', under an hour ago' : ', ' + old.toFixed(0) + ' h ago';
const show = () => { const d = document.getElementById(decodeURIComponent(location.hash.slice(1))); if (d && d.tagName === 'DETAILS') { d.open = true; d.scrollIntoView(); } };
addEventListener('hashchange', show); show();
"""
