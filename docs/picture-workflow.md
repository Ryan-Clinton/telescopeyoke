# The finished-picture workflow

`picture.py` makes a picture the established way: Siril's documented workflow
(https://siril.org/tutorials/tuto-scripts/, https://siril.org/tutorials/rgb_composition/), its commands
with their normal settings. TelescopeYoke chooses the frames and calibration masters, runs Siril on the
desktop and delivers the JPEG. Decided by the owner on 11 December 2026, replacing the custom finishing
(coverage maps, cropping, GraXpert, StarNet, VeraLux) and the benchmark runner; the old work is in git.

This page is the one guide to finished pictures. Other processing has its own place:

| What | Done by |
|---|---|
| Taking the frames, and judging each as it comes | `shoot.py`, `stacking.py` |
| The live stack and the night's previews | `shoot.py`, `restack.py`, `process.py`: not finished pictures; Siril may replace the preview finish |
| A finished picture | Siril, run by `picture.py` (this page) |
| Every night of a galaxy or mosaic as one picture | Siril's mosaic workflow, run by `stitch.py` ([below](#every-night-as-one-picture)) |
| Photometry (transits, variables, Tabby's star) | `transits.py`, `variables.py`, `forced.py`, from calibrated frames, never from a finished picture |
| New objects | `patrol.py`, `difference.py`, `vet.py` ([Discovery](discovery.md)) |

The photometry and discovery code changes only for the measurement's sake, never to
save lines. What goes to Photutils and STDPipe, and when: the
[roadmap](roadmap.md#handing-work-to-established-software).

Existing stacks (`frames/NAME/combined-FILTER/final.fits`) are finished as they are; stacking from the
raw frames happens only with `--restack` or for a night's new frames (`--tonight`).

The frames the run turned down (cloud, trailed) are left out: Siril's stack weighs every frame alike
(until 27 December 2026 they were in). `--gain 800` takes only the frames at that gain, and `--sky 1`
models the background as a plane where `subsky -rbf` would take a nebula that fills the frame for sky;
each makes a picture of its own (`web/NAME-SHO-g800-sky1.jpg`) beside the usual one.

Each filter (Siril's preprocessing scripts):

    calibrate LIGHTS -dark=DARK -flat=FLAT -cc=dark [-cfa -equalize_cfa -debayer for a colour camera]
    register all_ -2pass ; seqapplyreg all_     (the best frame as reference, not the first)
    stack r_all_ rej 3 3 -norm=addscale -output_norm

Then, for several filters (Siril's RGB composition):

    register comp_ -2pass
    seqapplyreg comp_ -framing=min
    linear_match FIRST 0 0.92        (each filter to the first)
    rgbcomp R G B                    (HOO: Ha OIII OIII; SHO: SII Ha OIII)

and for every picture:

    subsky -rbf
    platesolve RA,DEC -catalog=localgaia ; pcc -catalog=localgaia    (OSC, RGB, LRGB)
    rgbcomp -lum=L colour                                             (LRGB)
    denoise
    autostretch [-linked for colour]
    icc_assign sRGB                  (OSC, RGB: pcc leaves them marked linear, and saving brightened the sky a second time)
    rmgreen                          (SHO, on the stretched image)
    savejpg picture 95

SPCC is not used: Siril 1.4.5's spcc crashes on our images and pcc works.

## Every night as one picture

`stitch.py M31` and `stitch.py M33`, queued by every nova patrol as it ends (a job behind that patrol's
own stacks, and behind any join of the same object already going, so the newest night is in it): the science keeps its
nightly stacks and references untouched, and the same light adds to the picture. Replaced our own
resampling and blending on 20 December 2026, whose M31 came out as a strip of sky.

Each session's stack (colour camera and L apart), with 1000 ADU added because the stacks have had
their sky taken off and `seqsubsky` refuses negative pixels:

    seqsubsky s_ 1
    seqplatesolve bkg_s_ ...          (a mosaic; one field: register bkg_s_ -2pass)
    seqapplyreg bkg_s_ -framing=max
    stack r_bkg_s_ rej 3 3 -norm=addscale -maximize -overlap_norm -feather=200 -weight=nbstack

The weight is each session's seconds (written as `STACKCNT`): `-weight=noise` is ignored beside
`-overlap_norm`. `seqfixbanding s_ 1 1` (the manual's settings, 20 December 2026) halved the colour
camera's row stripes within a session, but left them as plain in M31's thin parts, and took some of
the galaxy's light from its rows: not used. Light from the mono camera is what removes them.

Two pictures come of it: `-OSC`, the colour over all it covers, and `-LRGB`, the colour laid on L's
frame as one image (`setref`, then `register`, or a mosaic's own sky positions). Each is cut to the
rectangle that holds the most panels, and of those the largest (an enclosed gap under 0.1% of the
picture is spanned when that brings in a panel, and counted in its record), and has the finish above, with `platesolve -noflip` for one field: without
it the solver turns the colour over and leaves L as it was. A session whose plate solve puts it more
than 0.75 degrees from its field, or whose frames were matched no closer than 2 pixels, is left out
and said (M31 of 19 October 2026 was both: two pointings stacked on top of each other).

A stack must be marked fully calibrated. The old colour camera's have no record either way; they are
taken for pictures only, and the picture's record counts them as "not recorded". One session alone in
its band goes in as it is. The record names as used only what Siril placed, by the files it wrote
(its logs: `mosaics/NAME-siril/`), and which panels' middles the picture covers. A picture without the
galaxy's middle, or without a panel the last one had, does not replace it. Each picture is
judged alone and goes with the linear stack of its own band; `join` in its record and `TY_JOIN` in the
stack's header say which join they came from, and `published` in `NAME-mosaic.json` what is in place.
