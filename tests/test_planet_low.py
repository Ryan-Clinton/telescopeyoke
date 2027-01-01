"""What is offered to go to now is somewhere the mount will go (1 January 2027: the demo's first suggestion, Jupiter at 16 degrees, was refused)."""
from datetime import datetime, timezone

import numpy as np

import config
import mount
import sky


def test_a_planets_time_starts_when_the_mount_can_reach_it():
    assert sky.MOUNT_MIN_ALT == mount.MIN_ALTITUDE
    night = sky.Night(config.example(), now=datetime(2027, 1, 1, 18, tzinfo=timezone.utc))
    some = np.ones(len(night.unix))

    def seen(top):
        alt = np.linspace(5, top, len(night.unix))
        return alt, night.assess({"id": "Jupiter", "kind": "planet", "appeal": 1.0}, 148.5 * some, 13.7 * some, alt, 180 * some, solar_system=True)
    alt, got = seen(50)
    assert got["start"] >= night.local(int(np.argmax(alt >= mount.MIN_ALTITUDE)))
    assert seen(17)[1]["best_alt"] < mount.MIN_ALTITUDE       # never high enough: still listed
