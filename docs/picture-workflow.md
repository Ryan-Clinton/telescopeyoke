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
| Photometry (transits, variables, Tabby's star) | `transits.py`, `variables.py`, `forced.py`, from calibrated frames, never from a finished picture |
| New objects | `patrol.py`, `difference.py`, `vet.py` ([Discovery](discovery.md)) |

The photometry and discovery code changes only for the measurement's sake, never to
save lines. What goes to Photutils and STDPipe, and when: the
[roadmap](roadmap.md#handing-work-to-established-software).

Existing stacks (`frames/NAME/combined-FILTER/final.fits`) are finished as they are; stacking from the
raw frames happens only with `--restack` or for a night's new frames (`--tonight`).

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
    rmgreen                          (SHO, on the stretched image)
    savejpg picture 95

SPCC is not used: Siril 1.4.5's spcc crashes on our images and pcc works.
