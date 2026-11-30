"""Phase 1: the suite's own array function on a true 2-D mono image (run with the suite's Python: IN OUT).

The call the command line makes (remove_stars.darkstar_starless_from_array, its defaults) but with
the plane left 2-D, so the engine takes its mono path. The output is the plane it returns.
"""
import sys

import numpy as np
from astropy.io import fits
from setiastro.saspro.remove_stars import darkstar_starless_from_array

a = np.squeeze(fits.getdata(sys.argv[1])).astype(np.float32)
out, _stars, mono = darkstar_starless_from_array(a, use_gpu=True, mode="unscreen", status_cb=print)
out = np.asarray(out, np.float32); out = out[..., 0] if out.ndim == 3 else out
print("engine says mono:", mono, "shape", out.shape); fits.PrimaryHDU(np.clip(out, 0, 1)).writeto(sys.argv[2])
