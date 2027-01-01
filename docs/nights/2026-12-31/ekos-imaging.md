# 31 December 2026: imaging on Ekos's frames, under the sky

[S12, piece by piece](../../development/ekos-sky-test.md) on the real camera, wheel, focuser, guider and mount, IC 405, 23:06 to 00:58 UT. Still being
added to: pieces 4 and 6 are not finished. Every picture's figures: [ekos-imaging-frames.json](ekos-imaging-frames.json).
The camera was **not cooled** (below): its sensor sat at 3 to 4 °C while exposing.

| Piece | Result | What was seen |
|---|---|---|
| 1 centre | passed, 23:06 | centred on frames Ekos took; the last two solves 1.4' and 0.2' off |
| 2 focus | passed, 23:08 | HFR 1.53 against 1.92 usually, in the KStars already open, the camera kept |
| 3 guided, dithered | passed but for two points, 23:21 | 10 of 10 kept, three dithers of 8 to 11" in the pictures, roundness 0.91 to 0.94, headers right. Frame 10 is marked not guided: thin cloud, the guide star lost for 13 s. No master dark matches an uncooled sensor, so **finding its dark is not shown** |
| 4 filters | part shown, three tries | below |
| 5 stop part way | passed, 00:58 | told after the third 30 s frame, it ended after the fourth; the next command had its own frame |
| 6 meridian | not finished when this was written | NGC 2392, begun 00:59 |

**Piece 4.** *23:22:* L 4 of 4; the wheel went to Ha and the focuser by +2 half-steps; PHD2 then found no guide star, in cloud. *23:50:* L 4 of 4, wheel and
focuser to Ha and back (+2, -2), each filter in its headers; Ha three taken and one kept, its stars going from 152 to 15 in cloud; PHD2 found no star for the last L.
*00:38:* L 4 of 4 taken and accepted, all out of focus (FWHM 17, usually 6.6); the focuser did not move for Ha and the run stopped, as it should.
**Still owed:** Ha frames under a clear sky, L frames after the change back, and a refocus that falls due during a run.

**The focuser on the third try.** It had dropped off USB at 00:14:06 and come back under another name; its INDI server went on holding the dead connection, still saying
connected. Reconnected at 00:45. Ekos then focused at 4671, where it had been about 5750: why it had moved is not known. HFR 1.70. A run accepts pictures as badly
out of focus as those four, and did.

**The cooler.** Since power was lost at 22:15 it has drawn nothing (0 %, 0.0 V) when asked for cold, with the INDI driver and with our own program; before, 0.2 to 0.3 V. Restarting the
camera's USB, re-seating its 12 V lead and powering everything down did not change it. Its TEC light stays off. The cause is not known.
`indicam.py night` with a made-up target of 7 °C ended itself at 00:51 during a focus run and closed Ekos; `--uncooled`, made that night, leaves the cooler off.

**Not explained:** IC 405 at 23:53, frame 4, is marked not guided with full guide coverage and no star lost (guide RMS 2.1").
