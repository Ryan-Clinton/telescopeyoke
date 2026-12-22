#!/usr/bin/env python3
"""The figures for the public Tabby's star research page, built from the
records so the page can be rebuilt as nights come in: Kepler's and TESS's
own light curves, the period windows from keplerwindows.py, our own
photometry from frames/Tabby/starwatch.json, and a marked picture of the
field from one of our stacks.

  ./ty tabbypage [--out FOLDER]     # writes the SVGs, the JPG and figures.json

The page's words are docs/tabby-page.md; this writes only the figures and
the numbers the words quote (figures.json), so a figure is never drawn by
hand. Reads cache/kepler, cache/tess and frames/Tabby; moves nothing.
"""
import argparse
import glob
import json
import sys
from pathlib import Path

import numpy as np

import config
import keplerwindows as kw

SCALE = 1.35                  # every label 35% larger: a 600 px figure is drawn about 350 px wide on a phone
W = 600                       # the site's column is 736 px; narrower keeps labels readable on a phone
FONT = 'font-family="Helvetica,Arial,sans-serif"'
INK, GREY, LIGHT = "#222", "#777", "#ddd"
BLUE, RED, ORANGE, GREEN = "#1f5fa8", "#c0392b", "#d9822b", "#2e8b57"
TABBY = (301.564321, 44.456841)
FIELD_SESSION = "20261205-185242"


class Plot:
    """One SVG chart: data coordinates mapped into a box, with axes."""

    def __init__(self, h, xlim, ylim, left=104, right=20, top=44, bottom=74):
        self.h, self.xlim, self.ylim = h, xlim, ylim
        self.box = (left, top, W - right, h - bottom)
        self.parts = []

    def x(self, v):
        a, b = self.xlim
        return self.box[0] + (v - a) / (b - a) * (self.box[2] - self.box[0])

    def y(self, v):
        a, b = self.ylim
        return self.box[3] - (v - a) / (b - a) * (self.box[3] - self.box[1])

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=17, anchor="start", colour=INK, weight="normal"):
        s = s.replace("&", "&amp;").replace("<", "&lt;")
        size = round(size * SCALE)
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{colour}" '
                 f'font-weight="{weight}" {FONT}>{s}</text>')

    def axes(self, xticks, yticks, xlabel, ylabel, xfmt=str, yfmt=str):
        l, t, r, b = self.box
        self.add(f'<rect x="{l}" y="{t}" width="{r - l}" height="{b - t}" fill="none" stroke="{GREY}"/>')
        for v in xticks:
            X = self.x(v)
            self.add(f'<line x1="{X:.1f}" y1="{b}" x2="{X:.1f}" y2="{b + 6}" stroke="{GREY}"/>')
            self.text(X, b + 30, xfmt(v), 16, "middle", GREY)
        for v in yticks:
            Y = self.y(v)
            self.add(f'<line x1="{l - 6}" y1="{Y:.1f}" x2="{l}" y2="{Y:.1f}" stroke="{GREY}"/>')
            self.add(f'<line x1="{l}" y1="{Y:.1f}" x2="{r}" y2="{Y:.1f}" stroke="#f0f0f0"/>')
            self.text(l - 10, Y + 6, yfmt(v), 16, "end", GREY)
        self.text((l + r) / 2, self.h - 12, xlabel, 17, "middle")
        self.add(f'<text transform="translate(24,{(t + b) / 2:.0f}) rotate(-90)" font-size="{round(17 * SCALE)}" '
                 f'text-anchor="middle" fill="{INK}" {FONT}>{ylabel}</text>')

    def dots(self, xs, ys, colour=INK, r=1.2, opacity=1.0):
        l, t, rr, b = self.box
        out = []
        for a, c in zip(xs, ys):
            X, Y = self.x(a), self.y(c)
            if l <= X <= rr and t <= Y <= b:
                out.append(f'<circle cx="{X:.1f}" cy="{Y:.1f}" r="{r}"/>')
        self.add(f'<g fill="{colour}" fill-opacity="{opacity}">' + "".join(out) + "</g>")

    def line(self, xs, ys, colour=INK, width=1.5, dash=None):
        pts = " ".join(f"{self.x(a):.1f},{self.y(c):.1f}" for a, c in zip(xs, ys))
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.add(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="{width}"{d}/>')

    def band(self, x0, x1, colour, opacity=0.25, y0=None, y1=None):
        l, t, r, b = self.box
        X0, X1 = max(l, self.x(x0)), min(r, self.x(x1))
        T = t if y1 is None else self.y(y1)
        B = b if y0 is None else self.y(y0)
        if X1 > X0:
            self.add(f'<rect x="{X0:.1f}" y="{T:.1f}" width="{max(X1 - X0, 1.2):.1f}" height="{B - T:.1f}" '
                     f'fill="{colour}" fill-opacity="{opacity}"/>')

    def svg(self, title):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{self.h}" '
                f'viewBox="0 0 {W} {self.h}"><title>{title}</title>'
                f'<rect width="{W}" height="{self.h}" fill="#fff"/>' + "".join(self.parts) + "</svg>\n")


def binned(t, f, width):
    """Means in bins of `width` days, so 65,000 points draw as a few thousand."""
    k = np.floor((t - t[0]) / width).astype(int)
    n = np.bincount(k)
    keep = n > 0
    return (np.bincount(k, t)[keep] / n[keep]), (np.bincount(k, f)[keep] / n[keep])


def kepler_figure(t, f):
    p = Plot(330, (120, 1600), (0.76, 1.03))
    bt, bf = binned(t, f, 0.1)
    p.dots(bt, bf, BLUE, 1.1, 0.8)
    p.axes(range(200, 1601, 200), (0.8, 0.85, 0.9, 0.95, 1.0), "Days since 1 Jan 2009 (BKJD)",
           "Brightness (1 = normal)", yfmt=lambda v: f"{v:.2f}")
    for day, label in ((792.7, "D792, 16%"), (1519.5, "D1519, 22%")):
        i = np.argmin(np.where(np.abs(t - day) < 3, f, 9))
        p.text(p.x(t[i]) + (8 if day < 1000 else -8), p.y(f[i]) + 5, label, 16,
               "start" if day < 1000 else "end", RED)
    p.text(80, 24, "Kepler, 2009 to 2013", 18, weight="bold")
    return p.svg("Kepler's light curve of Tabby's star, 2009-2013")


def tess_figure():
    from astropy.io import fits
    files = glob.glob(str(Path(config.DATA) / "cache" / "tess" / "mastDownload" / "TESS" / "*s0015*" / "*_lc.fits"))
    if not files:
        return None, None
    d = fits.getdata(files[0], 1)
    ok = np.isfinite(d["PDCSAP_FLUX"]) & (d["QUALITY"] == 0)
    t, fl = d["TIME"][ok], d["PDCSAP_FLUX"][ok]
    mid = kw.T0 - 2457000.0
    near = np.abs(t - mid) < 4
    out = (np.abs(t - mid) > 0.7) & near
    fl = fl / np.median(fl[out])
    p = Plot(330, (-4, 4), (0.9835, 1.006))
    bt, bf = binned(t[near] - mid, fl[near], 1 / 24)
    p.dots(t[near] - mid, fl[near], GREY, 0.9, 0.35)
    p.dots(bt, bf, BLUE, 2.6)
    half = kw.DURATION / 2
    p.line([-4, -half, -half, half, half, 4], [1, 1, 1 - kw.DEPTH, 1 - kw.DEPTH, 1, 1], RED, 1.6, "6 4")
    p.axes(range(-4, 5), (0.985, 0.99, 0.995, 1.0, 1.005), "Days from the middle (3 Sep 2019)",
           "Brightness (1 = normal)", yfmt=lambda v: f"{v:.3f}")
    p.text(80, 24, "TESS, September 2019: the transit", 18, weight="bold")
    p.text(p.x(0.65), p.y(0.9885), "1.1%, 21 h box", 16, "start", RED)
    p.text(p.x(0.65), p.y(0.9865), "hourly means", 16, "start", BLUE)
    depth = 1 - float(np.mean(fl[near][np.abs(t[near] - mid) < half / 2]))
    return p.svg("TESS sector 15 light curve round the proposed transit"), round(depth * 100, 2)


def window4_figure(t, f, e):
    centre = kw.T0 - kw.BKJD - 2 * 1345.648
    near = np.abs(t - centre) < 3.5
    tt, ff = t[near] - centre, f[near]
    p = Plot(340, (-3.5, 3.5), (0.984, 1.004))
    p.band(-kw.DURATION / 2, kw.DURATION / 2, ORANGE, 0.12)
    p.dots(tt, ff, BLUE, 2.0)
    m = kw.measure(t, f, e, centre)
    side = (np.abs(tt) > kw.DURATION / 2 + kw.BASE[0]) & (np.abs(tt) < kw.DURATION / 2 + kw.BASE[1])
    fit = np.polyfit(tt[side], ff[side], 1)
    p.line([-3.5, 3.5], np.polyval(fit, [-3.5, 3.5]), GREEN, 1.6, "6 4")
    half = kw.DURATION / 2
    base = np.polyval(fit, 0)
    p.line([-half, -half, half, half], [base, base - kw.DEPTH, base - kw.DEPTH, base], RED, 1.6, "6 4")
    p.axes(range(-3, 4), (0.985, 0.99, 0.995, 1.0), "Days from the earlier pass (P = 1345.648 d)",
           "Brightness", yfmt=lambda v: f"{v:.3f}")
    p.text(80, 24, "Window 4: Kepler's shallow dip, April 2012", 18, weight="bold")
    p.text(p.x(0.6), p.y(0.9856), "1.1% transit", 16, "start", RED)
    p.text(p.x(0.6), p.y(0.9874), "fitted line", 16, "start", GREEN)
    return p.svg("Kepler's flux at window 4's earlier pass"), m


def gaps_figure(t, f, e, periods):
    """Kepler round the earlier pass at each of several periods, stacked."""
    rows = len(periods)
    p = Plot(70 + 74 * rows, (-3, 3), (0, rows), left=200)
    for i, (per, label) in enumerate(periods):
        c = kw.T0 - kw.BKJD - 2 * per
        near = np.abs(t - c) < 3
        y0 = rows - i - 1
        p.band(-kw.DURATION / 2, kw.DURATION / 2, ORANGE, 0.15, y0 + 0.05, y0 + 0.95)
        ff = (f[near] - 1) / 0.02 + y0 + 0.65
        p.dots(t[near] - c, ff, BLUE, 1.5)
        cov = kw.measure(t, f, e, c)["coverage"]
        p.text(190, p.y(y0 + 0.62), label, 16, "end")
        p.text(190, p.y(y0 + 0.62) + 24, f"{per:.1f} d · {cov:.0%} seen", 14, "end", GREY)
    l, t0, r, b = p.box
    p.add(f'<rect x="{l}" y="{t0}" width="{r - l}" height="{b - t0}" fill="none" stroke="{GREY}"/>')
    for v in range(-3, 4):
        p.text(p.x(v), b + 30, str(v), 16, "middle", GREY)
    p.text((l + r) / 2, p.h - 12, "Days from the earlier pass (shaded: 21 h)", 17,
           "middle")
    p.text(10, 24, "Where Kepler wasn't looking", 18, weight="bold")
    return p.svg("Kepler's coverage at the earlier pass for several open periods")


def windows_figure(windows, lo=1000, hi=1400):
    paper = [(1, 1029.4, 1031.5), (2, 1034.4, 1035.5), (3, 1301.0, 1303.6), (4, 1345.64, 1345.656),
             (5, 1367.3, 1368.3)]
    p = Plot(300, (lo, hi), (0, 3), left=200)
    rows = {"paper": 2.5, "gap": 1.5, "dip": 0.5}
    for n, a, b in paper:
        p.band(a - 0.6 * (b - a < 0.3), b + 0.6 * (b - a < 0.3), RED, 0.85, 2.15, 2.85)
        p.text(p.x((a + b) / 2), p.y(2.95), str(n), 15, "middle", RED)
    for w in windows:
        if lo <= w["from"] <= hi:
            row = rows[w["how"]]
            p.band(w["from"], w["to"] + 0.01, BLUE if w["how"] == "gap" else ORANGE, 0.9, row - 0.35, row + 0.35)
    tess = [(1014, 1094)]
    for a, b in tess:
        p.band(a, b, GREY, 0.12)
        p.text(p.x((a + b) / 2), p.y(0.06), "TESS saw", 14, "middle", GREY)
    p.band(1290, 1400, GREEN, 0.06)
    p.text(p.x(1345), p.y(0.06), "no TESS", 14, "middle", GREEN)
    l, t, r, b = p.box
    p.add(f'<rect x="{l}" y="{t}" width="{r - l}" height="{b - t}" fill="none" stroke="{GREY}"/>')
    for v in range(lo, hi + 1, 100):
        p.text(p.x(v), b + 30, str(v), 16, "middle", GREY)
    for label, y in (("The paper", 2.5), ("Kepler gap", 1.5), ("Kepler dip", 0.5)):
        p.text(190, p.y(y) + 6, label, 16, "end")
    p.text((l + r) / 2, p.h - 12, "Orbital period (days)", 17, "middle")
    p.text(10, 24, "Periods Kepler leaves open", 18, weight="bold")
    return p.svg("Open orbital periods from Kepler, against the paper's windows")


def photometry_figure(nights):
    L = [n for n in nights if n.get("camera") == "183m" and n.get("filter") == "L"]
    days = list(range(len(L)))                       # one column a night, in order
    mags = [n["mag"] for n in L]
    lo, hi = min(min(n["batches"]) for n in L) - 0.012, max(max(n["batches"]) for n in L) + 0.012
    p = Plot(360, (-0.6, len(L) - 0.4), (hi, lo))
    mean = float(np.median(mags))
    p.band(-0.6, len(L) - 0.4, GREEN, 0.18, mean + kw.DEPTH * 1.086 / 2, mean - kw.DEPTH * 1.086 / 2)
    for n, d in zip(L, days):
        xs = d + np.linspace(-0.25, 0.25, len(n["batches"]))
        p.dots(xs, n["batches"], GREY, 3.0, 0.8)
        p.line([d - 0.32, d + 0.32], [n["mag"]] * 2, BLUE, 3)
        p.text(p.x(d), p.y(hi) - 8, f"±{n['scatter'] * 1000:.0f} mmag", 14, "middle", GREY)
    from astropy.time import Time
    names = [Time(n["jd"], format="jd").datetime.strftime("%-d %b") for n in L]
    p.axes(days, np.round(np.arange(np.ceil(lo * 100) / 100, hi, 0.02), 2), "Night (L filter, 183M camera)",
           "Magnitude (fainter down)", xfmt=lambda v: names[v], yfmt=lambda v: f"{v:.2f}")
    p.text(80, 24, "My measurements so far (L)", 18, weight="bold")
    return p.svg("Tabby's star in L on four nights, each batch and the night's median")


def colours_figure(nights):
    bands = {"B": BLUE, "G": GREEN, "R": RED, "L": INK}
    rows = [n for n in nights if n.get("camera") == "183m" and n["session"][:8] in ("20261121", "20261122")]
    p = Plot(300, (-0.5, 3.5), (11.92, 11.76))
    order = ["L", "B", "G", "R"]
    for n in rows:
        i = order.index(n["filter"])
        dx = -0.15 if n["session"].startswith("20261121") else 0.15
        p.line([i + dx] * 2, [n["mag"] - n["scatter"], n["mag"] + n["scatter"]], bands[n["filter"]], 2)
        p.dots([i + dx], [n["mag"]], bands[n["filter"]], 6 if dx < 0 else 5)
    p.axes(range(4), (11.78, 11.82, 11.86, 11.90), "Filter (left 21 Nov, right 22 Nov)",
           "Magnitude", xfmt=lambda v: order[v], yfmt=lambda v: f"{v:.2f}")
    p.text(80, 24, "Four filters, 21 and 22 November", 18, weight="bold")
    return p.svg("Tabby's star in L, B, G and R on 21 and 22 November")


def campaign_figure(windows):
    """The transit windows still ahead, January to May 2027, as dates."""
    from astropy.time import Time
    start = Time("2027-01-01").jd
    rows = []
    for w in windows:
        if w["how"] == "gap" and w["to"] - w["from"] >= 0.5 and 1340 < w["from"] < 1400:
            rows.append(("gap", w))
    p4 = [w for w in windows if w["how"] == "dip" and 1345.4 < w["from"] < 1345.7]
    p = Plot(280, (0, 135), (0, 2), left=124)
    half = kw.DURATION / 2
    for w in p4:
        a, b = (j - start for j in w["next_bjd"])
        p.band(a - half, b + half, RED, 0.9, 1.15, 1.85)
    for _, w in rows:
        a, b = (j - start for j in w["next_bjd"])
        paper5 = 1366 < w["from"] < 1369
        p.band(a - half, b + half, RED if paper5 else BLUE, 0.9, 1.15 if paper5 else 0.15,
               1.85 if paper5 else 0.85)
    l, t, r, b = p.box
    p.add(f'<rect x="{l}" y="{t}" width="{r - l}" height="{b - t}" fill="none" stroke="{GREY}"/>')
    months = [("Jan", 0), ("Feb", 31), ("Mar", 59), ("Apr", 90), ("May", 120)]
    for name, d in months:
        p.add(f'<line x1="{p.x(d):.1f}" y1="{t}" x2="{p.x(d):.1f}" y2="{b}" stroke="{LIGHT}"/>')
        p.text(p.x(d) + 4, b + 30, name, 16, "start", GREY)
    p.text(114, p.y(1.5) + 6, "paper", 15, "end", RED)
    p.text(114, p.y(0.5) + 6, "Kepler only", 15, "end", BLUE)
    p.text((l + r) / 2, p.h - 12, "2027 (half a transit either side included)", 17,
           "middle")
    p.text(10, 24, "The windows still ahead", 18, weight="bold")
    return p.svg("Transit windows in 2027")


def field_picture(out):
    """Our own stack of the field, cropped round Tabby, with Tabby and the
    ten stars nearest it in brightness circled."""
    from astropy.io import fits
    from PIL import Image, ImageDraw, ImageFont
    folder = Path(config.DATA) / "frames" / "Tabby" / FIELD_SESSION
    d = json.loads((folder / "variables-10.json").read_text())
    s = np.array([[np.nan if v is None else v for v in r] for r in d["stars"]], float)
    xy = np.array(d["xy"], float)
    a = np.nan_to_num(fits.getdata(folder / "final.fits").astype(float)[0])
    shift = star_list_shift(a, s, xy)
    j = int(np.nanargmin(np.hypot((s[:, 0] - TABBY[0]) * np.cos(np.radians(TABBY[1])), s[:, 1] - TABBY[1])))
    cx, cy = xy[j] + shift
    half_w, half_h = 700, 470
    x0, y0 = int(max(0, cx - half_w)), int(max(0, cy - half_h))
    crop = a[y0:y0 + 2 * half_h, x0:x0 + 2 * half_w]
    lo, hi = np.percentile(crop, 25), np.percentile(crop, 99.7)
    img = np.clip((crop - lo) / (hi - lo), 0, 1) ** 0.45
    pic = Image.fromarray((img * 255).astype(np.uint8)).convert("RGB")
    draw = ImageDraw.Draw(pic)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 30)
    except OSError:
        font = ImageFont.load_default()
    mags = s[:, 2]
    checks = [i for i in np.argsort(np.abs(mags - mags[j])) if i != j and np.isfinite(mags[i])]
    checks = [i for i in checks if 0 < xy[i, 0] + shift[0] - x0 < 2 * half_w and 0 < xy[i, 1] + shift[1] - y0 < 2 * half_h][:10]
    for i in checks:
        x, y = xy[i] + shift - (x0, y0)
        draw.ellipse((x - 18, y - 18, x + 18, y + 18), outline=(120, 200, 255), width=3)
    x, y = xy[j] + shift - (x0, y0)
    draw.ellipse((x - 30, y - 30, x + 30, y + 30), outline=(255, 170, 60), width=4)
    draw.text((x + 38, y - 50), "Tabby's star", fill=(255, 170, 60), font=font)
    pic.save(out / "field.jpg", quality=90)
    with fits.open(folder / "final.fits") as h:
        exp = h[0].header.get("EXPTIME")
    return {"session": FIELD_SESSION, "checks": len(checks), "exposure_s": exp,
            "arcsec_per_px": round(206.265 * 2.4 * 2 / 675, 2)}


def star_list_shift(a, s, xy):
    """The star list's positions are on the reference frame; the stack is
    offset from it by a few pixels: found by voting bright stars to peaks."""
    from scipy import ndimage
    sm = ndimage.gaussian_filter(a, 2)
    floor = sm[sm < np.percentile(sm, 90)]
    peaks = (sm == ndimage.maximum_filter(sm, 15)) & (sm > np.median(sm) + 20 * np.std(floor))
    py, px = np.nonzero(peaks)
    votes = {}
    for i in np.argsort(s[:, 2])[:60]:
        for X, Y in zip(px, py):
            k = (round(X - xy[i, 0]), round(Y - xy[i, 1]))
            votes[k] = votes.get(k, 0) + 1
    return np.array(max(votes, key=votes.get), float)


def data_files(out, nights, windows):
    """The numbers behind the figures, for anyone to reuse: each night's
    measurement, every batch, and every open period range. No altitude
    goes beside a time (the site's rule for published looks)."""
    import csv
    cols = ["session", "jd", "camera", "filter", "mag", "scatter", "batches", "check_scatter", "check_level",
            "does_not_stand"]
    with open(out / "tabby-nights.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for n in nights:
            w.writerow([n["session"], n["jd"], n.get("camera", "183c"), n.get("filter", "none"), n["mag"],
                        n["scatter"], n["points"], n.get("check_scatter", ""), n.get("check_level", ""),
                        n.get("unvalidated", "")])
    with open(out / "tabby-batches.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["session", "batch", "mag"])
        for n in nights:
            for i, m in enumerate(n["batches"], 1):
                w.writerow([n["session"], i, m])
    with open(out / "tabby-open-periods.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["period_from_d", "period_to_d", "kepler_state", "next_mid_transit_from_bjd",
                    "next_mid_transit_to_bjd", "next_mid_transit_from_utc", "next_mid_transit_to_utc"])
        for x in windows:
            w.writerow([x["from"], x["to"], x["how"], *x["next_bjd"], *x["next_utc"]])


def build(out):
    out.mkdir(parents=True, exist_ok=True)
    t, f, e = kw.light_curve()
    windows = kw.scan(1000, 1400)
    nights = json.loads((Path(config.DATA) / "frames" / "Tabby" / "starwatch.json").read_text())["nights"]
    numbers = {"kepler_points": int(len(t))}
    (out / "kepler.svg").write_text(kepler_figure(t, f))
    svg, depth = tess_figure()
    if svg:
        (out / "tess.svg").write_text(svg)
        numbers["tess_depth_percent_inner_half"] = depth
    svg, m = window4_figure(t, f, e)
    (out / "window4.svg").write_text(svg)
    numbers["window4"] = m
    (out / "gaps.svg").write_text(gaps_figure(t, f, e, [(1302.3, "Window 3"), (1367.8, "Window 5"),
                                                    (1355.3, "1355 d"), (1389.7, "1390 d"),
                                                    (1358.9, "1359 d")]))
    (out / "windows.svg").write_text(windows_figure(windows))
    (out / "photometry.svg").write_text(photometry_figure(nights))
    (out / "colours.svg").write_text(colours_figure(nights))
    (out / "campaign.svg").write_text(campaign_figure(windows))
    numbers["field"] = field_picture(out)
    data_files(out, nights, windows)
    numbers["windows_1000_1400"] = {"gap": sum(w["how"] == "gap" for w in windows),
                                    "dip": sum(w["how"] == "dip" for w in windows),
                                    "wide_gaps": [w for w in windows if w["how"] == "gap" and w["to"] - w["from"] >= 0.5
                                                  and w["from"] > 1290]}
    L = [n for n in nights if n.get("camera") == "183m" and n.get("filter") == "L"]
    numbers["L"] = {"nights": len(L), "range_mmag": round((max(n["mag"] for n in L) - min(n["mag"] for n in L)) * 1000),
                    "median_scatter_mmag": round(float(np.median([n["scatter"] for n in L])) * 1000, 1)}
    (out / "figures.json").write_text(json.dumps(numbers, indent=1, default=float))
    return numbers


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(Path(config.DATA) / "cache" / "tabby-page"))
    a = ap.parse_args()
    print(json.dumps(build(Path(a.out)), indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
