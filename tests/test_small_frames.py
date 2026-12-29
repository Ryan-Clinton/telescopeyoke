"""A camera whose whole frame is smaller than the square used for the first line-up."""
import numpy as np
import pytest

import stacking


@pytest.mark.parametrize("shape", [(512, 640), (900, 1300), (1200, 1400)])
def test_a_shift_is_found_whatever_the_size_of_the_frame(shape):
    rng = np.random.default_rng(1)
    sky = rng.normal(100, 2, (shape[0] + 40, shape[1] + 40))
    for y, x in rng.uniform(30, np.array(shape) - 10, (60, 2)).astype(int):
        sky[y - 2:y + 3, x - 2:x + 3] += 800
    first, second = sky[20:20 + shape[0], 20:20 + shape[1]], sky[27:27 + shape[0], 9:9 + shape[1]]
    square = stacking.centre_square(first)
    assert square.shape == (stacking.REGISTER, stacking.REGISTER)
    assert stacking.offset(square, stacking.centre_square(second)) == pytest.approx((7, -11), abs=0.2)
