# The security camera's cloud map against existing software

[All docs](../README.md) · [The weather](../weather.md#the-security-camera-star-by-star) · [Validation](../validation.md)

28 December 2026. The question: has `skycam.py` rebuilt something that indi-allsky or AllClear already does? Each was run on the
same pictures from the same Reolink, not compared by its feature list.

## The pictures

| Set | What | Sky |
|---|---|---|
| Clear | 24 stills, 20 December, 18:21 | mostly clear |
| Broken | 16 stills, 20 December, 17:23 | broken cloud |
| Cloud | 24 stills, 28 December, 21:23, another framing, the lens cracked by then | cloud, no stars by `skycam.py`'s own count at 21:19 |

indi-allsky at commit 7d9fce7 (its star finders, stacking and lens solver called directly, not the whole program installed), AllClear
0.3.0. "Right" below means agreeing with `skycam.py`: there is no independent truth for these minutes.

## Counting stars: enough for cloud or no cloud, not for clear or broken

indi-allsky's SEP star finder, default settings, the middle of each still, no stacking, every still counted:

| | Clear | Broken | Cloud |
|---|---|---|---|
| Stars counted, least to most | 21 to 40 | 11 to 32 | 0 to 5 |
| Median | 29 | 23 | 1 |

So one still tells cloud from stars every time here, but not clear from broken cloud: they overlap. (This page first said it told all three apart, from
three or four stills of each set.) About half of what it counts in the clear and broken sets is not at a catalogue star: the camera's fixed bright
pixels, mostly. The older template finder counts hundreds of false stars on this camera and is no use here.

## Finding where the camera points: neither managed it

- **AllClear:** given a single still, the plain average and our stack, the houses in or masked out, the brightness as it comes or scaled up. No try found it. Most failed
  its own check, the single still and the average with the houses in were stopped unfinished after 280 s, and two were accepted as "marginal" with the camera pointing straight up. It points 36° up. It is written for all-sky lenses.
- **indi-allsky's lens solver:** failed on all three pictures, told roughly where the camera points or not.
- **Ours:** 34 stars, 0.6 pixels.

## Judging each star: AllClear agrees with ours, once helped

Given our pointing, and the picture's brightness multiplied by 100 (it expects a 16-bit astronomy camera; at the camera's own levels it matched 1 star):

| AllClear given | Clear set: of 49 stars we see, it calls clear | of 15 we miss | Broken set: of 37 we see | of 24 we miss |
|---|---|---|---|---|
| our stack | 49 | 0 | 30 | 0 |
| a plain average | 49 | 0 | 29 | 2 |
| one still | 23 | 3 | 32 | 7 |

So the turned stack is worth little to it over a plain average. But:

- the pointing must be right to a few pixels. The camera comes back to its framing about 12 pixels out, and with that left in it called 1 of the 37 clear;
- **its finished map cannot be used here.** Under real cloud it called the sky clear at all four places tried in the view, because it takes noise for
  the catalogue's faint stars. Only its figures for the bright stars held up (7 of 62 clear).

## Stacking

| `skycam.py` on the clear set | Stars it can judge | Seen |
|---|---|---|
| one still | 9 | 9 |
| plain average of 24 | 30 | 24 |
| turned with the sky, fixed pixels taken out | 64 | 49 |

indi-allsky's aligned stacking lined up 4 of the 24 stills, and 1 of 16 in broken cloud: too few stars in each to align by.

## What follows

- **The map stays.** On these pictures nothing ready-made says which part of the sky is clear, or tells clear from broken cloud as surely.
- **Neither program is added.** AllClear could take over the judging of each star, about 40 lines, and would need our pointing, re-centring, brightness
  scaling and bright-star filter round it. A second count beside ours would be one more thing to disagree with it.
- **What the map has yet to earn is its directions.** The schedule uses only its one word, clear, patchy or cloud. The whole-night check asks whether
  the map's word on the target's own direction foretells the telescope's stars better than the word for the whole view. If so, the schedule can use it; until
  then it does not.
- **Nothing to offer INDI or KStars yet.** INDI's Weather Watcher would take a cloud figure from us today, but one number for the whole sky, so not the directions;
  and on a weather alert Ekos's scheduler parks. An offer waits for the whole-night check and a second camera.

Limits: three short sets, one camera, the cloudy one on another framing and through the cracked lens, so its count is not strictly comparable. The Moon, dew and a changed exposure were not tried. The
scripts and pictures are on the laptop (`cache/skycam-compare`); the pictures show the garden and are not published.
