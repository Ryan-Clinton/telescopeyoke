# Drone survey of the garden: notes for the pilot

What it is for: finding where in the garden the telescope sees the most sky,
above all the north-west (where M31, Tabby's star and Cygnus set in the
evening, now hidden by the house at both spots used so far), while staying
out of the new LED streetlights. Drone: DJI Mini 4 Pro.

## 1. Overhead photos (normal Photo mode)

- One straight down (gimbal at -90°), high enough to take in the whole plot,
  the neighbours' houses and trees on every side, and the streetlights.
- One straight down, lower, the garden filling the frame.
- Eight oblique shots, about 45° down, one from each compass point:
  N, NE, E, SE, S, SW, W, NW.
- Shadows are a small bonus here, not needed.

Before flying, put a marker that shows from the air (a bin lid, a towel) on
each spot to be photographed: ralphie-side, louie-side and any new ones.

## 2. A panorama at each candidate spot (the important part)

1. Hover at about 1.5-2 m over the spot (about the height of the telescope's
   front end).
2. Photo mode → Pano → **Sphere**. It turns and tilts by itself, about 26
   photos, about a minute. Hold still until it finishes.
3. If Sphere will not start that low: **180°** or **Wide-angle** pano, done
   twice, the second facing the other way, so the two cover the full circle.
4. Write down which spot each panorama was taken at, in order.

Any daylight will do; overcast is best (no glare, even sky).

## 3. The files

- Copy them **from the drone's microSD card**, not the phone: the originals
  are in `DCIM/PANORAMA/`, one folder per panorama, with the GPS, height
  and compass bearing in each photo. The phone keeps only the stitched one.
- Hand them over by USB stick, Google Drive or email. **Not WhatsApp**: it
  strips the GPS and compass data.

## Afterwards (for Claude)

Each spot's skyline is measured from its panorama, the streetlights are
marked, and the spots are compared by the hours they give the discovery
targets. The best one is then confirmed by a daylight survey from the
telescope (`./horizon.py --trace --daylight`) before any night is planned
there. On a clear night, frames to the north-west with and without a screen
against the streetlight say how much its glare costs.
