"""seek() turns an axis at its fast rate for most of the way, whichever way it has to go."""
import time

import pytest

import mount

SPEED = {0: 0.0, 4: 0.07, 6: 0.27, 8: 2.5}       # degrees a second: EQMod's 16.75, 64.62 and 598.36 times sidereal
LATE_S = 0.4                                    # EQMod's readout is this far behind the axis


class Axis(mount.Mount):
    """An RA axis alone, its readout late."""

    def __init__(self, at):
        self.track, self.going = [(time.monotonic() - 100, at)], 0.0

    slew_timeout = 150

    def _where(self, t):
        for since, at in reversed(self.track):
            if t >= since:
                return at
        return self.track[0][1]

    def _advance(self):
        now, (since, at) = time.monotonic(), self.track[-1]
        while since + 0.05 <= now:
            since += 0.05
            at += self.going * 0.05
            self.track.append((since, at))

    def rate(self, axis, direction, rate):
        self._advance()
        self.going = SPEED[rate] * (1 if direction == mount.POSITIVE else -1)

    def axes(self):
        time.sleep(0.05)
        self._advance()
        return self._where(time.monotonic() - LATE_S) % 360, 56.9

    def still_allowed(self):
        return None


@pytest.mark.parametrize("turn", [20, -20, 60, -60])
def test_a_turn_either_way_is_made_at_the_fast_rate(pretend_time, turn):
    axis = Axis(89.0)
    began = time.monotonic()
    axis._seek(mount.RA, 89.0 + turn)
    took = time.monotonic() - began
    axis._advance()
    assert abs(axis.track[-1][1] - (89.0 + turn)) < 0.4
    assert took < abs(turn) / 2.5 + 25          # 20 degrees took 75 s and more when the slow rate did it
