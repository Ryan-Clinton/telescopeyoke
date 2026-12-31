"""Faults a pretend night showed in how frames are measured (31 December 2026): dark bands beside a galaxy, a star given
another's magnitude, and a bright new star put down to the specks beside it."""
import json

import numpy as np

import photometry
import stacking
import vet


def test_levelling_leaves_a_galaxy_and_takes_stripes():
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[0:1200, 0:1600]
    sky = 200 + rng.normal(0, 8, yy.shape)
    galaxy = 900 * np.exp(-np.hypot(np.hypot((yy - 600) / 90, (xx - 700) / 160), 0.67) + 0.67)
    frame = (sky + galaxy).astype(np.float32)
    taken = frame - stacking.destripe(frame)
    assert abs(taken).max() < 25                     # 54 before, when the galaxy's outskirts were taken for sky
    stripes = rng.normal(0, 6, (1200, 1)).astype(np.float32)
    left = stacking.destripe(frame + stripes) - frame
    assert left.std() < 0.35 * stripes.std()


def test_each_star_in_a_folder_has_its_own_comparison_list(tmp_path):
    session = tmp_path / "20261231-010101"
    session.mkdir()
    first, second = {"ra": 149.0302, "dec": 69.0328}, {"ra": 148.79029, "dec": 69.03968}
    assert photometry.book_of(session, None, first)[1] == ""
    plain = tmp_path / "comparison-none.json"
    plain.write_text(json.dumps({"stars": [[149.0302, 69.0328, 17.1, 1.0]]}))
    assert photometry.book_of(session, None, first) == (plain, "")
    path, own = photometry.book_of(session, None, second)
    assert path != plain and own
    path.write_text(json.dumps({"stars": [[148.79029, 69.03968, 13.5, None]]}))
    near = {"ra": 148.7903, "dec": 69.0397}          # the same star, typed a little differently
    assert photometry.book_of(session, None, near) == (path, own)


def test_a_far_stronger_candidate_is_not_residue_of_the_specks_beside_it():
    at = lambda n, score: {"ra": 148.79 + n * 0.01, "dec": 69.04, "score": score, "verdict": vet.UNEXPLAINED}      # noqa: E731
    group = [at(0, 51.7), at(1, 5.4), at(2, 5.1), at(3, 5.0)]
    assert vet.residue(group, None) == 3
    assert group[0]["verdict"] == vet.UNEXPLAINED
    alike = [at(0, 9.0), at(1, 7.0), at(2, 6.0)]
    assert vet.residue(alike, None) == 3
