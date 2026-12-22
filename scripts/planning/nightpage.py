"""web/planning.html: the agent's written briefing for the evening, with a
table of the targets first (docs/night-planner.md).

The words are the agent's. What is added here is only what can be worked out:
when each target can be seen and how long it takes.
Nothing is fetched and nothing on the page acts.
"""
import html
import re
from datetime import datetime
from zoneinfo import ZoneInfo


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


# --- a target ------------------------------------------------------------------------

def grid(heads, rows):
    body = "".join("<tr>" + "".join(f'<td data-head="{h}">{x}</td>' for h, x in zip(heads, r)) + "</tr>" for r in rows)
    return f"<table><thead><tr>{''.join(f'<th>{h}</th>' for h in heads)}</tr></thead><tbody>{body}</tbody></table>"


def schedule(steps):
    """The proposed order of the night, and the Moon at each start."""
    if not steps:
        return ""
    rows = [[f"<b>{s['start']}</b>" + (f" to {s['end']}" if s.get("end") else ""), e(s["name"]), length(s["minutes"]) if s.get("minutes") else "",
             e(s.get("moon", "")), words(s["note"])] for s in steps]
    return ("<section><h2>Proposed schedule</h2>" + grid(["Time", "What", "Exposure", "Moon", "Notes"], rows)
            + '<p class="dim">Each time includes the GoTo and an allowance for lost frames.</p></section>')


def table(targets, have, steps):
    """The night at a glance: the targets, most important first."""
    heads = ["Target", "Can be seen", "Best time", "Proposed", "Exposure", "Why tonight", "Done so far", "Still needed"]
    rows = []
    for t in targets:
        c, mine = have.get(t["candidate"]), [s for s in steps if s.get("candidate") == t["candidate"]]
        best = c and c["best"]
        rows.append([f"<b>{e(t['name'])}</b>", spans(c["windows"]) if c else "?",
                 f"{hm(best['start'])} to {hm(best['end'])}" if best else "?",
                     " and ".join(f"{s['start']} to {s['end']}" for s in mine) or "not tonight", length(sum(s["minutes"] for s in mine)) if mine else "",
                 *(words(t["short"][k]) for k in ("why", "done", "needs"))])
    return grid(heads, rows)


def target(t):
    return (f'<article><h2>{e(t["name"])}</h2><p class="what">{words(t["what"])}</p>'
            f'<h3>Why tonight</h3>{paragraphs(t["why"])}<h3>What we have done</h3>{paragraphs(t["previous"])}'
            f'<h3>What is still needed</h3>{paragraphs(t["needs"])}</article>')


# --- the night ---------------------------------------------------------------------------

def sky_line(c):
    moon, d = c["moon"], c["darkness"]
    out = [f"Dark {hm(d['start'])} to {hm(d['end'])}" if d.get("start") else "No full darkness",
           f"Moon {moon['illumination']}% lit" + (f", sets {hm(moon['set'])}" if moon.get("set") else "")]
    return "; ".join(out) + "."


def others(report, brief):
    """Everything else found, a line each, with the agent's reason where given."""
    told = {t["candidate"] for t in (brief or {}).get("targets", [])}
    why = {x["candidate"]: x["why"] for x in (brief or {}).get("also", [])}
    kinds = {}
    for c in report["candidates"]:
        if c["id"] in told or c["state"] == "done":
            continue
        line = words(why[c["id"]]) if c["id"] in why else e(c["state"] if c["state"] != "possible" else c["question"])
        seen = f' <span class="dim">{spans(c["windows"])}</span>' if c["windows"] else ""
        kinds.setdefault(c["kind"], []).append(f'<li><b>{e(c["name"])}</b>{seen}<br>{line}</li>')
    return "".join(f"<h3>{e(k.capitalize())}</h3><ul>{''.join(v)}</ul>" for k, v in kinds.items())


def warning(why):
    """What has changed since the briefing was written, above everything else."""
    if not why:
        return ""
    return ('<section class="old"><b>This briefing is out of date</b>, and is to be weighed again before it is used.'
            f"<ul>{''.join(f'<li>{e(w[:1].upper() + w[1:])}</li>' for w in why)}</ul></section>")


def page(report, brief, outdated=()):
    zone = ZoneInfo(report["site"]["timezone"])
    made = datetime.fromisoformat(report["made"]).astimezone(zone)
    day = datetime.fromisoformat(report["evening"])
    have = {c["id"]: c for c in report["candidates"]}
    c = report["conditions"]
    if not c.get("sunset"):
        return "<!doctype html><meta charset=utf-8><title>Tonight</title><p>Tonight's conditions could not be gathered.</p>"
    if brief:
        body = (f'<p class="lead">{words(brief["assessment"])}</p>{table(brief["targets"], have, brief["schedule"])}{schedule(brief["schedule"])}'
                f'<section><h2>The night</h2>{paragraphs(brief["night"])}</section>'
                + "".join(target(t) for t in brief["targets"]))
        if brief["changes"]:
            body += "<section><h2>If the night is cut short</h2>" + "".join(
                f'<h3>{e(x["when"])}</h3><p>{words(x["do"])}</p>' for x in brief["changes"]) + "</section>"
        written = f"Written {datetime.fromisoformat(brief['written']):%H:%M on %d %B}"
    else:
        body, written = '<p class="lead">The briefing for this evening is not written yet.</p>', "No briefing yet"
    missing = [s["name"] for s in report["sources"] if s["state"] == "missing"]
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="briefing" content="{e((brief or {}).get('written', ''))}">
<title>Tonight at the observatory, {day.day} {day:%B}</title><style>{STYLE}</style></head><body><main>
<header><h1>Tonight at the observatory</h1><p class="dim">{day:%A} {day.day} {day:%B %Y}. {sky_line(c)}</p></header>
{warning(outdated)}{body}
<section class="others"><h2>What else there is</h2>{others(report, brief)}</section>
<footer class="dim"><p>{written}; figures from {made:%H:%M on %d %B}.{' Could not be read: ' + e(', '.join(missing)) + '.' if missing else ''}
 <a href="./">The telescope now</a></p></footer></main></body></html>
"""


STYLE = """
:root { color-scheme:light dark; --bg:#faf9f6; --text:#22252b; --dim:#666c78; --line:#dddad2; --solid:#24589f; }
@media (prefers-color-scheme:dark) { :root { --bg:#0e1116; --text:#dcdfe5; --dim:#949cab; --line:#2a303b; --solid:#7fb0f5; } }
* { box-sizing:border-box } body { margin:0; background:var(--bg); color:var(--text); font:18px/1.6 Georgia,'Noto Serif',serif }
main { max-width:1080px; margin:0 auto; padding:36px 18px 70px } p { margin:0 0 14px } a { color:var(--solid) }
h1 { font-size:34px; line-height:1.2; margin:0 0 6px } h2 { font-size:27px; line-height:1.25; margin:0 0 4px } h3 { font-size:18px; margin:22px 0 4px }
.dim { color:var(--dim) } .dim, table { font-family:system-ui,sans-serif } .dim { font-size:15px }
.lead { font-size:23px; line-height:1.45; margin:24px 0 18px } article, section { margin-top:48px; padding-top:30px; border-top:1px solid var(--line) } .what { color:var(--dim); margin-bottom:16px }
table { width:100%; border-collapse:collapse; font-size:15px; line-height:1.4; margin:24px 0 } th, td { text-align:left; vertical-align:top; padding:10px 14px 10px 0; border-bottom:1px solid var(--line) }
th { color:var(--dim); font-weight:400; font-size:13px } td:nth-child(-n+5) { min-width:82px } p, .others li { max-width:720px }
.old { margin-top:24px; padding:14px 18px; border:2px solid #c0392b } .old ul { margin:6px 0 0 }
.others { font-size:16px } .others ul { padding-left:18px; margin:6px 0 } .others li { margin:8px 0 } footer { margin-top:48px }
@media (max-width:760px) { body { font-size:17px } h1 { font-size:28px } .lead { font-size:20px } thead { display:none } table, tbody, tr, td { display:block }
  tr { padding:14px 0; border-bottom:1px solid var(--line) } td { border:0; padding:2px 0 } td:nth-child(n+2)::before { content:attr(data-head) ": "; color:var(--dim) } }
"""
