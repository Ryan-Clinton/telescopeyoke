"""Arithmetic on one raw frame: whether it is mono, its brightness, its colour.

Arrays and headers in, arrays out. Nothing here imports the rest of the
program, so stacking and measuring need none of what takes the frames.
"""
import numpy as np


def is_mono(header):
    """Whether a frame came from a mono sensor (the 183M): no BAYERPAT, and
    altair.py's TY_MONO. A colour frame that lost its BAYERPAT somewhere is
    still treated as colour, so old frames restack as they always did."""
    return "BAYERPAT" not in header and bool(header.get("TY_MONO"))


def luminance(mosaic):
    """Brightness image at half resolution: each 2x2 colour cell summed. A
    mono frame is the same 2x2 sum, so the scale (about 1.3"/px) and every
    figure measured from it stay as they are."""
    m = mosaic.astype(np.float32)
    return m[0::2, 0::2] + m[0::2, 1::2] + m[1::2, 0::2] + m[1::2, 1::2]


def colour(mosaic, mono=False, block=2):
    """Half-resolution RGB image, shape (rows, cols, 3), from an RGGB mosaic.
    From a mono frame, grey: each 2x2 cell's mean in all three channels, so
    the channels' sum is on the same footing as a colour frame's; with
    `block` 1, every pixel of the mono frame on that same footing (full
    resolution). A colour frame's 2x2 cell is its colour pixel, so it is
    always 2x2."""
    m = mosaic.astype(np.float32)
    if mono:
        grey = m if block == 1 else luminance(mosaic) / 4
        return np.dstack([grey, grey, grey])
    green = (m[0::2, 1::2] + m[1::2, 0::2]) / 2
    return np.dstack([m[0::2, 0::2], green, m[1::2, 1::2]])
