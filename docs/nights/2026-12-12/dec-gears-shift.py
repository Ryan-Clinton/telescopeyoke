"""Does the camera, or the lower gear's hub, shift between moves? Pixels, against the first still.
Reads cache/gearwork/h.raw: the film at 2 frames a second, crop 900x1200 at 500,480, gray."""
import json

import numpy as np
from scipy.ndimage import gaussian_filter

a = np.memmap("cache/gearwork/h.raw", np.uint8, "r").reshape(-1, 1200, 900)
steps = json.load(open("cache/dec-lash/20261212-195104.json"))["steps"]
t = [s["sent_s"] + 13.0 for s in steps]
t.append(t[-1] + 12.4)
F = [gaussian_filter(a[int((e - 3.5) * 2):int((e - 3.5) * 2) + 4].mean(0), 1.5) for e in t]
BOX = {"housing": (60, 400, 660, 840), "plate": (440, 700, 0, 60), "casting": (900, 1150, 250, 520),
       "lower hub": (640, 830, 590, 780), "upper hub": (240, 490, 250, 495)}


def shift(p, q):
    """Least-squares x, y shift of q against p, allowing brightness to change."""
    s = np.zeros(2)
    from scipy.ndimage import shift as move
    for _ in range(4):
        r = move(q, (-s[1], -s[0]), order=1, mode="nearest")
        gy, gx = np.gradient(p)
        c = (slice(6, -6), slice(6, -6))
        A = np.stack([gx[c].ravel(), gy[c].ravel(), p[c].ravel(), np.ones(p[c].size)], 1)
        k = np.linalg.lstsq(A, r[c].ravel(), rcond=None)[0]
        s -= k[:2] / max(k[2], .1)
    return s


R = {n: np.array([shift(F[0][y0:y1, x0:x1], f[y0:y1, x0:x1]) for f in F]) for n, (y0, y1, x0, x1) in BOX.items()}
print("after move  " + "  ".join(f"{n:>14}" for n in R))
for i in range(len(F)):
    print(f"{i:10d}  " + "  ".join(f"{v[i][0]:+6.2f},{v[i][1]:+6.2f} " for v in R.values()))
