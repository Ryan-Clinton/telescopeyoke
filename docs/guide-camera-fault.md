# The guide camera's dropped frames: an Altair GPCAM MT9M034M stalling at full resolution

[README](../README.md) · [All docs](README.md) · [Validation](validation.md) · [Autoguiding](autoguiding.md) · [The 6 November record](nights/2026-11-06/guide-camera.md)

**Record, 6 November 2026. Found a working setting, late that evening:
2 x 2 binned (640 x 480) at the camera's USB speed 0 it streams 2 s
frames steadily.** The guide camera, an Altair GPCAM MT9M034M (mono,
1280 x 960, USB 2, ID `16d0:0b2a`), will not send a steady stream of
full-size frames on this laptop: at 2 s it sends one every 3 to 18 s.
Binned and slowed, it sent 149 of 150 in 5 minutes ([below](#what-cured-it)).
The guider opens it that way since 79a2f2d, and guided with it on 10
November 2026 ([Autoguiding](autoguiding.md)).

## What works

| What | When |
|---|---|
| Found on USB and opened, by the oaCapture project's libaltaircamlegacy 1.24.11330 only (no current Altair or ToupTek library opens this early model, on Linux or Windows) | 2 November 2026 |
| Single frames at 1, 10 and 100 ms, the level rising with the exposure | 2 November 2026 |
| Its ST4 port moves the mount all four ways (`./ty guidecam pulse`) | 6 November 2026 |

The 2 November test took one frame at a time, so the fault did not show:
the first frame after the camera is opened arrives before the library's
timeout. It showed when the guider first asked for a run of 2 s frames.

## What fails

`./ty guidecam probe` sets an exposure and counts the frames that arrive.

### On the hubs

The camera on the unpowered Trust hub, on the 183M's internal hub; the
filter wheel unplugged. Frames in 12 s:

| Mode | 0.1 s | 0.5 s | 1 s | 2 s |
|---|---|---|---|---|
| Video, USB speed 4 of 4 | 19, gaps up to 3.1 s | 1 | 1 | 0 |
| Video, USB speed 0 | 6, gaps up to 3.2 s | 2 | 1 | 0 |
| Software trigger, speed 0 | 4, one about every 3.2 s | 2 | 1 | 0 |

`./ty guidecam snap` agreed: single frames at 0.5 and 0.8 s came, others
at 0.6, 0.95 and 1 s timed out.

### On a laptop port, no hubs

Moved to the laptop's own port (`1-1`) at 20:22; frames in 30 s:

| Exposure | Expected | Video | Software trigger |
|---|---|---|---|
| 0.01 s | about 3,000 | 72 | 9 |
| 0.05 s | about 600 | 35 | |
| 0.1 s | about 300 | 14 | 9 |
| 0.5 s | about 60 | 1 | 2 |
| 1 s | about 30 | 2 | 2 |
| 2 s | about 15 | 1 | 2 |

"Expected" is the window divided by the exposure, an upper bound that
leaves out the readout: no USB 2 camera sends 3,000 frames in 30 s. The
fair yardstick is the rate the camera holds at short exposures once it
streams (at 640 x 480, below: 110 frames in 12 s at 0.1 s).

The same as on the hubs, so **the hubs are not the cause.**

### The pattern

- Frames come in twos and threes, then nothing for about **3.2 s**, again
  and again, at every exposure. In trigger mode it is one frame each
  3.2 s, whatever the exposure.
- At 0.5 s and longer the gaps grow to 13 to 18 s.
- A gap that does not depend on the exposure looks like a timeout inside
  the library: it waits about 3 s for a frame that never arrives whole,
  gives up and starts again. Most frames are lost, not late.
- The kernel log has no USB errors or disconnects in that time.
- The library allows exposures of 0.18 ms to 800 s, so 2 s is in range.

## Ruled out

| What | How |
|---|---|
| The hubs, and the filter wheel sharing them | The same on a laptop port with no hubs |
| USB power saving | Autosuspend is off for the camera's port (`power/control` = `on`) |
| The camera's USB speed setting | The same at 0 and 4 of 4 |
| Video against software trigger mode | Both fail the same way |
| An exposure out of range | The library allows up to 800 s |
| A slow USB link | `lsusb -t`: the camera is at 480M, high speed |
| Linux's USB transfer memory (`usbfs_memory_mb`) | Raised from 16 to 200 MB: the same, 30 frames in 12 s at 0.1 s and none at 2 s |
| The library's conversion of each frame | Raw mode: no better (10 frames in 12 s at 0.1 s, none at 2 s) |
| Errors the library saw | Its events, now listed by the probe: only "image", no error and no timeout, in every run. The frames that go missing never reach it. `PullImage` answers E_FAIL while no frame is ready (585 to 2 S_OK in 6 s), so E_FAIL means "not yet" with this library; any other code is named when a frame does not come |

## What others have found

The same symptom is reported for these early GPCAMs, on Windows as well:

- **Webastro, 2018 to 2022** [1]: this model (GPCAM MT9M034M) in PHD2:
  "after 17 s the camera did not complete a 1 s exposure", images
  arriving irregularly. A GPCAM2 290M there: 0.1 s fine in SharpCap, but
  frames lost with gaps of about 20 s at 1.5 s. The MT9M034M worked on its
  owner's old PC and failed on a new laptop, "with or without the hub, on
  a USB2 or USB3 port". New drivers, other ports and other cables did not
  help; one owner was cured by a powered hub, another was not. No fix was
  confirmed.
- **PHD2 forum** [2]: an Altair GPCAM gave "one frame in every 4-8 sec" and
  "seems to work best on 0.5s exposure", with timeouts. Newer Altair
  drivers improved it without fixing it.
- **Support has gone:** Altair's later software was reported incompatible
  with "the very oldest models" [3]; the earliest MT9M034 needs an old
  SharpCap (2.9 or 3.0) [3][4]; some MT9M034M do not work with INDI at
  all [5]. Here, no current Altair or ToupTek library opens it (2 November
  2026).

What fits: this early camera's firmware and its old library do not get on
with newer computers' USB, more than a fault in this one camera. None of
the reports proves which.

## What cured it

6 November, about 21:00 to 21:30, on the laptop's own port, filter wheel
unplugged, `usbfs_memory_mb` at its default 16. One change at a time:

| Setting | 0.1 s, frames in 12 s | 2 s |
|---|---|---|
| 1280 x 960, speed 4 (as before) | 33, gaps up to 3.1 s | 1 in 12 s |
| 1280 x 960, `usbfs_memory_mb` 200 | 30, gaps up to 2.3 s | 0 in 12 s |
| 1280 x 960, raw | 10, gaps up to 2.8 s | 0 in 12 s |
| **640 x 480 (`--size 1`), speed 4** | **110, gaps up to 0.44 s** | 137 in 300 s (91 %), gaps up to 6.0 s |
| **640 x 480, speed 0 (`--size 1 --speed 0`)** | | **149 in 300 s, gaps up to 2.08 s, none over 4 s** |

The last row passes the test below. Every probe opens the camera afresh,
and it streamed the same way each time that evening.

What it means: a full frame is too much for this camera and its library
to send whole on this laptop; a quarter of the data, sent more slowly,
gets through. The library's own table says size 1 is 2 x 2 binning
(ratio 2/1), not a crop, so the guider still sees the whole field, at
about 9.6"/px through the 162 mm guide scope instead of 4.8"/px. Binning
also adds four pixels' light to each.

## 19 November 2026: a full-resolution window streams

Binned frames are 9.55"/px through the 162 mm guide scope; measuring
guiding near 0.7" (the aim after the mount's service) wants the full
4.77"/px. So full size was tried again in daylight, the cap on (levels
about 2.2 of 255), the camera straight into a laptop socket (`1-5`, 480M,
no hub), the filter wheel and focuser on the 183M's hub. Each row is one
run of `./ty guidecam probe` with a 20 s window per exposure (the 0.01 to
0.25 s row, 15 s):

| Frames | 0.01 s | 0.1 s | 0.25 s | 0.5 s | 2 s |
|---|---|---|---|---|---|
| Binned 640 x 480 (`--size 1`), speed 4 | | | | 39, gaps up to 0.63 s | 10 of 10 |
| Full 1280 x 960, speed 4 | 24 in 15 s | 16 in 15 s | 2 in 15 s | 5, gaps up to 10 s | 0 |
| Full, software trigger | | | | 3 | 0 |
| Full, raw | | | | 1 | 1 |
| Full, speed 0 | | | | 2 | 0 |
| Full, trigger and raw | | | | 2 | 0 |
| **Window 320 x 240 at full resolution** (`--size 0 --roi 320x240`) | | | | **39, gaps up to 0.61 s** | **10 of 10** (and 5 of 5 in 12 s, frames checked 320 x 240) |
| Window 480 x 360 | | | | | 5, a gap of 10 s |
| Window 640 x 480 | | | | 17, gaps up to 4.5 s | 1 |

What it shows:

- Full size fails as it did on 6 November, in every mode, at every
  exposure and both USB speeds, with no hub: not the hub, the port or the
  exposure.
- **A 640 x 480 window fails where 640 x 480 binned works**, with the
  same number of pixels and the same 480 rows. So the amount of data is
  not what decides it; reading the sensor at full resolution is, and only
  a small window of it gets through.
- A 320 x 240 window at full resolution streams every frame: about
  25' x 19' of sky at 4.77"/px, room for one guide star. Only short runs
  so far; the 5-minute pass (below) has not been run on it.
- The window is set with the library's `put_Roi` before the stream
  starts, centred, its numbers even; `get_Size` still says 1280 x 960
  afterwards, but the frames that arrive are the window's size (the
  probe now reports what arrives).

The same afternoon, more windows ([the night's record](nights/2026-11-19/guide-camera-window.md)):
320 x 360 streams and 480 x 240 does not, at the same pixel count, so
the window's **width** at full resolution decides it; 480 x 360 fails at
every vertical offset tried; 320 x 240 streams in the middle and at both
corners. Over 5 minutes at 2 s, 320 x 240 kept 149 of 150 at USB speed 0
(gaps up to 2.03 s, none repeated), matching the binned mode over 5
minutes; 148 at speed 4. Later still: with USB speed 0 set **before** the stream starts
(`--speed-first`), the width limit moved from about 384 to about 512;
480 x 960 and 512 x 960 (about 41' x 76', full height) streamed in short
runs, and 512 x 960 kept 148 of 150 over 5 minutes. Speed 0 set after the
start, as before, did not do that. The library's own frame count matched
the frames pulled in every run, failing ones included: the lost frames
never reach the library. Full width still fails at every setting.
Next: a whole night of it, then the same star
binned and windowed on the sky, then (not built) a guider that finds the
star binned and guides on a window round it, with its limits in
arcseconds.

## 24 November 2026: would a better driver help?

25 probe runs through the SV241 hub ([the record](nights/2026-11-23/guide-camera-driver.md)).
The guider's binned mode and a 512 x 960 full-resolution window each kept 149
of 150 2 s frames over 5 minutes. Delivery falls off from 544 pixels wide,
while a full frame at 2 s fails at about a tenth of the data rate that
512 x 960 sustains, so USB bandwidth is not the limit. A driver could only
help full-width frames, and whether it could is not known without a USB
capture.

## 26 December 2026: stalled under PHD2 at full resolution

PHD2 through INDI, 1 x 1, 1 s exposures, the driver's USB speed at 4. Guiding ran from 20:02 UT; at 20:06:26 PHD2 logged
"After 16.0 sec the camera has not completed a 1.0 sec exposure, so it has been disconnected", and both restarts of the run
failed the same way. The camera stayed on USB. A `DISCONNECT` sent to the driver at 20:10 then hung it: the device answered
nothing more.

What brought it back: ending only the `indi_altair_ccd` process, which indiserver started again. EQMod, on the same server,
kept tracking and kept its home. With USB speed set to 0 (`CCD_CONTROLS.Speed`), five 1 s frames of five arrived, 1.9 s each,
and PHD2 was guiding again at 20:22. Two things changed together (a fresh driver and the slower speed), so which one mattered
is not known, and the setting is not kept: a restarted driver needs it set again.

Since 27 December 2026 guiding does this itself (`indimount.restart_guide_camera`, called by `phd2.py`'s Supervisor): when PHD2
says the camera has not completed an exposure, or will not connect, that one driver is ended, indiserver starts it again and it is
warmed before PHD2 is asked to guide. Twice a run at most, never for a lost star. Tried on a real INDI server (2.2.6) with a pretend
camera behind a wrapper like the GPCAM's; not yet on the GPCAM itself.

This was the November stall let back in by the move to PHD2: our own guider read the camera 2 x 2 at speed 0, PHD2 read it full
size, and the driver was at speed 4. PHD2 logged the same alert 7 times on 18 December. At full size and speed 0 it streamed for
15 minutes and stalled again at 20:37.

**The fix, 20:46 UT:** `indi/altair-legacy/shim.c` sets USB speed 0 and the 2 x 2 size as the driver opens the camera, before any
frame is asked for, so every start of the driver has them. Direct probe: 11 frames in 12 s, no gap over 1.2 s; through the driver,
5 of 5; PHD2 guiding on it from 20:50. It stalled again within minutes, and streaming (below) is what held. The driver still reports the unbinned pixel, so
`phd2.rig_profile` says the doubled scale (9.55"/px) as half the focal length.

A driver hung on a stalled camera does not always come back by being ended: ending it, `usbreset 16d0:0b2a` (this camera alone),
then connecting it did ([the night](nights/2026-12-26/guiding.md)).

## Still to do

1. **A whole night under PHD2** with the streaming shim, and the driver's own restart on this camera
   (`indimount.restart_guide_camera`).
2. ~~With the filter wheel plugged in~~ **Passed:** guide camera on the laptop's own port and the filter wheel on the 183M's hub: 299 of 300 2 s guide frames (640 x 480, speed 0) in 10 minutes, no gap over 2.08 s, no library error, while the wheel made 37 of 37 turns through all 7 filters, the slowest 1.0 s (`./ty guidecam wheeltest`, 6 November 2026, about 21:35 to 21:45).
3. **A whole night passed:** 14,399 of 14,400 2 s frames in 8 hours (6 November about 23:10 to 7 November 07:10), gaps up to 2.08 s, none over 4 s, no library error or timeout (`./ty guidecam probe --exposures 2 --window 28800 --size 1 --speed 0`, on the laptop's own port, with the 183M on the same laptop taking its 120 s and 300 s darks for the first 2 hours).

If binning had not cured it, the next step would have been another
computer, older if possible, with an old SharpCap on Windows: the reports
above say the camera worked on older PCs.

### A second guide camera to hand: the 183C

The colour Hypercam 183C (Gary's; [the camera fault](camera-fault.md))
has an ST4 autoguide port (6 November 2026, the user). On the 162 mm
guide scope it would give about 4.7° x 3.1° at 3.1"/px. Whether its
fault (frames lost, jams cleared only by reopening it) shows at 2 s
guide frames is not known: it has never been run that way here. Gary,
whose camera it is, used to run it as his guide camera once he grew
fed up with its faults as an imaging camera (told by the user, 6
November 2026); how well it guided for him, and on what software, is
not recorded. It is about
four times the GPCAM's weight on the finder shoe. Tried only if the
GPCAM fails, indoors first, with the same pass as here.

### How each is judged

- `./ty guidecam probe` before and after each change, with the same
  exposures and the same window, and on the same port: the frames that
  came, the frames that should have, and the longest gap.
- The pass is not one 2 s frame arriving. It is a steady supply over
  several minutes: `./ty guidecam probe --exposures 2 --window 300` giving
  at least 90 % of the frames expected (about 150 in 5 minutes, less the
  readout), with no gap longer than twice the exposure.
- The library's own events, which the probe now lists: no error, no
  "no frame timeout" and no "no packet timeout" in the run.
- One change at a time, so a cure can be put down to what did it.

### 26 December 2026, 21:00: half size and speed 0 stalled too

Ten minutes of guiding, then no frame again. What still differed from our own guider, which ran whole nights, was the way a
picture is asked for: INDI's driver sets software trigger mode and asks for each, ours let the camera stream. `shim.c` now refuses
trigger mode and gives the driver the first streamed frame whose whole exposure came after it asked. Five of five test pictures
came. PHD2 has no stall in its log after it: guiding 21:07 to 22:38 (1 s exposures, 2 s from 21:47) and 00:21 to 01:09,
about 2 hours 15 minutes in all, ended by cloud and rain. A whole night under PHD2 has not been seen yet.

### On Windows, 2 January 2027

Windows 11, the camera on the kit's own hub, Altair's signed driver, the legacy library PHD2 brings (`AltairCam_legacy.dll`). The same fault and the same cure as on Linux:

| 1 s exposures, asked of the library | Frames |
|---|---|
| 640 x 480 (2 x 2), USB speed 0 | 12 of 12, in 13 s |
| 640 x 480, USB speed 4 | 7 in 23 s |
| 1280 x 960, speed 0 | 2 in 18 s |
| 1280 x 960, speed 0, its "real time" on, as PHD2 sets it | 9 in 18 s |

PHD2 2.6 ("Altair Camera (2015/2016)") connects to it and takes frames, and **is not fit to guide with it**: 5 in 50 s with a gap of 12 s, at 1 s. It sets
speed 0 and has no setting for 2 x 2; its "Reduced Resolution" crops. What would mend it is what `shim.c` does on Linux, as a library in front of that one, or the
setting in PHD2 itself. On 31 December the same camera gave no frame there at all, in a first try not explained. Newer cameras do not use this library.

### The filter wheel is a separate question

On 6 November the filter wheel and the guide camera also failed together
on the unpowered Trust hub: the wheel never finished its power-up turn.
That is a power question about the wheel on that hub. The dropped frames
happen with no hub and no wheel, so curing one says nothing about the
other; both have to pass before a guided night (the wheel and guide
camera together for 10 minutes, [Autoguiding](autoguiding.md), hardware
step 1).

## For a return

If it goes back, the plain description: "On Linux, with the only library
that still opens this model, frames do not stream: at 2 s exposures one
frame arrives every 3 to 18 s, on the laptop's own port and on hubs alike;
at 0.1 s, bursts of two or three frames then a 3 s gap. Single short
frames and the ST4 port work."

## Sources

1. [Webastro: Souci cam Altair GPCAM](https://www.webastro.net/forums/topic/161088-souci-cam-altair-gpcam/) (in French)
2. [PHD2 forum: Altair gpcam slow frame rate](https://groups.google.com/g/open-phd-guiding/c/YC5hjW3ePKs)
3. [SharpCap forum: MT9M034 not being recognised](https://forums.sharpcap.co.uk/viewtopic.php?t=3114)
4. [Cloudy Nights: GPCAM MT9M034M mono guide camera](https://www.cloudynights.com/forums/topic/788126-gpcam-mt9m034m-mono-guide-camera/)
5. [INDI/Stellarmate forum: Altair cameras not compatible](https://casite-460905.cloudaccess.net/forum/stellarmate/6497-altair-astro-hypercam-183c-protec-not-compatible.html)
