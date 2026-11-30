"""Phase 1: fully synthetic fields, made from code alone (SYNTHETIC.md, kind 3), publishable.

`python synthfield.py` writes, read-only, to phase1-frozen-synth/ (with inputs.json): for each of
three nebula strengths, the field with and without stars.py's six filaments, so Dark Star's
filament loss can be measured on data that belongs to no one. Seeded; nothing is read from disk.

The field, in Dark Star's input domain (0..1, as our stretch gives it), 3000 x 3000 px:
- nebula: a random-phase power-law field (power falling as k^-3, seed 5), made positive and
  scaled so its median is `level` and its spread `level / 2`;
- sky 0.08, noise 0.01 (Gaussian, seed 6);
- 600 Moffat stars (beta 3, FWHM 5 px), heights log-uniform 0.02 to 0.9 (seed 7);
- filaments: stars.py's plant (seed 11), 5 x the noise high.
"""
import json, sys, time
from pathlib import Path
import numpy as np
from astropy.io import fits

sys.path.insert(0, str(Path(__file__).parent)); import dsresearch as R  # noqa: E402
ns = {"__file__": str(R.CONFIG["stars_py"])}; R.scorer(); exec(R.CONFIG["stars_py"].read_text().split("results = {}")[0], ns)
OUT = R.HOME / "freetools/stars/phase1-frozen-synth"; OUT.mkdir(parents=True, exist_ok=True)
SIZE, SKY, NOISE = 3000, 0.08, 0.01


def nebula(level):
    r = np.random.default_rng(5); ky = np.fft.fftfreq(SIZE)[:, None]; kx = np.fft.rfftfreq(SIZE)[None, :]
    k = np.hypot(ky, kx); k[0, 0] = 1
    spec = (r.normal(size=k.shape) + 1j * r.normal(size=k.shape)) * k ** -1.5; spec[0, 0] = 0
    f = np.fft.irfft2(spec, s=(SIZE, SIZE)); f = (f - f.mean()) / f.std()
    return np.clip(level + 0.5 * level * f, 0, None)


def stars():
    r = np.random.default_rng(7); out = np.zeros((SIZE, SIZE), np.float32)
    alpha = 5 / (2 * np.sqrt(2 ** (1 / 3) - 1)); truth = []
    for y, x, h in zip(r.integers(30, SIZE - 30, 600), r.integers(30, SIZE - 30, 600), np.exp(r.uniform(np.log(.02), np.log(.9), 600))):
        yy, xx = np.ogrid[y - 25:y + 26, x - 25:x + 26]
        out[y - 25:y + 26, x - 25:x + 26] += h * (1 + ((yy - y) ** 2 + (xx - x) ** 2) / alpha ** 2) ** -3
        truth.append([int(y), int(x), float(h)])
    return out, truth


st, truth = stars(); noise = np.random.default_rng(6).normal(0, NOISE, (SIZE, SIZE)).astype(np.float32)
_, line = ns["plants"]((SIZE, SIZE))
book = json.loads((OUT / "inputs.json").read_text()) if (OUT / "inputs.json").exists() else {}
for level in (0.03, 0.1, 0.25):
    base = (SKY + nebula(level) + st + noise).astype(np.float32)
    for tag, img in ((f"synth-n{level:g}", base), (f"synth-n{level:g}-line", base + 5 * NOISE * line)):
        path = OUT / f"{tag}.fits"
        if path.exists():
            continue
        img = np.clip(img, 0, 1).astype(np.float32); fits.PrimaryHDU(img).writeto(path); path.chmod(0o444)
        book[tag] = {"file_sha256": R.sha(path), "array_sha256": R.array_sha(img), "level": level, "sky": SKY,
                     "noise": NOISE, "seeds": {"nebula": 5, "noise": 6, "stars": 7, "lines": 11}, "made": time.strftime("%Y-%m-%dT%H:%M:%S")}
        print(tag, book[tag]["file_sha256"], float(np.median(img)), flush=True)
(OUT / "inputs.json").write_text(json.dumps(book, indent=1)); (OUT / "stars.json").write_text(json.dumps(truth))
