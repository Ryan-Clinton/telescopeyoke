#!/usr/bin/env python3
"""Take one camera frame, keep the FITS, and publish a preview to the web page.

    ./snap.py --exposure 2 --gain 300
"""
import argparse
import time
from datetime import datetime
from pathlib import Path

import activity
import config
import records

import numpy as np
from astropy.io import fits
from PIL import Image

import host
from camera import PORT, Camera, colour, is_mono, stretch

ROOT = Path(__file__).parent
FRAMES = config.DATA / "frames"
PREVIEW = config.DATA / "web" / "latest.jpg"
PREVIEW_WIDTH = 1600


def label(kind, detail="", folder=None, name="latest", **extra):
    """Note beside a picture in web/ saying what it is a picture of; `extra`
    is kept with it (the stack's target, so the page can tell it is not the
    run going now)."""
    folder = folder or PREVIEW.parent
    folder.mkdir(exist_ok=True)
    records.write((folder / f"{name}.json"), {**extra, "kind": kind, "detail": detail}, indent=None)


def publish(mosaic, path=PREVIEW, kind="single frame", detail="", quick=False, mono=False):
    """Write a colour preview of a raw frame. web/latest.jpg, the default, is
    always the newest single exposure: what the telescope sees now. `quick`
    halves the size first, for callers that publish every frame."""
    rgb = colour(mosaic, mono=mono)
    image = Image.fromarray(stretch(rgb[::2, ::2] if quick else rgb))
    if image.width > PREVIEW_WIDTH:
        height = round(image.height * PREVIEW_WIDTH / image.width)
        image = image.resize((PREVIEW_WIDTH, height), Image.LANCZOS)
    path.parent.mkdir(exist_ok=True)
    partial = path.with_suffix(".part.jpg")
    image.save(partial, quality=88)
    host.replace_preview(partial, path)   # the page never loads a half-written picture
    if path == PREVIEW:
        label(kind, detail)


def save(mosaic, header):
    FRAMES.mkdir(exist_ok=True)
    path = FRAMES / f"{datetime.now():%Y%m%d-%H%M%S}.fits"
    # The demo's camera gives its header as a plain dict, as the library's does.
    fits.PrimaryHDU(mosaic, fits.Header(header) if isinstance(header, dict) else header).writeto(path)
    return path


@activity.during("Taking a look", "{exposure:g} s")
def look(exposure, gain, port=PORT):
    """One frame, with "Taking a look: 1 s" on the status page meanwhile."""
    with Camera(port, gain) as cam:
        return cam.frame(exposure)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--exposure", type=float, default=1.0, help="seconds")
    ap.add_argument("--gain", type=int, default=300, help="camera gain (100 = lowest)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--camera-test", action="store_true",
                    help="a frame not looking for stars (the camera, a dark, a lit wall): skips the check "
                         "that the tube points at open sky")
    args = ap.parse_args()

    if not args.camera_test:
        # A look for stars is never taken at home or into the house (mount.not_on_sky).
        import mount
        from interface import Refusal
        why = mount.not_on_sky()
        if why:
            raise Refusal("NOT_POINTED_AT_SKY", f"No frame taken: {why}")
        import focus
        focus.ready_for_stars()       # star focus before a look for stars (17 December 2026)

    started = time.monotonic()
    mosaic, header = look(args.exposure, args.gain, args.port)
    took = time.monotonic() - started
    path = save(mosaic, header)
    publish(mosaic, detail=f"{args.exposure:g} s", mono=is_mono(header))
    print(f"{args.exposure:g}s exposure, {took:.1f}s in total")
    print(f"frame {mosaic.shape}, min {mosaic.min()}, median {np.median(mosaic):.0f}, "
          f"max {mosaic.max()} (of 4095)")
    print(f"saved {path} and {PREVIEW}")


if __name__ == "__main__":
    main()
