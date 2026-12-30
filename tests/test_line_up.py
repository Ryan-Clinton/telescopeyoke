"""stacking.line_up on frames from the other side of the meridian."""
import numpy as np

import stacking


def sky(places, shape=(512, 640)):
    y, x = np.mgrid[-6:7, -6:7]
    star = np.exp(-(x ** 2 + y ** 2) / 4.0)
    out = np.random.default_rng(1).normal(20, 1, shape)
    for px, py, bright in places:
        out[py - 6:py + 7, px - 6:px + 7] += bright * star
    return np.repeat(out[..., None].astype(np.float32), 3, axis=2)


def measured(rgb):
    lum = rgb.sum(axis=2)
    return lum, stacking.find_stars(lum)


def test_a_few_chance_matches_do_not_pass_an_upside_down_frame(monkeypatch):
    rng = np.random.default_rng(3)
    first = sky([(int(x), int(y), float(b)) for x, y, b in zip(rng.integers(10, 630, 150), rng.integers(10, 502, 150), rng.uniform(200, 3000, 150))])
    lum, stars = measured(first)
    reference = {"square": stacking.centre_square(lum), "stars": stars}
    turned = np.ascontiguousarray(first[::-1, ::-1])
    lum, stars = measured(turned)
    real, asked = stacking.align, []

    def by_chance(*args):
        """What the frames of 30 December 2026 gave as they stood: 9 stars of 300, well within the fit allowed."""
        asked.append(1)
        return (np.eye(2), np.array([-71.0, 37.0]), 9, 1.6) if len(asked) == 1 else real(*args)
    monkeypatch.setattr(stacking, "align", by_chance)
    _, _, t, matched, _, flipped = stacking.line_up(turned, lum, stars, reference)
    assert flipped and matched > 100 and np.hypot(*t) < 1.5


def test_a_thin_frame_the_right_way_up_is_not_turned_for_fewer_stars(monkeypatch):
    answers = [(np.eye(2), np.zeros(2), 20, 0.5), (np.eye(2), np.ones(2) * 90, 9, 0.2)]
    monkeypatch.setattr(stacking, "align", lambda *a: answers.pop(0))
    frame = sky([(100, 100, 900.0)])
    lum, _ = measured(frame)
    stars = np.zeros((200, 5))
    *_, matched, _, flipped = stacking.line_up(frame, lum, stars, {"square": stacking.centre_square(lum), "stars": stars})
    assert matched == 20 and not flipped and not answers
