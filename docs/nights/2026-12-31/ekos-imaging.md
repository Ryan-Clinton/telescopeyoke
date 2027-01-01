# 31 December 2026: imaging on Ekos's frames, under the sky

[S12, piece by piece](../../development/ekos-sky-test.md) on the real camera, wheel, focuser, guider and mount, IC 405, 23:06 to 00:58 UT.  Every picture's figures: [ekos-imaging-frames.json](ekos-imaging-frames.json).
The camera was **not cooled** (below): its sensor sat at 3 to 4 °C while exposing.

| Piece | Result | What was seen |
|---|---|---|
| 1 centre | passed, 23:06 | centred on frames Ekos took; the last two solves 1.4' and 0.2' off |
| 2 focus | passed, 23:08 | HFR 1.53 against 1.92 usually, in the KStars already open, the camera kept |
| 3 guided, dithered | passed but for two points, 23:21 | 10 of 10 kept, three dithers of 8 to 11" in the pictures, roundness 0.91 to 0.94, headers right. Frame 10 is marked not guided: thin cloud, the guide star lost for 13 s. No master dark matches an uncooled sensor, so **finding its dark is not shown** |
| 4 filters | passed at 01:37 but for a refocus falling due, not met | below |
| 5 stop part way | passed, 00:58 | told after the third 30 s frame, it ended after the fourth; the next command had its own frame |
| 6 meridian | **not passed**, four tries | the tube swung and found its target twice; guiding never settled after it, so no picture after a swing: below |

**Piece 4.** *23:22:* L 4 of 4; the wheel went to Ha and the focuser by +2 half-steps; PHD2 then found no guide star, in cloud. *23:50:* L 4 of 4, wheel and
focuser to Ha and back (+2, -2), each filter in its headers; Ha three taken and one kept, its stars going from 152 to 15 in cloud; PHD2 found no star for the last L.
*00:38:* L 4 of 4 taken and accepted, all out of focus (FWHM 17, usually 6.6); the focuser did not move for Ha and the run stopped, as it should.
*01:19 to 01:37:* L 2 of 2, Ha 4 of 4; the change back stopped on a false alarm (the focuser
had arrived, its driver does not say a last move of 5 counts or less: mended); then Ha 1 of 1 and L 2 of 2, every one guided. **Still owed:** a refocus that falls due during a run.
*Whether a change ends on the wrong side of the focuser's slack* (ours ends outward here, Ekos inward), by star width: L 6.39 to 6.53 px after a fresh focus (00:56), 6.41 and 6.54 after
Ekos's focus in Ha and the change back (01:34); Ha 4.20 to 4.40 after a change from L, 4.43 after Ekos's own focus in it. No widening, so nothing is changed; L and Ha are only 6 counts apart.

**Piece 6.** *01:12, NGC 2392:* ten of ten kept, then the tube swung; RA did not follow the sky for about 65 s, the guide star ran 62 guide pixels off and PHD2's 300 s ran out.
*01:50, NGC 2500:* nine of ten kept, swung, centred to 0.4'; RA did not follow for about 95 s, 89 pixels off, 420 s ran out. *02:02, NGC 2608:* swinging back east both axes stopped 29°
short, and stayed still to every command, the board counting on. **The cause, found by the owner at 02:40: the lead from the mount's box to the RA and Dec motors had come partly out.** With it
back, M37 by a swing to the west: RA stood still for about 120 s, then followed (0.7 s of RA in 16 s), by plate solves. So the standstill after a swing is there with the lead sound;
a GoTo then waited 150 s after one.
*03:10, NGC 2859:* eight of eight kept, swung, waited; the first solve was 45' out in RA and the correction turned RA back into its slack: 69 pixels behind in a minute, stopped. The slack opens at every
reversal, as was written on 11 December and not allowed for. Worked out since on [a pretend mount with the slack in it](../../agents/owner-jobs.md), where it passes; the sky is to confirm it. **Owed:** pictures after a swing.
*The same slack explains 00:40 on 18 December* (M45, the driver saying it tracked; from that night's logs, 1 January). The stars went by at 2.9 px a second of 4.77", 13.8"/s, the sky's own rate at
Dec +24 (13.7), so the tube stood still. A correction of 26.7' in RA moved it about 2'; centred at 00:40:38, it was 28' off at 00:43:33, about 112 s of standing still. PHD2's calibration turned RA both ways
in between, so how wide the slack was is not measured by it. It fits; nobody has shown it on that night's gears.

**The focuser on the third try.** It had dropped off USB at 00:14:06 and come back under another name; its INDI server went on holding the dead connection, still saying
connected. Reconnected at 00:45. Ekos then focused at 4671, where it had been about 5750: the count was sound, so the drawtube had moved without its motor ([what the records show](../../agents/owner-jobs.md#ekos-focusing)). HFR 1.70. A run accepts pictures as badly
out of focus as those four, and did.

**The cooler.** Since power was lost at 22:15 it has drawn nothing (0 %, 0.0 V) when asked for cold, with the INDI driver and with our own program; before, 0.2 to 0.3 V. Restarting the
camera's USB, re-seating its 12 V lead and powering everything down did not change it. Its TEC light stays off. The cause is not known. It worked again at 02:45, after everything
had been without power for 3 min 41 s: [the conditions, and a test](cooler-after-power-cut.md).
`indicam.py night` with a made-up target of 7 °C ended itself at 00:51 during a focus run and closed Ekos; `--uncooled`, made that night, leaves the cooler off.

**IC 405 at 23:53, frame 4, marked not guided with full guide coverage:** explained. PHD2 lost the star at 23:54:35, 2 s after the frame had ended, and the frame was blamed for it. Mended in 1226e547, which also keeps the reason in the header (`GUIDEWHY`).

**A cold run, by a chat** (*03:32, M106, `chat-image-target`*): with the cooler back and Ekos holding the sensor at -5 °C, ten guided frames of 30 s, all kept as they were taken
(8 of 10 in the stack), matched by themselves to the 30 s, -5 °C master dark. That was what piece 3 still owed.
