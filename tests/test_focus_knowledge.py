"""7 December 2026: plain ./focus.py (the spoken aid) was started on the motor
rig for an unattended polar check, and the polar check's failed solve said
"cloud" over a frame of doughnuts. Both now say the right next step."""
import argparse

import numpy as np
import pytest

import focus
import interface
import mount
import onboard


def field(sigma, n=30, seed=1):
    rng = np.random.default_rng(seed)
    img = rng.normal(500, 8, (600, 900)).astype(np.float32)
    yy, xx = np.mgrid[0:600, 0:900]
    for _ in range(n):
        x, y, f = rng.uniform(60, 840), rng.uniform(60, 540), rng.uniform(3000, 9000)
        img += f * np.exp(-((xx - x) ** 2 + (yy - y) ** 2) / (2 * sigma ** 2))
    return img


@pytest.fixture
def usual(monkeypatch):
    monkeypatch.setattr(focus, "usual_best", lambda: 2.3)
    monkeypatch.setattr(focus, "arcsec_per_pixel", lambda: 1.47)


def test_sharp_stars_are_not_blamed_on_focus(usual):
    assert "in focus" in mount.unsolved_why(field(1.0))


def test_bloated_stars_say_focus_first(usual):
    words = mount.unsolved_why(field(12.0))
    assert "out of focus" in words and "./ty focus --auto" in words


def test_no_stars_says_cloud(usual):
    assert "no stars" in mount.unsolved_why(np.random.default_rng(2).normal(500, 8, (600, 900)))


def args(**given):
    base = dict(hand=False, scene=False, dry_run=False)
    return argparse.Namespace(**(base | given))


def test_plain_focus_on_a_motor_rig_names_auto(monkeypatch):
    monkeypatch.setattr(onboard, "kit", lambda: {"motor_focuser": True})
    with pytest.raises(interface.Refusal, match="--auto"):
        focus.hand_aid_refusal(args())
    focus.hand_aid_refusal(args(hand=True))        # a hand on the knob, said so


def test_plain_focus_is_the_aid_without_a_motor(monkeypatch):
    for has in (False, None):
        monkeypatch.setattr(onboard, "kit", lambda has=has: {"motor_focuser": has})
        focus.hand_aid_refusal(args())


def test_the_usual_is_what_our_own_check_reads_after_a_good_focus(tmp_path, monkeypatch):
    """26 December 2026: Ekos's 1.5" for stars the check reads at 2.7" made every good focus soft."""
    import json
    runs = tmp_path / "runs.jsonl"
    monkeypatch.setattr(focus, "RUNS_FILE", runs)
    ekos = [{"saved": 1, "engine": "ekos", "best_arcsec": 1.5}]
    runs.write_text("\n".join(map(json.dumps, ekos)) + "\n")
    assert focus.usual_best() == focus.USUAL_BEST
    runs.write_text("\n".join(map(json.dumps, ekos + [{"saved": 2, "best_arcsec": 2.2}])) + "\n")
    assert focus.usual_best() == 2.2
    focus.seen_good(1.9, 1.4, after_focus=True)
    focus.seen_good(3.0, 1.4)                       # an ordinary check does not move it
    assert focus.usual_best() == 2.66
    assert focus.verdict(1.9 * 1.19, 1.9).startswith("good") and focus.verdict(1.9 * 1.21, 1.9).startswith("soft")
