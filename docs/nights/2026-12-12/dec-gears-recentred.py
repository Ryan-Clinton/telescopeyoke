"""The split again, each gear's centre following its hub (dec-gears-shift.txt) instead of held fixed."""
import json

import numpy as np
from scipy.ndimage import gaussian_filter1d, map_coordinates

P = 8
GEAR = {"upper": (364, 370, 286, 300, 95, 330, 4), "lower": (609, 735, 260, 295, 30, 150, 3)}
a = np.memmap("cache/gearwork/h.raw", np.uint8, "r").reshape(-1, 1200, 900)
steps = json.load(open("cache/dec-lash/20261212-195104.json"))["steps"]
t = [s["sent_s"] + 13.0 for s in steps]
t.append(t[-1] + 12.4)
F = [a[int((e - 3.5) * 2):int((e - 3.5) * 2) + 4].astype(np.float32).mean(0) for e in t]
rows = [line.replace(",", " ").split() for line in open("docs/nights/2026-12-12/dec-gears-shift.txt")][1:]
D = np.array(rows, float)[:, 1:].reshape(len(F), 5, 2)


def ring(f, g, off):
    cx, cy, rx, ry, a0, a1, _ = GEAR[g]
    th = np.deg2rad(np.arange(a0, a1, 1 / P))
    x = np.array([map_coordinates(f, [cy + off[1] + r * ry * np.sin(th), cx + off[0] + r * rx * np.cos(th)], order=1)
                  for r in np.linspace(.93, 1.02, 10)])
    return gaussian_filter1d(x, 3, axis=1) - gaussian_filter1d(x, 20, axis=1)


def turn(p, q):
    k = np.arange(-21, 22)
    c = []
    for d in k:
        u, v = p[:, 21:-21], q[:, 21 + d:q.shape[1] - 21 + d]
        c.append((u * v).sum() / np.sqrt((u * u).sum() * (v * v).sum()))
    i = int(np.argmax(c))
    o = .5 * (c[i - 1] - c[i + 1]) / (c[i - 1] - 2 * c[i] + c[i + 1]) if 0 < i < 42 else 0
    return abs(k[i] + o) / P


led = np.array([s["moved_arcsec"] * s["way"] for s in steps]).reshape(4, 15).sum(1)
for label, follow in (("centres fixed", 0), ("centres following", 1)):
    out = {}
    for g in GEAR:
        R = np.array([ring(f, g, follow * D[i, GEAR[g][6]]) for i, f in enumerate(F)])
        R -= np.median(R, 0)
        out[g] = np.array([turn(R[i], R[i + 1]) for i in range(60)]).reshape(4, 15)
    print(label)
    for i in (1, 2, 3):
        lost = {g: 930 * (1 - v[i].sum() / v[0].sum()) for g, v in out.items()}
        print(f"  reversal {i}: upper gear short {lost['upper']:.0f}\", lower gear short {lost['lower']:.0f}\", "
              f"left after it {930 - led[i] - lost['lower']:.0f}\"; first move upper {out['upper'][i, 0]:.2f}, "
              f"lower {out['lower'][i, 0]:.2f} deg")
